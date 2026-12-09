# -*- coding: utf-8 -*-
"""屏幕坐标工具：虚拟桌面范围、监控区域校验。

放在独立模块里，界面层和核心层都能用，避免 core 反向依赖 ui。
"""
from __future__ import annotations

import ctypes

if hasattr(ctypes, "windll"):
    _user32 = ctypes.windll.user32
else:  # pragma: no cover
    _user32 = None


def virtual_screen() -> tuple[int, int, int, int]:
    """返回虚拟桌面 (x, y, w, h)，支持多显示器（副屏可能是负坐标）。"""
    if _user32 is None:
        return 0, 0, 1920, 1080
    try:
        x = _user32.GetSystemMetrics(76)   # SM_XVIRTUALSCREEN
        y = _user32.GetSystemMetrics(77)   # SM_YVIRTUALSCREEN
        w = _user32.GetSystemMetrics(78)   # SM_CXVIRTUALSCREEN
        h = _user32.GetSystemMetrics(79)   # SM_CYVIRTUALSCREEN
        if w <= 0 or h <= 0:
            raise ValueError
        return x, y, w, h
    except Exception:
        return 0, 0, 1920, 1080


def clamp_area(area) -> tuple[int, int, int, int]:
    """把监控区域夹回虚拟桌面范围。

    换分辨率、拔掉副屏、远程桌面重连之后，旧的 area 会整体越界，
    mss 每轮截图都抛异常，界面只会一直刷「截图失败」。
    """
    try:
        x, y, w, h = [int(v) for v in area]
    except Exception:
        return 0, 0, 320, 120
    vx, vy, vw, vh = virtual_screen()
    x = max(vx, min(x, vx + vw - 1))
    y = max(vy, min(y, vy + vh - 1))
    w = max(1, min(w, vx + vw - x))
    h = max(1, min(h, vy + vh - y))
    return x, y, w, h
