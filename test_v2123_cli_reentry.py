#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.3 · 打包态自我重入修复 守护测试。

【P0：打包版完全无法提取文件】
真机复现（v2.2.2 打包版 + 点击「开始提取」）：
    state=failed, error="extract.py 退出码 5："（**无任何子进程输出**）

根因：PyInstaller 6.x 的 onefile（windowed）父进程启动时会向子进程传
``_PYI_APPLICATION_HOME_DIR`` / ``_PYI_ARCHIVE_FILE`` /
``_PYI_PARENT_PROCESS_LEVEL``，子进程据此**跳过解压、复用父进程的 _MEI
目录**；windowed 模式下这条复用路径失败 → 子进程立即以退出码 5 退出。

实测对照：
- 普通 Python → 同名 exe：成功
- 普通 Python → 改名 exe：成功
- onefile 父进程 → 同名 exe：**失败（5）**
- onefile 父进程 → 改名 exe：**失败（5）**

修法：冻结态不再直接自重入，而是把主 exe **复制成另一个文件名**再执行
（bootloader 的归档校验对不上就会重新解压 → 全新解压路径正常工作），
并清除上述复用环境变量。副本按「路径+大小+mtime」缓存，避免每个任务
复制 10MB；atexit 兜底清理。

**这是打包态独有的问题**，源码模式（python app.py）完全正常，
因此**必须有守护测试锁住**，否则下一次打包就会静默回归。
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs", "tools"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestExtractCmd(unittest.TestCase):
    """冻结态命令构造。"""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("ap_cmd", ROOT / "app.py")
        self.ap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.ap)

    def test_01_frozen_uses_copy(self):
        """冻结态用改名副本，不直接自重入。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("_cli_copy_path()", src)
        self.assertIn("return [str(exe), \"--cli\"] + list(extra)", src)

    def test_02_source_mode_unchanged(self):
        """源码模式仍跑 extract.py（不引入副本机制）。"""
        cmd = self.ap._extract_cmd(["--version"])
        self.assertTrue(cmd[0].endswith("python.exe") or "python" in cmd[0].lower(),
                        "源码模式应走当前解释器")
        self.assertTrue(any(str(c).endswith("extract.py") for c in cmd))

    def test_03_child_env_clears_pyi(self):
        """子进程环境必须清掉 PyInstaller 的父进程复用变量。"""
        env = self.ap._child_env()
        for k in ("_MEIPASS2", "_PYI_PARENT_PROCESS_LEVEL",
                  "_PYI_APPLICATION_HOME_DIR", "_PYI_ARCHIVE_FILE"):
            self.assertNotIn(k, env, "环境里仍带 %s" % k)

    def test_04_child_env_keeps_encoding(self):
        """清理不能误伤编码设置。"""
        env = self.ap._child_env()
        self.assertEqual(env.get("PYTHONIOENCODING"), "utf-8")
        self.assertEqual(env.get("PYTHONUTF8"), "1")


class TestCliCopy(unittest.TestCase):
    """改名副本机制。"""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("ap_copy", ROOT / "app.py")
        self.ap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.ap)

    def test_05_copy_is_renamed(self):
        """副本必须换个名字（归档校验靠它触发重新解压）。"""
        src = Path(sys.executable)
        got = self.ap._cli_copy_path()
        if got == src:
            self.skipTest("源码模式下不复制（sys.executable 不是产物 exe）")
        self.assertNotEqual(got.name, src.name)
        self.assertTrue(got.is_file())

    def test_06_copy_cached(self):
        """同一 exe 反复调用只复制一次（10MB/任务不可接受）。"""
        a = self.ap._cli_copy_path()
        b = self.ap._cli_copy_path()
        self.assertEqual(str(a), str(b))

    def test_07_sweep_removes(self):
        """atexit 清理能删掉副本。"""
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "x.exe"
            f.write_bytes(b"x")
            self.ap._CLI_COPIES.add(str(f))
            self.ap._sweep_cli_copies()
            self.assertFalse(f.exists())
            self.assertEqual(len(self.ap._CLI_COPIES), 0)


class TestNoSilentRegression(unittest.TestCase):
    """防止再次静默回归：能力探测失败不许再被吞掉。"""

    def test_08_probe_failure_logged(self):
        """探测失败必须写日志（此前 except: pass 让问题毫无痕迹）。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("        except Exception:\n            pass\n        _CAP = cap",
                         src)
        self.assertIn("能力探测失败", src)

    def test_09_frozen_files_untouched(self):
        for rel in ("SPEC.md", "test_extract.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("_cli_copy_path", src)
            self.assertNotIn("_PYI_ARCHIVE_FILE", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
