#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCR 两级并发调度（v2.1.7 · 纯逻辑，只做算术不碰引擎）。

问题：OCR 的耗时 885 秒几乎全花在**文件内页级串行**上（worker 里
``for i in range(limit): engine(img_bytes)``）。要提速就得让页也并行。

但并发是**乘法关系**：
- 文件级并发（主进程 ThreadPoolExecutor，每路一个 worker 子进程）
- 页级并发（worker 内的进程池，每进程一份 OCR 模型）

若不加协调，4 个文件 × 每文件 4 个页进程 = 16 个进程，每个还要加载
200-400MB 的 OCR 模型 —— 内存与 CPU 都会打爆。

本模块只负责**在一份总预算内分配这两级**，不启动任何进程、不加载模型，
因此是纯函数、可单测（这正是本轮的关键：并行策略必须能离线验证）。

预算口径：``cpu_count - 1``（留一个核给主进程与主循环）。
"""
from __future__ import annotations

import os

__version__ = "0.1.0"

# 一个页进程至少要处理这么多页才划算（模型加载与进程启动有固定开销）
_MIN_PAGES_PER_PROC = 4
# 单进程默认不超过的页并发（留余量，避免与主进程抢核）
_MAX_PAGE_WORKERS = 4
# 文件级并发的上限（沿用 v1.x 的既有上限，防止模型内存爆炸）
_MAX_FILE_WORKERS = 4
# v2.1.8：页级并行的**最低 CPU 核数门槛**。
# 真机基准（4 逻辑核 / 8GB / rapidocr-onnxruntime 1.20.1）：
#   6 页串行 62.18s；2 进程 83.93s(+35%)；3 进程 89.19s(+43%)。
# 根因：ONNX Runtime 默认吃满所有核（rapidocr 的 OrtInferSession 未设
# intra_op_num_threads），串行时已是满核最优；再叠进程只会反复加载模型
# （每进程 ~1.7s）+ CPU 争抢。设 OMP_NUM_THREADS=1 后依然更慢。
# 结论：核数不足时页级并行是**负优化**，必须关闭；高核机器才启用。
_MIN_CORES_FOR_PAGE_PARALLEL = 8
# 每进程预算 700MB（模型 200-400MB + 运行时开销）
_MEM_PER_PROC_MB = 700
# 留给主进程与其它程序的安全余量（MB）
_MEM_RESERVE_MB = 900


def page_parallel_allowed(cpu_count: int | None = None) -> bool:
    """核数是否够支撑页级并行（低核机器串行更快——真机实测）。

    可用 ``JINGHE_OCR_PAGE_PARALLEL=1/0`` 显式覆盖（高级用户在核数多、
    内存足的环境自行决定）。未设置时按核数门槛判定。
    """
    # v2.1.12：开关取自 tuning 单一真源（此前旁路直读环境变量，
    # tuning.page_parallel_flag() 成了死代码——"单一真源"只做到 3/6）
    flag = ""
    try:
        import tuning
        flag = tuning.page_parallel_flag()
    except Exception:
        import os
        flag = os.environ.get("JINGHE_OCR_PAGE_PARALLEL", "").strip().lower()
    if flag in ("1", "true", "on", "yes"):
        return True
    if flag in ("0", "false", "off", "no"):
        return False
    if cpu_count is None:
        try:
            cpu_count = os.cpu_count() or 1
        except Exception:
            cpu_count = 1
    try:
        return int(cpu_count) >= _MIN_CORES_FOR_PAGE_PARALLEL
    except (TypeError, ValueError):
        return False
    """当前可用物理内存（MB）；探测失败返回 0（未知，不据此限流）。

    只用标准库：Windows 走 GlobalMemoryStatusEx，其余走 /proc/meminfo。
    """
    try:
        import ctypes

        class _MemStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        st = _MemStatus()
        st.dwLength = ctypes.sizeof(_MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return int(st.ullAvailPhys // (1024 * 1024))
    except Exception:
        pass
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return 0


def available_memory_mb() -> int:
    """当前可用物理内存（MB）；探测失败返回 0（未知，不据此限流）。

    只用标准库：Windows 走 GlobalMemoryStatusEx，其余走 /proc/meminfo。
    """
    try:
        import ctypes

        class _MemStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        st = _MemStatus()
        st.dwLength = ctypes.sizeof(_MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return int(st.ullAvailPhys // (1024 * 1024))
    except Exception:
        pass
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return 0


def memory_limited_workers(workers: int) -> int:
    """按可用内存压低页级并发数（模型每进程一份，内存是硬约束）。

    可用内存探测不到时**不限制**——宁可让并行自己降级，也不凭空限流。
    """
    try:
        n = max(1, int(workers))
    except (TypeError, ValueError):
        return 1
    avail = available_memory_mb()
    if avail <= 0:
        return n
    room = avail - _MEM_RESERVE_MB
    if room <= 0:
        return 1
    return max(1, min(n, room // _MEM_PER_PROC_MB))


def fit_memory(file_workers: int, page_workers: int) -> tuple[int, int]:
    """按内存预算收缩两级并发——**约束作用在总进程数上**。

    每个 OCR 子进程都要带一份 OCR 模型（200-400MB），所以内存占用是
    ``file_workers × page_workers × 每进程占用``。只限页级是不够的——
    2 文件 × 3 页进程 = 6 份模型，照样可能撑爆内存。
    收缩顺序：先降页级（对单文件收益更大），再降文件级。
    """
    f = max(1, int(file_workers or 1))
    p = max(1, int(page_workers or 1))
    avail = available_memory_mb()
    if avail <= 0:
        return f, p
    room = avail - _MEM_RESERVE_MB
    if room <= 0:
        return 1, 1
    max_procs = max(1, room // _MEM_PER_PROC_MB)
    while f * p > max_procs and p > 1:
        p -= 1
    while f * p > max_procs and f > 1:
        f -= 1
    return f, p


def total_budget(cpu_count: int | None = None) -> int:
    """可用并发预算：CPU 核数 - 1，至少 1。"""
    if cpu_count is None:
        try:
            cpu_count = os.cpu_count() or 1
        except Exception:
            cpu_count = 1
    try:
        cpu_count = int(cpu_count)
    except (TypeError, ValueError):
        cpu_count = 1
    return max(1, cpu_count - 1)


def plan_parallel(*, file_count: int, page_count: int = 0,
                  cpu_count: int | None = None) -> dict:
    """在总预算内分配「文件级 × 页级」两级并发。

    参数
    ----
    file_count : 待 OCR 的文件数
    page_count : 首个文件的页数（用于估算页级是否划算；0 = 未知）
    cpu_count  : CPU 核数（None = 自动探测）

    返回 ``{"file_workers", "page_workers", "total_procs", "budget", "reason"}``。
    """
    try:
        files = max(0, int(file_count))
    except (TypeError, ValueError):
        files = 0
    try:
        pages = max(0, int(page_count))
    except (TypeError, ValueError):
        pages = 0
    budget = total_budget(cpu_count)
    allow_page = page_parallel_allowed(cpu_count)

    if files <= 0:
        return {"file_workers": 0, "page_workers": 1, "total_procs": 0,
                "budget": budget, "reason": "无待处理文件"}

    # ① 单文件：全预算给页级（这是最大收益点——页级原本完全串行）
    if files == 1:
        p = budget if pages <= 0 else min(budget, pages)
        p = max(1, min(p, _MAX_PAGE_WORKERS))
        if not allow_page:
            return {"file_workers": 1, "page_workers": 1,
                    "total_procs": 1, "budget": budget,
                    "reason": "核数不足（<%d）或已禁用：页级并行在少核机器是负优化"
                              % _MIN_CORES_FOR_PAGE_PARALLEL}
        if pages > 0:
            p = max(1, min(p, (pages + _MIN_PAGES_PER_PROC - 1) // _MIN_PAGES_PER_PROC))
        p = memory_limited_workers(p)
        f2, p2 = fit_memory(1, p)
        return {"file_workers": f2, "page_workers": p2,
                "total_procs": f2 * p2, "budget": budget,
                "reason": "单文件：预算全部给页级并行"}

    # ② 文件数够多：保持文件级并行（每个文件都摊得开），页级退到 1
    #    ——此时并行度已打满预算，再加页级只会让模型内存翻倍
    if files >= budget:
        f = min(files, _MAX_FILE_WORKERS, budget)
        f, p = fit_memory(f, 1)
        return {"file_workers": f, "page_workers": p, "total_procs": f * p,
                "budget": budget,
                "reason": "文件数充足：文件级并行打满预算"}

    # ③ 中间态：优先文件级（多文件时每份都要付一次模型加载成本，
    #    文件级并行比页级更划算），剩余预算再给页级
    f = min(files, _MAX_FILE_WORKERS)
    p = max(1, budget // f) if allow_page else 1
    if pages > 0 and allow_page:
        p = max(1, min(p, (pages + _MIN_PAGES_PER_PROC - 1) // _MIN_PAGES_PER_PROC))
    p = max(1, min(p, _MAX_PAGE_WORKERS))
    # 内存是硬约束：每个页进程都要带一份 OCR 模型，约束作用在**总进程数**
    f, p = fit_memory(f, p)
    return {"file_workers": f, "page_workers": p, "total_procs": f * p,
            "budget": budget,
            "reason": "多文件：文件级优先，剩余预算给页级"}


def worker_jobs_arg(page_workers: int) -> list[str]:
    """页级并发数的命令行参数（传给 worker）。

    保持与既有 ``--max-pages`` 同样的 ``--key value`` 形态；
    page_workers <= 1 时不传（worker 默认串行，行为与旧版完全一致）。
    """
    try:
        n = int(page_workers)
    except (TypeError, ValueError):
        return []
    if n <= 1:
        return []
    return ["--jobs", str(n)]
