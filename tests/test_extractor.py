# -*- coding: utf-8 -*-
"""单元测试：房间码提取与纠错（纯函数，不依赖 OCR / 截图）。"""
from __future__ import annotations

import unittest

from roomcode.extractor import best_code, clean, correct_token, extract_candidates


class TestClean(unittest.TestCase):
    def test_strip_punctuation_and_upper(self):
        self.assertEqual(clean(" AB-C1 23! "), "ABC123")

    def test_empty_and_none(self):
        self.assertEqual(clean(""), "")
        self.assertEqual(clean(None), "")


class TestCorrectToken(unittest.TestCase):
    def test_already_valid(self):
        self.assertEqual(correct_token("ABC123"), "ABC123")

    def test_fix_letter_in_number_slot(self):
        # 末位 O 被 OCR 读成字母，应纠正成 0
        self.assertEqual(correct_token("ABC12O"), "ABC120")

    def test_fix_digit_in_letter_slot(self):
        # 前缀里的 0 应纠正成 O
        self.assertEqual(correct_token("AB0123"), "ABO123")

    def test_unfixable(self):
        self.assertEqual(correct_token("ABC12X"), None)  # X 没有数字映射
        self.assertEqual(correct_token("ABC"), None)     # 长度不足

    def test_fuzzy_disabled(self):
        self.assertEqual(correct_token("AB0123", fuzzy=False), None)


class TestExtractCandidates(unittest.TestCase):
    def test_plain_text(self):
        self.assertEqual(extract_candidates("房间码 ABC123 已收到"), ["ABC123"])

    def test_split_by_spaces(self):
        # 空格把码拆开时，去噪后仍能还原
        cands = extract_candidates("AB C1 23")
        self.assertIn("ABC123", cands)

    def test_empty(self):
        self.assertEqual(extract_candidates(""), [])
        self.assertEqual(extract_candidates(None), [])

    def test_limit(self):
        cands = extract_candidates("ABC123 XYZ789 DEF456 GHI012", limit=2)
        self.assertEqual(len(cands), 2)

    def test_best_code(self):
        self.assertEqual(best_code("ABC123"), "ABC123")
        self.assertEqual(best_code("没有房间码"), None)


if __name__ == "__main__":
    unittest.main()
