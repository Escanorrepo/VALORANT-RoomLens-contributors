# -*- coding: utf-8 -*-
"""直播间解析的纯逻辑测试（不联网、不依赖直播组件）。"""
import unittest

from roomcode import douyin_live


class ParseWebRidTest(unittest.TestCase):
    def test_plain_digits(self):
        self.assertEqual(douyin_live.parse_web_rid("557481980778"), "557481980778")

    def test_web_url(self):
        self.assertEqual(
            douyin_live.parse_web_rid("https://live.douyin.com/982528315963"), "982528315963"
        )

    def test_share_url_with_params(self):
        url = (
            "https://live.douyin.com/982528315963?enter_from_merge=link_share"
            "&enter_method=copy_link_share&action_type=click&from=web_code_link"
        )
        self.assertEqual(douyin_live.parse_web_rid(url), "982528315963")

    def test_with_spaces(self):
        self.assertEqual(douyin_live.parse_web_rid("  https://live.douyin.com/123  "), "123")

    def test_empty_and_garbage(self):
        self.assertEqual(douyin_live.parse_web_rid(""), "")
        self.assertEqual(douyin_live.parse_web_rid("hello world"), "")


class PickStreamTest(unittest.TestCase):
    def test_prefer_full_hd1(self):
        info = {"flv": {"HD1": "hd1", "FULL_HD1": "full"}, "hls": {}}
        self.assertEqual(douyin_live.pick_stream(info, "FULL_HD1"), "full")

    def test_prefer_hd1(self):
        info = {"flv": {"HD1": "hd1", "FULL_HD1": "full"}, "hls": {}}
        self.assertEqual(douyin_live.pick_stream(info, "HD1"), "hd1")

    def test_hls_fallback(self):
        info = {"flv": {}, "hls": {"SD1": "hls-sd1"}}
        self.assertEqual(douyin_live.pick_stream(info), "hls-sd1")

    def test_empty_info(self):
        self.assertEqual(douyin_live.pick_stream({}), "")
        self.assertEqual(douyin_live.pick_stream({"flv": {}, "hls": {}}), "")


class StatusTest(unittest.TestCase):
    def test_live_status_constant(self):
        self.assertEqual(douyin_live.LIVE_STATUS, 2)


if __name__ == "__main__":
    unittest.main()
