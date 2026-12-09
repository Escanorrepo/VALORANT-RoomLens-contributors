# -*- coding: utf-8 -*-
"""窗口装饰：把系统标题栏染成和内容区一致的颜色。

系统级 acrylic / mica 试过一轮，结论是弃用：它取的是桌面壁纸的颜色，
深色壁纸或深色主题下整片发黑，和这套浅色界面直接冲突；而且 DWM 只能
模糊桌面，盖在别的窗口上时只会得到一块纯色。界面里的玻璃感改由 QSS
径向渐变 + 半透明卡片实现，任何主题下观感一致。
"""
from __future__ import annotations

import sys


def supported() -> bool:
    """标题栏染色只在 Windows 11（build >= 22000）可用。"""
    if sys.platform != "win32":
        return False
    try:
        return sys.getwindowsversion().build >= 22000
    except Exception:
        return False


def _dwm_color(hwnd: int, attr: int, color: str) -> bool:
    """把 #RRGGBB 写进 DWM 的 COLORREF 属性（35=标题栏，36=标题文字）。"""
    try:
        from ctypes import byref, c_int, windll
        r = int(color[1:3], 16)
        g = int(color[3:5], 16)
        b = int(color[5:7], 16)
        value = c_int(r | (g << 8) | (b << 16))  # COLORREF: 0x00BBGGRR
        windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, byref(value), 4)
        return True
    except Exception:
        return False


def tint_titlebar(window, color: str = "#F1F5FB") -> bool:
    """Win11 22H2+ 把系统标题栏染色，避免一截白色断层。"""
    if not supported():
        return False
    try:
        return _dwm_color(int(window.winId()), 35, color)
    except Exception:
        return False


def tint_titlebar_text(window, color: str = "#111827") -> bool:
    if not supported():
        return False
    try:
        return _dwm_color(int(window.winId()), 36, color)
    except Exception:
        return False


def set_dark_mode(window, dark: bool) -> bool:
    """Win11 标题栏深色模式（DWMWA_USE_IMMERSIVE_DARK_MODE = 20）。"""
    if not supported():
        return False
    try:
        from ctypes import byref, c_int, windll
        hwnd = int(window.winId())
        value = c_int(1 if dark else 0)
        windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(value), 4)
        return True
    except Exception:
        return False
