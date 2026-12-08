#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.0 · 知识库引用反链 守护测试。

架构裁决（记录在此，防后人重蹈）：
- 反链数据随既有 ``/api/kb/browse`` 响应返回（item.cited_by），
  **不新增 API 路径**——守住 test_v164_i18n 的「本轮不引入新端点」守护；
- 零侵入 kb.py：新增独立模块 knowledge/backlinks.py，纯只读；
- 匹配键是入库时已算好的 content_hash（正文规范化 sha256）：
  相同哈希 = 同一段内容 = 引用关系。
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


def _mk_doc(kb_dir, name, doc_id, body):
    """写一份带 src + 锚点的产物 md 并入库，返回 doc_id。"""
    import kb
    src = ("<!-- src: %s | path: %s | format: .pdf | converter: t "
           "| extracted: x | size: 1 | sha256: %s | anchors: block,page -->\n"
           % (doc_id, name + ".pdf", doc_id[-4:] * 16))
    text = (src + "# %s.pdf\n\n<!-- anchor: %s | block: 1 | page: 1 -->\n%s\n"
            % (name, doc_id, body))
    p = kb_dir / (name + ".md")
    p.write_text(text, encoding="utf-8")
    kb.ingest_md(kb_dir, p, allowed_roots=[kb_dir])
    return doc_id


class TestBacklinks(unittest.TestCase):

    def setUp(self):
        import kb
        import backlinks
        self.kb, self.bl = kb, backlinks
        self._tmp = tempfile.TemporaryDirectory(prefix="jinghe-backlink-")
        self.kb_dir = Path(self._tmp.name)
        kb.init_kb(self.kb_dir)

    def tearDown(self):
        self._tmp.cleanup()

    # ---------- 核心语义 ----------
    def test_01_shared_block_is_cited(self):
        """内容相同的块 → 互相构成引用关系。"""
        body = "共享的核心段落内容甲乙丙丁戊己庚。"
        _mk_doc(self.kb_dir, "a", "doc_aaa111", body)
        _mk_doc(self.kb_dir, "b", "doc_bbb222", body)
        r = self.bl.backlinks_for_doc(self.kb_dir, "doc_aaa111")
        self.assertEqual(r["count"], 1)
        self.assertEqual(r["refs"][0]["doc_id"], "doc_bbb222")
        self.assertEqual(r["refs"][0]["cited_blocks"], 1)

    def test_02_unique_block_no_backlink(self):
        """独有内容不产生引用关系。"""
        _mk_doc(self.kb_dir, "c", "doc_ccc333", "独有内容子丑寅卯辰巳午未。")
        r = self.bl.backlinks_for_doc(self.kb_dir, "doc_ccc333")
        self.assertEqual(r["count"], 0)

    def test_03_entry_level_backlink(self):
        """块级反链：精确到被引用的块。"""
        body = "可被引用的段落内容甲乙丙丁戊己庚辛。"
        _mk_doc(self.kb_dir, "a", "doc_aaa111", body)
        _mk_doc(self.kb_dir, "b", "doc_bbb222", body)
        r = self.bl.backlinks_for_entry(self.kb_dir, "doc_aaa111#1")
        self.assertEqual(r["count"], 1)
        self.assertEqual(r["items"][0]["doc_id"], "doc_bbb222")
        self.assertIn("可被引用", r["items"][0]["snippet"])

    def test_04_same_doc_not_counted(self):
        """同文档内的重复块不算引用关系（doc_id<> 过滤）。"""
        r = self.bl.backlinks_for_entry(self.kb_dir, "doc_aaa111#1")
        self.assertEqual(r["count"], 0)

    # ---------- 批量接口（避免 N+1） ----------
    def test_05_backlinks_map_batch(self):
        """批量映射一次查出多块引用关系。"""
        body = "批量测试用共享内容甲乙丙丁戊己庚。"
        _mk_doc(self.kb_dir, "a", "doc_aaa111", body)
        _mk_doc(self.kb_dir, "b", "doc_bbb222", body)
        _mk_doc(self.kb_dir, "c", "doc_ccc333", "无关内容子丑寅卯。")
        res = self.kb.browse(self.kb_dir, limit=100)
        ids = [r["id"] for r in res["results"]]
        m = self.bl.backlinks_map(self.kb_dir, ids)
        self.assertIn("doc_aaa111#1", m)
        self.assertNotIn("doc_ccc333#1", m)
        self.assertEqual(m["doc_aaa111#1"][0]["doc_id"], "doc_bbb222")

    # ---------- 健壮性 ----------
    def test_06_empty_and_missing(self):
        """空库 / 缺参数 / 未知 id 都不抛异常。"""
        self.assertEqual(self.bl.backlinks_for_doc(self.kb_dir, "x")["count"], 0)
        self.assertFalse(self.bl.backlinks_for_doc(self.kb_dir, "")["ok"])
        self.assertEqual(self.bl.backlinks_for_entry(self.kb_dir, "nope#1")["count"], 0)
        self.assertEqual(self.bl.backlinks_map(self.kb_dir, []), {})

    def test_07_no_db_file(self):
        """数据库文件不存在时诚实返回 empty。"""
        with tempfile.TemporaryDirectory() as td:
            r = self.bl.backlinks_for_doc(Path(td) / "nokb", "doc_x")
            self.assertTrue(r["ok"])
            self.assertEqual(r["count"], 0)

    # ---------- 接入契约 ----------
    def test_08_no_new_api_endpoint(self):
        """前端不得引入新 API 路径（守住 test_v164_i18n 的同款守护）。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("/api/kb/backlinks", js)
        self.assertIn("cited_by", js)

    def test_09_browse_carries_cited_by(self):
        """/api/kb/browse 响应里的块带 cited_by（前端零新请求）。"""
        import app as AP
        body = "走 browse 通道的共享内容甲乙丙丁戊己。"
        _mk_doc(self.kb_dir, "a", "doc_aaa111", body)
        _mk_doc(self.kb_dir, "b", "doc_bbb222", body)
        res = self.kb.browse(self.kb_dir, limit=100)
        AP._attach_cited_by(self.kb_dir, res["results"])
        ids = {r["id"]: r for r in res["results"]}
        self.assertIn("doc_aaa111#1", ids)
        self.assertTrue(ids["doc_aaa111#1"]["cited_by"])
        self.assertEqual(ids["doc_aaa111#1"]["cited_by"][0]["doc_id"], "doc_bbb222")

    def test_10_i18n_words_present(self):
        """新增文案经 tr() 且字典有英文映射。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        i18n = (ROOT / "ui" / "i18n.js").read_text(encoding="utf-8")
        for word in ("跨文档引用", "暂无其它文档引用此块"):
            self.assertIn('tr("%s")' % word, js)
            self.assertIn('"%s"' % word, i18n)

    def test_11_kb_core_untouched(self):
        """零侵入：kb.py 本轮不改，冻结内核 extract.py 不碰。"""
        import subprocess
        ex = (ROOT / "extract.py").read_text(encoding="utf-8")
        self.assertNotIn("backlink", ex.lower())
        self.assertNotIn("cited_by", ex)

    def test_12_css_class_isolation(self):
        """反链用独立 class——不得混用 kb-rel-*（既有测试按该 class 计数）。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "ui" / "app.css").read_text(encoding="utf-8")
        self.assertIn("kb-backlink-head", js)
        self.assertIn("kb-backlink-item", js)
        # 反链那段代码不得使用 kb-rel-head / kb-rel-item（同源块专用语义）
        idx = js.index('kb-backlink-head')
        segment = js[max(0, idx - 900):idx + 900]
        self.assertNotIn('"kb-rel-head"', segment)
        self.assertNotIn('"kb-rel-item"', segment)
        # 深浅两套主题都要有反链样式
        self.assertIn(".kb-backlink-item", css)
        self.assertIn('html[data-theme="dark"] .kb-backlink-item', css)

    def test_13_backlink_visible_when_browse_covers_single_doc(self):
        """回归：browse 只覆盖第一个文档时，反链仍须可见（曾经恒为空）。

        实测缺陷：peer 若只在传入 id 子集里找，browse(limit=200) 按 doc_id
        排序截断后拿到的全是第一个文档的块，引用方在子集外 → 反链恒空。
        修法：用子集的 content_hash 去**全库**查 peer。
        """
        import kb
        src = ("<!-- src: %s | path: %s.pdf | format: .pdf | converter: t "
               "| extracted: x | size: 1 | sha256: %s | anchors: block,page -->\n")
        for doc, pref in (("doc_AAAA111111", "A"), ("doc_BBBB222222", "B")):
            text = src % (doc, pref, doc[-4:] * 16) + "# 同一标题\n\n"
            for i in range(1, 251):
                text += ("<!-- anchor: %s | block: %d | page: %d -->\n"
                         "共享段落 %d 内容完全一致用于验证反链。\n\n"
                         % (doc, i, i, i))
            p = self.kb_dir / (pref + ".md")
            p.write_text(text, encoding="utf-8")
            kb.ingest_md(self.kb_dir, p, allowed_roots=[self.kb_dir])
        # browse 不带 doc_id → 按 doc_id 排序，limit=200 只够装下第一个文档的 250 块中前 200
        res = kb.browse(self.kb_dir, limit=200)
        ids = [r["id"] for r in res["results"]]
        self.assertTrue(ids)
        self.assertEqual(len({i.split("#")[0] for i in ids}), 1,
                         "前提不成立：browse 应只覆盖一个文档")
        m = self.bl.backlinks_map(self.kb_dir, ids)
        hit = sum(1 for v in m.values() if v)
        self.assertEqual(hit, len(ids),
                         "反链未命中：peer 必须在全库查找，而非仅传入子集")
        self.assertEqual(m[ids[0]][0]["doc_id"], "doc_BBBB222222")

    def test_14_source_ref_dimension(self):
        """溯源维度：块正文残留的源 doc_id 也要算作引用关系。

        content_hash 只能发现「逐字抄录」；提纯产物的块里残留源 doc_id，
        这是「引自原文」的关系——两种都要能查到。
        """
        import kb
        src = ("<!-- src: %s | path: %s | format: %s | converter: %s "
               "| extracted: x | size: 1 | sha256: %s | anchors: block -->\n")
        orig = (src % ("doc_355cdcd8c07c", "原文.pdf", ".pdf", "t", "3" * 64)
                + "# 原文\n\n<!-- anchor: doc_355cdcd8c07c | block: 1 | line: 1..2 -->\n"
                  "这是原文里的核心句子内容。\n\n")
        (self.kb_dir / "o.md").write_text(orig, encoding="utf-8")
        kb.ingest_md(self.kb_dir, self.kb_dir / "o.md",
                     allowed_roots=[self.kb_dir])
        ref = (src % ("doc_ffffffffff", "r.md", ".md", "refine", "f" * 64)
               + "# 提纯\n\n<!-- anchor: doc_ffffffffff | block: 1 | line: 1..2 -->\n"
                 "-- anchor: doc_355cdcd8c07c | block: 1 | line: 1..2 -- 提纯抽出的核心句。\n\n")
        (self.kb_dir / "r.md").write_text(ref, encoding="utf-8")
        kb.ingest_md(self.kb_dir, self.kb_dir / "r.md",
                     allowed_roots=[self.kb_dir])
        res = kb.browse(self.kb_dir, limit=50)
        m = self.bl.backlinks_map(self.kb_dir, [r["id"] for r in res["results"]])
        self.assertIn("doc_ffffffffff#1", m, "提纯产物应识别出引用的原文")
        kinds = {i.get("kind") for i in m["doc_ffffffffff#1"]}
        self.assertIn("source_ref", kinds)
        self.assertIn("doc_355cdcd8c07c",
                      {i["doc_id"] for i in m["doc_ffffffffff#1"]})

    def test_15_db_path_semantics_match_kb(self):
        """_db_path 语义与 kb._db_path 一致（目录 → 目录/kb.sqlite3）。"""
        import kb
        self.assertEqual(self.bl._db_path(self.kb_dir),
                         kb._db_path(self.kb_dir))

    def test_16_hash_index_created(self):
        """content_hash 索引应被创建（反链查询性能）。"""
        import sqlite3
        conn = sqlite3.connect(str(self.kb_dir / "kb.sqlite3"))
        try:
            self.bl._ensure_hash_index(conn)
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' "
                "AND name='ix_entries_hash'").fetchall()
            self.assertTrue(rows, "content_hash 索引未创建")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
