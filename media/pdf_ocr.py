# -*- coding: utf-8 -*-
"""精核 · PDF 图片页 OCR 可选增强（独立后处理层，冻结内核 extract.py 零改动）。

设计约束：
* 主程序零第三方依赖（PyInstaller 打包不带 OCR 库）。OCR 引擎
  （pymupdf + rapidocr-onnxruntime）作为**组件**点击安装进软件自管 venv；
  本模块只派发子进程 venv python 执行 tools/ocr_worker.py。
* 无组件时明确回报不可用、不假成功、不伪装产物。
* 由 app.py 在提取任务完成后对「需 OCR」的扫描件 PDF 调用，产出补充 md。
* 失败一律返回 {ok:False, error}，由调用方如实留痕。

对外 API（v1.5.0 保持签名不变，内部引擎替换）：
    status() -> dict                          工具链探测结果（是否可用）
    ocr_pdf(pdf_path, max_pages=0) -> tuple    保留原签名；返回 (文本, 状态文案)
    ocr_pdf_to_md(pdf_path, outdir, ...) -> dict   OCR 并把结果写成 md

v1.7.2 增强（冻结内核 extract.py 零改动，全部在独立后处理层）：
    * worker 产出置信度旁车，本模块读回并随结果返回 quality 字段；
    * ocr_pdf_to_md 新增 force/max_pages 可选参数，修复「部分乱码但过质量门禁
      的件因已有 >40 字产物被误跳过」的漏洞——调用方可按 provenance 降级状态
      精确强制重跑；
    * 低置信度只在返回里提示，不阻断产物生成（诚实降级，不假成功）。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import media_runtime
import tuning  # v2.1.10：参数外置单一真源

__version__ = "0.3.0"

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# v2.1.7：页级并发数通过线程局部变量透传给 worker。
# 不用函数参数传递——``_ocr_pdf_raw`` 的签名被既有测试以 2 参 mock 覆盖
# （test_v172 / test_v211），加参数会破那些断言；用 local 传递则
# ``_ocr_pdf_raw`` 的调用形态保持逐字不变。
_JOBS = threading.local()


def _current_jobs() -> int:
    """当前线程的页级并发数（默认 1 = 串行，与旧版行为一致）。"""
    try:
        return max(1, int(getattr(_JOBS, "jobs", 1) or 1))
    except (TypeError, ValueError):
        return 1


def _resource_dir() -> Path:
    """打包后资源在 sys._MEIPASS（worker 随 datas 打进 tools/），源码态用项目根。"""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if base else Path(__file__).resolve().parent.parent


_ROOT = _resource_dir()
_WORKER = _ROOT / "tools" / "ocr_worker.py"
_CHECKER = _ROOT / "tools" / "check_ocr_quality.py"
_LOCALAPPDATA = os.environ.get("LOCALAPPDATA") or str(Path.home())
_COMPONENT_DIR = Path(_LOCALAPPDATA) / "Jinghe" / "components"
_VENV_PYTHON = _COMPONENT_DIR / "venv" / "Scripts" / "python.exe"

# 需要 venv 里真实可导入的包（探测与 OCR 前都校验）
_REQUIRED_MODULES = ("fitz", "rapidocr_onnxruntime")
_PROBED = False
_AVAILABLE = False
_REASON = ""


def _find_interpreter() -> str:
    """定位能跑 OCR 的 Python：优先组件 venv，其次当前解释器。"""
    if _VENV_PYTHON.is_file():
        return str(_VENV_PYTHON)
    return sys.executable


def _check_modules(py: str) -> tuple[bool, str]:
    """真跑一次 import 校验（不是只看文件在不在）。"""
    code = "import " + ", ".join(_REQUIRED_MODULES)
    try:
        r = subprocess.run(
            [py, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=60,
            creationflags=_CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, "探测 OCR 组件异常：%s" % exc
    if r.returncode == 0:
        return True, ""
    lines = (r.stdout or "").strip().splitlines()
    return False, lines[-1][:200] if lines else "OCR 组件不可用"


def status(force: bool = False) -> dict:
    """探测 OCR 组件是否可用（结果缓存，force=True 强制重探）。"""
    global _PROBED, _AVAILABLE, _REASON
    if not _PROBED or force:
        _PROBED = True
        py = _find_interpreter()
        ok, reason = _check_modules(py)
        # 用了当前解释器但没装包 → 明确提示去设置页点「启用」
        if not ok and py == sys.executable:
            reason = "未安装 OCR 组件（请在 设置 · 组件 中点击启用）"
        _AVAILABLE = ok
        _REASON = reason
    return {
        "ok": True,
        "available": _AVAILABLE,
        "reason": "" if _AVAILABLE else _REASON,
        "hint": "在「设置 · 组件」中点击启用「扫描件 OCR」，"
                "系统会自动安装识别引擎，之后扫描件 PDF 的图片页将自动识别",
    }


def _read_quality(out_txt: Path) -> dict:
    """读 worker 写出的置信度旁车；缺失时返回空 dict（旧版 worker 兼容）。"""
    side = Path(str(out_txt) + ".meta.json")
    if not side.is_file():
        return {}
    try:
        import json
        data = json.loads(side.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _quality_hint(quality: dict) -> str:
    """把置信度翻成可写进日志的短文案；无数据返回空串。"""
    if not quality:
        return ""
    avg = quality.get("avg_confidence")
    low = quality.get("low_confidence_pages") or []
    parts: list[str] = []
    if isinstance(avg, (int, float)):
        parts.append("平均置信度 %.2f" % float(avg))
    if low:
        parts.append("低置信页 %s（建议复核）" %
                     ",".join(str(p) for p in low[:8]))
    return "，".join(parts)


def _quality_report(text: str, quality: dict) -> dict:
    """动态加载 check_ocr_quality.py 做 6 项质量检查（不进 hiddenimports）。

    checker 随 datas 打进 tools/，路径由 _resource_dir() 统一解析，
    源码态/冻结态一致。任何异常都降级为「不可用 + 原因」，绝不阻断产物。
    """
    try:
        import importlib.util
        if not _CHECKER.is_file():
            return {"可用": False, "原因": "质量检查脚本缺失"}
        spec = importlib.util.spec_from_file_location(
            "_jinghe_quality_checker", str(_CHECKER))
        if not spec or not spec.loader:
            return {"可用": False, "原因": "质量检查脚本加载失败"}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        report = mod.check(
            text,
            expected_pages=int(quality.get("pages_ocr") or 0),
            anchors=[])
        return {
            "可用": True,
            "指标": report,
            "结论": "需复核" if report.get("验收") != "通过" else "正常",
        }
    except Exception as exc:  # noqa: BLE001 - 质量增强，绝不影响 OCR 成功
        return {"可用": False, "原因": str(exc)[:120]}


# 多 PDF 并发 OCR 时，read→merge→write 必须在同一把锁内，否则会丢条目
# （write_provenance 内部的锁只护住单次写，护不住「读旧值到写回」这段窗口）。
_PROV_MERGE_LOCK = threading.Lock()


def _merge_provenance(outdir: Path, new_entries: list) -> list:
    """合并既有 provenance_media.json 的 entries（与 audio/video 同范式）。

    整段 read+merge+write 在模块级锁内串行化，避免并发 OCR 互相覆盖。
    """
    with _PROV_MERGE_LOCK:
        old = media_runtime.read_provenance(outdir)
        prior = old.get("entries") if isinstance(old, dict) else None
        entries = list(prior) if isinstance(prior, list) else []
        entries.extend(new_entries)
        media_runtime.write_provenance(outdir, entries=entries)
        return entries


def _anchored_body(text: str, quality: dict, doc_id: str) -> str:
    """按 worker 的逐页边界插入块级锚点（真实页码）。

    page_blocks 来自 worker sidecar（v2.1.1+）；旧版 worker 无此字段时
    诚实降级为「无锚点正文」，绝不编造页码。锚点从后往前插，避免偏移失效。
    """
    blocks = quality.get("page_blocks") or []
    if not blocks or not doc_id:
        return text
    inserts: list[tuple[int, str]] = []
    for idx, b in enumerate(sorted(blocks, key=lambda x: x.get("start", 0)), 1):
        start = b.get("start")
        if not isinstance(start, int) or not (0 <= start <= len(text)):
            continue
        line = "%d..%d" % (b.get("start", 0) + 1, b.get("end", 0))
        anchor = media_runtime.block_anchor(
            doc_id, idx, page=b.get("page"), line=line)
        inserts.append((start, anchor + "\n"))
    out = text
    for pos, anchor in reversed(inserts):
        out = out[:pos] + anchor + out[pos:]
    return out


def _ocr_provenance_entry(pdf: Path, md: Path, quality: dict) -> dict:
    """OCR 产物的可追溯条目（不参与阶段 1 件数对账）。"""
    item = {
        "capability": "pdf_ocr",
        "name": pdf.name,
        "format": ".pdf",
        "status": "成功",
        "reason": "",
        "converter": "rapidocr-onnxruntime (OCR 后处理)",
        "tool": {"name": "rapidocr-onnxruntime",
                 "version": (quality.get("engine") or "").replace(
                     "rapidocr-onnxruntime", "").strip()},
        "path": str(md),
        "doc_id": "",
        "pages": quality.get("pages_ocr", 0),
        "anchors": ["block", "page", "line"] if quality.get("page_blocks") else [],
    }
    try:
        info = media_runtime.source_info(pdf)
        item["doc_id"] = info["doc_id"]
        item["sha256"] = info["sha256"]
    except OSError:
        pass
    if quality.get("avg_confidence") is not None:
        item["avg_confidence"] = quality["avg_confidence"]
    if quality.get("low_confidence_pages"):
        item["low_confidence_pages"] = quality["low_confidence_pages"]
    return item


def _confidence_level(avg) -> str:
    """置信度分级：高/中/低/未知。只做标注，不改状态语义、不阻断产物。"""
    if not isinstance(avg, (int, float)):
        return "未知"
    v = float(avg)
    if v >= 0.85:
        return "高"
    if v >= 0.65:
        return "中"
    return "低（建议复核）"


def _ocr_pdf_raw(pdf_path: str | Path, max_pages: int = 0) -> tuple[str, str, dict]:
    """内部：返回 (文本, 状态文案, 质量字典)。失败抛异常。"""
    st = status()
    if not st["available"]:
        raise RuntimeError(st["reason"] or "OCR 组件未安装")
    pdf = Path(pdf_path)
    if not pdf.is_file():
        raise RuntimeError("PDF 不存在：%s" % pdf)
    if not _WORKER.is_file():
        raise RuntimeError("OCR worker 缺失：%s" % _WORKER)

    tmpdir = Path(tempfile.mkdtemp(prefix="jinghe-ocr-"))
    out_txt = tmpdir / "ocr.txt"
    try:
        cmd = [_find_interpreter(), str(_WORKER), str(pdf), str(out_txt)]
        if max_pages > 0:
            cmd.extend(["--max-pages", str(max_pages)])
        # v2.1.7：页级并发（worker 内进程池）。不传 = 串行（旧行为）。
        jobs = _current_jobs()
        if jobs > 1:
            cmd.extend(["--jobs", str(jobs)])
        # v2.1.8：Popen + 轮询——OCR 期间可读进度旁车并回调上报。
        # stdout 重定向到临时文件（仍与 stderr 合并），避免 PIPE 写满死锁；
        # 错误文案仍取该日志最后一行 [:200]，语义与 subprocess.run 一致。
        log_path = tmpdir / "worker.log"
        progress_path = Path(str(out_txt) + ".progress.json")
        with log_path.open("wb") as log_fh:
            proc = subprocess.Popen(
                cmd, stdout=log_fh, stderr=subprocess.STDOUT,
                creationflags=_CREATE_NO_WINDOW)
            timeout_sec = tuning.ocr_timeout()
            deadline = time.monotonic() + timeout_sec
            last_progress = -1
            while proc.poll() is None:
                if time.monotonic() >= deadline:
                    proc.kill()
                    proc.wait()
                    raise subprocess.TimeoutExpired(cmd, timeout_sec)
                # 读进度旁车 → 回调（节流在回调侧做，这里只读文件）
                try:
                    data = json.loads(
                        progress_path.read_text(encoding="utf-8"))
                    page = int(data.get("page") or 0)
                    total = int(data.get("total") or 0)
                    if page > last_progress and page > 0:
                        last_progress = page
                        cb = getattr(_JOBS, "on_progress", None)
                        if callable(cb):
                            cb(page, total)
                except Exception:
                    pass
                time.sleep(0.3)
            proc.wait()
        detail = log_path.read_text(
            encoding="utf-8", errors="replace").strip().splitlines()
        if proc.returncode != 0:
            msg = detail[-1][:200] if detail else "OCR 子进程失败"
            raise RuntimeError(msg)
        text = out_txt.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            raise RuntimeError("OCR 未识别出任何文字")
        quality = _read_quality(out_txt)
        # v2.1.1：逐页边界随质量旁车带出（旧版 worker 无此字段 → 无锚点降级）
        blocks = quality.get("page_blocks")
        if isinstance(blocks, list):
            quality["page_blocks"] = [
                b for b in blocks if isinstance(b, dict)
                and isinstance(b.get("start"), int) and isinstance(b.get("end"), int)
                and 0 <= b["start"] < b["end"]
            ]
        # v2.1.0：叠加泛化后的 6 项质量报告（书特定锚点/页数已泛化，
        # 不套用《软技能》的 73 页与专名）。失败只写进 quality，
        # 绝不阻断产物——沿用「诚实降级」语义。
        if quality:
            quality["report"] = _quality_report(text, quality)
            quality["confidence_level"] = _confidence_level(
                quality.get("avg_confidence"))
        state = "成功（OCR）"
        hint = _quality_hint(quality)
        if hint:
            state += "，" + hint
        if quality.get("report"):
            verdict = quality["report"].get("验收", "")
            if verdict:
                state += "，质量%s" % verdict
        # 置信度 + 质量报告随结果带出，供上层写入日志/UI（不阻断产物）
        return text, state, quality
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


def ocr_pdf(pdf_path: str | Path, max_pages: int = 0) -> tuple[str, str]:
    """对 PDF 做 OCR，返回 (合并文本, 状态文案)（v1.5.0 签名保持不变）。"""
    text, state, _quality = _ocr_pdf_raw(pdf_path, max_pages)
    return text, state


def ocr_pdf_to_md(pdf_path: str | Path, outdir: str | Path,
                  force: bool = False, max_pages: int = 0,
                  jobs: int = 1) -> dict:
    """OCR 指定 PDF 并把结果写成 outdir 下的同名 md。

    force=False（默认）：已有 >40 字且非「需先 OCR」的产物时跳过，保持旧行为。
    force=True：忽略已有产物强制重跑——用于 provenance 标记为 CID 降级 /
    疑似扫描件但内核仍产出疑似乱码的件；此时即使已有产物也以 OCR 结果覆盖。

    jobs（v2.1.7）：页级并发数（>1 时 worker 内起进程池并行 OCR 各页）。
    默认 1 = 串行，行为与旧版逐字一致；并行不可用时 worker 自动退回串行。

    返回值在 v1.5.0 的 ok/skipped/path/state/chars 基础上新增 quality 字段。
    """
    pdf = Path(pdf_path)
    out = Path(outdir)
    try:
        md = out / (pdf.stem + ".md")
        if not force and md.exists():
            existing = md.read_text(encoding="utf-8", errors="replace").strip()
            if existing and "需先 OCR" not in existing and len(existing) > 40:
                return {"ok": True, "skipped": True, "path": str(md),
                        "state": "已有文本产物", "chars": len(existing),
                        "quality": {}}

        # v2.1.7：页级并发数经线程局部透传——``_ocr_pdf_raw`` 的调用形态
        # 保持 2 个位置参数不变（既有测试以 2 参 mock 覆盖它）。
        prev_jobs = getattr(_JOBS, "jobs", None)
        _JOBS.jobs = max(1, int(jobs or 1))
        try:
            text, state, quality = _ocr_pdf_raw(pdf, max_pages)
        finally:
            _JOBS.jobs = prev_jobs
        out.mkdir(parents=True, exist_ok=True)
        # 溯源注释：标记这是 OCR 后处理产物（含质量信息），不写冻结对账盘
        header = "<!-- ocr: engine=rapidocr-onnxruntime"
        if quality:
            header += ", avg_conf=%s" % quality.get("avg_confidence", "n/a")
            low = quality.get("low_confidence_pages") or []
            if low:
                header += ", low_pages=%s" % ",".join(str(p) for p in low[:8])
            # v2.1.0：质量摘要随产物落盘（溯源注释一行，用户点开 md 即见）。
            # 不新增 sidecar 文件，不污染 derived/ 产物计数（契约 §1.7）。
            level = quality.get("confidence_level")
            report = quality.get("report") or {}
            if level:
                header += ", confidence=%s" % level
            if report.get("可用"):
                metrics = report.get("指标") or {}
                header += ", quality=%s" % metrics.get("验收", report.get("结论", "未知"))
                header += ", gaiji=%s, wm=%s, shard=%s" % (
                    metrics.get("①控制字符/乱码", "n/a"),
                    metrics.get("②水印循环行", "n/a"),
                    metrics.get("⑥单字符碎片行", "n/a"))
        header += " -->\n"
        # v2.1.1：补标准 8 字段 src 注释（doc_id/sha256 来自源 PDF 字节）+
        # 逐页块级锚点（worker 提供真实页界）。产物在 outdir 根，不碰 out/md/
        # 冻结对账盘。source_info 失败或无页界时诚实降级，不影响产物写出。
        doc_id, anchor_keys = "", []
        try:
            info = media_runtime.source_info(pdf)
            doc_id = info["doc_id"]
            anchor_keys = ["block", "page", "line"] if quality.get("page_blocks") else ["none"]
            src_comment = media_runtime.source_comment(
                pdf, ".pdf", "rapidocr-onnxruntime (OCR 后处理)",
                anchors=anchor_keys, stamp=time.strftime("%Y-%m-%d %H:%M:%S"))
            header += src_comment + "\n"
        except OSError:
            pass
        body = _anchored_body(text, quality, doc_id)
        md.write_text(header + "# %s\n\n%s\n" % (pdf.name, body), encoding="utf-8")
        # provenance 留痕：合并既有 entries，不覆盖 audio/video/word 的记录
        try:
            entry = _ocr_provenance_entry(pdf, md, quality)
            _merge_provenance(out, [entry])  # 内部已含 read+merge+原子 write
        except (OSError, ValueError):
            pass  # provenance 是溯源增强，失败不影响 OCR 产物成功
        return {"ok": True, "skipped": False, "path": str(md),
                "state": state, "chars": len(text), "quality": quality}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
