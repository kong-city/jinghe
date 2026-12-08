#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.4 · 知识库检索结果解释 守护测试。

回答用户检索后最自然的疑问：**「为什么这条会命中？」**

补齐的三个盲点：
1. 高亮只支持**整串**匹配 → 多词查询一个字都不高亮；
2. snippet 从**块首**截 200 字 → 命中词在第 300 字时用户根本看不到；
3. 结果**无分数**、按块号排序（等于乱序）→ 无法解释也无法排序。

架构约束：
- 新增独立模块 knowledge/explain.py，零第三方依赖；
- 随既有 /api/kb/query 响应返回，**不新增 API 路径**；
- kb.py 的既有返回字段一个不动，只新增。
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

SRC_TPL = ("<!-- src: %s | path: %s.md | format: .md | converter: t "
           "| extracted: x | size: 1 | sha256: %s | anchors: block,page -->\n")


class TestExplain(unittest.TestCase):

    def setUp(self):
        import explain
        self.ex = explain

    # ---------- 切词与命中 ----------
    def test_01_split_terms(self):
        """查询串切词：空白与中英文标点都算分隔符。"""
        self.assertEqual(self.ex.split_terms("目标 学习路径"), ["目标", "学习路径"])
        self.assertEqual(self.ex.split_terms("目标，学习。路径"), ["目标", "学习", "路径"])
        self.assertEqual(self.ex.split_terms("  "), [])

    def test_02_find_hits_positions(self):
        """命中位置准确（多次出现都记录）。"""
        body = "目标是A。又是目标。还有目标。"
        hits = self.ex.find_hits(body, ["目标"])
        self.assertEqual(len(hits), 3)
        self.assertEqual(body[hits[0]["start"]:hits[0]["end"]], "目标")

    def test_03_matched_terms_only_hit(self):
        """只列真正命中的词，没命中的不列。"""
        e = self.ex.explain("这里有目标设定", "目标设定 学习路径")
        self.assertEqual(e["matched_terms"], ["目标设定"])
        self.assertEqual(e["query_terms"], ["目标设定", "学习路径"])

    # ---------- 片段与高亮 ----------
    def test_04_snippet_centers_on_hit(self):
        """片段围绕命中位置——命中在第 300 字时也必须看得见。"""
        body = ("开头无关内容。" + "填充" * 200 + "这里是目标设定。" + "尾巴" * 50)
        e = self.ex.explain(body, "目标设定")
        self.assertIn("目标设定", e["snippet"])
        self.assertLess(len(e["snippet"]), len(body),
                        "片段应被截短（此前固定取块首 200 字）")

    def test_05_highlight_coords_match_snippet(self):
        """高亮坐标相对 snippet，前端可直接切片。"""
        body = "学习路径的选择与目标设定密切相关。"
        e = self.ex.explain(body, "目标设定 学习路径")
        self.assertTrue(e["highlights"])
        for h in e["highlights"]:
            self.assertEqual(e["snippet"][h["start"]:h["end"]], h["term"])

    def test_06_all_matched_terms_visible(self):
        """所有命中词都要落在片段内（否则解释不完整）。"""
        body = "开篇讲述目标设定。" + "填充" * 60 + "后面提到学习路径与目标追踪。"
        e = self.ex.explain(body, "目标 学习路径")
        for t in e["matched_terms"]:
            self.assertIn(t, e["snippet"])

    def test_07_no_hit_degrades_honestly(self):
        """无命中时不高亮、不编造。"""
        e = self.ex.explain("完全无关的内容", "目标")
        self.assertEqual(e["matched_terms"], [])
        self.assertEqual(e["highlights"], [])
        self.assertEqual(e["score"], 0.0)

    # ---------- 分数 ----------
    def test_08_score_is_absolute(self):
        """分数是命中词占比——跨查询批次稳定（不因同批归一化而漂移）。"""
        a = self.ex.explain("目标在这里", "目标")
        b = self.ex.explain("目标在这里", "目标")
        self.assertEqual(a["score"], b["score"])
        self.assertEqual(a["score"], 1.0)

    def test_09_score_reflects_term_coverage(self):
        """命中词越多，分越高。"""
        two = self.ex.explain("目标 学习路径", "目标 学习路径")
        one = self.ex.explain("只有目标", "目标 学习路径")
        self.assertEqual(two["score"], 1.0)
        self.assertEqual(one["score"], 0.5)


class TestQueryIntegration(unittest.TestCase):
    """端到端：kb.query 的解释字段与排序。"""

    def setUp(self):
        import kb
        self.kb = kb
        self._tmp = tempfile.TemporaryDirectory(prefix="jinghe-explain-")
        self.kb_dir = Path(self._tmp.name)
        kb.init_kb(self.kb_dir)

    def tearDown(self):
        self._tmp.cleanup()

    def _mk(self, name, doc_id, body):
        p = self.kb_dir / (name + ".md")
        p.write_text(
            SRC_TPL % (doc_id, name, doc_id[-4:] * 16)
            + "# 标题\n\n<!-- anchor: %s | block: 1 | page: 1 -->\n%s\n"
            % (doc_id, body), encoding="utf-8")
        self.kb.ingest_md(self.kb_dir, p, allowed_roots=[self.kb_dir])

    def test_10_query_returns_explanation(self):
        """检索结果带解释字段（既有字段不动，只新增）。"""
        self._mk("a", "doc_aaa111", "学习路径的选择与目标设定密切相关。")
        r = self.kb.query(self.kb_dir, "目标设定", limit=10)
        self.assertTrue(r["ok"])
        item = r["results"][0]
        for field in ("score", "match_mode", "matched_terms", "query_terms",
                      "highlights", "coverage", "hit_count"):
            self.assertIn(field, item, "缺少解释字段：%s" % field)
        # 既有字段仍在
        for field in ("id", "doc_id", "block", "locator", "source_file",
                      "sha256", "snippet"):
            self.assertIn(field, item, "既有字段被破坏：%s" % field)

    def test_11_multi_term_query_finds_both(self):
        """多词查询必须能命中（此前整串短语必然匹配不到）。"""
        self._mk("a", "doc_aaa111", "学习路径的选择与目标设定密切相关。")
        self._mk("b", "doc_bbb222", "目标设定是第一步。")
        r = self.kb.query(self.kb_dir, "目标设定 学习路径", limit=10)
        self.assertTrue(r["results"], "多词查询应有结果")
        top = r["results"][0]
        self.assertEqual(len(top["matched_terms"]), 2,
                         "最相关的结果应命中两个词")

    def test_12_sorted_by_relevance(self):
        """结果按相关性排序——命中词多的排前面（此前按块号排=乱序）。"""
        self._mk("a", "doc_aaa111", "只提到目标设定。")
        self._mk("b", "doc_bbb222", "目标设定与学习路径都提到了。")
        r = self.kb.query(self.kb_dir, "目标设定 学习路径", limit=10)
        scores = [i["score"] for i in r["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True),
                         "结果未按相关度降序：%r" % scores)

    def test_13_single_char_query_fallback(self):
        """单字查询走 LIKE 兜底并如实标注模式。"""
        self._mk("a", "doc_aaa111", "学习路径与目标。")
        r = self.kb.query(self.kb_dir, "学", limit=10)
        self.assertTrue(r["results"])
        self.assertEqual(r["mode"], "like")
        self.assertEqual(r["results"][0]["match_mode"], "like")

    def test_14_empty_and_missing_db(self):
        """空查询与缺库都如实返回，不抛异常。"""
        self.assertFalse(self.kb.query(self.kb_dir, "")["ok"])
        with tempfile.TemporaryDirectory() as td:
            r = self.kb.query(Path(td) / "nokb", "目标")
            self.assertTrue(r["ok"])
            self.assertEqual(r["results"], [])


    # ---------- v2.1.5 修复项（专家实测复现）----------
    def test_21_case_insensitive_match(self):
        """命中判定必须与 FTS/LIKE 一致（都大小写不敏感）。

        阻断级缺陷：查「OCR」命中正文「ocr」的块时，旧实现用 str.find
        （敏感）→ matched_terms=[]、score=0.0，前端显示「命中 · 相关度
        0.00」，自相矛盾，比不做更糟。
        """
        import explain
        e = explain.explain("这是关于 ocr 识别的一段内容", "OCR")
        self.assertEqual(e["matched_terms"], ["OCR"])
        self.assertEqual(e["score"], 1.0)
        self.assertTrue(e["highlights"], "应给出高亮位置")

    def test_22_overlap_merge_keeps_first_term(self):
        """重叠合并保留首个词（不拼成「学学术」这类不存在的词）。"""
        import explain
        e = explain.explain("学术研究的方法", "学术")
        self.assertEqual(e["matched_terms"], ["学术"])
        self.assertGreater(e["score"], 0.0)

    def test_23_mode_not_lying(self):
        """trigram 落空走 LIKE 兜底时，mode 必须真的是 like。

        索引陈旧（entries_fts 为空）时旧实现仍报 trigram——「匹配来源」
        这个说明本身说谎。
        """
        import sqlite3
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            self.kb.init_kb(d)
            p = d / "a.md"
            p.write_text(SRC_TPL % ("doc_aaa111", "a", "a" * 16)
                         + "# T\n\n<!-- anchor: doc_aaa111 | block: 1 | page: 1 -->\n"
                           "目标设定的内容。\n", encoding="utf-8")
            self.kb.ingest_md(d, p, allowed_roots=[d])
            conn = sqlite3.connect(str(d / "kb.sqlite3"))
            conn.execute("DELETE FROM entries_fts")
            conn.commit()
            conn.close()
            r = self.kb.query(d, "目标设定", limit=10)
            self.assertEqual(r["mode"], "like")
            self.assertTrue(r["results"])
            self.assertEqual(r["results"][0]["match_mode"], "like")

    def test_24_bm25_actually_used(self):
        """bm25 必须真正参与排序（此前 raw_score 没进 item，白算）。"""
        import sqlite3
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            self.kb.init_kb(d)
            for name, doc, body in (
                    ("a", "doc_aaa111", "目标设定与学习路径都提到了。"),
                    ("b", "doc_bbb222", "只有目标设定。")):
                p = d / (name + ".md")
                p.write_text(SRC_TPL % (doc, name, doc[-4:] * 16)
                             + "# T\n\n<!-- anchor: %s | block: 1 | page: 1 -->\n%s\n"
                               % (doc, body), encoding="utf-8")
                self.kb.ingest_md(d, p, allowed_roots=[d])
            r = self.kb.query(d, "目标设定 学习路径", limit=10)
            self.assertTrue(r["results"])
            self.assertEqual(r["results"][0]["doc_id"], "doc_aaa111",
                             "命中两个词的应排前面")

    def test_25_limit_does_not_drop_relevant(self):
        """limit 截断不应丢掉最相关的块（此前 SQL LIMIT 先砍）。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            self.kb.init_kb(d)
            for name, doc, body in (
                    ("a", "doc_aaa111", "只有目标设定。"),
                    ("b", "doc_bbb222", "目标设定与学习路径都提到了。")):
                p = d / (name + ".md")
                p.write_text(SRC_TPL % (doc, name, doc[-4:] * 16)
                             + "# T\n\n<!-- anchor: %s | block: 1 | page: 1 -->\n%s\n"
                               % (doc, body), encoding="utf-8")
                self.kb.ingest_md(d, p, allowed_roots=[d])
            r = self.kb.query(d, "目标设定 学习路径", limit=1)
            self.assertEqual(len(r["results"]), 1)
            self.assertEqual(r["results"][0]["doc_id"], "doc_bbb222",
                             "limit=1 也应返回最相关的那个")

    def test_26_like_route_sorted_by_relevance(self):
        """LIKE 兜底路也按相关性降序（此前 raw_score 升序=最不相关排最前）。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            self.kb.init_kb(d)
            for name, doc, body in (
                    ("a", "doc_aaa111", "目标设定。"),
                    ("b", "doc_bbb222", "目标设定。" + "填充" * 300 + "目标设定。")):
                p = d / (name + ".md")
                p.write_text(SRC_TPL % (doc, name, doc[-4:] * 16)
                             + "# T\n\n<!-- anchor: %s | block: 1 | page: 1 -->\n%s\n"
                               % (doc, body), encoding="utf-8")
                self.kb.ingest_md(d, p, allowed_roots=[d])
            r = self.kb.query(d, "设定", limit=10)
            covs = [i["coverage"] for i in r["results"]]
            self.assertEqual(covs, sorted(covs, reverse=True),
                             "LIKE 路未按相关度降序：%r" % covs)

class TestExplainUi(unittest.TestCase):

    def test_15_no_new_endpoint(self):
        """不得新增 API 路径（守住 test_v164_i18n 同款守护）。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("/api/kb/explain", js)
        self.assertIn("item.highlights", js)

    def test_16_frontend_shows_explanation(self):
        """前端展示命中词 / 相关度 / 匹配方式。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertIn("kb-why", js)
        self.assertIn("matched_terms", js)
        self.assertIn("match_mode", js)

    def test_17_no_innerhtml_for_highlight(self):
        """高亮必须用 DOM API 构造——不得用 innerHTML 拼正文。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        fn = js[js.index("function kbHighlight"):]
        fn = fn[:fn.index("function renderKbTree")]
        self.assertNotIn("innerHTML", fn, "高亮不得使用 innerHTML")
        self.assertIn("createElement(\"mark\")", fn)

    def test_18_i18n_words(self):
        """新增文案经 tr() 且字典有英文映射。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        i18n = (ROOT / "ui" / "i18n.js").read_text(encoding="utf-8")
        for word in ("命中", "相关度", "全文索引", "模糊匹配"):
            self.assertIn('tr("%s")' % word, js)
            self.assertIn('"%s"' % word, i18n)

    def test_19_core_untouched(self):
        """冻结内核与核心模块零改动。"""
        ex = (ROOT / "extract.py").read_text(encoding="utf-8")
        self.assertNotIn("bm25", ex)
        self.assertNotIn("explain", ex.lower())

    def test_20_packaged_module(self):
        """新模块必须进 hiddenimports。"""
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("'explain'", spec)

if __name__ == "__main__":
    unittest.main(verbosity=2)
