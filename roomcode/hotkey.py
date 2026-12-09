# -*- coding: utf-8 -*-
"""全局热键（Win32 RegisterHotKey），无需第三方库。"""
from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000

VK_MAP = {
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75,
    "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
}

HOTKEY_CHOICES = [f"F{i}" for i in range(1, 13)]


def hotkey_label(cfg) -> tuple[str, str]:
    """读取配置里的两个热键，非法值回退成 F6 / F7。"""
    toggle = str(cfg.get("hotkey_toggle_key") or "F6").upper()
    area = str(cfg.get("hotkey_area_key") or "F7").upper()
    if toggle not in HOTKEY_CHOICES:
        toggle = "F6"
    if area not in HOTKEY_CHOICES or area == toggle:
        area = "F7" if toggle != "F7" else "F8"
    return toggle, area


class GlobalHotkeys:
    """在独立线程注册并监听全局热键；回调在热键线程触发。"""

    def __init__(self):
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._registered: list[int] = []
        self._callback = None
        self._map: dict[int, str] = {}
        self._ready = threading.Event()
        self._failed: list[str] = []
        self._user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None

    def start(self, mapping: dict[str, str], callback) -> list[str]:
        """mapping: {热键名: 动作名}，例如 {'F6': 'toggle', 'F7': 'area'}。

        返回注册失败的热键名列表（通常是被其他程序占用）。注册在监听线程
        里完成，这里最多等 0.6 秒拿结果，供界面给出明确提示。
        """
        if self._user32 is None:
            return list(mapping.keys())
        self.stop()
        self._callback = callback
        self._map = {}
        self._failed = []
        self._ready.clear()
        self._stop.clear()

        self._thread = threading.Thread(
            target=self._loop, args=(dict(mapping),), daemon=True, name="HotkeyThread"
        )
        self._thread.start()
        self._ready.wait(0.6)
        return list(self._failed)

    def _loop(self, mapping: dict[str, str]) -> None:
        user32 = self._user32
        hk_ids = []
        try:
            for idx, (key, action) in enumerate(mapping.items(), start=1):
                vk = VK_MAP.get(key.upper())
                if not vk:
                    continue
                if user32.RegisterHotKey(None, idx, MOD_NOREPEAT, vk):
                    hk_ids.append(idx)
                    self._map[idx] = action
                else:
                    # 被其他程序（常见是游戏本体）占用，交给界面提示
                    self._failed.append(key)
            self._registered = hk_ids
            self._ready.set()

            msg = wintypes.MSG()
            while not self._stop.is_set():
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret == 0 or ret == -1:
                    break
                if msg.message == WM_HOTKEY:
                    action = self._map.get(int(msg.wParam))
                    if action and self._callback:
                        try:
                            self._callback(action)
                        except Exception:
                            pass
        finally:
            self._ready.set()
            for hk in hk_ids:
                try:
                    user32.UnregisterHotKey(None, hk)
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            try:
                # 唤醒 GetMessage
                tid = self._thread.native_id
                if tid:
                    self._user32.PostThreadMessageW(tid, 0x0012, 0, 0)
            except Exception:
                pass
            self._thread.join(timeout=1.0)
        self._thread = None
