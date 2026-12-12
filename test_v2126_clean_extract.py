#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.6 · 提取文本清洗 守护测试。

用户裁决（2026-12-12）：剔除水印/重复/乱码碎片、页眉页脚/CIP版权页/ISBN 行、
只留正文章节；**彻底删除，不要剔除清单**。

核心风险：**误删正文**。所以测试必须双向验证：
- 正向：水印/乱码/CIP 确实被删；
- 反向：正文实词保留 ≥80%，关键句还在。
"""
import re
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

import clean_extract as CE


class TestWatermarkRemoval(unittest.TestCase):

    def test_01_watermark_lines_removed(self):
        """整行水印（含竖排拆字）全部删除。"""
        src = ("正文第一行\n"
               "www.epubit.com.cn\n" * 40 +
               "w\nw\nw\n.\ne\np\nu\nb\ni\nt\n.\nc\no\nm\n.\nc\nn\n"
               "正文第二行\n")
        out = CE.clean_extracted_text(src, keep_structure=False)
        self.assertNotIn("www.epubit.com.cn", out)
        self.assertIn("正文第一行", out)
        self.assertIn("正文第二行", out)

    def test_02_control_char_noise(self):
        """CID 乱码残渣（控制字符）被清除。"""
        src = "正文\x00\x01\x1f内容\x7f正常"
        out = CE.clean_extracted_text(src, keep_structure=False)
        for ch in "\x00\x01\x1f\x7f":
            self.assertNotIn(ch, out)

    def test_03_cip_block_removed(self):
        """CIP/版权页区块删除，正文保留。"""
        src = ("本书精彩内容\n"
               "通过构建个人品牌开拓职业生涯。\n"
               "美术编辑：董志桢\n"
               "分类建议：计算机／IT人文\n"
               "人民邮电出版社网址：www.ptpress.com.cn\n"
               "01-2015-1436\n"
               "59.00\n")
        out = CE.clean_extracted_text(src, keep_structure=False)
        self.assertIn("通过构建个人品牌", out)
        for junk in ("美术编辑", "分类建议", "01-2015", "59.00"):
            self.assertNotIn(junk, out)

    def test_04_repeat_lines_folded(self):
        """连续 ≥3 次相同行折叠为 1 次。"""
        src = "标题\n" + "重复内容\n" * 10 + "结尾\n"
        out = CE.clean_extracted_text(src, keep_structure=False)
        self.assertEqual(out.count("重复内容"), 1)

    def test_05_different_position_same_line_kept(self):
        """非连续位置出现的相同行不折叠（表格/重复引用）。"""
        src = "甲\n重复\n乙\n重复\n丙\n重复\n"
        out = CE.clean_extracted_text(src, keep_structure=False)
        self.assertEqual(out.count("重复"), 3)


class TestNoOverDelete(unittest.TestCase):
    """防误删：正文必须保留。"""

    def test_06_real_body_sentences(self):
        """真实正文关键句保留。"""
        src = ("对大多数软件开发人员而言，编码才是有趣的，\n"
               "而如何与客户、同事以及经理们打交道。\n"
               "www.epubit.com.cn\n" * 5 +
               "本书由71章组成，每章都有采取行动一节。\n")
        out = CE.clean_extracted_text(src, keep_structure=False)
        for s in ("对大多数软件开发人员而言", "编码才是有趣的",
                  "如何与客户", "本书由71章组成", "采取行动"):
            self.assertIn(s, out, "正文句被误删：%s" % s)

    def test_07_real_pdf_body_coverage(self):
        """真实 PDF：清洗后保留 ≥80% 的内核原文实词。"""
        raw = Path("C:/Users/Administrator/Desktop/测试文件/"
                   "_clean_v2/md/001-_软技能_代码之外的生存指南_试读.md")
        clean = Path("C:/Users/Administrator/Desktop/测试文件/"
                     "_clean_v2/derived/001-_软技能_代码之外的生存指南_试读_干净.md")
        if not (raw.is_file() and clean.is_file()):
            self.skipTest("真实产物不在（用户可能已清理）")
        a = set(re.findall(r"[\u4e00-\u9fff]{2,6}",
                           re.sub(r"<!--.*?-->", " ",
                                  raw.read_text(encoding="utf-8", errors="replace"),
                                  flags=re.S)))
        b = set(re.findall(r"[\u4e00-\u9fff]{2,6}",
                           clean.read_text(encoding="utf-8", errors="replace")))
        cov = len(a & b) / len(a)
        self.assertGreaterEqual(cov, 0.8, "正文词覆盖率只有 %.1f%%" % (cov * 100))

    def test_08_no_watermark_in_result(self):
        """真实清洗产物水印为 0。"""
        p = Path("C:/Users/Administrator/Desktop/测试文件/"
                 "_clean_v2/derived/001-_软技能_代码之外的生存指南_试读_干净.md")
        if not p.is_file():
            self.skipTest("产物不在")
        self.assertNotIn("www.epubit.com.cn",
                         p.read_text(encoding="utf-8", errors="replace"))


class TestPipeline(unittest.TestCase):
    """接入链路与交付形态。"""

    def test_09_module_in_media_and_spec(self):
        """模块在 media/（pathex 内），且已加 hiddenimport。"""
        self.assertTrue((ROOT / "media" / "clean_extract.py").is_file())
        self.assertIn("'clean_extract'", (ROOT / "build.spec").read_text(
            encoding="utf-8"))

    def test_10_wired_in_app(self):
        """后处理链路已接线。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("def _clean_text_postprocess", src)
        self.assertIn("_clean_text_postprocess(job)", src)
        self.assertIn("derived", src)

    def test_10c_prefers_richest_source(self):
        """清洗必须选**信息量最大**的来源（OCR 版面产物远全于文字层）。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("cands", src)
        self.assertIn("score >", src)
        self.assertIn("_目录与连贯", src)

    def test_10b_ocr_products_also_cleaned(self):
        """**OCR 产物也必须被清洗**——打包版多走 OCR，漏了就白做。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("<!-- ocr:", src)
        self.assertIn('"format: .pdf" in text', src)

    def test_11_no_manifest_file(self):
        """用户裁决：不要剔除清单——模块里不写清单产物。"""
        src = (ROOT / "media" / "clean_extract.py").read_text(encoding="utf-8")
        for bad in ("_剔除清单", "removed_manifest", "removed_list.md"):
            self.assertNotIn(bad, src)


class TestAnchorPagination(unittest.TestCase):
    """v2.2.7：OCR 路径的页码定位（用产物自带锚点，不再从 PDF 反推）。"""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "media"))
        import pdf_paginate
        self.pp = pdf_paginate

    SAMPLE = (
        "<!-- src: doc_66cf7a7c18c0 | path: x.pdf | format: .pdf "
        "| converter: 内置零依赖解析 | extracted: 2026-01-01 | size: 10 "
        "| sha256: x | anchors: page,block,line -->\n"
        "<!-- anchor: doc_66cf7a7c18c0 | block: 1 | page: 1 | line: 1..10 -->\n"
        "第一页正文\n第二行\n"
        "<!-- anchor: doc_66cf7a7c18c0 | block: 2 | page: 2 | line: 11..20 -->\n"
        "第二页正文\n")

    def test_21_blocks_from_anchors(self):
        """从自带锚点还原逐页切块。"""
        r = self.pp.blocks_from_existing_anchors(self.SAMPLE)
        self.assertTrue(r["ok"])
        self.assertEqual(r["pages"], 2)
        self.assertIn("第一页正文", r["blocks"][0]["text"])
        self.assertIn("第二页正文", r["blocks"][1]["text"])

    def test_22_render_no_duplicate(self):
        """渲染的逐页产物不得重复全文。"""
        info = self.pp.blocks_from_existing_anchors(self.SAMPLE)
        out = self.pp.render_paginated(self.SAMPLE, "x.pdf", info)
        self.assertEqual(out.count("第一页正文"), 1)
        self.assertIn("page: 1", out)
        self.assertIn("page: 2", out)

    def test_23_no_anchors_returns_not_ok(self):
        """无锚点 → ok=False（绝不编造页码）。"""
        r = self.pp.blocks_from_existing_anchors("普通正文，没有锚点")
        self.assertFalse(r["ok"])

    def test_24_app_prefers_own_anchors(self):
        """app.py 必须优先用自带锚点，再回退 PDF 反推。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("blocks_from_existing_anchors", src)
        i = src.index("blocks_from_existing_anchors(text)")
        j = src.index("paginate_body(", i)
        self.assertLess(i, j, "必须优先用自带锚点")


class TestOcrEta(unittest.TestCase):
    """v2.2.7：OCR 开工前必须告知预计耗时（否则用户以为「点了没反应」）。"""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("apx_eta", str(ROOT / "app.py"))
        self.app = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.app)

    def test_30_eta_scale(self):
        """页数越多估时越长；并发越高估时越短。"""
        one = self.app._ocr_eta_minutes(73, 1)
        many = self.app._ocr_eta_minutes(200, 1)
        par = self.app._ocr_eta_minutes(73, 4)
        self.assertIn("分钟", one)
        self.assertNotEqual(one, many)
        self.assertNotEqual(one, par)

    def test_31_eta_matches_measured(self):
        """实测 73 页约 30 分钟 → 估算区间必须覆盖它。"""
        est = self.app._ocr_eta_minutes(73, 1)
        nums = [int(x) for x in est.replace("分钟", "").replace("约", "").split("～")]
        self.assertLessEqual(nums[0], 30)
        self.assertGreaterEqual(nums[1], 30)

    def test_32_startup_log_present(self):
        """OCR 开工前必须打耗时提示，并给出加速手段。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("OCR 开始：约 %d 页，预计", src)
        self.assertIn("_ocr_eta_minutes(", src)
        self.assertIn("可调参数", src)


class TestDocIdIntegrity(unittest.TestCase):
    """v2.2.7：派生产物必须带真实 doc_id（否则知识库分裂成多个文档）。"""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "media"))
        import pdf_paginate
        self.pp = pdf_paginate

    def test_40_extract_prefers_src_with_docid(self):
        """source 行在前、src 行(含 doc_id)在后 → 必须取后者。"""
        text = ("<!-- source: a.pdf | format: .pdf | extracted: 2026-01-01 -->\n"
                "<!-- src: doc_66cf7a7c18c0 | path: a.pdf | format: .pdf "
                "| converter: 内置 | extracted: 2026-01-01 | size: 1 "
                "| sha256: x | anchors: page,block,line -->\n")
        got = self.pp._extract_source_comment(text)
        self.assertIn("doc_66cf7a7c18c0", got,
                      "src 注释丢了 doc_id → 知识库会分裂文档")

    def test_41_fallback_to_source_line(self):
        """没有 src 行时退回 source 行（不丢头）。"""
        text = "<!-- source: a.pdf | format: .pdf -->\n"
        self.assertIn("source:", self.pp._extract_source_comment(text))

    def test_42_rendered_output_has_docid(self):
        """渲染出的逐页产物必须带 doc_id。"""
        sample = ("<!-- src: doc_66cf7a7c18c0 | path: x.pdf | format: .pdf "
                  "| converter: 内置 | extracted: 2026-01-01 | size: 1 "
                  "| sha256: x | anchors: page,block,line -->\n"
                  "<!-- anchor: doc_66cf7a7c18c0 | block: 1 | page: 1 "
                  "| line: 1..5 -->\n正文\n")
        info = self.pp.blocks_from_existing_anchors(sample)
        out = self.pp.render_paginated(sample, "x.pdf", info)
        self.assertIn("doc_66cf7a7c18c0", out)

    def test_43_kb_prefers_cleaned(self):
        """知识库入库必须优先选**清洗过**的产物（清洗标记优先）。"""
        src = (ROOT / "knowledge" / "kb.py").read_text(encoding="utf-8")
        self.assertIn("<!-- cleaned:", src)
        self.assertIn("(-x[2], -x[1]", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
