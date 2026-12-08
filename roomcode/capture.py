# -*- coding: utf-8 -*-
"""屏幕截图封装（mss，仅截取监控区域，开销极小）。"""
from __future__ import annotations

from PIL import Image

try:
    import mss
except Exception:  # pragma: no cover
    mss = None

try:
    from PIL import ImageGrab
except Exception:  # pragma: no cover
    ImageGrab = None


class ScreenCapture:
    """线程内使用：每个识别线程各自持有一个实例（mss 句柄不跨线程）。"""

    def __init__(self):
        self._sct = mss.mss() if mss else None

    def grab(self, area: tuple[int, int, int, int]) -> Image.Image:
        x, y, w, h = [int(v) for v in area]
        if self._sct is not None:
            shot = self._sct.grab({"left": x, "top": y, "width": max(1, w), "height": max(1, h)})
            return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        if ImageGrab is None:
            raise RuntimeError("缺少截图组件：请安装 mss 或 Pillow")
        return ImageGrab.grab(bbox=(x, y, x + max(1, w), y + max(1, h)))

    def close(self) -> None:
        try:
            if self._sct is not None:
                self._sct.close()
        except Exception:
            pass
        self._sct = None
