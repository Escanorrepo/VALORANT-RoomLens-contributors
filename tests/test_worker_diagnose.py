# -*- coding: utf-8 -*-
"""单元测试：识别失败时的原因诊断。"""
from __future__ import annotations

import unittest

import numpy as np
from PIL import Image

from roomcode.worker import RecognitionWorker


def make_worker() -> RecognitionWorker:
    return RecognitionWorker(area=(0, 0, 200, 60), engine_name="winocr")


def noisy(w: int, h: int) -> Image.Image:
    arr = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
    return Image.fromarray(arr, "RGB")


class TestDiagnose(unittest.TestCase):
    def test_too_small_area(self):
        hint = make_worker()._diagnose(Image.new("RGB", (40, 16), "white"))
        self.assertIn("区域太小", hint)

    def test_solid_color_area(self):
        hint = make_worker()._diagnose(Image.new("RGB", (200, 60), (10, 10, 10)))
        self.assertIn("纯色", hint)

    def test_text_present_but_no_code(self):
        w = make_worker()
        w._last_text = "复制你的房间代码，以供分享"
        self.assertIn("看到文字", w._diagnose(noisy(200, 60)))

    def test_no_text_at_all(self):
        w = make_worker()
        w._last_text = ""
        self.assertIn("没看到文字", w._diagnose(noisy(200, 60)))


if __name__ == "__main__":
    unittest.main()
