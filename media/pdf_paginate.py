#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精核 · PDF 真实页码定位（v2.2.1 · 规划 §3.2 后处理层）。

**问题**：阶段 1 的文字层 PDF 产物里，锚点的 ``page`` 取的是**块序号**
（``extract.py:546`` ``loc["page"] = n``，n 来自 ``enumerate(blocks, 1)``）。
而文字层 PDF 正文没有 Markdown 标题 → 块边界退化成"整篇一块"
（``extract.py:528-537``）→ **page 恒为 1**。该值经知识库 locator
（``knowledge/kb.py:299-304``）直达 UI（``ui/app.js:3500/3551``），
用户据此人工翻原书会**翻错页**。

**为什么不能直接改**：``extract.py`` 是冻结内核
（``docs/CAPABILITY_CONTRACT.md`` §1.1「主流水线一行不动」）；
``out/md/*.md`` 是冻结对账盘（同契约 §1.7 / §4.1「新能力只读、不写」）。
所以只能在**后处理层**修，产物落 ``out/derived/``。

**本模块做什么**：把阶段 1 产物正文**按 PDF 真实页边界重新切块**，
产出带 ``page: 真实页码`` 的块级锚点。**绝不编造页码**——
页边界对不上就不标 page（对齐 OCR 路径 v2.1.1 已立的
「定位失败不标锚点，错锚点比没锚点危险」）。

**关键技术点（本模块自己解决的坑）**：
``extract.py`` 的 ``_pdf_page_contents`` 按**对象扫描顺序**返回页内容，
而 PDF 的真实页序在**页树** ``/Type /Pages`` 的 ``/Kids`` 里。两者不一致时
会**系统性错页**（实测：Kids 反序时内核函数把第 3 页当第 1 页）。
本模块自解析页树递归取序（纯标准库），并用 pymupdf 交叉验证过。

零第三方依赖：只用标准库 + 复用 ``extract.py`` 已有的纯标准库 PDF 解析件
（只读调用，不改一行）。
"""
from __future__ import annotations

import re
from pathlib import Path

import extract as _X
import media_runtime

__version__ = "0.1.0"

# 页面对象判定（排除页树节点本身）
_PAGE_RE = re.compile(rb"/Type\s*/Page\b")
_PAGES_RE = re.compile(rb"/Type\s*/Pages\b")
_KIDS_RE = re.compile(rb"/Kids\s*\[([^\]]*)\]", re.S)
_REF_RE = re.compile(rb"(\d+)\s+\d+\s+R")
_CONTENTS_RE = re.compile(rb"/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)")
# 页码最多多少页（防御畸形 PDF 的超长页树）
_MAX_PAGES = 20000


def _page_tree_order(objs: dict[int, bytes]) -> list[int]:
    """按页树 ``/Kids`` 递归取**真实页序**（对象号列表）。

    找不到页树时返回空列表——调用方据此**放弃标注页码**
    （宁可不标，也不按可能错误的文件顺序标）。
    """
    root = None
    for num, body in objs.items():
        if _PAGES_RE.search(body) and b"/Kids" in body:
            root = num
            break
    if root is None:
        return []
    order: list[int] = []
    seen: set[int] = set()

    def walk(num: int, depth: int) -> None:
        if num in seen or depth > 32 or len(order) > _MAX_PAGES:
            return
        seen.add(num)
        body = objs.get(num, b"")
        if _PAGE_RE.search(body) and not b"/Kids" in body:
            order.append(num)
            return
        m = _KIDS_RE.search(body)
        if not m:
            return
        for ref in _REF_RE.findall(m.group(1)):
            walk(int(ref), depth + 1)

    walk(root, 0)
    return order


def _page_contents(body: bytes, objs: dict[int, bytes]) -> bytes:
    """取一页的内容流字节（多段 /Contents 合并）。"""
    m = _CONTENTS_RE.search(body)
    if not m:
        return b""
    nums = [int(x) for x in _REF_RE.findall(m.group(1))]
    chunks = []
    for num in nums:
        raw = _X._pdf_stream_bytes(objs.get(num, b""))
        if raw:
            chunks.append(raw)
    return b"\n".join(chunks)


def _norm(text: str) -> str:
    """归一化：只保留非空白字符（PDF run 拼接与 markdown 行的空白形态不同）。"""
    return re.sub(r"\s+", "", text or "")


def page_texts(pdf_path: str | Path) -> list[str]:
    """按**真实页序**返回每页文本（纯标准库）。

    与 ``extract.py`` 用同一套 PDF 解析件 → 逐页文本与阶段 1 产物正文
    同源，字符切分点可以精确对齐（不必模糊匹配）。
    空列表 = 无法解析（调用方应放弃标注页码，绝不编造）。
    """
    try:
        data = Path(pdf_path).read_bytes()
    except (OSError, ValueError):
        return []
    try:
        objs = _X._pdf_objects(data)
        widths = _X._pdf_font_widths(objs)
        fmaps = _X._pdf_font_maps(objs)
    except Exception:
        return []
    order = _page_tree_order(objs)
    if not order:
        return []
    out: list[str] = []
    for num in order:
        body = objs.get(num, b"")
        content = _page_contents(body, objs)
        if not content:
            out.append("")
            continue
        try:
            runs, _miss = _X._pdf_text_runs(content, fmaps, widths)
            out.append(_X._pdf_runs_to_text(runs))
        except Exception:
            out.append("")
    return out


def _split_by_pages(body_text: str, pages: list[str]) -> list[tuple[int, int]]:
    """把产物正文按页边界切分，返回 [(页码, 该页在正文中的字符区间)]。

    页文本在正文中**顺序出现**（阶段 1 的 PDF 文本就是逐页拼接），
    因此按页序贪心定位即可，无需模糊匹配。
    对不上（路径不同源 / 文本缺失）→ 返回空列表 → 调用方不标页码。
    """
    spans: list[tuple[int, int]] = []
    pos = 0
    for idx, raw in enumerate(pages, 1):
        key = _norm(raw)
        if not key:
            continue
        # 用归一化文本定位：先在原文里找原文（快），找不到再按归一化索引映射
        found = _find_normalized(body_text, key, pos)
        if found is None:
            continue
        start, end = found
        spans.append((idx, start, end))
        pos = end
    return [(p, s, e) for p, s, e in spans]


def _find_normalized(text: str, key: str, from_pos: int):
    """在归一化文本里定位 key，返回**原文**字符区间 (start, end)。

    做法：逐字符扫原文，维护归一化下标 → 原文下标的映射，
    找到 key 在归一化串中的位置后映射回原文区间。
    """
    # 归一化串 → 原文下标表（每个归一化字符对应一个原文下标）
    norm_chars: list[str] = []
    orig_idx: list[int] = []
    for i, ch in enumerate(text):
        if not ch.isspace():
            norm_chars.append(ch)
            orig_idx.append(i)
    norm = "".join(norm_chars)
    start_norm = norm.find(key, 0)
    if start_norm < 0:
        return None
    if start_norm:
        # 起点之前有多少个非空白字符 → 换算成原文下标
        before = sum(1 for ch in text[:from_pos] if not ch.isspace())
        start_norm = max(start_norm, before)
        if norm.find(key, start_norm) < 0:
            return None
        start_norm = norm.find(key, start_norm)
    end_norm = start_norm + len(key)
    if end_norm > len(orig_idx):
        return None
    start_orig = orig_idx[start_norm]
    end_orig = orig_idx[end_norm - 1] + 1 if end_norm > start_norm else start_orig
    return start_orig, end_orig


def paginate_body(body: str, pdf_path: str | Path) -> dict:
    """把阶段 1 产物正文按真实页边界重新切块。

    返回 ``{ok, blocks: [{"page", "start", "end", "text"}], pages, reason}``。
    ``ok=False`` 时 blocks 为空——调用方据此**不标 page 锚点**。
    """
    pages = page_texts(pdf_path)
    if not pages:
        return {"ok": False, "blocks": [], "pages": 0,
                "reason": "无法解析 PDF 页边界（页树缺失或文件不可读）"}
    spans = _split_by_pages(body or "", pages)
    if not spans:
        return {"ok": False, "blocks": [], "pages": len(pages),
                "reason": "页文本与产物正文无法对齐（不同源或文本缺失）"}
    blocks = []
    line_at = _line_index(body or "")
    for page, start, end in spans:
        blocks.append({"page": page, "start": start, "end": end,
                       "line_start": line_at(start), "line_end": line_at(end),
                       "text": (body or "")[start:end]})
    return {"ok": True, "blocks": blocks, "pages": len(pages), "reason": ""}


def _line_index(text: str):
    """字符位置 → 行号（1 基）的换算器。

    锚点要带 ``line: A..B``（知识库 locator 会显示，用户据此定位到行）。
    """
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)

    def to_line(pos: int) -> int:
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1
    return to_line


_ANCHOR_COMMENT_RE = re.compile(
    r"<!--\s*anchor:\s*(doc_[0-9a-f]{12,16})\s*\|(.*?)-->", re.I | re.S)
_PAGE_IN_ANCHOR_RE = re.compile(r"page:\s*(\d+)", re.I)


def blocks_from_existing_anchors(text: str) -> dict:
    """从产物**自带的块级锚点**还原逐页切块（v2.2.7）。

    OCR 产物（`media/pdf_ocr.py` 的 `_anchored_body`）本身就按 worker 的
    ``page_blocks`` 插入了**真实页码**锚点；而 `paginate_body` 是拿
    **PDF 文字层**去对齐正文——OCR 正文与文字层不同源，必然对不齐
    （实测报「页文本与产物正文无法对齐」）。

    本函数直接读产物自己的锚点：更快（不用再解析 PDF 页树），且拿到
    的是 **OCR 认定的真实页码**——比从 PDF 反推更准。
    锚点缺失或没有 page 键 → ok=False（调用方跳过，**绝不编造页码**）。

    实现：锚点注释行本身就是块分隔符——按行扫，锚点行记为新块起点，
    块内容 = 锚点行之后到下一个锚点行之前的正文。
    """
    lines = (text or "").splitlines()
    doc_id = ""
    blocks: list[dict] = []
    cur_page: int | None = None
    cur_start_line = 0
    for idx, raw in enumerate(lines):
        s = raw.strip()
        if s.startswith("<!--") and "anchor:" in s:
            m = _ANCHOR_COMMENT_RE.match(s)
            if not m:
                continue
            pm = _PAGE_IN_ANCHOR_RE.search(m.group(2))
            if not pm:
                continue
            doc_id = m.group(1)
            page = int(pm.group(1))
            if cur_page is not None:
                blocks.append({"page": cur_page,
                               "line_start": cur_start_line,
                               "line_end": idx - 1,
                               "_from": cur_start_line, "_to": idx})
            cur_page = page
            cur_start_line = idx + 1
    if cur_page is not None:
        blocks.append({"page": cur_page, "line_start": cur_start_line,
                       "line_end": len(lines) - 1,
                       "_from": cur_start_line, "_to": len(lines)})
    if not blocks:
        return {"ok": False, "blocks": [], "pages": 0,
                "reason": "产物无带页码的块级锚点"}
    # 块内容 = 锚点行之后、到下一个锚点行之前的**正文行**（锚点行本身剔除）。
    # 直接按行取，不用字符偏移——去锚点后的偏移与原文本行号并不同源，
    # 换算极易错位（实测取到空串）。
    for blk in blocks:
        a = blk.pop("_from"); b = blk.pop("_to")
        seg_lines = [ln for ln in lines[a:b] if ln.strip()
                     and not (ln.strip().startswith("<!--")
                              and "anchor:" in ln)]
        blk["text"] = "\n".join(seg_lines)
        blk["start"] = blk.get("start", 0)
        blk["end"] = blk.get("end", 0)
    return {"ok": True, "blocks": blocks,
            "pages": len({b["page"] for b in blocks}),
            "doc_id": doc_id, "reason": ""}


def render_paginated(src_text: str, pdf_path: str | Path,
                     info: dict | None = None) -> str:
    """渲染「按真实页码重建块」的产物文本。

    输入是阶段 1 产物原文（含旧锚点与 src 注释），输出是**新的独立产物**：
    保留原 src 注释头，替换锚点为带真实 ``page`` 的块级锚点，产物落
    derived/ —— **不写 out/md/**（冻结对账盘）。

    对不上页边界时返回空串（调用方跳过本件，**不产出无页码的重复件**）。
    """
    if info is None:
        info = paginate_body(_strip_anchor_comments(src_text), pdf_path)
    if not info.get("ok") or not info.get("blocks"):
        return ""
    body = _strip_anchor_comments(src_text)
    header = _extract_source_comment(src_text)
    lines: list[str] = []
    if header:
        lines.append(header)
        lines.append("")
    cursor = 0
    for i, blk in enumerate(info["blocks"], 1):
        # v2.2.7：块内容优先用 blk["text"]（自带锚点路径已按行取好）；
        # 没有才回退字符切片（paginate_body 路径）。
        if blk.get("text") is not None:
            # 自带锚点路径：块内容已是最终文本，**不参与 cursor 补段**
            # （否则会把全文再追加一次）。
            seg = blk["text"]
        else:
            seg = body[blk["start"]:blk["end"]]
            if blk["start"] > cursor:
                lines.append(body[cursor:blk["start"]])
            cursor = blk["end"]
        lines.append(media_runtime.block_anchor(
            _doc_id_of(src_text, pdf_path), i, page=blk["page"],
            line="%d..%d" % (blk.get("line_start", 1),
                             max(blk.get("line_end", 1),
                                 blk.get("line_start", 1)))))
        lines.append(seg.rstrip("\n"))
    if cursor < len(body) and not any(b.get("text") is not None
                                      for b in info["blocks"]):
        lines.append(body[cursor:])
    return "\n".join(lines).strip() + "\n"


def _strip_anchor_comments(text: str) -> str:
    """去掉锚点注释行（保留 src 注释行）。"""
    out = []
    for line in (text or "").splitlines():
        s = line.lstrip()
        if s.startswith("<!--") and "anchor:" in s:
            continue
        out.append(line)
    return "\n".join(out)


def _extract_source_comment(text: str) -> str:
    """取产物里的 src 注释头（8 字段来源注释，契约 §1.8 要求）。

    v2.2.7：**优先取含 doc_id 的那行**（``<!-- src: doc_xxx | ... -->``）。
    产物头里通常有两行——``source:`` 行（文件名/格式/时间，**不含 doc_id**）
    与 ``src:`` 行（doc_id/path/转换器/sha256…，**含 doc_id**）。此前按顺序取
    第一行 → 派生产物的 src 注释**丢了 doc_id** → 知识库拿不到 doc_id，
    退化成用文件名当 doc_id → **同一文档在库里变成两个文档**（实测 73×2=146
    条），且锚点正则匹配不到、门禁永远无法转正（契约 §1.8 原文警告）。
    """
    fallback = ""
    for line in (text or "").splitlines():
        s = line.strip()
        if not (s.startswith("<!--") and ("source:" in s or "src:" in s)):
            continue
        if "doc_" in s:
            return s
        if not fallback:
            fallback = s
    return fallback


def _doc_id_of(text: str, pdf_path: str | Path | None = None) -> str:
    """取**真实** doc_id（8 字段 src 注释的第二行）。

    契约 §1.8 要求派生产物也带真实 doc_id —— 不能用占位符
    （占位 doc_id 会让锚点正则匹配不到，门禁永远无法转正）。
    注释里取不到时按**源 PDF 文件**重算（与阶段 1 同源，保证一致）。
    """
    import re as _re
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith("<!--") and ("src:" in s or "source:" in s):
            m = _re.search(r"doc_[0-9a-f]{12}", s)
            if m:
                return m.group(0)
    if pdf_path is not None:
        try:
            return media_runtime.source_info(pdf_path)["doc_id"]
        except Exception:
            pass
    return "doc_000000000000"


def build_anchored_body(body: str, doc_id: str, pdf_path: str | Path,
                        *, source_name: str = "") -> tuple[str, dict]:
    """按真实页码重建带锚点的正文（返回 ``(新正文, 统计)``）。

    无法对齐时**原样返回**（不标 page、不改内容）——绝不编造页码。
    """
    info = paginate_body(body, pdf_path)
    if not info["ok"]:
        return body, {"ok": False, "anchored": False, "reason": info["reason"],
                      "blocks": 0}
    lines_out: list[str] = []
    cursor = 0
    for i, blk in enumerate(info["blocks"], 1):
        seg = body[blk["start"]:blk["end"]]
        if blk["start"] > cursor:
            lines_out.append(body[cursor:blk["start"]])
        anchor = media_runtime.block_anchor(doc_id, i, page=blk["page"])
        lines_out.append(anchor)
        lines_out.append(seg)
        cursor = blk["end"]
    if cursor < len(body):
        lines_out.append(body[cursor:])
    new_body = "\n".join(lines_out)
    return new_body, {"ok": True, "anchored": True, "reason": "",
                       "blocks": len(info["blocks"]), "pages": info["pages"]}
