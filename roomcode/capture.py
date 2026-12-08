# -*- coding: utf-8 -*-
"""屏幕截图封装（mss，仅截取监控区域，开销极小）。"""
from __future__ import annotations

import ctypes

from PIL import Image

try:
    import mss
except Exception:  # pragma: no cover
    mss = None

try:
    from PIL import ImageGrab
except Exception:  # pragma: no cover
    ImageGrab = None

if hasattr(ctypes, "windll"):
    _user32 = ctypes.windll.user32
else:  # pragma: no cover
    _user32 = None


def virtual_bounds() -> tuple[int, int, int, int]:
    """虚拟桌面范围（多显示器可能是负坐标，所以返回 x/y 偏移）。"""
    if _user32 is None:
        return 0, 0, 0, 0
    try:
        x = _user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
        y = _user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
        w = _user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
        h = _user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
        if w > 0 and h > 0:
            return x, y, w, h
    except Exception:
        pass
    return 0, 0, 0, 0


class ScreenCapture:
    """线程内使用：每个识别线程各自持有一个实例（mss 句柄不跨线程）。"""

    def __init__(self):
        self._sct = mss.mss() if mss else None

    def grab(self, area: tuple[int, int, int, int]) -> Image.Image:
        x, y, w, h = [int(v) for v in area]

        # 夹回虚拟桌面边界：换分辨率、拔掉副屏、远程桌面重连之后，
        # 旧的监控区域会整体越界，mss 会直接抛异常。
        vx, vy, vw, vh = virtual_bounds()
        if vw and vh:
            x = max(vx, min(x, vx + vw - 1))
            y = max(vy, min(y, vy + vh - 1))
            w = max(1, min(w, vx + vw - x))
            h = max(1, min(h, vy + vh - y))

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
