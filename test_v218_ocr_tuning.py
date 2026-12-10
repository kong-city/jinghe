#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.8 · OCR 真机基准修正 + 进度反馈 守护测试。

2.1.7 发布后拿到真实 OCR 环境（%LOCALAPPDATA%/Jinghe/components/venv
里有 rapidocr/pymupdf/onnxruntime），**真机基准推翻了 2.1.7 的并行策略**：

    4 逻辑核 / 8GB：6 页串行 62.18s；2 进程 83.93s(+35%)；3 进程 89.19s(+43%)

根因：rapidocr 的 OrtInferSession 未设 intra_op_num_threads，ONNX Runtime
默认吃满所有核——串行已是满核最优，叠进程只会反复加载模型 + CPU 争抢。

本轮修正：
1. 页级并行加 CPU 核数门槛（<8 核关闭；可用环境变量覆盖）；
2. 渲染倍率 2.0 → 1.5（真机快 22-25%，识别字符仅少 2.9%）；
3. 修 threading.local 不跨线程的 bug（多文件场景页级并发静默退化为 1）；
4. worker 并行模式逐页写进度（PID 唯一 tmp + 单调保护）；
5. 主进程 subprocess.run → Popen + 轮询（进度实时上报，stdout 落临时文件防死锁）；
6. 前端 ocr_progress 事件只更新状态文案，不碰阶段 1 进度条。
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs", "tools"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestCpuGate(unittest.TestCase):
    """CPU 门槛（避免负优化）。"""

    def setUp(self):
        import ocr_schedule as S
        self.s = S

    def test_01_low_core_disables_page_parallel(self):
        """4 核机器必须关闭页级并行——真机测出 +35~43% 负优化。"""
        for key in list(os.environ):
            if key.startswith("JINGHE_OCR_PAGE_PARALLEL"):
                del os.environ[key]
        self.assertFalse(self.s.page_parallel_allowed(4))
        r = self.s.plan_parallel(file_count=1, page_count=345, cpu_count=4)
        self.assertEqual(r["page_workers"], 1)
        self.assertIn("负优化", r["reason"])

    def test_02_high_core_allows(self):
        """8 核及以上允许页级并行。"""
        for key in list(os.environ):
            if key.startswith("JINGHE_OCR_PAGE_PARALLEL"):
                del os.environ[key]
        if "JINGHE_OCR_PAGE_PARALLEL" in os.environ:
            del os.environ["JINGHE_OCR_PAGE_PARALLEL"]
        self.assertTrue(self.s.page_parallel_allowed(16))

    def test_03_env_override(self):
        """环境变量可强制覆盖（高级用户）。"""
        old = os.environ.get("JINGHE_OCR_PAGE_PARALLEL")
        try:
            os.environ["JINGHE_OCR_PAGE_PARALLEL"] = "1"
            self.assertTrue(self.s.page_parallel_allowed(4))
            os.environ["JINGHE_OCR_PAGE_PARALLEL"] = "0"
            self.assertFalse(self.s.page_parallel_allowed(32))
        finally:
            if old is None:
                os.environ.pop("JINGHE_OCR_PAGE_PARALLEL", None)
                os.environ.pop("JINGHE_OCR_PAGE_PARALLEL", None)
            else:
                os.environ["JINGHE_OCR_PAGE_PARALLEL"] = old

    def test_04_budget_preserved(self):
        """门槛不改变总进程数受预算约束。"""
        for cpu in (2, 4, 8, 16):
            for files in (1, 2, 5):
                r = self.s.plan_parallel(file_count=files, page_count=100,
                                         cpu_count=cpu)
                self.assertLessEqual(r["total_procs"], r["budget"])


class TestRenderScale(unittest.TestCase):

    def test_05_default_scale_is_15(self):
        """默认倍率 1.5（真机快 22-25%），不再用 2.0。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "worker_scale_mod", ROOT / "tools" / "ocr_worker.py")
        w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(w)
        old = os.environ.pop("JINGHE_OCR_SCALE", None)
        try:
            self.assertEqual(w._render_matrix(), 1.5)
        finally:
            if old is not None:
                os.environ["JINGHE_OCR_SCALE"] = old

    def test_06_scale_env_override(self):
        """JINGHE_OCR_SCALE 可覆盖，且越界值回退 1.5。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "worker_scale_mod2", ROOT / "tools" / "ocr_worker.py")
        w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(w)
        old = os.environ.get("JINGHE_OCR_SCALE")
        try:
            os.environ["JINGHE_OCR_SCALE"] = "2.2"
            self.assertEqual(w._render_matrix(), 2.2)
            os.environ["JINGHE_OCR_SCALE"] = "99"
            self.assertEqual(w._render_matrix(), 1.5)
        finally:
            if old is None:
                os.environ.pop("JINGHE_OCR_SCALE", None)
            else:
                os.environ["JINGHE_OCR_SCALE"] = old

    def test_07_no_hardcoded_2x(self):
        """不得再有写死的 Matrix(2, 2)。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertNotIn("Matrix(2, 2)", src)
        self.assertEqual(src.count("matrix=_new_matrix()"), 2)


class TestThreadSafety(unittest.TestCase):

    def test_08_jobs_visible_across_threads(self):
        """修 threading.local 跨线程失效——多文件并行场景页级并发曾退化为 1。"""
        import concurrent.futures as cf
        import app as A
        old = A._OCR_JOBS.jobs
        try:
            A._OCR_JOBS.jobs = 3
            with cf.ThreadPoolExecutor(max_workers=2) as ex:
                vals = list(ex.map(lambda _: A._OCR_JOBS.jobs, range(4)))
            self.assertEqual(vals, [3, 3, 3, 3])
        finally:
            A._OCR_JOBS.jobs = old


class TestProgress(unittest.TestCase):

    def test_09_worker_writes_progress_per_page(self):
        """并行块内每页都写进度（此前只在结束时写一次）。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertIn("_write_progress(progress_path, i + 1, page_total)", src)
        self.assertEqual(src.count("_write_progress(progress_path, i + 1, page_total)"), 2)

    def test_10_progress_tmp_uses_pid(self):
        """PID 唯一临时名，避免多进程互踩。"""
        src = (ROOT / "tools" / "ocr_worker.py").read_text(encoding="utf-8")
        self.assertIn('.tmp.%d" % __import__("os").getpid()', src)

    def test_11_progress_monotonic(self):
        """单调保护：慢进程不能把进度拉回去。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "worker_prog_mod", ROOT / "tools" / "ocr_worker.py")
        w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(w)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.progress.json"
            w._write_progress(p, 5, 10)
            w._write_progress(p, 3, 10)   # 倒退，应被拒
            import json
            self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["page"], 5)

    def test_12_popen_replaces_run(self):
        """主进程 Popen + 轮询（进度实时可读）。"""
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        self.assertIn("subprocess.Popen(", src)
        self.assertNotIn("r = subprocess.run(\n            cmd", src)
        self.assertIn("on_progress", src)
        self.assertIn("progress_path.read_text", src)

    def test_13_stdout_to_file(self):
        """stdout 落临时文件而非 PIPE（防缓冲区满死锁）。"""
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        self.assertIn("with log_path.open(\"wb\") as log_fh:", src)
        self.assertIn("stdout=log_fh", src)

    def test_14_ocr_progress_event_type(self):
        """新事件类型 ocr_progress（不破 progress 断言）。"""
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('job.add("ocr_progress"', src)
        js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertIn('ev.type === "ocr_progress"', js)
        # 不得把 total/current 塞进事件（会覆盖阶段 1 的 lastTotal）
        self.assertNotIn('"ocr_progress", "OCR %s：第 %d/%d 页" % (name, page, total),\n                total=', src)


class TestContract(unittest.TestCase):

    def test_15_frozen_untouched(self):
        for rel in ("extract.py", "SPEC.md"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("JINGHE_OCR_SCALE", src)
            self.assertNotIn("page_parallel_allowed", src)

    def test_16_keeps_raw_signature(self):
        """_ocr_pdf_raw 仍是 2 参可调。"""
        import inspect
        import pdf_ocr
        sig = inspect.signature(pdf_ocr._ocr_pdf_raw)
        self.assertEqual(len(sig.parameters), 2)

    def test_17_no_forbidden_words(self):
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        self.assertNotIn("tesseract", src)
        self.assertNotIn("pdftoppm", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
