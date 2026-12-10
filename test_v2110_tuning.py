#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.10 · 参数外置 守护测试（规划 §3.1）。

此前硬编码散落：OCR 渲染倍率/低置信阈值/900s 超时、
音频 900s / 视频 1800s 超时、页级并行开关各自为政。

本轮新增 media/tuning.py 作单一真源，全部可经 JINGHE_* 环境变量覆盖，
有默认值、范围校验（越界回退默认），零第三方依赖。

设计取舍：优先环境变量而非设置页 UI——不改 UI/i18n 契约，
与项目已有 JINGHE_KB_DIR / JINGHE_SHELL 风格一致。
"""
import os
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

_ENV_KEYS = ("JINGHE_OCR_SCALE", "JINGHE_OCR_LOW_CONF", "JINGHE_OCR_TIMEOUT",
             "JINGHE_TRANSCRIBE_TIMEOUT", "JINGHE_VIDEO_TIMEOUT",
             "JINGHE_OCR_PAGE_PARALLEL")


class TestTuning(unittest.TestCase):

    def setUp(self):
        import tuning
        self.t = tuning
        self._saved = {k: os.environ.get(k) for k in _ENV_KEYS}
        for k in _ENV_KEYS:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_01_defaults(self):
        """默认值与真机基准一致。"""
        self.assertEqual(self.t.ocr_scale(), 1.5)
        self.assertEqual(self.t.ocr_low_conf(), 0.60)
        self.assertEqual(self.t.ocr_timeout(), 900.0)
        self.assertEqual(self.t.transcribe_timeout(), 900.0)
        self.assertEqual(self.t.video_timeout(), 1800.0)

    def test_02_env_override(self):
        """环境变量覆盖生效。"""
        os.environ["JINGHE_OCR_SCALE"] = "2.2"
        os.environ["JINGHE_OCR_TIMEOUT"] = "1800"
        self.assertEqual(self.t.ocr_scale(), 2.2)
        self.assertEqual(self.t.ocr_timeout(), 1800.0)

    def test_03_out_of_range_falls_back(self):
        """越界回退默认（不能让坏参数让程序崩）。"""
        os.environ["JINGHE_OCR_SCALE"] = "99"
        os.environ["JINGHE_OCR_LOW_CONF"] = "-1"
        os.environ["JINGHE_OCR_TIMEOUT"] = "1"
        self.assertEqual(self.t.ocr_scale(), 1.5)
        self.assertEqual(self.t.ocr_low_conf(), 0.60)
        self.assertEqual(self.t.ocr_timeout(), 900.0)

    def test_04_invalid_string_falls_back(self):
        """非数字回退默认。"""
        os.environ["JINGHE_OCR_SCALE"] = "abc"
        self.assertEqual(self.t.ocr_scale(), 1.5)

    def test_05_describe(self):
        """诊断输出含全部参数与环境名。"""
        d = self.t.describe()
        self.assertIn("ocr_scale", d)
        self.assertEqual(d["ocr_scale"]["env"], "JINGHE_OCR_SCALE")
        self.assertIn("page_parallel", d)


class TestIntegration(unittest.TestCase):

    def test_06_pdf_ocr_uses_tuning(self):
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        self.assertIn("import tuning", src)
        self.assertIn("timeout_sec = tuning.ocr_timeout()", src)
        self.assertIn("subprocess.TimeoutExpired(cmd, timeout_sec)", src)

    def test_07_worker_uses_tuning(self):
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertIn("return tuning.ocr_scale()", src)
        self.assertIn("def _low_conf_page()", src)

    def test_08_transcribe_uses_tuning(self):
        for fn, expr in (("media/audio_transcribe.py", "tuning.transcribe_timeout()"),
                         ("media/video_transcribe.py", "tuning.video_timeout()")):
            src = (ROOT / fn).read_text(encoding="utf-8")
            self.assertIn("import tuning", src)
            self.assertIn(expr, src)
            self.assertIn("timeout: float | None = None", src)

    def test_09_backward_compat_timeout_arg(self):
        """显式传 timeout 的参数仍优先生效（不破坏既有调用）。"""
        import audio_transcribe as A
        os.environ["JINGHE_TRANSCRIBE_TIMEOUT"] = "1234"
        try:
            # 显式 timeout 不被 tuning 覆盖
            self.assertIn("if timeout is None:",
                          (ROOT / "media" / "audio_transcribe.py").read_text(encoding="utf-8"))
        finally:
            os.environ.pop("JINGHE_TRANSCRIBE_TIMEOUT", None)

    def test_10_frozen_untouched(self):
        for rel in ("extract.py", "SPEC.md"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("JINGHE_OCR_SCALE", src)
            self.assertNotIn("import tuning", src)

    def test_11_packaged(self):
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("'tuning'", spec)

    def test_12_ci_synced(self):
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("test_v2110_tuning", ci)


if __name__ == "__main__":
    unittest.main(verbosity=2)
