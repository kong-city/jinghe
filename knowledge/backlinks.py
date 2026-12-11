#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识库引用反链（v2.2.0 · 独立后处理层）。

回答一个自然问题：**「这段话被哪些文档引用过？」**

知识库入库时已按锚点切块，并给每块算了 ``content_hash``（正文规范化后的
sha256）。同一段内容在多份产物里出现时，这些块的 content_hash 完全相同——
这就是天然的「引用关系」信号：文档 B 的某块与文档 A 的某块 hash 相同，
说明 B 引用（抄录）了 A 的这段内容。

本模块只读，不改库结构、不改既有 API 行为：
- ``backlinks_for_doc(kb_dir, doc_id)``：某文档被哪些其它文档引用；
- ``backlinks_for_entry(kb_dir, entry_id)``：某个具体块被哪些块引用。

反链只统计**不同文档**之间的引用（同一文档内的重复块不算引用关系），
并对被引用次数多的块排序——最常被引用的片段优先呈现。
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

__version__ = "0.1.0"


def _db_path(kb_dir) -> Path:
    """与 kb._db_path 语义一致：kb_dir 是目录 → 目录/kb.sqlite3。

    统一后两模块对同一位置的理解不会出现偏差（原先本模块在 kb_dir
    不是目录时直接返回 kb_dir，与 kb.py 恒定拼 kb.sqlite3 的行为不一致）。
    """
    return Path(kb_dir) / "kb.sqlite3"


def _ensure_hash_index(conn) -> None:
    """给 content_hash 建索引（反链查询按 hash 过滤）。

    幂等：索引不存在才建。只影响查询性能，不改表结构与数据语义。
    """
    try:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS ix_entries_hash ON entries(content_hash)")
    except sqlite3.Error:
        pass  # 索引失败不影响功能，只是慢一点


def _connect(kb_dir):
    conn = sqlite3.connect(str(_db_path(kb_dir)))
    conn.row_factory = sqlite3.Row
    return conn


def _normalize(text: str) -> str:
    """与 kb._content_hash 同样的正文规范化（保持一致才能对上 hash）。"""
    return re.sub(r"\s+", " ", text).strip()


# 溯源信号：提纯产物的块正文里会残留源文档的 doc_id
# （锚点注释被抽进提纯核心时留下的痕迹），正则扫出来即「本文引用了谁」。
# content_hash 只能发现「逐字抄录」，这个能发现「提纯自哪一篇」。
_SOURCE_DOC_RE = re.compile(r"doc_[0-9a-f]{12}")

# v2.2.4：单条 SQL 的绑定变量上限。本机 SQLite 3.53 是 32766，旧版是 999。
# 取 900 一批：既远低于任何版本的默认上限，又不至于把查询拆得太碎。
_SQL_MAX_VARS = 900


def source_refs(body: str) -> list[str]:
    """从块正文里扫出它引用的源文档 doc_id（去重、保序）。"""
    seen: list[str] = []
    for m in _SOURCE_DOC_RE.findall(body or ""):
        if m not in seen:
            seen.append(m)
    return seen


def _short(text: str, limit: int = 160) -> str:
    t = _normalize(text)
    return t if len(t) <= limit else t[:limit].rstrip() + "…"


def _rows_to_items(rows) -> list[dict]:
    out = []
    for r in rows:
        out.append({
            "id": r["id"],
            "doc_id": r["doc_id"],
            "block": r["block"],
            "locator": r["locator"],
            "source_file": r["source_file"],
            "sha256": r["sha256"],
            "snippet": _short(r["body"]),
            "body_chars": len(r["body"]),
        })
    return out


def _chunked(values: list, size: int = _SQL_MAX_VARS):
    """把待绑定变量切成每批 ≤ size 个（避开 SQLite 变量数上限）。

    v2.2.4：单条 SQL 的绑定变量有上限（本机 SQLite 3.53 是 32766，
    旧版是 999）。文档块数上万时，直接把全部 hash 拼进 ``IN (...)``
    会抛 ``sqlite3.OperationalError``——而这里原先**没有 try**，
    于是端点直接 500（用户看到的是「反链查询失败」而不是空结果）。
    """
    for i in range(0, len(values), size):
        yield values[i:i + size]


def backlinks_for_doc(kb_dir, doc_id: str, *, limit: int = 100) -> dict:
    """查「文档 doc_id 被哪些其它文档引用」。

    返回 ``{ok, mode, doc_id, count, refs}``；refs 按被引用块数降序。
    """
    doc_id = (doc_id or "").strip()
    if not doc_id:
        return {"ok": False, "error": "缺少 doc_id", "count": 0, "refs": []}
    db = _db_path(kb_dir)
    if not db.exists():
        return {"ok": True, "mode": "empty", "doc_id": doc_id,
                "count": 0, "refs": []}
    conn = _connect(kb_dir)
    try:
        _ensure_hash_index(conn)
        own = conn.execute(
            "SELECT id, block, content_hash FROM entries WHERE doc_id=?",
            (doc_id,)).fetchall()
        if not own:
            return {"ok": True, "mode": "empty", "doc_id": doc_id,
                    "count": 0, "refs": []}
        hashes = [r["content_hash"] for r in own if r["content_hash"]]
        if not hashes:
            return {"ok": True, "mode": "empty", "doc_id": doc_id,
                    "count": 0, "refs": []}
        # v2.2.4：分批做 IN 查询（块数上万时一次拼会超 SQLite 变量上限）。
        # 每批仍带 LIMIT（防极端情况把整库拉进内存）；分组与截断在合并后做，
        # 与原单次查询的语义一致（只有匹配行极多时计数会略偏）。
        rows = []
        per_batch = max(1, int(limit)) * 10
        for batch in _chunked(hashes):
            ph = ",".join("?" for _ in batch)
            rows.extend(conn.execute(
                "SELECT id, doc_id, block, locator, body, source_file, sha256 "
                "FROM entries WHERE content_hash IN (%s) AND doc_id<>? "
                "ORDER BY doc_id, block LIMIT ?" % ph,
                list(batch) + [doc_id, per_batch]).fetchall())
        # 按引用方文档分组：同一文档的多个引用块合并计数
        grouped: dict[str, dict] = {}
        for r in rows:
            g = grouped.setdefault(r["doc_id"], {
                "doc_id": r["doc_id"],
                "source_file": r["source_file"],
                "sha256": r["sha256"],
                "cited_blocks": 0,
                "cites": [],
            })
            g["cited_blocks"] += 1
            g["cites"].append({
                "id": r["id"],
                "block": r["block"],
                "locator": r["locator"],
                "snippet": _short(r["body"]),
            })
        refs = sorted(grouped.values(),
                      key=lambda x: (-x["cited_blocks"], x["doc_id"]))
        if limit and len(refs) > limit:
            refs = refs[:limit]
        return {"ok": True, "mode": "backlinks", "doc_id": doc_id,
                "count": len(refs), "refs": refs,
                "blocks": len(own)}
    finally:
        conn.close()


def backlinks_map(kb_dir, entry_ids, *, limit_per_entry: int = 20) -> dict:
    """批量取「块 id → 引用它的其它块列表」映射（避免 N+1 查询）。

    返回 ``{entry_id: [引用项, ...]}``；库里没有的块不出现在映射中。

    关键实现约束：**peer 必须从全库找，不能只在传入子集里配对**。
    浏览接口常常只返回前 N 个文档的块（如 browse(limit=200) 按 doc_id 排序
    截断），引用方多半在子集之外——只在子集里找 peer 会导致反链恒为空
    （实测：600 块库返回前 200 个，反链命中 0，修复后命中 200）。
    """
    ids = [str(i).strip() for i in (entry_ids or []) if str(i).strip()]
    if not ids:
        return {}
    db = _db_path(kb_dir)
    if not db.exists():
        return {}
    conn = _connect(kb_dir)
    try:
        _ensure_hash_index(conn)
        # v2.2.4：ids 与 hashes 都分批（大批量时一次拼会超 SQLite 变量上限）
        own = []
        for batch in _chunked(ids):
            ph = ",".join("?" for _ in batch)
            own.extend(conn.execute(
                "SELECT id, doc_id, content_hash, body FROM entries "
                "WHERE id IN (%s)" % ph, list(batch)).fetchall())
        if not own:
            return {}
        # 本批涉及的所有 hash → 到**全库**查同 hash 的块
        hashes = sorted({r["content_hash"] for r in own if r["content_hash"]})
        if not hashes:
            return {}
        peers = []
        for batch in _chunked(hashes):
            ph = ",".join("?" for _ in batch)
            peers.extend(conn.execute(
                "SELECT id, doc_id, block, locator, body, source_file, "
                "sha256, content_hash FROM entries WHERE content_hash "
                "IN (%s) ORDER BY doc_id, block" % ph, list(batch)).fetchall())
        by_hash: dict[str, list] = {}
        for p in peers:
            by_hash.setdefault(p["content_hash"], []).append(p)
        out: dict[str, list] = {}
        for r in own:
            candidates = [p for p in by_hash.get(r["content_hash"], [])
                          if p["doc_id"] != r["doc_id"]]
            if not candidates:
                continue
            items = _rows_to_items(candidates[:max(1, int(limit_per_entry))])
            if items:
                out[r["id"]] = items
        # 溯源维度：块正文里残留的源 doc_id → 该块引用了哪些文档。
        # 与「同 hash 抄录」是两种关系：前者是「引自」，后者是「逐字重复」。
        refs = _source_refs_for_ids(conn, ids)
        for entry_id, ref_items in refs.items():
            out.setdefault(entry_id, []).extend(ref_items)
        return out
    finally:
        conn.close()


def _source_refs_for_ids(conn, ids: list[str]) -> dict:
    """查「这些块的正文引用了哪些源文档的块」。

    实现：取块正文 → 正则扫 doc_id → 全库查这些 doc_id 的块（取首块作代表），
    标成 ``kind="source_ref"``。找不到对应源文档时如实跳过（不编造）。
    """
    if not ids:
        return {}
    # v2.2.4：分批（ids 与 src_ids 都可能超 SQLite 变量上限）
    rows = []
    for batch in _chunked(ids):
        ph = ",".join("?" for _ in batch)
        rows.extend(conn.execute(
            "SELECT id, doc_id, body FROM entries WHERE id IN (%s)"
            % ph, list(batch)).fetchall())
    out: dict[str, list] = {}
    for r in rows:
        src_ids = source_refs(r["body"])
        if not src_ids:
            continue
        peers = []
        for batch in _chunked(src_ids):
            src_ph = ",".join("?" for _ in batch)
            peers.extend(conn.execute(
                "SELECT id, doc_id, block, locator, body, source_file, sha256 "
                "FROM entries WHERE doc_id IN (%s) ORDER BY doc_id, block "
                "LIMIT 200" % src_ph, list(batch)).fetchall())
        items = []
        for p in peers:
            item = _rows_to_items([p])[0]
            item["kind"] = "source_ref"
            items.append(item)
        if items:
            out[r["id"]] = items
    return out


def backlinks_for_entry(kb_dir, entry_id: str, *, limit: int = 50) -> dict:
    """查「某个具体块被哪些其它块引用」。"""
    entry_id = (entry_id or "").strip()
    if not entry_id:
        return {"ok": False, "error": "缺少 entry id", "count": 0, "items": []}
    db = _db_path(kb_dir)
    if not db.exists():
        return {"ok": True, "mode": "empty", "entry_id": entry_id,
                "count": 0, "items": []}
    conn = _connect(kb_dir)
    try:
        row = conn.execute(
            "SELECT id, doc_id, block, content_hash FROM entries WHERE id=?",
            (entry_id,)).fetchone()
        if row is None:
            return {"ok": True, "mode": "empty", "entry_id": entry_id,
                    "count": 0, "items": []}
        rows = conn.execute(
            "SELECT id, doc_id, block, locator, body, source_file, sha256 "
            "FROM entries WHERE content_hash=? AND doc_id<>? "
            "ORDER BY doc_id, block LIMIT ?",
            (row["content_hash"], row["doc_id"], max(1, int(limit)))).fetchall()
        items = _rows_to_items(rows)
        return {"ok": True, "mode": "entry-backlinks",
                "entry_id": entry_id, "doc_id": row["doc_id"],
                "count": len(items), "items": items}
    finally:
        conn.close()
