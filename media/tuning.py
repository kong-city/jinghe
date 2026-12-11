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
    """导出当前全部参数（供诊断/日志与设置页，不暴露敏感信息）。

    v2.2.5：附带合法区间（min/max）与步长建议，让设置页不必在前端硬编码
    范围——**后端是唯一真源**，前端只读这里的区间。
    """
    out = {}
    for name in _DEFAULTS:
        lo, hi = _RANGES[name]
        out[name] = {"value": get(name), "env": _ENV_NAMES[name],
                     "default": _DEFAULTS[name], "min": lo, "max": hi}
    out["page_parallel"] = {"value": page_parallel_flag(),
                            "env": "JINGHE_OCR_PAGE_PARALLEL", "default": "",
                            "min": "", "max": ""}
    return out


def normalize(name: str, value) -> float:
    """把外部输入收敛成合法值（越界/非法 → 默认值）。

    v2.2.5：设置页与后端共用这一套收敛规则，UI 显示的生效值与
    实际生效值因此永远一致。
    """
    if name not in _DEFAULTS:
        raise KeyError("未知参数：%s" % name)
    default = _DEFAULTS[name]
    try:
        val = float(value)
    except (TypeError, ValueError):
        return default
    lo, hi = _RANGES[name]
    if val < lo or val > hi:
        return default
    return val


def apply_overrides(values: dict, *, override_env: bool = True) -> dict:
    """把用户设置写进 os.environ（进程内立即生效），返回实际生效值。

    v2.2.5：让 GUI 能改参数（此前只能改 ``JINGHE_*`` 环境变量）。

    优先级规则（**环境变量优先于界面设置**）：
    - ``override_env=False``（启动时用）：只在环境变量**未设置**时应用界面值，
      这样用户在系统里显式设的 ``JINGHE_*`` 不会被界面设置悄悄盖掉；
    - ``override_env=True``（用户刚在界面点保存）：以界面值为准并写回
      环境变量——用户刚刚明确表达的就是这个意图。

    ``page_parallel`` 是三态开关（空 = 按核数自动判定），单独处理。
    """
    out: dict = {}
    if not isinstance(values, dict):
        return out
    for name in _DEFAULTS:
        if name not in values:
            continue
        val = normalize(name, values[name])
        env_name = _ENV_NAMES[name]
        if not override_env and os.environ.get(env_name, "").strip():
            # 环境变量已显式设置 → 保持它，界面值不覆盖
            out[name] = get(name)
            continue
        os.environ[env_name] = ("%g" % val)
        out[name] = get(name)
    if "page_parallel" in values:
        raw = str(values["page_parallel"]).strip().lower()
        flag = raw if raw in ("1", "true", "on", "yes", "0", "false", "off", "no") else ""
        env_name = "JINGHE_OCR_PAGE_PARALLEL"
        if override_env or not os.environ.get(env_name, "").strip():
            os.environ[env_name] = flag
        out["page_parallel"] = page_parallel_flag()
    return out


def reset_overrides() -> dict:
    """清除**本进程内**的参数覆盖，回到默认值。

    v2.2.5：「恢复默认」需要真正回到默认，而不只是把设置文件清空——
    参数是从环境变量读的，只清设置文件不会改变已生效的值。
    注意：只删本进程的 os.environ，**不动系统环境变量**
    （用户自己设的 JINGHE_* 下次启动仍然生效，仍优先于界面设置）。
    """
    for name in _DEFAULTS:
        os.environ.pop(_ENV_NAMES[name], None)
    os.environ.pop("JINGHE_OCR_PAGE_PARALLEL", None)
    return current_values()


def current_values() -> dict:
    """当前生效的全部参数值（供设置页回填）。"""
    out = {name: get(name) for name in _DEFAULTS}
    out["page_parallel"] = page_parallel_flag()
    return out
