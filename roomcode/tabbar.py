# -*- coding: utf-8 -*-
"""iOS 风格分段页签栏：胶囊按钮 + ease-out 颜色过渡。

设计参考 Apple Human Interface Guidelines 的 Segmented Control：
浅灰胶囊容器，选中段用主色填充，切换时按 ease-out 曲线平滑过渡。
"""
from __future__ import annotations

import customtkinter as ctk

TRACK = "#E9E9EB"
TEXT = "#000000"
ACCENT = "#007AFF"
ACCENT_HOVER = "#0066CC"
HOVER_LIGHT = "#DCDCE0"
FONT_UI = "Microsoft YaHei UI"


def _mix(c1: str, c2: str, t: float) -> str:
    """在两个 #RRGGBB 颜色之间插值，t∈[0,1]。"""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return f"#{r:02x}{g:02x}{b:02x}"


class SegmentedTabBar(ctk.CTkFrame):
    def __init__(self, master, items, command=None, seg_width=190, seg_height=48,
                 pad=6, radius=24):
        super().__init__(
            master,
            fg_color=TRACK,
            corner_radius=radius + pad,
            height=seg_height + pad * 2,
            width=seg_width * len(items) + pad * 2,
        )
        self._command = command
        self._index = 0
        self.pack_propagate(False)
        self.grid_propagate(False)

        self._buttons = []
        for i, name in enumerate(items):
            btn = ctk.CTkButton(
                self, text=name, width=seg_width, height=seg_height,
                corner_radius=radius,
                fg_color=ACCENT if i == 0 else TRACK,
                hover_color=ACCENT_HOVER if i == 0 else HOVER_LIGHT,
                text_color="#FFFFFF" if i == 0 else TEXT,
                font=ctk.CTkFont(FONT_UI, 18, "bold"),
                command=lambda i=i: self.select(i),
            )
            btn.place(x=pad + i * seg_width, y=pad)
            self._buttons.append(btn)

    def select(self, index: int, notify: bool = True) -> None:
        if not 0 <= index < len(self._buttons):
            return
        if index == self._index:
            return
        prev = self._index
        self._index = index
        for i, btn in enumerate(self._buttons):
            try:
                btn.configure(
                    text_color="#FFFFFF" if i == index else TEXT,
                    hover_color=ACCENT_HOVER if i == index else HOVER_LIGHT,
                )
            except Exception:
                pass
        self._animate_color(prev, index)
        if notify and self._command:
            try:
                self._command(index)
            except Exception:
                pass

    def _animate_color(self, prev: int, new: int) -> None:
        steps = 12

        def step(i: int = 0) -> None:
            if not self.winfo_exists():
                return
            if i >= steps:
                return
            t = (i + 1) / steps
            # ease-out cubic，接近 iOS 动效曲线
            p = 1 - (1 - t) ** 3
            try:
                self._buttons[prev].configure(fg_color=_mix(ACCENT, TRACK, p))
                self._buttons[new].configure(fg_color=_mix(TRACK, ACCENT, p))
            except Exception:
                return
            self.after(13, lambda: step(i + 1))

        step()
