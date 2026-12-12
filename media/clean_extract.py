#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.6 · PDF 提取文本清洗（水印 / 重复 / 乱码碎片 / 竖排拆字）。

用户裁决（2026-12-12）：
- 剔除 ① 水印+重复+乱码碎片 ② 页眉页脚/CIP版权页/ISBN 行 ③ 只留正文；
- **彻底删除，不要剔除清单**；
- 每次提取做原文/结果对比（见 /tmp/jinghe_ref_tools/compare_extract.py）。

设计原则（死磕质量但不能误删正文）：
1. **水印行**：整行就是 `www.epubit.com.cn`（含被拆成竖排单字符的
   `w/w/w/./e/p/u/b/i/t/...`）→ 整行删；
2. **控制字符乱码**：`\\x00-\\x1f` / Latin-1 补充区里孤立的射精字符
   （CID 映射失败的残渣）→ 删字符，但保留换行/制表；
3. **连续重复行**：同一行连续出现 ≥3 次 → 折叠为 1 次（版权声明的
   重复水印），但**不同位置的相同短行**（表格）不动——只在"连续"
   判定；
4. **竖排拆字重组失败的单字符行**：单字/双字行且不构成中文词，
   夹在水印之间 → 视为水印碎片删除；正文里的单字行（标题"软/"
   "技/"）要保留判别——用上下文（前后 3 行是否水印）判断。
5. **版权页/CIP**：识别到「版权声明 / CIP / 图书在版编目 / ISBN /
   定价 / 印张 / 字数 / 版次 / 责任编辑 / 出版发行」等页眉页脚区块，
   从该行到下一个正文标题之间的内容删除。

本模块只处理**文本**，不改 extract.py 的 run 合并（那已在内核去重修过）。
"""
from __future__ import annotations

import re
from pathlib import Path

# 出版社水印域名（ epiub / 异步社区 等）——按整行或连续片段匹配
_WATERMARK_TOKENS = (
    "www.epubit.com.cn", "epubit.com.cn", "epubit", "异步社区",
)
# 竖排水印被拆成单字符行时的字符序列（w w w . e p u b i t . c o m . c n）
_WM_CHARS = set("wepub it.comcn.")
# 版权页/CIP 区块起止标记（出现任一个即进入块，直到遇到正文特征行）
_FRONT_MATTER_START = re.compile(
    r"版权声明|图书在版编目|CIP|ISBN|出版发行|责任编辑|印张|字数|"
    r"版次|定价|开本|印数|印装质量|反盗版|侵权必究|三河市|北京市丰台区|"
    r"成寿寺路| Canyon|送您\d+元优惠码|优惠码")
# 正文特征行：书名/作者/序/第一章 等，遇到就退出 front-matter 块
_BODY_RESUME = re.compile(
    r"^#{1,3} |本书精彩内容|序一|序二|前言|目录|"
    r"第[一二三四五六七八九十\d]+章")


def _is_wm_fragment(line: str) -> bool:
    """判断一行是否为水印或水印碎片（竖排拆字）。"""
    s = line.strip()
    if not s:
        return False
    for tok in _WATERMARK_TOKENS:
        if tok in s:
            return True
    # `www.epubit.com.cnw` 之类尾部多字符
    if re.fullmatch(r"w{1,4}\.?e?p?u?b?i?t?\.?c?o?m?\.?c?n?w?", s):
        return True
    # 单字符且属于水印字符集 —— 只有它前后也像水印时才算（见上下文判断）
    return False


def _strip_control_noise(text: str) -> str:
    """去掉 CID 乱码残渣的控制字符，保留换行/制表。"""
    return "".join(
        ch for ch in text
        if ch in "\n\t" or (ord(ch) >= 32 and not (0x7f <= ord(ch) <= 0x9f))
    )


def _collapse_repeat_lines(lines: list[str], min_run: int = 3) -> list[str]:
    """连续 ≥min_run 次相同行 → 折叠为 1 次（不同位置不动）。"""
    out: list[str] = []
    i = 0
    while i < len(lines):
        j = i + 1
        while j < len(lines) and lines[j] == lines[i] and lines[i].strip():
            j += 1
        run = j - i
        out.append(lines[i] if run < min_run else lines[i])
        i = j
    return out


# 强 front-matter 标记（书末 CIP 块）：出版信息、书号、定价等
_FM_STRONG = re.compile(
    r"美术编辑|分类建议|出版社网址|Original English|Manning Publications|"
    r"ptpress\.com|315@|http://www\.|1/16|01-2015|59\.00|印张")
# 一个 front-matter 块最多向后吞多少行（防误伤正文）
_FM_BLOCK_MAX = 12


def _drop_watermark_fragments(lines: list[str]) -> list[str]:
    """删除水印行 + 夹在水印中的竖排单字符碎片。"""
    out: list[str] = []
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if _is_wm_fragment(lines[i]):
            i += 1
            continue
        # 单字符/双字符行：若前后 4 行内有水印特征，视为拆字碎片
        if 0 < len(s) <= 2 and s[0] in _WM_CHARS:
            near = lines[max(0, i - 4):i] + lines[i + 1:i + 5]
            if any(_is_wm_fragment(x) or x.strip() in _WM_CHARS for x in near):
                i += 1
                continue
        out.append(lines[i])
        i += 1
    return out


def _drop_cid_junk_lines(lines: list[str]) -> list[str]:
    """删除 CID 解码失败的残渣短行（孤立拉丁字母 / Latin1 乱码 / 封面艺术字）。

    实测样本：`c` `m` `p` `的.` `南b` `È/` `?}` `\xad¥` `3i·` `ö`
    以及封面竖排艺术字拆成的单字 `软` `技` `代` `码`。
    保留有意义的中文短词（软技能 / ［美］ / 著）与正文单字。
    """
    out: list[str] = []
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s:
            out.append(line); continue
        drop = False
        # 含控制字符或 Latin-1 补充区（除常见标点）
        if any(0 <= ord(ch) <= 31 or 0x7f <= ord(ch) <= 0x9f
               or 0xa0 <= ord(ch) <= 0xff for ch in s):
            drop = True
        # 孤立拉丁字母/短拉丁串（含数字夹杂），不是有效英文词
        elif len(s) <= 4 and re.fullmatch(
                r"[A-Za-z0-9\.\:\'\-\?\}\{\¥\·]+", s):
            drop = True
        # 封面/前 25 行内的单字中文艺术字（软/技/代/码）
        elif len(s) == 1 and idx <= 25 and re.fullmatch(r"[\u4e00-\u9fff]", s):
            drop = True
        if not drop:
            out.append(line)
    return out


def _drop_front_matter(lines: list[str]) -> list[str]:
    """剔除版权页/CIP 区块（彻底删，不留清单）。

    v2.2.7 重写：此前只用 ``strong`` 正则（美术编辑/出版社网址/定价…），
    **漏掉了「送您N元优惠码」「图书在版编目（CIP）数据」这类标记**——
    实测清洗后仍残留 3 处优惠码、1 处在版编目。

    新规则（**标记行 + 其后的连续块**，遇空行或正文标志即停）：
    1. 行命中任一 front-matter 标记 → 删该行；
    2. 继续向后删**连续的非空行**（最多 ``_FM_BLOCK_MAX`` 行），
       遇到空行、正文标志、或另一个标记行时收手——这样既清掉
       「送您5元优惠码」这种夹在正文里的碎片，又不会一路吞掉正文。
    """
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if _FRONT_MATTER_START.search(line) or _FM_STRONG.search(line):
            i += 1
            deleted = 0
            while i < n and deleted < _FM_BLOCK_MAX:
                t = lines[i]
                if not t.strip():
                    break                      # 空行 = 块结束
                if _BODY_RESUME.search(t):
                    break                      # 正文标志 = 块结束
                i += 1
                deleted += 1
            continue
        out.append(line)
        i += 1
    return out


def _reflow(lines: list[str]) -> list[str]:
    """排版：保留视觉行边界，只做轻量合并。

    **教训（v2.2.6 实测）**：PDF 提取出来的每行本来就是页面上的一行
    （含竖排/多栏混排），无脑把连续非空行拼接会把「软技能 / 译者简介 /
    作者简介 / 软 / 代码之外的生存指南」粘成一句鬼话，反而不可读。
    正确做法：**一行就是一行**，只去掉相邻空行、行首行尾空白，
    并在明显断点（标题/标点结尾）后补一个空行做段落感。
    """
    res: list[str] = []
    for raw in lines:
        s = raw.strip()
        if not s:
            if res and res[-1] != "":
                res.append("")
            continue
        res.append(s)
    # 标题/强断点后补空行
    out: list[str] = []
    for line in res:
        out.append(line)
        if line.startswith("#") or line.endswith(("。", "！", "？", "；")):
            if out[-1] != "":
                out.append("")
    while out and out[-1] == "":
        out.pop()
    return out


def clean_extracted_text(text: str, *, keep_structure: bool = True) -> str:
    """对提取产物做完整清洗 + 排版。返回干净正文。"""
    text = _strip_control_noise(text)
    lines = text.split("\n")
    lines = _collapse_repeat_lines(lines)
    lines = _drop_watermark_fragments(lines)
    lines = _drop_cid_junk_lines(lines)
    lines = _drop_front_matter(lines)
    lines = [ln.rstrip() for ln in lines]
    if keep_structure:
        lines = _reflow(lines)
    # 尾部封底作者块：「著」/「［美］X 著 Y 译」——彻底删
    while lines:
        last = lines[-1].strip()
        if (not last or last == "著" or
                re.fullmatch(r"[［\[]美[］\]].{0,40}著.{0,40}译", last)):
            lines.pop()
        else:
            break
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines).strip() + "\n"


def clean_md_file(src: Path, dst: Path) -> None:
    """读 md → 清洗 → 写目标（保留头部 source/src/anchor 注释）。"""
    text = src.read_text(encoding="utf-8", errors="replace")
    lines = text.split("\n")
    header = [ln for ln in lines if ln.startswith("<!--")]
    body = "\n".join(ln for ln in lines if not ln.startswith("<!--"))
    cleaned = clean_extracted_text(body)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(header) + "\n\n" + cleaned, encoding="utf-8")


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("用法: clean_extract.py <src.md> <dst.md>")
        sys.exit(2)
    clean_md_file(Path(sys.argv[1]), Path(sys.argv[2]))
    print("已清洗 →", sys.argv[2])
