# -*- coding: utf-8 -*-
"""进程互斥：让安装器（AppMutex=RoomLensRunning）能可靠识别正在运行的实例。

升级时必须先关掉旧进程再覆盖 exe，否则文件占用会导致安装失败。
句柄需要在进程生命周期内一直持有，所以放在模块级变量里。
"""
from __future__ import annotations

_handle = None
MUTEX_NAME = "RoomLensRunning"


def hold(name: str = MUTEX_NAME) -> bool:
    """创建（或打开）命名互斥体；非 Windows 或失败时返回 False，不影响主流程。"""
    global _handle
    try:
        import ctypes
        _handle = ctypes.windll.kernel32.CreateMutexW(None, False, name)
        return bool(_handle)
    except Exception:
        _handle = None
        return False
