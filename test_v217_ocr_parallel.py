#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.7 · OCR 两级并发（文件级 × 页级）守护测试。

背景：40MB 扫描件 OCR 实测 885 秒，耗时几乎全在**文件内页级串行**
（worker 里 ``for i in range(limit): engine(img_bytes)``）。页与页之间
完全独立，是天然并行点。

本轮实现：
- media/ocr_schedule.py：两级并发的**预算分配**（纯逻辑，可离线验证）；
- tools/ocr_worker.py：worker 内页级**进程池**并行 + 自动退回串行；
- media/pdf_ocr.py：jobs 经线程局部透传（保持 _ocr_pdf_raw 的 2 参形态）；
- app.py：调度器决定文件级路数与页级进程数。

**最关键的守护**：并行不可用时必须自动退回串行——并行是加速手段，
不是必需条件，绝不能因为低配机器就让 OCR 整个坏掉。
"""
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs", "tools"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# --------------------------------------------------------------------------- #
# 假 OCR 引擎：本机没有装 rapidocr/pymupdf（可选外挂组件），
# 用假模块注入来验证**调度与归并逻辑**（不验证引擎本身）。
# --------------------------------------------------------------------------- #
class _FakePix:
    def __init__(self, n):
        self._n = n

    def tobytes(self, _fmt):
        return b"PNG%d" % self._n


class _FakePage:
    def __init__(self, n):
        self._n = n

    def get_pixmap(self, matrix=None, alpha=False):
        return _FakePix(self._n)


class _FakeDoc:
    def __init__(self, path):
        self.path = path
        self.page_count = 5

    def load_page(self, i):
        return _FakePage(i)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _install_fakes():
    """注入假 fitz / rapidocr_onnxruntime。"""
    fitz = types.ModuleType("fitz")
    fitz.open = lambda p, *a, **k: _FakeDoc(p)
    fitz.Matrix = lambda a, b: (a, b)
    rapid = types.ModuleType("rapidocr_onnxruntime")

    class RapidOCR:
        def __call__(self, img_bytes):
            # 假结果：[[box, "第N页文字", 0.9]]
            n = int(img_bytes[3:]) if img_bytes[3:].isdigit() else 0
            return ([[None, "第%d页文字" % n, 0.9]], None)

    rapid.RapidOCR = RapidOCR
    sys.modules["fitz"] = fitz
    sys.modules["rapidocr_onnxruntime"] = rapid
    return fitz, rapid


class TestSchedule(unittest.TestCase):
    """两级并发预算分配（纯逻辑）。"""

    def setUp(self):
        import ocr_schedule
        self.s = ocr_schedule

    def test_01_budget_is_cpu_minus_one(self):
        """预算 = CPU 核数 - 1（留一个核给主进程）。"""
        self.assertEqual(self.s.total_budget(8), 7)
        self.assertEqual(self.s.total_budget(2), 1)
        self.assertEqual(self.s.total_budget(1), 1)

    def test_02_single_file_gets_page_parallel(self):
        """单文件：预算全给页级（页级原本完全串行，这是最大收益点）。"""
        r = self.s.plan_parallel(file_count=1, page_count=345, cpu_count=8)
        self.assertEqual(r["file_workers"], 1)
        self.assertGreater(r["page_workers"], 1)

    def test_03_few_pages_no_parallel_waste(self):
        """页数很少时不铺进程（每进程都要付模型加载开销）。"""
        r = self.s.plan_parallel(file_count=1, page_count=2, cpu_count=8)
        self.assertEqual(r["page_workers"], 1)

    def test_04_many_files_file_level_first(self):
        """文件数充足时文件级打满预算，页级退到 1（不叠加模型内存）。"""
        r = self.s.plan_parallel(file_count=12, page_count=50, cpu_count=8)
        self.assertEqual(r["page_workers"], 1)
        self.assertGreaterEqual(r["file_workers"], 2)

    def test_05_total_procs_within_budget(self):
        """总进程数不得超过预算——两级是乘法关系，必须受约束。"""
        for files, pages in ((1, 345), (2, 200), (4, 100), (8, 20), (12, 5)):
            r = self.s.plan_parallel(file_count=files, page_count=pages,
                                     cpu_count=8)
            self.assertLessEqual(r["total_procs"], r["budget"],
                                 "文件%d 页%d 超预算：%r" % (files, pages, r))

    def test_06_no_files(self):
        """无文件时返回零。"""
        r = self.s.plan_parallel(file_count=0, page_count=0)
        self.assertEqual(r["total_procs"], 0)

    def test_07_jobs_arg(self):
        """--jobs 参数形态：>1 才传（不传=串行=旧行为）。"""
        self.assertEqual(self.s.worker_jobs_arg(1), [])
        self.assertEqual(self.s.worker_jobs_arg(4), ["--jobs", "4"])

    # ---------- 内存约束（每个 OCR 子进程都带一份模型）----------
    def test_08_memory_probe_never_crashes(self):
        """内存探测失败时返回 0（未知），不得抛异常。"""
        v = self.s.available_memory_mb()
        self.assertGreaterEqual(v, 0)

    def test_09_fit_memory_constrains_total_procs(self):
        """内存约束作用在**总进程数**上（不是只看页级）。

        2 文件 × 3 页进程 = 6 份模型，只限页级是限不住的。
        """
        import ocr_schedule
        original = ocr_schedule.available_memory_mb
        try:
            ocr_schedule.available_memory_mb = lambda: 1600  # 只够 1 个进程
            f, p = ocr_schedule.fit_memory(2, 3)
            self.assertLessEqual(f * p, 1, "总进程数未被内存约束")
            # 未知内存时不限制
            ocr_schedule.available_memory_mb = lambda: 0
            self.assertEqual(ocr_schedule.fit_memory(2, 3), (2, 3))
        finally:
            ocr_schedule.available_memory_mb = original

    def test_10_fit_memory_shrinks_page_first(self):
        """收缩顺序：先降页级（单文件收益更大），再降文件级。"""
        import ocr_schedule
        original = ocr_schedule.available_memory_mb
        try:
            ocr_schedule.available_memory_mb = lambda: 3100  # 够 3 进程
            f, p = ocr_schedule.fit_memory(2, 3)   # 原本 6
            self.assertEqual((f, p), (2, 1), "应先降页级")
            ocr_schedule.available_memory_mb = lambda: 1600  # 够 1 个
            f, p = ocr_schedule.fit_memory(3, 2)   # 原本 6
            self.assertEqual((f, p), (1, 1), "页级降到 1 后再降文件级")
        finally:
            ocr_schedule.available_memory_mb = original

    def test_11_plan_respects_memory(self):
        """plan_parallel 的总进程数不得超出内存预算。"""
        import ocr_schedule
        original = ocr_schedule.available_memory_mb
        try:
            ocr_schedule.available_memory_mb = lambda: 1600
            r = ocr_schedule.plan_parallel(file_count=4, page_count=200,
                                           cpu_count=16)
            self.assertLessEqual(r["total_procs"], 1)
        finally:
            ocr_schedule.available_memory_mb = original


class TestWorkerPages(unittest.TestCase):
    """worker 的页级并行与降级。"""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "ocr_worker_mod", ROOT / "tools" / "ocr_worker.py")
        self.w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.w)
        self._fakes = _install_fakes()

    def test_08_split_chunks_balanced(self):
        """页切成连续块且均分。"""
        g = self.w._split_chunks(list(range(10)), 3)
        self.assertEqual(len(g), 3)
        self.assertEqual([len(x) for x in g], [4, 3, 3])
        flat = [i for x in g for i in x]
        self.assertEqual(flat, list(range(10)), "页号不得丢失或重复")

    def test_09_merge_keeps_page_order(self):
        """归并必须按页号落位（并行返回顺序不保证）。"""
        results = {2: ("第二页", 0.9, 3, ""), 0: ("第一页", 0.8, 2, "")}
        chunks, stats, errors = self.w._merge_page_results(3, results)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[0], "第一页")
        self.assertEqual(chunks[1], "", "缺失页要占位")
        self.assertEqual(chunks[2], "第二页")
        self.assertEqual([s["page"] for s in stats], [1, 2, 3])

    def test_10_merge_placeholder_prevents_shift(self):
        """空页占位——否则后续按序号取页号会整体前移（既有页号错位 bug）。"""
        results = {0: ("第一页", 0.9, 1, ""), 2: ("第三页", 0.9, 1, "")}
        chunks, stats, _ = self.w._merge_page_results(3, results)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(stats[2]["page"], 3)

    def test_11_merge_records_page_error(self):
        """单页错误如实记录。"""
        results = {0: ("", 0.0, 0, "Boom: x")}
        chunks, stats, errors = self.w._merge_page_results(1, results)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["page"], 1)

    def test_12_serial_path_works(self):
        """串行路径（jobs=1）能跑通并按页序产出。"""
        chunks, stats, errors = self.w._ocr_pages("x.pdf", 3, 1)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[0], "第0页文字")
        self.assertEqual(chunks[2], "第2页文字")
        self.assertEqual([s["page"] for s in stats], [1, 2, 3])
        self.assertEqual(errors, [])

    def test_13_parallel_falls_back_to_serial(self):
        """并行不可用时**自动退回串行**且仍产出完整结果。

        本机没有真实 OCR 组件，spawn 出的子进程导入必然失败——
        正好用来验证降级链：结果不能为空、页序不能乱。
        """
        chunks, stats, errors = self.w._ocr_pages("x.pdf", 3, 2)
        self.assertEqual(len(chunks), 3, "降级后仍应产出全部页")
        self.assertEqual(chunks[0], "第0页文字")
        self.assertEqual(chunks[2], "第2页文字")

    def test_14_progress_sidecar_written(self):
        """页级进度旁车会被写入（供上层读进度）。"""
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "ocr.txt.progress.json"
            self.w._ocr_pages("x.pdf", 2, 1, prog)
            self.assertTrue(prog.is_file(), "进度旁车未写入")
            import json
            data = json.loads(prog.read_text(encoding="utf-8"))
            self.assertEqual(data["page"], 2)
            self.assertEqual(data["total"], 2)

    def test_15_worker_accepts_jobs_arg(self):
        """worker 支持 --jobs 参数（默认串行）。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertIn('"--jobs"', src)
        self.assertIn("_PROGRESS_SUFFIX", src)


class TestPdfOcrPlumbing(unittest.TestCase):

    def test_16_pdf_ocr_jobs_kwarg(self):
        """ocr_pdf_to_md 有 jobs 可选参数（默认 1=串行）。"""
        import inspect
        import pdf_ocr
        sig = inspect.signature(pdf_ocr.ocr_pdf_to_md)
        self.assertIn("jobs", sig.parameters)
        self.assertEqual(sig.parameters["jobs"].default, 1)
        # 既有 force 参数不能动
        self.assertIn("force", sig.parameters)
        self.assertEqual(sig.parameters["force"].default, False)

    def test_17_raw_signature_unchanged(self):
        """_ocr_pdf_raw 仍可 2 参调用（既有测试以 2 参 mock 覆盖它）。"""
        import inspect
        import pdf_ocr
        sig = inspect.signature(pdf_ocr._ocr_pdf_raw)
        params = [p for p in sig.parameters if p != "max_pages"]
        self.assertEqual(len(params), 1, "_ocr_pdf_raw 只应接受 pdf_path")

    def test_18_jobs_via_thread_local(self):
        """jobs 经线程局部透传（不污染 _ocr_pdf_raw 的调用形态）。"""
        import pdf_ocr
        self.assertEqual(pdf_ocr._current_jobs(), 1)
        pdf_ocr._JOBS.jobs = 3
        try:
            self.assertEqual(pdf_ocr._current_jobs(), 3)
        finally:
            pdf_ocr._JOBS.jobs = None

    def test_19_worker_cmd_includes_jobs(self):
        """worker 命令行带 --jobs（jobs>1 时）。"""
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        self.assertIn('cmd.extend(["--jobs", str(jobs)])', src)

    def test_20_app_uses_scheduler(self):
        """app.py 用调度器决定两级并发。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("ocr_schedule.plan_parallel", src)
        self.assertIn("_OCR_JOBS.jobs", src)


class TestContract(unittest.TestCase):

    def test_21_frozen_untouched(self):
        """冻结内核与规格契约零改动。"""
        for rel in ("extract.py", "SPEC.md"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("ocr_schedule", src)
            self.assertNotIn("--jobs", src)

    def test_22_no_forbidden_words_in_pdf_ocr(self):
        """pdf_ocr.py 不得出现被禁的词（既有断言）。"""
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        self.assertNotIn("pdftoppm", src)
        self.assertNotIn("tesseract", src)

    def test_23_worker_keeps_required_symbols(self):
        """worker 必须保留既有断言要求的符号。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        for token in ("page_blocks", '"page": idx + 1', 'b["start"] >= 0',
                      'b["start"] = -1', "ocr_worker.py"):
            self.assertIn(token, src)

    def test_24_new_module_packaged(self):
        """新模块必须进 hiddenimports。"""
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("'ocr_schedule'", spec)

    def test_25_no_new_api_endpoint(self):
        """不得新增 API 路径。"""
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("/api/ocr/", js)


if __name__ == "__main__":
    unittest.main(verbosity=2)
