#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.6 · PDF 防伪水印重复绘制 守护测试。

【P1：提取产物被水印淹没】
某书 PDF 把 `www.epubit.com.cn` 在**同一坐标**重复绘制 40～100 次
（防伪水印叠加）。内置解析器此前忠实保留每次绘制 → 产物 92KB
里水印占 95%（5,127 次），最长连续 2,139 次，正文被淹没。

质量门禁没拦住：水印全是 ASCII 可打印字符（在 \\x20-\\x7e 内），
"合理字符占比" 99.8% > 60% 阈值 → 直接放行。这是门禁盲区。

修法：在 `_pdf_runs_to_text` 前折叠「同 x + 同 y + 同文本」的 run。
判定必须严格——**不同位置的相同文本**（表格重复列名、页眉重复词）
不能误删，否则会破坏正文。

【用户裁决】同类文件通病 → 改内核（extract.py），不改契约默许。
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

import extract as EX


class TestOverlapDedup(unittest.TestCase):
    """同坐标重叠 run 折叠。"""

    def test_01_same_coord_same_text(self):
        """同 x/y/文本 → 折叠为一个。"""
        runs = [(100.0, 200.0, "www.epubit.com.cn")] * 40
        kept, removed = EX._dedup_overlapping_runs(runs)
        self.assertEqual(len(kept), 1)
        self.assertEqual(removed, 39)

    def test_02_different_positions_kept(self):
        """**不同坐标**的相同文本必须保留（表格列名/重复词）。"""
        runs = [(100.0, 200.0, "合计"), (300.0, 200.0, "合计"),
                (100.0, 240.0, "合计")]
        kept, removed = EX._dedup_overlapping_runs(runs)
        self.assertEqual(len(kept), 3, "不同位置的相同文本被误删")
        self.assertEqual(removed, 0)

    def test_03_coord_grid(self):
        """坐标量化到 0.5 网格：同格折叠，跨格保留。"""
        runs = [(100.0, 200.0, "水印"), (100.1, 200.2, "水印"),
                (100.4, 200.4, "水印"), (101.0, 200.0, "水印")]
        kept, removed = EX._dedup_overlapping_runs(runs)
        # 100.0/100.1 → 100.0 格；100.4 → 100.5 格；101.0 → 101.0 格
        self.assertEqual(len(kept), 3, "跨网格的位置被误折叠")
        self.assertEqual(removed, 1)

    def test_04_different_text_same_pos(self):
        """同坐标但文本不同 → 保留（可能是分层排版）。"""
        runs = [(100.0, 200.0, "甲"), (100.0, 200.0, "乙")]
        kept, _ = EX._dedup_overlapping_runs(runs)
        self.assertEqual(len(kept), 2)

    def test_05_runs_to_text_calls_dedup(self):
        """_pdf_runs_to_text 必须调用去重（防止只加函数不接线）。"""
        runs = [(181.4, 204.9, "www.epubit.com.cn")] * 40
        text = EX._pdf_runs_to_text(runs)
        self.assertEqual(text.count("www.epubit.com.cn"), 1)

    def test_06_normal_pdf_unchanged(self):
        """正常 PDF（无重叠 run）行为不变。"""
        runs = [(10.0, 100.0, "第一章"), (10.0, 120.0, "正文内容")]
        text = EX._pdf_runs_to_text(runs)
        self.assertIn("第一章", text)
        self.assertIn("正文内容", text)


class TestRealPdf(unittest.TestCase):
    """真实书 PDF 端到端。"""

    def setUp(self):
        self.pdf = Path(
            "C:/Users/Administrator/Desktop/测试文件/"
            "《软技能：代码之外的生存指南》试读.pdf")
        if not self.pdf.is_file():
            self.skipTest("测试 PDF 不在（用户可能已清理）")

    def test_07_real_pdf_watermark_folded(self):
        """5,127 次 → 个位数量级（每页约 1 次）。"""
        data = self.pdf.read_bytes()
        objs = EX._pdf_objects(data)
        fmaps = EX._pdf_font_maps(objs)
        widths = EX._pdf_font_widths(objs)
        total = 0
        for content in EX._pdf_page_contents(objs, data):
            runs, _ = EX._pdf_text_runs(content, fmaps, widths)
            total += EX._pdf_runs_to_text(runs).count("www.epubit.com.cn")
        self.assertLess(total, 100, "水印仍被放大：%d 次" % total)

    def test_08_body_survives(self):
        """清洗后正文仍在（不能把正文一起去重掉）。"""
        data = self.pdf.read_bytes()
        objs = EX._pdf_objects(data)
        fmaps = EX._pdf_font_maps(objs)
        widths = EX._pdf_font_widths(objs)
        parts = []
        for content in EX._pdf_page_contents(objs, data):
            runs, _ = EX._pdf_text_runs(content, fmaps, widths)
            parts.append(EX._pdf_runs_to_text(runs))
        text = "\n".join(parts)
        for must in ("软技能", "John", "Sonmez"):
            self.assertIn(must, text, "正文丢失：%s" % must)


class TestFrozenContract(unittest.TestCase):
    """用户已授权改内核，但范围必须可控。"""

    def test_09_only_run_layer_touched(self):
        """改动只在 run 层，不动探测/分流/汇总主流程标记。"""
        src = (ROOT / "extract.py").read_text(encoding="utf-8")
        self.assertIn("def _dedup_overlapping_runs", src)
        self.assertIn("runs, _removed = _dedup_overlapping_runs(runs)", src)
        for marker in ("def main(", "def _pdf_extract(",
                       "def _pdf_runs_to_text("):
            self.assertIn(marker, src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
