#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精核 · 可调参数集中管理（v2.1.10 · 规划 §3.1 参数外置）。

此前这些参数**硬编码散落**在各模块：
- OCR 渲染倍率（原写死 2.0，2.1.8 改 1.5 时要改源码）
- OCR 低置信阈值 0.60（写在 worker 常量里）
- OCR 单文件超时 900s（写在 pdf_ocr 的 deadline 里）
- 音频/视频转写超时 900s（写在 audio_transcribe 常量里）
- 页级并行开关（2.1.7/2.1.8 的环境变量，各自为政）

本模块是**单一真源**：所有参数都可经 ``JINGHE_*`` 环境变量覆盖，
有默认值、有范围校验（越界回退默认），零第三方依赖、纯标准库。

设计取舍：优先环境变量而非设置页 UI——
* 不改 UI/i18n 契约（避免大范围测试断言连带）；
* 高级用户/运维可在不重装的情况下调参；
* 与项目已有的 JINGHE_KB_DIR / JINGHE_SHELL 风格一致。
"""
from __future__ import annotations

import os

__version__ = "0.1.0"

_DEFAULTS = {
    # OCR 渲染倍率（真机基准：1.5 比 2.0 快 22-25%，字符仅少 2.9%）
    "ocr_scale": 1.5,
    # OCR 低置信页阈值（低于此只提示不阻断）
    "ocr_low_conf": 0.60,
    # OCR 单文件超时（秒）——885s 实测曾只剩 15s 余量，可调高
    "ocr_timeout": 900.0,
    # 音频转写超时（秒）
    "transcribe_timeout": 900.0,
    # 视频处理超时（秒）——视频还要抽轨/导字幕，比音频长
    "video_timeout": 1800.0,
}
# 参数名 → 环境变量名
_ENV_NAMES = {
    "ocr_scale": "JINGHE_OCR_SCALE",
    "ocr_low_conf": "JINGHE_OCR_LOW_CONF",
    "ocr_timeout": "JINGHE_OCR_TIMEOUT",
    "transcribe_timeout": "JINGHE_TRANSCRIBE_TIMEOUT",
    "video_timeout": "JINGHE_VIDEO_TIMEOUT",
}
# 合法区间（越界回退默认）
_RANGES = {
    "ocr_scale": (1.0, 3.0),
    "ocr_low_conf": (0.0, 1.0),
    "ocr_timeout": (60.0, 7200.0),
    "transcribe_timeout": (60.0, 7200.0),
    "video_timeout": (60.0, 14400.0),
}


def get(name: str):
    """读取参数（环境变量覆盖 → 范围校验 → 默认值）。"""
    if name not in _DEFAULTS:
        raise KeyError("未知参数：%s" % name)
    default = _DEFAULTS[name]
    raw = os.environ.get(_ENV_NAMES[name], "").strip()
    if not raw:
        return default
    try:
        value = float(raw) if isinstance(default, float) else int(raw)
    except (TypeError, ValueError):
        return default
    lo, hi = _RANGES[name]
    if value < lo or value > hi:
        return default
    return value


def ocr_scale() -> float:
    return float(get("ocr_scale"))


def ocr_low_conf() -> float:
    return float(get("ocr_low_conf"))


def ocr_timeout() -> float:
    return float(get("ocr_timeout"))


def transcribe_timeout() -> float:
    return float(get("transcribe_timeout"))


def video_timeout() -> float:
    return float(get("video_timeout"))


def page_parallel_flag() -> str:
    """页级并行显式开关（'' = 未设置，按核数自动判定）。"""
    return os.environ.get("JINGHE_OCR_PAGE_PARALLEL", "").strip().lower()


def describe() -> dict:
    """导出当前全部参数（供诊断/日志，不暴露敏感信息）。"""
    out = {}
    for name in _DEFAULTS:
        out[name] = {"value": get(name), "env": _ENV_NAMES[name],
                     "default": _DEFAULTS[name]}
    out["page_parallel"] = {"value": page_parallel_flag(),
                            "env": "JINGHE_OCR_PAGE_PARALLEL", "default": ""}
    return out
