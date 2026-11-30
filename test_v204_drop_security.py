#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.4 · /api/drop-files 来源校验绕过修复 · 守护测试。

渗透测试 2026-11-30 发现中危：drop-files 在 do_POST 里于 _check_write_request()
之前提前 return，内部只清洗文件名 + 2GB 上限，无 Host/Origin 校验。跨站页面
可用 text/plain 简单请求或 DNS 重绑定（任意 Host）往暂存目录写满 2GB 文件。

修复：新增 _check_binary_write_request()（校验 Origin + Host，但不强制
application/json，因二进制通道合法 Content-Type 是 application/octet-stream），
drop-files 分支在读 body 之前先过该校验。

本模块同时用真实逻辑调用（Handler.__new__ + 注入 headers）与源码静态断言守护，
确保二进制通道防护不会被后续改动悄悄摘掉。
"""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent
for _sub in ("core", "media", "knowledge", "link", "subs"):
    _p = str(ROOT / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SRC = (ROOT / "app.py").read_text(encoding="utf-8")


def _handler_with_headers(headers):
    """构造一个只带 headers 的 Handler 实例，避免起真实服务。"""
    import app as appmod
    h = appmod.Handler.__new__(appmod.Handler)
    h.headers = headers
    return h


class TestDropFilesSecurity(unittest.TestCase):

    # ---------- 静态契约 ----------
    def test_01_binary_check_helper_exists(self):
        self.assertIn("def _check_binary_write_request", SRC)

    def test_02_drop_branch_calls_check_before_handler(self):
        """drop-files 分支必须先过校验再落盘，顺序错则防护失效。"""
        m = re.search(r'if path == "/api/drop-files":(.*?)self\._api_drop_files',
                      SRC, re.S)
        self.assertIsNotNone(m, "未找到 drop-files 分支")
        block = m.group(1)
        self.assertIn("_check_binary_write_request()", block,
                      "drop-files 未接入来源校验")
        self.assertLess(block.index("_check_binary_write_request"),
                        block.index("return") if "return" in block else len(block))

    def test_03_helper_checks_origin_and_host(self):
        m = re.search(r"def _check_binary_write_request\(.*?\n    def ", SRC, re.S)
        self.assertIsNotNone(m)
        body = m.group(0)
        self.assertIn("Origin", body)
        self.assertIn("127.0.0.1", body)
        self.assertIn("_check_host()", body)
        # 去掉 docstring 后，可执行代码不得强制 Content-Type（会破坏合法拖拽）
        code_only = re.sub(r'""".*?"""', "", body, flags=re.S)
        self.assertNotIn("ctype", code_only,
                         "二进制通道不应校验 Content-Type（会破坏合法拖拽）")
        self.assertNotIn("application/json", code_only)

    def test_04_existing_json_check_untouched(self):
        """既有 JSON 通道契约不能被本次修复破坏。"""
        m = re.search(r"def _check_write_request\(.*?\n    def ", SRC, re.S)
        body = m.group(0)
        self.assertIn("application/json", body)
        self.assertIn('"Origin"', body)
        self.assertIn("415", body)

    # ---------- 动态逻辑 ----------
    def test_05_rejects_foreign_origin(self):
        """跨站 Origin 必须被拒（403），不落盘。"""
        h = _handler_with_headers({"Origin": "https://evil.example", "Host": "127.0.0.1:8000"})
        with mock.patch.object(h, "_send_json") as send:
            self.assertFalse(h._check_binary_write_request())
        send.assert_called_once()
        self.assertEqual(send.call_args[0][1], 403)

    def test_06_rejects_foreign_host(self):
        """DNS 重绑定携带恶意 Host 必须被拒。"""
        h = _handler_with_headers({"Host": "evil.example:8000"})
        with mock.patch.object(h, "_send_json") as send:
            self.assertFalse(h._check_binary_write_request())
        send.assert_called_once()
        self.assertEqual(send.call_args[0][1], 403)

    def test_07_allows_local_origin(self):
        h = _handler_with_headers({"Origin": "http://127.0.0.1:8000", "Host": "127.0.0.1:8000"})
        with mock.patch.object(h, "_send_json") as send:
            self.assertTrue(h._check_binary_write_request())
        send.assert_not_called()

    def test_08_allows_native_client_no_origin(self):
        """原生拖拽 / curl / 测试不带 Origin，必须放行。"""
        h = _handler_with_headers({"Content-Type": "application/octet-stream", "Host": "localhost:8000"})
        with mock.patch.object(h, "_send_json") as send:
            self.assertTrue(h._check_binary_write_request())
        send.assert_not_called()

    def test_09_malformed_origin_rejected(self):
        """畸形 Origin 解析异常时 fail-closed，不得放行。"""
        h = _handler_with_headers({"Origin": "not a url %%%", "Host": "127.0.0.1:8000"})
        with mock.patch.object(h, "_send_json") as send:
            self.assertFalse(h._check_binary_write_request())
        send.assert_called_once()


if __name__ == "__main__":
    unittest.main()
