#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.2 · PDF 真实页码定位（规划 §3.2 后处理层）守护测试。

**问题**：阶段 1 文字层 PDF 产物的锚点 ``page`` 取的是**块序号**
（extract.py:546 ``loc["page"] = n``，n 来自 enumerate(blocks,1)）；
而文字层 PDF 正文无 Markdown 标题 → 块边界退化成整篇一块
（extract.py:528-537）→ **page 恒为 1**。该值经知识库 locator 直达
UI（ui/app.js:3500/3551），用户据此人工翻原书会翻错页。

**为什么在后处理层修**：extract.py 是冻结内核（契约 §1.1），
out/md/*.md 是冻结对账盘（契约 §1.7 / §4.1「新能力只读、不写」）。
所以只能另立正交能力，产物落 out/derived/。

**本模块自己解决的坑**：extract.py 的 ``_pdf_page_contents`` 按**对象扫描
顺序**返回页内容，而真实页序在页树 ``/Type /Pages`` 的 ``/Kids`` 里。
Kids 反序时内核函数把第 3 页当第 1 页 → **系统性错页**。
本模块自解析页树递归取序，已用 pymupdf 交叉验证一致。
"""
import re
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

ANCHOR_RE = re.compile(r"<!--\s*anchor:\s*(?P<a>[^>]*?)-->")


def _make_pdf(page_texts: list[str], reverse_kids: bool = False) -> bytes:
    """造一个最小 PDF：每页一段文字；reverse_kids=True 时页序与文件序相反。"""
    import zlib  # noqa: F401  (保持 import 分组完整)
    objs = []
    kids = []
    n = 3
    for t in page_texts:
        pid = n
        n += 1
        kids.append(pid)
        stream = ("BT /F1 12 Tf 50 700 Td (%s) Tj ET" % t).encode("latin-1")
        objs.append((pid, b"<< /Type /Page /Contents %d 0 R /Parent 2 0 R >>"
                     % (pid + 100)))
        objs.append((pid + 100,
                     b"<< /Length %d >>\nstream\n%s\nendstream"
                     % (len(stream), stream)))
    order = list(reversed(kids)) if reverse_kids else kids
    kids_str = b" ".join(b"%d 0 R" % k for k in order)
    objs.append((2, b"<< /Type /Pages /Kids [%s] /Count %d >>"
                 % (kids_str, len(kids))))
    objs.append((1, b"<< /Type /Catalog /Pages 2 0 R >>"))
    out = bytearray(b"%PDF-1.4\n")
    offs = {}
    for num, body in objs:
        offs[num] = len(out)
        out += b"%d 0 obj\n" % num + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for num, _ in objs:
        out += b"%010d 00000 n \n" % offs[num]
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objs) + 1, xref))
    return bytes(out)


class TestPageTree(unittest.TestCase):

    def setUp(self):
        import pdf_paginate
        self.m = pdf_paginate

    def test_01_page_order_follows_kids(self):
        """页序必须按页树 /Kids，不是对象扫描顺序。"""
        data = _make_pdf(["PAGE-ONE-TEXT", "PAGE-TWO-TEXT", "PAGE-THREE-TEXT"])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.pdf"
            p.write_bytes(data)
            pages = self.m.page_texts(p)
        self.assertEqual(len(pages), 3)
        self.assertIn("PAGE-ONE-TEXT", pages[0])
        self.assertIn("PAGE-TWO-TEXT", pages[1])
        self.assertIn("PAGE-THREE-TEXT", pages[2])

    def test_02_reverse_kids_not_file_order(self):
        """Kids 反序时，第 1 页必须是 Kids 里的第一个（内核函数会错）。"""
        data = _make_pdf(["PAGE-ONE-TEXT", "PAGE-TWO-TEXT", "PAGE-THREE-TEXT"],
                         reverse_kids=True)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "b.pdf"
            p.write_bytes(data)
            pages = self.m.page_texts(p)
        self.assertEqual(len(pages), 3)
        self.assertIn("PAGE-THREE-TEXT", pages[0],
                      "页序未按 /Kids —— 会系统性错页")
        self.assertIn("PAGE-ONE-TEXT", pages[2])

    def test_03_unreadable_returns_empty(self):
        """读不了就返回空（调用方据此不标页码，绝不编造）。"""
        self.assertEqual(self.m.page_texts("不存在的文件.pdf"), [])
        self.assertEqual(self.m.page_texts(""), [])


class TestPaginate(unittest.TestCase):

    def _product(self, pdf_texts):
        """造一份「阶段 1 产物」：正文 = 逐页文本拼接，带一条错锚点。"""
        import pdf_paginate
        body = "\n".join(pdf_texts)
        anchored = ("<!-- source: a.pdf | format: .pdf | extracted: 2026-01-01 -->\n"
                    "<!-- src: doc_0123456789ab | path: a.pdf | format: .pdf "
                    "| converter: 内置 | extracted: 2026-01-01 | size: 10 "
                    "| sha256: x | anchors: page, block, line -->\n"
                    "<!-- anchor: doc_0123456789ab | block: 1 | page: 1 "
                    "| line: 1..9 -->\n" + body)
        return anchored

    def test_04_split_into_pages(self):
        """产物正文按页边界切块，页码严格递增。"""
        import pdf_paginate
        texts = ["AAA first page content", "BBB second page content",
                 "CCC third page content"]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "c.pdf"
            p.write_bytes(_make_pdf(texts))
            product = self._product(texts)
            info = pdf_paginate.paginate_body(
                pdf_paginate._strip_anchor_comments(product), p)
            self.assertTrue(info["ok"], info.get("reason"))
            self.assertEqual(len(info["blocks"]), 3)
            pages = [b["page"] for b in info["blocks"]]
            self.assertEqual(pages, [1, 2, 3])
            for b in info["blocks"]:
                self.assertTrue(b["line_start"] >= 1)

    def test_05_render_has_real_page(self):
        """新产物锚点带真实 page + 真实 doc_id + line。"""
        import pdf_paginate
        texts = ["AAA first page content", "BBB second page content"]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "d.pdf"
            p.write_bytes(_make_pdf(texts))
            product = self._product(texts)
            info = pdf_paginate.paginate_body(
                pdf_paginate._strip_anchor_comments(product), p)
            out = pdf_paginate.render_paginated(product, p, info)
        anchors = ANCHOR_RE.findall(out)
        self.assertEqual(len(anchors), 2)
        self.assertIn("page: 1", anchors[0])
        self.assertIn("page: 2", anchors[1])
        self.assertIn("doc_0123456789ab", anchors[0])
        self.assertIn("line:", anchors[0])

    def test_06_mismatch_yields_nothing(self):
        """正文与页文本对不上 → 不产出（不编造页码）。"""
        import pdf_paginate
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "e.pdf"
            p.write_bytes(_make_pdf(["ZZZ totally different content"]))
            product = self._product(["QQQ unrelated body text here"])
            info = pdf_paginate.paginate_body(
                pdf_paginate._strip_anchor_comments(product), p)
            self.assertFalse(info["ok"])
            self.assertEqual(info["blocks"], [])
            self.assertEqual(pdf_paginate.render_paginated(product, p, info), "")

    def test_07_doc_id_fallback_to_source(self):
        """注释里没有 doc_id 时按源文件重算（不产占位 doc_id）。"""
        import media_runtime
        import pdf_paginate
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "f.pdf"
            p.write_bytes(_make_pdf(["HELLO page text"]))
            body = "HELLO page text"
            got = pdf_paginate._doc_id_of(body, p)
        self.assertRegex(got, r"^doc_[0-9a-f]{12}$")
        self.assertNotEqual(got, "doc_000000000000")


class TestWiring(unittest.TestCase):

    def test_08_app_wired(self):
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("import pdf_paginate", src)
        self.assertIn("def _pdf_paginate_postprocess", src)
        self.assertIn("_pdf_paginate_postprocess(job)", src)

    def test_09_frozen_untouched(self):
        """冻结三件零改动（extract.py 只允许版本号一行）。"""
        import subprocess
        diff = subprocess.run(["git", "diff", "HEAD", "--", "extract.py",
                               "SPEC.md", "test_extract.py"],
                              cwd=str(ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout
        # v2.2.6：用户裁决授权 run 去重（见 tools/frozen_diff.py）；
        # SPEC.md / test_extract.py 仍严格零改动。
        import sys as _sys
        _sys.path.insert(0, str(ROOT / "tools"))
        from frozen_diff import unexpected_extract_changes
        changed = unexpected_extract_changes(ROOT)
        self.assertEqual(changed, [], "extract.py 出现未授权改动：%r" % changed[:5])
        for other in ("SPEC.md", "test_extract.py"):
            d = subprocess.run(["git", "diff", "HEAD", "--", other],
                               cwd=str(ROOT), capture_output=True, text=True).stdout
            bad = [ln for ln in d.splitlines()
                   if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))]
            self.assertEqual(bad, [], "%s 出现改动" % other)

    def test_10_derived_only(self):
        """新产物只落 derived/，不写 out/md/。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        seg = src.split("def _pdf_paginate_postprocess")[1].split("def _strip_md_anchors")[0]
        self.assertIn("ensure_derived", seg)
        self.assertNotIn('"md"', seg)

    def test_11_no_forbidden_words(self):
        """派生文件名不得含转写类词（test_extract.py:606 会扫产物目录）。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        seg = src.split("def _pdf_paginate_postprocess")[1].split("def _strip_md_anchors")[0]
        for word in ("transcript", "asr", "转写", "字幕"):
            self.assertNotIn(word, seg)

    def test_12_packaged(self):
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("'pdf_paginate'", spec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
