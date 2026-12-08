#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.0 · OCR 质量报告接入（泛化 + 置信度分级 + 双通道展示）守护测试。

设计裁决（架构师）：
- check_ocr_quality.py 泛化：书特定锚点/73页阈值不套用到所有文档；
- 质量报告走「任务日志 + md 头部 ocr: 注释」双通道，
  不落 sidecar、不改 derived 产物计数、不动 UI 组件。
- 全程「不阻断产物、诚实降级」：任何异常只写进质量字典，不改 ok。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs", "tools"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestOCRQuality(unittest.TestCase):

    def setUp(self):
        import check_ocr_quality as CQ
        import media.pdf_ocr as PO
        self.CQ, self.PO = CQ, PO

    # ---------- 泛化：不套书特定指标 ----------
    def test_01_generic_mode_no_book_anchors(self):
        """运行时模式（anchors=[]）不出现《软技能》专名，改用通用 CIP 线索。"""
        text = "普通文档正文，与任何特定书籍无关。\n" * 30
        r = self.CQ.check(text, expected_pages=0, anchors=[])
        self.assertIn("未指定锚点", r["⑤关键锚点"])
        self.assertNotIn("软技能", str(r))

    def test_02_unknown_pages_not_judged(self):
        """页数未知（0）时第 4 项不参与验收判定。"""
        r = self.CQ.check("正文内容" * 20, expected_pages=0, anchors=[])
        self.assertIn("未知", r["④页数覆盖"])
        self.assertNotIn("未通过", r["验收"])

    def test_03_english_doc_not_failed_by_cjk(self):
        """纯英文文档不因中文占比 0 被判失败。"""
        r = self.CQ.check("This is a pure English document.\n" * 10,
                          expected_pages=0, anchors=[])
        self.assertIn("不适用", r["③中文占比"])
        self.assertEqual(r["验收"], "通过")

    def test_04_cli_backward_compatible(self):
        """CLI 默认签名保持（73 页 + 原锚点），老调用不破。"""
        r = self.CQ.check("软技能 " * 100)
        self.assertIn("验收", r)
        self.assertIn("⑤关键锚点", r)
        import inspect
        sig = inspect.signature(self.CQ.check)
        self.assertEqual(sig.parameters["expected_pages"].default, 73)

    def test_05_garbage_still_detected(self):
        """通用指标（乱码/水印/碎片）仍然严格判定。"""
        text = "普通正文" * 30 + "\ufffd" + "\n"
        r = self.CQ.check(text, expected_pages=0, anchors=[])
        self.assertGreater(r["①控制字符/乱码"], 0)
        self.assertEqual(r["验收"], "未通过")

    # ---------- 置信度分级 ----------
    def test_06_confidence_levels(self):
        self.assertEqual(self.PO._confidence_level(0.91), "高")
        self.assertEqual(self.PO._confidence_level(0.70), "中")
        self.assertIn("低", self.PO._confidence_level(0.50))
        self.assertEqual(self.PO._confidence_level(None), "未知")

    # ---------- 动态加载（冻结态可用） ----------
    def test_07_dynamic_loader(self):
        """质量检查脚本动态加载成功（不依赖 hiddenimports）。"""
        self.assertTrue(self.PO._CHECKER.is_file(), "checker 未随包/源码就位")
        report = self.PO._quality_report("测试正文内容" * 20, {"pages_ocr": 0})
        self.assertTrue(report.get("可用"), "动态加载失败：%s" % report.get("原因"))
        self.assertIn("指标", report)
        self.assertIn("结论", report)

    def test_08_loader_missing_degrades(self):
        """checker 路径不存在时诚实降级，不抛异常。"""
        original = self.PO._CHECKER
        try:
            self.PO._CHECKER = Path("Z:/nonexistent/check_ocr_quality.py")
            r = self.PO._quality_report("正文", {})
            self.assertFalse(r.get("可用"))
            self.assertIn("原因", r)
        finally:
            self.PO._CHECKER = original

    # ---------- 双通道：日志 + md 注释 ----------
    def test_09_log_carries_quality(self):
        """_log_ocr_result 把置信度分级+质量结论写进任务日志。"""
        import app as AP
        class Job:
            logs = []
            def add(self, kind, msg, raw=""): self.logs.append(msg)
        job = Job()
        res = {"ok": True, "skipped": False, "path": "/tmp/a.md",
               "state": "成功（OCR）",
               "quality": {"confidence_level": "高",
                           "report": {"可用": True, "结论": "正常",
                                      "指标": {"验收": "通过"}}}}
        AP._log_ocr_result(job, "a.pdf", res)
        self.assertIn("置信度 高", job.logs[0])
        self.assertIn("质量正常", job.logs[0])

    def test_10_log_degrades_when_checker_unavailable(self):
        """质量检查不可用时日志如实说不可用，不假装通过。"""
        import app as AP
        class Job:
            logs = []
            def add(self, kind, msg, raw=""): self.logs.append(msg)
        job = Job()
        res = {"ok": True, "skipped": False, "path": "/tmp/a.md",
               "state": "成功（OCR）",
               "quality": {"report": {"可用": False, "原因": "脚本缺失"}}}
        AP._log_ocr_result(job, "a.pdf", res)
        self.assertIn("不可用", job.logs[0])
        self.assertNotIn("质量正常", job.logs[0])

    def test_11_no_sidecar_no_count_change(self):
        """架构红线：不落 sidecar、不污染 derived 计数、UI 组件零改动。"""
        src = (ROOT / "media" / "pdf_ocr.py").read_text(encoding="utf-8")
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        ui = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        fn = src[src.index("def ocr_pdf_to_md"):]
        self.assertNotIn("quality.json", fn, "不应落 sidecar 文件")
        self.assertNotIn("qualityByPath", app, "不应改 _list_artifacts 结构")
        self.assertNotIn("质量报告", ui, "UI 组件零改动（走日志自动渲染）")
        # md 头部注释承载质量摘要
        self.assertIn("confidence=%s", src)
        self.assertIn("quality=%s", src)

    def test_12_build_spec_carries_checker(self):
        """冻结态打包：checker 必须进 datas（动态加载要能找到）。"""
        spec = (ROOT / "build.spec").read_text(encoding="utf-8")
        self.assertIn("tools/check_ocr_quality.py", spec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
