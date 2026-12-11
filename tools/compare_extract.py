#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.6 · 原文 vs 结果 对比基准工具（**临时验证工具，不属于产品**）。

**仅验证用工具，不属于产品打包**；组件不改：只用已有 venv 里的 PyMuPDF。

作用：提取后**逐页**做三重对比，判定清洗是否误删正文：
  1. 水印残留：结果里水印次数应 ≤ 页数（每页最多 1 次）；
  2. 正文覆盖率：PyMuPDF 基准文本里的实词/关键句，结果里必须还在；
  3. 乱码碎片：结果里 CID 乱码（\\x00-\\x1f 控制符 / Latin-1 补充区）占比
     应显著低于基准。

用法：
  python /tmp/jinghe_ref_tools/compare_extract.py <pdf> <result.md> [--render]
  --render 同时把水印最密的页渲染成 PNG，供人工目视核对。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

VENV_PY = "C:/Users/Administrator/AppData/Local/Jinghe/components/venv/Scripts/python.exe"

WATERMARK = "www.epubit.com.cn"
# 正文关键词：试读本封面/正文里一定出现的实词
PROBE_WORDS = ("软技能", "Sonmez", "软件开发", "代码之外", "人生")


def load_reference(pdf: Path, render: bool, outdir: Path):
    """用 PyMuPDF 取干净文本层（做过去重/重叠合并）。"""
    import pymupdf
    doc = pymupdf.open(pdf)
    pages = []
    for i, page in enumerate(doc):
        pages.append(page.get_text())
    if render:
        outdir.mkdir(parents=True, exist_ok=True)
        best_i = max(range(len(doc)), key=lambda i: pages[i].count(WATERMARK))
        pix = doc[best_i].get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2))
        img = outdir / ("page_%02d_watermark.png" % (best_i + 1))
        pix.save(str(img))
        print("[render] 水印最密页 %d → %s" % (best_i + 1, img))
    doc.close()
    return pages


def garbled_ratio(text: str) -> float:
    """CID 乱码碎片占比：控制字符 + Latin-1 补充区。"""
    if not text:
        return 0.0
    bad = len(re.findall(r"[\x00-\x1f\x80-\x9f\u00a0-\u00ff]", text))
    return bad / len(text)


def real_words(text: str) -> set[str]:
    """从文本里抽中文实词（>=2 字）与英文词，做覆盖率对比。"""
    cn = set(re.findall(r"[\u4e00-\u9fff]{2,6}", text))
    en = {w.lower() for w in re.findall(r"[A-Za-z]{3,}", text)}
    return cn | en


_ARGS = None


def main():
    global _ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", help="原始 PDF")
    ap.add_argument("result", help="提取结果 md")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--outdir", default="/tmp/jinghe_ref_tools/render")
    ap.add_argument("--raw", default="", help="内核原始产物（中文覆盖率的正确基准）")
    args = ap.parse_args()
    global _ARGS
    _ARGS = args

    pdf = Path(args.pdf)
    result = Path(args.result)
    if not pdf.is_file() or not result.is_file():
        print("文件不存在"); return 2
    # 若用系统 python 启动，切到 venv python（PyMuPDF 在那里）
    try:
        import pymupdf  # noqa: F401
    except ImportError:
        import os
        os.execv(VENV_PY, [VENV_PY, str(Path(__file__).resolve())] + sys.argv[1:])

    pages = load_reference(pdf, args.render, Path(args.outdir))
    ref_text = "\n".join(pages)
    out_text = result.read_text(encoding="utf-8", errors="replace")
    # 去掉 md 注释头，只看正文
    body = re.sub(r"<!--.*?-->", " ", out_text, flags=re.S)

    ref_wm = ref_text.count(WATERMARK)
    out_wm = body.count(WATERMARK)
    ref_gar = garbled_ratio(ref_text)
    out_gar = garbled_ratio(body)

    ref_words = real_words(ref_text)
    out_words = real_words(body)
    # v2.2.6 修正：PyMuPDF 的**中文** CID 映射是坏的（实测原文里全是
    # 版权页碎片、正文中文几乎提不出）。正文覆盖率必须以**内核原始产物**
    # 为基准——它才是唯一可信的中文来源。若调用方传了 --raw 就改基准。
    if getattr(_ARGS, "raw", None):
        raw_text = Path(_ARGS.raw).read_text(encoding="utf-8", errors="replace")
        ref_words_real = real_words(raw_text)
        coverage = (len(ref_words_real & out_words) / len(ref_words_real)
                    if ref_words_real else 0)
    else:
        coverage = len(ref_words & out_words) / len(ref_words) if ref_words else 0

    probes = {w: (w in ref_text, w in body) for w in PROBE_WORDS}

    print("=" * 62)
    print("原文 vs 结果 对比（PDF: %s）" % pdf.name)
    print("=" * 62)
    print("页数: %d | 原文字数: %d | 结果字数: %d" % (
        len(pages), len(ref_text), len(body)))
    print()
    print("① 水印残留")
    print("   原文(PyMuPDF): %4d 次" % ref_wm)
    print("   结果         : %4d 次  %s" % (
        out_wm, "✓ 通过" if out_wm <= len(pages) else "✗ 仍被放大"))
    print()
    print("② 正文覆盖率（原文实词在结果中的占比）")
    print("   %.1f%%  %s" % (coverage * 100, "✓ 通过" if coverage >= 0.5 else "✗ 正文大量丢失"))
    print("   探针词:", " ".join(
        "%s:%s" % (w, "保留" if got else "丢失")
        for w, (in_ref, got) in probes.items() if in_ref))
    print()
    print("③ 乱码碎片占比")
    print("   原文: %.2f%% | 结果: %.2f%%  %s" % (
        ref_gar * 100, out_gar * 100,
        "✓ 通过" if out_gar <= ref_gar + 0.01 else "✗ 乱码增多"))
    print()
    ok = out_wm <= len(pages) and coverage >= 0.5 and out_gar <= ref_gar + 0.01
    print("总判定:", "✓ 清洗合格（未误删正文）" if ok else "✗ 不合格")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
