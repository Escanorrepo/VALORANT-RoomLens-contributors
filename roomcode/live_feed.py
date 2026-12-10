# -*- coding: utf-8 -*-
"""直播帧源：PyAV 拉 FLV 流，始终只保留最新一帧。

设计要点：
- FLV 比 HLS 少 3~4 秒延迟，优先 FLV；断流时自动重新解析地址再连；
- 不做帧缓冲队列（那会越积越慢），而是一个"最新帧 + 序号"，
  识别线程只拿最新帧，永远处理"现在"，天然抗卡顿；
- PyAV 延迟导入：直播组件按需下载，主程序不依赖它。
"""
from __future__ import annotations

import threading
import time

from PIL import Image

from . import douyin_live

RECONNECT_WAIT = 2.0
PROBE_WAIT = 8.0


class LiveFeed(threading.Thread):
    """后台拉流线程。wait_frame() 给识别线程取最新帧。"""

    def __init__(self, web_rid: str, info: dict, prefer: str = "FULL_HD1", on_status=None):
        super().__init__(daemon=True, name="LiveFeed")
        self.web_rid = web_rid
        self.info = info
        self.prefer = prefer
        self.on_status = on_status
        self.url = douyin_live.pick_stream(info, prefer)

        self.width = 0
        self.height = 0
        self.fps = 0.0
        self.decode_ms = 0.0
        self.frames = 0

        self._latest: Image.Image | None = None
        self._seq = 0
        self._cond = threading.Condition()
        self._stop = threading.Event()
        self._container = None

    # ---------------------------------------------------------------- 帧
    def wait_frame(self, last_seq: int, timeout: float = 1.0):
        """阻塞到有新帧（或超时），返回 (序号, 帧)。没有帧时帧为 None。"""
        with self._cond:
            if self._seq == last_seq:
                self._cond.wait(timeout)
            return self._seq, self._latest

    def _push(self, img: Image.Image) -> None:
        with self._cond:
            self._latest = img
            self._seq += 1
            self._cond.notify_all()

    # ---------------------------------------------------------------- 控制
    def stop(self) -> None:
        self._stop.set()
        container = self._container
        if container is not None:
            try:
                container.close()
            except Exception:
                pass

    def _emit(self, text: str, level: str = "info") -> None:
        if self.on_status:
            try:
                self.on_status(text, level)
            except Exception:
                pass

    # ---------------------------------------------------------------- 主循环
    def run(self) -> None:
        try:
            from . import live_support

            live_support.activate()
            import av  # 延迟导入：直播组件按需下载
        except Exception as e:
            self._emit(f"直播组件未安装：{e}", "error")
            return

        info = self.info
        while not self._stop.is_set():
            url = douyin_live.pick_stream(info, self.prefer)
            if not url:
                # 没流（未开播/下播）：先在原地刷新状态，等下次开播
                if info.get("status") not in (douyin_live.LIVE_STATUS,):
                    self._emit(info.get("error") or "等待开播", "warn")
                self._stop.wait(PROBE_WAIT)
                info = douyin_live.resolve(self.web_rid)
                continue

            container = None
            try:
                container = av.open(
                    url,
                    options={"fflags": "nobuffer", "flags": "low_delay", "live_start_index": "-1"},
                    timeout=10,
                )
                self._container = container
                stream = container.streams.video[0]
                try:
                    # 多线程解码：4 核以上机器软解 1080p60 明显更快
                    stream.thread_type = "AUTO"
                    stream.codec_context.thread_count = 0
                except Exception:
                    pass
                self.width = int(stream.codec_context.width)
                self.height = int(stream.codec_context.height)
                try:
                    self.fps = float(stream.average_rate) if stream.average_rate else 0.0
                except Exception:
                    self.fps = 0.0
                self.url = url
                self._emit(f"已连接直播流 {self.width}x{self.height}", "ok")

                last_t = time.perf_counter()
                stat_t = last_t
                n = 0
                for frame in container.decode(stream):
                    if self._stop.is_set():
                        break
                    t = time.perf_counter()
                    self.decode_ms = (t - last_t) * 1000
                    last_t = t
                    try:
                        img = frame.to_image()
                    except Exception:
                        continue
                    self.frames += 1
                    self._push(img)
                    n += 1
                    if t - stat_t >= 1.0:
                        self._emit(f"__fps__{n}", "info")
                        n = 0
                        stat_t = t
                # 走到这里说明流结束（主播下播或切档）
                if not self._stop.is_set():
                    self._emit("直播流结束，等待重连", "warn")
            except Exception as e:
                if not self._stop.is_set():
                    self._emit(f"直播流断开：{e}", "warn")
            finally:
                self._container = None
                if container is not None:
                    try:
                        container.close()
                    except Exception:
                        pass

            if self._stop.is_set():
                break
            self._stop.wait(RECONNECT_WAIT)
            info = douyin_live.resolve(self.web_rid)
        self._emit("直播帧源已停止", "idle")
