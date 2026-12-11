#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.11 · 修订页提纯目录 守护测试。

修两个规划里的已知遗留：
1. **提纯目录只接精读页**，修订页无目录；
2. **修订/LLM 路径无 <sub> 行** → 无关键词 → 目录分组价值为零（全落"其它要点"）。

根因与修法：
- 后端：``/api/refine/artifact`` 早已对所有 .md 返回 toc（只判后缀），
  缺的是**修订产物本身没有 <sub> 行**——``extract_engine.render_md`` 写
  <sub>关键词｜依据｜评分</sub>，而 ``revise_engine._render_md`` 不写，
  于是 toc.py 拿不到关键词，分组退化。
- 本轮让 revise_engine 的 parse_core 解析 <sub>、_render_md 再写出来。
- 前端：修订页加目录容器 + 渲染调用 + 点击跳转（跳到符号标记版 md，
  并先展开折叠的 <details>，否则滚动定位不生效）。
"""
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

SAMPLE = """# 标题

这是第一段足够长的正文内容，用于被抽取式提纯选中作为核心知识点，涉及沟通与表达技巧。

这是第二段足够长的正文内容，同样应该被提纯流程选中，讨论时间管理与效率提升。

这是第三段足够长的正文内容，确保能选出有效核心，讲的是团队协作与反馈机制。

这是第四段足够长的正文内容，用于凑够核心条目数量，主题是学习成长与职业规划。
"""


def _make_products():
    """生成一份精读产物 + 一份修订产物（真实引擎，非伪造）。"""
    import extract_engine as E
    import revise_engine as R
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "测试.md"
        src.write_text(SAMPLE, encoding="utf-8")
        result = E.extract_core(SAMPLE)
        md_text, doc_id = E.render_md(src, result, {"converter": "t", "mode": "m"})
        cores = R.parse_core(md_text)
        rev = R._render_md(cores, [], {"stem": "测试", "doc_id": doc_id,
                                       "backend_kind": "抽取式", "model": "—"})
    return md_text, rev, cores


class TestReviseSubLine(unittest.TestCase):

    def test_01_parse_core_reads_keywords(self):
        """修订解析器能从精读产物读出关键词。"""
        _, _, cores = _make_products()
        self.assertTrue(cores)
        with_kw = [c for c in cores if c.get("keywords")]
        self.assertTrue(with_kw, "未解析出任何关键词")
        self.assertTrue(any(c.get("score") is not None for c in cores),
                        "未解析出评分")

    def test_02_revise_product_has_sub(self):
        """修订产物必须含 <sub> 行（目录分组的前提）。"""
        _, rev, _ = _make_products()
        self.assertIn("<sub>", rev)

    def test_03_revise_toc_has_groups(self):
        """修订产物的目录必须有**多个分组**（全落"其它要点"等于没有目录）。"""
        import toc
        _, rev, _ = _make_products()
        t = toc.build_toc(rev)
        self.assertEqual(t.get("mode"), "toc")
        self.assertGreater(t.get("count", 0), 0)
        groups = t.get("groups") or []
        self.assertGreaterEqual(len(groups), 2,
                                "修订目录只有 1 个分组——关键词分组未生效")


class TestBackendWiring(unittest.TestCase):

    def test_04_artifact_returns_toc_for_revise(self):
        """artifact 端点对修订产物也返回 toc（后端早已按后缀判断）。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location("ap_mod", ROOT / "app.py")
        ap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ap)
        _, rev, _ = _make_products()
        t = ap._refine_toc(rev, Path("x.revise.md"))
        self.assertEqual(t.get("mode"), "toc")
        self.assertGreater(t.get("count", 0), 0)


class TestFrontend(unittest.TestCase):

    def setUp(self):
        self.js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")

    def test_05_revise_toc_container(self):
        """修订页有目录容器。"""
        self.assertIn('id="reviseToc"', self.html)
        self.assertIn('reviseToc: $("reviseToc")', self.js)

    def test_06_render_supports_target(self):
        """目录渲染支持指定容器与跳转目标。"""
        self.assertIn("function renderRefineToc(data, target, jumpTarget)",
                      self.js)
        self.assertIn("renderRefineToc(r && r.toc, el.reviseToc, el.revisePreviewMd)",
                      self.js)

    def test_07_jump_expands_details(self):
        """跳转前必须展开折叠的 <details>（否则 scrollTop 无效）。"""
        self.assertIn("pre.closest(\"details\")", self.js)
        self.assertIn("det.open = true", self.js)

    def test_08_refine_page_unchanged(self):
        """精读页调用仍走默认容器（不回归）。"""
        self.assertIn("renderRefineToc(r && r.toc);", self.js)


class TestContract(unittest.TestCase):

    def setUp(self):
        self.html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        self.js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")

    def test_09_frozen_untouched(self):
        for rel in ("extract.py", "SPEC.md", "test_extract.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("_attach_sub_lines", src)

    def test_10_no_new_endpoint(self):
        """不得新增 API 路径。"""
        self.assertNotIn("/api/revise/toc", self.js)

    def test_11_i18n_untouched(self):
        """目录容器不加 data-i18n（避免 i18n 计数与英文映射连带）。"""
        seg = self.html.split('id="reviseToc"')[1][:120]
        self.assertNotIn("data-i18n", seg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
