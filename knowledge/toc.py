#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提纯产物目录（v2.1.2 · 独立后处理层，只读）。

提纯产物（``.refine.md``）是**扁平**的：`## 文档信息` / `## 核心知识点` /
`## 提纯元数据`，核心知识点是一列带 block 锚点的要点，没有章节层级——
所以「提纯目录」不是章节目录，而是**核心知识点导航**：按关键词聚类分组，
每条挂 block 锚点可跳转回原文位置。

只读、零第三方依赖、不碰冻结内核、不写任何文件。
"""
from __future__ import annotations

import re
from pathlib import Path

__version__ = "0.1.0"

# 提纯产物的核心知识点区块
_CORE_SECTION = "## 核心知识点"
_META_SECTION = "## 提纯元数据"

_ANCHOR_RE = re.compile(
    r"<!--\s*anchor:\s*(?P<anchor>[^-]*?)\s*-->")
_KW_RE = re.compile(r"关键词：(?P<kw>[^｜|]*)")
_SCORE_RE = re.compile(r"评分：(?P<score>[0-9.]+)")
_BLOCK_RE = re.compile(r"block:\s*(?P<block>\d+)")


def _split_sections(text: str) -> dict:
    """按二级标题切分，返回 {标题: 正文}。"""
    out: dict[str, str] = {}
    cur = ""
    buf: list[str] = []
    for line in (text or "").splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if cur:
                out[cur] = "\n".join(buf)
            cur = m.group(1)
            buf = []
        elif cur:
            buf.append(line)
    if cur:
        out[cur] = "\n".join(buf)
    return out


def _parse_points(core_text: str) -> list[dict]:
    """解析核心知识点区块：每条取锚点、block、摘要、关键词、评分。"""
    points: list[dict] = []
    lines = (core_text or "").splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        am = _ANCHOR_RE.search(line)
        if not am:
            idx += 1
            continue
        anchor_raw = am.group("anchor")
        block_m = _BLOCK_RE.search(anchor_raw)
        # 锚点之后的第一条非空行是正文
        text = ""
        j = idx + 1
        while j < len(lines):
            stripped = lines[j].strip()
            if stripped and not stripped.startswith("<sub"):
                text = stripped.lstrip("- ").strip()
                break
            j += 1
        # 该条目的 <sub> 行（关键词/依据/评分）
        sub = ""
        for k in range(idx + 1, min(idx + 6, len(lines))):
            if "<sub" in lines[k]:
                sub = lines[k]
                break
        kw_m = _KW_RE.search(sub)
        sc_m = _SCORE_RE.search(sub)
        keywords = []
        if kw_m:
            keywords = [w.strip() for w in re.split(r"[、,，/]", kw_m.group("kw"))
                        if w.strip()]
        points.append({
            "anchor": anchor_raw.strip(),
            "block": int(block_m.group("block")) if block_m else 0,
            "text": text,
            "keywords": keywords,
            "score": float(sc_m.group("score")) if sc_m else None,
            "line": idx + 1,
        })
        idx = j if j > idx else idx + 1
    return points


def _group_by_keyword(points: list[dict], *, max_groups: int = 12) -> list[dict]:
    """按关键词聚类；无关键词的条目归入「其它要点」。

    组内按评分降序；组按「命中条目数」降序——出现最频繁的主题排最前。
    """
    groups: dict[str, list[dict]] = {}
    order: list[str] = []
    for p in points:
        key = p["keywords"][0] if p["keywords"] else "其它要点"
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(p)
    result = []
    for key in order:
        items = sorted(groups[key], key=lambda x: -(x.get("score") or 0))
        result.append({
            "keyword": key,
            "count": len(items),
            "items": items,
        })
    result.sort(key=lambda g: (-g["count"], g["keyword"]))
    return result[:max_groups]


def build_toc(md_text: str, *, max_groups: int = 12) -> dict:
    """从提纯产物 md 生成目录。

    返回 ``{ok, mode, count, groups, points}``：
    - ``groups``：按关键词分组的目录树；
    - ``points``：扁平条目列表（前端可直接用）。

    不是提纯产物（如普通 md）时返回 ``mode="none"``，不报错。
    """
    if not md_text:
        return {"ok": True, "mode": "none", "count": 0, "groups": [],
                "points": [], "reason": "空内容"}
    sections = _split_sections(md_text)
    core = sections.get(_CORE_SECTION)
    if core is None:
        # 可能有别的标题写法；兜底：找含「核心」与「知识点」的标题
        for title, body in sections.items():
            if "核心" in title and "知识点" in title:
                core = body
                break
    if core is None:
        return {"ok": True, "mode": "none", "count": 0, "groups": [],
                "points": [], "reason": "非提纯产物（无核心知识点区块）"}
    points = _parse_points(core)
    if not points:
        return {"ok": True, "mode": "none", "count": 0, "groups": [],
                "points": [], "reason": "核心知识点区块为空"}
    groups = _group_by_keyword(points, max_groups=max_groups)
    return {"ok": True, "mode": "toc", "count": len(points),
            "groups": groups, "points": points,
            "has_meta": _META_SECTION in sections}


def toc_for_file(path) -> dict:
    """读文件生成目录；文件不可读时如实返回不可用。"""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"ok": False, "mode": "error", "count": 0, "groups": [],
                "points": [], "reason": "读取失败：%s" % exc}
    return build_toc(text)
