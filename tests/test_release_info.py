# -*- coding: utf-8 -*-
"""Release 信息解析的单测（mock 网络，不真请求）。"""
from __future__ import annotations

import unittest
from unittest import mock

from roomcode import update

PAYLOAD = {
    "tag_name": "v9.9.9",
    "html_url": "https://github.com/x/y/releases/tag/v9.9.9",
    "body": "- 修复某问题\n- 新增某功能",
    "published_at": "2026-12-09T00:00:00Z",
    "assets": [
        {"name": "RoomLens-9.9.9-win64.zip", "size": 200, "browser_download_url": "https://z"},
        {"name": "RoomLens-9.9.9-setup.exe.sha256", "size": 80, "browser_download_url": "https://b"},
        {"name": "RoomLens-9.9.9-setup.exe", "size": 100, "browser_download_url": "https://a"},
    ],
}


class FetchReleaseTests(unittest.TestCase):
    def test_picks_setup_asset(self) -> None:
        with mock.patch.object(update, "_get_json", return_value=PAYLOAD), \
                mock.patch.object(update, "_read_sha256", return_value="a" * 64):
            info = update.fetch_release("x/y")
        self.assertIsNotNone(info)
        self.assertEqual(info["asset_url"], "https://a")
        self.assertEqual(info["asset_size"], 100)
        self.assertEqual(info["sha256"], "a" * 64)
        self.assertEqual(info["zip_url"], "https://z")
        self.assertEqual(info["version"], "9.9.9")
        self.assertTrue(info["newer"])

    def test_older_tag_not_newer(self) -> None:
        payload = dict(PAYLOAD, tag_name="v0.0.1")
        with mock.patch.object(update, "_get_json", return_value=payload), \
                mock.patch.object(update, "_read_sha256", return_value=""):
            info = update.fetch_release("x/y")
        self.assertFalse(info["newer"])

    def test_network_failure_returns_none(self) -> None:
        with mock.patch.object(update, "_get_json", side_effect=OSError("boom")):
            self.assertIsNone(update.fetch_release("x/y"))

    def test_bad_repo_returns_none(self) -> None:
        self.assertIsNone(update.fetch_release("invalid"))

    def test_without_setup_asset(self) -> None:
        payload = {"tag_name": "v2.0.0", "assets": [
            {"name": "RoomLens-2.0.0-win64.zip", "size": 1, "browser_download_url": "https://z"},
        ]}
        with mock.patch.object(update, "_get_json", return_value=payload):
            info = update.fetch_release("x/y")
        self.assertEqual(info["asset_url"], "")
        self.assertEqual(info["asset_size"], 0)


if __name__ == "__main__":
    unittest.main()
