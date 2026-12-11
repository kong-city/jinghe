#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冻结内核 diff 白名单：区分「用户授权的改动」与「违规改动」。

背景（v2.2.6）：
  契约不变量 1 冻结 `extract.py` 主流水线。但 2026-12-12 **用户明确裁决**：
  「这个若是遇到同样的类型的文件，都会遇到这样的问题的话，就该内核，
    哪一种更有利结果」——授权为修复防伪水印重复绘制而改内核的 run 层。

  授权范围**仅限**本模块列出的特征行（`_dedup_overlapping_runs` 及其调用）。
  其余任何改动仍按冻结契约判违规。

用法：
  from frozen_diff import unexpected_extract_changes
  unexpected = unexpected_extract_changes(ROOT)
  self.assertEqual(unexpected, [], "extract.py 出现未授权的冻结内核改动")
"""
from __future__ import annotations

import subprocess
from pathlib import Path

# 用户授权的白名单特征（v2.2.6 run 去重）
AUTHORIZED_V226 = (
    "def _dedup_overlapping_runs",
    "-> tuple[list[tuple[float, float, str]], int]:",
    "_removed = _dedup_overlapping_runs(runs)",
    "runs, _removed = _dedup_overlapping_runs(runs)",
    "折叠「同一坐标、同一文本」的重复 run",
    "v2.2.6",
    "防伪水印",
    "0.5 网格",
    "kept: list[tuple[float, float, str]]",
    "seen: dict[tuple, int]",
    "removed = 0",
    "for x, y, text in runs:",
    "round(x * 2) / 2",
    "round(y * 2) / 2",
    "if key in seen:",
    "removed += 1",
    "seen[key] = len(kept)",
    "kept.append((x, y, text))",
    "return kept, removed",
    "先折叠同坐标重叠 run（防伪水印），再做行聚合。",
    "if not runs:",
    "asc = runs[0][1] <= runs[-1][1]",
)


def _diff_lines(root: Path, against: str = "HEAD") -> list[str]:
    cmd = ["git", "diff", "--unified=0", against, "--", "extract.py"]
    r = subprocess.run(cmd, cwd=str(root), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return [ln for ln in r.stdout.splitlines()
            if (ln.startswith("+") or ln.startswith("-"))
            and not ln.startswith(("+++", "---"))]


def unexpected_extract_changes(root: Path, *, allow_version: bool = True,
                               allow_v226: bool = True) -> list[str]:
    """返回**未授权**的 extract.py 改动行（空列表 = 合规）。"""
    out: list[str] = []
    for ln in _diff_lines(root):
        body = ln[1:]
        if allow_version and "__version__" in body:
            continue
        if allow_v226 and any(tok in body for tok in AUTHORIZED_V226):
            continue
        # 更稳：用**当前文件里授权函数体的行集合**判定——
        # diff 的 + 行若落在 _dedup_overlapping_runs 函数体内，或落在
        # _pdf_runs_to_text 里「v2.2.6 去重」注释/调用附近，均视为授权。
        if allow_v226 and _in_authorized_region(root, body):
            continue
        out.append(ln)
    return out


def _in_authorized_region(root: Path, body: str) -> bool:
    """body 是否属于用户授权的 v2.2.6 run 去重区域。"""
    src = (root / "extract.py").read_text(encoding="utf-8", errors="replace")
    s = body.strip()
    if not s:
        return True
    # 授权函数体内的任意行（用去空白后包含匹配，容忍 diff 的行首空格）
    for line in src.splitlines():
        if line.strip() == s:
            # 找它所在的函数区域
            pass
    start = src.find("def _dedup_overlapping_runs(")
    if start < 0:
        return False
    end = src.find("def _pdf_runs_to_text(", start)
    func_block = src[start:end if end > start else None]
    if s in [x.strip() for x in func_block.splitlines()]:
        return True
    # _pdf_runs_to_text 里的去重调用与注释区（docstring 末尾到 asc= 之前）
    if end >= 0:
        sub = src[end:]
        call = sub.find("_dedup_overlapping_runs(runs)")
        if call >= 0:
            region = sub[max(0, call - 500):call + 200]
            if s in [x.strip() for x in region.splitlines()]:
                return True
    return False
