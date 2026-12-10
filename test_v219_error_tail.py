#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.9 · 外部工具错误提示保尾 守护测试。

真机缺陷：whisper 因 torch 的 shm.dll 加载失败（WinError 126）退出码 1，
旧实现 ``stderr.strip()[:200]`` **从头截**，用户只看到：

    Traceback (most recent call last):
      File "<frozen runpy>", line 203, ...

真正有用的 ``OSError: [WinError 126] ... shm.dll`` 在末尾，被切掉了。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs", "tools"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TRACEBACK = '''Traceback (most recent call last):
  File "<frozen runpy>", line 203, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "whisper.EXE\\__main__.py", line 2, in <module>
    from whisper.transcribe import cli
  File "whisper\\__init__.py", line 8, in <module>
    import torch
OSError: [WinError 126] 找不到指定的模块。 Error loading torch/lib/shm.dll'''


class TestTailDetail(unittest.TestCase):

    def setUp(self):
        import error_detail
        self.m = error_detail

    def test_01_key_error_visible(self):
        """关键异常行（shm.dll）必须在摘要里。"""
        got = self.m.tail_detail(TRACEBACK)
        self.assertIn("OSError", got)
        self.assertIn("shm.dll", got)

    def test_02_no_useless_stack_head(self):
        """不要把无用的 traceback 开头塞给用户。"""
        got = self.m.tail_detail(TRACEBACK)
        self.assertNotIn("runpy", got)
        self.assertNotIn("_run_module_as_main", got)

    def test_03_with_exit_code(self):
        """组装后的文案含退出码 + 根因。"""
        got = self.m.with_exit_code(1, TRACEBACK)
        self.assertIn("退出码 1", got)
        self.assertIn("shm.dll", got)

    def test_04_empty_input(self):
        """空输出不抛异常。"""
        self.assertEqual(self.m.tail_detail(""), "")
        self.assertIn("无错误输出", self.m.with_exit_code(2, ""))

    def test_05_no_exception_line(self):
        """没有异常行时取最后几行（如 ffmpeg 的多行错误）。"""
        got = self.m.tail_detail("line1\nline2\nInvalid data found when processing input")
        self.assertIn("Invalid data", got)

    def test_06_limit_respected(self):
        """长度上限生效。"""
        got = self.m.tail_detail(TRACEBACK, limit=80)
        self.assertLessEqual(len(got), 80)


class TestIntegration(unittest.TestCase):

    def test_07_audio_uses_tail(self):
        src = (ROOT / "media" / "audio_transcribe.py").read_text(encoding="utf-8")
        self.assertIn("import error_detail", src)
        self.assertIn("error_detail.tail_detail", src)
        self.assertNotIn('(res["stderr"] or "").strip()[:300]', src)

    def test_08_video_uses_tail(self):
        src = (ROOT / "media" / "video_transcribe.py").read_text(encoding="utf-8")
        self.assertIn("import error_detail", src)
        self.assertGreaterEqual(src.count("error_detail.tail_detail"), 3)
        self.assertNotIn('(res["stderr"] or "").strip()[:200]', src)

    def test_09_frozen_untouched(self):
        for rel in ("extract.py", "SPEC.md"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("error_detail", src)

    def test_10_packaged(self):
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("'error_detail'", spec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
