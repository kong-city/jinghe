#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.5 · 前端 JS 语法守护 + 可调参数设置页 守护测试。

【为什么要有这个文件】
v2.1.11 引入过一个多余右括号（`ui/app.js` 修订页预览那行），**跨 4 个版本
（v2.2.1～v2.2.4）没被发现**——因为：
- CI 只跑 Python 测试，**测不到 JS 语法**；
- 而一个 JS 语法错误会让整个 ``app.js`` 无法执行 → **前端白屏**，
  后端 API 全部正常，最难察觉。

本文件做两件事：
1. **语法守护**：用 Node 的 ``--check``（若可用）或一个轻量括号/引号平衡
   检查器，断言所有前端 JS 文件语法正确；
2. **设置页守护**：可调参数必须有控件、回填、收集，且后端区间是唯一真源。

【可调参数设置页（v2.2.5）】
此前用户只能改 ``JINGHE_*`` 环境变量来调 OCR 倍率 / 阈值 / 超时；
现在 GUI 里也能改。优先级：**环境变量 > 界面设置**。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

JS_FILES = ["ui/app.js", "ui/i18n.js", "electron/main.js", "electron/preload.js"]

# 可调参数：控件 id ↔ tuning 参数名
PARAM_CONTROLS = {
    "setOcrScale": "ocr_scale",
    "setOcrLowConf": "ocr_low_conf",
    "setOcrTimeout": "ocr_timeout",
    "setTranscribeTimeout": "transcribe_timeout",
    "setVideoTimeout": "video_timeout",
}


class TestJsSyntax(unittest.TestCase):
    """前端 JS 语法必须正确（白屏的根因）。"""

    def test_01_node_check_available(self):
        """Node 可用时，用真正的解析器检查。"""
        if not shutil.which("node"):
            self.skipTest("本机无 node（CI 有）")
        for rel in JS_FILES:
            with self.subTest(file=rel):
                r = subprocess.run(["node", "--check", str(ROOT / rel)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0,
                                 "%s 语法错误：%s" % (rel, r.stderr[:300]))

    def test_02_balanced_brackets_fallback(self):
        """无 Node 时的兜底：括号/引号平衡检查（能抓最常见的错法）。"""
        if shutil.which("node"):
            self.skipTest("有 node，用真正的解析器")
        for rel in JS_FILES:
            text = (ROOT / rel).read_text(encoding="utf-8")
            # 粗略去掉字符串与注释，避免把文案里的括号算进去
            stripped = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            stripped = re.sub(r"//[^\n]*", "", stripped)
            stripped = re.sub(r'"(?:[^"\\]|\\.)*"', '""', stripped)
            stripped = re.sub(r"'(?:[^'\\]|\\.)*'", "''", stripped)
            stripped = re.sub(r"`(?:[^`\\]|\\.)*`", "``", stripped)
            for open_c, close_c in (("{", "}"), ("(", ")"), ("[", "]")):
                self.assertEqual(stripped.count(open_c), stripped.count(close_c),
                                 "%s 的 %s%s 不平衡" % (rel, open_c, close_c))

    def test_03_no_known_bad_pattern(self):
        """守住当初那个具体错误形态（多余右括号）。"""
        src = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn('无法读取 md 预览，请打开产物查看）");', src)


class TestTuningBackend(unittest.TestCase):
    """后端：参数收敛、优先级、注入。"""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "media"))
        import tuning
        self.tuning = tuning

    def test_04_normalize_clamps(self):
        """越界 → 默认值；合法值原样返回。"""
        self.assertEqual(self.tuning.normalize("ocr_scale", 99), 1.5)
        self.assertEqual(self.tuning.normalize("ocr_scale", 0.1), 1.5)
        self.assertEqual(self.tuning.normalize("ocr_scale", 2.0), 2.0)
        self.assertEqual(self.tuning.normalize("ocr_timeout", "abc"), 900.0)

    def test_05_env_priority(self):
        """环境变量优先于界面设置（启动时 apply 不覆盖已设的环境变量）。"""
        import os
        old = os.environ.get("JINGHE_OCR_SCALE")
        try:
            os.environ["JINGHE_OCR_SCALE"] = "2.5"
            self.tuning.apply_overrides({"ocr_scale": 1.2}, override_env=False)
            self.assertEqual(self.tuning.get("ocr_scale"), 2.5)
            # 用户刚点保存 → 界面值优先
            self.tuning.apply_overrides({"ocr_scale": 1.2}, override_env=True)
            self.assertEqual(self.tuning.get("ocr_scale"), 1.2)
        finally:
            if old is None:
                os.environ.pop("JINGHE_OCR_SCALE", None)
            else:
                os.environ["JINGHE_OCR_SCALE"] = old

    def test_06_describe_has_ranges(self):
        """describe 必须带 min/max（前端不硬编码范围）。"""
        d = self.tuning.describe()
        for name in ("ocr_scale", "ocr_low_conf", "ocr_timeout",
                     "transcribe_timeout", "video_timeout"):
            self.assertIn("min", d[name])
            self.assertIn("max", d[name])

    def test_07_state_exposes_tuning(self):
        """/api/state 带上 tuning（设置页据此渲染区间）。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('"tuning": tuning.describe()', src)


class TestTuningFrontend(unittest.TestCase):
    """前端：控件、回填、收集。"""

    def setUp(self):
        self.html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        self.js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")

    def test_08_controls_exist(self):
        """6 个控件都在 DOM 里。"""
        for cid in list(PARAM_CONTROLS) + ["setPageParallel"]:
            self.assertIn('id="%s"' % cid, self.html, "缺控件 %s" % cid)

    def test_09_controls_mapped(self):
        """el 映射齐全（否则前端拿到 null，控件不生效）。"""
        for cid in PARAM_CONTROLS:
            self.assertIn('%s: $("%s")' % (cid, cid), self.js)

    def test_10_fills_and_reads(self):
        """回填与收集都要处理 tuning 段。"""
        self.assertIn("settings.tuning", self.js)
        self.assertIn("tuning:", self.js)
        for param in PARAM_CONTROLS.values():
            self.assertIn(param, self.js)

    def test_11_page_parallel_three_states(self):
        """页级并行是三态（自动/强制开/强制关）。"""
        self.assertIn('id="setPageParallel"', self.html)
        self.assertIn('value=""', self.html)
        self.assertIn('value="1"', self.html)
        self.assertIn('value="0"', self.html)

    def test_12_no_new_api_path(self):
        """不新增 API 路径（沿用 /api/settings 与 /api/state）。"""
        self.assertNotIn("/api/tuning", self.js)
        self.assertNotIn("/api/settings/tuning", self.js)


class TestI18nContract(unittest.TestCase):
    """i18n：新增文案要有中英条目，且不新增 nav/page（否则破既有守护）。"""

    def setUp(self):
        self.i18n = (ROOT / "ui" / "i18n.js").read_text(encoding="utf-8")

    def test_13_new_labels_have_entries(self):
        """新增的 8 个文案在 i18n.js 里有中英条目。"""
        labels = ["可调参数", "OCR 渲染倍率", "OCR 低置信阈值",
                  "OCR 单文件超时（秒）", "音频转写超时（秒）",
                  "视频处理超时（秒）", "OCR 页级并行",
                  "自动（按核数判定）"]
        for lab in labels:
            self.assertIn('"%s"' % lab, self.i18n, "i18n 缺条目：%s" % lab)

    def test_14_nav_page_untouched(self):
        """不新增 nav/page（既有守护断言 nav.* 与 page.* 齐全）。"""
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('data-goto="tuning"', html)
        self.assertNotIn('id="page-tuning"', html)

    def test_15_settings_whitelist_has_tuning(self):
        """后端设置白名单要认 tuning 段。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('if "tuning" in data:', src)


class TestI18nConsistency(unittest.TestCase):
    """防 R1 / R2 复发（专家指出的真实风险）。"""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "tools"))
        self.html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")

    def _en_map(self):
        from i18n_en_map import EN  # noqa: WPS433
        return EN

    def test_16_pending_subset_of_en(self):
        """待翻译清单里的每个 key 都必须有英文（否则 test_16 会红）。"""
        keys = json.loads((ROOT / "tools" / "i18n_pending_en.json")
                          .read_text(encoding="utf-8"))
        keys = list(keys.keys()) if isinstance(keys, dict) else list(keys)
        en = self._en_map()
        missing = [k for k in keys if not en.get(k)]
        self.assertEqual(missing, [], "缺英文翻译：%s" % missing[:5])

    def test_17_new_labels_in_pending(self):
        """新增的可调参数文案必须在待翻译清单里（否则重跑 i18n_convert 会丢）。"""
        keys = json.loads((ROOT / "tools" / "i18n_pending_en.json")
                          .read_text(encoding="utf-8"))
        keys = set(keys.keys()) if isinstance(keys, dict) else set(keys)
        for lab in ("可调参数", "OCR 渲染倍率", "OCR 页级并行", "强制开启"):
            self.assertIn(lab, keys, "待翻译清单缺：%s" % lab)

    def test_18_html_keys_all_have_en(self):
        """index.html 里出现的 data-i18n 文案都必须有英文（切英文不露中文）。"""
        en = self._en_map()
        keys = set(re.findall(r'data-i18n(?:-ph|-aria|-title)?="([^"]+)"', self.html))
        # 语义 key（nav.* / group.* / page.*）的英文在 i18n.js 的手写 en 段，
        # 不在 EN 真源表里 → 这里只查**中文原文** key
        keys = {k for k in keys
                if not k.startswith(("nav.", "group.", "page.", "sideKb."))}
        missing = sorted(k for k in keys if not en.get(k))
        self.assertEqual(missing, [], "这些文案切英文时仍是中文：%s" % missing[:5])

    def test_19_no_hardcoded_range_in_html(self):
        """防 R2：合法区间不得硬编码在 HTML（后端是唯一真源）。"""
        for cid in ("setOcrScale", "setOcrLowConf", "setOcrTimeout",
                    "setTranscribeTimeout", "setVideoTimeout"):
            m = re.search(r'id="%s"[^>]*' % cid, self.html)
            self.assertIsNotNone(m, "缺控件 %s" % cid)
            self.assertNotIn("min=", m.group(0),
                             "%s 的 min 仍硬编码在 HTML" % cid)
            self.assertNotIn("max=", m.group(0),
                             "%s 的 max 仍硬编码在 HTML" % cid)

    def test_20_reset_restores_defaults(self):
        """「恢复默认」必须真正回到默认值（清掉进程内覆盖）。"""
        sys.path.insert(0, str(ROOT / "media"))
        import tuning
        old = os.environ.get("JINGHE_OCR_SCALE")
        try:
            tuning.apply_overrides({"ocr_scale": 2.4}, override_env=True)
            self.assertEqual(tuning.get("ocr_scale"), 2.4)
            tuning.reset_overrides()
            self.assertEqual(tuning.get("ocr_scale"), 1.5)
        finally:
            if old is None:
                os.environ.pop("JINGHE_OCR_SCALE", None)
            else:
                os.environ["JINGHE_OCR_SCALE"] = old

    def test_21_reset_button_submits_tuning(self):
        """前端的「恢复默认」要一并提交 tuning 段。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        seg = js[js.index('el.btnResetSettings.addEventListener'):]
        seg = seg[:seg.index('});', seg.index('已恢复默认'))]
        self.assertIn("tuning: {}", seg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
