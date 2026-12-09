# -*- coding: utf-8 -*-
"""单元测试：配置读写、损坏文件容错、区域校验。"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from roomcode.config import DEFAULTS, Config


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_defaults_cover_documented_keys(self):
        for key in (
            "area", "engine", "interval_ms", "auto_copy", "play_sound",
            "confirm_frames", "verify_enabled", "fuzzy_mode",
            "disclaimer_accepted", "window_geometry", "hide_from_capture",
        ):
            self.assertIn(key, DEFAULTS)

    def test_hide_from_capture_defaults_on(self):
        self.assertIs(Config(self.path).get("hide_from_capture"), True)

    def test_set_get_roundtrip_persists(self):
        cfg = Config(self.path)
        cfg.set("interval_ms", 120)
        cfg.set("engine", "tesseract")
        cfg2 = Config(self.path)
        self.assertEqual(cfg2.get("interval_ms"), 120)
        self.assertEqual(cfg2.get("engine"), "tesseract")

    def test_unknown_keys_are_ignored_on_load(self):
        self.path.write_text(json.dumps({"bogus": 1, "interval_ms": 90}), encoding="utf-8")
        cfg = Config(self.path)
        self.assertNotIn("bogus", cfg.data)
        # 已知键照常生效，未知键被丢弃
        self.assertEqual(cfg.get("interval_ms"), 90)

    def test_broken_json_falls_back_to_defaults(self):
        self.path.write_text("{not json", encoding="utf-8")
        cfg = Config(self.path)
        self.assertEqual(cfg.get("engine"), DEFAULTS["engine"])

    def test_save_is_atomic_and_leaves_no_tmp(self):
        cfg = Config(self.path)
        cfg.set("scale", 3)
        self.assertTrue(self.path.is_file())
        self.assertFalse(self.path.with_suffix(".json.tmp").exists())

    def test_area_rejects_zero_and_garbage(self):
        cfg = Config(self.path)
        cfg.set("area", [0, 0, 0, 0])
        self.assertEqual(cfg.area, tuple(DEFAULTS["area"]))
        cfg.set("area", "nonsense")
        self.assertEqual(cfg.area, tuple(DEFAULTS["area"]))

    def test_area_accepts_valid_rect(self):
        cfg = Config(self.path)
        cfg.set("area", [10, 20, 300, 120])
        self.assertEqual(cfg.area, (10, 20, 300, 120))


if __name__ == "__main__":
    unittest.main()
