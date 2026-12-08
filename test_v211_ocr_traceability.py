#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.1 · OCR 精确触发 + 溯源 + 真实页码锚点 守护测试。

三项：
1. 精确化触发：内核「成功但疑似乱码」的 PDF 也 force 重跑 OCR；
2. OCR 产物溯源：标准 8 字段 src + doc_id + provenance_media 条目；
3. 真实页码锚点：worker 逐页边界 → 块级 anchor(page=N)，旧 worker 诚实降级。
"""
import json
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


class TestOCRTraceability(unittest.TestCase):

    # ---------- 1. 精确化触发 ----------
    def test_01_status_keyword_completeness(self):
        """补漏「属扫描件」状态（内核 extract.py:1543-1545）。"""
        import app as AP
        self.assertIn("属扫描件", AP._OCR_RELATED_STATUS)

    def test_02_suspicious_success_detected(self):
        """成功但 Latin-1 乱码的产物被识别为需强制 OCR。"""
        import app as AP
        with tempfile.TemporaryDirectory(prefix="jinghe-suspicious-") as td:
            root = Path(td)
            (root / "md").mkdir()
            (root / "md" / "bad.md").write_text(
                "<!-- src -->\n" + "·³À¬·³À¬" * 40, encoding="utf-8")
            prov = {"entries": [
                {"status": "成功", "path": "bad.pdf", "artifact": "md/bad.md"}]}
            (root / "provenance.json").write_text(
                json.dumps(prov, ensure_ascii=False), encoding="utf-8")
            self.assertIn("bad.pdf", AP._ocr_suspicious_success_names(root))

    def test_03_legit_docs_not_flagged(self):
        """正常中文 / 合法西文文档不误伤。"""
        import app as AP
        with tempfile.TemporaryDirectory(prefix="jinghe-legit-") as td:
            root = Path(td)
            (root / "md").mkdir()
            (root / "md" / "cn.md").write_text(
                "<!-- src -->\n" + "正常中文正文内容。" * 20, encoding="utf-8")
            (root / "md" / "en.md").write_text(
                "<!-- src -->\n" + "Normal English document. " * 20, encoding="utf-8")
            prov = {"entries": [
                {"status": "成功", "path": "cn.pdf", "artifact": "md/cn.md"},
                {"status": "成功", "path": "en.pdf", "artifact": "md/en.md"}]}
            (root / "provenance.json").write_text(
                json.dumps(prov, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(AP._ocr_suspicious_success_names(root), set())

    # ---------- 2. OCR 产物溯源 ----------
    def test_04_src_and_provenance_emitted(self):
        """OCR 产物含 8 字段 src 注释 + provenance_media 条目。"""
        import media.pdf_ocr as PO
        orig = PO._ocr_pdf_raw
        def fake(pdf, max_pages=0):
            return ("这是 OCR 正文内容足够长。" * 5, "成功（OCR）",
                    {"engine": "rapidocr-onnxruntime", "pages_total": 1,
                     "pages_ocr": 1, "avg_confidence": 0.9,
                     "low_confidence_pages": []})
        PO._ocr_pdf_raw = fake
        try:
            with tempfile.TemporaryDirectory(prefix="jinghe-ocr-prov-") as td:
                pdf = Path(td) / "扫描件.pdf"
                pdf.write_bytes(b"%PDF-1.4 fake " * 50)
                res = PO.ocr_pdf_to_md(pdf, td, force=True)
                self.assertTrue(res.get("ok"))
                text = Path(res["path"]).read_text(encoding="utf-8")
                self.assertIn("<!-- ocr:", text)
                self.assertIn("<!-- source:", text)
                self.assertIn("<!-- src: doc_", text)
                self.assertIn("sha256:", text)
                prov = Path(td) / "derived" / "provenance_media.json"
                self.assertTrue(prov.is_file())
                data = json.loads(prov.read_text(encoding="utf-8"))
                entry = data["entries"][0]
                self.assertEqual(entry["capability"], "pdf_ocr")
                self.assertTrue(entry["doc_id"].startswith("doc_"))
                self.assertEqual(len(entry["sha256"]), 64)
        finally:
            PO._ocr_pdf_raw = orig

    def test_05_provenance_merge_concurrent_safe(self):
        """provenance 合并使用模块级锁（并发 OCR 不丢条目）。"""
        import media.pdf_ocr as PO
        src = Path(PO.__file__).read_text(encoding="utf-8")
        fn = src[src.index("def _merge_provenance"):src.index("def _ocr_provenance_entry")]
        self.assertIn("_PROV_MERGE_LOCK", fn)
        self.assertIn("with _PROV_MERGE_LOCK:", fn)
        self.assertIn("write_provenance", fn)

    # ---------- 3. 真实页码锚点 ----------
    def test_06_page_anchors_emitted(self):
        """worker 提供 page_blocks 时，产物含真实页码块级锚点。"""
        import media.pdf_ocr as PO
        p1, p2 = "第一页正文内容足够长用于锚点。", "第二页正文内容也足够长用于锚点。"
        text = p1 + "\n\n" + p2
        orig = PO._ocr_pdf_raw
        def fake(pdf, max_pages=0):
            return (text, "成功（OCR）",
                    {"engine": "rapidocr-onnxruntime", "pages_total": 2,
                     "pages_ocr": 2, "avg_confidence": 0.9,
                     "low_confidence_pages": [],
                     "page_blocks": [
                         {"page": 1, "start": 0, "end": len(p1), "chars": len(p1)},
                         {"page": 2, "start": len(p1) + 2, "end": len(text), "chars": len(p2)}]})
        PO._ocr_pdf_raw = fake
        try:
            with tempfile.TemporaryDirectory(prefix="jinghe-anchor-") as td:
                pdf = Path(td) / "扫描件.pdf"
                pdf.write_bytes(b"%PDF-1.4 fake " * 50)
                res = PO.ocr_pdf_to_md(pdf, td, force=True)
                out = Path(res["path"]).read_text(encoding="utf-8")
                self.assertIn("| page: 1 ", out)
                self.assertIn("| page: 2 ", out)
                import re
                anchors = re.findall(r"<!-- anchor: doc_[0-9a-f]{12} \|", out)
                self.assertEqual(len(anchors), 2)
                self.assertIn("anchors: block, page, line", out)
        finally:
            PO._ocr_pdf_raw = orig

    def test_07_no_page_blocks_degrades_honestly(self):
        """旧 worker 无 page_blocks 时不编造页码，anchors=none。"""
        import media.pdf_ocr as PO
        orig = PO._ocr_pdf_raw
        def fake(pdf, max_pages=0):
            return ("正文内容足够长。" * 5, "成功（OCR）",
                    {"engine": "rapidocr-onnxruntime", "pages_total": 1,
                     "pages_ocr": 1, "avg_confidence": 0.9})
        PO._ocr_pdf_raw = fake
        try:
            with tempfile.TemporaryDirectory(prefix="jinghe-noanchor-") as td:
                pdf = Path(td) / "旧版.pdf"
                pdf.write_bytes(b"%PDF-1.4 fake " * 50)
                res = PO.ocr_pdf_to_md(pdf, td, force=True)
                out = Path(res["path"]).read_text(encoding="utf-8")
                self.assertNotIn("| page:", out)
                self.assertIn("anchors: none", out)
        finally:
            PO._ocr_pdf_raw = orig

    def test_08_worker_emits_page_blocks(self):
        """worker 在旁车里输出逐页边界（v2.1.1+）。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertIn("page_blocks", src)
        self.assertIn('"page": idx + 1', src)

    def test_09_frozen_core_untouched(self):
        """冻结契约：extract.py / SPEC.md 不含本功能代码。"""
        ex = (ROOT / "extract.py").read_text(encoding="utf-8")
        self.assertNotIn("page_blocks", ex)
        self.assertNotIn("suspicious_success", ex)

    def test_10_failed_locate_drops_anchor(self):
        """定位失败（start=-1）的页不标锚点——错锚点比没锚点更危险。"""
        import media.pdf_ocr as PO
        text = "正文内容。"
        orig = PO._ocr_pdf_raw
        def fake(pdf, max_pages=0):
            return (text, "成功（OCR）",
                    {"engine": "rapidocr-onnxruntime", "pages_total": 2,
                     "pages_ocr": 2, "avg_confidence": 0.9,
                     "page_blocks": [
                         {"page": 1, "start": 0, "end": len(text), "chars": len(text)},
                         {"page": 2, "start": -1, "end": -1, "chars": 5}]})
        PO._ocr_pdf_raw = fake
        try:
            with tempfile.TemporaryDirectory(prefix="jinghe-badloc-") as td:
                pdf = Path(td) / "件.pdf"
                pdf.write_bytes(b"%PDF-1.4 fake " * 50)
                res = PO.ocr_pdf_to_md(pdf, td, force=True)
                out = Path(res["path"]).read_text(encoding="utf-8")
                self.assertIn("| page: 1 ", out)
                self.assertNotIn("| page: 2 ", out)
                self.assertNotIn("start: -1", out)
        finally:
            PO._ocr_pdf_raw = orig

    def test_11_worker_drops_unlocated_pages(self):
        """worker 侧同样只输出定位成功的页。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertIn('if b["start"] >= 0', src)
        self.assertIn('b["start"] = -1', src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
