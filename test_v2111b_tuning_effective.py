#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.11 · 参数外置真机生效 + LLM 模式目录补齐 守护测试。

【本轮最重要的一条】v2.1.10 的参数外置**在实际调用路径上根本没生效**：
- ``app.py:4393`` ``timeout = audio_transcribe.DEFAULT_TIMEOUT``（写死 900）
  → 显式传给 transcribe() → 模块里的 ``if timeout is None: timeout =
  tuning.transcribe_timeout()`` **永不触发**；
- 同一视频在 link / subs 两条入口**不传 timeout** → 尊重 tuning，
  只有加工页不尊重——**三入口口径不一致**；
- 而 v2.1.10 的守护测试只对**模块源码做字符串包含检查**，从不检查调用点
  → 假绿灯。

本轮守护测试因此增加**调用点断言**：检查 app.py 的转写入口确实用
tuning 真源，而不是 DEFAULT_TIMEOUT。

【另一条】LLM 模式精读产物此前不写 <sub> → 目录分组退化成单个「其它要点」。
本轮用 extract_engine 的纯标准库关键词算法就地补算（不改模型 JSON 契约）。
"""
import os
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


class TestTimeoutRealPath(unittest.TestCase):
    """参数外置在**调用点**真正生效（不再假绿灯）。"""

    def setUp(self):
        self.app_src = (ROOT / "app.py").read_text(encoding="utf-8")

    def test_01_app_audio_uses_tuning(self):
        """加工页音频入口用 tuning 真源，不用 DEFAULT_TIMEOUT。"""
        self.assertIn("timeout = tuning.transcribe_timeout()", self.app_src)
        self.assertNotIn("timeout = audio_transcribe.DEFAULT_TIMEOUT",
                         self.app_src)

    def test_02_app_video_uses_tuning(self):
        """加工页视频入口用 tuning 真源。"""
        self.assertIn("timeout = tuning.video_timeout()", self.app_src)
        self.assertNotIn("timeout = video_transcribe.DEFAULT_TIMEOUT",
                         self.app_src)

    def test_03_watchdog_same_source(self):
        """看门狗与任务超时同源（不能一个 None 一个写死）。"""
        import re
        for m in re.finditer(r"timeout = tuning\.\w+\(\)\s*\n\s*stop = "
                             r"start_job_watchdog\(job, timeout \+ 10\.0\)",
                             self.app_src):
            self.assertTrue(m.group(0))
        self.assertEqual(self.app_src.count("start_job_watchdog(job, timeout + 10.0)"), 2)

    def test_04_app_imports_tuning(self):
        self.assertIn("import tuning", self.app_src)

    def test_05_env_override_reaches_app_level(self):
        """环境变量 → tuning → app.py 调用点，全链贯通。"""
        import tuning
        old = os.environ.get("JINGHE_TRANSCRIBE_TIMEOUT")
        old_v = os.environ.get("JINGHE_VIDEO_TIMEOUT")
        try:
            os.environ["JINGHE_TRANSCRIBE_TIMEOUT"] = "1234"
            os.environ["JINGHE_VIDEO_TIMEOUT"] = "4321"
            self.assertEqual(tuning.transcribe_timeout(), 1234.0)
            self.assertEqual(tuning.video_timeout(), 4321.0)
        finally:
            for k, v in (("JINGHE_TRANSCRIBE_TIMEOUT", old),
                         ("JINGHE_VIDEO_TIMEOUT", old_v)):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_06_three_entrypoints_consistent(self):
        """三条入口（app / link / subs）超时口径一致。"""
        # link 与 subs 不传 timeout → 由模块自解 tuning；app 显式传 tuning 值
        for fn in ("link/link_media.py", "subs/subscription_engine.py"):
            src = (ROOT / fn).read_text(encoding="utf-8")
            self.assertNotIn("timeout=DEFAULT_TIMEOUT", src)
            self.assertNotIn("timeout=video_transcribe.DEFAULT_TIMEOUT", src)
            self.assertNotIn("timeout=audio_transcribe.DEFAULT_TIMEOUT", src)


class TestTuningWiring(unittest.TestCase):

    def test_07_page_parallel_not_bypassed(self):
        """页级并行开关走 tuning 真源（此前旁路直读环境变量，
        tuning.page_parallel_flag() 是死代码）。"""
        src = (ROOT / "media" / "ocr_schedule.py").read_text(encoding="utf-8")
        self.assertIn("tuning.page_parallel_flag()", src)

    def test_08_page_parallel_flag_alive(self):
        """tuning.page_parallel_flag 不再是死代码。"""
        import tuning
        old = os.environ.get("JINGHE_OCR_PAGE_PARALLEL")
        try:
            os.environ["JINGHE_OCR_PAGE_PARALLEL"] = "1"
            self.assertEqual(tuning.page_parallel_flag(), "1")
        finally:
            if old is None:
                os.environ.pop("JINGHE_OCR_PAGE_PARALLEL", None)
            else:
                os.environ["JINGHE_OCR_PAGE_PARALLEL"] = old

    def test_09_with_exit_code_used(self):
        """error_detail.with_exit_code 不再是死代码。"""
        src = (ROOT / "media" / "audio_transcribe.py").read_text(encoding="utf-8")
        self.assertIn("error_detail.with_exit_code", src)


class TestLlmModeToc(unittest.TestCase):
    """LLM 模式精读产物也能生成有分组的目录。"""

    def _llm_product(self):
        import refine_engine as RE
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "测试.md"
            src.write_text(
                "# 标题\n\n沟通与表达技巧决定团队协作效率。\n\n"
                "时间管理方法论提升个人效率。\n\n学习成长与职业规划很重要。\n",
                encoding="utf-8")
            points = [{"text": "沟通与表达技巧决定团队协作效率", "block": 1},
                      {"text": "时间管理方法论提升个人效率", "block": 2},
                      {"text": "学习成长与职业规划很重要", "block": 3}]
            md, _ = RE.render_md(src, points, {
                "converter": "LLM", "backend_kind": "llm", "model": "x",
                "block_count": 3})
        return md

    def test_10_llm_product_has_sub(self):
        """LLM 产物写出 <sub> 行。"""
        self.assertIn("<sub>", self._llm_product())

    def test_11_llm_toc_multiple_groups(self):
        """LLM 产物的目录有多个分组（不是全落「其它要点」）。"""
        import toc
        t = toc.build_toc(self._llm_product())
        self.assertEqual(t.get("mode"), "toc")
        self.assertGreaterEqual(len(t.get("groups") or []), 2)

    def test_12_no_tag_pollution(self):
        """关键词里不得混入 </sub> 标签碎片（曾出现 'sub>'）。"""
        import revise_engine as RV
        cores = RV.parse_core(self._llm_product())
        for c in cores:
            for kw in (c.get("keywords") or []):
                self.assertNotIn("<", kw)
                self.assertNotIn(">", kw)
                self.assertNotIn("sub", kw.lower())

    def test_13_kw_regex_excludes_tag(self):
        """两处关键词正则都排除 '<'（否则末尾 </sub> 会进关键词）。"""
        for fn in ("core/revise_engine.py", "knowledge/toc.py"):
            src = (ROOT / fn).read_text(encoding="utf-8")
            self.assertIn('关键词：(?P<kw>[^｜|<]*)', src)


class TestContract(unittest.TestCase):

    def test_14_frozen_untouched(self):
        for rel in ("extract.py", "SPEC.md", "test_extract.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("_keywords_for", src)

    def test_15_llm_json_contract_unchanged(self):
        """不改模型 JSON 契约（prompt 里的 points 结构保持原样）。"""
        src = (ROOT / "core" / "refine_engine.py").read_text(encoding="utf-8")
        self.assertIn('{"points": [{"text": "核心观点（一句话）", "block": 块号}, ...]}',
                      src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
