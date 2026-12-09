# -*- coding: utf-8 -*-
"""让主窗口从截屏 / 录屏画面中消失（Windows 10 2004+）。

不做这一步时，如果 RoomLens 窗口压在监控区域上，mss 截到的就是窗口自己，
OCR 会把界面上的旧房间码当成新结果写进历史——自己识别自己。

用的是 SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)：窗口照常在屏幕上显示，
但所有基于桌面 DC 的截屏（BitBlt / mss / ImageGrab / 系统截图 / 录屏）都拍不到它。
"""
from __future__ import annotations

import ctypes
import sys

WDA_NONE = 0x00000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011
GA_ROOT = 2

if hasattr(ctypes, "windll"):  # 只有 Windows 才有 windll
    _user32 = ctypes.windll.user32
else:  # pragma: no cover
    _user32 = None


def supported() -> bool:
    """WDA_EXCLUDEFROMCAPTURE 从 Windows 10 2004（build 19041）开始提供。"""
    if _user32 is None or not sys.platform.startswith("win"):
        return False
    try:
        return int(sys.getwindowsversion().build) >= 19041
    except Exception:
        return False


def top_hwnd(widget) -> int:
    """取顶层窗口句柄。

    tkinter 的 winfo_id() 在 Windows 上可能返回 Tk 的子窗口，Qt 的 winId()
    也可能不是根窗口，而 SetWindowDisplayAffinity 只对顶层窗口有效，所以先往上找。
    参数既可以是 tkinter 控件，也可以直接是 HWND 整数。
    """
    if isinstance(widget, int):
        hwnd = widget
    else:
        try:
            hwnd = int(widget.winfo_id())
        except Exception:
            return 0
    if not hwnd:
        return 0
    try:
        root = int(_user32.GetAncestor(hwnd, GA_ROOT))
        return root or hwnd
    except Exception:
        return hwnd


def set_hidden(widget, enabled: bool) -> bool:
    """开启 / 关闭「从截屏中隐藏」。返回是否设置成功；旧系统或非 Windows 返回 False。"""
    if _user32 is None or not supported():
        return False
    hwnd = top_hwnd(widget)
    if not hwnd:
        return False
    try:
        flag = WDA_EXCLUDEFROMCAPTURE if enabled else WDA_NONE
        return bool(_user32.SetWindowDisplayAffinity(hwnd, flag))
    except Exception:
        return False


def state_text(widget) -> str:
    """给诊断信息用：只读查询当前窗口的显示亲和状态，不做任何切换。"""
    if _user32 is None:
        return "不可用（非 Windows）"
    if not supported():
        try:
            build = int(sys.getwindowsversion().build)
        except Exception:
            build = 0
        return f"不可用（系统 build {build}，需要 19041+）"
    hwnd = top_hwnd(widget)
    if not hwnd:
        return "未取到窗口句柄"
    try:
        flag = ctypes.c_uint(0)
        ok = _user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(flag))
        if not ok:
            return "查询失败"
        return "已隐藏（截屏拍不到）" if flag.value == WDA_EXCLUDEFROMCAPTURE else "未隐藏"
    except Exception as e:  # pragma: no cover
        return f"查询异常：{e}"
