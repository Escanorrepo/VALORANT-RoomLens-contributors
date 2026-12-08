# -*- coding: utf-8 -*-
"""剪贴板与提示音（Win32 API，不依赖第三方库）。"""
from __future__ import annotations

import ctypes
import sys
import threading
import time

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

# 剪贴板被其他程序（游戏客户端、输入法、截图工具）占用时，OpenClipboard 会失败，
# 短重试几次基本都能成功；直接放弃会表现为"识别成功但复制失败"。
OPEN_RETRIES = 6
OPEN_RETRY_SLEEP = 0.02

if sys.platform == "win32":
    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    # Win64 下 HANDLE/指针是 64 位，ctypes 默认按 c_int（32 位）解释返回值，
    # 高地址句柄会被截断，memmove 写到错误地址、SetClipboardData 失败。
    # 必须显式声明参数与返回类型。
    _user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    _user32.OpenClipboard.restype = ctypes.c_bool
    _user32.EmptyClipboard.argtypes = []
    _user32.EmptyClipboard.restype = ctypes.c_bool
    _user32.CloseClipboard.argtypes = []
    _user32.CloseClipboard.restype = ctypes.c_bool
    _user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    _user32.SetClipboardData.restype = ctypes.c_void_p

    _kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    _kernel32.GlobalAlloc.restype = ctypes.c_void_p
    _kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalLock.restype = ctypes.c_void_p
    _kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalUnlock.restype = ctypes.c_bool
    _kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalFree.restype = ctypes.c_void_p
else:  # pragma: no cover
    _user32 = _kernel32 = None


def _open_clipboard() -> bool:
    """打开剪贴板；被占用时短重试。"""
    for _ in range(OPEN_RETRIES):
        if _user32.OpenClipboard(None):
            return True
        time.sleep(OPEN_RETRY_SLEEP)
    return False


def copy_text(text: str) -> bool:
    """把文本写入系统剪贴板。"""
    if not text:
        return False
    if _user32 is None:
        return False
    if not _open_clipboard():
        return False
    handle = None
    try:
        try:
            _user32.EmptyClipboard()
            size = (len(text) + 1) * 2
            handle = _kernel32.GlobalAlloc(GMEM_MOVEABLE, size)
            if not handle:
                return False
            ptr = _kernel32.GlobalLock(handle)
            if not ptr:
                return False
            try:
                ctypes.memmove(ptr, text.encode("utf-16-le") + b"\x00\x00", size)
            finally:
                _kernel32.GlobalUnlock(handle)
            if not _user32.SetClipboardData(CF_UNICODETEXT, handle):
                return False
            handle = None  # 所有权已交给系统
            return True
        finally:
            _user32.CloseClipboard()
    except Exception:
        return False
    finally:
        if handle:
            try:
                _kernel32.GlobalFree(handle)
            except Exception:
                pass


def _beep_worker(freq: int, duration: int) -> None:
    try:
        _kernel32.Beep(freq, duration)
    except Exception:
        pass


def beep(ok: bool = True) -> None:
    """命中提示音。

    kernel32.Beep 是同步阻塞的（120ms），不能在 Tk 主线程调用，
    否则命中瞬间界面会卡顿、预览冻结。放在独立守护线程里异步播放。
    """
    if _kernel32 is None:
        return
    try:
        freq, duration = (1200, 120) if ok else (600, 200)
        threading.Thread(
            target=_beep_worker, args=(freq, duration), daemon=True, name="Beep"
        ).start()
    except Exception:
        pass
