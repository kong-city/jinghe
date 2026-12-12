# -*- coding: utf-8 -*-
"""精核 · S9 阶段 4 知识库核心（正交新能力，不改 extract.py / SPEC.md）。

设计约束（见 docs/S9-阶段4知识库立项与契约对账.md）：
* 纯标准库：sqlite3 + json + re + hashlib + pathlib；零第三方依赖。
* 正交：只消费 extract.py 已产出的 md（src 注释 + 块锚点），不碰冻结内核。
* 可回溯：每条入库条目携带 doc_id + 块锚点 + 来源文件 + sha256。
* 不造假：只重组产物中已有的正文，不生成新内容。
* AI 补写隔离：含 ``[AI ++ … ++]`` 或「AI 补充」分区的条目默认不入库。
* 路径围栏：入库 / 打开只接受白名单目录，拒绝任意路径。

对外 API（纯函数式，便于测试）：
    init_kb(kb_dir) -> dict                       初始化，返回状态
    kb_status(kb_dir) -> dict                     状态：条目数 / 建库时间
    ingest_dir(kb_dir, product_dir, *,           把产物目录入库
               include_ai=False, allowed_roots=None) -> dict
    query(kb_dir, text, *, limit=20) -> dict      关键词检索，带来源标注
    open_source(kb_dir, entry_id, *,             解析条目的原文回跳位置
                allowed_roots=None) -> dict
    reset_kb(kb_dir) -> dict                      清空索引（手动维护入口）
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import explain  # v2.1.4：检索结果解释（为什么命中），独立模块，只读

__version__ = "0.1.0"  # kb 模块自身版本，与软件版本双轨

# ── 解析用的正则（与 extract.py 的产物格式严格对齐）──────────────────────────
_SRC_RE = re.compile(r"^<!--\s*src:\s*(.*?)\s*-->\s*$", re.M)
_ANCHOR_RE = re.compile(r"^<!--\s*anchor:\s*(.*?)\s*-->\s*$", re.M)
_AI_MARK_RE = re.compile(r"\[AI\s*\+\+.*?\+\+\]", re.S)
_AI_SECTION_HEAD = "## AI 补充"


def _parse_fields(text: str) -> dict:
    """把 ``k: v | k2: v2`` 形式解析为字典；首段作为 ``_first``。"""
    out = {}
    parts = [p.strip() for p in text.split("|")]
    if parts and parts[0]:
        out["_first"] = parts[0]
    for p in parts[1:]:
        if ":" in p:
            k, v = p.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _content_hash(text: str) -> str:
    """正文规范化后取 hash，用于去重与完整性。"""
    norm = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


# ── 路径围栏 ────────────────────────────────────────────────────────────────
def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def _check_allowed(target: Path, allowed_roots) -> str:
    """路径必须在允许的根目录之一内，否则拒绝（防目录穿越 / 任意读取）。"""
    roots = list(allowed_roots or [])
    if not roots:
        return "未提供允许的根目录"
    for root in roots:
        if _is_within(target, Path(root)):
            return ""
    return "路径不在允许范围内"


# ── sqlite 存储 ─────────────────────────────────────────────────────────────
def _db_path(kb_dir) -> Path:
    return Path(kb_dir) / "kb.sqlite3"


def _connect(kb_dir):
    Path(kb_dir).mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_db_path(kb_dir)))
    conn.row_factory = sqlite3.Row
    return conn


def _fts_available(conn) -> str:
    """探测 FTS5 分词器。返回 'trigram' / 'unicode61' / ''（不可用）。

    S9 决策：中文检索优先 trigram——unicode61 把连续中文当成一整个 token，
    任意中文子串都匹配不到；trigram 支持中文子串（≥3 字符），短词由 LIKE 兜底。
    """
    for tok in ("trigram", "unicode61"):
        try:
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS __kb_fts_probe "
                "USING fts5(x, tokenize='%s')" % tok
            )
            conn.execute("DROP TABLE __kb_fts_probe")
            return tok
        except sqlite3.Error:
            continue
    return ""


def init_kb(kb_dir) -> dict:
    """初始化知识库（幂等）。"""
    conn = _connect(kb_dir)
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS entries (
                   id TEXT PRIMARY KEY,
                   doc_id TEXT NOT NULL,
                   block INTEGER NOT NULL,
                   locator TEXT NOT NULL DEFAULT '',
                   body TEXT NOT NULL,
                   source_file TEXT NOT NULL,
                   sha256 TEXT NOT NULL DEFAULT '',
                   content_hash TEXT NOT NULL,
                   ref_count INTEGER NOT NULL DEFAULT 1,
                   created_at REAL NOT NULL
               )"""
        )
        tokenizer = _fts_available(conn)
        fts = bool(tokenizer)
        if fts:
            # 分词器变了要重建虚拟表（幂等：先探测旧表是否存在）
            existing = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='entries_fts'"
            ).fetchone()
            want = "tokenize='%s'" % tokenizer
            if existing and want not in (existing[0] or ""):
                conn.execute("DROP TABLE entries_fts")
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts "
                "USING fts5(id UNINDEXED, body, tokenize='%s')" % tokenizer
            )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT OR REPLACE INTO meta(k,v) VALUES('created_at',?)",
            (str(time.time()),),
        )
        conn.execute(
            "INSERT OR REPLACE INTO meta(k,v) VALUES('fts',?)",
            ("1" if fts else "0",),
        )
        conn.execute(
            "INSERT OR REPLACE INTO meta(k,v) VALUES('tokenizer',?)",
            (tokenizer or "none",),
        )
        conn.commit()
        return {
            "ok": True,
            "kb_dir": str(Path(kb_dir).resolve()),
            "fts": fts,
            "tokenizer": tokenizer or "none",
        }
    finally:
        conn.close()


def reset_kb(kb_dir) -> dict:
    """清空条目索引（手动维护入口；不删知识库目录本身）。

    v2.1.11：修「点清空没反应」——
    ① 无 FTS5 的 SQLite（``init_kb`` 设 ``fts='0'``）或全新目录里
       **没有 entries_fts 表**，此前 DELETE 抛错 → 整个清空失败，
       且因缺 rollback，close() 时回滚，条目一条没删。
       现在索引表缺失只跳过该表，条目照常清空。
    ② 异常分支补 ``conn.rollback()``（与 rebuild_index 一致）。
    """
    conn = _connect(kb_dir)
    try:
        try:
            conn.execute("DELETE FROM entries")
        except sqlite3.OperationalError:
            # 主表都不存在 = 本来就是空的（全新目录）——清空视为成功
            pass
        try:
            conn.execute("DELETE FROM entries_fts")
        except sqlite3.OperationalError:
            # 无全文索引表（未建 FTS5 / 全新目录）——跳过即可，
            # 不能因索引表缺失就让整个清空失败。
            pass
        conn.commit()
        try:
            n = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        except sqlite3.OperationalError:
            n = 0          # 主表不存在 = 本来就是空的
        return {"ok": True, "entries": n}
    except sqlite3.Error as e:
        conn.rollback()
        return {"ok": False, "error": "清空失败: %s" % e}
    finally:
        conn.close()


def rebuild_index(kb_dir) -> dict:
    """重建全文索引（``entries_fts``）——S9 风险 R3 承诺的维护入口。

    v1.3.10 新增。此前 ``entries`` 表（主数据）与 ``entries_fts``
    （派生索引）**没有任何维护入口**：一旦二者不一致（分词器换了、
    索引损坏、中途写入失败），检索就会静默漏条目，而用户既查不出原因、
    也没有自救手段——S9 风险登记 R3 明确承诺的「提供『重建索引』与手动清理
    入口」此前完全没落地。

    ``entries`` 是主数据、``entries_fts`` 是纯派生视图，因此可以安全地
    全量重建：清空 FTS 再从 ``entries`` 逐条回填，**不丢任何条目**。
    """
    conn = _connect(kb_dir)
    try:
        tokenizer = _fts_available(conn)
        if not tokenizer:
            return {"ok": False, "fts": False,
                    "error": "当前 SQLite 不支持 FTS5，无法重建全文索引"
                             "（检索将降级为 LIKE 匹配）"}
        total = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        conn.execute("DROP TABLE IF EXISTS entries_fts")
        conn.execute(
            "CREATE VIRTUAL TABLE entries_fts "
            "USING fts5(id UNINDEXED, body, tokenize='%s')" % tokenizer
        )
        rows = conn.execute("SELECT id, body FROM entries").fetchall()
        conn.executemany("INSERT INTO entries_fts(id, body) VALUES(?,?)",
                         [(r["id"], r["body"]) for r in rows])
        conn.commit()
        indexed = conn.execute("SELECT COUNT(*) FROM entries_fts").fetchone()[0]
        return {"ok": True, "entries": total, "indexed": indexed,
                "tokenizer": tokenizer}
    except sqlite3.Error as e:
        conn.rollback()
        return {"ok": False, "error": "重建索引失败: %s" % e}
    finally:
        conn.close()


def kb_status(kb_dir) -> dict:
    db = _db_path(kb_dir)
    if not db.exists():
        return {"ok": True, "initialized": False, "entries": 0, "fts": False}
    conn = _connect(kb_dir)
    try:
        n = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        row = conn.execute("SELECT v FROM meta WHERE k='fts'").fetchone()
        created = conn.execute("SELECT v FROM meta WHERE k='created_at'").fetchone()
        return {
            "ok": True,
            "initialized": True,
            "entries": n,
            "fts": bool(row and row[0] == "1"),
            "created_at": float(created[0]) if created else None,
            "db": str(db.resolve()),
        }
    finally:
        conn.close()


# ── 入库 ────────────────────────────────────────────────────────────────────
def parse_md_entries(md_text: str, *, source_file: str = "") -> dict:
    """解析一份产物 md：返回 src 元数据 + 块条目列表（纯函数，便于测试）。

    块边界是 ``<!-- anchor: ... -->`` 注释；每条正文为锚点后到下一锚点/文末。
    AI 补写内容（``[AI ++ … ++]`` 或「## AI 补充」分区）默认标记 ``is_ai``。
    """
    src_match = _SRC_RE.search(md_text)
    src = _parse_fields(src_match.group(1)) if src_match else {}
    doc_id = (
        src.get("_first")
        or (src.get("path") or "").strip()
        or Path(source_file).stem
    )
    sha256 = src.get("sha256", "")

    anchors = list(_ANCHOR_RE.finditer(md_text))
    entries = []
    in_ai_section = False
    for i, m in enumerate(anchors):
        info = _parse_fields(m.group(1))
        block_raw = info.get("block", "")
        try:
            block = int(block_raw)
        except (TypeError, ValueError):
            block = i + 1
        start = m.end()
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(md_text)
        raw = md_text[start:end].strip()
        # 去掉块内可能残留的其它 HTML 注释（如 "<!-- 本页无文本 -->"）
        body = re.sub(r"<!--.*?-->", "", raw, flags=re.S).strip()
        locator_keys = [
            "%s: %s" % (k, v)
            for k, v in info.items()
            if k not in ("_first", "block")
        ]
        locator = " | ".join(locator_keys)

        # AI 判定：显式 [AI ++ … ++] 标记，或「AI 补充」分区特征（标题含
        # 「模型生成」+ 正文含「原文并不存在」）。两个特征都在原始 body 上取，
        # 不能先删标题行——「模型生成」正是标题行里的关键词。
        in_ai_section = body.startswith(_AI_SECTION_HEAD) or (
            _AI_SECTION_HEAD in body
        )
        is_ai = bool(_AI_MARK_RE.search(body)) or (
            in_ai_section and "原文并不存在" in body
        )
        if not body:
            continue
        entries.append(
            {
                "id": "%s#%d" % (doc_id, block),
                "doc_id": doc_id,
                "block": block,
                "locator": locator,
                "body": body,
                "source_file": source_file,
                "sha256": sha256,
                "content_hash": _content_hash(body),
                "is_ai": is_ai,
            }
        )
    return {"doc_id": doc_id, "sha256": sha256, "src": src, "entries": entries}


def ingest_md(kb_dir, md_path, *, include_ai=False, allowed_roots=None,
              text=None) -> dict:
    """把一份产物 md 入库（幂等去重）。

    v2.2.4：``text`` 可选——调用方（ingest_dir）已读过一遍时可直接传入，
    省掉第二次磁盘读。
    """
    p = Path(md_path)
    err = _check_allowed(p, allowed_roots)
    if err:
        return {"ok": False, "error": err, "file": str(p)}
    if not p.is_file():
        return {"ok": False, "error": "文件不存在", "file": str(p)}

    if text is None:
        text = p.read_text(encoding="utf-8", errors="replace")
    parsed = parse_md_entries(text, source_file=str(p))
    init_kb(kb_dir)
    conn = _connect(kb_dir)
    added = skipped_ai = dup = 0
    try:
        fts = bool(
            conn.execute("SELECT v FROM meta WHERE k='fts'").fetchone()[0] == "1"
        )
        # 批量入库优化：原来逐条 SELECT + INSERT/UPDATE + FTS INSERT（3N 次
        # execute），改为一次性取已有 id、再用 executemany 批量写入（3 次）。
        # 语义保持逐字等价——包括「同一文件内重复 id」：原逻辑第一次 INSERT
        # 后同事务内 SELECT 可见，第二次判 dup；这里用 seen 集合复刻该行为。
        known = {row[0] for row in conn.execute("SELECT id FROM entries")}
        new_rows: list[tuple] = []
        new_fts: list[tuple] = []
        dup_ids: list[tuple] = []
        for e in parsed["entries"]:
            if e["is_ai"] and not include_ai:
                skipped_ai += 1
                continue
            if e["id"] in known:
                dup_ids.append((e["id"],))
                known.add(e["id"])  # 同批次内后续重复也判 dup（幂等累加）
                dup += 1
                continue
            known.add(e["id"])
            new_rows.append((
                e["id"], e["doc_id"], e["block"], e["locator"], e["body"],
                e["source_file"], e["sha256"], e["content_hash"], time.time(),
            ))
            if fts:
                new_fts.append((e["id"], e["body"]))
            added += 1
        if new_rows:
            conn.executemany(
                """INSERT INTO entries
                   (id,doc_id,block,locator,body,source_file,sha256,content_hash,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?)""", new_rows)
        # UPDATE 必须在 INSERT 之后：同文件内重复 id 时，首次插入的行要先存在，
        # 这里的 ref_count+1 才能命中（与原来逐条执行的时序语义一致）。
        if dup_ids:
            conn.executemany(
                "UPDATE entries SET ref_count=ref_count+1 WHERE id=?", dup_ids)
        if new_fts:
            conn.executemany(
                "INSERT INTO entries_fts(id,body) VALUES(?,?)", new_fts)
        conn.commit()
        if added == 0 and dup == 0 and skipped_ai == 0:
            # 诚实降级：该 md 没有 src 注释 / 块锚点，解析不出任何条目。
            # 如实说明原因，**不谎报入库成功**（否则用户以为收进去了）。
            return {
                "ok": False,
                "error": "未找到 src 来源注释或块锚点，无法入库",
                "file": str(p),
                "doc_id": parsed["doc_id"],
                "added": 0,
                "duplicate": 0,
                "skipped_ai": 0,
            }
        return {
            "ok": True,
            "file": str(p),
            "doc_id": parsed["doc_id"],
            "added": added,
            "duplicate": dup,
            "skipped_ai": skipped_ai,
        }
    except sqlite3.Error as ex:
        conn.rollback()
        return {"ok": False, "error": "入库失败: %s" % ex, "file": str(p)}
    finally:
        conn.close()


def ingest_dir(kb_dir, product_dir, *, include_ai=False, allowed_roots=None) -> dict:
    """把一个产物目录里的 md 全部入库；逐文件报告，单个失败不拖垮整批。"""
    d = Path(product_dir)
    err = _check_allowed(d, allowed_roots)
    if err:
        return {"ok": False, "error": err, "dir": str(d)}
    if not d.is_dir():
        return {"ok": False, "error": "产物目录不存在", "dir": str(d)}

    # v1.0.6 修复（用户 2026-11-20 复盘实测：3 个 md 只扫到 1 个）：
    # 旧实现只扫 md/ 一层（glob 非递归），导致 out/derived/ 下的音视频/
    # Word/链接产物与根级 SUMMARY.md 全部漏掉——知识库只能装阶段 1。
    # 现改为递归扫描，并排除**汇总/对账文件**（内容与 md/ 重复，入库会重复命中）。
    _SKIP_NAMES = {"INDEX.md", "MERGED.md"}
    _SKIP_DIRS = {".git", ".svn", "__pycache__", "node_modules", ".ipynb_checkpoints"}
    mds = []
    for p in sorted(d.rglob("*.md")):
        if p.name in _SKIP_NAMES:
            continue
        if any(part in _SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            mds.append(p)
    # v2.2.4：同一 doc_id 的多个产物（阶段 1 的 md/、derived/*_目录与连贯.md、
    # derived/*_逐页.md）**块锚点 id 相同**（id = doc_id#block），入库按 id 去重、
    # 先到先得。此前按路径排序 → 「目录与连贯」(U+76EE) < 「逐页」(U+9010)，
    # 于是**版面产物抢下 #1**，而它的 page 是块序号（错的）；逐页产物只能拿到
    # #2..#N。结果：知识库里 #1 的 locator 指向整篇（line 1..287）而非第 1 页。
    #
    # 修法：**锚点块数多的先入库**（逐页产物 73 块 > 版面 1 块 > 阶段 1 1 块），
    # 让信息最全的那份占位。不改 id key、不改写库语义 —— 其余产物照常入库，
    # 仍能补上独有的块（ref_count 累加语义不变）。
    ordered = []
    for p in mds:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        n = text.count("<!-- anchor:")
        # v2.2.7：**清洗过的产物优先入库**——它是同一文档里内容最干净的
        # 一份（去水印 / 去 CIP 版权页 / 去乱码）。此前只按锚点数排序，
        # 而 OCR 路径下 `_目录与连贯.md` / `_逐页.md` / `_…_干净.md`
        # **锚点数完全相同**（都等于页数），排序退化成路径字典序 →
        # 知识库会吃到**未清洗**的那份。清洗标记写在文件头，稳定可判。
        cleaned = 1 if "<!-- cleaned:" in text else 0
        ordered.append((p, n, cleaned))
    # 清洗优先 → 锚点多优先 → 路径稳定兜底
    ordered.sort(key=lambda x: (-x[2], -x[1], str(x[0])))
    results = []
    for m, _n, _c in ordered:
        r = ingest_md(kb_dir, m, include_ai=include_ai, allowed_roots=allowed_roots)
        results.append(r)
    ok_n = sum(1 for r in results if r.get("ok"))
    return {
        "ok": True,
        "dir": str(d),
        "files": len(mds),
        "succeeded": ok_n,
        "failed": len(mds) - ok_n,
        "added": sum(r.get("added", 0) for r in results),
        "duplicate": sum(r.get("duplicate", 0) for r in results),
        "skipped_ai": sum(r.get("skipped_ai", 0) for r in results),
        "details": results,
    }


# ── 检索 ────────────────────────────────────────────────────────────────────
def query(kb_dir, text, *, limit=20) -> dict:
    """关键词检索：优先 FTS5，缺失时降级 LIKE 扫描（诚实提示）。

    v2.1.4：结果带「为什么命中」的解释——命中词、高亮位置、相关度分数、
    匹配来源（trigram / LIKE 兜底），并**按相关性排序**（此前按块号排，
    等于乱序）。既有返回字段一个不动，只新增。
    """
    q = (text or "").strip()
    if not q:
        return {"ok": False, "error": "查询词为空", "results": []}
    db = _db_path(kb_dir)
    if not db.exists():
        return {"ok": True, "mode": "empty", "results": []}
    conn = _connect(kb_dir)
    try:
        meta_f = conn.execute("SELECT v FROM meta WHERE k='fts'").fetchone()
        meta_t = conn.execute("SELECT v FROM meta WHERE k='tokenizer'").fetchone()
        fts = bool(meta_f and meta_f[0] == "1")
        tokenizer = meta_t[0] if meta_t else ""
        results = []
        mode = "like"
        raw_scores: dict[str, float] = {}
        terms = explain.split_terms(q)
        # v2.1.4：多词查询拆词后用 OR 组合——trigram 只能匹配**连续子串**，
        # 整串短语（"目标设定 学习路径"）必然匹配不到；OR 语义是「任一词命中
        # 即返回」，命中多少词由解释层如实说明，排序按命中词数 + 相关度。
        # 单词查询保持原语义（整串短语，trigram 优势路径）。
        fts_terms = [t for t in terms if len(t) >= 3]
        can_use_fts = fts and tokenizer == "trigram" and terms and \
            len(fts_terms) == len(terms)
        # 两条路都多取一些再在 Python 里排序——否则 SQL 的 LIMIT 会先按
        # 块号/bm25 截断，可能把「命中词更多」的块砍掉（实测 limit=1 时
        # 命中 2 词的块被砍、只剩命中 1 词的）。
        fetch = min(max(limit * 5, limit), 1000)
        if can_use_fts:
            try:
                if len(terms) == 1:
                    match_expr = '"%s"' % terms[0].replace('"', '""')
                else:
                    match_expr = " OR ".join(
                        '"%s"' % t.replace('"', '""') for t in terms)
                rows = conn.execute(
                    """SELECT e.*, bm25(entries_fts) AS _bm25 FROM entries_fts f
                       JOIN entries e ON e.id=f.id
                       WHERE entries_fts MATCH ?
                       ORDER BY _bm25 LIMIT ?""",
                    (match_expr, fetch),
                ).fetchall()
                results = [dict(r) for r in rows]
                mode = "trigram"
                for r in results:
                    v = r.get("_bm25")
                    if isinstance(v, (int, float)):
                        raw_scores[r["id"]] = float(v)
            except sqlite3.Error:
                # bm25 不可用（老 SQLite）→ 退回按块号排序，不影响功能
                results = []
        if not results:
            # LIKE 兜底：任意长度（含 2 字中文词）、trigram 未命中或不可用时。
            # 多词 → 逐词 OR；多取一些再在 Python 里按相关性排——
            # 否则按块号截断会切掉最相关的。
            if len(terms) > 1:
                where = " OR ".join(
                    "body LIKE ? ESCAPE '\\'" for _ in terms)
                args = ["%{0}%".format(t.replace("%", "\\%").replace("_", "\\_"))
                        for t in terms]
            else:
                where = "body LIKE ? ESCAPE '\\'"
                args = ["%{0}%".format(q.replace("%", "\\%").replace("_", "\\_"))]
            rows = conn.execute(
                "SELECT * FROM entries WHERE %s ORDER BY block LIMIT ?" % where,
                args + [fetch],
            ).fetchall()
            results = [dict(r) for r in rows]
            # v2.1.5：trigram 路返回 0 行而走 LIKE 兜底时，mode 必须**真的**
            # 改成 like——留着 "trigram" 会让「匹配来源」这个说明本身说谎
            # （实测索引陈旧时 mode=trigram，行其实来自 LIKE）。
            mode = "like"
        # 只回传带来源标注的字段 + 命中解释；正文按命中位置截片段
        out = []
        for r in results:
            body = r["body"]
            exp = explain.explain(body, q, match_mode=mode,
                                  raw_score=raw_scores.get(r["id"]))
            item = {
                "id": r["id"],
                "doc_id": r["doc_id"],
                "block": r["block"],
                "locator": r["locator"],
                "source_file": r["source_file"],
                "sha256": r["sha256"],
                # 片段围绕命中位置（此前固定取块首 200 字，命中在第 300 字就看不见）
                "snippet": exp["snippet"],
                # ↓ 新增：为什么命中
                "score": exp["score"],
                "match_mode": exp["match_mode"],
                "matched_terms": exp["matched_terms"],
                "query_terms": exp["query_terms"],
                "highlights": exp["highlights"],
                "coverage": exp["coverage"],
                "hit_count": exp["hit_count"],
                "outside_hits": exp["outside_hits"],
                # v2.1.5：必须把 raw_score 带进 item——否则 normalize_scores
                # 取不到，SQL 层算的 bm25 被整段丢弃、白算。
                "raw_score": exp["raw_score"],
            }
            out.append(item)
        # 按相关性排序：命中词占比 → 批内相关度（rank_score，两路方向统一）
        # → 块号。**不能直接用 raw_score 排序**：bm25 是负值（越负越相关，
        # 升序才对），而 LIKE 路的合成值越大越相关（升序就反了）。
        out = explain.normalize_scores(out)
        out.sort(key=lambda x: (-x.get("score", 0.0),
                                -x.get("rank_score", 0.0),
                                x.get("block", 0)))
        out = out[:limit]
        for item in out:
            item.pop("raw_score", None)
            item.pop("rank_score", None)
        return {"ok": True, "mode": mode, "count": len(out), "results": out}
    finally:
        conn.close()


def browse(kb_dir, *, limit: int = 200, doc_id: str = "") -> dict:
    """块浏览（v1.6.3）：按 doc_id 分组返回完整块，供思源式三栏展示。

    纯只读。与 query 的区别：无需关键词、返回完整 body（非截断 snippet），
    并附文档分组统计。不改变任何既有 API 行为。
    """
    db = _db_path(kb_dir)
    if not db.exists():
        return {"ok": True, "mode": "empty", "count": 0, "results": [], "docs": []}
    conn = _connect(kb_dir)
    try:
        if doc_id:
            rows = conn.execute(
                "SELECT * FROM entries WHERE doc_id=? ORDER BY block LIMIT ?",
                (doc_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM entries ORDER BY doc_id, block LIMIT ?",
                (limit,),
            ).fetchall()
        results = []
        docs = {}
        for r in rows:
            item = {k: r[k] for k in ("id", "doc_id", "block", "locator", "body",
                                      "source_file", "sha256", "created_at")}
            results.append(item)
            d = docs.setdefault(item["doc_id"], {
                "doc_id": item["doc_id"], "blocks": 0,
                "source_file": item["source_file"],
            })
            d["blocks"] += 1
        return {"ok": True, "mode": "browse", "count": len(results),
                "results": results, "docs": list(docs.values())}
    finally:
        conn.close()

def open_source(kb_dir, entry_id, *, allowed_roots=None) -> dict:
    """解析条目的原文回跳位置（doc_id + 块锚点 + 来源文件）。"""
    db = _db_path(kb_dir)
    if not db.exists():
        return {"ok": False, "error": "知识库未初始化"}
    conn = _connect(kb_dir)
    try:
        row = conn.execute(
            "SELECT * FROM entries WHERE id=?", (entry_id,)
        ).fetchone()
        if not row:
            return {"ok": False, "error": "条目不存在", "id": entry_id}
        src_file = Path(row["source_file"])
        err = _check_allowed(src_file, allowed_roots)
        if err:
            return {"ok": False, "error": err}
        return {
            "ok": True,
            "id": row["id"],
            "doc_id": row["doc_id"],
            "block": row["block"],
            "locator": row["locator"],
            "source_file": str(src_file),
            "sha256": row["sha256"],
            "exists": src_file.is_file(),
        }
    finally:
        conn.close()
