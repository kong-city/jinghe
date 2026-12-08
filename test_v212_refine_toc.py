#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.2 · 提纯目录（核心知识点导航）守护测试。

提纯产物（.refine.md）是扁平的：## 文档信息 / ## 核心知识点 / ## 提纯元数据，
核心知识点是一列带 block 锚点的要点，**没有章节层级**——所以「提纯目录」
不是章节目录，而是按关键词聚类的核心知识点导航。

架构裁决：
- 新增独立模块 knowledge/toc.py，knowledge/refine.py 与 core/extract_engine.py
  一行不动（目录是「读出来算出来的」，不写回产物）；
- 不新增 API 路径——目录随既有 /api/refine/artifact 响应返回（r.toc）。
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


SAMPLE = """<!-- source: 源.md | format: .md | extracted: 2026-01-01 00:00:00 -->
<!-- src: doc_aaa111bbb222 | path: 源.md | format: .md | converter: 抽取式提纯 | extracted: 2026-01-01 00:00:00 | size: 100 | sha256: {sha} | anchors: block -->

# 源 · 可信提纯（核心提取）

## 文档信息

- 源文件：源.md

## 核心知识点

<!-- anchor: doc_aaa111bbb222 | block: 1 -->
- 第一条核心：关于目标设定的方法。
  <sub>关键词：目标、设定 ｜ 依据：位于开头 ｜ 评分：0.920</sub>

<!-- anchor: doc_aaa111bbb222 | block: 5 -->
- 第二条核心：关于学习路径的选择。
  <sub>关键词：学习、路径 ｜ 依据：结构完整 ｜ 评分：0.850</sub>

<!-- anchor: doc_aaa111bbb222 | block: 9 -->
- 第三条核心：关于目标追踪的复盘。
  <sub>关键词：目标 ｜ 依据：有例证 ｜ 评分：0.780</sub>

## 提纯元数据

- 转换器：抽取式提纯
"""


class TestRefineToc(unittest.TestCase):

    def setUp(self):
        import toc
        self.toc = toc
        self.md = SAMPLE.format(sha="a" * 64)

    # ---------- 目录生成 ----------
    def test_01_groups_by_keyword(self):
        """按关键词聚类：目标 2 条、学习 1 条。"""
        r = self.toc.build_toc(self.md)
        self.assertEqual(r["mode"], "toc")
        self.assertEqual(r["count"], 3)
        groups = {g["keyword"]: g for g in r["groups"]}
        self.assertIn("目标", groups)
        self.assertIn("学习", groups)
        self.assertEqual(groups["目标"]["count"], 2)
        self.assertEqual(groups["学习"]["count"], 1)

    def test_02_groups_sorted_by_count(self):
        """组按命中条目数降序——最常见的主题排最前。"""
        r = self.toc.build_toc(self.md)
        counts = [g["count"] for g in r["groups"]]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_03_items_sorted_by_score(self):
        """组内按评分降序。"""
        r = self.toc.build_toc(self.md)
        goal = next(g for g in r["groups"] if g["keyword"] == "目标")
        scores = [i["score"] for i in goal["items"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_04_point_carries_anchor_and_block(self):
        """每条目录带锚点与 block 号（可跳回原文位置）。"""
        r = self.toc.build_toc(self.md)
        first = r["points"][0]
        self.assertIn("doc_aaa111bbb222", first["anchor"])
        self.assertIn("block: 1", first["anchor"])
        self.assertEqual(first["block"], 1)
        self.assertIn("目标设定", first["text"])
        self.assertTrue(first["line"] > 0)

    # ---------- 诚实降级 ----------
    def test_05_non_refine_md_returns_none(self):
        """非提纯产物返回 mode=none，不编造目录。"""
        r = self.toc.build_toc("# 普通文档\n\n## 别的章节\n\n正文")
        self.assertEqual(r["mode"], "none")
        self.assertEqual(r["count"], 0)

    def test_06_empty_input(self):
        """空内容不抛异常。"""
        r = self.toc.build_toc("")
        self.assertTrue(r["ok"])
        self.assertEqual(r["mode"], "none")

    def test_07_empty_core_section(self):
        """核心知识点区块为空时返回 none。"""
        r = self.toc.build_toc("## 核心知识点\n\n（空）\n\n## 提纯元数据\n")
        self.assertEqual(r["mode"], "none")

    # ---------- 接入契约 ----------
    def test_08_api_carries_toc(self):
        """/api/refine/artifact 响应带 toc 字段（不新增端点）。"""
        import app as AP
        data = AP._refine_toc(self.md, Path("x.md"))
        self.assertEqual(data["mode"], "toc")
        self.assertEqual(data["count"], 3)
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("/api/refine/toc", js, "不得新增 API 路径")
        self.assertIn("r.toc", js)

    def test_09_frontend_renders_toc(self):
        """前端渲染目录并支持点击定位。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function renderRefineToc", js)
        self.assertIn("function jumpRefinePreview", js)
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="refineToc"', html)

    def test_10_i18n_words(self):
        """新增文案经 tr() 且字典有英文映射。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        i18n = (ROOT / "ui" / "i18n.js").read_text(encoding="utf-8")
        self.assertIn('tr("提纯目录")', js)
        self.assertIn('"提纯目录"', i18n)

    def test_11_core_untouched(self):
        """零侵入：提纯与渲染核心模块本轮不改。"""
        for rel in ("knowledge/refine.py", "core/extract_engine.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("def build_toc", src, "%s 不该含目录实现" % rel)
        ex = (ROOT / "extract.py").read_text(encoding="utf-8")
        self.assertNotIn("build_toc", ex)

    def test_12_packaged_module(self):
        """新模块必须进 hiddenimports（冻结态可导入）。"""
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("'toc'", spec)

    # ---------- v2.1.3 修复项（专家侦察实测复现）----------
    def test_13_line_is_absolute(self):
        """行号必须是**绝对行号**——早期记的是区块内相对行号，点击会跳错位置。

        实测复现：区块内相对行号 = 2，真实绝对行号 = 11，偏移 9 行。
        """
        md = ("# T\n\n## 文档信息\n\n- a\n- b\n\n## 核心知识点\n\n"
              "<!-- anchor: doc_x | block: 1 -->\n- 条目\n"
              "  <sub>关键词：k ｜ 评分：0.9</sub>\n")
        r = self.toc.build_toc(md)
        actual = [i + 1 for i, l in enumerate(md.splitlines())
                  if l.strip() == "- 条目"][0]
        self.assertEqual(r["points"][0]["line"], actual,
                         "line 必须是正文所在行的绝对行号")

    def test_14_anchor_with_hyphen(self):
        """锚点可含连字符（heading_path: Foo-Bar / member: chapter-01.md）。

        早期正则用 [^-]*? 排除连字符，这类锚点整条 NO-MATCH、条目被丢弃。
        """
        for anchor in (
                "<!-- anchor: doc_abc | block: 1 -->",
                "<!-- anchor: doc_abc | block: 1 | heading_path: Foo-Bar -->",
                "<!-- anchor: doc_abc | member: chapter-01.md -->"):
            self.assertIsNotNone(self.toc._ANCHOR_RE.search(anchor),
                                 "锚点未匹配：%s" % anchor)

    def test_15_section_constant_matches_keys(self):
        """区块常量须与 _split_sections 返回的键一致（键不带 '## '）。"""
        sections, starts = self.toc._split_sections(
            "## 文档信息\n\nx\n\n## 核心知识点\n\ny\n\n## 提纯元数据\n\nz")
        self.assertIn(self.toc._CORE_SECTION, sections)
        self.assertNotIn("##", self.toc._CORE_SECTION)
        self.assertTrue(self.toc.build_toc(self.md)["has_meta"],
                        "has_meta 应为 True（常量修正后直查命中）")

    def test_16_comment_fragments_excluded(self):
        """锚点注释碎片不得进入提纯核心（曾占 8 条核心中的 5 条）。

        块号 n 由 split_blocks 分配，只过滤句子——溯源契约不受影响。
        """
        import core.extract_engine as EE
        src = ("<!-- anchor: doc_x | block: 1 -->\n"
               "这是真正的正文内容，足够长以便成为候选句子。\n"
               "<!-- anchor: doc_x | block: 2 | page: 3 | line: 1..12 -->\n")
        sents = EE.collect_sentences(EE.split_blocks(src))
        self.assertTrue(sents, "应保留正文句子")
        for s in sents:
            self.assertNotIn("anchor:", s["text"],
                             "锚点注释残骸进入了核心：%r" % s["text"])
            self.assertNotIn(s["text"].strip(), ("<!", "-->", "--"))

    def test_17_block_numbers_preserved(self):
        """过滤注释碎片后，块号编号不变（溯源契约）。"""
        import core.extract_engine as EE
        src = ("<!-- anchor: doc_x | block: 1 -->\n正文甲\n"
               "<!-- anchor: doc_x | block: 2 -->\n正文乙\n")
        blocks = EE.split_blocks(src)
        sents = EE.collect_sentences(blocks)
        # 4 行非空 → 4 个块，注释行照常占号（不重排编号）
        self.assertEqual([b["n"] for b in blocks], [1, 2, 3, 4])
        self.assertEqual(sorted({s["block"] for s in sents}), [2, 4])


if __name__ == "__main__":
    unittest.main(verbosity=2)
