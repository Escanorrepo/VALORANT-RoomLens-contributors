# -*- coding: utf-8 -*-
"""核心层单元测试：历史、复核修正、复制流程。不启动真实识别线程。"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from roomcode.config import Config
from roomcode.controller import Controller


class TestHistory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Config(Path(self.tmp.name) / "config.json")
        self.cfg.set("history_limit", 3, save=False)
        self.cfg.set("auto_copy", False, save=False)
        self.cfg.set("play_sound", False, save=False)
        self.events = []
        self.ctrl = Controller(self.cfg, {
            "history": lambda rows: self.events.append(("history", list(rows))),
            "code": lambda code, copied, at: self.events.append(("code", code, copied, at)),
            "correction": lambda old, new: self.events.append(("correction", old, new)),
        })

    def tearDown(self):
        self.tmp.cleanup()

    def test_history_limited_to_config(self):
        for i in range(5):
            self.ctrl._add_history(f"12:00:0{i}", f"ABC00{i}")
        self.assertEqual(len(self.ctrl.history), 3)
        self.assertEqual(self.ctrl.history[-1][1], "ABC004")
        self.assertEqual(self.ctrl.history[0][1], "ABC002")

    def test_correction_replaces_code_and_history(self):
        self.ctrl._add_history("12:00:01", "ABC123")
        self.ctrl.last_code = "ABC123"
        self.ctrl._on_correction("ABC123", "ABD123")
        self.assertEqual(self.ctrl.last_code, "ABD123")
        self.assertEqual(self.ctrl.history[-1][1], "ABD123")
        self.assertTrue([e for e in self.events if e[0] == "correction"])

    def test_correction_ignored_after_code_changed(self):
        self.ctrl._add_history("12:00:01", "ABC123")
        self.ctrl.last_code = "XYZ789"
        self.ctrl._on_correction("ABC123", "ABD123")
        self.assertEqual(self.ctrl.history[-1][1], "ABC123")

    def test_clear_history(self):
        self.ctrl._add_history("12:00:01", "ABC123")
        self.ctrl.clear_history()
        self.assertEqual(self.ctrl.history, [])
        self.assertEqual(self.events[-1], ("history", []))

    @mock.patch("roomcode.controller.copy_text", return_value=True)
    def test_code_path_copies_when_auto_copy(self, fake_copy):
        self.cfg.set("auto_copy", True, save=False)
        self.ctrl._on_code("KEF169")
        self.assertEqual(self.ctrl.last_code, "KEF169")
        self.assertEqual(self.ctrl.history[-1][1], "KEF169")
        fake_copy.assert_called_once_with("KEF169")
        last = [e for e in self.events if e[0] == "code"][-1]
        self.assertEqual(last[1], "KEF169")
        self.assertTrue(last[2])

    def test_code_path_no_copy_when_disabled(self):
        with mock.patch("roomcode.controller.copy_text") as fake_copy:
            self.ctrl._on_code("KEF169")
            fake_copy.assert_not_called()


class TestState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Config(Path(self.tmp.name) / "config.json")
        self.states = []
        self.ctrl = Controller(self.cfg, {"state": lambda on: self.states.append(on)})

    def tearDown(self):
        self.tmp.cleanup()

    def test_stop_reports_state_only_when_was_running(self):
        self.ctrl.running = True
        self.ctrl.stop()
        self.assertEqual(self.states, [False])
        self.assertFalse(self.ctrl.running)

    def test_silent_stop_keeps_quiet(self):
        self.ctrl.running = True
        self.ctrl.stop(silent=True)
        self.assertEqual(self.states, [])


if __name__ == "__main__":
    unittest.main()
