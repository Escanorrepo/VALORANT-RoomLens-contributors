# -*- coding: utf-8 -*-
"""单元测试：热键常量映射（不真正注册全局热键，避免污染系统）。"""
from __future__ import annotations

import unittest

from roomcode.hotkey import MOD_NOREPEAT, VK_MAP, GlobalHotkeys


class TestHotkeyConstants(unittest.TestCase):
    def test_function_keys_map_to_win32_vk(self):
        expected = {"F1": 0x70, "F6": 0x75, "F7": 0x76, "F12": 0x7B}
        for key, vk in expected.items():
            self.assertEqual(VK_MAP[key], vk, key)

    def test_every_mapped_key_is_in_range(self):
        self.assertTrue(all(0x70 <= vk <= 0x7B for vk in VK_MAP.values()))

    def test_norepeat_flag_matches_win32(self):
        self.assertEqual(MOD_NOREPEAT, 0x4000)

    def test_instance_is_idle_without_start(self):
        hk = GlobalHotkeys()
        self.assertEqual(hk._registered, [])
        self.assertIsNone(hk._thread)
        self.assertFalse(hk._stop.is_set())


if __name__ == "__main__":
    unittest.main()
