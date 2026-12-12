
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精核 · 本地图形界面（唯一入口，纯 Python 标准库）。

用标准库 http.server 提供一个只监听 127.0.0.1 的本地服务，页面在 ui/ 下；
窗口壳由随包分发的 Electron 提供（原 Edge --app 模式已弃用），--no-browser
只起服务、不开窗口。

用法：
    python app.py                  # 自动选端口并打开窗口
    python app.py --no-browser     # 只起服务（测试用）
    python app.py --port 8765      # 指定端口

设计约束：零第三方依赖；打包（PyInstaller onefile）后资源通过 sys._MEIPASS 解析。
服务提供若干 /api/* 业务端点：state / pick-folder / pick-files / dry-run / run /
progress / cancel / open / open-merged / merged-status / settings / check-update /
update / open-latest / pick-log-dest / export-log / summarize / transcribe 等。
"""

from __future__ import annotations


# JINGHE_LAYOUT_BOOTSTRAP
import sys as _jinghe_sys
from pathlib import Path as _jinghe_Path
_jinghe_root = _jinghe_Path(__file__).resolve().parent
for _jinghe_sub in ("core", "media", "knowledge", "link", "subs"):
    _jinghe_p = str(_jinghe_root / _jinghe_sub)
    if _jinghe_p not in _jinghe_sys.path:
        _jinghe_sys.path.insert(0, _jinghe_p)
# END JINGHE_LAYOUT_BOOTSTRAP
import argparse
import atexit
import concurrent.futures
import ctypes
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import types
import time
import traceback
import urllib.request
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import extract  # 同目录模块：版本号唯一来源（冻结后由 PyInstaller 一并打包）
# S1 能力框架地基：三个新模块全部挂在后处理层，extract.py 主流水线保持只读。
import format_registry
import media_tools
import media_runtime
import word_input  # S2a：Word → .md 输入增强（独立后处理层，冻结内核零改动）
import word_export  # S2b：.md → .docx 导出（独立后处理层，纯标准库 OOXML）
import audio_transcribe  # S3：音频 → .md（本机 whisper 适配器，冻结内核零改动）
import video_transcribe  # S4：视频 → .md（独立 video handler，绝不复用音频路径）
import link_guard  # S5a：链接安全闸门（域名不设限，SSRF 硬红线）
import link_downloader  # S5b：本机 yt-dlp 下载 + cookie 只读 + .part 清理
import link_media  # S5b：链接批量编排（复用 S4 handler，独立队列）
import refine  # S7：精读提纯 / 修订增修（可插拔后端，独立后处理层，冻结内核零改动）
import backend  # S7b：可插拔大模型后端适配层（Local ollama / Cloud 兼容端点）
import self_update  # v0.4.8：自更新（查版本 → 下载 → 替换运行中的程序并重启）
import kb  # S9：阶段 4 知识库（独立后处理层，冻结内核 / SPEC 零改动）
import backlinks  # v2.2.0：知识库引用反链（只读查询，独立模块，零侵入 kb.py）
import toc  # v2.1.2：提纯产物目录（核心知识点导航，独立模块，只读）
import components  # S10：设置页可选组件安装（ffmpeg / whisper / yt-dlp）
import pdf_ocr  # 可选 OCR 增强：扫描件 PDF 图片页识别（独立后处理层）
import pdf_paginate  # v2.2.2：PDF 真实页码定位（独立后处理层）
import tuning  # v2.1.10：参数外置单一真源（超时等）
import ocr_schedule  # v2.1.7：OCR 两级并发调度（文件级 × 页级，纯逻辑）
import pdf_layout  # PDF 版面后处理：断行重连 + 目录层级还原（独立后处理层，不改冻结内核）
import subscription_store  # S12a：订阅注册表（落盘，含 last_seen 指纹）
import channel_discovery  # S12a：频道发现（yt-dlp flat-playlist，只枚举不下载）
import subscription_engine  # S12a：订阅增量编排（发现→下载→转写→入库，调度无关）
import subscription_scheduler  # S13：应用内订阅调度（daemon 线程，随后端启停）

HOST = "127.0.0.1"
# 固定端口：界面只听本机，端口固定后用户好记、也避免「对着已退出的旧端口发请求」
# 而误报 Failed to fetch。若端口被占用（已有实例在跑），main 会识别并主动退出，
# 而不是抢占——这是有意的单实例保护。
DEFAULT_PORT = 54321
CREATE_NO_WINDOW = 0x08000000

# 仓库与「最新版本」链接：GitHub 的 /releases/latest 会重定向到最新的 release，
# 因此即使离线（无法调 API 查询具体 tag），下载按钮也始终指向仓库最新版本。
REPO_URL = "https://github.com/kong-city/jinghe"
RELEASES_LATEST_URL = REPO_URL + "/releases/latest"
RELEASES_API_URL = "https://api.github.com/repos/kong-city/jinghe/releases/latest"
# 检查更新的网络超时（秒）：桌面软件不能被慢网络卡住，超时即诚实降级。
UPDATE_TIMEOUT = 4.0
# v0.4.8 自更新任务整体超时（秒）：查版本 + 下载 + 替换，给足余量但不允许无限挂着。
UPDATE_JOB_TIMEOUT = 600.0
# 仅预览（--dry-run）超时：extract.py 会 rglob 全量递归（extract.py:1690-1693）
# 并对每个文件读全盘算 sha256（extract.py:1756），网络盘 / 被占用文件 /
# 超大目录会显著拖慢；600 秒对「预览」不可接受，收敛到 30 秒并给前端准确文案，
# 避免长时间停在「预览中…」却无任何反馈。
DRY_RUN_TIMEOUT = 30

# 合并文档固定文件名：专用端点只认这个名字，不接受任意文件路径
MERGED_NAME = "MERGED.md"

# --------------------------------------------------------------------------- #
# v0.4.0 更新闭环：release 资产下载约束
# --------------------------------------------------------------------------- #
# GitHub release 的二进制直链形如
#   https://github.com/kong-city/jinghe/releases/download/v0.4.0/Jinghe.exe
# 只接受本仓库该前缀，杜绝把 /api/update 变成任意地址下载器。
RELEASES_DOWNLOAD_PREFIX = REPO_URL + "/releases/download/"
UPDATE_DOWNLOAD_TIMEOUT = 30.0
MAX_UPDATE_BYTES = 120 * 1024 * 1024


# --------------------------------------------------------------------------- #
# 路径与子进程
# --------------------------------------------------------------------------- #
def resource_dir() -> Path:
    """打包后资源在 sys._MEIPASS；源码运行时在 app.py 所在目录。"""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if base else Path(__file__).resolve().parent


RESOURCE = resource_dir()
UI_DIR = RESOURCE / "ui"
EXTRACT = RESOURCE / "extract.py"
VENDOR_SCRIPT = RESOURCE / "vendor" / "md_convert.py"
INDEX_FILE = UI_DIR / "index.html"

# 冻结后没有控制台，所有异常必须落盘，否则用户只能看到「双击没反应」
LOG_DIR = Path(os.environ.get("LOCALAPPDATA") or str(Path.home())) / "Jinghe"
LOG_FILE = LOG_DIR / "app.log"
# S9：知识库数据目录（随数据目录，不污染产物盘；退出/卸载都不自动删）
KB_DIR = Path(os.environ.get("JINGHE_KB_DIR") or str(LOG_DIR / "kb"))
# 默认输出目录：固定在系统临时目录下的 jinghe-out（用户 2026-11-19 裁决）。
# 旧实现由前端拼相对路径 ".\out-YYYYMMDD-HHmm"，会随程序工作目录漂移，
# 在某些机器上解析到不可写/不存在的位置 → 老是提示「文件夹不存在」。
# 现在统一由后端给出绝对路径，产物直接落这里，不再套随机名子目录。
DEFAULT_OUTDIR = Path(tempfile.gettempdir()) / "jinghe-out"


def _default_desktop() -> Path:
    """取当前用户桌面目录（Windows Known Folder，兼容桌面被重定向到 OneDrive）。

    优先 SHGetKnownFolderPath(FOLDERID_Desktop)，拿不到再退回 ~/Desktop；
    最后兜底用户主目录，保证任何情况下都返回一个存在的绝对路径。
    """
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class _GUID(ctypes.Structure):
                _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                            ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

            # FOLDERID_Desktop = {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
            guid = _GUID(0xB4BFCC3A, 0xDB2C, 0x424C)
            guid.Data4 = (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41)
            ppath = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(
                    ctypes.byref(guid), 0, None, ctypes.byref(ppath)) == 0:
                val = ppath.value
                ctypes.windll.ole32.CoTaskMemFree(ppath)
                if val and Path(val).is_dir():
                    return Path(val)
        except Exception:
            pass
    for cand in (Path.home() / "Desktop", Path.home() / "桌面", Path.home()):
        try:
            if cand.is_dir():
                return cand
        except OSError:
            continue
    return Path.home()


DEFAULT_DESKTOP = _default_desktop()
# 日志封顶：超过就轮转为 app.log.1（只留 1 份历史）。桌面端长期运行 +
# 高频请求会让日志无限增长，不封顶迟早撑爆磁盘。
LOG_MAX_BYTES = 2 * 1024 * 1024


def _shell_owns_update() -> bool:
    """Electron 外壳是否接管自更新（v1.2.0 方案 A）。

    桌面外壳拉起本后端时会注入 ``JINGHE_SHELL=electron``。此时真正的程序替换
    由外壳主进程的 electron-updater 负责（它懂 NSIS 安装结构、能写 latest.yml），
    后端自带的 self_update 只换 backend exe、换不掉外壳和 UI，若两套逻辑都跑会
    互相覆盖文件、版本错配。故外壳环境下禁用「执行替换」类入口，只保留只读的
    版本检查（/api/update/check）——浏览器直接跑源码时无此变量，行为完全不变。
    """
    return os.environ.get("JINGHE_SHELL", "").strip().lower() == "electron"


def _current_version() -> str:
    """软件版本唯一来源 extract.py，且绝不返回 "unknown"。

    capabilities() 走子进程探测，失败时返回 "unknown"（本文件下方）；
    若直接拿它比较，_version_tuple("unknown") == () 会被判成最旧版本，
    于是「已是最新」被误判为「发现新版本」并弹出浏览器。v0.4.0 统一收敛。
    """
    ver = str(capabilities().get("version") or "")
    if not re.match(r"^\d+\.\d+\.\d+", ver):
        return extract.__version__
    return ver


def _download_release_asset(url: str, version: str) -> dict:
    """把 release 里的新版 exe 下载到用户「下载」文件夹。

    约束：URL 必须落在本仓库 releases/download/ 白名单内；流式写入 .part
    临时文件；超过 MAX_UPDATE_BYTES 立即中止并清理；成功后原子替换。
    文件名带版本号，绝不覆盖正在运行的 Jinghe.exe（替换由用户自行完成）。
    返回 ok / path / bytes / error，供 /api/update 诚实回显。
    """
    if not isinstance(url, str) or not url.startswith(RELEASES_DOWNLOAD_PREFIX):
        return {"ok": False, "error": "下载地址不在仓库 release 白名单内"}
    safe = re.sub(r"[^0-9A-Za-z._-]", "_", str(version or "").strip())[:40]
    safe = (safe or "latest").lstrip("vV") or "latest"
    base = Path.home() / "Downloads"
    if not base.is_dir():
        base = LOG_DIR / "updates"
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": False, "error": "下载目录不可用：%s" % exc}
    dest = base / ("Jinghe-v%s.exe" % safe)
    tmp = dest.with_name(dest.name + ".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "jinghe-desktop"})
        with urllib.request.urlopen(req, timeout=UPDATE_DOWNLOAD_TIMEOUT) as resp:
            declared = resp.headers.get("Content-Length")
            if declared and str(declared).isdigit() and int(declared) > MAX_UPDATE_BYTES:
                return {"ok": False, "error": "安装包超过大小上限"}
            total = 0
            with tmp.open("wb") as fh:
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_UPDATE_BYTES:
                        fh.close()
                        tmp.unlink(missing_ok=True)
                        return {"ok": False, "error": "安装包超过大小上限"}
                    fh.write(chunk)
            if total < 1024 * 1024:
                tmp.unlink(missing_ok=True)
                return {"ok": False, "error": "下载内容不完整（小于 1 MB）"}
        tmp.replace(dest)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        return {"ok": False, "error": "下载失败：%s" % exc}
    _append_log("[INFO] 新版本安装包已下载：%s（%d 字节）" % (dest, total))
    return {"ok": True, "path": str(dest), "bytes": total}


def _schedule_restart(delay: float = 2.0) -> None:
    """安排进程退出，让替换脚本接手覆盖程序文件并启动新版。

    只在「打包态 + 替换脚本已派发」之后调用；源码模式永远走不到这里。
    用 os._exit 是刻意的：此刻要的就是立刻交棒，避免服务线程继续占着端口。
    """
    def _go() -> None:
        time.sleep(max(0.5, float(delay)))
        try:
            _append_log("[INFO] 自更新完成，退出进程以完成程序替换")
        except Exception:
            pass
        os._exit(0)
    threading.Thread(target=_go, daemon=True, name="jinghe-restart").start()


# 全局唯一的日志 sink：_append_log 与 stdout/stderr 共用，
# 保证轮转时不会有第二个句柄把文件锁住（Windows 上 rename 会被拒）。
_SINK: "_LogSink | None" = None


def _get_sink() -> "_LogSink":
    global _SINK
    if _SINK is None:
        _SINK = _LogSink(LOG_FILE)
    return _SINK


def _append_log(text: str) -> None:
    try:
        _get_sink().write_block(text)
    except Exception:
        pass


def _reconfigure_streams() -> None:
    """必须在任何 print 之前：Windows 管道默认 cp936，会把中文写成 GBK 乱码。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass


class _LogSink:
    """共享一个 app.log 文件句柄，按行加时间戳（stdout/stderr 共用一个 sink）。

    自己持有文件句柄（而不是外部传入已打开的 fh），这样才能在 Windows 上
    安全轮转：先关闭旧句柄再改名，否则 rename 会被「文件正在使用」拒绝。
    超过 LOG_MAX_BYTES 就把 app.log 轮转为 app.log.1（只保留 1 份），
    避免桌面端长期使用把日志撑成几十 MB。
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._fh = None
        self._lock = threading.Lock()

    def _ensure_open(self) -> None:
        if self._fh is not None:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = open(self._path, "a", encoding="utf-8", buffering=1)
        except Exception:
            self._fh = None

    def _rotate_if_needed(self) -> None:
        try:
            import log_rotate
            # 2026-11-17：先按**天**归档（保留 7 天），再按大小轮转兜底。
            # Windows 上被打开的文件不能改名——必须先关句柄再归档。
            # 预检是纯函数（不改文件），仅在确实需要归档时才关句柄。
            if log_rotate.should_rotate(self._path):
                self._close_handle()
                log_rotate.check_and_rotate(self._path)
            if not self._path.exists():
                return
            if self._path.stat().st_size <= LOG_MAX_BYTES:
                return
            self._close_handle()
            bak = self._path.with_name(self._path.name + ".1")
            if bak.exists():
                bak.unlink()
            self._path.replace(bak)
        except Exception:
            pass

    def _close_handle(self) -> None:
        if self._fh is not None:
            try:
                self._fh.close()
            except Exception:
                pass
            self._fh = None

    def write(self, text: str) -> None:
        if not text:
            return
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        body = text[:-1] if text.endswith("\n") else text
        with self._lock:
            try:
                self._rotate_if_needed()
                self._ensure_open()
                if self._fh is None:
                    return
                for line in body.split("\n"):
                    self._fh.write("[%s] %s\n" % (stamp, line))
                self._fh.flush()
            except Exception:
                pass

    def write_block(self, text: str) -> None:
        """整块写入，只在块首打一个时间戳（报错现场的多行记录用这个）。"""
        if not text:
            return
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            try:
                self._rotate_if_needed()
                self._ensure_open()
                if self._fh is None:
                    return
                self._fh.write("[%s] %s\n" % (stamp, text.rstrip()))
                self._fh.flush()
            except Exception:
                pass


class _TeeStream:
    """同时写日志与原始流；原始流不可用（windowed 的哑对象）时只写日志。

    注意：PyInstaller --windowed 下 sys.stdout 并不是 None，而是一个「写进去就
    丢弃」的哑对象，因此不能靠 `is None` 判断要不要落盘。
    """

    def __init__(self, sink: _LogSink, original=None) -> None:
        self._sink = sink
        self._original = original
        self._buf = ""
        self._lock = threading.Lock()

    def write(self, text: str) -> int:
        if not text:
            return 0
        if self._original is not None:
            try:
                self._original.write(text)
                self._original.flush()
            except Exception:
                self._original = None  # 已关闭/不可写：之后只落盘
        with self._lock:
            self._buf += text
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                self._sink.write(line + "\n")
        return len(text)

    def writelines(self, lines) -> None:
        for line in lines:
            self.write(line)

    def flush(self) -> None:
        if self._original is not None:
            try:
                self._original.flush()
            except Exception:
                self._original = None
        with self._lock:
            if self._buf:
                self._sink.write(self._buf + "\n")
                self._buf = ""

    @property
    def encoding(self) -> str:
        return "utf-8"

    def isatty(self) -> bool:
        try:
            return bool(self._original is not None and self._original.isatty())
        except Exception:
            return False

    def fileno(self):
        if self._original is not None:
            try:
                return self._original.fileno()
            except Exception:
                pass
        raise OSError("无文件描述符")

    def reconfigure(self, **kwargs):
        return None


def _excepthook(exc_type, exc, tb) -> None:
    _append_log("未捕获异常:\n" + "".join(traceback.format_exception(exc_type, exc, tb)))


def _thread_excepthook(args) -> None:
    name = args.thread.name if getattr(args, "thread", None) else "?"
    _append_log("线程未捕获异常 (%s):\n%s" % (
        name, "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)),
    ))


def _prepare_runtime() -> None:
    """冻结后无条件把 stdout/stderr 落盘，并安装异常钩子。

    - 冻结（--windowed）：无论 sys.stdout 是 None 还是哑对象，都写 app.log；
      若原流可用（终端启动）则 tee，两边都保留。
    - 源码模式：仅当流为 None（pythonw）时落盘，正常终端不写日志（启动标记除外）。
    """
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    frozen = bool(getattr(sys, "frozen", False))
    if frozen or sys.stdout is None or sys.stderr is None:
        sink = _get_sink()
        if sys.stdout is None:
            sys.stdout = _TeeStream(sink, None)
        elif frozen:
            sys.stdout = _TeeStream(sink, sys.stdout)
        if sys.stderr is None:
            sys.stderr = _TeeStream(sink, None)
        elif frozen:
            sys.stderr = _TeeStream(sink, sys.stderr)
    sys.excepthook = _excepthook
    threading.excepthook = _thread_excepthook


def _log_startup_banner() -> None:
    """启动标记：用户报问题时能定位版本、进程与启动参数。"""
    try:
        args = " ".join(sys.argv[1:]) or "(无)"
        _append_log("[INFO] 精核 UI 启动 v%s pid=%d args=%s"
                    % (extract.__version__, os.getpid(), args))
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# 运行时报错落盘：组件 + 环境状态 + 任务上下文
# --------------------------------------------------------------------------- #
def _env_snapshot() -> dict:
    """采集当前运行时环境状态，报错时一并落盘，便于定位。"""
    snap: dict = {}
    try:
        snap["version"] = extract.__version__
    except Exception:
        snap["version"] = "?"
    snap["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
    snap["python"] = platform.python_version()
    snap["platform"] = platform.platform()
    snap["system"] = platform.system()
    snap["machine"] = platform.machine()
    try:
        snap["cwd"] = os.getcwd()
    except Exception:
        snap["cwd"] = "?"
    snap["executable"] = sys.executable
    snap["frozen"] = bool(getattr(sys, "frozen", False))
    try:
        snap["pid"] = os.getpid()
    except Exception:
        snap["pid"] = "?"
    snap["thread"] = threading.current_thread().name
    try:
        snap["cpu_count"] = os.cpu_count()
    except Exception:
        snap["cpu_count"] = None
    try:
        snap["thread_count"] = threading.active_count()
    except Exception:
        snap["thread_count"] = None
    # 可用物理内存（仅 Windows 尽力而为，失败不影响主流程）
    if platform.system() == "Windows":
        try:
            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            ms = _MEMORYSTATUSEX()
            ms.dwLength = ctypes.sizeof(ms)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
                snap["mem_avail_mb"] = ms.ullAvailPhys // (1024 * 1024)
                snap["mem_total_mb"] = ms.ullTotalPhys // (1024 * 1024)
        except Exception:
            pass
    return snap


def _version_tuple(text: str) -> tuple[int, ...]:
    """把 'v0.3.6' / '0.3.6' 归一成可比数字元组；非数字段忽略。"""
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:3])


def _job_context() -> str:
    """当前后台任务（组件）上下文，报错时标注当时任务状态。"""
    try:
        _reap_dead_job()
        with _JOB_LOCK:
            job = _JOB
        if job is None:
            return "无运行任务"
        with job.lock:
            return ("任务 input=%s outdir=%s state=%s running=%s rc=%s "
                    "current=%s/%s current_name=%s cancelled=%s"
                    % (job.inputs, job.outdir, job.state, job.running,
                       getattr(job, "rc", None), job.current, job.total,
                       job.current_name, job.cancelled))
    except Exception as exc:
        return "任务上下文采集失败：%r" % (exc,)


def _log_error(component: str, message: str,
               exc: BaseException | None = None,
               request: str | None = None) -> None:
    """统一报错落盘：组件 + 消息 + 环境状态 + 任务上下文 + 异常栈。

    这是「运行时报错记录在日志」的核心入口：任何未处理异常都应通过本函数
    记录当时的涉及组件与环境状态，而非仅留一句 traceback。
    """
    snap = _env_snapshot()
    lines = ["[ERROR] 组件=%s 消息=%s" % (component, message)]
    if request:
        lines.append("请求上下文=%s" % request)
    lines.append("环境状态:")
    for key in ("timestamp", "version", "python", "platform", "system", "machine",
                "cwd", "executable", "frozen", "pid", "thread", "cpu_count",
                "thread_count", "mem_avail_mb", "mem_total_mb"):
        if key in snap and snap[key] is not None:
            lines.append("    %s=%s" % (key, snap[key]))
    lines.append("任务上下文=%s" % _job_context())
    if exc is not None:
        lines.append("异常类型=%s" % type(exc).__name__)
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        lines.append(tb.rstrip())
    for ln in lines:
        _append_log(ln)


def _excepthook(exc_type, exc, tb) -> None:
    _log_error("主线程未捕获异常", "进程级未捕获异常", exc)


def _thread_excepthook(args) -> None:
    name = args.thread.name if getattr(args, "thread", None) else "?"
    _log_error("线程未捕获异常(%s)" % name, "线程级未捕获异常", args.exc_value)


# --------------------------------------------------------------------------- #
# 子进程编码副本目录：父进程持有、父进程清理
# extract.py 的 atexit 在 terminate() 时不会执行，取消强杀会把用户文档的
# UTF-8 副本留在 %TEMP%。所以由这里创建、经 JINGHE_ENCDIR 传入，finally 必删。
# --------------------------------------------------------------------------- #
_RUN_LOCK = threading.Lock()
_RUN_SEQ = 0
_RUN_DIRS: set[str] = set()
# 只认这种精确形状，绝不按前缀模糊匹配，避免误伤同名前缀的其它目录
_RUN_DIR_RE = re.compile(r"^jinghe-run-(\d+)-(\d+)$")

# v0.4.9：拖拽输入暂存目录。普通 Edge 页面拿不到拖入文件的本地绝对路径，
# 只能把文件内容上传到本机后端，落到独立暂存目录后再交回真实路径走识别。
# 与 jinghe-run-* 同构：pid 归属 + 序号、锁内记账、启动清扫、atexit 兜底。
_DROP_MAX_BYTES = 2 * 1024 * 1024 * 1024  # 单文件上限 2GB（覆盖大视频）
_DROP_LOCK = threading.Lock()
_DROP_SEQ = 0
_DROP_DIRS: set[str] = set()
_DROP_DIR_RE = re.compile(r"^jinghe-drop-(\d+)-(\d+)$")


def _new_drop_dir() -> Path:
    global _DROP_SEQ
    with _DROP_LOCK:
        _DROP_SEQ += 1
        seq = _DROP_SEQ
    path = Path(tempfile.gettempdir()) / ("jinghe-drop-%d-%d" % (os.getpid(), seq))
    path.mkdir(parents=True, exist_ok=True)
    with _DROP_LOCK:
        _DROP_DIRS.add(str(path))
    return path


def _sweep_drop_dirs() -> None:
    """兜底：清掉本进程创建过的 jinghe-drop-*（正常退出 / atexit）。"""
    with _DROP_LOCK:
        dirs = list(_DROP_DIRS)
        _DROP_DIRS.clear()
    for item in dirs:
        shutil.rmtree(item, ignore_errors=True)
    try:
        for child in Path(tempfile.gettempdir()).glob("jinghe-drop-%d-*" % os.getpid()):
            shutil.rmtree(child, ignore_errors=True)
    except Exception:
        pass


def _new_enc_dir() -> Path:
    global _RUN_SEQ
    with _RUN_LOCK:
        _RUN_SEQ += 1
        seq = _RUN_SEQ
    path = Path(tempfile.gettempdir()) / ("jinghe-run-%d-%d" % (os.getpid(), seq))
    path.mkdir(parents=True, exist_ok=True)
    with _RUN_LOCK:
        _RUN_DIRS.add(str(path))
    return path


def _drop_enc_dir(path: Path) -> None:
    shutil.rmtree(str(path), ignore_errors=True)
    with _RUN_LOCK:
        _RUN_DIRS.discard(str(path))


def _sweep_run_dirs() -> None:
    """兜底：清掉本进程创建过 / 遗留的 jinghe-run-*（只扫自己的 pid）。"""
    with _RUN_LOCK:
        dirs = list(_RUN_DIRS)
        _RUN_DIRS.clear()
    for item in dirs:
        shutil.rmtree(item, ignore_errors=True)
    try:
        for child in Path(tempfile.gettempdir()).glob("jinghe-run-%d-*" % os.getpid()):
            shutil.rmtree(child, ignore_errors=True)
    except Exception:
        pass


def _pid_alive(pid: int) -> bool:
    """存活判定。**保守优先**：任何拿不准的情况一律判「活着」，
    宁可留一份垃圾，也不误删另一个正在运行的实例手上的目录。"""
    if pid <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except OSError:
            return True
        return True
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    ERROR_INVALID_PARAMETER = 87      # 该 pid 不存在
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if handle:
            kernel32.CloseHandle(handle)
            return True
        # 打不开：87 = 没这个进程；其它（典型是 5 拒绝访问）= 存在但够不着，算活着
        return kernel32.GetLastError() != ERROR_INVALID_PARAMETER
    except Exception:
        return True


def _sweep_orphan_dirs() -> int:
    """启动时清掉**已死进程**遗留的 jinghe-run-<pid>-<seq>，返回清理个数。

    为什么需要：`_sweep_run_dirs()` 只认自己的 pid，而上一条清理链依赖
    `finally` / `atexit`，两者在 `TerminateProcess`（任务管理器强杀、
    强关窗口）下都不执行 —— 于是那份 UTF-8 副本会永久留在 %TEMP%。
    本函数补的正是这个缺口，是 §8.6「所有权与生命周期对齐」的收尾。

    安全边界：只碰 `jinghe-run-<数字>-<数字>` 这一种名字；pid 仍存在
    （含被系统复用给无关进程的情形）一律跳过。pid 复用导致的漏清属
    可接受残留，比误删正在跑的任务安全得多。
    """
    me = os.getpid()
    swept = 0
    try:
        children = list(Path(tempfile.gettempdir()).iterdir())
    except Exception:
        return 0
    for child in children:
        m = _RUN_DIR_RE.match(child.name)
        if not m or not child.is_dir():
            continue
        pid = int(m.group(1))
        if pid == me or _pid_alive(pid):
            continue
        shutil.rmtree(str(child), ignore_errors=True)
        if not child.exists():
            swept += 1
    return swept


def _sweep_orphan_drop_dirs() -> int:
    """v0.4.9：启动时清掉已死进程遗留的 jinghe-drop-<pid>-<seq>。

    安全边界与 _sweep_orphan_dirs 完全一致：只认精确名字，pid 仍存活一律跳过。
    """
    me = os.getpid()
    swept = 0
    try:
        children = list(Path(tempfile.gettempdir()).iterdir())
    except Exception:
        return 0
    for child in children:
        m = _DROP_DIR_RE.match(child.name)
        if not m or not child.is_dir():
            continue
        pid = int(m.group(1))
        if pid == me or _pid_alive(pid):
            continue
        shutil.rmtree(str(child), ignore_errors=True)
        if not child.exists():
            swept += 1
    return swept


atexit.register(_sweep_run_dirs)
atexit.register(_sweep_drop_dirs)


def _terminate_all_jobs_on_exit() -> None:
    """进程退出前清掉所有在跑的外部工具进程树（whisper / ffmpeg / 转换器）。

    Electron 关窗时会在 2 秒后强杀后端进程树，正常退出时由 atexit 兜底；
    --no-browser 手动调试、看门狗退出等路径也走这里。任务对象的 children
    由各 Job 自行登记，terminate_children 内部已按进程树终止。
    """
    for job in (_JOB, _AUDIO_JOB, _VIDEO_JOB, _UPDATE_JOB):
        try:
            if job is not None:
                job.terminate_children()
        except Exception:
            pass
    # S13：订阅调度线程随后端停止（daemon 属性是兜底，这里主动停更干净）
    try:
        subscription_scheduler.stop()
    except Exception:
        pass


def _on_exit_signal(signum, _frame) -> None:
    """把 SIGTERM/SIGINT 转成正常退出，让 atexit 的进程/目录清扫有机会执行。"""
    raise SystemExit(0)


for _sig in (getattr(signal, "SIGTERM", None), getattr(signal, "SIGINT", None)):
    if _sig is not None:
        try:
            signal.signal(_sig, _on_exit_signal)
        except (ValueError, OSError):
            pass  # 非主线程 / 平台不支持时忽略，不强求

atexit.register(_terminate_all_jobs_on_exit)


# v2.2.3：冻结态自我重入用的改名副本（缓存 + 清理）
_CLI_COPY_LOCK = threading.Lock()
_CLI_COPY_CACHE: dict[str, str] = {}
_CLI_COPIES: set[str] = set()


def _child_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONUTF8"] = "1"
    # v2.2.3：清掉 PyInstaller onefile 的**父进程复用**变量——
    # 它们会让子进程跳过解压去复用父进程的 _MEI 目录，windowed 模式下
    # 这条路径失败（子进程静默退出码 5）。清掉后子进程全新解压，正常工作。
    for _k in ("_MEIPASS2", "_PYI_PARENT_PROCESS_LEVEL",
               "_PYI_APPLICATION_HOME_DIR", "_PYI_ARCHIVE_FILE"):
        env.pop(_k, None)
    return env


def _cli_copy_path() -> Path:
    """冻结态：准备一份**改名**的 exe 副本用于自我重入（v2.2.3）。

    **为什么不能直接自重入**：PyInstaller 6.x 的 onefile（windowed）父进程
    在启动时会向子进程传 ``_MEIPASS2`` / ``_PYI_PARENT_PROCESS_LEVEL``，
    子进程据此**跳过解压、复用父进程的 _MEI 目录**。windowed 模式下这条
    复用路径会失败：子进程**立即退出码 5、且没有任何输出**——
    表现为「打包版点开始提取就报『extract.py 退出码 5：』」。
    实测：同名 exe 失败，**改名**的 exe 正常（bootloader 的归档校验对不上
    就会重新解压）。

    所以：把主 exe 复制成另一个文件名再执行，并清除那几个环境变量
    （见 :func:`_child_env`），让子进程走**全新解压**的正常路径。
    副本按「exe 路径 + 大小 + mtime」缓存，避免每个任务都复制 10MB。
    """
    src = Path(sys.executable)
    try:
        st = src.stat()
    except OSError:
        return src
    key = "%s|%s|%s" % (src, st.st_size, int(st.st_mtime))
    with _CLI_COPY_LOCK:
        cached = _CLI_COPY_CACHE.get(key)
        if cached and Path(cached).is_file():
            return Path(cached)
        try:
            import hashlib
            digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
            target = Path(tempfile.gettempdir()) / ("jinghe-cli-%s.exe" % digest)
            if not target.is_file():
                tmp = target.with_name(target.name + ".tmp")
                shutil.copy2(str(src), str(tmp))
                os.replace(str(tmp), str(target))
                _CLI_COPIES.add(str(target))
            _CLI_COPY_CACHE[key] = str(target)
            return target
        except Exception:
            return src


def _sweep_cli_copies() -> None:
    """兜底清理临时副本（正常退出 / atexit）。"""
    for item in list(_CLI_COPIES):
        try:
            os.remove(item)
        except OSError:
            pass
    _CLI_COPIES.clear()


atexit.register(_sweep_cli_copies)  # v2.2.3：冻结态自我重入的改名副本


def _extract_cmd(extra: list[str]) -> list[str]:
    """冻结后用 exe 自我重入 --cli（onefile 没有独立解释器）；源码用当前解释器跑 extract.py。

    v2.2.3：冻结态改走**改名副本**（见 :func:`_cli_copy_path`）——
    同名自重入在 onefile+windowed 下会以退出码 5 静默失败，打包版
    完全无法提取文件；改名 + 清除复用环境变量后子进程全新解压，正常工作。
    副本不存在时回退旧行为（不至于彻底不可用）。
    """
    if getattr(sys, "frozen", False):
        exe = _cli_copy_path()
        if exe.name.lower().endswith(".exe") and exe.is_file():
            return [str(exe), "--cli"] + list(extra)
        return [sys.executable, "--cli"] + list(extra)
    cmd = [sys.executable, "-u", str(EXTRACT)]
    if VENDOR_SCRIPT.is_file():
        cmd += ["--skill-script", str(VENDOR_SCRIPT)]
    return cmd + list(extra)


def _popen_kwargs(enc_dir: Path | None = None) -> dict:
    env = _child_env()
    if enc_dir is not None:
        env["JINGHE_ENCDIR"] = str(enc_dir)
    kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "bufsize": 1,
        "env": env,
    }
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
    return kwargs


# --------------------------------------------------------------------------- #
# extract.py 能力探测（--version / --progress 可能尚未提供）
# --------------------------------------------------------------------------- #
_CAP_LOCK = threading.Lock()
_CAP: dict | None = None
_CONVERTER = ""


def capabilities() -> dict:
    global _CAP
    with _CAP_LOCK:
        if _CAP is not None:
            return _CAP
        cap = {"version": "unknown", "progress": False}
        try:
            probe = subprocess.run(
                _extract_cmd(["--help"]),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                env=_child_env(),
                **(dict(creationflags=CREATE_NO_WINDOW) if os.name == "nt" else {}),
            )
            text = (probe.stdout or "") + (probe.stderr or "")
            if probe.returncode != 0:
                _append_log("[WARN] 能力探测子进程退出码 %s｜cmd=%r｜输出=%r"
                            % (probe.returncode, _extract_cmd(["--help"]),
                               (text or "")[:200]))
            cap["progress"] = "--progress" in text
            if "--version" in text:
                vp = subprocess.run(
                    _extract_cmd(["--version"]),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                    env=_child_env(),
                    **(dict(creationflags=CREATE_NO_WINDOW) if os.name == "nt" else {}),
                )
                if vp.returncode == 0 and (vp.stdout or "").strip():
                    cap["version"] = (vp.stdout or "").strip().splitlines()[0].strip()
        except Exception as exc:
            # v2.2.3 诊断：此前 except: pass 把探测失败**静默吞掉**，
            # 导致「打包后无法提取」这类问题在日志里毫无痕迹。
            _append_log("[WARN] 能力探测失败：%r" % (exc,))
        _CAP = cap
        return cap


# --------------------------------------------------------------------------- #
# 任务与事件队列
# --------------------------------------------------------------------------- #
class Job:
    def __init__(self, inputs: list[str], outdir: str) -> None:
        self.inputs = list(inputs)
        # self.input 保留为「单值视图」：多选时为空串，既有 _api_state / 摘要引用不断
        self.input = self.inputs[0] if len(self.inputs) == 1 else ""
        self.outdir = outdir
        self.events: list[dict] = []
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        # 任务线程句柄：供 _reap_dead_job() 判断线程是否已退出（僵尸 job 兜底）
        self.thread: threading.Thread | None = None
        self.running = True
        self.cancelled = False
        self.state = "running"
        self.summary: dict | None = None
        self.error: str | None = None
        self.rc: int | None = None
        self.started = time.time()
        self.total = 0
        self.current = 0
        self.current_name = ""
        self.converter = ""
        self.success: int | None = None
        self.candidates: int | None = None
        self.empty: int | None = None
        self.no_heading: int | None = None
        # ---- S1 长任务框架：超时 / 外部工具子进程 / 独立产物区 ----
        self.deadline: float | None = None
        self.timed_out = False
        self.children: list = []
        self._children_lock = threading.Lock()

    def register_child(self, proc):
        """登记外部工具子进程；取消 / 超时必须一并终止，不能只杀主进程。"""
        with self._children_lock:
            self.children.append(proc)
        return proc

    def terminate_children(self) -> int:
        """终止所有已登记且仍在运行的外部子进程，返回实际终止个数。

        S3 补强：whisper CLI 会再派生 ffmpeg，单杀外壳会留下孤儿进程继续
        占用 CPU 与临时目录。对真实 Popen 追加进程树终止；测试里的
        MagicMock 仍只走上面的单进程分支，既有断言不受影响。
        """
        with self._children_lock:
            kids = list(self.children)
        killed = 0
        for proc in kids:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    killed += 1
            except Exception:
                pass
        for proc in kids:
            media_tools.terminate_process_tree(proc)
        return killed

    def add(self, etype: str, text: str, progress: float | None = None,
            raw: str | None = None, **extra) -> dict:
        with self.lock:
            ev: dict = {"i": len(self.events) + 1, "type": etype, "text": text}
            if progress is not None:
                ev["progress"] = round(float(progress), 4)
            if raw is not None:
                ev["raw"] = raw
            ev.update(extra)
            self.events.append(ev)
            return ev


_JOB: Job | None = None
_JOB_LOCK = threading.Lock()
# v2.1.7：页级并发数（一次 OCR 批次内所有文件共用同一值）。
# v2.1.8 修正：**不能用 threading.local**——调度器在主线程设置，而
# ThreadPoolExecutor 的 worker 线程读不到，导致多文件场景页级并发
# 静默退化为 1（真机验证过）。改成普通对象，所有线程共享同一批次的
# 设置；批次内不同文件的 jobs 本来就应一致。
_OCR_JOBS = types.SimpleNamespace(jobs=1)
_LAST_INPUT = ""
_LAST_INPUTS: list[str] = []
_LAST_OUTDIR = ""

# v1.0.6：软件**实际写过产物**的目录集合 = 知识库路径围栏的语义真源。
# S9 设计文档写的是「只接受知识库数据目录与**产物目录**下的路径」——
# 「产物目录」= 软件往里写过东西的目录，而不是用户随手填的任意路径。
# 这里在每个写产物的端点记录 outdir，使合法根自动等于「软件写过产物的目录」。
_WRITTEN_OUTDIRS: set[str] = set()


def _note_outdir(raw: str) -> str:
    """记录本次写产物的目录（合法根来源），返回规范化路径；失败返回空串。"""
    s = str(raw or "").strip()
    if not s:
        return ""
    try:
        p = str(Path(s).expanduser().resolve())
    except (OSError, ValueError):
        return ""
    _WRITTEN_OUTDIRS.add(p)
    return p


def _kb_allowed_roots() -> list[str]:
    """知识库入库 / 回跳原文的**路径围栏**：只放行「软件自己会写产物的地方」。

    v1.0.6 修复（用户 2026-11-20 复盘实测：默认配置下入库 100% 失败）：
    旧实现写死 ``[KB_DIR, os.getcwd()]``——只放行知识库目录与**进程工作目录**，
    而软件默认输出目录是 ``%TEMP%\\jinghe-out``（或桌面），两者都不在围栏内，
    于是「入库当前产物」必然返回「路径不在允许范围内」。

    S9 设计文档的本意是放行「**产物目录**」，实现却成了 cwd——只在用户
    恰好把产物放进 exe 同目录时才偶然重合。

    这里改为显式枚举**软件自己会写产物的合法根**：知识库目录、默认输出
    目录、桌面、用户自定义输出目录、上次运行输出目录。仍是白名单收敛，
    **不放开放任意路径**（保住原安全意图）。
    """
    roots: list[str] = [str(KB_DIR), str(DEFAULT_OUTDIR), str(DEFAULT_DESKTOP)]
    if _LAST_OUTDIR:
        roots.append(_LAST_OUTDIR)
    # 软件**实际写过产物**的目录——这才是 S9 文档说的「产物目录」。
    # 用户在首页改了输出目录并跑过任一能力后，该目录即被记录在此。
    roots.extend(sorted(_WRITTEN_OUTDIRS))
    try:
        cfg = _load_settings()
        custom = str(cfg.get("default_outdir") or "").strip()
        if custom:
            roots.append(custom)
    except Exception:
        pass  # 设置读不到时用默认集合，不因此拒绝入库
    out: list[str] = []
    for r in roots:
        if r and r not in out:
            out.append(r)
    return out

# S3 音频转写任务：与阶段 1 提取任务 _JOB 分开持有，避免污染 /api/progress
# 的事件队列与件数对账；仍复用同一个 Job 类（事件总线 / 子进程登记 / 超时）。
_AUDIO_JOB: Job | None = None
_AUDIO_LOCK = threading.Lock()

# S4 视频提取任务：与 _JOB（阶段 1）/ _AUDIO_JOB（S3）三者互不相交，
# 各自独立事件队列，绝不污染 /api/progress 与 md/ 件数对账。
_VIDEO_JOB: Job | None = None
_VIDEO_LOCK = threading.Lock()

# v0.4.8 自更新任务：与 _JOB（阶段 1）/_AUDIO_JOB（S3）/_VIDEO_JOB（S4）
# 四者互不相交，事件队列独立，绝不污染 /api/progress 与 md 件数对账。
_UPDATE_JOB: Job | None = None
_UPDATE_LOCK = threading.Lock()

# 安装条件探测带缓存：install_plan() 会试写临时文件判断目录可写，
# 而 /api/state 是 400ms 高频轮询——不缓存就会疯狂造/删探针文件。
_UPDATE_PLAN_CACHE: tuple[float, dict] | None = None
_UPDATE_PLAN_TTL = 60.0

# /api/state 是 400ms 高频轮询端点；platform.platform() 单次约 0.8ms
# （实测，比 python_version 慢 200 倍），而它在进程生命周期内恒定不变。
# 缓存一次，避免每次轮询都让内核做一遍系统版本探测。
_PLATFORM_LABEL: str | None = None


def _platform_label() -> str:
    global _PLATFORM_LABEL
    if _PLATFORM_LABEL is None:
        _PLATFORM_LABEL = platform.platform()
    return _PLATFORM_LABEL



def _list_artifacts(outdir: str) -> dict:
    """列出本次产物清单：阶段 1 的 md + derived/ 下的后处理产物。

    v1.0.8（T3 接线）：精读 / 修订此前必须**手填路径**，而阶段 1 产物名是
    ``NNN-<stem>.md`` 这种**序号名**，序号会随批次漂移（旧路径下一轮可能
    指向别的文件），手填既费事又易错。本端点给出当前批次的真实产物清单，
    供前端下拉直接选，消掉手填环节。

    安全：目录必须落在**软件写过产物的目录**（同一白名单），只读枚举，
    不写任何东西。
    """
    roots = _kb_allowed_roots()
    raw = str(outdir or "").strip()
    if not raw:
        raw = _LAST_OUTDIR or str(DEFAULT_OUTDIR)
    try:
        root = Path(raw).expanduser().resolve()
    except (OSError, ValueError):
        return {"ok": False, "error": "路径无效"}
    if not any(kb._is_within(root, Path(r)) for r in roots):
        return {"ok": False, "error": "路径不在允许范围内", "dir": str(root)}
    if not root.is_dir():
        return {"ok": False, "error": "产物目录不存在", "dir": str(root)}

    md_items = []
    md_dir = root / "md"
    if md_dir.is_dir():
        for f in sorted(md_dir.glob("*.md")):
            md_items.append({"path": str(f), "name": f.name,
                             "size": f.stat().st_size})
    derived_items = []
    d_dir = media_runtime.derived_dir(root)
    if d_dir.is_dir():
        for f in sorted(d_dir.iterdir()):
            if f.is_file():
                derived_items.append({"path": str(f), "name": f.name,
                                      "size": f.stat().st_size})
    return {
        "ok": True,
        "dir": str(root),
        "md": md_items,
        "derived": derived_items,
        "count": len(md_items) + len(derived_items),
    }


def _list_artifact_history() -> dict:
    """T4 产物中心：跨批次统一索引——列出所有历史产物批次。

    与 :func:`_list_artifacts`（只看当前 outdir）不同，本函数扫描
    ``_kb_allowed_roots()`` 围栏内每个根及其一级子目录，凡含 ``md/*.md``
    或 ``MERGED.md`` 的目录即算一个「产物批次」，汇总成历史索引。

    设计约束（不可破）：
    - 只读枚举，绝不写/删任何文件；
    - 复用 ``_kb_allowed_roots()`` 白名单 + ``kb._is_within`` 双重围栏，
      **不放宽** /api/open 白名单（v0.4.0 刻意堵死任意路径打开的成果）；
    - 不碰冻结的 extract.py 内核与阶段 1 对账口径；
    - 每批返回路径/名称/修改时间/md 数/derived 数/总字节，按时间倒序。
    """
    roots = _kb_allowed_roots()
    seen: set[str] = set()
    batches: list[dict] = []
    for base in roots:
        try:
            root = Path(base).expanduser().resolve()
        except (OSError, ValueError):
            continue
        if not root.is_dir():
            continue
        # 根本身 + 一级子目录都可能承载产物（默认 out-<日期-时分> 是子目录）
        candidates = [root]
        try:
            candidates.extend(p for p in root.iterdir() if p.is_dir())
        except OSError:
            pass
        for cand in candidates:
            try:
                cand = cand.resolve()
            except (OSError, ValueError):
                continue
            key = str(cand).lower()
            if key in seen:
                continue
            # 双重围栏：必须在某个合法根内
            if not any(kb._is_within(cand, Path(r)) for r in roots):
                continue
            md_dir = cand / "md"
            md_files = (sorted(md_dir.glob("*.md"))
                        if md_dir.is_dir() else [])
            has_merged = (cand / MERGED_NAME).is_file()
            if not md_files and not has_merged:
                continue
            d_dir = media_runtime.derived_dir(cand)
            derived = ([p for p in d_dir.iterdir() if p.is_file()]
                       if d_dir.is_dir() else [])
            try:
                mtime = cand.stat().st_mtime
            except OSError:
                mtime = 0.0
            size = 0
            for f in list(md_files) + list(derived):
                try:
                    size += f.stat().st_size
                except OSError:
                    pass
            if has_merged:
                try:
                    size += (cand / MERGED_NAME).stat().st_size
                except OSError:
                    pass
            seen.add(key)
            batches.append({
                "path": str(cand),
                "name": cand.name,
                "mtime": mtime,
                "md_count": len(md_files),
                "derived_count": len(derived),
                "has_merged": has_merged,
                "size": size,
            })
    batches.sort(key=lambda b: b["mtime"], reverse=True)
    return {
        "ok": True,
        "batches": batches,
        "count": len(batches),
    }


def _pipeline_finish(outdir: str, refine: bool = True,
                     ingest: bool = True) -> dict:
    """v1.5.0 一键流水线（S9 §3.3）：对已完成提取的产物做「提纯 → 入库」。

    设计约束（不破冻结契约）：
    - 不重复实现提取——只处理已完成的产物目录（前端 doRun 成功后调用）；
    - 提纯复用订阅同一套引擎 ``subscription_engine.default_iterate_fn``
      （抽取式、原文原句、可逐字回溯、零依赖离线）；
    - 入库复用 ``kb.ingest_md``（content_hash 幂等去重）；
    - 路径全程走 ``_kb_allowed_roots()`` 围栏，不放宽任何打开白名单；
    - 提纯失败如实降级（用原始 md 入库），绝不因提纯失败丢内容。

    :param outdir: 已提取完成的产物目录
    :param refine: 是否先提纯（默认 True）
    :param ingest: 是否入库（默认 True）
    """
    roots = _kb_allowed_roots()
    raw = str(outdir or "").strip() or _LAST_OUTDIR
    try:
        root = Path(raw).expanduser().resolve()
    except (OSError, ValueError):
        return {"ok": False, "error": "路径无效"}
    if not any(kb._is_within(root, Path(r)) for r in roots):
        return {"ok": False, "error": "路径不在允许范围内", "dir": str(root)}
    md_dir = root / "md"
    if not md_dir.is_dir():
        return {"ok": False, "error": "产物目录内没有 md/ 子目录", "dir": str(root)}
    sources = sorted(md_dir.glob("*.md"))
    if not sources:
        return {"ok": False, "error": "产物目录内没有 md 文件", "dir": str(root)}

    from subs.subscription_engine import default_iterate_fn

    refined: list[str] = []
    refine_failed: list[dict] = []
    to_ingest: list[Path] = []
    for md in sources:
        target = to_ingest
        if refine:
            # 已是提纯产物（.refine.md）不再重复提纯
            if md.name.endswith(".refine.md"):
                to_ingest.append(md)
                continue
            try:
                # v2.1.6：显式传产物根，提纯产物落 out/derived/——
                # 过去落 src.parent（即 out/md/），污染了冻结对账盘。
                p = default_iterate_fn(md, 1, outdir=root)
                refined.append(str(p))
                to_ingest.append(p)
            except Exception as exc:  # noqa: BLE001 - 提纯失败降级回原文
                refine_failed.append({"file": md.name, "error": str(exc)})
                to_ingest.append(md)   # 降级：用原始 md 入库，绝不丢内容
        else:
            to_ingest.append(md)

    ingested = 0
    ingest_failed: list[dict] = []
    if ingest:
        for p in to_ingest:
            res = kb.ingest_md(KB_DIR, str(p), include_ai=False,
                               allowed_roots=roots)
            if res.get("ok"):
                ingested += int(res.get("added", 0))
            else:
                ingest_failed.append({"file": p.name,
                                      "error": res.get("error", "入库失败")})

    return {
        "ok": True,
        "dir": str(root),
        "sources": len(sources),
        "refined": len(refined),
        "refine_failed": refine_failed,
        "ingested": ingested,
        "ingest_failed": ingest_failed,
    }


def _update_plan() -> dict:
    """带 TTL 缓存的安装条件探测结果。"""
    global _UPDATE_PLAN_CACHE
    now = time.time()
    if (_UPDATE_PLAN_CACHE is not None
            and now - _UPDATE_PLAN_CACHE[0] < _UPDATE_PLAN_TTL):
        return _UPDATE_PLAN_CACHE[1]
    try:
        plan = self_update.install_plan()
    except Exception as exc:
        plan = {"ok": False, "reason": "安装条件探测失败：%s" % exc}
    _UPDATE_PLAN_CACHE = (now, plan)
    return plan


def start_job_watchdog(job: Job, timeout_sec: float) -> threading.Event | None:
    """S1：给长任务挂超时看门狗，到点取消任务并终止主 / 外部子进程。

    返回 ``stop`` 事件；调用方必须在任务 ``finally`` 里 ``set()``，避免
    任务已结束仍被误判超时。阶段 1 提取任务**不挂**看门狗，行为零变化；
    S3/S4/S5 的长耗时转写与链接任务才需要它。
    """
    if timeout_sec <= 0:
        return None
    stop = threading.Event()
    job.deadline = time.time() + float(timeout_sec)

    def _watch() -> None:
        if stop.wait(timeout_sec):
            return
        with job.lock:
            still_running = job.running
        if not still_running:
            return
        job.timed_out = True
        job.cancelled = True
        job.terminate_children()
        proc = job.proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        job.add("log", "任务超时（%.0fs），已取消并终止外部工具进程"
                % timeout_sec)

    threading.Thread(target=_watch, name="jinghe-job-watchdog",
                     daemon=True).start()
    return stop


# ---- 桌面端「关窗即退」：页面心跳 + 看门狗 --------------------------------
# 页面每 2 秒打一次 /api/heartbeat；窗口被关闭后心跳停止。看门狗在宽限期
# 内没见到心跳且没有任务在跑，就让 serve_forever 退出、进程随之结束——
# 桌面软件的直觉是「关了窗口程序就该退」，而不是留一个无界面的后台进程。
# 宽限期取 90s：Edge 最小化超过 5 分钟会把页面定时器节流到约 1 次/分钟，
# 60s < 90s 保证最小化不会被误判为关窗。
_LAST_SEEN = time.time()
_SEEN_LOCK = threading.Lock()
HEARTBEAT_GRACE = 90.0   # 无心跳宽限期（秒，可被设置项覆盖）
HEARTBEAT_CHECK = 15.0   # 看门狗巡检周期（秒）

# ---- 设置项：本地持久化 ---------------------------------------------------
# 桌面软件的设置必须活过进程重启，所以落盘到 %LOCALAPPDATA%\Jinghe\settings.json。
# 全部设置都在本机，不上传任何数据。
SETTINGS_FILE = LOG_DIR / "settings.json"
DEFAULT_SETTINGS = {
    # v1.6.4：界面语言，zh / en；默认中文。第一步只作用于导航按钮与页头
    "lang": "zh",
    # v1.7.0：界面主题，light / dark；默认浅色。后端只做白名单归一化，
    # 真正的 CSS 变量覆写在 ui/app.css 的 html[data-theme="dark"] 层。
    "theme": "light",
    "auto_exit": True,           # 关闭窗口后自动退出
    "exit_grace_seconds": 90,    # 自动退出宽限期（秒）
    "remember_paths": True,      # 记住上次的输入/输出路径
    # 默认输入/输出路径：都指向当前用户桌面（固定路径，不套随机子目录，
    # 从根上消除「文件夹不存在」的提醒）。用户可在设置里改成任意文件夹；
    # 清空保存则回退到后端下发的 TEMP/jinghe-out 兜底（test_68 契约）。
    "default_indir": str(DEFAULT_DESKTOP),
    "default_outdir": str(DEFAULT_DESKTOP),
    # v1.6.3：后台静默补齐缺失组件。**默认 False**——客户安装后行为
    # 完全不变（仍须手动点「启用」）；仅测试/显式授权场景才打开。
    "auto_install_components": False,
    # v1.7.3：首次启动组件向导是否已处理。默认 False → 前端首次启动弹一次
    # 「一键勾选轻量组件」引导；用户点「安装选中」或「跳过」后写 True，
    # 之后不再弹。只为减少操作步骤，不改变「绝不主动下载」红线——
    # 向导里的安装仍逐一走用户点击 → install() → 令牌。
    "component_setup_done": False,
    # v2.2.5：可调参数（OCR 倍率 / 阈值 / 超时 / 页级并行）。
    # 此前只能经 JINGHE_* 环境变量改；现在 GUI 也能改。
    # 空 dict = 全部用 tuning 模块的默认值。
    # 优先级：**环境变量 > 界面设置**（见 tuning.apply_overrides）。
    "tuning": {},
}
_SETTINGS_LOCK = threading.Lock()
_SETTINGS_CACHE: dict | None = None


def _validate_settings(data: object) -> dict:
    """把外部输入收敛成合法设置：非法值退回默认，绝不因脏数据崩掉。"""
    out = dict(DEFAULT_SETTINGS)
    if not isinstance(data, dict):
        return out
    if "lang" in data:
        out["lang"] = "en" if str(data["lang"]).strip().lower() == "en" else "zh"
    if "theme" in data:
        out["theme"] = "dark" if str(data["theme"]).strip().lower() == "dark" else "light"
    for key in ("auto_exit", "remember_paths", "auto_install_components",
                "component_setup_done"):
        if key in data:
            out[key] = bool(data[key])
    if "exit_grace_seconds" in data:
        try:
            val = int(data["exit_grace_seconds"])
        except (TypeError, ValueError):
            val = int(DEFAULT_SETTINGS["exit_grace_seconds"])
        out["exit_grace_seconds"] = max(30, min(600, val))
    if "default_outdir" in data:
        val = data["default_outdir"]
        out["default_outdir"] = val.strip() if isinstance(val, str) else ""
    if "default_indir" in data:
        val = data["default_indir"]
        out["default_indir"] = val.strip() if isinstance(val, str) else ""
    # v2.2.5：可调参数段——收敛到合法区间（越界/非法 → 默认值）
    if "tuning" in data:
        raw = data["tuning"]
        if isinstance(raw, dict):
            vals = {}
            for name in tuning._DEFAULTS:
                if name in raw:
                    try:
                        vals[name] = tuning.normalize(name, raw[name])
                    except KeyError:
                        continue
            if "page_parallel" in raw:
                flag = str(raw["page_parallel"]).strip().lower()
                vals["page_parallel"] = flag if flag in (
                    "1", "true", "on", "yes", "0", "false", "off", "no") else ""
            out["tuning"] = vals
    return out


def _load_settings() -> dict:
    """读取设置（带缓存）。文件损坏或缺失时静默回退默认值。"""
    global _SETTINGS_CACHE
    with _SETTINGS_LOCK:
        if _SETTINGS_CACHE is not None:
            return dict(_SETTINGS_CACHE)
        data: dict = {}
        try:
            if SETTINGS_FILE.is_file():
                raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    data = raw
        except (OSError, ValueError) as exc:
            _append_log("[WARN] 读取设置文件失败，按默认设置启动：%r" % (exc,))
        _SETTINGS_CACHE = _validate_settings(data)
        return dict(_SETTINGS_CACHE)


def _save_settings(data: object) -> dict:
    """保存设置：先写临时文件再原子替换，避免写一半损坏配置。"""
    global _SETTINGS_CACHE
    clean = _validate_settings(data)
    with _SETTINGS_LOCK:
        _SETTINGS_CACHE = clean
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            tmp = SETTINGS_FILE.with_name(SETTINGS_FILE.name + ".tmp")
            tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2),
                           encoding="utf-8")
            tmp.replace(SETTINGS_FILE)
        except OSError as exc:
            _append_log("[ERROR] 保存设置失败：%r" % (exc,))
    return dict(clean)


def _apply_tuning_settings(*, override_env: bool = False) -> dict:
    """把设置里的可调参数注入环境变量（v2.2.5）。

    ``override_env=False`` 用于启动：只在环境变量未设置时应用界面值，
    保住「用户显式设的 JINGHE_* 优先」的直觉。
    ``override_env=True`` 用于用户刚在界面点保存：以界面值为准。
    """
    settings = _load_settings()
    vals = settings.get("tuning") or {}
    if not isinstance(vals, dict) or not vals:
        return {}
    applied = tuning.apply_overrides(vals, override_env=override_env)
    if applied:
        _append_log("[INFO] 可调参数已应用：%s" % (
            ", ".join("%s=%s" % (k, applied[k]) for k in sorted(applied)),))
    return applied


def _touch_heartbeat() -> None:
    global _LAST_SEEN
    with _SEEN_LOCK:
        _LAST_SEEN = time.time()


def _qs_since(qs: dict, default: int = 0) -> int:
    """解析增量轮询的 since 参数；非法值回退 default。

    v2.0.5：do_GET 里 7 个状态端点各写一遍相同 try/except，抽成单一实现，
    行为完全一致（int 转换失败 → 0）。
    """
    try:
        return int((qs.get("since") or [str(default)])[0])
    except (TypeError, ValueError):
        return default


def _qs_refresh(qs: dict) -> bool:
    """解析 refresh 开关：仅 1/true/yes 视为真（大小写敏感，与原逻辑一致）。"""
    return (qs.get("refresh") or ["0"])[0] in ("1", "true", "yes")


def _start_window_watchdog(httpd: ThreadingHTTPServer) -> None:
    """仅「打开过窗口」的实例启动看门狗；--no-browser（测试/手动）永不自动退出。"""

    def _watch() -> None:
        while True:
            time.sleep(HEARTBEAT_CHECK)
            # 每次巡检读一次设置：用户在「设置」页改完立即生效，无需重启
            cfg = _load_settings()
            if not cfg.get("auto_exit", True):
                continue
            try:
                grace = float(cfg.get("exit_grace_seconds") or HEARTBEAT_GRACE)
            except (TypeError, ValueError):
                grace = HEARTBEAT_GRACE
            with _SEEN_LOCK:
                idle = time.time() - _LAST_SEEN
            if idle <= grace:
                continue
            with _JOB_LOCK:
                job = _JOB
                running = bool(job and job.running)
            if running:
                # 任务运行中不打断；窗口若已关闭，任务结束后下一轮巡检再退出
                continue
            _append_log("[INFO] 窗口已关闭（%.0f 秒无心跳），精核自动退出" % idle)
            try:
                httpd.shutdown()  # 看门狗线程调用，serve_forever 会正常返回
            except Exception:
                _terminate_all_jobs_on_exit()  # os._exit 绕过 atexit，这里先清子进程
                os._exit(0)  # shutdown 失败也不能留死进程
            return

    threading.Thread(target=_watch, name="window-watchdog", daemon=True).start()


def _reap_dead_job() -> None:
    """僵尸 job 兜底：任务线程已退出但 running 仍为 true 时强制复位。

    正常路径由 _run_job_inner 的 finally 复位；这里只兜底「线程根本没跑起来」
    或「线程在 finally 之外崩溃」（如 _new_enc_dir 抛异常）导致的残留状态，
    避免 /api/state 与 /api/progress 永远返回 running=true 把前端锁死。
    与 _api_run 共用 _JOB_LOCK，保证不会在「_JOB 已赋值但线程尚未 start」
    的中间态把正常任务误判为僵尸；线程仍在运行或句柄缺失时一律不复位。
    """
    with _JOB_LOCK:
        job = _JOB
        if job is None or not job.running:
            return
        t = job.thread
        if t is None or t.is_alive():
            return
        with job.lock:
            job.running = False
            if job.state == "running":
                job.state = "failed"
    _append_log("[WARN] 任务线程已退出但状态未复位，已强制复位 running=false / state=failed")


def _norm_inputs(data: dict) -> list[str]:
    """请求体 → 输入路径列表：inputs 优先（去空白、去重、保序），否则回退单值 input。"""
    raw = data.get("inputs")
    out: list[str] = []
    seen: set[str] = set()
    if isinstance(raw, list):
        for value in raw:
            if not isinstance(value, str):
                continue
            path = value.strip()
            if not path:
                continue
            key = os.path.normcase(path)
            if key in seen:
                continue
            seen.add(key)
            out.append(path)
    if out:
        return out
    single = str(data.get("input") or "").strip()
    return [single] if single else []


def _input_args(inputs: list[str]) -> list[str]:
    """展开成 extract.py 的重复 -i 参数：["-i", a, "-i", b, ...]。"""
    args: list[str] = []
    for path in inputs:
        args += ["-i", path]
    return args


def _missing_text(missing: list[str]) -> str:
    """错误文案里最多列 3 个不存在路径，其余给出总数，避免长列表刷屏。"""
    shown = "、".join(missing[:3])
    if len(missing) > 3:
        shown += " 等 %d 项" % len(missing)
    return shown


PROGRESS_RE = re.compile(r"^\[PROGRESS\]\s+(\d+)\s*/\s*(\d+)\s*(.*)$")
DONE_RE = re.compile(
    r"^\[DONE\]\s*成功\s*(\d+)\s*/\s*候选\s*(\d+)\s*[；;]\s*空文件\s*(\d+)\s*[；;]\s*无标题层级\s*(\d+)"
)
CONV_RE = re.compile(r"^\[INFO\]\s*转换器来源:\s*(.+)$")
COUNT_RE = re.compile(
    r"盘点\s*(\d+)\s*个文件\s*->\s*文本类\s*(\d+)\s*/\s*富文档\s*(\d+)\s*/"
    r"\s*阶段3预留\s*(\d+)\s*/\s*需预处理\s*(\d+)\s*/\s*不支持\s*(\d+)"
)
ITEM_RE = re.compile(r"^\s+\[(文本类|富文档|阶段3预留|需预处理|不支持)\]\s+(.+?)\s*$")


def _build_summary(job: Job, elapsed: float) -> dict:
    outdir = Path(job.outdir)
    degraded: list[dict] = []
    deferred = 0
    legacy = 0
    unsupported = 0
    prov_success: int | None = None
    prov = outdir / "provenance.json"
    if prov.is_file():
        try:
            data = json.loads(prov.read_text(encoding="utf-8"))
            entries = data.get("entries") or []
            if isinstance(entries, list) and entries:
                for e in entries:
                    if not isinstance(e, dict):
                        continue
                    status = str(e.get("status") or "")
                    if status == "成功":
                        prov_success = (prov_success or 0) + 1
                    elif _is_out_of_scope(status):
                        # 本期范围外、从未尝试：不算降级，单独计数
                        if status.startswith(("阶段 3", "阶段3")):
                            deferred += 1
                        elif status.startswith("需预处理"):
                            legacy += 1
                        else:
                            unsupported += 1
                    else:
                        degraded.append({
                            "name": str(e.get("path") or ""),
                            "status": status,
                            "note": str(e.get("note") or ""),
                        })
        except Exception:
            pass

    verdict = ""
    log_file = outdir / "run.log"
    if log_file.is_file():
        try:
            for line in log_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("验收:"):
                    verdict = line[len("验收:"):].strip()
                elif line.startswith("- 转换器:") and not job.converter:
                    job.converter = line.split(":", 1)[1].strip()
        except Exception:
            pass

    md_dir = outdir / "md"
    produced = len(list(md_dir.glob("*.md"))) if md_dir.is_dir() else 0

    if job.success is not None:
        success = job.success
    elif prov_success is not None:
        success = prov_success
    else:
        # 取消/中断时还没有 provenance：按已落盘 md 估算，供「已产出（未完成）」展示
        success = produced
    if job.candidates is not None:
        candidates = job.candidates
    elif job.total:
        candidates = job.total
    else:
        candidates = success + len(degraded)
    return {
        "success": int(success),
        "candidates": int(candidates),
        "failed": max(int(candidates) - int(success), 0),
        "deferred": int(deferred),
        "legacy": int(legacy),
        "unsupported": int(unsupported),
        "produced": int(produced),
        "empty": int(job.empty or 0),
        "no_heading": int(job.no_heading or 0),
        "elapsed": round(elapsed, 1),
        "outdir": job.outdir,
        "converter": job.converter or _CONVERTER,
        "verdict": verdict,
        "degraded": degraded,
    }


def _is_out_of_scope(status: str) -> bool:
    """阶段 3 预留 / 需预处理 / 不支持：本期从未尝试，不属于「候选失败」。"""
    return status.startswith(("阶段 3", "阶段3", "需预处理", "不支持"))


# 冻结内核 extract.py 对文字层乱码 PDF 的降级文案里带着「markitdown /
# onnxruntime 崩溃」的归因，但真正的失败原因是 CID 子集字体的 ToUnicode
# 映射不完整——内核文案属于冻结范围，不在那里改。这里在 L4 后处理层识别
# 这类降级并给出准确诊断 + 行动指引（不篡改内核产出的清单文件）。
# v2.1.1：补「待安装依赖…属扫描件」这一路（内核 extract.py:1543-1545），
# 旧三词漏掉它，导致这类降级件不被 OCR 补救。
_OCR_RELATED_STATUS = ("需专用解析器", "需先 OCR", "疑似扫描件", "属扫描件")


def _ocr_degraded_names(outdir: str | Path) -> set[str]:
    """从 provenance.json 找出「文字层不可用、适合 OCR 补救」的 PDF 文件名。

    只读 provenance（阶段 1 对账真源），不写任何文件——遵守冻结内核
    「新产物不写 out/md/*.md」与「不污染对账」两条不变量。
    """
    names: set[str] = set()
    prov = Path(outdir) / "provenance.json"
    if not prov.is_file():
        return names
    try:
        data = json.loads(prov.read_text(encoding="utf-8"))
    except Exception:
        return names
    for entry in data.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        status = str(entry.get("status") or "")
        if not any(kw in status for kw in _OCR_RELATED_STATUS):
            continue
        name = str(entry.get("path") or "")
        if name.lower().endswith(".pdf"):
            names.add(Path(name).name)
    return names


# v2.1.1：识别「内核判成功、但正文疑似 CID 乱码」的 PDF。
# 内核 0.6 门禁只返回 bool、provenance 不留分数，导致部分乱码件因已有 >40 字
# 产物被 OCR 的 skip 逻辑放过。这里在后处理层用更严的复核线找出它们，
# 只决定是否 force 重跑 OCR，不改内核状态、不写任何文件。
_REASONABLE_CHARS_RE = re.compile(
    r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef"
    r"\u2010-\u2027\u2030-\u205e\x20-\x7e\s]")
_LATIN1_FRAGMENT_RE = re.compile(r"[\u00a0-\u00ff]")
_SUSPICIOUS_RATIO = 0.85   # 后处理复核线（非内核门禁阈值）


def _ocr_suspicious_success_names(outdir: str | Path) -> set[str]:
    """从 provenance.json 找「status=成功但产物疑似乱码」的 PDF 文件名。

    只读 provenance 与已落盘的阶段 1 产物，绝不写文件（冻结契约）。
    Latin-1 碎片副条件抑制合法西文文档误伤。
    """
    names: set[str] = set()
    prov = Path(outdir) / "provenance.json"
    if not prov.is_file():
        return names
    try:
        data = json.loads(prov.read_text(encoding="utf-8"))
    except Exception:
        return names
    for entry in data.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("status") or "") not in ("成功", "成功（markitdown）"):
            continue
        rel_pdf = str(entry.get("path") or "")
        if not rel_pdf.lower().endswith(".pdf"):
            continue
        artifact = str(entry.get("artifact") or "")
        if not artifact:
            continue
        body_path = Path(outdir) / artifact
        if not body_path.is_file():
            continue
        try:
            body = re.sub(r"<!--.*?-->", " ",
                          body_path.read_text(encoding="utf-8", errors="replace"),
                          flags=re.S)
        except OSError:
            continue
        if len(body) < 40:
            continue
        good = len(_REASONABLE_CHARS_RE.findall(body))
        latin1 = len(_LATIN1_FRAGMENT_RE.findall(body))
        if (good / len(body) < _SUSPICIOUS_RATIO
                and latin1 / len(body) >= 0.02):
            names.add(Path(rel_pdf).name)
    return names


def _ocr_guidance(available: bool, reason: str = "") -> str:
    """给用户的准确诊断：真因是 CID 映射，不是 markitdown / onnxruntime。"""
    head = ("诊断：该 PDF 的文字层由 CID 子集字体编码且 ToUnicode 映射不完整，"
            "内置解析无法还原文字（与 markitdown / onnxruntime 无关）；"
            "软件已按规格拒绝产出乱码文件。")
    if available:
        return head + " 本机 OCR 组件可用，正在自动识别扫描页。"
    return (head + " 补救：请到「设置 · 组件」启用「扫描件 OCR」后重新提取；"
            + ("当前组件不可用（%s）。" % reason if reason else "当前组件不可用。"))


def _ocr_parallel_limit(paths: list[str]) -> int:
    """决定 OCR 并发路数：按 CPU 核数自动，上限 4；小批量不值得开多进程。

    每个 OCR 子进程会加载 RapidOCR 模型（约 200-400MB），并发过高会吃紧内存。
    策略：单文件串行；2 个及以上才并行，路数 = min(CPU 核数, 4, 文件数)。
    """
    if len(paths) < 2:
        return 1
    try:
        cores = os.cpu_count() or 1
    except Exception:
        cores = 1
    return max(1, min(cores, 4, len(paths)))


def _ocr_eta_minutes(pages: int, page_workers: int = 1) -> str:
    """估算 OCR 耗时（分钟），给用户一个可预期的量级。

    v2.2.7：实测基准（4 逻辑核 / rapidocr-onnxruntime）约 10～25 秒/页
    ——区间很宽，受磁盘、内存压力与页面复杂度影响。取这个区间并按页级
    并发折算，给出「约 X～Y 分钟」这种带量级的表述，避免用户看到
    「正在 OCR」却不知道要等多久（观感就是「点了没反应」）。
    """
    try:
        n = max(1, int(pages))
        w = max(1, int(page_workers or 1))
    except (TypeError, ValueError):
        return "若干分钟"
    lo = n * 10.0 / w / 60.0
    hi = n * 25.0 / w / 60.0
    if lo < 1:
        return "不到 1 分钟"
    return "约 %d～%d 分钟" % (max(1, int(lo)), max(1, int(hi) + 1))


def _ocr_page_hint(pdfs: list[str]) -> int:
    """估算待 OCR 文件的页数（用于决定页级并发是否划算）。

    只读 PDF 的页数目录（不渲染、不 OCR），代价极小；读不到就返回 0
    （未知）——调度器对未知页数按"预算给满"处理，同样安全。
    """
    try:
        import fitz  # pymupdf（可选组件，可能未安装）
    except Exception:
        return 0
    best = 0
    for src in pdfs[:4]:  # 抽样前几个即可，不必全扫
        try:
            with fitz.open(src) as doc:
                best = max(best, int(doc.page_count))
        except Exception:
            continue
    return best


def _ocr_one(src: str, outdir: str, force: bool) -> tuple[str, dict]:
    """单文件 OCR 包装：返回 (源文件名, 结果 dict)，异常也转成 dict 不外抛。

    v2.1.7：页级并发数经**线程局部**传入（``_OCR_JOBS``）——
    不能给本函数加第 4 个位置参数（既有断言锁死了调用字面量
    ``_ocr_one(src, job.outdir, force)``）。
    """
    name = Path(src).name
    try:
        jobs = getattr(_OCR_JOBS, "jobs", 1)
        # v2.1.8：进度回调经 pdf_ocr 的线程局部透传（_ocr_pdf_raw 同线程读写）
        pdf_ocr._JOBS.on_progress = getattr(_OCR_JOBS, "on_progress", None)
        try:
            return name, pdf_ocr.ocr_pdf_to_md(src, outdir, force=force,
                                                jobs=jobs)
        finally:
            pdf_ocr._JOBS.on_progress = None
    except Exception as exc:  # noqa: BLE001 - 单件失败不能拖垮整批
        return name, {"ok": False, "error": str(exc)}


def _make_ocr_progress_cb(job, name: str):
    """OCR 页级进度回调（节流：每 0.5s 或末页才发，避免刷屏）。

    事件类型用 ``ocr_progress`` 而非 ``progress``——后者被 test_app.py:673
    锁了计数/单调断言，不能混用。页数写进 text，**不放 total/current 字段**
    （会覆盖前端阶段 1 的 lastTotal，把完成文案变成页数）。
    """
    import time
    state = {"last_page": 0, "last_ts": 0.0}

    def cb(page: int, total: int) -> None:
        now = time.monotonic()
        if page <= 0 or page < state["last_page"]:
            return
        if page < total and now - state["last_ts"] < 0.5:
            return
        state["last_page"] = page
        state["last_ts"] = now
        job.add("ocr_progress", "OCR %s：第 %d/%d 页" % (name, page, total),
                raw="")
    return cb


def _log_ocr_result(job: "Job", name: str, res: dict) -> None:
    """把单件 OCR 结果写进任务日志（含置信度提示，线程安全由 Job.add 保证）。

    v2.1.0：质量报告（6 项指标验收 + 置信度分级）写进同一条日志，
    前端 appendEvent 自动渲染——不新增 UI 组件、不动产物对账盘。
    """
    if res.get("ok") and not res.get("skipped"):
        msg = "OCR 补充产物：%s（%s）" % (
            Path(res["path"]).name, res.get("state", ""))
        quality = res.get("quality") or {}
        level = quality.get("confidence_level")
        report = quality.get("report") or {}
        bits = []
        if level:
            bits.append("置信度 %s" % level)
        if report.get("可用"):
            bits.append("质量%s" % report.get("结论", ""))
            metrics = report.get("指标") or {}
            if metrics.get("验收") == "未通过":
                bad = [k for k in ("①控制字符/乱码", "②水印循环行", "⑥单字符碎片行")
                       if isinstance(metrics.get(k), int) and metrics[k] > 0]
                if bad:
                    bits.append("关注项：" + "、".join(bad))
        elif report.get("原因"):
            bits.append("质量检查不可用（%s）" % report["原因"])
        if bits:
            msg += " · " + "，".join(bits)
        job.add("log", msg, raw="")
    elif res.get("ok") and res.get("skipped"):
        pass   # 已有文本产物，无需补
    else:
        job.add("log", "OCR 未成功：%s（%s）" % (name, res.get("error", "")), raw="")


def _pdf_layout_sources(job: "Job") -> list[tuple[Path, Path]]:
    """找出本次任务里需要做版面后处理的 PDF 文本来源。

    返回 [(源 md, 对应 PDF 路径)]。优先 derived/ 下的 OCR 产物（质量更高、
    断行是物理换行），其次 out/md/ 下的阶段 1 PDF 产物。两者都只读，
    新产物另落 derived/，不污染阶段 1 对账。
    """
    outdir = Path(job.outdir or "")
    if not outdir.is_dir():
        return []
    pdfs = [Path(str(s)) for s in list(job.inputs or [])
            if str(s).lower().endswith(".pdf")]
    if not pdfs:
        return []
    sources: list[tuple[Path, Path]] = []
    derived = media_runtime.derived_dir(outdir)

    def norm(s: str) -> str:
        return "".join(c for c in s
                       if c.isalnum() or "\u4e00" <= c <= "\u9fff").lower()

    for pdf in pdfs:
        # OCR 产物命名：<stem>.md。实测 pdf_ocr.ocr_pdf_to_md() 写在 **outdir 根**
        # （不是 derived/）——早期只在 derived/ 找，导致扫描件/CID 降级件的主来源
        # 永远落空。两处都查，优先 outdir 根的精确同名产物。
        cand_root = outdir / (pdf.stem + ".md")
        cand_derived = derived / (pdf.stem + ".md")
        ocr_cand = cand_root if cand_root.is_file() else cand_derived
        if ocr_cand.is_file():
            sources.append((ocr_cand, pdf))
            continue
        # 阶段 1 产物：out/md/ 下按扫描顺序编号，且文件名做过清洗
        # （《》：→ _，前缀序号）——两边都归一化成「中文/字母数字」再比对。
        md_dir = outdir / "md"
        if md_dir.is_dir():
            pdf_key = norm(pdf.stem)
            matches = []
            for p in md_dir.glob("*.md"):
                md_key = norm(p.stem)
                # 严格匹配：清洗后完全相等，或「数字编号前缀 + 同名」。
                # 早期用子串包含会让 a.pdf 误匹配 a2.pdf 的产物（实测隐患）。
                stripped = re.sub(r"^\d+", "", md_key)
                if pdf_key and md_key and (md_key == pdf_key or stripped == pdf_key):
                    matches.append(p)
            if matches:
                sources.append((sorted(matches)[0], pdf))
    return sources


def _refine_toc(text: str, target: Path) -> dict:
    """提纯产物目录（v2.1.2）：核心知识点导航，按关键词聚类。

    纯后处理层只读计算，异常一律降级为「无目录」——绝不影响产物预览。
    """
    empty = {"ok": True, "mode": "none", "count": 0, "groups": [], "points": []}
    try:
        if target.suffix.lower() != ".md":
            return empty
        return toc.build_toc(text)
    except Exception:
        return empty


def _attach_cited_by(kb_dir, results: list) -> None:
    """给块列表标注「被哪些其它文档引用」（v2.2.0，就地修改 items）。

    一次查询取回整库引用关系，再按块 id 索引——避免逐块查询（N+1）。
    纯只读，不改库、不写文件。
    """
    if not results:
        return
    ids = [str((r or {}).get("id") or "") for r in results if isinstance(r, dict)]
    ids = [i for i in ids if i]
    mapping = backlinks.backlinks_map(kb_dir, ids)
    for r in results:
        if not isinstance(r, dict):
            continue
        r["cited_by"] = mapping.get(str(r.get("id") or ""), [])


def _pdf_paginate_postprocess(job: "Job") -> None:
    """PDF 真实页码定位（v2.2.2 · 规划 §3.2 后处理层）。

    阶段 1 的文字层 PDF 产物里，锚点的 ``page`` 取的是**块序号**
    （extract.py:546），而文字层 PDF 正文无 Markdown 标题 → 块恒为 1 →
    **page 恒为 1**。该值经知识库 locator 直达 UI，用户据此人工翻原书
    会翻错页。

    冻结内核不可改、``out/md/*.md`` 是冻结对账盘（契约 §1.7/§4.1），
    因此在**后处理层**把产物正文按 PDF 真实页边界重新切块，产出带
    ``page: 真实页码`` 的独立产物落 ``derived/``。

    诚实降级：页边界对不上（不同源/文本缺失）就不标页码、原样落盘，
    **绝不编造页码**——对齐 OCR 路径「定位失败不标锚点」。
    """
    try:
        sources = _pdf_layout_sources(job)
        if not sources:
            return
        outdir = Path(job.outdir or "")
        derived = media_runtime.ensure_derived(outdir)
        done = 0
        skipped = 0
        for src_md, pdf in sources:
            try:
                text = src_md.read_text(encoding="utf-8", errors="replace")
                if not text.strip():
                    continue
                # 只处理**阶段 1 的 PDF 产物**（其锚点带 page 键）；
                # OCR 产物自带真实 page_blocks，无需再切。
                if "page:" not in text:
                    skipped += 1
                    continue
                # v2.2.7：**优先用产物自带的块级锚点**（OCR 产物自带
                # 真实页码）——`paginate_body` 是拿 PDF 文字层去对齐正文，
                # OCR 正文与文字层不同源必然对不齐（实测报「无法对齐」）。
                info = pdf_paginate.blocks_from_existing_anchors(text)
                if not info.get("ok"):
                    info = pdf_paginate.paginate_body(
                        _strip_md_anchors(text), pdf)
                if not info["ok"]:
                    skipped += 1
                    job.add("log", "页码定位跳过：%s（%s）"
                            % (pdf.name, info["reason"]), raw="")
                    continue
                payload = pdf_paginate.render_paginated(text, pdf, info)
                if not payload:
                    skipped += 1
                    continue
                target = derived / (pdf.stem + "_逐页.md")
                if (target.is_file()
                        and target.read_text(encoding="utf-8",
                                             errors="replace") == payload):
                    done += 1
                    continue
                tmp = target.with_name(target.name + ".tmp")
                try:
                    tmp.write_text(payload, encoding="utf-8")
                    os.replace(tmp, target)
                finally:
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                done += 1
            except Exception as exc:  # 单件失败不影响整批
                job.add("log", "页码定位跳过：%s（%s）" % (pdf.name, exc), raw="")
        if done:
            job.add("log", "页码定位完成：%d 个 PDF 按真实页边界重建块%s"
                    % (done, ("（%d 个未对齐，保留原样）" % skipped) if skipped
                       else ""), raw="")
    except Exception as exc:
        # 任何异常都不影响主任务状态
        job.add("log", "页码定位后处理跳过：%s" % exc, raw="")


def _strip_md_anchors(text: str) -> str:
    """去掉产物里的锚点注释行，只留正文（页切分要按正文走）。"""
    out = []
    for line in (text or "").splitlines():
        if line.lstrip().startswith("<!--") and "anchor:" in line:
            continue
        out.append(line)
    return "\n".join(out)


def _pdf_layout_postprocess(job: "Job") -> None:
    """对 PDF 产物做「断行重连 + 目录层级还原」，产出独立 md 到 derived/。

    只在任务成功结束时调用；任何异常都只写日志，绝不影响主任务状态。
    幂等：目标已存在且内容一致时跳过。
    """
    try:
        sources = _pdf_layout_sources(job)
        if not sources:
            return
        outdir = Path(job.outdir or "")
        derived = media_runtime.ensure_derived(outdir)
        done = 0
        for src_md, pdf in sources:
            # 单件失败只影响这一件，不能中断整批（多 PDF 任务常见）。
            try:
                text = src_md.read_text(encoding="utf-8", errors="replace")
                reflowed, toc = pdf_layout.postprocess(text)
                if not reflowed.strip():
                    continue
                target = derived / (pdf.stem + "_目录与连贯.md")
                header = pdf_layout.render_toc(toc) if toc else ""
                payload = (
                    "<!-- source: %s | format: .pdf | layout: 断行重连+目录层级 | "
                    "generator: pdf_layout.py -->\n\n" % pdf.name
                    + header + "\n" + reflowed
                )
                if (target.is_file()
                        and target.read_text(encoding="utf-8",
                                             errors="replace") == payload):
                    continue
                tmp = target.with_name(target.name + ".tmp")
                try:
                    tmp.write_text(payload, encoding="utf-8")
                    os.replace(tmp, target)
                finally:
                    # 写盘/替换失败时清掉 .tmp，避免残留在 derived/ 被当产物列出
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                done += 1
                job.add("log", "版面后处理：%s（目录 %d 项，断行合并 %d 行）" % (
                    target.name, len(toc),
                    len(text.splitlines()) - len(reflowed.splitlines())), raw="")
            except Exception as exc:  # noqa: BLE001 - 单件异常不拖垮整批
                job.add("log", "版面后处理跳过（%s）：%s · %s" % (
                    pdf.name, type(exc).__name__, exc), raw="")
                continue
        if done:
            job.add("log", "PDF 版面后处理完成：%d 个产物（落 derived/，不参与阶段 1 对账）" % done,
                    raw="")
    except Exception as exc:  # noqa: BLE001 - 可选增强，绝不影响主任务
        job.add("log", "PDF 版面后处理跳过：%s" % exc, raw="")


def _clean_text_postprocess(job: "Job") -> None:
    """PDF 提取文本清洗（v2.2.6）：水印 / 重复 / 乱码 / 版权页 → 干净正文。

    用户裁决（2026-12-12）：剔除 ① 水印+重复+乱码碎片 ② 页眉页脚/CIP
    版权页/ISBN 行 ③ 只留正文章节；**彻底删除，不要剔除清单**。

    产物落 ``derived/<stem>_干净.md``——不动阶段 1 冻结对账盘
    ``out/md/*.md``，符合契约「新能力不写 out/md」。
    """
    try:
        import clean_extract  # noqa: F401 - media/ 在 pathex，冻结态可导入
    except ImportError as exc:
        job.add("log", "文本清洗跳过（模块缺失）：%s" % exc, raw="")
        return
    outdir = Path(job.outdir or "")
    md_dir = outdir / "md"
    if not md_dir.is_dir():
        return
    derived = media_runtime.ensure_derived(outdir)
    done = 0
    # v2.2.7：候选来源要含 **derived/ 的版面产物**（OCR 补全后的正文最全，
    # 实测 6,663 个中文词 vs 阶段 1 文字层的 190 个）。若只洗阶段 1 产物，
    # 清洗结果会是个**残缺**的正文——比不洗更误导。
    # 同一 stem 只保留**信息量最大**的那份（中文词多者胜）。
    cands: dict[str, Path] = {}
    for folder in (md_dir, derived):
        if not folder.is_dir():
            continue
        for src in sorted(folder.glob("*.md")):
            if src.name.endswith("_干净.md") or src.name.endswith("_逐页.md"):
                continue
            key = src.stem.replace("_目录与连贯", "").replace("_目录", "")
            try:
                txt = src.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            score = len(re.findall(r"[\u4e00-\u9fff]", txt))
            if key not in cands or score > cands[key][1]:
                cands[key] = (src, score)
    for src, _score in [cands[k] for k in sorted(cands)]:
        try:
            text = src.read_text(encoding="utf-8", errors="replace")
            # v2.2.6：识别两种 PDF 来源——阶段 1 文字层产物（src 注释带
            # ``format: .pdf``）与 OCR 产物（头注释 ``<!-- ocr: ... -->``）。
            # 此前只认前者，**OCR 路径的产物会漏掉清洗**——而打包版恰恰
            # 多走 OCR（缺码位多时触发）。
            is_pdf = ("format: .pdf" in text) or ("<!-- ocr:" in text)
            if "<!--" not in text or not is_pdf:
                continue
            # v2.2.7：**只有非锚点的注释进文件头**，块级锚点必须**留在原位**
            # （锚点紧贴它对应的正文，是块切分的前提）。此前把所有 `<!--`
            # 行都归入 header → 73 个锚点被堆到文件开头、正文全部落到
            # 最后一个锚点之后 → `parse_md_entries` 只解析出 1 条，
            # 知识库因此只剩一条碎片条目。
            _lines = text.split("\n")
            header = [ln for ln in _lines
                      if ln.startswith("<!--") and "anchor:" not in ln]
            body = "\n".join(ln for ln in _lines
                             if not (ln.startswith("<!--")
                                     and "anchor:" not in ln))
            cleaned = clean_extract.clean_extracted_text(body)
            # v2.2.7：写清洗标记——知识库入库时**优先选清洗过的产物**
            # （同锚点数时靠标记区分，否则会吃到未清洗那份）。
            if not any("<!-- cleaned:" in h for h in header):
                header.append("<!-- cleaned: v2.2.7 | 水印/版权页/乱码已剔除 -->")
            if len(cleaned.strip()) < 40:
                continue
            target = derived / (src.stem + "_干净.md")
            if (target.is_file()
                    and target.read_text(encoding="utf-8", errors="replace")
                    == "\n".join(header) + "\n\n" + cleaned):
                done += 1
                continue
            tmp = target.with_name(target.name + ".tmp")
            tmp.write_text("\n".join(header) + "\n\n" + cleaned,
                           encoding="utf-8")
            os.replace(str(tmp), str(target))
            done += 1
        except Exception as exc:  # noqa: BLE001 - 单件失败不拖垮整批
            job.add("log", "文本清洗跳过 %s：%s" % (src.name, exc), raw="")
    if done:
        job.add("log",
                "文本清洗完成：%d 个 PDF 产物（落 derived/，水印/版权页已剔除）"
                % done, raw="")


    try:
        sources = _pdf_layout_sources(job)
        if not sources:
            return
        outdir = Path(job.outdir or "")
        derived = media_runtime.ensure_derived(outdir)
        done = 0
        skipped = 0
        for src_md, pdf in sources:
            try:
                text = src_md.read_text(encoding="utf-8", errors="replace")
                if not text.strip():
                    continue
                # 只处理**阶段 1 的 PDF 产物**（其锚点带 page 键）；
                # OCR 产物自带真实 page_blocks，无需再切。
                if "page:" not in text:
                    skipped += 1
                    continue
                info = pdf_paginate.paginate_body(_strip_md_anchors(text), pdf)
                if not info["ok"]:
                    skipped += 1
                    job.add("log", "页码定位跳过：%s（%s）"
                            % (pdf.name, info["reason"]), raw="")
                    continue
                payload = pdf_paginate.render_paginated(text, pdf, info)
                if not payload:
                    skipped += 1
                    continue
                target = derived / (pdf.stem + "_逐页.md")
                if (target.is_file()
                        and target.read_text(encoding="utf-8",
                                             errors="replace") == payload):
                    done += 1
                    continue
                tmp = target.with_name(target.name + ".tmp")
                try:
                    tmp.write_text(payload, encoding="utf-8")
                    os.replace(tmp, target)
                finally:
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                done += 1
            except Exception as exc:  # 单件失败不影响整批
                job.add("log", "页码定位跳过：%s（%s）" % (pdf.name, exc), raw="")
        if done:
            job.add("log", "页码定位完成：%d 个 PDF 按真实页边界重建块%s"
                    % (done, ("（%d 个未对齐，保留原样）" % skipped) if skipped
                       else ""), raw="")
    except Exception as exc:
        # 任何异常都不影响主任务状态
        job.add("log", "页码定位后处理跳过：%s" % exc, raw="")


def _error_tail(lines: list[str]) -> str:
    for line in reversed(lines):
        if line.startswith("[ERROR]"):
            return line.strip()
    tail = [ln.strip() for ln in lines if ln.strip()][-3:]
    return " / ".join(tail)[:500]


def _run_job(job: Job) -> None:
    """每个任务独占一个编码副本目录，无论正常/失败/强杀都在 finally 清掉。"""
    enc_dir = _new_enc_dir()
    try:
        _run_job_inner(job, enc_dir)
    finally:
        _drop_enc_dir(enc_dir)


def _run_job_inner(job: Job, enc_dir: Path) -> None:
    # 整个任务体包在 try/finally 里：无论 _extract_cmd / capabilities /
    # _build_summary 等任何一步抛未捕获异常，都必须无条件复位 running，
    # 否则 daemon 线程崩溃后 /api/state 与 /api/progress 永远 running=true，
    # 前端按钮会被永久禁用（刷新后 init 又会重新锁死）。
    # 时序保持不变：本层 finally 先落地 running=false，_run_job 的 finally
    # 再清理编码副本目录（test_app.py 的强杀用例依赖这个先后顺序）。
    tail: list[str] = []
    try:
        cmd = _extract_cmd(_input_args(job.inputs) + ["-o", job.outdir])
        if capabilities()["progress"]:
            cmd.append("--progress")
        try:
            proc = subprocess.Popen(cmd, **_popen_kwargs(enc_dir))
            job.proc = proc
            if job.cancelled and proc.poll() is None:
                # 取消请求早于进程就绪：补一次终止，避免「已取消但仍在跑」
                proc.terminate()
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                if not line.strip():
                    continue
                m = PROGRESS_RE.match(line)
                if m:
                    cur, total = int(m.group(1)), int(m.group(2))
                    name = m.group(3).strip()
                    job.current, job.total, job.current_name = cur, total, name
                    job.add("progress", name or line,
                            progress=(cur / total if total else 0.0), raw=line,
                            current=cur, total=total)
                    continue
                m = DONE_RE.match(line)
                if m:
                    job.success = int(m.group(1))
                    job.candidates = int(m.group(2))
                    job.empty = int(m.group(3))
                    job.no_heading = int(m.group(4))
                    job.add("done", line, raw=line)
                    continue
                m = CONV_RE.match(line)
                if m:
                    job.converter = m.group(1).strip()
                tail.append(line)
                job.add("log", line, raw=line)
            rc = proc.wait()
            job.rc = rc
        except Exception as exc:  # 子进程都起不来
            rc = -1
            job.rc = rc
            msg = "无法启动 extract.py：%s" % exc
            job.add("log", msg, raw=msg)
            tail.append(msg)
            _log_error("提取任务-启动子进程", msg, exc)

        elapsed = time.time() - job.started
        job.summary = _build_summary(job, elapsed)
        if job.cancelled:
            job.state = "cancelled"
        elif rc != 0:
            job.state = "failed"
            job.error = "extract.py 退出码 %d：%s" % (rc, _error_tail(tail))
            job.add("log", job.error, raw=job.error)
        else:
            job.state = "done"
            # 可选 OCR 后处理（不碰冻结内核：内核只标注降级，这里负责补救与诊断）。
            # 组件可用 → 对 PDF 批量 OCR，并发路数按 CPU 核数自动（上限 4）：
            #   * 内核标记降级的 PDF（CID 乱码 / 疑似扫描件）用 force=True 强制重跑，
            #     修复「部分乱码但过 0.6 门禁、因已有 >40 字产物被跳过」的漏洞；
            #   * 其余 PDF 沿用「产物已存在则跳过」的旧行为。
            # 组件不可用 → 对降级的 PDF 给出准确诊断 + 引导（此前整段静默，用户
            # 只看到内核那句误导性的 onnxruntime 归因，不知道该去启用 OCR 组件）。
            try:
                ocr_st = pdf_ocr.status()
                degraded = _ocr_degraded_names(job.outdir)
                if ocr_st.get("available"):
                    # v2.1.1：内核「成功但疑似乱码」的件也强制重跑 OCR，
                    # 修复「部分乱码过 0.6 门禁、因已有 >40 字产物被跳过」。
                    degraded |= _ocr_suspicious_success_names(job.outdir)
                    pdfs = [str(s) for s in list(job.inputs or [])
                            if str(s).lower().endswith(".pdf")]
                    if pdfs:
                        # v2.1.7：两级并发调度——文件级（线程池，每路一个
                        # worker 子进程）× 页级（worker 内进程池）。
                        # 两者是**乘法**关系，必须在总预算内分配，否则
                        # 4 文件 × 4 页进程 = 16 个进程（每个还带一份
                        # OCR 模型）会把机器打爆。
                        page_hint = _ocr_page_hint(pdfs)
                        plan = ocr_schedule.plan_parallel(
                            file_count=len(pdfs), page_count=page_hint)
                        # v2.2.7：OCR 开工前**先告知预计耗时**——此前只有
                        # 「完成：N 个 · 并发 M 路」，用户看到「正在 OCR」却
                        # 不知道要等多久（实测 73 页约 30 分钟），观感就是
                        # 「点了没反应」。这里给出量级 + 可用的加速手段。
                        if page_hint:
                            job.add("log",
                                    "OCR 开始：约 %d 页，预计 %s。慢是正常的"
                                    "（逐页识别；页级并发在少核机器反而更慢，"
                                    "已自动关闭）。想更快可在「设置 → 可调参数」"
                                    "调低 OCR 渲染倍率（默认 1.5，降到 1.2 约快 20%%）"
                                    % (page_hint, _ocr_eta_minutes(
                                        page_hint, plan.get("page_workers", 1))),
                                    raw="")
                        limit = plan["file_workers"]
                        _OCR_JOBS.jobs = plan["page_workers"]
                        tasks = [(src, Path(src).name in degraded) for src in pdfs]
                        # 每个文件的进度回调独立（Job.add 自带锁）
                        _OCR_JOBS.on_progress = _make_ocr_progress_cb(job, "扫描件")
                        if limit == 1:
                            for src, force in tasks:
                                name, res = _ocr_one(src, job.outdir, force)
                                _log_ocr_result(job, name, res)
                        else:
                            # 多线程派发独立子进程；Job.add 自带锁，日志顺序可能交错但事件序号唯一。
                            with concurrent.futures.ThreadPoolExecutor(
                                    max_workers=limit) as pool:
                                futures = [pool.submit(_ocr_one, src, job.outdir, force)
                                           for src, force in tasks]
                                for fut in concurrent.futures.as_completed(futures):
                                    name, res = fut.result()
                                    _log_ocr_result(job, name, res)
                        job.add("log", "OCR 完成：%d 个 PDF，文件级并发 %d 路 · 页级并发 %d 进程"
                                % (len(pdfs), plan["file_workers"],
                                   plan["page_workers"]), raw="")
                else:
                    # 组件不可用：只对降级的 PDF 输出诊断（空集合时静默）
                    if degraded:
                        guidance = _ocr_guidance(False, ocr_st.get("reason", ""))
                        for name in sorted(degraded):
                            job.add("log", "%s：%s" % (name, guidance), raw="")
            except Exception as exc:
                # OCR 是可选增强，任何异常都不能影响主任务成功状态
                job.add("log", "OCR 后处理跳过：%s" % exc, raw="")
            # PDF 版面后处理（独立后处理层）：断行重连 + 目录层级还原。
            # 与 OCR 平级、互不干涉；产物落 derived/，不动冻结内核与阶段 1 对账。
            _pdf_layout_postprocess(job)
            # PDF 真实页码定位（独立后处理层）：把 page 从块序号纠正为真实页码。
            # 同样落 derived/，绝不改写阶段 1 冻结对账盘。
            _pdf_paginate_postprocess(job)
            # v2.2.6：PDF 提取文本清洗（水印/乱码/版权页 → 干净正文）
            _clean_text_postprocess(job)
    except Exception as exc:
        # 兜底异常路径：state 必须落为 failed，不能残留 "running"。
        # 只处理「任务体抛出未捕获异常」，正常 done/cancelled/failed 判定不受影响。
        job.state = "failed"
        job.error = "任务异常：%s" % exc
        job.add("log", job.error, raw=job.error)
        _log_error("提取任务", "任务线程未捕获异常", exc)
    finally:
        with job.lock:
            job.running = False
            if job.state == "running":
                job.state = "failed"


# --------------------------------------------------------------------------- #
# 文件夹选择对话框（ctypes，Windows 原生）
# 主路径 IFileDialog：SetFolder 只定位、不限制，用户可自由向上导航。
# 失败回退 SHBrowseForFolderW(root=None)：从「此电脑」自由浏览，只丢定位。
# --------------------------------------------------------------------------- #
class _BROWSEINFOW(ctypes.Structure):
    _fields_ = [
        ("hwndOwner", ctypes.c_void_p),
        ("pidlRoot", ctypes.c_void_p),
        ("pszDisplayName", ctypes.c_wchar_p),
        ("lpszTitle", ctypes.c_wchar_p),
        ("ulFlags", ctypes.c_uint),
        ("lpfn", ctypes.c_void_p),
        ("lParam", ctypes.c_ssize_t),
        ("iImage", ctypes.c_int),
    ]


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(d1: int, d2: int, d3: int, data4: tuple[int, ...]) -> _GUID:
    return _GUID(d1, d2, d3, (ctypes.c_ubyte * 8)(*data4))


CLSID_FileOpenDialog = _guid(0xDC1C5A9C, 0xE88A, 0x4DDE,
                             (0xA5, 0xA1, 0x60, 0xF8, 0x2A, 0x20, 0xAE, 0xF7))
IID_IFileDialog = _guid(0x42F85136, 0xDB7E, 0x439C,
                        (0x85, 0xF1, 0xE4, 0x07, 0x5D, 0x13, 0x5F, 0xC8))
IID_IShellItem = _guid(0x43826D1E, 0xE718, 0x42EE,
                       (0xBC, 0x55, 0xA1, 0xE2, 0x61, 0xC3, 0x7B, 0xFE))

_FOS_PICKFOLDERS = 0x00000020
_FOS_FORCEFILESYSTEM = 0x00000040
_SIGDN_FILESYSPATH = 0x80058000
_ERROR_CANCELLED = 0x800704C7

# 以下 vtable 下标只用于「选择文件夹」（_pick_folder_com，IFileDialog 单继承链）。
# 多选文件对话框已改用 comdlg32.GetOpenFileNameW，不再依赖任何 IFileOpenDialog
# 下标 —— 那组下标曾先后引发「GetResults 0x00000000」「0x80004005」两次必现失败。
_VT_SHOW = 3
_VT_SET_OPTIONS = 9
_VT_GET_OPTIONS = 10
_VT_SET_FOLDER = 12
_VT_SET_TITLE = 17
_VT_GET_RESULT = 20
_VT_SET_FILE_TYPES = 4
_VT_RELEASE = 2
_VT_GET_DISPLAY_NAME = 5
# 注意：上面这组 COM vtable 下标现在只服务于「选择文件夹」（pick_folder）。
# 「选择文件（多选）」已改用下面的 comdlg32.GetOpenFileNameW，不再碰 vtable。


# --------------------------------------------------------------------------- #
# 多选文件对话框：comdlg32.GetOpenFileNameW（纯 Win32 API）
#
# 为什么弃用 IFileOpenDialog::GetResults：那条路依赖人工记忆的 COM vtable 下标，
# 线上先后必现「GetResults 0x00000000」（越界槽返回 S_OK 但结果指针为 NULL）和
# 「GetResults 0x80004005」（调到了别的方法），两次都没修好。GetOpenFileNameW 是
# 稳定的 Win32 ABI：普通函数 + OPENFILENAMEW 结构体，无 vtable、无 STA 套间要求，
# 原生支持多选和文件类型过滤；Vista+ 配合 OFN_EXPLORER 仍呈现现代通用对话框。
# --------------------------------------------------------------------------- #
class _OPENFILENAMEW(ctypes.Structure):
    _fields_ = [
        ("lStructSize", ctypes.c_uint32),
        ("hwndOwner", ctypes.c_void_p),
        ("hInstance", ctypes.c_void_p),
        ("lpstrFilter", ctypes.c_void_p),
        ("lpstrCustomFilter", ctypes.c_void_p),
        ("nMaxCustFilter", ctypes.c_uint32),
        ("nFilterIndex", ctypes.c_uint32),
        ("lpstrFile", ctypes.c_void_p),
        ("nMaxFile", ctypes.c_uint32),
        ("lpstrFileTitle", ctypes.c_void_p),
        ("nMaxFileTitle", ctypes.c_uint32),
        ("lpstrInitialDir", ctypes.c_void_p),
        ("lpstrTitle", ctypes.c_void_p),
        ("Flags", ctypes.c_uint32),
        ("nFileOffset", ctypes.c_uint16),
        ("nFileExtension", ctypes.c_uint16),
        ("lpstrDefExt", ctypes.c_void_p),
        ("lCustData", ctypes.c_void_p),      # LPARAM：指针宽度，随 32/64 位变化
        ("lpfnHook", ctypes.c_void_p),
        ("lpTemplateName", ctypes.c_void_p),
        ("pvReserved", ctypes.c_void_p),
        ("dwReserved", ctypes.c_uint32),
        ("FlagsEx", ctypes.c_uint32),
    ]


_OFN_HIDEREADONLY = 0x00000004
_OFN_NOCHANGEDIR = 0x00000008
_OFN_ALLOWMULTISELECT = 0x00000200
_OFN_PATHMUSTEXIST = 0x00000800
_OFN_FILEMUSTEXIST = 0x00001000
_OFN_EXPLORER = 0x00080000
_OFN_LONGNAMES = 0x00200000
_OFN_ENABLESIZING = 0x00800000
_FNERR_BUFFERTOOSMALL = 0x3003
_OFN_FILE_BUFFER_CHARS = 65536  # 64K wchar，足够容纳数百个多选文件

_OFN_FLAGS = (_OFN_HIDEREADONLY | _OFN_NOCHANGEDIR | _OFN_ALLOWMULTISELECT
              | _OFN_EXPLORER | _OFN_PATHMUSTEXIST | _OFN_FILEMUSTEXIST
              | _OFN_LONGNAMES | _OFN_ENABLESIZING)

_OFN_TITLE = "选择要提取的文件（可多选）"

# 「把日志生成到指定文件」用 GetSaveFileNameW（另存为）：
# 与多选打开框共用 _OPENFILENAMEW 结构，但不能带 ALLOWMULTISELECT / FILEMUSTEXIST，
# 改带 OVERWRITEPROMPT（覆盖已有文件时让用户确认）。
_OFN_OVERWRITEPROMPT = 0x00000002
_SAVE_FLAGS = (_OFN_HIDEREADONLY | _OFN_NOCHANGEDIR | _OFN_EXPLORER
               | _OFN_PATHMUSTEXIST | _OFN_LONGNAMES | _OFN_ENABLESIZING
               | _OFN_OVERWRITEPROMPT)
_SAVE_TITLE = "把运行日志生成到指定文件"
_EXPORT_TITLE = "导出精核数据到指定文件"

# 过滤器：name\0spec\0 依次排列，末尾再补一个 \0 表示整表结束
# S1：Win32 文件对话框过滤器由 FORMAT_REGISTRY 派生，不再手写扩展名。
# 旧版曾列出 .rtf/.odt/.yaml/.ini/.py/.js 等 extract.py 并不支持的格式
# （S0 漂移 D2），也漏掉了全部音视频后缀；注册表是现在的唯一写者。
_FILE_FILTERS = format_registry.file_filters()


def _ofn_filter_string() -> str:
    return "".join("%s\0%s\0" % (n, s) for n, s in _FILE_FILTERS) + "\0"


def _split_ofn_buffer(buf, size: int) -> list[str]:
    """把 lpstrFile 缓冲按 NUL 切段；多选格式为 dir\\0f1\\0f2\\0\\0。"""
    parts: list[str] = []
    cur: list[str] = []
    for i in range(size):
        ch = buf[i]
        if ch == "\x00":
            if cur:
                parts.append("".join(cur))
                cur = []
            elif parts:
                break  # 连续两个 NUL = 结果结束
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))
    return parts


def _parse_ofn_paths(parts: list[str]) -> list[str]:
    """把 GetOpenFileNameW 的缓冲段还原成完整路径列表。"""
    if not parts:
        return []
    if len(parts) == 1:
        return [parts[0]]  # 只选一个文件时给的是完整路径
    base = parts[0]       # 选多个时第一段是目录，其后是文件名
    return [os.path.join(base, p) for p in parts[1:]]


def _pick_files_win32(initial: str) -> list[str]:
    """GetOpenFileNameW 多选；用户取消返回 []，真实错误抛异常。"""
    comdlg32 = ctypes.windll.comdlg32
    user32 = ctypes.windll.user32
    comdlg32.GetOpenFileNameW.restype = ctypes.c_int
    comdlg32.GetOpenFileNameW.argtypes = [ctypes.POINTER(_OPENFILENAMEW)]
    comdlg32.CommDlgExtendedError.restype = ctypes.c_uint32
    comdlg32.CommDlgExtendedError.argtypes = []
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    filt = ctypes.create_unicode_buffer(_ofn_filter_string())
    filebuf = ctypes.create_unicode_buffer(_OFN_FILE_BUFFER_CHARS)
    initbuf = ctypes.create_unicode_buffer(1024)
    titlebuf = ctypes.create_unicode_buffer(_OFN_TITLE)

    folder = ""
    if initial:
        if os.path.isdir(initial):
            folder = os.path.abspath(initial)
        elif os.path.isfile(initial):
            folder = os.path.dirname(os.path.abspath(initial))
    if folder and len(folder) < 1000:
        initbuf.value = folder

    ofn = _OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(_OPENFILENAMEW)
    ofn.hwndOwner = ctypes.c_void_p(user32.GetForegroundWindow())
    ofn.lpstrFilter = ctypes.cast(filt, ctypes.c_void_p)
    ofn.nFilterIndex = 1
    ofn.lpstrFile = ctypes.cast(filebuf, ctypes.c_void_p)
    ofn.nMaxFile = _OFN_FILE_BUFFER_CHARS
    ofn.lpstrInitialDir = (ctypes.cast(initbuf, ctypes.c_void_p)
                           if folder else None)
    ofn.lpstrTitle = ctypes.cast(titlebuf, ctypes.c_void_p)
    ofn.Flags = _OFN_FLAGS

    ok = comdlg32.GetOpenFileNameW(ctypes.byref(ofn))
    if not ok:
        err = comdlg32.CommDlgExtendedError()
        if err == 0:
            return []  # 用户取消
        if err == _FNERR_BUFFERTOOSMALL:
            raise OSError("所选文件过多，超出选择框缓冲容量，请分批选择")
        raise OSError("GetOpenFileNameW 0x%04X" % err)
    return _parse_ofn_paths(_split_ofn_buffer(filebuf, _OFN_FILE_BUFFER_CHARS))


def _pick_save_file_win32(default_name: str, *,
                          filter_spec: str | None = None,
                          title: str | None = None,
                          def_ext: str = "log") -> str | None:
    """GetSaveFileNameW 另存为；用户取消返回 None，真实错误抛异常。

    参数默认值与日志导出保持一致；数据导出传入 zip 专用的 filter/title/def_ext。
    """
    comdlg32 = ctypes.windll.comdlg32
    user32 = ctypes.windll.user32
    comdlg32.GetSaveFileNameW.restype = ctypes.c_int
    comdlg32.GetSaveFileNameW.argtypes = [ctypes.POINTER(_OPENFILENAMEW)]
    comdlg32.CommDlgExtendedError.restype = ctypes.c_uint32
    comdlg32.CommDlgExtendedError.argtypes = []
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    if filter_spec is None:
        filter_spec = ("日志文件\0*.log\0文本文件\0*.txt\0"
                       "Markdown\0*.md\0所有文件\0*.*\0\0")
    filt = ctypes.create_unicode_buffer(filter_spec)
    filebuf = ctypes.create_unicode_buffer(1024)
    filebuf.value = default_name
    initbuf = ctypes.create_unicode_buffer(1024)
    initbuf.value = str(LOG_DIR)
    titlebuf = ctypes.create_unicode_buffer(title or _SAVE_TITLE)
    defext = ctypes.create_unicode_buffer(def_ext)

    ofn = _OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(_OPENFILENAMEW)
    ofn.hwndOwner = ctypes.c_void_p(user32.GetForegroundWindow())
    ofn.lpstrFilter = ctypes.cast(filt, ctypes.c_void_p)
    ofn.nFilterIndex = 1
    ofn.lpstrFile = ctypes.cast(filebuf, ctypes.c_void_p)
    ofn.nMaxFile = 1024
    ofn.lpstrInitialDir = ctypes.cast(initbuf, ctypes.c_void_p)
    ofn.lpstrTitle = ctypes.cast(titlebuf, ctypes.c_void_p)
    ofn.lpstrDefExt = ctypes.cast(defext, ctypes.c_void_p)
    ofn.Flags = _SAVE_FLAGS

    ok = comdlg32.GetSaveFileNameW(ctypes.byref(ofn))
    if not ok:
        err = comdlg32.CommDlgExtendedError()
        if err == 0:
            return None  # 用户取消
        raise OSError("GetSaveFileNameW 0x%04X" % err)
    return filebuf.value


def _com_method(ptr, index: int, restype, *argtypes):
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return proto(vtable[index])


def _com_release(ptr) -> None:
    try:
        _com_method(ptr, _VT_RELEASE, ctypes.c_ulong)(ptr)
    except Exception:
        pass


def _pick_folder_com(initial: str) -> str | None:
    """IFileDialog 主路径；非取消错误抛异常，交由调用方回退。"""
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32
    user32 = ctypes.windll.user32

    ole32.CoCreateInstance.restype = ctypes.c_long
    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID), ctypes.c_void_p, ctypes.c_ulong,
        ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p),
    ]
    shell32.SHCreateItemFromParsingName.restype = ctypes.c_long
    shell32.SHCreateItemFromParsingName.argtypes = [
        ctypes.c_wchar_p, ctypes.c_void_p, ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    dialog = ctypes.c_void_p()
    hr = ole32.CoCreateInstance(
        ctypes.byref(CLSID_FileOpenDialog), None, 1,
        ctypes.byref(IID_IFileDialog), ctypes.byref(dialog),
    )
    if hr != 0 or not dialog:
        raise OSError("CoCreateInstance 0x%08X" % (hr & 0xFFFFFFFF))

    try:
        get_options = _com_method(dialog, _VT_GET_OPTIONS, ctypes.c_long,
                                  ctypes.POINTER(ctypes.c_uint32))
        options = ctypes.c_uint32(0)
        if get_options(dialog, ctypes.byref(options)) == 0:
            set_options = _com_method(dialog, _VT_SET_OPTIONS, ctypes.c_long, ctypes.c_uint32)
            set_options(dialog, ctypes.c_uint32(
                options.value | _FOS_PICKFOLDERS | _FOS_FORCEFILESYSTEM))

        set_title = _com_method(dialog, _VT_SET_TITLE, ctypes.c_long, ctypes.c_wchar_p)
        set_title(dialog, "选择文件夹")

        # 只定位，不限制浏览范围（与 SHBrowseForFolder 的 pidlRoot 不同）
        if initial and os.path.isdir(initial):
            item = ctypes.c_void_p()
            hr_item = shell32.SHCreateItemFromParsingName(
                os.path.abspath(initial), None, ctypes.byref(IID_IShellItem),
                ctypes.byref(item),
            )
            if hr_item == 0 and item:
                try:
                    _com_method(dialog, _VT_SET_FOLDER, ctypes.c_long, ctypes.c_void_p)(dialog, item)
                finally:
                    _com_release(item)

        show = _com_method(dialog, _VT_SHOW, ctypes.c_long, ctypes.c_void_p)
        hr = show(dialog, ctypes.c_void_p(user32.GetForegroundWindow()))
        if hr != 0:
            if (hr & 0xFFFFFFFF) == _ERROR_CANCELLED:
                return None
            raise OSError("Show 0x%08X" % (hr & 0xFFFFFFFF))

        result = ctypes.c_void_p()
        hr = _com_method(dialog, _VT_GET_RESULT, ctypes.c_long,
                         ctypes.POINTER(ctypes.c_void_p))(dialog, ctypes.byref(result))
        if hr != 0 or not result:
            raise OSError("GetResult 0x%08X" % (hr & 0xFFFFFFFF))
        try:
            name = ctypes.c_wchar_p()
            hr = _com_method(result, _VT_GET_DISPLAY_NAME, ctypes.c_long,
                             ctypes.c_uint32, ctypes.POINTER(ctypes.c_wchar_p))(
                result, ctypes.c_uint32(_SIGDN_FILESYSPATH), ctypes.byref(name))
            if hr != 0:
                raise OSError("GetDisplayName 0x%08X" % (hr & 0xFFFFFFFF))
            try:
                return str(name.value) if name.value else None
            finally:
                ole32.CoTaskMemFree(ctypes.cast(name, ctypes.c_void_p))
        finally:
            _com_release(result)
    finally:
        _com_release(dialog)


def _pick_folder_legacy() -> str | None:
    """回退：SHBrowseForFolderW，root=None，从「此电脑」自由浏览（不定位）。"""
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32
    user32 = ctypes.windll.user32

    shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
    shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(_BROWSEINFOW)]
    shell32.SHGetPathFromIDListW.restype = ctypes.c_int
    shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    display = ctypes.create_unicode_buffer(1024)
    bi = _BROWSEINFOW()
    bi.hwndOwner = user32.GetForegroundWindow()
    bi.pidlRoot = None
    bi.pszDisplayName = ctypes.cast(display, ctypes.c_wchar_p)
    bi.lpszTitle = "选择文件夹"
    bi.ulFlags = 0x00000001 | 0x00000040  # RETURNONLYFSDIRS | NEWDIALOGSTYLE
    pidl = shell32.SHBrowseForFolderW(ctypes.byref(bi))
    path = None
    if pidl:
        buf = ctypes.create_unicode_buffer(1024)
        if shell32.SHGetPathFromIDListW(pidl, buf):
            path = buf.value or None
        ole32.CoTaskMemFree(ctypes.c_void_p(pidl))
    return path


def pick_folder(initial: str = "") -> str | None:
    """弹出原生「选择文件夹」对话框；取消或任何异常返回 None。

    关键：IFileDialog 必须在 **STA** 套间里创建并显示。HTTP 工作线程默认是
    MTA（`CoInitialize(None)` 即 MTA），在 MTA 上 Show() 要么直接失败、
    要么在 worker 线程上死锁卡住，导致该请求永不返回、前端 fetch 超时
    （表现为「Failed to fetch」）。所以这里显式 CoInitializeEx(APARTMENTTHREADED)。
    """
    if os.name != "nt":
        return None
    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    ole32.CoUninitialize.restype = None
    _COINIT_APARTMENTTHREADED = 2
    _RPC_E_CHANGED_MODE = 0x80010106
    hr = ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
    if hr == _RPC_E_CHANGED_MODE:
        # 该线程已被初始化为 MTA（理论上本函数独占调用不会，但防御），
        # IFileDialog 无法在其中工作，直接回退到不依赖套间模型的旧式 API
        _append_log("[WARN] 线程已是 MTA，IFileDialog 不可用，回退 SHBrowseForFolderW")
        try:
            return _pick_folder_legacy()
        except Exception as exc:
            _append_log("[ERROR] 文件夹选择失败：%s" % exc)
            return None
    if hr < 0:
        _append_log("[ERROR] COM 初始化失败：0x%08X" % (hr & 0xFFFFFFFF))
        return None
    try:
        try:
            return _pick_folder_com(initial)
        except Exception as exc:
            _append_log("[WARN] IFileDialog 不可用，回退 SHBrowseForFolderW：%s" % exc)
            try:
                return _pick_folder_legacy()
            except Exception as exc2:
                _append_log("[ERROR] 文件夹选择失败：%s" % exc2)
                return None
    finally:
        ole32.CoUninitialize()


def pick_files_ex(initial: str = "") -> tuple[list[str], str | None]:
    """弹出原生多选文件对话框，返回 (路径列表, 错误说明)。

    **为什么要区分「用户取消」和「失败」**：两者过去都返回 []，前端无法分辨，
    于是对话框打不开时用户点「选择文件…」只看到「没反应」——正是本工具反复
    被吐槽的那类无反馈体验。取消返回 ([], None)，失败返回 ([], "原因")。

    走 comdlg32.GetOpenFileNameW（纯 Win32 API）：既不需要人工维护 COM vtable
    下标，也不要求 STA 套间。此前 IFileOpenDialog::GetResults 因下标错误先后必现
    「GetResults 0x00000000」「GetResults 0x80004005」，故整体换实现而非再猜数字。
    """
    if os.name != "nt":
        return [], "当前系统不支持原生文件选择框"
    try:
        return _pick_files_win32(initial), None
    except Exception as exc:
        _append_log("[ERROR] 文件选择失败：%s" % exc)
        return [], "打开文件选择框失败：%s" % exc


def pick_files(initial: str = "") -> list[str]:
    """兼容包装：只要路径列表（取消与失败都返回 []）。"""
    return pick_files_ex(initial)[0]


# --------------------------------------------------------------------------- #
# HTTP 处理
# --------------------------------------------------------------------------- #
MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}


def _build_name_path_map(inputs: list[str]) -> dict[str, str]:
    """v0.4.9：把输入（文件或目录）里的文件名映射到真实路径。

    只用于给 dry-run 的 items 补 path，供「已识别清单勾选后按选中文件预览」。
    目录只做浅层递归（os.walk），与 extract 的盘点口径无关；同名取首次出现，
    这属于可接受近似——勾选预览的核心场景是拖拽进来的具体文件。
    """
    result: dict[str, str] = {}
    for raw in inputs:
        path = Path(os.path.abspath(os.path.expanduser(raw)))
        if path.is_file():
            result.setdefault(path.name, str(path))
        elif path.is_dir():
            try:
                for root, _dirs, files in os.walk(str(path)):
                    for name in files:
                        result.setdefault(name, os.path.join(root, name))
            except Exception:
                pass
    return result


# v1.3.10（SPEC §6.4 限制 B 的操作建议落地）：
# >50MB 且**非 UTF-8** 的文本文件，建议用户先拆分再转。
# 该档位必须整读原始字节才能生成 UTF-8 副本，峰值内存约为文件大小的 3–4 倍；
# >100MB 本就会被判「需拆分」，**50–100MB 这一档此前既不降级也无任何提示**，
# 用户只能硬扛。SPEC 写出的操作建议此前从未编码进实现。
#
# 落在 app.py 后处理层而**不是 extract.py**：冻结内核被 test_59 的
# 「extract.py 只允许版本号变更」硬断言锁死，动它就破坏冻结契约。
# 复用 extract.detect_encoding_of_file 做**流式**探测（只判编码、不留全文）。
LARGE_TEXT_SPLIT_HINT_BYTES = 50 * 1024 * 1024


def _annotate_large_text_hints(items: list[dict]) -> None:
    """给「超大且非 UTF-8」的文本条目追加拆分建议（就地修改 items）。

    只处理 ``kind == "文本类"``：富文档（pdf / docx / xlsx…）是二进制，
    走的是另一条解析路径，不存在「整读生成 UTF-8 副本」这件事。
    探测失败一律**跳过**（不报错、不阻断预览）——这是提示性增强，不是判据。
    """
    for it in items:
        if it.get("kind") != "文本类":
            continue
        raw = str(it.get("path") or "").strip()
        if not raw:
            continue
        try:
            p = Path(raw)
            size = p.stat().st_size
        except OSError:
            continue
        if size <= LARGE_TEXT_SPLIT_HINT_BYTES:
            continue
        try:
            enc = extract.detect_encoding_of_file(p)[0]
        except Exception:
            continue
        if enc in ("utf-8", "", None):
            continue
        it["hint"] = ("%.0fMB 且非 UTF-8（%s），建议先拆分再转"
                      "（整读生成 UTF-8 副本，峰值内存约为原文件的 3–4 倍）"
                      % (size / 1048576.0, enc))


def _dry_run(inputs: list[str]) -> dict:
    try:
        proc = subprocess.run(
            _extract_cmd(_input_args(inputs) + ["--dry-run"]),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=DRY_RUN_TIMEOUT,
            env=_child_env(),
            **(dict(creationflags=CREATE_NO_WINDOW) if os.name == "nt" else {}),
        )
    except subprocess.TimeoutExpired:
        # 单独分支：TimeoutExpired 是 Exception 的子类，若混进下面会把「超时」
        # 误报成「无法启动 extract.py」，前端 app.js:216 会把误导文案原样弹给用户。
        _append_log("[WARN] 仅预览超时（超过 %d 秒）：%s" % (
            DRY_RUN_TIMEOUT, "、".join(inputs[:3])))
        return {"ok": False, "error":
                "预览超时（超过 %d 秒）：目录过大、文件被占用或位于网络盘，请缩小选择范围后重试"
                % DRY_RUN_TIMEOUT}
    except Exception as exc:
        return {"ok": False, "error": "无法启动 extract.py：%s" % exc}

    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    if proc.returncode != 0:
        err = ""
        for line in out.splitlines():
            if line.startswith("[ERROR]"):
                err = line.strip()
        if not err:
            tail = [ln.strip() for ln in out.splitlines() if ln.strip()][-3:]
            err = " / ".join(tail)[:500] or ("extract.py 退出码 %d" % proc.returncode)
        return {"ok": False, "error": err}

    global _CONVERTER, _LAST_INPUT, _LAST_INPUTS
    total = 0
    buckets = {"文本类": 0, "富文档": 0, "阶段3预留": 0, "需预处理": 0, "不支持": 0}
    items: list[dict] = []
    for line in out.splitlines():
        m = COUNT_RE.search(line)
        if m:
            total = int(m.group(1))
            buckets["文本类"] = int(m.group(2))
            buckets["富文档"] = int(m.group(3))
            buckets["阶段3预留"] = int(m.group(4))
            buckets["需预处理"] = int(m.group(5))
            buckets["不支持"] = int(m.group(6))
            continue
        m = ITEM_RE.match(line)
        if m:
            items.append({"name": m.group(2).strip(), "kind": m.group(1)})
            continue
        m = CONV_RE.match(line)
        if m:
            _CONVERTER = m.group(1).strip()
    # v0.4.9：extract.py 的 dry-run 只输出文件名（p.name），不含路径。
    # 为支持「已识别清单勾选后按选中文件预览」，在不改冻结内核的前提下，
    # 于 app.py 层把每个 item 的 basename 映射回真实路径（文件直接用，目录递归）。
    name_to_path = _build_name_path_map(inputs)
    for it in items:
        it["path"] = name_to_path.get(it.get("name", ""), "")
    # v1.3.10：给「超大且非 UTF-8」的文本条目追加拆分建议（SPEC §6.4 限制 B）
    _annotate_large_text_hints(items)

    _LAST_INPUTS = list(inputs)
    _LAST_INPUT = inputs[0] if len(inputs) == 1 else ""
    return {"ok": True, "buckets": buckets, "total": total, "items": items}


def _prepare_outdir(raw: str) -> tuple[str | None, str | None]:
    """返回 (绝对路径, 错误信息)。"""
    path = os.path.abspath(os.path.expanduser(raw))
    try:
        os.makedirs(path, exist_ok=True)
    except Exception as exc:
        return None, "无法创建输出目录：%s（%s）" % (path, exc)
    if not os.path.isdir(path):
        return None, "输出目录不是文件夹：%s" % path
    try:
        with tempfile.NamedTemporaryFile(dir=path, prefix=".jinghe-", delete=True):
            pass
    except Exception as exc:
        return None, "输出目录不可写：%s（%s）" % (path, exc)
    return path, None


def _open_document(path: Path) -> str:
    """用「一定看得见」的编辑器打开文档，返回打开方式标记。

    v0.3.7 实测：本机 `.md` 的用户级关联（HKCU UserChoice）指向单实例程序，
    `os.startfile` 不抛错却可能只把别的窗口切到前台，页面里毫无反应。
    桌面端因此固定用系统记事本打开合并文档；记事本缺失 / 非 Windows 时
    依次降级到系统关联与浏览器。测试启动器会把本函数替换为空操作。
    """
    notepad = (Path(os.environ.get("WINDIR", r"C:\Windows"))
               / "System32" / "notepad.exe")
    if os.name == "nt" and notepad.is_file():
        try:
            subprocess.Popen([str(notepad), str(path)])
            return "notepad"
        except Exception:
            pass  # 落到下面的系统关联 / 浏览器
    if hasattr(os, "startfile"):
        os.startfile(str(path))  # type: ignore[attr-defined]
        return "startfile"
    webbrowser.open(path.as_uri())
    return "browser"


def _open_in_explorer(target: Path) -> str:
    """在系统文件管理器中浏览目录，返回打开方式标记。

    抽成独立函数是为了**可注入**：测试用替身拦下真实调用，否则会真的
    唤起资源管理器窗口——测试临时目录随 ``TemporaryDirectory`` 退出即被
    删除，仍开着的资源管理器窗口就会弹「位置不可用」错误框
    （用户 2026-11-20 反馈：老是跳出来）。生产行为与旧实现完全一致。
    """
    if hasattr(os, "startfile"):
        os.startfile(str(target))  # type: ignore[attr-defined]
        return "explorer"
    if os.name == "nt":
        subprocess.Popen(["explorer", str(target)])
        return "explorer"
    webbrowser.open(target.as_uri())
    return "browser"


def _merged_path(outdir: str) -> Path | None:
    """按输出目录解析 MERGED.md；端点只认固定文件名，不接受任意文件路径。

    v0.3.7：旧实现由前端拼 `outdir + "/MERGED.md"` 再交给通用 /api/open，
    Windows 上会产生混合分隔符；且 .md 常无系统关联，os.startfile 抛错后
    又被前端静默吞掉，表现成「按钮点了没反应」。这里统一由后端解析。
    """
    if not outdir:
        # 空 outdir 一律返回 None（保持「请先完成一次提取」的诚实语义：
        # 不能因为默认目录里恰好有旧的 MERGED.md 就谎报存在）。
        # 前端已改为下发默认目录的绝对路径，不靠这里的兜底。
        return None
    try:
        base = Path(os.path.abspath(os.path.expanduser(outdir)))
    except (OSError, ValueError):
        return None
    return base / MERGED_NAME


# --------------------------------------------------------------------------- #
# 阶段 2 / 3 后处理（纯标准库实现，守住「零第三方依赖 / 单文件 exe」设计不变量）
# --------------------------------------------------------------------------- #
# S1：音视频扩展名统一由 FORMAT_REGISTRY 提供（.m4v 与 .wmv 并集），
# 与 extract.py 的冻结 DEFERRED_EXT 语义分离，消除 S0 漂移 D1。
_STAGE3_AUDIO_EXT = set(format_registry.MEDIA_EXT)



def _extractive_summary(md_text: str) -> str:
    """抽取式摘要（阶段 2 v1）：保留各级标题，并取每个小节首段前 2 行。

    深度语义提炼需接入 LLM，此处只做结构化抽取，绝不编造内容。
    """
    out: list[str] = []
    heading = None
    taken = 0
    for raw in md_text.splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("#"):
            level = 0
            for ch in s:
                if ch == "#":
                    level += 1
                else:
                    break
            text = s[level:].strip()
            if level <= 3:
                out.append(("#" * level) + " " + text)
                heading = text
                taken = 0
            continue
        if heading and taken < 2:
            out.append(s)
            taken += 1
        elif not heading:
            out.append(s)
    return "\n".join(out)


class Handler(BaseHTTPRequestHandler):
    server_version = "JingheUI/%s" % extract.__version__
    protocol_version = "HTTP/1.1"

    # ---------------------------- 基础响应 ---------------------------- #
    def _send_bytes(self, body: bytes, ctype: str, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_json(self, obj: dict, code: int = 200) -> None:
        self._send_bytes(json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                         "application/json; charset=utf-8", code)

    def _send_text(self, text: str, code: int = 200) -> None:
        self._send_bytes(text.encode("utf-8"), "text/plain; charset=utf-8", code)

    def _check_write_request(self) -> bool:
        """写操作请求来源校验（安全加固，防 CSRF / DNS 重绑定）。

        * Content-Type 必须是 application/json —— 恶意站点用 text/plain 发
          "简单请求"绕过预检的攻击在此被挡（simple request 无法自定义该头
          为 application/json 而不触发 CORS 预检，而本服务无 do_OPTIONS）。
        * Origin 若存在，必须来自本机（127.0.0.1 / localhost）——跨站页面
          发起的请求必带外部 Origin；同源浏览器请求带本机 Origin；原生客户端
          （curl / 测试）不带 Origin，放行。
        任一不满足返回 False，调用方回 403/415。
        """
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ctype != "application/json":
            self._send_json({"ok": False, "error": "请求必须是 application/json"}, 415)
            return False
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            try:
                parts = urlparse(origin)
                host = (parts.hostname or "").lower()
                if host not in ("127.0.0.1", "localhost", "::1"):
                    self._send_json({"ok": False, "error": "拒绝跨站请求"}, 403)
                    return False
            except Exception:
                self._send_json({"ok": False, "error": "拒绝跨站请求"}, 403)
                return False
        return self._check_host()

    def _check_binary_write_request(self) -> bool:
        """二进制上传通道（/api/drop-files）的请求来源校验。

        v2.0.4 安全修复：该端点 body 是文件原始字节、Content-Type 为
        application/octet-stream，无法复用 _check_write_request 的
        application/json 约束。但绝因此就跳过来源校验——否则跨站页面可用
        text/plain 简单请求、或 DNS 重绑定携带任意 Host，往本机暂存目录写入
        最多 2GB 文件（磁盘耗尽 / 临时目录投毒）。

        这里做与 JSON 通道同等的来源防护，只是不校验 Content-Type：
        * Origin 若存在，必须来自本机（跨站页面必带外部 Origin）；
        * Host 必须是本机地址（防 DNS 重绑定）；
        * 原生客户端（curl / 桌面拖拽 / 测试）不带 Origin，放行。
        """
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            try:
                parts = urlparse(origin)
                host = (parts.hostname or "").lower()
                if host not in ("127.0.0.1", "localhost", "::1"):
                    self._send_json({"ok": False, "error": "拒绝跨站请求"}, 403)
                    return False
            except Exception:
                self._send_json({"ok": False, "error": "拒绝跨站请求"}, 403)
                return False
        return self._check_host()

    def _check_host(self) -> bool:
        """Host 头必须是本机地址（防 DNS rebinding：恶意域解析到 127.0.0.1 后
        请求变同源，若无 Host 校验则可读 /api/state、/api/kb/query 拖库）。"""
        host = (self.headers.get("Host") or "").strip()
        if not host:
            return True   # HTTP/1.0 或原生客户端可能不带，放行
        try:
            hostname = host.rsplit(":", 1)[0].strip("[]").lower() if ":" in host else host.lower()
        except Exception:
            hostname = host.lower()
        if hostname not in ("127.0.0.1", "localhost", "::1"):
            self._send_json({"ok": False, "error": "拒绝非本机 Host"}, 403)
            return False
        return True

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > 8 * 1024 * 1024:
            raise ValueError("请求体过大")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            raise ValueError("请求体不是合法 JSON")
        return data if isinstance(data, dict) else {}

    def _api_drop_files(self, query: str) -> None:
        """v0.4.9：接收拖拽进来的单个文件（body = 原始字节），落到暂存目录并返回真实路径。

        普通 Edge 页面通过 DataTransfer 只能拿到 File 对象与内容，拿不到本地绝对路径；
        因此把内容上传到本机后端再交回路径，交给既有 /api/dry-run 识别。
        安全边界：文件名为 basename 清洗、拒绝路径穿越；单文件 2GB 上限；流式落盘不整读进内存。
        """
        qs = parse_qs(query)
        raw_name = (qs.get("name") or ["dropped.bin"])[0]
        safe_name = os.path.basename(raw_name.replace("\\", "/")).strip()
        safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", safe_name)[:200]
        if not safe_name or safe_name in (".", ".."):
            safe_name = "dropped.bin"
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            self._send_json({"ok": False, "error": "空文件"}, 400)
            return
        if length > _DROP_MAX_BYTES:
            self._send_json({"ok": False, "error": "文件超过 2GB 上限，未接收"}, 413)
            return
        try:
            work = _new_drop_dir()
            # 同名去重：加序号前缀，绝不覆盖已接收的文件
            target = work / safe_name
            seq = 1
            while target.exists():
                stem, ext = os.path.splitext(safe_name)
                target = work / ("%s_%d%s" % (stem, seq, ext))
                seq += 1
            remaining = length
            with target.open("wb") as fh:
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        break
                    fh.write(chunk)
                    remaining -= len(chunk)
            if remaining != 0:
                target.unlink(missing_ok=True)
                self._send_json({"ok": False, "error": "上传中断，未接收完整文件"}, 400)
                return
            self._send_json({"ok": True, "path": str(target),
                             "name": target.name, "size": length})
        except Exception as exc:
            _log_error("API:/api/drop-files", "拖拽上传失败", exc)
            self._send_json({"ok": False, "error": "保存文件失败：%s" % exc}, 500)

    def log_message(self, fmt: str, *args) -> None:
        path = self.path.split("?", 1)[0]
        # 高频内部端点不记访问日志：心跳每 2 秒一次，progress/state 是轮询，
        # 逐条记录会把 app.log 变成噪音墙（实测半小时就 900 行心跳）。
        if path in ("/api/progress", "/api/state", "/api/heartbeat",
                    "/favicon.ico"):
            return
        sys.stderr.write("[HTTP] %s %s\n" % (self.command, path))

    # ---------------------------- GET ---------------------------- #
    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if not self._check_host():
            return
        # v2.0.5：所有 GET 统一在此刷新一次心跳（原 23 个分支各调一次，
        # 另有 6 个路由漏调）。入口统一覆盖全部通过 Host 校验的请求。
        _touch_heartbeat()
        try:
            if path == "/":
                self._serve_index()
                return
            if path.startswith("/ui/"):
                self._serve_static(unquote(path[len("/ui/"):]))
                return
            if path == "/api/heartbeat":
                # 页面存活信号：窗口开着才有的请求，刷新看门狗计时
                self._send_json({"ok": True})
                return
            if path == "/api/check-update":
                self._send_json(self._api_check_update())
                return
            if path == "/api/merged-status":
                qs = parse_qs(parsed.query)
                self._send_json(self._api_merged_status(
                    (qs.get("outdir") or [""])[0]))
                return
            if path == "/api/settings":
                self._send_json({
                    "ok": True,
                    "settings": _load_settings(),
                    "settings_file": str(SETTINGS_FILE),
                    # 默认输出目录由后端给绝对路径（前端不再拼相对路径）
                    "default_outdir_path": str(DEFAULT_OUTDIR),
                    # 默认输入/输出路径的桌面绝对值（设置页占位与「恢复默认」用）
                    "default_desktop": str(DEFAULT_DESKTOP),
                    # v2.2.5：可调参数的当前生效值 + 合法区间（设置页渲染用；
                    # 区间只由后端给出，前端不硬编码）
                    "tuning": tuning.describe(),
                })
                return
            if path == "/api/state":
                self._send_json(self._api_state())
                return
            if path == "/api/kb/status":
                # S9：知识库状态（条目数 / 分词器 / 是否已初始化）
                self._send_json(kb.kb_status(KB_DIR))
                return
            if path == "/api/sub/list":
                # S12a：订阅列表（含 last_seen / 失败计数 / due 状态）
                subs = subscription_store.list_subs()
                due_ids = {s["id"] for s in subscription_store.due_subs()}
                for s in subs:
                    s["due"] = s["id"] in due_ids
                self._send_json({"ok": True, "subscriptions": subs,
                                 "file": str(subscription_store.SUB_FILE),
                                 "capability": channel_discovery.capability()})
                return
            if path == "/api/sub/status":
                # S12a：订阅同步任务状态
                self._send_json(subscription_engine.status(
                    int((parse_qs(parsed.query).get("since") or ["0"])[0])))
                return
            if path == "/api/sub/scheduler":
                # S13：后台调度器状态（应用内轮询是否在运行）
                self._send_json({"ok": True,
                                 "scheduler": subscription_scheduler.status()})
                return
            if path == "/api/artifacts":
                # v1.0.8（T3 接线）：本次产物清单，供精读/修订下拉直接选，
                # 消掉「手填产物路径」环节（序号名会随批次漂移，手填易错）
                q = parse_qs(parsed.query)
                self._send_json(_list_artifacts(
                    (q.get("outdir") or [""])[0]))
                return
            if path == "/api/artifacts/history":
                # v1.5.0（T4 产物中心）：跨批次历史索引，只读枚举白名单内
                # 所有产物批次，供首页「产物中心」卡片展示历史与软件内打开。
                self._send_json(_list_artifact_history())
                return
            if path == "/api/progress":
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                self._send_json(self._api_progress(since))
                return
            if path == "/api/tools/probe":
                # S1：工具健康探测只在前端启动时 / 用户刷新时调用一次，
                # 绝不挂到 400ms 轮询的 /api/state 上，避免反复起子进程。
                qs = parse_qs(parsed.query)
                refresh = _qs_refresh(qs)
                self._send_json(self._api_tools_probe(refresh))
                return
            if path == "/api/audio/status":
                # S3：转写进度独立轮询，不塞进阶段 1 的 /api/progress 事件队列。
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                self._send_json(self._api_audio_status(since))
                return
            if path == "/api/video/status":
                # S4：视频提取进度独立轮询，与音频 / 阶段 1 三条队列互不相交。
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                self._send_json(self._api_video_status(since))
                return
            if path == "/api/media/status":
                # S5：链接提取批量进度独立轮询，与阶段 1 / 音频 / 视频 / 精读
                # 四条队列互不相交。
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                self._send_json(link_media.status(since))
                return
            if path == "/api/refine/status":
                # S7：精读 / 修订进度独立轮询（增量事件）。
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                self._send_json(refine.status(since))
                return
            if path == "/api/refine/models":
                # S7：列出本机 ollama 已就绪模型（S7a 地基：缺工具诚实拒绝，不编造模型名）。
                qs = parse_qs(parsed.query)
                refresh = _qs_refresh(qs)
                self._send_json(refine.listed_models(refresh=refresh))
                return
            if path == "/api/refine/backend":
                # S7b：读后端配置 —— 必须走 public_config()（api_key 脱敏），
                # 绝不回显 settings 或 backend.json 里的真实 key。
                self._send_json({"ok": True, "config": backend.public_config()})
                return
            if path == "/api/refine/artifact":
                # S7d：只读预览精读/修订产物；限定 derived/ 内 + .md/.html，防路径穿越。
                qs = parse_qs(parsed.query)
                artifact = (qs.get("path") or [""])[0]
                self._send_json(self._api_refine_artifact(artifact))
                return
            if path == "/api/pdf/ocr/status":
                # 可选 OCR：本机 tesseract + poppler 工具链探测
                self._send_json(pdf_ocr.status())
                return
            if path == "/api/update/check":
                # v0.4.8：只查版本（当前 / 最新 / 有无安装包），不下载、不安装。
                self._send_json(self._api_update_check())
                return
            if path == "/api/update/status":
                # v0.4.8：自更新进度独立轮询，不污染阶段 1 / 音频 / 视频三条队列。
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                self._send_json(self._api_update_status(since))
                return
            if path == "/api/components":
                # S10：设置页「相关组件」清单（探测结果 + 安装任务状态）
                qs = parse_qs(parsed.query)
                refresh = _qs_refresh(qs)
                self._send_json(components.list_components(refresh=refresh))
                return
            if path == "/api/components/environment":
                # v1.8.2：本机环境诊断（Python / venv / VC++ / 权限 / PATH）。
                # 纯本地只读、零网络；点设置页「环境诊断」按钮才调用。
                self._send_json(components.environment_report())
                return
            if path == "/api/components/manifest":
                # v1.6.1：组件与环境清单比对（**只读**，零下载副作用）。
                # 读 docs/组件与环境清单.md 顶部的机器可读块，与本机真实探测
                # 结果对账，报告「缺哪些 / 版本差多少」。补缺仍走用户点「启用」。
                qs = parse_qs(parsed.query)
                refresh = _qs_refresh(qs)
                self._send_json(components.compare_with_manifest(refresh=refresh))
                return
            if path == "/api/components/auto-install":
                # v1.6.3：后台静默补齐缺失组件。**只在用户显式开启设置开关后**
                # 才真正安装；默认关闭时直接返回未开启，零网络行为。
                enabled = bool(_load_settings().get("auto_install_components"))
                self._send_json(components.auto_install_missing(enabled=enabled))
                return
            if path == "/api/kb/browse":
                # v1.6.3：块浏览（只读）——思源式三栏展示的数据源。
                # v2.2.0：顺带标注每个块被多少其它文档引用（cited_by），
                # 前端不另发请求——守住「不引入新 API 路径」的守护契约。
                qs = parse_qs(parsed.query)
                try:
                    limit = min(int((qs.get("limit") or ["200"])[0]), 500)
                except (TypeError, ValueError):
                    limit = 200
                res = kb.browse(KB_DIR, limit=limit,
                                doc_id=(qs.get("doc_id") or [""])[0])
                try:
                    _attach_cited_by(KB_DIR, res.get("results") or [])
                except Exception:
                    pass  # 反链是增强，失败不影响浏览
                self._send_json(res)
                return
            if path == "/api/components/status":
                # S10：安装进度轮询（since 增量事件，仿自更新的事件队列）
                # v0.10：cid 指定组件；cid=* 一次返回全部任务（并发安装用）
                qs = parse_qs(parsed.query)
                since = _qs_since(qs)
                cid = (qs.get("cid") or [""])[0].strip()
                self._send_json(components.install_status(since, cid or None))
                return
            if path == "/favicon.ico":
                self._send_bytes(b"", "image/x-icon", 204)
                return
            # 未知 /api/* 一律回 JSON，与 do_POST 保持同一形态：
            # 前端对接口响应的处理是统一的（res.json()），若这里回纯文本，
            # 未来新增端点写错路径时前端会抛 SyntaxError 而不是拿到可读 error。
            if path.startswith("/api/"):
                self._send_json({"ok": False, "error": "未知接口：%s" % path}, 404)
                return
            self._send_text("404 Not Found", 404)
        except Exception as exc:  # 兜底：把组件 + 环境状态一并落盘，再回 500
            _log_error("HTTP-GET:%s" % path, "请求处理异常", exc,
                       request=parsed.query or None)
            self._send_json({"ok": False, "error": "服务器内部错误：%s" % exc}, 500)

    def _serve_index(self) -> None:
        if not INDEX_FILE.is_file():
            self._send_text("404 Not Found: ui/index.html 缺失", 404)
            return
        try:
            body = INDEX_FILE.read_bytes()
        except OSError:
            self._send_text("500 Internal Server Error", 500)
            return
        self._send_bytes(body, "text/html; charset=utf-8")

    def _serve_static(self, rel: str) -> None:
        ui_root = UI_DIR.resolve()
        if not rel:
            self._send_text("404 Not Found", 404)
            return
        try:
            target = (ui_root / rel).resolve()
            target.relative_to(ui_root)
        except (ValueError, OSError):
            self._send_text("403 Forbidden", 403)
            return
        if not target.is_file():
            self._send_text("404 Not Found", 404)
            return
        ctype = MIME.get(target.suffix.lower(), "application/octet-stream")
        try:
            body = target.read_bytes()
        except OSError:
            self._send_text("404 Not Found", 404)
            return
        self._send_bytes(body, ctype)

    def _api_tools_probe(self, refresh: bool = False) -> dict:
        """S1：本机工具健康探测 + 能力启用状态；缺工具一律诚实回显。

        一轮刷新只真探一次：payload → audio_transcribe → video_transcribe
        三处都会取工具状态，若各自带 refresh=True 就是把同一份探测跑 3 遍
        （用户 2026-11-19 实测端点耗时 4 秒）。这里开「刷新窗口」，
        本轮内三处共享同一份结果。
        """
        if refresh:
            media_tools.begin_refresh()
        try:
            return self._tools_probe_body(refresh)
        finally:
            if refresh:
                media_tools.end_refresh()

    def _tools_probe_body(self, refresh: bool) -> dict:
        data = media_tools.payload(refresh=refresh)
        # 顺带声明独立产物区契约（只描述、不创建目录、不写冻结对账盘）。
        data["derived"] = {
            "dirname": media_runtime.DERIVED_DIRNAME,
            "provenance": media_runtime.PROVENANCE_NAME,
            "frozen_artifacts_untouched": list(media_runtime.FROZEN_ARTIFACTS),
        }
        # S2a：Word 输入增强能力单独挂顶层字段，不改写 media_tools.capabilities()
        # 的既有条目（S1 契约测试锁住了「全部未启用」与工具数量）。
        data["word_input"] = word_input.capability(refresh=refresh)
        # S2b：导出能力同样走顶层增量字段，不改写 capabilities() / tools 结构。
        data["word_export"] = word_export.capability()
        # S3：音频转写真实状态同样走顶层增量字段，S1 的占位清单不改写。
        data["audio_transcribe"] = audio_transcribe.capability(refresh=refresh)
        # S4：视频能力同样只走顶层增量字段；ffprobe 是 video_transcribe
        # 自有 tools 子结构，绝不并入 media_tools.TOOL_SPECS / probe["tools"]。
        data["video_transcribe"] = video_transcribe.capability(refresh=refresh)
        # S5：链接解析真实状态走顶层增量字段（yt-dlp 健康度），绝不并入
        # TOOL_SPECS / probe["tools"]（S1 契约锁死 3 工具）。
        data["link_resolve"] = link_media.capability(refresh=refresh)
        # S7：精读 / 修订能力同样走顶层增量字段；ollama 是 refine 自有 tools
        # 子结构，绝不并入 media_tools.TOOL_SPECS / probe["tools"]（S1 契约锁死 3 工具）。
        data["refine"] = refine.capability(refresh=refresh)
        return data

    def _api_state(self) -> dict:
        _reap_dead_job()
        with _JOB_LOCK:
            job = _JOB
        running = bool(job and job.running)
        converter = (job.converter if job and job.converter else _CONVERTER)
        plan = _update_plan()
        return {
            # app 标记：让「占用端口的是不是精核自己」可以被外部判定
            # （单实例保护据此区分「已有实例」与「端口被别的程序占用」）
            "app": "jinghe",
            # v0.4.0：capabilities() 子进程探测失败会返回 unknown，统一回退到 extract.py
            "version": _current_version(),
            "python": platform.python_version(),
            "platform": _platform_label(),
            "running": running,
            "input": job.input if job else _LAST_INPUT,
            "inputs": job.inputs if job else _LAST_INPUTS,
            "outdir": job.outdir if job else _LAST_OUTDIR,
            "converter": converter,
            "cwd": os.getcwd(),
            "log_file": str(LOG_FILE),
            # v2.2.5：可调参数现状（值 + 合法区间 + 环境变量名）。
            # 设置页据此渲染输入框，**不必在前端硬编码范围**——后端是唯一真源。
            "tuning": tuning.describe(),
            # v0.4.8：自更新能力现状（能否自动替换运行中的程序文件）
            "update": {
                "frozen": self_update.is_frozen(),
                "executable": self_update.current_exe() or "",
                "can_install": bool(plan.get("ok")),
                "install_reason": str(plan.get("reason") or ""),
            },
        }

    def _api_progress(self, since: int) -> dict:
        _reap_dead_job()
        with _JOB_LOCK:
            job = _JOB
        if job is None:
            return {"events": [], "next": since, "running": False,
                    "summary": None, "state": "idle", "error": None,
                    "total": 0, "current": 0, "current_name": ""}
        with job.lock:
            events = [dict(ev) for ev in job.events if ev["i"] > since]
            next_i = events[-1]["i"] if events else since
            payload = {
                "events": events,
                "next": next_i,
                "running": job.running,
                "summary": job.summary,
                "state": job.state,
                "error": job.error,
                "total": job.total,
                "current": job.current,
                "current_name": job.current_name,
            }
        return payload

    # ---------------------------- POST ---------------------------- #
    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        # v0.4.9：拖拽上传——body 是文件原始字节而非 JSON，必须在 _read_json 之前拦截。
        if path == "/api/drop-files":
            # v2.0.4：二进制通道也要过来源校验（Origin / Host），否则可被跨站
            # 简单请求或 DNS 重绑定利用写满暂存目录。不能用 _check_write_request
            # （它强制 application/json），改用等价的二进制版本。
            if not self._check_binary_write_request():
                return
            self._api_drop_files(parsed.query)
            return
        # 安全加固：写操作来源校验（CSRF / DNS 重绑定）；drop-files 走独立二进制通道
        if not self._check_write_request():
            return
        try:
            data = self._read_json()
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        try:
            if path == "/api/pick-files":
                initial = str(data.get("initial") or "")
                paths, pick_err = pick_files_ex(initial)
                self._send_json({"paths": paths, "error": pick_err})
            elif path == "/api/pick-folder":
                initial = str(data.get("initial") or "")
                self._send_json({"path": pick_folder(initial)})
            elif path == "/api/open-folder":
                # 首页输出区「打开」：只在系统文件管理器中浏览**文件夹**，
                # 不接受文件（看不进文件），路径须存在且为目录；与 /api/open
                # 的日志文件白名单是两套不同用途，互不干扰。
                self._send_json(self._api_open_folder(str(data.get("path") or "").strip()))
            elif path == "/api/dry-run":
                self._send_json(self._api_dry_run(_norm_inputs(data)))
            elif path == "/api/run":
                self._send_json(self._api_run(
                    _norm_inputs(data),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                ))
            elif path == "/api/cancel":
                self._send_json(self._api_cancel())
            elif path == "/api/settings":
                # 保存设置：非法值由 _validate_settings 收敛，不接受前端直接落盘
                merged = dict(_load_settings())
                incoming = data.get("settings")
                if isinstance(incoming, dict):
                    merged.update(incoming)
                saved = _save_settings(merged)
                # v2.2.5：保存后立即把可调参数写进环境变量（本进程内生效，
                # 无需重启）；启动时则由 _apply_tuning_settings 注入。
                try:
                    vals = saved.get("tuning") or {}
                    if vals:
                        tuning.apply_overrides(vals, override_env=True)
                    else:
                        # v2.2.5：设置段为空 = 「恢复默认」——清掉本进程内的
                        # 覆盖，让参数真正回到默认值（只清设置文件是不够的）。
                        tuning.reset_overrides()
                except Exception as exc:  # noqa: BLE001
                    _append_log("[WARN] 应用可调参数失败：%r" % (exc,))
                _append_log("[INFO] 设置已保存：%s" % json.dumps(saved, ensure_ascii=False))
                self._send_json({"ok": True, "settings": saved,
                                 "settings_file": str(SETTINGS_FILE)})
            elif path == "/api/open":
                self._send_json(self._api_open(str(data.get("path") or "").strip()))
            elif path == "/api/open-merged":
                self._send_json(self._api_open_merged(
                    _note_outdir(str(data.get("outdir") or "").strip())))
            elif path == "/api/artifacts/open":
                # v1.3.10：打开**产物目录内**的 .md。
                # 此前三套打开白名单互不相交（/api/open 只放行日志与设置、
                # /api/open-merged 只认 MERGED.md、/api/refine/open 只认 derived/），
                # 于是阶段 1 提取出的 out/md/*.md 在软件内一个都打不开。
                # 这里新增独立端点，**不放宽 /api/open 的白名单**——
                # 那条白名单是 v0.4.0 刻意堵死「启动任意程序」的收敛成果。
                self._send_json(self._api_open_artifact(
                    str(data.get("path") or "").strip()))
            elif path == "/api/update":
                self._send_json(self._api_update())
            elif path == "/api/update/start":
                self._send_json(self._api_update_start())
            elif path == "/api/update/cancel":
                self._send_json(self._api_update_cancel())
            elif path == "/api/update/apply":
                self._send_json(self._api_update_apply())
            elif path == "/api/open-latest":
                self._send_json(self._api_open_latest())
            elif path == "/api/pick-log-dest":
                self._send_json(self._api_pick_log_dest())
            elif path == "/api/export-log":
                self._send_json(self._api_export_log(
                    str(data.get("path") or "").strip(),
                    bool(data.get("errors_only")),
                ))
            elif path == "/api/pick-export-dest":
                self._send_json(self._api_pick_export_dest())
            elif path == "/api/export-data":
                self._send_json(self._api_export_data(
                    str(data.get("path") or "").strip(),
                    include_logs=bool(data.get("include_logs", True)),
                ))
            elif path == "/api/summarize":
                self._send_json(
                    self._api_summarize(_note_outdir(str(data.get("outdir") or "").strip())))
            elif path == "/api/transcribe":
                self._send_json(self._api_transcribe(_norm_inputs(data)))
            elif path == "/api/word/inspect":
                self._send_json(self._api_word_inspect(_norm_inputs(data)))
            elif path == "/api/word/enhance":
                self._send_json(self._api_word_enhance(
                    _norm_inputs(data),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                ))
            elif path == "/api/word/export":
                self._send_json(self._api_word_export(
                    _norm_inputs(data),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                ))
            elif path == "/api/audio/inspect":
                self._send_json(self._api_audio_inspect(_norm_inputs(data)))
            elif path == "/api/audio/transcribe":
                self._send_json(self._api_audio_transcribe(
                    _norm_inputs(data),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                    str(data.get("model") or "").strip(),
                ))
            elif path == "/api/audio/cancel":
                self._send_json(self._api_audio_cancel())
            elif path == "/api/video/inspect":
                self._send_json(self._api_video_inspect(_norm_inputs(data)))
            elif path == "/api/video/transcribe":
                self._send_json(self._api_video_transcribe(
                    _norm_inputs(data),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                    str(data.get("model") or "").strip(),
                ))
            elif path == "/api/video/cancel":
                self._send_json(self._api_video_cancel())
            # ---- S5：视频链接 → .md（下载 + 编排，复用 S4 handler）----
            elif path == "/api/link/inspect":
                # 只读预检：域名不设限，但 SSRF 硬红线；不下载、不写文件
                raw = str(data.get("url") or "").strip()
                chk = link_guard.check_link(raw)
                cap = link_media.capability()
                self._send_json({
                    "ok": chk.ok,
                    "capability": cap["capability"],
                    "enabled": cap["enabled"],
                    "check": {"ok": chk.ok, "host": chk.host, "scheme": chk.scheme,
                              "ips": chk.ips, "error": chk.error,
                              "note": "域名不设限；内网/保留地址拒绝（SSRF 防护）"},
                    "reason": cap["reason"] if not cap["enabled"] else chk.error,
                })
            elif path == "/api/media/run":
                urls = data.get("urls")
                urls = [str(u) for u in urls] if isinstance(urls, list) else \
                    [str(data.get("url") or "")]
                self._send_json(link_media.start(
                    urls,
                    str(data.get("outdir") or "").strip(),
                    cookie_file=str(data.get("cookie_file") or "").strip(),
                ))
            elif path == "/api/media/cancel":
                self._send_json(link_media.cancel())
            # ---- S7：精读提纯 / 修订增修（独立后处理层，均为增量端点）----
            elif path == "/api/refine/inspect":
                self._send_json(refine.inspect(str(data.get("path") or "").strip()))
            elif path == "/api/refine/start":
                self._send_json(refine.start_refine(
                    str(data.get("path") or "").strip(),
                    str(data.get("model") or "").strip(),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                ))
            elif path == "/api/revise/start":
                self._send_json(refine.start_revise(
                    str(data.get("path") or "").strip(),
                    str(data.get("model") or "").strip(),
                    _note_outdir(str(data.get("outdir") or "").strip()),
                    str(data.get("instruction") or "").strip(),
                ))
            elif path == "/api/refine/cancel":
                self._send_json(refine.cancel())
            elif path == "/api/refine/backend":
                # S7b/S8：保存后端配置。写入真 key，但回显一律走 public_config() 脱敏。
                # S8 新增 mode（extract|llm）与 allow_suppplement（AI 补写开关，默认关）。
                backend.save_config({
                    "kind": str(data.get("kind") or ""),
                    "mode": str(data.get("mode") or ""),
                    "endpoint": str(data.get("endpoint") or ""),
                    "api_key": str(data.get("api_key") or ""),
                    "model": str(data.get("model") or ""),
                    # 原样透传，由 backend._as_bool 保守判定：
                    # 字符串 "false" 必须判「关」，不能被 bool() 强转成 True。
                    "allow_suppplement": data.get("allow_suppplement", False),
                    # S11：多轮自我迭代轮数，由 backend._as_rounds 收敛到 [1,5]
                    "refine_rounds": data.get("refine_rounds", 1),
                })
                self._send_json({"ok": True, "config": backend.public_config()})
            elif path == "/api/refine/open":
                # S7d：打开精读/修订产物（独立端点，不动 /api/open 的白名单契约）
                self._send_json(self._api_refine_open(str(data.get("path") or "").strip()))
            elif path == "/api/kb/ingest":
                # S9：把产物目录入库（include_ai 默认关，路径须在允许根目录内）
                kb_roots = _kb_allowed_roots()
                self._send_json(kb.ingest_dir(
                    KB_DIR,
                    str(data.get("dir") or "").strip(),
                    include_ai=bool(data.get("include_ai", False)),
                    allowed_roots=kb_roots,
                ))
            elif path == "/api/pipeline/finish":
                # v1.5.0（S9 §3.3 一键流水线）：提取完成后「提纯 → 入库」编排，
                # 复用订阅的抽取式提纯器 + kb 幂等入库；失败如实降级。
                self._send_json(_pipeline_finish(
                    str(data.get("outdir") or "").strip(),
                    refine=data.get("refine", True) is not False,
                    ingest=data.get("ingest", True) is not False,
                ))
            elif path == "/api/kb/query":
                # S9：关键词检索（trigram 主 / LIKE 降级，结果带来源标注）
                # v2.2.0：同样附带 cited_by（检索结果也要能看反链）
                res = kb.query(
                    KB_DIR, str(data.get("q") or "").strip(),
                    limit=min(int(data.get("limit") or 20), 100),
                )
                try:
                    _attach_cited_by(KB_DIR, res.get("results") or [])
                except Exception:
                    pass  # 反链是增强，失败不影响检索
                self._send_json(res)
            elif path == "/api/kb/open-source":
                # S9：回跳原文位置（路径围栏）
                # v1.3.10：补上「最后一跳」——原来只解析坐标、**不执行打开**，
                # 前端只能弹一条坐标字符串，用户点了却看不到任何文件。
                # 现在可传 open=true 直接打开；围栏（allowed_roots）仍由
                # kb.open_source 内部 _check_allowed 把关，打开动作复用
                # _open_document（固定走系统记事本，避免 .md 单实例关联
                # 让「打开」退化成静默切窗）。
                kb_roots = _kb_allowed_roots()
                res = kb.open_source(
                    KB_DIR, str(data.get("id") or "").strip(),
                    allowed_roots=kb_roots,
                )
                if res.get("ok") and bool(data.get("open")):
                    try:
                        via = _open_document(Path(res["source_file"]))
                        res["via"] = via
                        res["opened"] = True
                        _append_log("[INFO] 已打开知识库回跳原文（%s）：%s"
                                    % (via, res["source_file"]))
                    except Exception as exc:
                        _log_error("API:/api/kb/open-source", "打开回跳原文失败",
                                   exc, request="id=%s" % data.get("id"))
                        res["ok"] = False
                        res["opened"] = False
                        res["error"] = "打开失败：%s" % exc
                self._send_json(res)
            elif path == "/api/kb/rebuild":
                # v1.3.10：重建全文索引（entries_fts）。
                # entries 是主数据、entries_fts 是派生索引，重建不丢条目。
                # S9 风险 R3 承诺的维护入口，此前完全没落地。
                self._send_json(kb.rebuild_index(KB_DIR))
            elif path == "/api/kb/reset":
                # v1.3.10：清空知识库条目（不删知识库目录本身）。
                # **破坏性操作**，前端必须二次确认后才调用。
                self._send_json(kb.reset_kb(KB_DIR))
            # ---- S12a：订阅博主/频道内容提取（手动触发，调度无关）----
            elif path == "/api/sub/add":
                self._send_json(subscription_store.add_sub(
                    str(data.get("url") or "").strip(),
                    name=str(data.get("name") or "").strip(),
                    cookie_file=str(data.get("cookie_file") or "").strip(),
                    interval_hours=data.get("interval_hours", 24)))
            elif path == "/api/sub/remove":
                self._send_json(subscription_store.remove_sub(
                    str(data.get("id") or "").strip()))
            elif path == "/api/sub/enabled":
                self._send_json(subscription_store.set_enabled(
                    str(data.get("id") or "").strip(), bool(data.get("enabled"))))
            elif path == "/api/sub/run-now":
                # 手动同步指定订阅（ids 为空则同步所有到期项）
                ids = data.get("ids")
                ids = [str(x) for x in ids if str(x).strip()] \
                    if isinstance(ids, list) else []
                outdir = _note_outdir(str(data.get("outdir") or "").strip())
                if ids:
                    res = subscription_engine.start(ids, outdir, KB_DIR)
                else:
                    res = subscription_engine.start_due(outdir, KB_DIR)
                self._send_json(res)
            elif path == "/api/sub/cancel":
                self._send_json(subscription_engine.cancel())
            elif path == "/api/components/install":
                # S10：启用组件——只接受内置 id，下载源由 components.py 固定，杜绝任意 URL
                self._send_json(components.install(str(data.get("id") or "").strip()))
            elif path == "/api/components/vc-mirror":
                # v1.8.5：VC++ 运行库国内镜像补齐。独立手动令牌，不进 system 组件的
                # install()/batch_enable() 链路；不接受任何 URL 参数（防任意下载）。
                self._send_json(components.install_vc_runtime(user_initiated=True))
            elif path == "/api/components/setup-batch":
                # v1.7.3：首次启动向导的批量启用——用户一次性勾选后调用。
                # 语义 = 把用户原本要点 N 次的「启用」合并成一次点击：
                # 每个 id 仍逐一走 install() → 手动令牌 → 白名单 URL，
                # 绝不读静默开关、绝不自动下载未勾选组件。
                self._send_json(components.batch_enable(data.get("ids")))
            elif path == "/api/pdf/ocr":
                # 可选 OCR：对指定扫描件 PDF 做识别，结果写入 outdir 的同名 md。
                # 路径围栏：只接受本机存在的 .pdf，输出目录必须存在。
                pdf_path = str(data.get("path") or "").strip()
                out_dir = _note_outdir(str(data.get("outdir") or "").strip())
                if not pdf_path or not pdf_path.lower().endswith(".pdf"):
                    self._send_json({"ok": False, "error": "请指定 PDF 文件"}, 400)
                elif not Path(pdf_path).is_file():
                    self._send_json({"ok": False, "error": "PDF 文件不存在"}, 404)
                elif not out_dir or not Path(out_dir).is_dir():
                    self._send_json({"ok": False, "error": "输出目录不存在"}, 400)
                else:
                    self._send_json(pdf_ocr.ocr_pdf_to_md(pdf_path, out_dir))
            elif path == "/api/components/cancel":
                self._send_json(components.cancel_install(
                    str(data.get("id") or "").strip() or None))
            else:
                self._send_json({"ok": False, "error": "未知接口：%s" % path}, 404)
        except Exception as exc:  # 兜底，避免 500 页面，并落盘组件与环境状态
            req = ""
            try:
                req = json.dumps(data, ensure_ascii=False)[:500]
            except Exception:
                req = ""
            _log_error("HTTP-POST:%s" % path, "请求处理异常", exc,
                       request=req or None)
            self._send_json({"ok": False, "error": "服务器内部错误：%s" % exc}, 500)

    def _api_dry_run(self, inputs: list[str]) -> dict:
        if not inputs:
            return {"ok": False, "error": "请先填写输入路径"}
        missing = [p for p in inputs if not os.path.exists(p)]
        if missing:
            return {"ok": False, "error": "输入路径不存在：%s" % _missing_text(missing)}
        return _dry_run(inputs)

    def _api_run(self, inputs: list[str], outdir: str) -> dict:
        global _JOB, _LAST_INPUT, _LAST_INPUTS, _LAST_OUTDIR
        if not inputs:
            return {"ok": False, "error": "请先填写输入路径"}
        # 空输出目录自动落到默认目录（%TEMP%\jinghe-out），
        # 不再要求用户手填；前端亦已改为下发绝对路径（用户 2026-11-19 裁决）
        if not outdir.strip():
            outdir = str(DEFAULT_OUTDIR)
        missing = [p for p in inputs if not os.path.exists(p)]
        if missing:
            return {"ok": False, "error": "输入路径不存在：%s" % _missing_text(missing)}
        out_abs, err = _prepare_outdir(outdir)
        if err:
            return {"ok": False, "error": err}

        # 与 /api/state、/api/progress 保持一致：读 job 状态前先复位僵尸任务，
        # 避免残留 running=true 把本次「开始提取」误拒成「已有任务在运行」。
        # 必须在 _JOB_LOCK 之外调用（_reap_dead_job 内部会自行获取该锁）。
        _reap_dead_job()
        with _JOB_LOCK:
            if _JOB is not None and _JOB.running:
                return {"ok": False, "error": "已有任务在运行"}
            job = Job(inputs, out_abs)
            _JOB = job
            _LAST_INPUTS = list(inputs)
            _LAST_INPUT = inputs[0] if len(inputs) == 1 else ""
            _LAST_OUTDIR = out_abs
            # 线程句柄与 _JOB 在同一临界区内设置并启动：_reap_dead_job() 也持
            # _JOB_LOCK，因此不会看到「_JOB 已赋值但线程尚未 start」而误判僵尸。
            t = threading.Thread(target=_run_job, args=(job,), daemon=True)
            job.thread = t
            t.start()
        return {"ok": True}

    def _api_cancel(self) -> dict:
        with _JOB_LOCK:
            job = _JOB
        if job is None or not job.running:
            return {"ok": False, "error": "当前无运行中任务"}
        job.cancelled = True
        proc = job.proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        # S1：外部工具子进程必须一并终止，否则「已取消」但 ffmpeg 还在跑。
        job.terminate_children()
        return {"ok": True}

    def _api_open(self, path: str) -> dict:
        """v0.4.0：只打开本软件自身的日志文件 / 设置文件。

        旧实现把任意绝对路径交给 os.startfile，相当于给本机页面留了一个
        「启动任意程序」的入口。前端两处调用（关于页打开日志、设置页打开
        设置文件）的路径都由后端给出，这里用白名单 + 目录归属双重收敛，
        并复用 _open_document 保证「点了一定看得见」。
        """
        if not path:
            return {"ok": False, "error": "请提供要打开的路径"}
        try:
            target = Path(path).expanduser().resolve()
            allowed = {LOG_FILE.resolve(), SETTINGS_FILE.resolve()}
            root = LOG_DIR.resolve()
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": "路径无效：%s" % exc}
        if target not in allowed or root not in target.parents:
            return {"ok": False, "error": "只允许打开本软件的日志文件与设置文件"}
        if not target.is_file():
            return {"ok": False, "error": "文件不存在：%s" % target}
        try:
            _open_document(target)
        except Exception as exc:
            return {"ok": False, "error": "打开失败：%s" % exc}
        return {"ok": True, "path": str(target)}

    def _api_open_artifact(self, raw: str) -> dict:
        """v1.3.10：打开**产物目录内**的 .md 文件（阶段 1 提取产物 / 后处理产物）。

        背景：v1.3.10 之前有三套互不相交的打开白名单——
        ``/api/open`` 只放行日志与设置文件、``/api/open-merged`` 只认
        ``MERGED.md``、``/api/refine/open`` 只认 ``derived/`` 内文件。
        于是阶段 1 提取出的 ``out/md/*.md`` 在软件内**一个都打不开**，
        用户只能自己去文件管理器里翻。

        安全收敛（与既有三套保持同一强度，且**不放宽 /api/open**）：
        1. 路径必须落在「软件写过产物的目录」白名单内（``_kb_allowed_roots()``，
           与知识库回跳共用同一套围栏）；
        2. 必须是真实存在的普通文件，且后缀限定为 ``.md``（不放行 exe / bat /
           脚本，避免「打开」变成「启动任意程序」）；
        3. 打开动作复用 ``_open_document``（固定系统记事本，避免 .md 的
           单实例关联让「打开」退化成静默切窗）。
        """
        if not raw:
            return {"ok": False, "error": "请提供要打开的产物路径"}
        try:
            target = Path(raw).expanduser().resolve()
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": "路径无效：%s" % exc}
        # ① 围栏：必须落在软件写过产物的目录内
        roots = _kb_allowed_roots()
        if not any(kb._is_within(target, Path(r)) for r in roots):
            return {"ok": False, "error": "路径不在允许的产物目录内",
                    "path": str(target)}
        # ② 只放行 .md 普通文件
        if target.suffix.lower() != ".md":
            return {"ok": False, "error": "只允许打开 .md 产物文件",
                    "path": str(target)}
        if not target.is_file():
            return {"ok": False, "error": "文件不存在：%s" % target,
                    "path": str(target)}
        # ③ 执行打开
        try:
            via = _open_document(target)
        except Exception as exc:
            _log_error("API:/api/artifacts/open", "打开产物失败", exc,
                       request="path=%s" % target)
            return {"ok": False, "error": "打开失败：%s" % exc,
                    "path": str(target)}
        _append_log("[INFO] 已打开产物（%s）：%s" % (via, target))
        return {"ok": True, "path": str(target), "via": via}

    def _api_open_folder(self, raw: str) -> dict:
        """首页输出区「打开」：在系统文件管理器中浏览文件夹（**只接目录，不接文件**）。

        与 :meth:`_api_open` 的区别：那个是白名单内的日志文件 / 设置文件，
        本端点专门服务「打开输出目录」——用户想看目录里有什么，不是要选文件。
        安全收敛：路径须存在且 ``is_dir()``；文件、不存在路径一律拒绝，
        不把任意路径交给 startfile 当程序启动。
        """
        if not raw:
            return {"ok": False, "error": "请先填写输出目录路径"}
        try:
            target = Path(raw).expanduser().resolve()
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": "路径无效：%s" % exc}
        if not target.is_dir():
            return {"ok": False, "error": "只能打开文件夹，不接受文件路径"}
        # 目录必须走系统资源管理器，不能复用 _open_document（那个固定走
        # 记事本，打开目录会让用户看到空白记事本而不是文件夹）。
        try:
            via = _open_in_explorer(target)
        except Exception as exc:
            return {"ok": False, "error": "打开失败：%s" % type(exc).__name__}
        return {"ok": True, "path": str(target), "via": via}

    def _api_refine_artifact(self, raw: str) -> dict:
        """S7d：只读返回精读/修订产物文本，供 UI 预览。

        安全三重收敛：① 必须落在某 ``out/derived/`` 目录内；② 后缀仅 .md/.html；
        ③ realpath 解析防符号链接/``..`` 穿越。只返回文本，不执行、不打开外部程序。
        """
        if not raw:
            return {"ok": False, "error": "请提供产物路径"}
        try:
            target = Path(raw).expanduser().resolve()
        except (OSError, ValueError):
            return {"ok": False, "error": "路径无效"}
        if target.suffix.lower() not in (".md", ".html"):
            return {"ok": False, "error": "只允许预览 .md / .html 产物"}
        if target.parent.name != media_runtime.DERIVED_DIRNAME or not target.is_file():
            return {"ok": False, "error": "只允许预览 derived/ 目录内已存在的产物"}
        # 再防一层：目标须在某个 derived 目录下（父目录名匹配仍可能被符号链接欺骗）
        try:
            if media_runtime.DERIVED_DIRNAME not in [p.name for p in target.parents]:
                return {"ok": False, "error": "路径不在允许的产物区"}
            text = target.read_text(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            return {"ok": False, "error": "读取产物失败"}
        return {"ok": True, "path": str(target), "text": text, "toc": _refine_toc(text, target)}

    def _api_refine_open(self, raw: str) -> dict:
        """S7d：打开 derived/ 内的精读/修订产物；与 /api/open 白名单互不干扰。"""
        chk = self._api_refine_artifact(raw)
        if not chk.get("ok"):
            return chk
        try:
            _open_document(Path(chk["path"]))
        except Exception as exc:
            return {"ok": False, "error": "打开失败：%s" % type(exc).__name__}
        return {"ok": True, "path": chk["path"]}

    def _api_merged_status(self, outdir: str) -> dict:
        """探测输出目录里是否已有 MERGED.md（重启后恢复「打开合并文档」入口）。"""
        merged = _merged_path(outdir)
        if merged is None:
            return {"ok": True, "exists": False, "outdir": outdir, "path": None}
        return {
            "ok": True,
            "exists": merged.is_file(),
            "outdir": str(merged.parent),
            "path": str(merged),
        }

    def _api_open_merged(self, outdir: str) -> dict:
        """打开本次提取的合并文档 MERGED.md，并把结果显式回给前端。

        与通用 /api/open 的区别：只认「输出目录 + 固定文件名」；
        用 _open_document 固定走系统记事本（避免 .md 的单实例关联
        让「打开」变成静默切换窗口）；打开结果 ok / path / via 全部回传，
        前端据此显示成功路径或明确错误，绝不再静默吞掉。
        """
        merged = _merged_path(outdir)
        if merged is None:
            return {"ok": False, "error": "请先完成一次提取，再打开合并文档"}
        if not merged.is_file():
            return {"ok": False,
                    "error": "未找到合并文档：%s（请先完成提取）" % merged,
                    "path": str(merged)}
        try:
            via = _open_document(merged)
        except Exception as exc:
            _log_error("API:/api/open-merged", "打开合并文档失败", exc,
                       request="path=%s" % merged)
            return {"ok": False, "error": "打开失败：%s" % exc,
                    "path": str(merged)}
        _append_log("[INFO] 已打开合并文档（%s）：%s" % (via, merged))
        return {"ok": True, "path": str(merged), "via": via}

    # ---------------------------- 关于页：版本更新 / 运行日志 ---------------------------- #
    def _api_check_update(self) -> dict:
        """查询 GitHub 最新 release，含 exe 资产信息；断网/超时诚实降级。

        v0.4.0：旧实现只取 tag_name / html_url，完全没看 assets[]，
        而 release 又从未上传 exe，导致「检查更新」拿到的是一个没有安装包
        可下的网页。这里解析出 Jinghe*.exe 资产的直链、大小，供 /api/update
        直接下载；URL 必须落在 RELEASES_DOWNLOAD_PREFIX 白名单内。

        v0.4.8：真正的解析逻辑收敛到 self_update.check（单点真源），
        本方法只保留旧端点的字段形状，避免两处各写一套解析规则。
        """
        info = self_update.check(_current_version())
        out = {
            "ok": True,
            "current": info.get("current"),
            "latest": info.get("latest"),
            "latest_url": info.get("release_url") or RELEASES_LATEST_URL,
            "repo_url": REPO_URL,
            "up_to_date": info.get("up_to_date"),
            "offline": info.get("offline"),
            "error": info.get("error"),
            "has_asset": info.get("has_asset"),
            "asset_name": info.get("asset_name"),
            "asset_size": info.get("asset_size"),
            "asset_url": info.get("asset_url"),
        }
        if info.get("offline"):
            _append_log("[WARN] 检查更新失败（离线降级）：%s" % info.get("error"))
        return out

    def _api_update(self) -> dict:
        """v0.4.0 一键检查更新：查版本 + 真正拿到安装包。

        v0.3.9 只打开一个网页（而 release 当时连 exe 资产都没有），
        等于空功能。现在发现新版本时优先自动下载 release 里的 Jinghe.exe
        到用户「下载」文件夹；无资产 / 下载失败才退回打开下载页。
        离线仍按既定要求：不弹浏览器、不下载、不显示状态条。
        界面不显示任何 URL，状态文案保持简短。
        """
        info = self._api_check_update()
        out = dict(info)
        url = info.get("latest_url") or RELEASES_LATEST_URL
        if not (isinstance(url, str) and url.startswith(REPO_URL + "/releases")):
            url = RELEASES_LATEST_URL
        out["url"] = url
        out["opened"] = False
        out["downloaded"] = False
        out["download_path"] = None

        if info.get("up_to_date") is False:
            if info.get("has_asset") and info.get("asset_url"):
                got = _download_release_asset(info["asset_url"],
                                              info.get("latest") or "")
                out["downloaded"] = bool(got.get("ok"))
                out["download_path"] = got.get("path")
                if not got.get("ok"):
                    out["error"] = ((out.get("error") or "") +
                                    "；" + (got.get("error") or "下载失败"))
            # 没拿到安装包才退回打开下载页；下载成功时不再多弹一个窗口
            if not out["downloaded"]:
                try:
                    # webbrowser.open 返回 False 表示系统没有可用浏览器，不能谎报已打开
                    result = webbrowser.open(url)
                    out["opened"] = bool(result)
                    if result:
                        _append_log("[INFO] 检查更新已打开最新版本页面：%s" % url)
                    else:
                        out["error"] = ((out.get("error") or "") +
                                        "；系统未找到可用浏览器")
                except Exception as exc:
                    _log_error("API:/api/update", "打开最新版本页面失败", exc,
                               request="url=%s" % url)
                    out["error"] = ((out.get("error") or "") +
                                    "；打开下载页失败：%s" % exc)

        if info.get("up_to_date") is True:
            out["status"] = "up_to_date"
            out["message"] = "已是最新版本 %s" % (
                info.get("latest") or info.get("current"))
        elif info.get("offline") or not info.get("latest"):
            out["status"] = "offline"
            # v0.3.9 起清除离线长文案，只保留极短排查说明（UI 不展示）
            out["message"] = "检查更新失败，请检查网络后重试"
        else:
            out["status"] = "new_version"
            tail = ("已下载到下载文件夹" if out["downloaded"] else
                    "已打开下载页" if out["opened"] else "但未取得安装包")
            out["message"] = "发现新版本 %s，%s" % (info["latest"], tail)
        return out

    def _api_open_latest(self) -> dict:
        """用系统默认浏览器打开仓库「最新版本」下载页（URL 为固定常量，不接受外部参数）。"""
        try:
            webbrowser.open(RELEASES_LATEST_URL)
        except Exception as exc:
            _log_error("API:/api/open-latest", "打开下载页失败", exc)
            return {"ok": False, "error": "打开浏览器失败：%s" % exc,
                    "url": RELEASES_LATEST_URL}
        _append_log("[INFO] 已打开仓库最新版本下载页：%s" % RELEASES_LATEST_URL)
        return {"ok": True, "url": RELEASES_LATEST_URL}

    def _api_pick_log_dest(self) -> dict:
        """弹出「另存为」对话框，仅返回用户选定的路径，不写文件。"""
        if os.name != "nt":
            return {"ok": False, "error": "当前系统不支持原生另存为对话框，请直接填写目标路径"}
        try:
            chosen = _pick_save_file_win32(
                "jinghe-log-%s.log" % time.strftime("%Y%m%d-%H%M%S"))
        except Exception as exc:
            _log_error("API:/api/pick-log-dest", "另存为对话框失败", exc)
            return {"ok": False, "error": "另存为对话框失败：%s" % exc}
        if not chosen:
            return {"ok": False, "cancelled": True}
        return {"ok": True, "path": chosen}

    def _api_export_log(self, target: str, errors_only: bool) -> dict:
        """把运行日志生成为指定文件；可选只保留报错/警告行，便于系统排查与提交反馈。"""
        if not target:
            picked = self._api_pick_log_dest()
            if not picked.get("ok"):
                return picked
            target = str(picked["path"])
        try:
            dest = Path(target).expanduser()
            if not dest.is_absolute():
                dest = (Path.cwd() / dest).resolve()
            else:
                dest = dest.resolve()
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": "目标路径无效：%s" % exc}
        protected = {LOG_FILE.resolve(),
                     LOG_FILE.with_name(LOG_FILE.name + ".1").resolve()}
        if dest in protected or dest.is_dir():
            return {"ok": False, "error": "不能覆盖原始日志文件或目录，请另选文件名"}

        snap = _env_snapshot()
        header = [
            "精核 · 运行日志导出",
            "导出时间: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
            "软件版本: %s" % snap.get("version"),
            "运行平台: %s" % snap.get("platform"),
            "Python  : %s" % snap.get("python"),
            "工作目录: %s" % snap.get("cwd"),
            "可执行文件: %s" % snap.get("executable"),
            "进程 PID: %s" % snap.get("pid"),
            "任务上下文: %s" % _job_context(),
            "导出模式: %s" % ("仅报错 / 警告行" if errors_only else "完整日志"),
            "原始日志: %s" % LOG_FILE,
            "=" * 60,
        ]
        raw = ""
        for src in (LOG_FILE.with_name(LOG_FILE.name + ".1"), LOG_FILE):
            try:
                if src.is_file():
                    raw += src.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        lines = raw.splitlines()
        if errors_only:
            marks = ("[ERROR]", "[WARN]", "[FATAL]", "Traceback", "组件=", "异常",
                     "环境状态:", "任务上下文=", "请求上下文=")
            keep: list[str] = []
            in_block = False
            for ln in lines:
                if any(m in ln for m in marks):
                    keep.append(ln)
                    in_block = True
                elif in_block and ln.startswith((" ", "\t")):
                    keep.append(ln)  # 环境状态明细 / 栈缩进一并保留
                else:
                    in_block = False
            lines = keep or ["（本次日志中未找到报错 / 警告记录）"]
        if not lines:
            lines = ["（日志暂无内容）"]
        text = "\n".join(header + lines) + "\n"
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(dest)
        except OSError as exc:
            _log_error("API:/api/export-log", "写日志导出文件失败", exc,
                       request=target)
            return {"ok": False, "error": "写入文件失败：%s" % exc}
        _append_log("[INFO] 运行日志已生成到指定文件：%s（%d 行，仅报错=%s）"
                    % (dest, len(lines), errors_only))
        return {"ok": True, "path": str(dest),
                "bytes": len(text.encode("utf-8")),
                "lines": len(lines), "errors_only": bool(errors_only)}

    def _api_pick_export_dest(self) -> dict:
        """原生另存为对话框：为数据导出选 .zip 目标路径。"""
        if os.name != "nt" or not hasattr(ctypes.windll, "comdlg32"):
            return {"ok": False, "error": "当前系统不支持原生另存为对话框，请直接填写目标路径"}
        try:
            chosen = _pick_save_file_win32(
                "精核数据备份-%s.zip" % time.strftime("%Y%m%d-%H%M%S"),
                filter_spec="ZIP 压缩包\0*.zip\0所有文件\0*.*\0\0",
                title=_EXPORT_TITLE,
                def_ext="zip",
            )
        except Exception as exc:
            _log_error("API:/api/pick-export-dest", "另存为对话框失败", exc)
            return {"ok": False, "error": "另存为对话框失败：%s" % exc}
        if not chosen:
            return {"ok": False, "cancelled": True}
        return {"ok": True, "path": chosen}

    def _api_export_data(self, target: str, *, include_logs: bool) -> dict:
        """把本机用户数据打包成 .zip 备份。

        覆盖范围（全部在 %LOCALAPPDATA%\\Jinghe 下，纯本机、不联网）：
          - settings.json   设置
          - kb/             知识库（sqlite + 源文档）
          - app.log / .1    运行日志（include_logs=True 时）

        只读取、不删除、不改动任何原始数据；备份文件写到用户指定路径。
        原子写入：先写 .tmp 再 replace，避免半截 zip。
        """
        if not target:
            picked = self._api_pick_export_dest()
            if not picked.get("ok"):
                return picked
            target = str(picked["path"])
        try:
            dest = Path(target).expanduser()
            dest = (dest if dest.is_absolute() else (Path.cwd() / dest)).resolve()
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": "目标路径无效：%s" % exc}
        if dest.is_dir():
            return {"ok": False, "error": "目标是一个文件夹，请填写 .zip 文件名"}
        if dest.suffix.lower() != ".zip":
            dest = dest.with_name(dest.name + ".zip")

        # 收集待打包文件（相对 LOG_DIR 的归档名）；缺失项跳过，不报错。
        entries: list[tuple[Path, str]] = []
        settings = LOG_DIR / "settings.json"
        if settings.is_file():
            entries.append((settings, "settings.json"))
        if KB_DIR.is_dir():
            for src in sorted(KB_DIR.rglob("*")):
                if src.is_file():
                    entries.append((src, "kb/" + src.relative_to(KB_DIR).as_posix()))
        if include_logs:
            for name in ("app.log", "app.log.1"):
                src = LOG_DIR / name
                if src.is_file():
                    entries.append((src, name))

        if not entries:
            return {"ok": False, "error": "本机暂无可导出的数据（设置 / 知识库 / 日志都不存在）"}

        stamp = time.strftime("%Y%m%d-%H%M%S")
        manifest = "\n".join([
            "精核 · 用户数据备份",
            "导出时间: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
            "软件版本: %s" % _env_snapshot().get("version"),
            "包含内容: %s" % "、".join(arc for _, arc in entries),
            "说明: settings.json 为设置，kb/ 为知识库，app.log 为运行日志。",
            "恢复: 关闭软件后，把对应文件放回 %LOCALAPPDATA%\\Jinghe 同名位置即可。",
            "=" * 60,
            "",
        ])
        tmp = dest.with_name(dest.name + ".tmp")
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("备份说明.txt", manifest.encode("utf-8"))
                for src, arc in entries:
                    zf.write(src, arc)
            tmp.replace(dest)
        except OSError as exc:
            _log_error("API:/api/export-data", "写数据备份 zip 失败", exc, request=target)
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
            return {"ok": False, "error": "写入备份失败：%s" % exc}

        size = dest.stat().st_size if dest.exists() else 0
        _append_log("[INFO] 用户数据已导出：%s（%d 项，%d 字节，含日志=%s）"
                    % (dest, len(entries), size, include_logs))
        return {"ok": True, "path": str(dest), "bytes": size,
                "entries": len(entries), "include_logs": bool(include_logs)}

    # ---------------------------- 阶段 2 / 3 后处理 ---------------------------- #
    def _api_summarize(self, outdir: str) -> dict:
        if not outdir:
            return {"ok": False, "error": "请先完成提取并指定输出目录"}
        out_abs = Path(outdir)
        if not out_abs.is_dir():
            return {"ok": False, "error": "输出目录不存在：%s" % outdir}
        merged = out_abs / "MERGED.md"
        if not merged.is_file():
            return {"ok": False, "error": "未找到 MERGED.md，请先完成提取"}
        try:
            text = merged.read_text(encoding="utf-8")
        except OSError as exc:
            return {"ok": False, "error": "读取 MERGED.md 失败：%s" % exc}
        summary = _extractive_summary(text)
        header = ("<!-- 精核 · 抽取式摘要（阶段 2 v1） -->\n"
                  "<!-- 生成时间 %s -->\n\n"
                  % time.strftime("%Y-%m-%d %H:%M:%S"))
        prov = out_abs / "provenance.json"
        if prov.is_file():
            try:
                data = json.loads(prov.read_text(encoding="utf-8"))
                entries = data.get("entries") or []
                if isinstance(entries, list):
                    success = sum(1 for e in entries
                                  if isinstance(e, dict) and e.get("status") == "成功")
                    total = len(entries)
                    header += ("> 来源：%d 个源文件，成功抽出 %d 份；本摘要为抽取式（取各节首段），"
                               "深度语义提炼需接入 LLM。\n\n" % (total, success))
            except Exception:
                pass
        out_path = out_abs / "SUMMARY.md"
        try:
            out_path.write_text(header + summary, encoding="utf-8")
        except OSError as exc:
            return {"ok": False, "error": "写入 SUMMARY.md 失败：%s" % exc}
        return {"ok": True, "path": str(out_path), "chars": len(header) + len(summary)}

    def _api_transcribe(self, inputs: list[str]) -> dict:
        """S1 预留的**通用音视频转写空心位**（契约锁死：恒诚实拒绝）。

        v1.3.10 修掉一个被契约点名的真实隐患：
        ``_STAGE3_AUDIO_EXT`` 是 ``MEDIA_EXT`` **并集**（含全部视频后缀），
        原实现据此判定会把视频文件也认作「可转写音视频」，一旦将来有人
        接线，就会把视频喂进音频路径——正是 CAPABILITY_CONTRACT v0.5 第 5 条
        明令禁止的「红线 2」。

        修法（不动被 test 锁死的常量与占位文案）：**在本方法内部先做
        视频拒收**，视频逐条回「不支持」并指向 ``/api/video/transcribe``，
        音频才继续走通用判定。端点本身仍恒返回 ok=False、绝不产出伪转写。

        注意：真实音视频能力早已由独立端点承接——
        音频走 ``/api/audio/transcribe``、视频走 ``/api/video/transcribe``，
        两者互相独立且都不走本路径。
        """
        if not inputs:
            return {"ok": False, "error": "请先选择音视频文件（阶段 3 预留格式）"}
        # ① 视频拒收优先于存在性判定（红线 2）：视频绝不走音频路径。
        videos = [p for p in inputs
                  if Path(p).suffix.lower() in format_registry.MEDIA_VIDEO]
        if videos:
            return {"ok": False,
                    "error": "不支持：视频不走通用音视频转写路径"
                             "（红线 2），已识别 %d 个视频文件；"
                             "请改用 /api/video/transcribe（独立 video handler）。"
                             % len(videos)}
        found = [p for p in inputs
                 if Path(p).suffix.lower() in _STAGE3_AUDIO_EXT and os.path.exists(p)]
        if not found:
            return {"ok": False, "error": "未找到可转写的音视频文件（支持 mp3/wav/mp4/mov 等）"}
        # 阶段 3 音视频转写：当前零依赖运行环境未内置专用转写器（刻意不引入重依赖），
        # 此处只诚实标记、绝不产出伪转写；接入转写后端后在此调用。
        return {"ok": False, "error":
                "阶段 3 音视频转写需专用转写器，当前零依赖运行环境未启用；"
                "已识别 %d 个音视频文件，请在启用转写后端后重试。"
                "（提示：音视频转写能力已由独立端点承接——音频用 /api/audio/transcribe，"
                "视频用 /api/video/transcribe。）" % len(found)}

    # ------------------- S2a · Word → .md 输入增强 ------------------- #
    def _api_word_inspect(self, inputs: list[str]) -> dict:
        """只读预检：不写任何文件、不创建目录，加密文档单列待人工授权。"""
        result = word_input.inspect(inputs)
        _append_log("[INFO] Word 输入增强预检：共 %d 个文件，可处理 %d 个"
                    % (result["total"], result["ready"]))
        return result

    def _api_word_enhance(self, inputs: list[str], outdir: str) -> dict:
        """生成独立 derived 产物；失败项不落空 md，冻结对账盘只读。"""
        target_dir = outdir or _LAST_OUTDIR
        if not target_dir:
            return {"ok": False,
                    "error": "请先指定输出目录（本次提取的输出路径）"}
        result = word_input.enhance(inputs, target_dir)
        if result.get("ok"):
            _append_log("[INFO] Word 输入增强完成：成功 %d / 共 %d，产物区 %s"
                        % (result["success"], result["total"],
                           result["derived_dir"]))
        else:
            _append_log("[WARN] Word 输入增强未产出文件：%s"
                        % result.get("error", "逐条原因见 results"))
        if not result.get("frozen_unchanged", True):
            _log_error("API:/api/word/enhance",
                       "新能力污染了阶段 1 冻结对账盘",
                       RuntimeError("frozen_unchanged=False"),
                       request=target_dir)
        return result

    # ------------------- S2b · .md → .docx 导出 ------------------- #
    def _api_word_export(self, inputs: list[str], outdir: str) -> dict:
        """只读 Markdown，生成独立 derived .docx；冻结对账盘全程只读。"""
        target_dir = outdir or _LAST_OUTDIR
        if not target_dir:
            return {"ok": False,
                    "error": "请先指定输出目录（本次提取的输出路径）"}
        result = word_export.export(inputs, target_dir)
        if result.get("ok"):
            _append_log("[INFO] Word 导出完成：成功 %d / 共 %d，产物区 %s"
                        % (result["success"], result["total"],
                           result["derived_dir"]))
        else:
            _append_log("[WARN] Word 导出未产出文件：%s"
                        % result.get("error", "逐条原因见 results"))
        if not result.get("frozen_unchanged", True):
            _log_error("API:/api/word/export",
                       "新能力污染了阶段 1 冻结对账盘",
                       RuntimeError("frozen_unchanged=False"),
                       request=target_dir)
        return result

    # ------------------- S3 · 音频 → .md（本机 whisper 适配器） ------------- #
    def _api_audio_inspect(self, inputs: list[str]) -> dict:
        """只读预检：视频拒收、缺工具诚实回显，不写任何文件、不创建目录。"""
        result = audio_transcribe.inspect(inputs)
        _append_log("[INFO] 音频转写预检：共 %d 个文件，可处理 %d 个"
                    % (result["total"], result["ready"]))
        return result

    def _api_audio_transcribe(self, inputs: list[str], outdir: str,
                              model: str = "") -> dict:
        """同步执行长任务，独立 Job 供 /api/audio/status 轮询与 /api/audio/cancel 取消。

        与阶段 1 的 `_JOB` 分开持有，避免污染 `/api/progress` 的事件队列和
        `md/` 件数对账；但仍复用 S1 的 Job 事件总线、子进程登记与超时看门狗。
        """
        global _AUDIO_JOB
        target_dir = outdir or _LAST_OUTDIR
        if not target_dir:
            return {"ok": False, "error": "请先指定输出目录（本次提取的输出路径）"}
        with _AUDIO_LOCK:
            current = _AUDIO_JOB
            if current is not None and current.running:
                return {"ok": False, "error": "已有音频转写任务在运行"}
            job = Job(list(inputs), target_dir)
            job.state = "running"
            _AUDIO_JOB = job
        # v2.2.0：超时取自 tuning 单一真源（v2.1.10 写成 DEFAULT_TIMEOUT
        # 显式传入 → 模块里的 tuning 分支永不触发，参数外置实际没生效，
        # 且与 link/subs 两条入口口径不一致）。看门狗同源。
        timeout = tuning.transcribe_timeout()
        stop = start_job_watchdog(job, timeout + 10.0)
        result: dict = {}
        try:
            result = audio_transcribe.transcribe(
                inputs, target_dir, job=job, refresh=True, timeout=timeout,
                model=model or audio_transcribe.DEFAULT_MODEL)
        except Exception as exc:  # 兜底：绝不把异常伪装成成功
            _log_error("API:/api/audio/transcribe", "转写任务异常", exc,
                       request=target_dir)
            result = {"ok": False, "error": "音频转写异常：%s" % exc,
                      "results": [], "success": 0, "failed": 0, "total": 0}
        finally:
            if stop is not None:
                stop.set()
            with _AUDIO_LOCK:
                job.running = False
                job.state = ("cancelled" if (job.cancelled or job.timed_out)
                             else ("done" if result.get("ok") else "failed"))
                job.summary = result
                job.error = result.get("error") or ""
        if result.get("ok"):
            _append_log("[INFO] 音频转写完成：成功 %d / 共 %d，产物区 %s"
                        % (result.get("success", 0), result.get("total", 0),
                           result.get("derived_dir", "")))
        else:
            _append_log("[WARN] 音频转写未产出文件：%s"
                        % result.get("error", "逐条原因见 results"))
        if not result.get("frozen_unchanged", True):
            _log_error("API:/api/audio/transcribe",
                       "新能力污染了阶段 1 冻结对账盘",
                       RuntimeError("frozen_unchanged=False"),
                       request=target_dir)
        return result

    def _api_audio_cancel(self) -> dict:
        """取消转写：状态收敛到 cancelled，并终止 whisper 派生的整棵进程树。"""
        with _AUDIO_LOCK:
            job = _AUDIO_JOB
        if job is None or not job.running:
            return {"ok": False, "error": "当前无音频转写任务"}
        job.cancelled = True
        job.terminate_children()
        job.add("log", "用户取消音频转写，已终止外部工具进程")
        return {"ok": True}

    def _api_audio_status(self, since: int) -> dict:
        """S3 转写进度：与阶段 1 的 /api/progress 同形，但独立事件队列。"""
        with _AUDIO_LOCK:
            job = _AUDIO_JOB
        if job is None:
            return {"events": [], "next": since, "running": False,
                    "summary": None, "state": "idle", "error": None,
                    "total": 0, "current": 0, "current_name": ""}
        with job.lock:
            events = [dict(ev) for ev in job.events if ev["i"] > since]
            return {
                "events": events,
                "next": events[-1]["i"] if events else since,
                "running": job.running,
                "summary": job.summary,
                "state": job.state,
                "error": job.error,
                "total": job.total,
                "current": job.current,
                "current_name": job.current_name,
            }

    # ------------------- S4 · 视频 → .md（独立 video handler） -------------- #
    def _api_video_inspect(self, inputs: list[str]) -> dict:
        """只读预检：音频拒收、缺工具诚实回显，不写任何文件、不创建目录。"""
        result = video_transcribe.inspect(inputs)
        _append_log("[INFO] 视频预检：共 %d 个文件，可处理 %d 个"
                    % (result["total"], result["ready"]))
        return result

    def _api_video_transcribe(self, inputs: list[str], outdir: str,
                              model: str = "") -> dict:
        """同步执行长任务，独立 _VIDEO_JOB 供 /api/video/status 轮询与 cancel。"""
        global _VIDEO_JOB
        target_dir = outdir or _LAST_OUTDIR
        if not target_dir:
            return {"ok": False, "error": "请先指定输出目录（本次提取的输出路径）"}
        with _VIDEO_LOCK:
            current = _VIDEO_JOB
            if current is not None and current.running:
                return {"ok": False, "error": "已有视频提取任务在运行"}
            job = Job(list(inputs), target_dir)
            job.state = "running"
            _VIDEO_JOB = job
        # v2.2.0：同音频路径——超时取自 tuning 单一真源
        timeout = tuning.video_timeout()
        stop = start_job_watchdog(job, timeout + 10.0)
        result: dict = {}
        try:
            result = video_transcribe.transcribe(
                inputs, target_dir, job=job, refresh=True, timeout=timeout,
                model=model or video_transcribe.DEFAULT_MODEL)
        except Exception as exc:  # 兜底：绝不把异常伪装成成功
            _log_error("API:/api/video/transcribe", "视频提取任务异常", exc,
                       request=target_dir)
            result = {"ok": False, "error": "视频提取异常：%s" % exc,
                      "results": [], "success": 0, "failed": 0, "total": 0}
        finally:
            if stop is not None:
                stop.set()
            with _VIDEO_LOCK:
                job.running = False
                job.state = ("cancelled" if (job.cancelled or job.timed_out)
                             else ("done" if result.get("ok") else "failed"))
                job.summary = result
                job.error = result.get("error") or ""
        if result.get("ok"):
            _append_log("[INFO] 视频提取完成：成功 %d / 共 %d，产物区 %s"
                        % (result.get("success", 0), result.get("total", 0),
                           result.get("derived_dir", "")))
        else:
            _append_log("[WARN] 视频提取未产出文件：%s"
                        % result.get("error", "逐条原因见 results"))
        if not result.get("frozen_unchanged", True):
            _log_error("API:/api/video/transcribe",
                       "新能力污染了阶段 1 冻结对账盘",
                       RuntimeError("frozen_unchanged=False"),
                       request=target_dir)
        return result

    def _api_video_cancel(self) -> dict:
        """取消提取：状态收敛到 cancelled，并终止 ffmpeg / whisper 进程树。"""
        with _VIDEO_LOCK:
            job = _VIDEO_JOB
        if job is None or not job.running:
            return {"ok": False, "error": "当前无视频提取任务"}
        job.cancelled = True
        job.terminate_children()
        job.add("log", "用户取消视频提取，已终止外部工具进程")
        return {"ok": True}

    def _api_video_status(self, since: int) -> dict:
        """S4 提取进度：与 /api/progress、/api/audio/status 完全隔离。"""
        with _VIDEO_LOCK:
            job = _VIDEO_JOB
        if job is None:
            return {"events": [], "next": since, "running": False,
                    "summary": None, "state": "idle", "error": None,
                    "total": 0, "current": 0, "current_name": ""}
        with job.lock:
            events = [dict(ev) for ev in job.events if ev["i"] > since]
            return {
                "events": events,
                "next": events[-1]["i"] if events else since,
                "running": job.running,
                "summary": job.summary,
                "state": job.state,
                "error": job.error,
                "total": job.total,
                "current": job.current,
                "current_name": job.current_name,
            }


# ---------------------------- v0.4.8 · 自更新 ---------------------------- #
    def _api_update_check(self) -> dict:
        """只查版本：返回当前版本与最新版本，由界面如实对比后再决定是否更新。

        这一步**不下载、不安装、不弹浏览器**，纯粹回答"现在最新是多少"。
        """
        info = self_update.check(_current_version())
        out = dict(info)
        out["checked_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return out

    def _api_update_start(self) -> dict:
        """启动自更新后台任务（查版本 → 下载 → 替换 → 重启），立即返回。"""
        if _shell_owns_update():
            return {"ok": False, "shell_owned": True,
                    "error": "桌面外壳已接管更新，请通过「检查更新」安装"}
        global _UPDATE_JOB
        with _UPDATE_LOCK:
            job = _UPDATE_JOB
            if job is not None and job.running:
                return {"ok": False, "error": "已有更新任务在运行"}
            job = Job([], "")
            job.state = "checking"
            job.total = 0
            job.current = 0
            _UPDATE_JOB = job
        thread = threading.Thread(target=self._run_update_job, args=(job,),
                                  name="jinghe-update", daemon=True)
        thread.start()
        return {"ok": True, "started": True, "state": job.state,
                "current": _current_version()}

    def _api_update_cancel(self) -> dict:
        """取消更新：下载循环会在下一次分块时中止并清理临时文件。"""
        with _UPDATE_LOCK:
            job = _UPDATE_JOB
        if job is None or not job.running:
            return {"ok": False, "error": "当前无更新任务"}
        job.cancelled = True
        job.add("log", "用户取消更新")
        return {"ok": True}

    def _api_update_apply(self) -> dict:
        """手动触发替换（正常流程由后台任务自动完成，这里是补救入口）。"""
        if _shell_owns_update():
            return {"ok": False, "shell_owned": True,
                    "error": "桌面外壳已接管更新，请通过「检查更新」安装"}
        with _UPDATE_LOCK:
            job = _UPDATE_JOB
        summary = job.summary if job is not None else None
        if not isinstance(summary, dict):
            return {"ok": False, "error": "没有可安装的更新"}
        staged = summary.get("staged")
        target = summary.get("target")
        if not staged or not target:
            return {"ok": False, "error": "没有可安装的更新"}
        inst = self_update.schedule_install(
            staged, target, version=str(summary.get("version") or ""))
        if not inst.get("ok"):
            return {"ok": False, "error": inst.get("error") or "无法安排更新替换"}
        _schedule_restart(2.0)
        return {"ok": True, "message": "更新已安装，程序即将重启"}

    def _api_update_status(self, since: int) -> dict:
        """自更新进度：独立事件队列，与阶段 1 / 音频 / 视频完全隔离。"""
        with _UPDATE_LOCK:
            job = _UPDATE_JOB
        if job is None:
            return {"events": [], "next": since, "running": False,
                    "state": "idle", "message": "", "progress": 0.0,
                    "percent": 0, "current": _current_version(),
                    "latest": None, "error": None}
        with job.lock:
            events = [dict(ev) for ev in job.events if ev["i"] > since]
            state = job.state
            err = job.error
            total = job.total
            current = job.current
        summary = job.summary if isinstance(job.summary, dict) else {}
        message = ""
        if events:
            message = str(events[-1].get("text") or "")
        pct = 0
        if total > 0:
            pct = int(max(0.0, min(1.0, current / float(total))) * 100)
        return {"events": events,
                "next": events[-1]["i"] if events else since,
                "running": job.running,
                "state": state,
                "message": message,
                "progress": pct / 100.0,
                "percent": pct,
                "current": _current_version(),
                "latest": summary.get("latest"),
                "error": err}

    def _run_update_job(self, job: Job) -> None:
        """自更新后台任务：查版本 → 下载 → 替换 → 安排重启。

        状态机：checking → downloading → installing → restarting → done。
        任何一步失败都收敛到 failed / cancelled，绝不谎报"更新完成"。
        """
        stop = start_job_watchdog(job, UPDATE_JOB_TIMEOUT)
        try:
            job.add("log", "正在查询最新版本…")
            info = self_update.check(_current_version())
            job.summary = info
            if info.get("offline"):
                job.error = info.get("error") or "无法连接版本服务"
                job.state = "failed"
                job.add("log", str(job.error))
                return
            if info.get("error") and not info.get("latest"):
                job.error = info.get("error")
                job.state = "failed"
                job.add("log", str(job.error))
                return
            if info.get("up_to_date") is True:
                job.state = "done"
                job.add("log", "已是最新版本 %s" % (info.get("latest") or ""))
                return
            if not (info.get("has_asset") and info.get("asset_url")):
                job.error = "新版本没有可下载的安装包（发布里没有 Jinghe*.exe）"
                job.state = "failed"
                job.add("log", str(job.error))
                return

            plan = self_update.install_plan()
            version = str(info.get("latest") or info.get("latest_version") or "")
            target = ""
            if plan.get("ok"):
                staged = str(plan.get("staged") or "")
                target = str(plan.get("target") or "")
            else:
                # 退化：无法自动替换（源码模式 / 程序目录只读）→ 落到下载文件夹并说明
                staged = self_update.fallback_path(version)
                job.add("log", str(plan.get("reason") or "无法自动替换程序文件"))
            job.state = "downloading"
            size = int(info.get("asset_size") or 0)
            last_pct = [-1]

            def _on_progress(got: int, total: int) -> None:
                whole = total or size or got
                pct = int(got * 100 / whole) if whole else 0
                if pct == last_pct[0]:
                    return
                last_pct[0] = pct
                job.total = whole
                job.current = got
                job.add("progress",
                        "正在下载 %d%%（%s / %s）"
                        % (pct, self_update.human_bytes(got),
                           self_update.human_bytes(whole)),
                        progress=pct / 100.0)

            res = self_update.download_asset(
                info["asset_url"], staged, progress=_on_progress,
                cancel_check=lambda: job.cancelled, expected_size=size)
            if not res.get("ok"):
                if res.get("cancelled"):
                    job.state = "cancelled"
                    job.error = "更新已取消"
                else:
                    job.state = "failed"
                    job.error = res.get("error") or "下载失败"
                job.add("log", str(job.error))
                return
            job.add("log", "下载完成：%s（%s）"
                    % (res.get("path"),
                       self_update.human_bytes(int(res.get("bytes") or 0))))
            job.summary = {"ok": True, "latest": info.get("latest"),
                           "version": version, "staged": staged,
                           "target": target,
                           "downloaded": True,
                           "download_path": res.get("path")}
            if not target:
                # 源码模式 / 目录只读：只能给出手动替换指引，绝不谎称已更新
                job.state = "done"
                job.add("log", "安装包已下载，请手动替换程序文件后重新启动")
                return
            job.state = "installing"
            job.add("log", "正在替换程序文件…")
            inst = self_update.schedule_install(staged, target, version=version)
            if not inst.get("ok"):
                job.state = "failed"
                job.error = inst.get("error") or "无法安排更新替换"
                job.add("log", "%s（安装包保留在 %s）" % (job.error, staged))
                return
            job.state = "restarting"
            job.add("log", "更新已安装，程序即将重启")
            _schedule_restart(2.0)
        except Exception as exc:
            _log_error("API:/api/update/start", "自更新任务异常", exc)
            job.state = "failed"
            job.error = "更新异常：%s" % exc
            job.add("log", str(job.error))
        finally:
            if stop is not None:
                stop.set()
            job.running = False


# --------------------------------------------------------------------------- #
# 启动器
# --------------------------------------------------------------------------- #
def find_edge() -> str | None:
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Edge"
        / "Application" / "msedge.exe",
    ]
    for path in candidates:
        try:
            if path.is_file():
                return str(path)
        except OSError:
            continue
    return shutil.which("msedge") or shutil.which("msedge.exe")


def _window_position(width: int = 1060, height: int = 720) -> str | None:
    """按主屏分辨率计算让窗口居中的 --window-position 参数。

    用未开 DPI 感知的 GetSystemMetrics（虚拟化坐标），与 Chromium 对
    --window-position 的解读在主屏上基本一致；偏上 1/3 更符合桌面窗口习惯。
    任何异常都返回 None——居中只是锦上添花，绝不能影响启动。
    """
    try:
        user32 = ctypes.windll.user32
        sw = user32.GetSystemMetrics(0)   # SM_CXSCREEN
        sh = user32.GetSystemMetrics(1)   # SM_CYSCREEN
        if sw <= 0 or sh <= 0:
            return None
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 3)
        return "--window-position=%d,%d" % (x, y)
    except Exception:
        return None


def open_window(url: str) -> None:
    edge = find_edge()
    if edge:
        try:
            cmd = [edge, "--app=%s" % url, "--window-size=1060,720"]
            pos = _window_position()
            if pos:
                cmd.append(pos)
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass
    # 无 Edge 或 Edge 启动失败：退回系统默认浏览器（如本机 Chrome）
    try:
        if webbrowser.open(url):
            return
    except Exception:
        pass
    # 所有自动打开方式都失败：明确告知用户服务地址，避免「双击无反应」
    try:
        import ctypes as _ct
        _ct.windll.user32.MessageBoxW(
            None,
            "精核已在后台启动，但无法自动打开窗口。\n\n请手动在浏览器打开：\n%s" % url,
            "精核",
            0x00000040,
        )
    except Exception:
        pass


class _Server(ThreadingHTTPServer):
    """把「客户端正常断开」与「真正的异常」分开处理。

    Edge 关闭窗口时会把预连接（浏览器 socket 预热）直接断开，socketserver
    默认会为每个这种 ConnectionResetError 打印一整页栈回溯——桌面端既刷屏，
    又把日志冲成噪音。连接类异常静默丢弃，其余异常走统一落盘
    （组件 + 环境状态 + 任务上下文），符合「报错要能定位」的要求。
    """

    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address) -> None:  # noqa: D102
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, BrokenPipeError,
                            ConnectionAbortedError, TimeoutError)):
            return
        _log_error("HTTP-连接", "请求处理线程异常",
                   exc if isinstance(exc, BaseException) else None,
                   request="%s:%s" % (client_address[0], client_address[1]))


def _port_in_use(host: str, port: int) -> bool:
    """端口是否已被占用。

    用 connect 探测而不是「bind 抛 10048」：ThreadingHTTPServer 开了
    SO_REUSEADDR，Windows 下重复 bind 同一端口不报错，但会让两个实例抢同一
    端口，其中一个在会话结束后变死端口，前端就会 Failed to fetch。
    """
    import socket as _sock
    probe = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
    probe.settimeout(0.5)
    try:
        probe.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        probe.close()


def _probe_running_instance(port: int) -> bool | None:
    """判断占用本机端口的是不是「精核自己」。

    True  = 确认是精核实例；False = 确认不是（端口被别的程序占用）；
    None  = 无法判定（对方不响应 / 返回不是本服务的 JSON），
            按「可能是自己」处理，保持旧行为不回归。
    """
    for _ in range(2):
        try:
            with urllib.request.urlopen(
                    "http://%s:%d/api/state" % (HOST, port), timeout=1.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data.get("app") == "jinghe"
        except Exception:
            time.sleep(0.3)
    return None


def _show_error_box(title: str, text: str) -> None:
    """桌面端弹窗告知用户。

    仅冻结态（windowed，无控制台）且非 --cli 时弹窗——--cli 会被父进程当
    子进程调用，弹窗会卡住自动化。源码模式由调用方打印到终端。
    """
    try:
        if getattr(sys, "frozen", False) and "--cli" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(None, text, title, 0x00000010)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    # 必须在任何 print 之前：管道默认 cp936 会把中文写成 GBK 乱码
    _reconfigure_streams()
    # 2026-11-17：日志保留期轮询（每小时清理 7 天前的 app-YYYY-MM-DD.log 归档）。
    # 跨天即时切割由 _LogSink 写入钩子负责，这里只做后台定期清理，互不抢锁。
    try:
        import log_rotate
        log_rotate.start_retention_watchdog(LOG_DIR, LOG_FILE)
    except Exception:
        pass
    args_list = list(sys.argv[1:] if argv is None else argv)

    # v0.4.8 替换执行器：`<新版 exe> --self-update --staged … --target … --pid …`
    # 由新版程序自己完成「等旧进程退出 → 覆盖 → 启动新版 → 失败回滚」，
    # 不依赖 PowerShell / cmd / 任何外部解释器。这里必须先于 --cli 与
    # argparse 处理，否则未知参数会让 argparse 直接报错退出。
    if self_update.UPDATE_FLAG in args_list:
        args_list.remove(self_update.UPDATE_FLAG)
        return int(self_update.run_helper_from_argv(args_list, logger=_append_log))

    # 冻结后 exe 自我重入：Jinghe.exe --cli -i ... -o ... 直接跑提取，不启动界面
    if "--cli" in args_list:
        args_list.remove("--cli")
        return int(extract.main(args_list))

    parser = argparse.ArgumentParser(description="精核 · 本地图形界面（纯标准库）")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="监听端口，默认 54321（固定，便于记忆与单实例保护）")
    parser.add_argument("--no-browser", action="store_true",
                        help="只启动服务，不打开窗口（测试用）")
    args = parser.parse_args(args_list)

    _prepare_runtime()
    # v2.2.5：把设置页里的可调参数写进环境变量，让 media/tuning.py 读到。
    # 优先级：环境变量 > 界面设置（用户显式设的环境变量不被界面覆盖）。
    try:
        _apply_tuning_settings()
    except Exception as exc:  # noqa: BLE001 - 参数注入失败不阻断启动
        _append_log("[WARN] 应用可调参数失败：%r" % (exc,))
    _log_startup_banner()

    # 组件 PATH 增强：把组件 bin（ffmpeg / VC++ 补充 DLL）与 venv Scripts
    # （whisper / yt-dlp CLI）注入**进程级** PATH，必须在任何媒体能力探测
    # 之前完成。
    # 为什么要放在启动时而不是等「相关组件」接口被调用时：
    # ensure_component_path() 此前只在 components.py 内部触发，于是 PATH
    # 注入依赖「用户先打开组件清单页」——用户若先点音频/视频转写，
    # /api/tools/probe 会因 which 找不到而误报「未找到 whisper / ffmpeg，
    # 请安装后重试」，而组件其实装得好好的（实测 enabled=false）。
    try:
        components.ensure_component_path()
    except Exception as exc:  # noqa: BLE001 - 失败只影响探测，不阻断启动
        _append_log("[WARN] 组件 PATH 注入失败（不影响启动）：%r" % (exc,))

    # 单实例保护（仅固定端口）：先 connect 本机端口，若已有人在 listen 则退出。
    # 不能用「bind 抛 10048」判断——ThreadingHTTPServer 开了 SO_REUSEADDR，
    # Windows 下重复 bind 同一端口不报错，但会让两个实例抢同一端口，其中一个
    # 在工具会话结束后变死端口，前端就会 Failed to fetch。connect 能真实探到
    # 是否有实例在 listen，比 bind 异常可靠。
    if args.port != 0 and _port_in_use(HOST, args.port):
        # 端口有人占：必须区分「精核自己已在运行」与「被别的程序占用」。
        # 误判成前者会弹出陌生页面，用户只会觉得软件坏了。
        who = _probe_running_instance(args.port)
        if who is False:
            msg = ("端口 %d 已被其他程序占用（不是精核）。\n\n"
                   "请关闭占用该端口的程序后重新启动精核。" % args.port)
            _append_log("[WARN] 端口 %d 被其他程序占用（非精核），拒绝启动" % args.port)
            print("[WARN] 端口 %d 被其他程序占用（非精核），请关闭占用程序后重试。"
                  % args.port, flush=True)
            _show_error_box("精核无法启动", msg)
            return 1
        _append_log("[INFO] 端口 %d 已有实例在运行" % args.port)
        if args.no_browser:
            print("[INFO] 端口 %d 已有实例在运行（请勿重复启动）" % args.port, flush=True)
        else:
            # 界面实例已在运行：再次唤起浏览器窗口，避免「双击无反应」
            open_window("http://127.0.0.1:%d/" % args.port)
            _append_log("[INFO] 已尝试唤起已有实例的窗口")
        return 0

    _sweep_run_dirs()  # 清掉上次异常退出遗留的本 pid 编码副本目录
    try:
        _n = _sweep_orphan_dirs()  # 再清已死进程遗留的孤儿目录（硬杀场景）
        try:
            # S4 临时目录孤儿清扫：只认 jinghe-run-video-* 前缀，
            # 绝不碰阶段 1 或 S3 的临时目录。
            video_transcribe.sweep_orphan_temps()
        except Exception:
            pass
        # v0.4.9：拖拽输入暂存目录的孤儿清扫（同 pid 归属安全边界）
        _sweep_drop_dirs()  # 本 pid 上次遗留
        _dn = _sweep_orphan_drop_dirs()  # 已死进程遗留
        if _n or _dn:
            _append_log("启动清理：移除 %d 个编码副本目录 / %d 个拖拽暂存目录" % (_n, _dn))
    except Exception as exc:
        _append_log("启动清理孤儿目录失败（不影响使用）：%r" % (exc,))
    capabilities()  # 预热：探测 extract.py 的 --version / --progress
    # v1.6.3：静默补齐——仅当设置开关被显式打开时才启动；默认关闭无行为。
    try:
        if bool(_load_settings().get("auto_install_components")):
            threading.Thread(target=components.auto_install_missing,
                             kwargs={"enabled": True}, daemon=True,
                             name="jinghe-auto-install").start()
    except Exception as _exc:
        _append_log("[WARN] 静默安装启动失败：%s" % type(_exc).__name__)

    # v0.4.8：清理上次更新遗留的暂存文件（<exe>.new.exe）。
    # 替换执行器就跑在那个文件里，删不掉；由新启动的程序接手，
    # 因此放到后台线程里带重试，绝不拖慢启动。
    try:
        threading.Thread(target=self_update.sweep_stale_staged, daemon=True,
                         name="jinghe-sweep-staged").start()
    except Exception:
        pass

    httpd = _Server((HOST, args.port), Handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    url = "http://127.0.0.1:%d/" % port
    print("[INFO] 精核 UI: %s" % url, flush=True)
    if not args.no_browser:
        open_window(url)
        # 关窗即退：窗口实例才有看门狗；--no-browser（测试/手动调试）永不自动退出
        _start_window_watchdog(httpd)
    # S13：启动应用内订阅调度（daemon 线程，随后端进程存活）。
    # 有到期订阅时按间隔自动拉取；启动时延迟补跑遗漏项（裁决③）。
    try:
        subscription_scheduler.start(
            str(DEFAULT_OUTDIR), str(KB_DIR))
    except Exception as exc:
        _append_log("[WARN] 订阅调度器启动失败：%s" % type(exc).__name__)
    try:
        httpd.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print("\n[INFO] 收到中断，正在退出", flush=True)
    finally:
        httpd.server_close()
    return 0


def _fatal(exc: BaseException) -> None:
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    _append_log("启动失败:\n" + tb)
    try:
        # --cli 模式绝不弹窗（会被父进程当子进程调用，弹窗会卡住自动化）
        if getattr(sys, "frozen", False) and "--cli" not in sys.argv:
            import ctypes as _ct
            _ct.windll.user32.MessageBoxW(
                None,
                "精核启动失败：%s\n\n日志：%s" % (exc, LOG_FILE),
                "精核",
                0x00000010,
            )
    except Exception:
        pass


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException as _exc:  # 启动阶段任何异常都要留痕
        _fatal(_exc)
        sys.exit(1)
