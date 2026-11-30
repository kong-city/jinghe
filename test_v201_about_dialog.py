#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.2 · 「帮助 → 关于精核」整页展示守护测试。

背景：
- v2.0.0 把关于页四张卡片并入设置页页尾，菜单只重定向到 settings。
- v2.0.1 曾改为 #aboutOverlay 弹窗；用户裁决弹窗不合适。
- v2.0.2 把四张卡片恢复为独立 #page-about 页面容器（与「功能 → 设置」
  同一套整页展示），入口在原生帮助菜单，左栏仍只留首页/知识库。

本文件守护这条链路不回退（文件名保留 v201 因 CI 清单已锁定）。
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class TestAboutDialog(unittest.TestCase):

    def setUp(self) -> None:
        self.html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        self.js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
        self.css = (ROOT / "ui" / "app.css").read_text(encoding="utf-8")
        self.menu = (ROOT / "electron" / "main.js").read_text(encoding="utf-8")

    def _about_page(self) -> str:
        m = re.search(r'<section class="page" id="page-about".*?(?=\n    <!-- v0\.4\.9：轻量提示)',
                      self.html, re.S)
        self.assertTrue(m, "未找到 #page-about 页面容器")
        return m.group(0)

    def test_01_about_is_full_page_container(self):
        block = self._about_page()
        self.assertIn('<section class="page" id="page-about" hidden>', block)
        for title in ("系统信息", "版本更新", "日志与数据", "隐私与依赖"):
            self.assertIn('data-i18n="%s"' % title, block, "关于页缺卡片 %s" % title)

    def test_02_no_overlay_remains(self):
        """v2.0.1 的弹层方案必须彻底移除。"""
        for token in ("aboutOverlay", "aboutCloseX", "aboutClose", "about-box",
                      "about-body", "openAbout", "closeAbout"):
            self.assertNotIn(token, self.html, "DOM 残留弹层 %s" % token)
            self.assertNotIn(token, self.js, "JS 残留弹层 %s" % token)
        self.assertNotIn(".about-box", self.css, "CSS 残留弹层样式")

    def test_03_about_interactive_ids_unique(self):
        """检查更新/导出等交互 ID 必须唯一且位于关于页内。"""
        block = self._about_page()
        for ident in ("aboutVersion", "aboutPython", "aboutPlatform", "aboutLog",
                      "aboutSettingsFile", "btnCheckUpdate", "btnExportData",
                      "btnOpenAboutLog", "btnOpenAboutSettings", "exportIncludeLogs"):
            self.assertEqual(self.html.count('id="%s"' % ident), 1,
                             "%s 不唯一" % ident)
            self.assertIn('id="%s"' % ident, block, "%s 不在关于页内" % ident)

    def test_04_native_menu_sends_about(self):
        """原生菜单「帮助 → 关于精核」仍发 menu:navigate('about')。"""
        self.assertIn("activatePageInRenderer('about')", self.menu)

    def test_05_menu_navigate_activates_about_page(self):
        """渲染进程把 about 原样 activatePage，不再跳 settings / 弹窗。"""
        m = re.search(r'onNavigate\(function \(page\) \{(.*?)\}\);', self.js, re.S)
        self.assertTrue(m, "未找到 onNavigate 回调")
        cb = m.group(1)
        self.assertIn('if (page) activatePage(page)', cb)
        self.assertNotIn('page === "about"', cb, "仍残留 about 特判")

    def test_06_cmd_palette_about_activates_page(self):
        m = re.search(r'\{ id: "page\.about".*?run: function \(\) \{ ([^}]*) \} \},', self.js)
        self.assertTrue(m, "未找到命令面板 page.about 条目")
        self.assertIn('activatePage("about")', m.group(1))

    def test_07_about_in_el_and_meta(self):
        """关于页必须注册进 el.pages 与 PAGE_META，与设置页同等。"""
        self.assertIn('about: $("page-about")', self.js)
        self.assertIn('about: { title:', self.js)

    def test_08_activate_page_loads_about(self):
        """进入关于页时刷新系统信息/版本/日志（与设置页加载链一致）。"""
        self.assertIn('if (name === "about") loadAbout()', self.js)
        m = re.search(r'if \(name === "settings"\) \{ ([^}]*) \}', self.js)
        self.assertTrue(m)
        self.assertNotIn('loadAbout()', m.group(1), "设置页仍预加载关于")

    def test_09_six_pages_two_nav_entries(self):
        """页面容器 6 个（含 about），左栏 data-page 仍只有 home/kb。"""
        pages = re.findall(r'id="page-([a-z]+)"', self.html)
        self.assertEqual(pages, ["home", "kb", "refine", "revise", "settings", "about"])
        navs = re.findall(r'data-page="([a-z]+)"', self.html)
        self.assertEqual(navs, ["home", "kb"])

    def test_10_about_page_not_in_left_nav(self):
        """左栏不放关于入口（保持首页/知识库两项），只在帮助菜单。"""
        nav_block = self.html[self.html.index('<nav class="nav"'):
                              self.html.index('</nav>')]
        self.assertNotIn('data-page="about"', nav_block)


if __name__ == "__main__":
    unittest.main(verbosity=2)
