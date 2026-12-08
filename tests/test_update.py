# -*- coding: utf-8 -*-
"""单元测试：版本号解析与更新判断（纯函数，不联网）。"""
from __future__ import annotations

import unittest

from roomcode.update import is_newer, parse_version


class TestParseVersion(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(parse_version("v1.2.3"), (1, 2, 3))
        self.assertEqual(parse_version("1.2.3"), (1, 2, 3))

    def test_with_suffix(self):
        self.assertEqual(parse_version("v1.0.0-beta"), (1, 0, 0))

    def test_garbage(self):
        self.assertEqual(parse_version(""), (0,))
        self.assertEqual(parse_version("latest"), (0,))

    def test_only_major(self):
        self.assertEqual(parse_version("v2"), (2,))


class TestIsNewer(unittest.TestCase):
    def test_newer(self):
        self.assertTrue(is_newer("v1.1.0", "1.0.0"))
        self.assertTrue(is_newer("v2.0.0", "1.9.9"))

    def test_same_is_not_newer(self):
        self.assertFalse(is_newer("v1.0.0", "1.0.0"))

    def test_older(self):
        self.assertFalse(is_newer("v0.9.0", "1.0.0"))


if __name__ == "__main__":
    unittest.main()
