# -*- coding: utf-8 -*-
"""单元测试：窗口截屏隐藏模块的容错与平台判断。"""
from __future__ import annotations

import unittest

from roomcode import winhide


class BrokenWidget:
    """模拟一个拿不到句柄的控件。"""

    def winfo_id(self):
        raise RuntimeError("no window")


class TestWinHide(unittest.TestCase):
    def test_supported_returns_bool(self):
        self.assertIsInstance(winhide.supported(), bool)

    def test_top_hwnd_returns_zero_for_broken_widget(self):
        self.assertEqual(winhide.top_hwnd(BrokenWidget()), 0)

    def test_set_hidden_returns_false_without_handle(self):
        self.assertFalse(winhide.set_hidden(BrokenWidget(), True))
        self.assertFalse(winhide.set_hidden(BrokenWidget(), False))

    def test_state_text_is_string(self):
        self.assertIsInstance(winhide.state_text(BrokenWidget()), str)

    def test_constants_match_win32(self):
        self.assertEqual(winhide.WDA_NONE, 0x00000000)
        self.assertEqual(winhide.WDA_EXCLUDEFROMCAPTURE, 0x00000011)


if __name__ == "__main__":
    unittest.main()
