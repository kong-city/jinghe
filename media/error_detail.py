#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外部工具错误摘要（v2.1.9 · 纯标准库，只读）。

真机暴露的缺陷：whisper 因 torch 的 ``shm.dll`` 加载失败而退出码 1，
但 UI 显示的是：

    Traceback (most recent call last):
      File "<frozen runpy>", line 203, in _run_module_as_main
      ...（被截断到 200 字符）

**真正有用的那行** ``OSError: [WinError 126] ... shm.dll`` 在末尾，
恰恰被截掉了。用户看到一堆无用的调用栈开头，不知道问题在哪。

本模块提供 :func:`tail_detail`：优先取最后一行异常摘要，保证关键错误
可见；保留调用栈上下文但压缩到固定预算内。
"""
from __future__ import annotations

import re

__version__ = "0.1.0"

# 真正的异常行（Python traceback 的末行、Go/Node 的 Error: 行、ffmpeg 的 Error 行）
_EXCEPTION_LINE = re.compile(
    r"^\s*(?:[A-Za-z_][\w.]*(?:Error|Exception|Warning):|Error\s|"
    r"\[(?:ERROR|error)\]|FAILED|失败[:：])", re.I)

_MAX_CHARS = 300


def tail_detail(raw: str, *, limit: int = _MAX_CHARS) -> str:
    """从工具输出里提取**最有用**的错误摘要。

    优先级：① 最后一个异常行（含后续 1 行补充）；② 最后一行；
    ③ 尾部 N 字符。无论哪种都从**尾部**取——traceback 的关键信息总在末尾。
    """
    text = (raw or "").strip()
    if not text:
        return ""
    try:
        limit = max(40, int(limit))
    except (TypeError, ValueError):
        limit = _MAX_CHARS
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ""
    # 找最后一个异常行
    hit = -1
    for i in range(len(lines) - 1, -1, -1):
        if _EXCEPTION_LINE.match(lines[i]):
            hit = i
            break
    if hit >= 0:
        part = "\n".join(lines[hit:hit + 2])
    else:
        part = "\n".join(lines[-3:])
    if len(part) > limit:
        # 保尾不保头：关键位置信息常在行尾（路径、错误码）
        part = part[-limit:]
    return part.strip()


def with_exit_code(returncode, raw: str, *, limit: int = _MAX_CHARS,
                   prefix: str = "退出码") -> str:
    """组装 ``退出码 N；关键错误行`` 形式的用户可读文案。"""
    detail = tail_detail(raw, limit=limit)
    if not detail:
        return "%s %s；无错误输出" % (prefix, returncode)
    return "%s %s；%s" % (prefix, returncode, detail)
