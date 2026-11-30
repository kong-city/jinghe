#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.3 · 「视图」与「窗口」菜单融合契约守护测试。

用户裁决 2026-11-30：左上角「视图」「窗口」功能相似，融合到「视图」只留一个。
方案：最小化归入视图（与全屏同属窗口显示状态）；关闭窗口因「文件」菜单已覆盖
而去除；删除整个「窗口」顶级菜单及 role:'window'。

本模块锁定三端（主进程模板 / preload 白名单 / 页面按钮 + 标签映射）一致性，
确保任何一端回退加入 window 都会被测试抓住。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MAIN = (ROOT / "electron" / "main.js").read_text(encoding="utf-8")
PRELOAD = (ROOT / "electron" / "preload.js").read_text(encoding="utf-8")
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
JS = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")


class TestMenuMerge(unittest.TestCase):

    def test_01_top_keys_are_four_without_window(self):
        """MENU_TOP_KEYS 从 5 项减为 4 项，window 不再作为顶层菜单。"""
        self.assertIn("['file', 'edit', 'view', 'help']", MAIN)
        self.assertNotIn("['file', 'edit', 'view', 'window', 'help']", MAIN)

    def test_02_no_window_template_block(self):
        """主进程模板里不再有 label: t.window / role: 'window' 菜单块。"""
        self.assertNotIn("label: t.window", MAIN)
        self.assertNotIn("role: 'window'", MAIN)

    def test_03_minimize_moved_into_view(self):
        """最小化归入视图子菜单，仍保留 minimize role，功能零丢失。"""
        view_start = MAIN.index("label: t.view")
        view_end = MAIN.index("label: t.help", view_start)
        view_block = MAIN[view_start:view_end]
        self.assertIn("label: t.minimize, role: 'minimize'", view_block)

    def test_04_close_still_in_file_menu(self):
        """关闭窗口功能保留：文件菜单仍含 close role。"""
        file_start = MAIN.index("label: t.file")
        file_end = MAIN.index("label: t.edit", file_start)
        self.assertIn("role: 'close'", MAIN[file_start:file_end])

    def test_05_labels_drop_window_keep_minimize(self):
        """双语标签表移除 window 词条，保留 minimize。"""
        for lang in ("zh:", "en:"):
            self.assertIn(lang, MAIN)
        self.assertNotIn("window: '窗口'", MAIN)
        self.assertNotIn("window: 'Window'", MAIN)
        self.assertIn("minimize: '最小化'", MAIN)
        self.assertIn("minimize: 'Minimize'", MAIN)

    def test_06_preload_whitelist_four_keys(self):
        """preload 白名单同步为四个 key，window 被拒。"""
        self.assertIn("['file', 'edit', 'view', 'help']", PRELOAD)
        self.assertNotIn("['file', 'edit', 'view', 'window', 'help']", PRELOAD)

    def test_07_html_buttons_four_keys(self):
        """页面菜单入口同步为四个按钮。"""
        for key in ("file", "edit", "view", "help"):
            self.assertIn('data-menu-key="%s"' % key, HTML)
        self.assertNotIn('data-menu-key="window"', HTML)

    def test_08_js_label_map_four_keys(self):
        """页面标签映射数组与 MENU_TOP_KEYS 顺序一致，否则帮助标签错位。"""
        self.assertIn('var keys = ["file", "edit", "view", "help"]', JS)
        self.assertNotIn('var keys = ["file", "edit", "view", "window", "help"]', JS)


if __name__ == "__main__":
    unittest.main()
