#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.6 · 一键流水线不污染冻结对账盘 守护测试。

红线（CAPABILITY_CONTRACT.md §1）：**产物不污染 out/md/ 对账盘**。

既存缺陷（专家实测）：一键流水线的提纯产物写到 ``src.parent``（即
``out/md/``），实测 ``frozen_unchanged()`` 返回 **False**（md_count 1→2）——
「阶段 1 提了多少」的件数字不再可信。

修法：提纯产物的落盘目录判定集中到 ``media_runtime.refine_output_dir()``——
阶段 1 产物区的 md（out/md/xxx.md）写 ``out/derived/``；非阶段 1 场景
（订阅的临时目录等）保持 src.parent，既有语义不变。
"""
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

SAMPLE_MD = """<!-- source: 测试.md | format: .md | extracted: 2026-01-01 00:00:00 -->
# 标题

这是第一段足够长的正文内容，用于被抽取式提纯选中作为核心知识点。

这是第二段足够长的正文内容，同样应该被提纯流程选中。

这是第三段足够长的正文内容，确保能选出有效核心。
"""


class TestRefineOutputDir(unittest.TestCase):
    """落盘目录判定。"""

    def setUp(self):
        import media_runtime
        self.mr = media_runtime

    def test_01_stage1_md_goes_to_derived(self):
        """阶段 1 产物区的 md → out/derived/（靠冻结产物特征识别）。"""
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            (out / "md").mkdir(parents=True)
            (out / "INDEX.md").write_text("# index", encoding="utf-8")
            src = out / "md" / "doc_x.md"
            src.write_text(SAMPLE_MD, encoding="utf-8")
            target = self.mr.refine_output_dir(src)
            self.assertEqual(target, out / "derived")
            self.assertTrue(target.is_dir(), "derived 目录应被创建")

    def test_01b_explicit_outdir_wins(self):
        """调用方显式传 outdir 时用它（最可靠，不靠启发式）。"""
        from subs.subscription_engine import default_iterate_fn
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            (out / "md").mkdir(parents=True)
            src = out / "md" / "doc_x.md"
            src.write_text(SAMPLE_MD, encoding="utf-8")
            product = default_iterate_fn(src, 1, outdir=out)
            self.assertEqual(product.parent, out / "derived")
            self.assertTrue(product.is_file())

    def test_02_non_stage1_keeps_src_parent(self):
        """非阶段 1 场景保持 src.parent（订阅的临时目录等，既有语义不变）。"""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "tmp"
            tmp.mkdir()
            src = tmp / "doc_x.md"
            src.write_text(SAMPLE_MD, encoding="utf-8")
            self.assertEqual(self.mr.refine_output_dir(src), tmp)

    def test_03_md_without_sibling_keeps_parent(self):
        """只有 md/ 而没有 md/md/ 时不算阶段 1 产物区。"""
        with tempfile.TemporaryDirectory() as td:
            lone = Path(td) / "md"
            lone.mkdir()
            src = lone / "doc_x.md"
            src.write_text(SAMPLE_MD, encoding="utf-8")
            self.assertEqual(self.mr.refine_output_dir(src), lone)


class TestPipelineNoPollution(unittest.TestCase):
    """端到端：提纯后冻结对账盘必须不变。"""

    def _make_out(self, base: Path) -> Path:
        out = base / "out"
        (out / "md").mkdir(parents=True)
        (out / "INDEX.md").write_text("# index", encoding="utf-8")
        (out / "md" / "doc_test.md").write_text(SAMPLE_MD, encoding="utf-8")
        return out

    def test_04_frozen_unchanged_after_refine(self):
        """提纯前后 frozen_unchanged() 必须为 True（修复前是 False）。"""
        import media_runtime
        from subs.subscription_engine import default_iterate_fn
        with tempfile.TemporaryDirectory() as td:
            out = self._make_out(Path(td))
            before = media_runtime.frozen_snapshot(out)
            src = out / "md" / "doc_test.md"
            product = default_iterate_fn(src, 1)
            after = media_runtime.frozen_snapshot(out)
            self.assertTrue(media_runtime.frozen_unchanged(before, out),
                            "提纯污染了冻结对账盘")
            self.assertEqual(after.get("md_count"), before.get("md_count"))
            self.assertEqual(after.get("md_entries"), before.get("md_entries"))

    def test_05_product_not_in_md_dir(self):
        """提纯产物不得落在 out/md/ 里。"""
        from subs.subscription_engine import default_iterate_fn
        with tempfile.TemporaryDirectory() as td:
            out = self._make_out(Path(td))
            product = default_iterate_fn(out / "md" / "doc_test.md", 1)
            self.assertNotEqual(product.parent.name, "md",
                                "提纯产物仍落在 md/ 里")
            self.assertEqual(product.parent, out / "derived")
            self.assertTrue(product.is_file())
            names = sorted(p.name for p in (out / "md").iterdir())
            self.assertEqual(names, ["doc_test.md"],
                             "md/ 里出现了提纯产物：%r" % names)

    def test_06_derived_not_in_frozen_artifacts(self):
        """derived/ 不属于冻结对账盘的一部分（建它不影响快照）。"""
        import media_runtime
        self.assertNotIn("derived", media_runtime.FROZEN_ARTIFACTS)


class TestContract(unittest.TestCase):

    def test_07_frozen_contract_untouched(self):
        """冻结内核与规格契约零改动。"""
        for rel in ("extract.py", "SPEC.md"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("refine_output_dir", src)

    def test_08_pipeline_uses_helper(self):
        """流水线走 media_runtime.refine_output_dir（单一真源）。"""
        src = (ROOT / "subs" / "subscription_engine.py").read_text(encoding="utf-8")
        self.assertIn("media_runtime.refine_output_dir(src)", src)
        self.assertNotIn("target = src.parent / (doc_id", src,
                         "不得再直接写 src.parent")


if __name__ == "__main__":
    unittest.main(verbosity=2)
