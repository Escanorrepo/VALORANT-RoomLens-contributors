# -*- coding: utf-8 -*-
"""剪贴板与提示音（Win32 API，不依赖第三方库）。"""
from __future__ import annotations

import ctypes
import sys

if sys.platform == "win32":
    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32
else:  # pragma: no cover
    _user32 = _kernel32 = None

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


def copy_text(text: str) -> bool:
    """把文本写入系统剪贴板。"""
    if not text:
        return False
    if _user32 is None:
        return False
    handle = None
    try:
        if not _user32.OpenClipboard(None):
            return False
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


def beep(ok: bool = True) -> None:
    """命中提示音。"""
    try:
        if ok:
            _kernel32.Beep(1200, 120) if _kernel32 else None
        else:
            _kernel32.Beep(600, 200) if _kernel32 else None
    except Exception:
        pass
