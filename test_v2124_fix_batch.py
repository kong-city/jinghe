#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.4 · 四项用户可感知缺陷 守护测试。

1. **知识库 locator 混合来源**：同一 doc_id 的多个产物（阶段 1 的 md/、
   derived/*_目录与连贯.md、derived/*_逐页.md）**块锚点 id 相同**
   （id = doc_id#block），入库按 id 去重、先到先得。此前按路径排序 →
   「目录与连贯」(U+76EE) < 「逐页」(U+9010) → 版面产物抢下 #1，
   而它的 page 是**块序号**（错的）；逐页产物只拿到 #2..#N。
   结果：知识库里 #1 的 locator 指向整篇（line 1..287）而非第 1 页。
   修法：锚点块数多的先入库。

2. **backlinks 在大库会抛 OperationalError**：``IN (...)`` 直接拼全部 hash，
   超过 SQLite 绑定变量上限（本机 32766）→ 抛错。函数内原先没有 try。

3. **视频字幕正文被改写**：``re.sub(r"<[^>]+>", "", content)`` 会把正文里
   字面的尖括号内容一并删掉（"a < b > c" → "a  c"），而产物却声明
   「原文，未改写语义」——声明与行为矛盾。

4. **字幕数语义错**：``subtitle_count`` 是**字幕流条数**，却渲染成「N 条」，
   与同文件里真正的条目数「已导出 N 条」混淆。
"""
import re
import sqlite3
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


class TestIngestPriority(unittest.TestCase):
    """问题 1：同一 doc_id 的多产物入库，块数最多的那份占位。"""

    def _make_tree(self, base: Path):
        """造三份同 doc_id 的产物：阶段1(1块) / 版面(1块,错页码) / 逐页(3块)。"""
        (base / "md").mkdir(parents=True, exist_ok=True)
        (base / "derived").mkdir(parents=True, exist_ok=True)
        src = ("<!-- source: x.pdf | format: .pdf | extracted: 2026-01-01 -->\n"
               "<!-- src: doc_0123456789ab | path: x.pdf | format: .pdf "
               "| converter: 内置 | extracted: 2026-01-01 | size: 10 "
               "| sha256: x | anchors: page,block,line -->\n")
        (base / "md" / "001-x.md").write_text(
            src + "<!-- anchor: doc_0123456789ab | block: 1 | page: 1 "
            "| line: 1..287 -->\n全文第一行\n第二行\n", encoding="utf-8")
        (base / "derived" / "x_目录与连贯.md").write_text(
            src + "<!-- anchor: doc_0123456789ab | block: 1 | page: 1 "
            "| line: 1..287 -->\n重排正文\n", encoding="utf-8")
        (base / "derived" / "x_逐页.md").write_text(
            src + "".join(
                "<!-- anchor: doc_0123456789ab | block: %d | page: %d "
                "| line: %d..%d -->\n第%d页正文\n" % (i, i, i, i, i)
                for i in (1, 2, 3)), encoding="utf-8")

    def test_01_fullest_product_wins_block1(self):
        """#1 必须由**块数最多**的产物占位（逐页），而不是版面/阶段1。"""
        import kb
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "out"
            self._make_tree(base)
            kbd = Path(td) / "kb"
            kbd.mkdir()
            kb.init_kb(kbd)
            kb.ingest_dir(kbd, base, allowed_roots=[str(base)])
            db = (list(kbd.glob("*.sqlite3")) + list(kbd.glob("*.db")))[0]
            con = sqlite3.connect(str(db))
            row = con.execute(
                "SELECT locator, source_file FROM entries "
                "WHERE id='doc_0123456789ab#1'").fetchone()
            con.close()
            self.assertIsNotNone(row, "#1 未入库")
            locator, src_file = row
            self.assertIn("逐页", src_file,
                          "#1 被 %s 抢走了（应归逐页产物）" % src_file)
            # 逐页的 #1 是 line 1..1（单页），不是整篇 line 1..287
            self.assertNotIn("1..287", locator,
                             "#1 的 locator 仍指向整篇：%s" % locator)

    def test_02_no_lost_blocks(self):
        """择优只影响「谁占位」，不丢块：三个块都应在库里。"""
        import kb
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "out"
            self._make_tree(base)
            kbd = Path(td) / "kb"
            kbd.mkdir()
            kb.init_kb(kbd)
            kb.ingest_dir(kbd, base, allowed_roots=[str(base)])
            db = (list(kbd.glob("*.sqlite3")) + list(kbd.glob("*.db")))[0]
            con = sqlite3.connect(str(db))
            n = con.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
            con.close()
            self.assertEqual(n, 3, "块数不对（应 3）")


class TestBacklinksChunk(unittest.TestCase):
    """问题 2：hashes 超过 SQLite 变量上限时不再抛异常。"""

    def test_03_chunked_exists(self):
        src = (ROOT / "knowledge" / "backlinks.py").read_text(encoding="utf-8")
        self.assertIn("def _chunked(", src)
        self.assertIn("_SQL_MAX_VARS", src)

    def test_04_no_single_big_in(self):
        """不得再出现「把全部 hash 拼进一条 IN」的写法。"""
        src = (ROOT / "knowledge" / "backlinks.py").read_text(encoding="utf-8")
        # 允许的写法：_chunked(...) 循环里拼 IN；禁止：placeholders 直接由
        # 整个 hashes 列表生成且未分批
        self.assertNotIn('placeholders = ",".join("?" for _ in hashes)', src)
        self.assertNotIn('ph = ",".join("?" for _ in hashes)', src)

    def test_05_large_library_no_operational_error(self):
        """造超过变量上限的库（32800 块）→ 不抛 OperationalError。"""
        import kb
        import backlinks as BL
        td = tempfile.mkdtemp()
        try:
            kbd = Path(td) / "kb"
            kbd.mkdir()
            kb.init_kb(kbd)
            db = (list(kbd.glob("*.sqlite3")) + list(kbd.glob("*.db")))[0]
            con = sqlite3.connect(str(db))
            n = 32800
            con.executemany(
                "INSERT INTO entries (id,doc_id,block,content_hash,body,"
                "source_file,sha256,created_at) VALUES (?,?,?,?,?,?,?,?)",
                [("doc_big#%d" % i, "doc_big", i, "h%05d" % i, "body%d" % i,
                  "f.pdf", "s%d" % i, "2026-01-01") for i in range(n)])
            con.commit()
            con.close()
            res = BL.backlinks_for_doc(kbd, "doc_big", limit=10)
            self.assertTrue(res.get("ok"))
            self.assertEqual(res.get("blocks"), n)
        finally:
            import shutil
            shutil.rmtree(td, ignore_errors=True)

    def test_06_old_style_indeed_fails(self):
        """对照：旧写法（一次拼全部变量）确实会失败——证明测试有意义。"""
        con = sqlite3.connect(":memory:")
        try:
            con.execute("CREATE TABLE t(a)")
            con.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(10)])
            values = list(range(33000))
            with self.assertRaises(sqlite3.OperationalError):
                con.execute("SELECT a FROM t WHERE a IN (%s)"
                            % ",".join("?" * len(values)), values)
        finally:
            con.close()


class TestSubtitleParsing(unittest.TestCase):
    """问题 3：字面尖括号不被改写，只剥已知格式标签。"""

    def setUp(self):
        import video_transcribe as vt
        self.vt = vt

    def test_07_known_tags_stripped(self):
        subs = self.vt.parse_srt(
            "1\n00:00:00,000 --> 00:00:02,500\n第一条<i>字幕</i>\n\n")
        self.assertEqual(len(subs), 1)
        self.assertEqual(subs[0]["text"], "第一条字幕")

    def test_08_literal_angle_preserved(self):
        """字面的 < > 必须保留（此前被整段删掉）。"""
        subs = self.vt.parse_srt(
            "1\n00:00:00,000 --> 00:00:02,500\n当 a < b > c 时成立\n\n")
        self.assertEqual(len(subs), 1)
        self.assertIn("< b >", subs[0]["text"],
                      "字面尖括号被改写：%r" % subs[0]["text"])

    def test_09_ass_style_tag_stripped(self):
        subs = self.vt.parse_srt(
            "1\n00:00:00,000 --> 00:00:02,500\n{\\an8}定位行\n\n")
        self.assertEqual(subs[0]["text"], "定位行")

    def test_10_declaration_matches_behaviour(self):
        """声明不得再说「未改写语义」——实际会剥标签。"""
        src = (ROOT / "media" / "video_transcribe.py").read_text(encoding="utf-8")
        # 只看**实际渲染文案**（排除解释历史缘由的注释行）
        body = "\n".join(ln for ln in src.splitlines()
                          if not ln.strip().startswith("#"))
        self.assertNotIn("原文，未改写语义", body)
        self.assertIn("文字本身未改写", body)


class TestSubtitleCountWording(unittest.TestCase):
    """问题 4：字幕「轨数」与「条目数」不再都叫「条」。"""

    def test_11_track_count_not_called_条(self):
        src = (ROOT / "media" / "video_transcribe.py").read_text(encoding="utf-8")
        self.assertNotIn('"- 内嵌字幕轨：%d 条%s"', src)
        self.assertIn('"- 内嵌字幕轨：%d 个%s"', src)

    def test_12_entry_count_line_exists(self):
        """条目数那一行仍在（且是真条目数）。"""
        src = (ROOT / "media" / "video_transcribe.py").read_text(encoding="utf-8")
        self.assertIn('"- 字幕条目：%d"', src)


class TestContract(unittest.TestCase):

    def test_13_video_no_cross_import(self):
        """契约红线：video_transcribe 不得 import audio_transcribe / extract。"""
        src = (ROOT / "media" / "video_transcribe.py").read_text(encoding="utf-8")
        self.assertNotIn("import audio_transcribe", src)
        self.assertNotIn("import extract", src)

    def test_14_frozen_untouched(self):
        import subprocess
        diff = subprocess.run(
            ["git", "diff", "HEAD", "--", "extract.py", "SPEC.md", "test_extract.py"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
            errors="replace").stdout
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

    def test_15_no_new_endpoint(self):
        """不得新增 API 路径。"""
        self.assertNotIn("/api/kb/backlinks", (ROOT / "ui" / "app.js").read_text(
            encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
