#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识库检索结果解释（v2.1.4 · 独立后处理层，只读）。

回答用户检索后最自然的疑问：**「为什么这条会命中？」**

现状的三个盲点（本模块补齐）：
1. 前端高亮只支持**整串**匹配——查「目标设定 学习路径」时整串找不到，
   结果一个字都不高亮；本模块按词切分，逐词给位置。
2. 检索结果的 snippet 从**块首**截 200 字——命中词在第 300 字时，
   用户根本看不到命中在哪；本模块给「围绕命中位置」的片段。
3. 结果**没有分数**、且按块号排序（等于乱序）；本模块给归一化相关度，
   让最相关的排前面，并如实说明匹配来源（trigram / LIKE 兜底）。

零第三方依赖，纯标准库。不改 db.py / kb.py 的既有返回字段——只新增。
"""
from __future__ import annotations

import re

__version__ = "0.1.0"

# 查询串切词：空白 + 常见中英文标点
_TERM_SPLIT = re.compile(r"[\s,，。、；;：:!?！？\"'“”‘’()（）\[\]【】/\\|]+")

# 高亮片段窗口：命中前后的字符数
_LEAD = 48
_TAIL = 132
# 片段最大跨度：命中分散太远时退回首个命中窗口（如实告知另有几处在片段外）
_MAX_SPAN = 400


def split_terms(query: str) -> list[str]:
    """把查询串切成用于匹配的词（去重、保序、去空）。

    单个中文字（如「学」）也算一个词——LIKE 兜底路支持 2 字词，
    解释层必须与之一致，否则会出现「命中了但没解释」。
    """
    out: list[str] = []
    for raw in _TERM_SPLIT.split((query or "").strip()):
        t = raw.strip()
        if t and t not in out:
            out.append(t)
    return out


def find_hits(body: str, terms: list[str]) -> list[dict]:
    """在正文中找出每个词的命中位置（相对正文的绝对偏移）。

    返回 ``[{"term": str, "start": int, "end": int}, ...]``，
    按出现位置排序；同一词的多次出现都记录。

    **大小写不敏感**：FTS5（trigram/unicode61）与 SQLite 的 LIKE 都不敏感，
    而 Python 的 str.find 敏感——若不统一，会出现「检索命中了这条，但解释
    说命中词为空、相关度 0.00」的自相矛盾（实测查 OCR 命中正文 ocr 即如此）。
    """
    hits: list[dict] = []
    text = body or ""
    for term in terms:
        if not term:
            continue
        try:
            pattern = re.compile(re.escape(term), re.IGNORECASE)
        except re.error:
            continue
        for m in pattern.finditer(text):
            hits.append({"term": term, "start": m.start(), "end": m.end()})
    hits.sort(key=lambda h: (h["start"], h["end"]))
    return hits


def _merge_hits(hits: list[dict]) -> list[dict]:
    """合并重叠命中区间（避免高亮嵌套）。

    保留**首个**词的 term（不拼接）——拼接会造出「学学术」这种不存在的词，
    导致 matched_terms 的精确比对匹配不到、解释变空。
    """
    merged: list[dict] = []
    for h in hits:
        if merged and h["start"] < merged[-1]["end"]:
            prev = merged[-1]
            if h["end"] > prev["end"]:
                prev["end"] = h["end"]
            continue
        merged.append(dict(h))
    return merged


def make_snippet(body: str, hits: list[dict]) -> tuple[str, list[dict], int]:
    """截取覆盖命中位置的片段，并给出**相对片段**的高亮坐标。

    片段从首个命中前 _LEAD 字开始，到**最后一个命中**后 _TAIL 字结束
    ——保证所有命中词都可见（只截首命中窗口会让后面的命中词"消失"，
    用户看到的解释不完整）。跨度超过 _MAX_SPAN 时退回首个命中窗口，
    落窗外的命中计入 third 返回值（如实告知"另有 N 处命中不在片段内"）。

    返回 ``(snippet, highlights, outside_count)``；无命中时返回块首片段与空高亮。
    """
    text = body or ""
    if not text:
        return "", [], 0
    if not hits:
        frag = text[:_LEAD + _TAIL]
        return (frag + "…" if len(text) > len(frag) else frag), [], 0
    first = hits[0]["start"]
    last = hits[-1]["end"]
    if (last - first) > _MAX_SPAN:
        lo = max(0, first - _LEAD)
        hi = min(len(text), first + _TAIL)
        outside = sum(1 for h in hits if h["start"] < lo or h["end"] > hi)
    else:
        lo = max(0, first - _LEAD)
        hi = min(len(text), last + _TAIL)
        outside = 0
    frag = text[lo:hi]
    prefix = "…" if lo > 0 else ""
    suffix = "…" if hi < len(text) else ""
    out = prefix + frag + suffix
    offset = len(prefix) - lo
    rel = []
    for h in hits:
        if h["end"] < lo or h["start"] > hi:
            continue
        rel.append({
            "term": h["term"],
            "start": max(0, h["start"] + offset),
            "end": min(len(out), h["end"] + offset),
        })
    return out, rel, outside


def explain(body: str, query: str, *, match_mode: str = "like",
            raw_score: float | None = None) -> dict:
    """给一条检索结果生成「为什么命中」的完整解释。

    返回 ``{score, match_mode, matched_terms, snippet, highlights, ...}``：
    - ``matched_terms``：实际命中的词（没命中的词不列）；
    - ``highlights``：命中位置（相对 ``snippet`` 的坐标，前端直接用）；
    - ``score``：0~1 的相关度 = 命中词占查询词的比例（**绝对稳定**，
      同一结果在不同查询批次里分数不变，便于对比与解释）。

    批内排序另用 ``raw_score``（trigram 路的 bm25，LIKE 路为空）——
    分数用于「解释」，原始分用于「排序」，两者职责分开。
    """
    terms = split_terms(query)
    hits = _merge_hits(find_hits(body, terms))
    matched = []
    for t in terms:
        if any(h["term"] == t for h in hits) and t not in matched:
            matched.append(t)
    snippet, rel, outside = make_snippet(body, hits)
    # 覆盖率：命中字符数占正文比例（短正文命中多字更有说服力）
    covered = sum(h["end"] - h["start"] for h in hits)
    coverage = (covered / len(body)) if body else 0.0
    # 相关度：命中词占查询词的比例（词级命中率，绝对稳定）
    score = (len(matched) / len(terms)) if terms else 0.0
    return {
        "match_mode": match_mode,
        "matched_terms": matched,
        "query_terms": terms,
        "highlights": rel,
        "snippet": snippet,
        "coverage": round(min(coverage, 1.0), 4),
        "hit_count": len(hits),
        "outside_hits": outside,
        "score": round(score, 4),
        "raw_score": raw_score,
    }


def normalize_scores(explanations: list[dict]) -> list[dict]:
    """补齐批内的**相对排序分** ``rank_score``（0~1，越大越相关）。

    主分数 ``score`` 是命中词占比（绝对稳定）；``rank_score`` 只用于批内
    排序参考——同一批里最相关的得 1.0。两者分开，避免「同一条结果换个
    查询批次分数就变」。
    """
    if not explanations:
        return explanations
    raws = []
    for e in explanations:
        r = e.get("raw_score")
        if r is None:
            # LIKE 路无 bm25：用「命中词数 + 覆盖率」合成可比值
            r = float(len(e.get("matched_terms") or [])) + float(
                e.get("coverage") or 0.0)
        raws.append(float(r))
    top = max(raws) if raws else 0.0
    bottom = min(raws) if raws else 0.0
    for e, r in zip(explanations, raws):
        e["raw_score"] = round(r, 6)
        if top == bottom:
            e["rank_score"] = 1.0
        elif raws and top < 0:
            # bm25 为负值（越负越相关）→ 取反后再归一
            span = bottom - top
            e["rank_score"] = round((r - top) / span, 4)
        else:
            span = (top - bottom) or 1.0
            e["rank_score"] = round((r - bottom) / span, 4)
    return explanations
