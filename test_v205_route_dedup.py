#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.5 · do_GET 路由链去重（兼容式优化）· 守护测试。

背景：do_GET 是 244 行扁平 if-elif 链，23 个分支各调一次 _touch_heartbeat()，
另有 6 个路由漏调；since 解析 try/except 重复 7 次、refresh 解析重复 4 次。

为何不做字典路由表：test_app / test_v10 等有 37+ 处硬编码
`path == "/api/xxx"` 源码断言和函数体切片断言，表驱动会破坏整套契约，
收益（可读性）远低于风险（几十个测试同步改 + 回归面扩大）。

因此采用兼容式优化：保留 if-elif 骨架与全部 path 字面量，只做
① 入口统一一次心跳 ② since/refresh 抽 helper。本模块锁定这些契约。
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SRC = (ROOT / "app.py").read_text(encoding="utf-8")
SEG = SRC[SRC.index("    def do_GET(self)"):SRC.index("    def _serve_index(self)")]


class TestRouteDedup(unittest.TestCase):

    def test_01_helpers_exist(self):
        self.assertIn("def _qs_since(", SRC)
        self.assertIn("def _qs_refresh(", SRC)

    def test_02_single_heartbeat_at_entry(self):
        """do_GET 段内只有一次心跳调用，且位于 try 之前（入口统一）。"""
        self.assertEqual(SEG.count("_touch_heartbeat()"), 1,
                         "心跳应只在入口调一次，不得回到每分支重复")
        hb = SEG.index("_touch_heartbeat()")
        try_pos = SEG.index("        try:")
        self.assertLess(hb, try_pos, "心跳必须早于 try 块（入口统一）")

    def test_03_since_helper_used_seven_times(self):
        self.assertEqual(SEG.count("_qs_since(qs)"), 7)
        self.assertNotIn("since = int((qs.get(", SEG,
                         "不得残留重复的 since try/except 块")

    def test_04_refresh_helper_used_four_times(self):
        self.assertEqual(SEG.count("_qs_refresh(qs)"), 4)
        self.assertNotIn('refresh = (qs.get("refresh")', SEG)

    def test_05_path_literals_preserved(self):
        """关键：保留 37+ 测试依赖的 path == 字面量形态。"""
        for ep in ("/api/state", "/api/progress", "/api/components/status",
                   "/api/kb/browse", "/api/heartbeat", "/api/merged-status"):
            self.assertIn('path == "%s"' % ep, SEG)

    def test_06_helper_behavior_unchanged(self):
        """helper 行为与原 try/except 完全一致：非法值回退。"""
        import app as appmod
        self.assertEqual(appmod._qs_since({}), 0)
        self.assertEqual(appmod._qs_since({"since": ["abc"]}), 0)
        self.assertEqual(appmod._qs_since({"since": ["42"]}), 42)
        self.assertEqual(appmod._qs_since({"since": ["7"]}, default=3), 7)
        self.assertTrue(appmod._qs_refresh({"refresh": ["1"]}))
        self.assertTrue(appmod._qs_refresh({"refresh": ["true"]}))
        self.assertFalse(appmod._qs_refresh({"refresh": ["0"]}))
        self.assertFalse(appmod._qs_refresh({}))

    def test_07_host_check_still_first(self):
        """_check_host 仍在前置校验位（test_v10 契约依赖）。"""
        self.assertLess(SEG.index("_check_host()"), SEG.index("_touch_heartbeat()"))


if __name__ == "__main__":
    unittest.main()
