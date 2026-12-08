# -*- coding: utf-8 -*-
"""单元测试：worker 的记忆上限、画面指纹、状态回调容错。"""
from __future__ import annotations

import unittest
from collections import OrderedDict

from PIL import Image

from roomcode.worker import RecognitionWorker


def make_worker(confirm: int = 2) -> RecognitionWorker:
    return RecognitionWorker(area=(0, 0, 1, 1), engine_name="winocr", confirm_frames=confirm)


class TestRemember(unittest.TestCase):
    def test_lru_caps_memory(self):
        w = make_worker()
        store: OrderedDict[str, bool] = OrderedDict()
        for i in range(w._MEMORY_LIMIT + 50):
            w._remember(store, f"C{i:05d}")
        self.assertEqual(len(store), w._MEMORY_LIMIT)

    def test_oldest_entry_is_evicted_first(self):
        w = make_worker()
        store: OrderedDict[str, bool] = OrderedDict()
        for i in range(w._MEMORY_LIMIT):
            w._remember(store, f"C{i:05d}")
        w._remember(store, "NEW001")
        self.assertNotIn("C00000", store)
        self.assertIn("NEW001", store)

    def test_repeat_touch_moves_to_end(self):
        w = make_worker()
        store: OrderedDict[str, bool] = OrderedDict()
        w._remember(store, "AAA111")
        w._remember(store, "BBB222")
        w._remember(store, "AAA111")
        self.assertEqual(list(store.keys())[-1], "AAA111")


class TestFrameSignature(unittest.TestCase):
    def test_identical_frames_share_signature(self):
        w = make_worker()
        img = Image.new("RGB", (100, 50), "white")
        self.assertEqual(w._frame_sig(img), w._frame_sig(img.copy()))

    def test_different_frames_differ(self):
        w = make_worker()
        a = Image.new("RGB", (100, 50), "white")
        b = Image.new("RGB", (100, 50), "black")
        self.assertNotEqual(w._frame_sig(a), w._frame_sig(b))


class TestStatusCallback(unittest.TestCase):
    def test_callback_exception_does_not_escape(self):
        w = make_worker()

        def boom(_msg, _level):
            raise RuntimeError("boom")

        w.on_status = boom
        w._emit_status("x", "info")  # 不应抛异常

    def test_callback_receives_level(self):
        w = make_worker()
        seen = []
        w.on_status = lambda msg, level: seen.append((msg, level))
        w._emit_status("识别已启动", "ok")
        self.assertEqual(seen, [("识别已启动", "ok")])


if __name__ == "__main__":
    unittest.main()
