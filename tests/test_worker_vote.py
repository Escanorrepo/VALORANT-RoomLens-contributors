# -*- coding: utf-8 -*-
"""单元测试：跨帧多数投票（不启动识别线程，只测纯逻辑）。"""
from __future__ import annotations

import unittest

from roomcode.worker import RecognitionWorker


def make_worker(confirm: int = 2) -> RecognitionWorker:
    return RecognitionWorker(area=(0, 0, 1, 1), engine_name="winocr", confirm_frames=confirm)


class TestVoteCandidates(unittest.TestCase):
    def test_single_frame_is_not_enough(self):
        w = make_worker()
        self.assertIsNone(w._vote_candidates(["ABC123"]))

    def test_two_consistent_frames_confirm(self):
        w = make_worker()
        w._vote_candidates(["ABC123"])
        self.assertEqual(w._vote_candidates(["ABC123"]), "ABC123")

    def test_one_jitter_frame_does_not_reset_progress(self):
        w = make_worker()
        w._vote_candidates(["ABC123"])
        w._vote_candidates(["ABC128"])  # 单帧被读错一位
        self.assertEqual(w._vote_candidates(["ABC123"]), "ABC123")

    def test_empty_frame_breaks_nothing_but_confirms_nothing(self):
        w = make_worker()
        w._vote_candidates(["ABC123"])
        self.assertIsNone(w._vote_candidates([]))

    def test_majority_wins_over_first_seen(self):
        w = make_worker()
        for code in (["ABC128"], ["ABC123"], ["ABC123"]):
            w._vote_candidates(code)
        self.assertEqual(w._vote_candidates(["ABC123"]), "ABC123")

    def test_window_is_capped(self):
        w = make_worker(confirm=3)
        for _ in range(20):
            w._vote_candidates(["ABC123"])
        self.assertLessEqual(len(w._votes), w._VOTE_WINDOW)


if __name__ == "__main__":
    unittest.main()
