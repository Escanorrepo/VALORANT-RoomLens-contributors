# -*- coding: utf-8 -*-
"""直播识别线程：从 LiveFeed 取最新帧 → 模板匹配 → 连续确认 → 输出。

与屏幕识别的区别：
- 不做 OCR（游戏字体固定，模板匹配 1~2ms/帧）；
- 帧源是直播流，只处理最新帧，天然丢弃积压；
- 静态帧跳过：弹窗区域和上一帧完全一致时直接复用结论。
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Callable

from PIL import Image

from . import template_match

PREVIEW_INTERVAL = 0.3
PREVIEW_WIDTH = 480


class LiveWorker(threading.Thread):
    def __init__(
        self,
        feed,
        confirm_frames: int = 2,
        on_code: Callable[[str], None] | None = None,
        on_status: Callable[[str, str], None] | None = None,
        on_scan: Callable[[int, float], None] | None = None,
        on_preview: Callable[[object], None] | None = None,
    ):
        super().__init__(daemon=True, name="LiveWorker")
        self.feed = feed
        self.confirm_needed = max(1, int(confirm_frames))
        self.on_code = on_code
        self.on_status = on_status
        self.on_scan = on_scan
        self.on_preview = on_preview

        self._stop = threading.Event()
        self._accepted: OrderedDict[str, bool] = OrderedDict()
        self._last_code = ""
        self._streak = 0
        self._votes: list[str] = []
        self._frames = 0
        self._last_preview = 0.0
        self._last_sig: bytes | None = None
        self._last_result: dict | None = None
        self.last_loop_ms = 0.0
        self.codes_seen = 0
        self.last_frame = None
        self.last_hit_frame = None

    def stop(self) -> None:
        self._stop.set()

    # ---------------------------------------------------------------- 内部
    def _remember(self, code: str) -> None:
        self._accepted[code] = True
        self._accepted.move_to_end(code)
        while len(self._accepted) > 200:
            self._accepted.popitem(last=False)

    def _vote(self, code: str) -> str | None:
        """最近 3 个有效帧里同码达到确认数才算数（单帧抖动不弹窗）。"""
        self._votes.append(code)
        while len(self._votes) > 5:
            self._votes.pop(0)
        if len(self._votes) < self.confirm_needed:
            return None
        tail = self._votes[-self.confirm_needed:]
        if all(c == tail[0] for c in tail):
            return tail[0]
        return None

    def _emit_status(self, text: str, level: str = "info") -> None:
        if text.startswith("__fps__"):
            try:
                self.feed.fps = float(text[len("__fps__"):])
            except Exception:
                pass
            return
        if self.on_status:
            try:
                self.on_status(text, level)
            except Exception:
                pass

    # ---------------------------------------------------------------- 主循环
    def run(self) -> None:
        self._emit_status("直播识别已启动", "ok")
        last_seq = 0
        while not self._stop.is_set():
            seq, img = self.feed.wait_frame(last_seq, timeout=0.5)
            if self._stop.is_set():
                break
            if seq == last_seq or img is None:
                continue
            last_seq = seq
            self.last_frame = img

            t0 = time.perf_counter()
            sig = self._sig(img)
            if sig is not None and sig == self._last_sig:
                # 完全重复的帧（卡顿/断流重发）才跳过；其余每一帧都跑匹配
                continue
            self._last_sig = sig
            try:
                result = template_match.recognize(img)
            except Exception as e:
                self._emit_status(f"识别异常：{e}", "error")
                result = None
            self._frames += 1

            if result is not None:
                code = result["code"]
                self._last_code = code if code != self._last_code else self._last_code
                confirmed = self._vote(code)
                if confirmed and confirmed not in self._accepted:
                    self._remember(confirmed)
                    self.codes_seen += 1
                    self.last_hit_frame = img
                    if self.on_code:
                        try:
                            self.on_code(confirmed)
                        except Exception:
                            pass
            else:
                self._last_code = ""
                self._streak = 0
                self._votes.clear()

            self.last_loop_ms = (time.perf_counter() - t0) * 1000
            if self.on_scan:
                try:
                    self.on_scan(self.codes_seen, self.last_loop_ms)
                except Exception:
                    pass
            self._maybe_preview(img)

    def _sig(self, img: Image.Image) -> bytes | None:
        """只取房间码区域的原始像素做指纹：只用于跳过完全重复帧；缩略会抹平
        不同码的差异（曾经缩到 48x16 导致复用旧结论、漏掉新码）。"""
        try:
            w, h = img.size
            x0, y0, x1, y1 = template_match.OUTER_ROI
            box = (round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h))
            return img.crop(box).tobytes()
        except Exception:
            return None

    def _maybe_preview(self, img: Image.Image) -> None:
        now = time.time()
        if now - self._last_preview < PREVIEW_INTERVAL:
            return
        self._last_preview = now
        if not self.on_preview:
            return
        try:
            w, h = img.size
            small = img.resize((PREVIEW_WIDTH, max(1, round(h * PREVIEW_WIDTH / w))), Image.Resampling.BILINEAR)
            self.on_preview(small)
        except Exception:
            pass
