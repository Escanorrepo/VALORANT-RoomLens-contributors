# -*- coding: utf-8 -*-
"""界面层：主窗口、屏幕区域选择器、设置窗口。"""
from __future__ import annotations

import ctypes
import json
import os
import platform
import queue
import re
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox
from typing import Callable

import customtkinter as ctk
from PIL import Image

from . import clipboard
from . import winhide
from . import __version__ as APP_VERSION
from .tabbar import SegmentedTabBar
from .config import APP_TITLE, Config, data_dir
from .extractor import STRICT_RE
from .hotkey import GlobalHotkeys
from .ocr_engine import engine_status, find_tesseract, prewarm_tesseract
from .update import DEFAULT_REPO, check_latest
from .worker import RecognitionWorker

# 配色（白 · 极简高级）
BG = "#F5F8FC"
CARD = "#FFFFFF"
CARD_2 = "#F2F2F7"
BORDER = "#E5E5EA"
TEXT = "#000000"
MUTED = "#000000"
FAINT = "#000000"
ACCENT = "#007AFF"
ACCENT_HOVER = "#0066CC"
OK = "#34C759"
OK_DIM = "#EAFBEF"
WARN = "#FF9500"
DANGER = "#FF3B30"
SOFT_BG = "#F2F2F7"
BTN_SOFT = "#FFFFFF"
BTN_SOFT_HOVER = "#F2F2F7"

FONT_UI = "Microsoft YaHei UI"
FONT_MONO = "Consolas"
FONT_EN = "Segoe UI"

# 引擎显示名 -> 内部键
ENGINE_LABELS = {
    "系统 OCR（最快）": "winocr",
    "Tesseract（兼容）": "tesseract",
    "RapidOCR（高精度）": "rapidocr",
}
ENGINE_KEYS_TO_LABEL = {v: k for k, v in ENGINE_LABELS.items()}

# 可自定义的全局热键候选
HOTKEY_CHOICES = [f"F{i}" for i in range(1, 13)]


def hotkey_label(cfg: Config) -> tuple[str, str]:
    """读取配置里的两个热键，非法值回退成 F6 / F7。"""
    toggle = str(cfg.get("hotkey_toggle_key") or "F6").upper()
    area = str(cfg.get("hotkey_area_key") or "F7").upper()
    if toggle not in HOTKEY_CHOICES:
        toggle = "F6"
    if area not in HOTKEY_CHOICES or area == toggle:
        area = "F7" if toggle != "F7" else "F8"
    return toggle, area

if hasattr(ctypes, "windll"):
    _user32 = ctypes.windll.user32
else:  # pragma: no cover
    _user32 = None


def virtual_screen() -> tuple[int, int, int, int]:
    """返回虚拟桌面 (x, y, w, h)，支持多显示器。"""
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
    mss 每轮截图都抛异常，界面只会一直刷"截图失败"。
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


_GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$")
DEFAULT_W, DEFAULT_H = 1180, 820


def _restore_geometry(root, cfg) -> None:
    """恢复上次关闭时的窗口位置与大小。

    拔掉副屏、换分辨率之后，旧坐标可能整块跑到屏幕外，用户会以为程序没启动；
    这里要求至少 200×80 落在虚拟桌面内，否则回退成居中。
    """
    vx, vy, vw, vh = virtual_screen()
    saved = str(cfg.get("window_geometry") or "").strip()
    match = _GEOMETRY_RE.match(saved)
    if match:
        w, h = int(match.group(1)), int(match.group(2))
        x, y = int(match.group(3)), int(match.group(4))
        if (
            w >= 900 and h >= 620
            and x + w - 200 >= vx and x + 200 <= vx + vw
            and y + h - 80 >= vy and y + 80 <= vy + vh
        ):
            root.geometry(f"{w}x{h}{x:+d}{y:+d}")
            return
    w, h = DEFAULT_W, DEFAULT_H
    root.geometry(f"{w}x{h}+{vx + max(0, (vw - w) // 2)}+{vy + max(0, (vh - h) // 2 - 20)}")


class ScreenSelector:
    """全屏半透明覆盖层，鼠标拖拽框选监控区域，ESC 取消。"""

    def __init__(self, parent: tk.Misc, on_done: Callable[[tuple[int, int, int, int] | None], None]):
        self.on_done = on_done
        self.start_x = 0
        self.start_y = 0
        self.rect_id = None
        self.text_id = None
        self.done = False

        vx, vy, vw, vh = virtual_screen()
        self.vx, self.vy = vx, vy

        self.top = tk.Toplevel(parent)
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.attributes("-alpha", 0.30)
        try:
            self.top.geometry(f"{vw}x{vh}+{vx}+{vy}")
        except Exception:
            self.top.geometry(f"{vw}x{vh}+0+0")

        self.canvas = tk.Canvas(self.top, bg="#8A919C", highlightthickness=0, cursor="cross")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(
            vw // 2, 60, text="按住左键拖拽框选监控区域，松开完成，按 ESC 取消",
            fill="#FFFFFF", font=(FONT_UI, 16), tags="hint",
        )

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.top.bind("<Escape>", self._cancel)
        self.top.bind("<Button-3>", self._cancel)
        self.top.protocol("WM_DELETE_WINDOW", self._cancel)

        self.top.focus_force()
        try:
            self.top.grab_set()
        except Exception:
            pass

    def _on_press(self, event) -> None:
        self.start_x, self.start_y = event.x, event.y
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, self.start_x, self.start_y,
            outline=ACCENT, width=3,
        )

    def _on_drag(self, event) -> None:
        if not self.rect_id:
            return
        self.canvas.coords(self.rect_id, self.start_x, self.start_y, event.x, event.y)
        w = abs(event.x - self.start_x)
        h = abs(event.y - self.start_y)
        x = min(self.start_x, event.x) + self.vx
        y = min(self.start_y, event.y) + self.vy
        label = f"X {x}   Y {y}   {w} x {h}"
        if self.text_id:
            self.canvas.itemconfigure(self.text_id, text=label)
        else:
            self.text_id = self.canvas.create_text(
                self.start_x + 8, max(12, self.start_y - 16), text=label,
                fill="#FBBF24", anchor="w", font=(FONT_MONO, 12),
            )

    def _on_release(self, event) -> None:
        w = abs(event.x - self.start_x)
        h = abs(event.y - self.start_y)
        if w < 6 or h < 6:
            self._cancel(None)
            return
        x = min(self.start_x, event.x) + self.vx
        y = min(self.start_y, event.y) + self.vy
        area = (int(x), int(y), int(w), int(h))
        self._finish(area)

    def _cancel(self, _event=None) -> None:
        self._finish(None)

    def _finish(self, area) -> None:
        if self.done:
            return
        self.done = True
        try:
            self.top.grab_release()
        except Exception:
            pass
        try:
            self.top.destroy()
        except Exception:
            pass
        try:
            self.on_done(area)
        except Exception:
            pass


class SettingsPanel(ctk.CTkFrame):
    """设置面板：直接嵌在「更多设置」页签里，不再是弹窗。"""

    def __init__(self, parent, cfg: Config, on_save: Callable[[], None]):
        super().__init__(parent, fg_color=BG)
        self.cfg = cfg
        self.on_save = on_save
        self.top = self  # 内部沿用 self.top.xxx 的写法

        title = ctk.CTkLabel(self, text="更多设置", font=ctk.CTkFont(FONT_UI, 24, "bold"), text_color=TEXT)
        title.pack(anchor="w", padx=24, pady=(4, 4))
        sub = ctk.CTkLabel(
            self, text="所有设置只保存在本机，不会上传；修改后即时生效。",
            font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED,
        )
        sub.pack(anchor="w", padx=24, pady=(0, 10))

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.body = body

        # ── 分组：识别引擎
        g1 = self._section(body, "识别引擎")
        row = self._row(g1, "识别引擎")
        self.engine_var = tk.StringVar(value=ENGINE_KEYS_TO_LABEL.get(cfg.get("engine"), "系统 OCR（最快）"))
        ctk.CTkOptionMenu(
            row, values=list(ENGINE_LABELS.keys()), variable=self.engine_var,
            width=190, height=32, fg_color=CARD_2, button_color=CARD_2,
            button_hover_color=BORDER, dropdown_fg_color=CARD, text_color=TEXT,
            font=ctk.CTkFont(FONT_UI, 16),
        ).pack(side="right")
        hint = ctk.CTkLabel(
            g1, text="系统 OCR：进程内调用，约 0.015 秒/次，最快；Tesseract：约 0.25 秒/次，兼容性好；RapidOCR：最准但约 1 秒/次。",
            font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED, wraplength=470, justify="left",
        )
        hint.pack(anchor="w", pady=(2, 6))

        # 复核
        self.var_verify = tk.BooleanVar(value=bool(cfg.get("verify_enabled")))
        self._switch(g1, "命中后用 Tesseract 复核", "只在识别到候选码时多花 0.25 秒做一次严格校验，几乎不影响整体速度，但能大幅降低误识别", self.var_verify)

        # 间隔
        self.interval_label, self.interval_slider = self._slider(g1, "扫描间隔", 50, 1000, cfg.get("interval_ms"), "ms")
        # 放大（仅 Tesseract 生效；系统 OCR 按区域面积自动选倍数）
        self.scale_label, self.scale_slider = self._slider(
            g1, "图像放大倍数（仅 Tesseract 引擎）", 1, 5, cfg.get("scale"), "x"
        )
        ctk.CTkLabel(
            g1,
            text="系统 OCR 会按区域面积自动缩放，这一项对它不生效；只有 Tesseract 使用这里的倍数。",
            font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED, wraplength=470, justify="left",
        ).pack(anchor="w", pady=(2, 0))

        # 开关组
        self.var_multi = tk.BooleanVar(value=bool(cfg.get("preprocess")))
        self._switch(g1, "多套预处理（反色 / 二值化）", "深色背景、彩色字体时更稳，略微增加耗时", self.var_multi)

        self.var_fuzzy = tk.BooleanVar(value=bool(cfg.get("fuzzy_mode")))
        self._switch(g1, "模糊字符纠错", "自动把 0/O、1/I、5/S、8/B、4/G 互转修正", self.var_fuzzy)

        # ── 分组：快捷键
        g2 = self._section(body, "快捷键")
        self.var_hotkey = tk.BooleanVar(value=bool(cfg.get("hotkey_toggle")))
        self._switch(g2, "启用全局热键", "在任何窗口都生效（游戏无边框全屏也有效）", self.var_hotkey)

        hk_now = hotkey_label(cfg)
        row_hk1 = self._row(g2, "开始 / 停止 热键")
        self.hk_toggle_var = tk.StringVar(value=hk_now[0])
        ctk.CTkOptionMenu(
            row_hk1, values=HOTKEY_CHOICES, variable=self.hk_toggle_var,
            width=110, height=32, fg_color=CARD_2, button_color=CARD_2,
            button_hover_color=BORDER, dropdown_fg_color=CARD, text_color=TEXT,
            font=ctk.CTkFont(FONT_UI, 16),
        ).pack(side="right")

        row_hk2 = self._row(g2, "框选区域 热键")
        self.hk_area_var = tk.StringVar(value=hk_now[1])
        ctk.CTkOptionMenu(
            row_hk2, values=HOTKEY_CHOICES, variable=self.hk_area_var,
            width=110, height=32, fg_color=CARD_2, button_color=CARD_2,
            button_hover_color=BORDER, dropdown_fg_color=CARD, text_color=TEXT,
            font=ctk.CTkFont(FONT_UI, 16),
        ).pack(side="right")

        ctk.CTkLabel(
            g2,
            text="默认 F6 / F7。若底栏提示“已被其他程序占用”，换一个 F1~F12 再保存即可，两个动作不能用同一个键。",
            font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED, wraplength=470, justify="left",
        ).pack(anchor="w", pady=(6, 0))
        self.hk_warn = ctk.CTkLabel(
            g2, text="", font=ctk.CTkFont(FONT_UI, 15, "bold"), text_color=DANGER,
        )
        self.hk_warn.pack(anchor="w", pady=(4, 0))

        # ── 分组：使用行为
        g3 = self._section(body, "使用行为")
        self.var_copy = tk.BooleanVar(value=bool(cfg.get("auto_copy")))
        self._switch(g3, "命中后自动复制", "识别到房间码后写入剪贴板", self.var_copy)

        self.var_sound = tk.BooleanVar(value=bool(cfg.get("play_sound")))
        self._switch(g3, "命中提示音", "发出一声短提示音", self.var_sound)

        self.var_capture = tk.BooleanVar(value=bool(cfg.get("hide_from_capture", True)))
        self.sw_capture = self._switch(
            g3, "对截图 / 录屏隐藏本窗口",
            "开启后本窗口不会被截屏拍到，避免把自己的界面认成房间码；代价是系统截图、录屏、直播里也看不到它，要录演示时关掉即可。",
            self.var_capture,
            wraplength=700,
        )
        if not winhide.supported():
            self.var_capture.set(False)
            try:
                self.sw_capture.configure(state="disabled")
            except Exception:
                pass
            ctk.CTkLabel(
                g3,
                text="当前系统不支持这一项（需要 Windows 10 2004 及以上），已自动关闭。",
                font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED, wraplength=470, justify="left",
            ).pack(anchor="w", pady=(2, 0))

        self.var_update = tk.BooleanVar(value=bool(cfg.get("check_update")))
        self._switch(g3, "启动时检查新版本", "只向 GitHub 发一个只读请求，不收集任何信息；不需要可以关掉", self.var_update)

        # 自动停止
        row3 = self._row(g3, "命中后自动停止")
        self.stop_entry = ctk.CTkEntry(
            row3, width=90, height=32, fg_color=CARD_2, border_color=BORDER,
            font=ctk.CTkFont(FONT_MONO, 16),
        )
        self.stop_entry.insert(0, str(cfg.get("auto_stop_after")))
        self.stop_entry.pack(side="right")
        ctk.CTkLabel(row3, text="秒（0 表示不停止）", font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED).pack(side="right", padx=(0, 8))

        # 连续确认
        row4 = self._row(g3, "连续确认帧数")
        self.confirm_entry = ctk.CTkEntry(
            row4, width=90, height=32, fg_color=CARD_2, border_color=BORDER,
            font=ctk.CTkFont(FONT_MONO, 16),
        )
        self.confirm_entry.insert(0, str(cfg.get("confirm_frames")))
        self.confirm_entry.pack(side="right")
        ctk.CTkLabel(row4, text="帧（1 = 立即确认）", font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED).pack(side="right", padx=(0, 8))

        # ── 分组：高级
        g4 = self._section(body, "高级")
        row5 = self._row(g4, "Tesseract 路径")
        btn_browse = ctk.CTkButton(
            row5, text="浏览", width=64, height=32, fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER,
            text_color=TEXT, border_width=1, border_color=BORDER,
            font=ctk.CTkFont(FONT_UI, 15), command=self._browse_tesseract,
        )
        btn_browse.pack(side="right")
        self.tess_entry = ctk.CTkEntry(
            row5, width=250, height=32, fg_color=CARD_2, border_color=BORDER,
            font=ctk.CTkFont(FONT_UI, 15), placeholder_text="留空自动探测",
        )
        self.tess_entry.insert(0, cfg.get("tesseract_path") or "")
        self.tess_entry.pack(side="right", padx=(0, 8))

        # ── 分组：排障
        g5 = self._section(body, "排障")
        ctk.CTkLabel(
            g5, text="识别不准、热键没反应、启动失败时，把诊断信息贴到 Issue 里最快。",
            font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED, wraplength=470, justify="left",
        ).pack(anchor="w", pady=(2, 8))
        diag = ctk.CTkFrame(g5, fg_color="transparent")
        diag.pack(fill="x")
        self.diag_btn = ctk.CTkButton(
            diag, text="复制诊断信息", width=130, height=36, corner_radius=18,
            fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER, text_color=TEXT,
            border_width=1, border_color=BORDER, font=ctk.CTkFont(FONT_UI, 15),
            command=self._copy_diag,
        )
        self.diag_btn.pack(side="left")
        ctk.CTkButton(
            diag, text="打开日志文件夹", width=140, height=36, corner_radius=18,
            fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER, text_color=TEXT,
            border_width=1, border_color=BORDER, font=ctk.CTkFont(FONT_UI, 15),
            command=self._open_logs,
        ).pack(side="left", padx=(10, 0))

        # 底部按钮
        footer = ctk.CTkFrame(self.top, fg_color="transparent")
        footer.pack(fill="x", padx=24, pady=(6, 12))
        self.save_btn = ctk.CTkButton(
            footer, text="保存设置", height=42, width=150, corner_radius=21,
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#FFFFFF", font=ctk.CTkFont(FONT_UI, 17, "bold"), command=self._save,
        )
        self.save_btn.pack(side="right")

    def _open_logs(self) -> None:
        """打开日志/配置所在目录。"""
        try:
            os.startfile(str(data_dir()))
        except Exception:
            messagebox.showinfo("RoomLens", f"日志目录：{data_dir()}")

    def _copy_diag(self) -> None:
        """把版本、引擎、区域、日志尾部拼成一段文本放进剪贴板，用户直接贴给作者。"""
        lines = [
            f"{APP_TITLE} v{APP_VERSION} 诊断信息",
            f"时间：{time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"系统：{platform.platform()}  {platform.machine()}",
            f"Python：{sys.version.split()[0]}  frozen={getattr(sys, 'frozen', False)}",
        ]
        for key in ("winocr", "tesseract"):
            try:
                ok, desc = engine_status(key, self.cfg.get("tesseract_path") or "")
                lines.append(f"引擎 {key}：{'就绪' if ok else '不可用'} | {desc}")
            except Exception as e:
                lines.append(f"引擎 {key}：检测失败 {e}")
        try:
            lines.append(f"Tesseract 路径：{find_tesseract(self.cfg.get('tesseract_path') or '')}")
        except Exception:
            pass
        lines.append(f"监控区域：{self.cfg.area}")
        lines.append(f"扫描间隔：{self.cfg.get('interval_ms')} ms")
        try:
            lines.append(f"窗口隐藏：{winhide.state_text(self.top)}")
        except Exception:
            pass
        lines.append(f"配置目录：{data_dir()}")
        try:
            cfg_tail = json.dumps(self.cfg.data, ensure_ascii=False)[:600]
            lines.append(f"配置：{cfg_tail}")
        except Exception:
            pass
        try:
            log = data_dir() / "app.log"
            if log.is_file():
                tail = log.read_text(encoding="utf-8", errors="ignore").strip().splitlines()[-20:]
                lines.append("日志尾部：")
                lines.extend(tail)
            else:
                lines.append("日志：无 app.log")
        except Exception as e:
            lines.append(f"日志读取失败：{e}")

        ok = clipboard.copy_text("\n".join(lines))
        if ok:
            self.diag_btn.configure(text="已复制到剪贴板")
            self.top.after(1600, lambda: self.diag_btn.configure(text="复制诊断信息"))
        else:
            messagebox.showwarning("RoomLens", "复制失败，剪贴板可能被其他程序占用，请重试。")

    def _section(self, parent, title: str):
        """设置分组：灰色小标题 + 白色圆角卡片。"""
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="x", padx=10, pady=(12, 0))
        ctk.CTkLabel(
            wrap, text=title, font=ctk.CTkFont(FONT_UI, 15, "bold"), text_color=MUTED,
        ).pack(anchor="w", padx=6, pady=(0, 6))
        card = ctk.CTkFrame(wrap, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=(12, 14))
        return inner

    # ---- 小组件 ----
    def _row(self, parent, label: str):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(FONT_UI, 17), text_color=TEXT).pack(side="left")
        return frame

    def _slider(self, parent, label, frm, to, value, unit):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=12, pady=(14, 0))
        ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(FONT_UI, 17), text_color=TEXT).pack(side="left")

        value_label = ctk.CTkLabel(
            frame, text=f"{int(value)}{unit}", font=ctk.CTkFont(FONT_MONO, 16), text_color=MUTED, width=70,
        )
        value_label.pack(side="right")

        slider = ctk.CTkSlider(
            parent, from_=frm, to=to, number_of_steps=int(to - frm),
            height=18, fg_color=BORDER, progress_color=ACCENT, button_color=ACCENT,
            button_hover_color=ACCENT_HOVER,
        )
        slider.set(int(value))
        slider.pack(fill="x", padx=12, pady=(6, 0))

        def _update(v):
            value_label.configure(text=f"{int(round(v))}{unit}")

        slider.configure(command=_update)

        holder = ctk.CTkFrame(parent, fg_color="transparent", height=1)
        holder.pack()
        return value_label, slider

    def _switch(self, parent, title: str, desc: str, var, wraplength: int = 0):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=12, pady=(12, 0))
        left = ctk.CTkFrame(frame, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(left, text=title, font=ctk.CTkFont(FONT_UI, 17), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(
            left, text=desc, font=ctk.CTkFont(FONT_UI, 15), text_color=MUTED,
            wraplength=wraplength, justify="left",
        ).pack(anchor="w")
        sw = ctk.CTkSwitch(
            frame, text="", variable=var, width=44, switch_width=44, switch_height=22,
            progress_color=ACCENT, button_color=ACCENT, fg_color=BORDER,
        )
        sw.pack(side="right")
        return sw

    def _browse_tesseract(self) -> None:
        path = filedialog.askopenfilename(
            title="选择 tesseract.exe", filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")]
        )
        if path:
            self.tess_entry.delete(0, "end")
            self.tess_entry.insert(0, path)

    def _save(self) -> None:
        cfg = self.cfg
        cfg.set("engine", ENGINE_LABELS.get(self.engine_var.get(), "winocr"))
        cfg.set("interval_ms", int(round(self.interval_slider.get())))
        cfg.set("scale", int(round(self.scale_slider.get())))
        cfg.set("preprocess", bool(self.var_multi.get()))
        cfg.set("verify_enabled", bool(self.var_verify.get()))
        cfg.set("fuzzy_mode", bool(self.var_fuzzy.get()))
        cfg.set("auto_copy", bool(self.var_copy.get()))
        cfg.set("play_sound", bool(self.var_sound.get()))
        cfg.set("hide_from_capture", bool(self.var_capture.get()))
        cfg.set("hotkey_toggle", bool(self.var_hotkey.get()))
        toggle_key = str(self.hk_toggle_var.get()).upper()
        area_key = str(self.hk_area_var.get()).upper()
        if toggle_key not in HOTKEY_CHOICES or area_key not in HOTKEY_CHOICES:
            toggle_key, area_key = "F6", "F7"
        if toggle_key == area_key:
            try:
                self.hk_warn.configure(text="开始/停止 和 框选区域 不能用同一个键，请换一个再保存。")
            except Exception:
                pass
            return
        cfg.set("hotkey_toggle_key", toggle_key)
        cfg.set("hotkey_area_key", area_key)
        try:
            self.hk_warn.configure(text="")
        except Exception:
            pass
        cfg.set("check_update", bool(self.var_update.get()))
        try:
            cfg.set("auto_stop_after", max(0, int(self.stop_entry.get() or 0)))
        except Exception:
            cfg.set("auto_stop_after", 0)
        try:
            cfg.set("confirm_frames", max(1, min(5, int(self.confirm_entry.get() or 1))))
        except Exception:
            cfg.set("confirm_frames", 1)
        cfg.set("tesseract_path", self.tess_entry.get().strip())
        cfg.save()
        try:
            self.on_save()
        except Exception:
            pass
        # 面板不消失，只在按钮上给个反馈
        try:
            self.save_btn.configure(text="已保存 ✓")
            self.after(1400, lambda: self.save_btn.configure(text="保存设置"))
        except Exception:
            pass


class MainWindow:
    def __init__(self, cfg: Config | None = None, skip_disclaimer: bool = False):
        self.cfg = cfg or Config()
        ctk.set_appearance_mode("light")

        self.root = ctk.CTk()
        self.root.title(APP_TITLE)
        self.root.minsize(1100, 760)
        _restore_geometry(self.root, self.cfg)
        self.root.configure(fg_color=BG)

        self.worker: RecognitionWorker | None = None
        self.running = False
        self.hotkeys = GlobalHotkeys()
        self.hk_toggle, self.hk_area = hotkey_label(self.cfg)

        self.code_queue: queue.Queue[str] = queue.Queue()
        self.status_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self.correction_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self._preview_latest: Image.Image | None = None
        self._last_preview_ts = 0.0
        self._scan_cache = (0, 0.0)
        self._scan_text = ""

        self._build_ui()
        self._bind_events()
        self._refresh_engine_hint()
        self.root.after(200, self._refresh_preview_once)
        self._pump()
        self._check_update_async()
        # 后台把自带的 Tesseract 解压好，别让第一次命中承担 1~3 秒的解压
        try:
            prewarm_tesseract()
        except Exception:
            pass

        self._need_disclaimer = (
            False if skip_disclaimer
            else not bool(self.cfg.get("disclaimer_accepted", False))
        )

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # 等窗口映射完成再设：hwnd 到首帧事件循环之后才稳定
        self._capture_hide_ok = False
        self.root.after(60, self._apply_capture_hide)

    def _apply_capture_hide(self, notify: bool = False) -> bool:
        """按配置设置「窗口对截屏不可见」，返回是否达成了期望状态。"""
        want = bool(self.cfg.get("hide_from_capture", True))
        if want and not winhide.supported():
            want = False
        ok = winhide.set_hidden(self.root, want)
        self._capture_hide_ok = ok
        if notify and want and not ok:
            try:
                messagebox.showwarning(
                    APP_TITLE,
                    "窗口隐藏没有设置成功。\n\n这一项需要 Windows 10 2004 及以上；"
                    "请确认系统版本，或在设置里把它关掉。",
                )
            except Exception:
                pass
        return True if not want else ok

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(2, weight=1)

        # 顶栏
        header = ctk.CTkFrame(self.root, fg_color="transparent", height=72)
        header.grid(row=0, column=0, sticky="ew", padx=32, pady=(22, 6))
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header, text=APP_TITLE, font=ctk.CTkFont(FONT_EN, 36, "bold"), text_color=TEXT,
        ).grid(row=0, column=0, sticky="w")

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=2, sticky="e")

        self.status_pill = ctk.CTkLabel(
            right, text="●  就绪", font=ctk.CTkFont(FONT_UI, 15, "bold"),
            text_color=OK, height=28,
        )
        self.status_pill.pack(side="right")

        self.engine_pill = ctk.CTkLabel(
            right, text="系统 OCR", font=ctk.CTkFont(FONT_UI, 15),
            text_color=FAINT, height=28,
        )
        self.engine_pill.pack(side="right", padx=(0, 18))

        # 版本提示：默认隐藏，检测到新版本才显示（排在右侧控件左边）
        self._update_page = ""
        self.update_hint = ctk.CTkLabel(
            right, text="", font=ctk.CTkFont(FONT_UI, 15, "bold"),
            text_color=ACCENT, cursor="hand2",
        )
        self.update_hint.bind("<Button-1>", self._open_update_page)

        # 页签栏：识别 / 关于 / 更多设置（iOS 分段控件，滑块动画）
        self.tabbar = SegmentedTabBar(
            self.root, ["识别", "关于", "更多设置"], seg_width=172, command=self._switch_page
        )
        self.tabbar.grid(row=1, column=0, sticky="w", padx=32, pady=(0, 12))

        self.pages = ctk.CTkFrame(self.root, fg_color="transparent")
        self.pages.grid(row=2, column=0, sticky="nsew", padx=32, pady=(0, 10))
        self.pages.grid_rowconfigure(0, weight=1)
        self.pages.grid_columnconfigure(0, weight=1)

        self.page_main = ctk.CTkFrame(self.pages, fg_color="transparent")
        self.page_main.grid(row=0, column=0, sticky="nsew")
        self.page_about = ctk.CTkFrame(self.pages, fg_color="transparent")
        self.page_about.grid(row=0, column=0, sticky="nsew")
        self.page_about.grid_remove()
        self.page_settings = ctk.CTkFrame(self.pages, fg_color="transparent")
        self.page_settings.grid(row=0, column=0, sticky="nsew")
        self.page_settings.grid_remove()

        self._build_about_tab(self.page_about)
        self.settings_panel = SettingsPanel(self.page_settings, self.cfg, self._on_settings_saved)
        self.settings_panel.pack(fill="both", expand=True)

        # 主体（放在「识别」页）
        body = ctk.CTkFrame(self.page_main, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=0, minsize=356)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        # --- 左：监控区域卡片 ---
        card_area = self._card(left, "监控区域")
        card_area.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        inner = ctk.CTkFrame(card_area, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=(6, 20))

        self.preview_label = ctk.CTkLabel(
            inner, text="尚未框选",
            font=ctk.CTkFont(FONT_UI, 14), text_color=FAINT,
            fg_color=SOFT_BG, corner_radius=14, width=300, height=82,
        )
        self.preview_label.pack(fill="x", pady=(0, 12))

        self.area_label = ctk.CTkLabel(
            inner, text=self._area_text(), font=ctk.CTkFont(FONT_MONO, 15), text_color=MUTED,
        )
        self.area_label.pack(fill="x", pady=(0, 12))

        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack(fill="x")
        self._secondary_btn(btn_row, "框选区域", self.select_area, height=34).pack(
            side="left", expand=True, fill="x", padx=(0, 5))
        self._secondary_btn(btn_row, "手动输入", self._manual_area, height=34).pack(
            side="left", expand=True, fill="x", padx=(5, 0))

        # --- 左：快速参数卡片 ---
        card_cfg = self._card(left, "识别节奏")
        card_cfg.grid(row=1, column=0, sticky="nsew")
        inner2 = ctk.CTkFrame(card_cfg, fg_color="transparent")
        inner2.pack(fill="x", padx=20, pady=(6, 20))

        self.engine_desc = ctk.CTkLabel(
            inner2, text="引擎检查中…", font=ctk.CTkFont(FONT_UI, 14), text_color=MUTED,
            anchor="w", wraplength=300, justify="left",
        )
        self.engine_desc.pack(fill="x", pady=(0, 14))

        interval_row = ctk.CTkFrame(inner2, fg_color="transparent")
        interval_row.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            interval_row, text="扫描间隔", font=ctk.CTkFont(FONT_UI, 15), text_color=TEXT,
        ).pack(side="left")
        self.interval_show = ctk.CTkLabel(
            interval_row, text=f"{self.cfg.get('interval_ms')} ms", font=ctk.CTkFont(FONT_MONO, 14), text_color=MUTED,
        )
        self.interval_show.pack(side="right")

        self.interval_slider = ctk.CTkSlider(
            inner2, from_=50, to=1000, number_of_steps=190, height=14,
            fg_color=BORDER, progress_color=ACCENT, button_color=ACCENT, button_hover_color="#374151",
            command=self._on_interval,
        )
        self.interval_slider.set(int(self.cfg.get("interval_ms")))
        self.interval_slider.pack(fill="x", pady=(0, 14))

        self._secondary_btn(inner2, "更多设置", self.open_settings, height=32, font_size=12).pack(fill="x")

        # --- 右：结果卡片 ---
        card_result = self._card(right, "识别结果")
        card_result.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        inner3 = ctk.CTkFrame(card_result, fg_color="transparent")
        inner3.pack(fill="both", expand=True, padx=20, pady=(6, 20))

        self.code_label = ctk.CTkLabel(
            inner3, text="------", font=ctk.CTkFont(FONT_MONO, 58, "bold"), text_color="#CBD1DA",
            fg_color=SOFT_BG, corner_radius=18, height=150,
        )
        self.code_label.pack(fill="x")

        self.result_hint = ctk.CTkLabel(
            inner3, text="等待开始识别", font=ctk.CTkFont(FONT_UI, 14), text_color=MUTED, anchor="w",
        )
        self.result_hint.pack(fill="x", pady=(10, 12))

        act_row = ctk.CTkFrame(inner3, fg_color="transparent")
        act_row.pack(fill="x")
        self.copy_btn = self._secondary_btn(act_row, "复制结果", self.copy_last, height=32, width=104, font_size=12)
        self.copy_btn.pack(side="left")
        self.copy_btn.configure(state="disabled")
        self.scan_label = ctk.CTkLabel(
            act_row, text="扫描 0 次 · 单轮 0 ms", font=ctk.CTkFont(FONT_MONO, 14), text_color=FAINT,
        )
        self.scan_label.pack(side="right")

        # --- 右：历史卡片 ---
        card_hist = self._card(right, "识别历史")
        card_hist.grid(row=1, column=0, sticky="nsew")
        hist_head = ctk.CTkFrame(card_hist, fg_color="transparent")
        hist_head.pack(fill="x", padx=20, pady=(20, 0))
        ctk.CTkLabel(
            hist_head, text="本次运行命中的房间码", font=ctk.CTkFont(FONT_UI, 14), text_color=MUTED,
        ).pack(side="left")
        self._secondary_btn(hist_head, "清空", self.clear_history, height=32, width=76, font_size=14).pack(side="right")

        self.history_frame = ctk.CTkScrollableFrame(card_hist, fg_color=SOFT_BG, corner_radius=14)
        self.history_frame.pack(fill="both", expand=True, padx=20, pady=(10, 20))
        self.history_empty = ctk.CTkLabel(
            self.history_frame, text="暂无记录",
            font=ctk.CTkFont(FONT_UI, 14), text_color=FAINT,
        )
        self.history_empty.pack(pady=44)

        # 底栏
        footer = ctk.CTkFrame(self.root, fg_color="transparent")
        self.footer = footer
        footer.grid(row=3, column=0, sticky="ew", padx=32, pady=(0, 22))
        footer.grid_columnconfigure(0, weight=1)

        self.main_btn = ctk.CTkButton(
            footer, text=f"开始识别  {self.hk_toggle}", height=46, width=206, corner_radius=23,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, font=ctk.CTkFont(FONT_UI, 17, "bold"),
            text_color="#FFFFFF", command=self.toggle_running,
        )
        self.main_btn.grid(row=0, column=0, sticky="w")

        self.footer_hint = ctk.CTkLabel(
            footer, text=self._hotkey_hint_text(), font=ctk.CTkFont(FONT_UI, 14), text_color=MUTED,
        )
        self.footer_hint.grid(row=0, column=1, sticky="e")

    def _hotkey_hint_text(self) -> str:
        return f"{self.hk_toggle}  开始 / 停止      {self.hk_area}  框选区域"

    def _build_about_tab(self, parent) -> None:
        """「关于」页：版本、开源信息与免责声明全文。"""
        try:
            from . import disclaimer as _dis
        except Exception:
            _dis = None

        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="both", expand=True, padx=6, pady=(2, 4))
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(wrap, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(
            head, text=f"{APP_TITLE}  v{APP_VERSION}",
            font=ctk.CTkFont(FONT_EN, 22, "bold"), text_color=TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            head,
            text="屏幕房间码识别 · Windows 10 / 11 · 开源免费 · MIT License",
            font=ctk.CTkFont(FONT_UI, 14), text_color=MUTED, justify="left", anchor="w",
        ).pack(anchor="w", pady=(4, 0))
        ctk.CTkLabel(
            head,
            text="作者：Escanorrepo    github.com/Escanorrepo/VALORANT-RoomLens-contributors",
            font=ctk.CTkFont(FONT_UI, 14), text_color=MUTED, justify="left", anchor="w",
        ).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            head,
            text="本项目目前完全免费开源，禁止任何形式的盗卖、转售或付费代下载牟利；若你是花钱买到的，说明你被骗了。",
            font=ctk.CTkFont(FONT_UI, 14, "bold"), text_color=DANGER,
            justify="left", anchor="w",
        ).pack(anchor="w", pady=(4, 0))

        card = ctk.CTkFrame(wrap, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        card.grid(row=1, column=0, sticky="nsew")
        head2 = ctk.CTkFrame(card, fg_color="transparent")
        head2.pack(fill="x", padx=20, pady=(14, 0))
        ctk.CTkLabel(
            head2, text="使用前须知 · 免责声明",
            font=ctk.CTkFont(FONT_UI, 15, "bold"), text_color=DANGER,
        ).pack(side="left")

        box = ctk.CTkTextbox(
            card, fg_color=SOFT_BG, border_width=0, corner_radius=14,
            wrap="word", font=ctk.CTkFont(FONT_UI, 15), text_color=TEXT,
        )
        box.pack(fill="both", expand=True, padx=20, pady=(10, 16))
        box.insert("1.0", _dis.DISCLAIMER_TEXT if _dis else "免责声明文本不可用")
        box.configure(state="disabled")

    def _switch_page(self, index: int) -> None:
        """分段页签切换页面：识别 / 关于 / 更多设置。"""
        pages = (self.page_main, self.page_about, self.page_settings)
        for i, page in enumerate(pages):
            if i == index:
                page.grid()
            else:
                page.grid_remove()
        # 底栏的开始按钮和热键提示只属于「识别」页
        try:
            if index == 0:
                self.footer.grid()
            else:
                self.footer.grid_remove()
        except Exception:
            pass
        # 每次进设置页都从顶部开始，别停在上次滚到的位置
        if index == 2:
            try:
                self.settings_panel.body._parent_canvas.yview_moveto(0.0)
            except Exception:
                pass

    def _open_repo(self) -> None:
        try:
            webbrowser.open("https://github.com/" + DEFAULT_REPO)
        except Exception:
            pass

    def _card(self, parent, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(18, 0))
        ctk.CTkLabel(head, text=title, font=ctk.CTkFont(FONT_UI, 15, "bold"), text_color=MUTED).pack(side="left")
        return card

    def _secondary_btn(self, parent, text: str, command, height: int = 34, width: int = 0,
                       font_size: int = 12, bold: bool = False) -> ctk.CTkButton:
        """统一的次要按钮样式（白底、细边框、深色字）。"""
        weight = "bold" if bold else "normal"
        return ctk.CTkButton(
            parent, text=text, command=command, height=height, width=width,
            corner_radius=12, fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER,
            text_color=TEXT, border_width=1, border_color=BORDER,
            font=ctk.CTkFont(FONT_UI, font_size, weight),
        )

    # ------------------------------------------------------------------ 事件
    def _bind_events(self) -> None:
        self.root.bind(f"<{self.hk_toggle}>", lambda e: self.toggle_running())
        self.root.bind(f"<{self.hk_area}>", lambda e: self.select_area())
        if self.cfg.get("hotkey_toggle"):
            self._bind_hotkeys()

    def _bind_hotkeys(self) -> None:
        """注册全局热键；被别的程序占用时在底栏明确提示，而不是静默失效。"""
        try:
            failed = self.hotkeys.start(
                {self.hk_toggle: "toggle", self.hk_area: "area"}, callback=self._on_hotkey
            )
        except Exception:
            return
        if failed:
            try:
                self.footer_hint.configure(
                    text=f"{' / '.join(failed)} 已被其他程序占用，可在设置里换一个键",
                    text_color=WARN,
                )
            except Exception:
                pass
        else:
            try:
                self.footer_hint.configure(text=self._hotkey_hint_text(), text_color=MUTED)
            except Exception:
                pass

    def _on_hotkey(self, action: str) -> None:
        if action == "toggle":
            self.status_queue.put(("__toggle__", "hotkey"))
        elif action == "area":
            self.status_queue.put(("__area__", "hotkey"))

    def _pump(self) -> None:
        try:
            while True:
                code = self.code_queue.get_nowait()
                self._handle_code(code)
        except queue.Empty:
            pass
        try:
            while True:
                old, new = self.correction_queue.get_nowait()
                self._handle_correction(old, new)
        except queue.Empty:
            pass
        try:
            while True:
                msg, level = self.status_queue.get_nowait()
                if msg == "__toggle__":
                    self.toggle_running()
                    continue
                if msg == "__area__":
                    self.select_area()
                    continue
                if msg.startswith("__update__"):
                    self._show_update(msg[len("__update__"):], level)
                    continue
                self._handle_status(msg, level)
        except queue.Empty:
            pass

        # 预览刷新：只取最新一帧，并限速 5fps。每 80ms 重建一次 CTkImage
        # 既浪费 CPU，也让 Tk 事件队列变长。
        now = time.time()
        if self._preview_latest is not None and now - self._last_preview_ts >= 0.2:
            frame = self._preview_latest
            self._preview_latest = None
            self._last_preview_ts = now
            try:
                self._update_preview(frame)
            except Exception:
                pass

        # 扫描计数
        count, cost = self._scan_cache
        if self.running:
            text = f"扫描 {count} 次 · 单轮 {int(cost)} ms"
            if text != self._scan_text:
                self._scan_text = text
                self.scan_label.configure(text=text)

        # 运行中 80ms 刷新一次；空闲时降到 250ms，减少无谓的唤醒
        self.root.after(80 if self.running else 250, self._pump)

    # ------------------------------------------------------------------ 更新
    def _check_update_async(self) -> None:
        """启动时后台查一次最新版本；失败静默，不阻塞界面。"""
        if not self.cfg.get("check_update"):
            return
        repo = str(self.cfg.get("update_repo") or DEFAULT_REPO or "").strip()
        if "/" not in repo:
            return

        def _run() -> None:
            result = check_latest(repo)
            if result:
                version, page = result
                self.status_queue.put((f"__update__{version}", page))

        try:
            threading.Thread(target=_run, daemon=True, name="UpdateCheck").start()
        except Exception:
            pass

    def _show_update(self, version: str, page: str) -> None:
        self._update_page = page
        try:
            self.update_hint.configure(text=f"↑ 新版本 {version}")
            self.update_hint.pack(side="right", padx=(0, 16))
        except Exception:
            pass

    def _open_update_page(self, _event=None) -> None:
        if self._update_page:
            try:
                webbrowser.open(self._update_page)
            except Exception:
                pass

    def _handle_status(self, message: str, level: str) -> None:
        try:
            if level == "error":
                self.result_hint.configure(text=message, text_color=DANGER)
            elif level == "ok":
                self.result_hint.configure(text=message, text_color=OK)
            elif level == "idle":
                if not self.running:
                    self.result_hint.configure(text=message, text_color=MUTED)
            else:
                self.result_hint.configure(text=message, text_color=MUTED)
        except Exception:
            pass

    def _handle_code(self, code: str) -> None:
        self.code_label.configure(text=code, text_color=OK)
        self.last_code = code
        self.copy_btn.configure(state="normal")
        self._add_history(code)
        auto_copy = bool(self.cfg.get("auto_copy"))
        if auto_copy:
            ok = clipboard.copy_text(code)
            self.result_hint.configure(
                text=f"已复制到剪贴板（{time.strftime('%H:%M:%S')}）" if ok else "识别成功，但复制失败",
                text_color=OK if ok else WARN,
            )
        else:
            self.result_hint.configure(text=f"识别成功（{time.strftime('%H:%M:%S')}）", text_color=OK)
        if self.cfg.get("play_sound"):
            clipboard.beep(True)

    def _handle_correction(self, old: str, new: str) -> None:
        """复核发现更准确的码：如果界面上还是旧码，就更正并重新复制。"""
        try:
            if getattr(self, "last_code", "") != old:
                return
            old_row = None
            self.code_label.configure(text=new, text_color=OK)
            self.last_code = new
            if self.cfg.get("auto_copy"):
                clipboard.copy_text(new)
            self.result_hint.configure(text=f"复核修正为 {new}（已重新复制）", text_color=WARN)
            if self.cfg.get("play_sound"):
                clipboard.beep(True)
            # 历史里把旧码替换成新码
            for child in self.history_frame.winfo_children():
                try:
                    for sub in child.winfo_children():
                        if isinstance(sub, ctk.CTkLabel) and getattr(sub, "cget", None) and sub.cget("text") == old:
                            sub.configure(text=new, text_color=TEXT)
                            return
                except Exception:
                    continue
        except Exception:
            pass

    def _add_history(self, code: str) -> None:
        try:
            self.history_empty.pack_forget()
        except Exception:
            pass
        row = ctk.CTkFrame(self.history_frame, fg_color=CARD_2, corner_radius=12)
        row.pack(fill="x", pady=4, padx=2)
        ctk.CTkLabel(
            row, text=time.strftime("%H:%M:%S"), font=ctk.CTkFont(FONT_MONO, 15), text_color=MUTED, width=70,
        ).pack(side="left", padx=(12, 6), pady=8)
        ctk.CTkLabel(
            row, text=code, font=ctk.CTkFont(FONT_MONO, 19, "bold"), text_color=TEXT,
        ).pack(side="left", pady=8)
        ctk.CTkButton(
            row, text="复制", width=52, height=26, corner_radius=12, fg_color="transparent",
            hover_color=BORDER, border_width=1, border_color=BORDER, text_color=TEXT,
            font=ctk.CTkFont(FONT_UI, 15), command=lambda c=code: self._copy_code(c),
        ).pack(side="right", padx=10)

        # 限制历史条数：一次收集、从最旧的开始批量删，避免循环里反复重取子控件
        limit = max(1, int(self.cfg.get("history_limit") or 50))
        rows = [c for c in self.history_frame.winfo_children() if c is not self.history_empty]
        for c in rows[: max(0, len(rows) - limit)]:
            try:
                c.destroy()
            except Exception:
                pass

    def clear_history(self) -> None:
        for c in self.history_frame.winfo_children():
            if c is not self.history_empty:
                c.destroy()
        self.history_empty.pack(pady=40)

    def _copy_code(self, code: str) -> None:
        if clipboard.copy_text(code):
            self.result_hint.configure(text=f"已复制 {code}", text_color=OK)

    def copy_last(self) -> None:
        code = getattr(self, "last_code", "")
        if code:
            self._copy_code(code)

    # ------------------------------------------------------------------ 区域
    def _area_text(self) -> str:
        x, y, w, h = self.cfg.area
        return f"X {x}    Y {y}    {w} x {h}"

    def _manual_area(self) -> None:
        dialog = ctk.CTkInputDialog(text="输入 4 个数字：X Y 宽度 高度（空格分隔）", title="手动输入区域")
        text = dialog.get_input()
        if not text:
            return
        try:
            parts = [int(p) for p in text.replace(",", " ").split()]
            if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
                raise ValueError
            self.cfg.set("area", parts)
            self.area_label.configure(text=self._area_text())
            self._handle_status("监控区域已更新", "ok")
        except Exception:
            messagebox.showerror("输入有误", "请按 X Y 宽度 高度 的格式输入 4 个整数")

    def select_area(self) -> None:
        try:
            self.root.withdraw()
            # 先强制一次重绘再弹选框，比写死 180ms 延时更稳，也不用干等
            self.root.update_idletasks()
            self.root.after(60, self._show_selector)
        except Exception:
            pass

    def _show_selector(self) -> None:
        try:
            ScreenSelector(self.root, self._on_area_selected)
        except Exception as e:
            self.root.deiconify()
            messagebox.showerror("框选失败", str(e))

    def _on_area_selected(self, area) -> None:
        try:
            self.root.deiconify()
            self.root.lift()
        except Exception:
            pass
        if area:
            self.cfg.set("area", list(area))
            self.area_label.configure(text=self._area_text())
            self._handle_status("监控区域已更新", "ok")
            self._refresh_preview_once()
            if self.running:
                self._restart_worker()

    # ------------------------------------------------------------------ 运行
    def _on_interval(self, value) -> None:
        v = int(round(value / 10) * 10)
        self.cfg.set("interval_ms", v, save=False)
        self.interval_show.configure(text=f"{v} ms")

    def toggle_running(self) -> None:
        if self.running:
            self.stop_running()
        else:
            self.start_running()

    def start_running(self) -> None:
        if self.running:
            return
        ok, desc = engine_status(self.cfg.get("engine"), self.cfg.get("tesseract_path") or "")
        if not ok:
            messagebox.showwarning("引擎不可用", desc)
            self.open_settings()
            return

        # 启动前把区域夹回屏幕内（改过分辨率 / 拔过副屏时很有用）
        fixed = clamp_area(self.cfg.area)
        if tuple(fixed) != tuple(self.cfg.area):
            self.cfg.set("area", list(fixed))
            try:
                self.area_label.configure(text=self._area_text())
            except Exception:
                pass
            self._handle_status("监控区域超出屏幕，已自动修正", "warn")

        self.cfg.save()
        self.running = True
        self.main_btn.configure(text=f"停止识别  {self.hk_toggle}", fg_color=DANGER, hover_color="#B91C1C")
        self.status_pill.configure(text="●  识别中", text_color=WARN)
        self.result_hint.configure(text="正在扫描监控区域…", text_color=MUTED)
        self._start_worker()

    def _start_worker(self) -> None:
        engine_name = self.cfg.get("engine")
        scale = 3 if engine_name == "winocr" else int(self.cfg.get("scale"))
        self.worker = RecognitionWorker(
            area=self.cfg.area,
            engine_name=engine_name,
            interval_ms=int(self.cfg.get("interval_ms")),
            scale=scale,
            multi=bool(self.cfg.get("preprocess")),
            fuzzy=bool(self.cfg.get("fuzzy_mode")),
            confirm_frames=int(self.cfg.get("confirm_frames") or 1),
            auto_stop_after=int(self.cfg.get("auto_stop_after") or 0),
            verify=bool(self.cfg.get("verify_enabled")),
            tesseract_path=self.cfg.get("tesseract_path") or "",
            on_code=lambda c: self.code_queue.put(c),
            on_correction=lambda o, n: self.correction_queue.put((o, n)),
            on_status=lambda m, l: self.status_queue.put((m, l)),
            on_scan=self._on_scan_threadsafe,
            on_preview=self._on_preview_threadsafe,
        )
        self.worker.start()

    def _restart_worker(self) -> None:
        self.stop_running(silent=True)
        self.start_running()

    def _on_scan_threadsafe(self, count: int, cost: float) -> None:
        self._scan_cache = (count, cost)

    def _on_preview_threadsafe(self, img) -> None:
        self._preview_latest = img

    def _update_preview(self, img: Image.Image) -> None:
        try:
            w, h = img.size
            scale = min(300 / max(1, w), 82 / max(1, h), 4)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            # 预览只有 300×82，用 BILINEAR 足够；LANCZOS 在这类小图上纯浪费 CPU
            resized = img if img.size == (nw, nh) else img.resize((nw, nh), Image.Resampling.BILINEAR)
            ctk_img = ctk.CTkImage(light_image=resized, dark_image=resized, size=(nw, nh))
            self.preview_label.configure(image=ctk_img, text="")
            self._preview_ref = ctk_img
        except Exception:
            pass

    def _refresh_preview_once(self) -> None:
        """框选或启动后立即截一张预览，不必等识别循环。"""
        try:
            from .capture import ScreenCapture

            cap = ScreenCapture()
            try:
                img = cap.grab(self.cfg.area)
            finally:
                cap.close()
            self._update_preview(img)
        except Exception:
            pass

    def stop_running(self, silent: bool = False) -> None:
        self.running = False
        if self.worker:
            self.worker.stop()
            self.worker = None
        self.main_btn.configure(text=f"开始识别  {self.hk_toggle}", fg_color=ACCENT, hover_color=ACCENT_HOVER)
        self.status_pill.configure(text="●  就绪", text_color=OK)
        if not silent:
            self.result_hint.configure(text="已停止识别", text_color=MUTED)

    # ------------------------------------------------------------------ 设置
    def _refresh_engine_hint(self) -> None:
        name = self.cfg.get("engine")
        ok, desc = engine_status(name, self.cfg.get("tesseract_path") or "")
        if not ok:
            # 自动回退：系统 OCR -> Tesseract -> RapidOCR
            for fallback in ("winocr", "tesseract", "rapidocr"):
                if fallback == name:
                    continue
                ok2, _ = engine_status(fallback, self.cfg.get("tesseract_path") or "")
                if ok2:
                    self.cfg.set("engine", fallback)
                    name = fallback
                    ok, desc = True, "已自动切换到可用引擎"
                    break
        label = {
            "winocr": "系统 OCR（最快）",
            "tesseract": "Tesseract（兼容）",
            "rapidocr": "RapidOCR（高精度）",
        }.get(name, name)
        text = f"当前引擎　{label}　·　{'已就绪' if ok else '不可用'}"
        self.engine_desc.configure(text=text, text_color=OK if ok else DANGER)
        self.engine_pill.configure(text=("系统 OCR" if name == "winocr" else ("Tesseract" if name == "tesseract" else "RapidOCR")))

    def open_settings(self) -> None:
        """「更多设置」按钮：直接切到设置页签，不再弹窗。"""
        try:
            self.tabbar.select(2)
        except Exception:
            self._switch_page(2)

    def _on_settings_saved(self) -> None:
        self._refresh_engine_hint()
        self.interval_slider.set(int(self.cfg.get("interval_ms")))
        self.interval_show.configure(text=f"{self.cfg.get('interval_ms')} ms")

        # 热键可能被改过：先解绑旧键，再按新配置重新绑定
        old_toggle, old_area = self.hk_toggle, self.hk_area
        self.hk_toggle, self.hk_area = hotkey_label(self.cfg)
        for key in {old_toggle, old_area} - {self.hk_toggle, self.hk_area}:
            try:
                self.root.unbind(f"<{key}>")
            except Exception:
                pass
        try:
            self.root.bind(f"<{self.hk_toggle}>", lambda e: self.toggle_running())
            self.root.bind(f"<{self.hk_area}>", lambda e: self.select_area())
            self.main_btn.configure(
                text=f"{'停止' if self.running else '开始'}识别  {self.hk_toggle}"
            )
            self.footer_hint.configure(text=self._hotkey_hint_text(), text_color=MUTED)
        except Exception:
            pass

        self._bind_hotkey_only()
        if self.running:
            self._restart_worker()
        self._handle_status("设置已保存", "ok")
        self._apply_capture_hide(notify=True)

    def _bind_hotkey_only(self) -> None:
        if self.cfg.get("hotkey_toggle"):
            self._bind_hotkeys()
        else:
            try:
                self.hotkeys.stop()
            except Exception:
                pass

    # ------------------------------------------------------------------ 关闭
    def _on_close(self) -> None:
        try:
            # 最小化时 winfo_geometry 会是 1x1，别把它存进配置
            geo = self.root.winfo_geometry()
            if _GEOMETRY_RE.match(geo or "") and self.root.winfo_width() >= 900:
                self.cfg.set("window_geometry", geo, save=False)
        except Exception:
            pass
        try:
            self.cfg.save()
        except Exception:
            pass
        try:
            self.stop_running(silent=True)
        except Exception:
            pass
        try:
            self.hotkeys.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        if self._need_disclaimer:
            self.root.after(120, self._ask_disclaimer)
        self.root.mainloop()

    def _ask_disclaimer(self) -> None:
        """首次启动弹出免责声明；拒绝则直接退出程序。"""
        try:
            from .disclaimer import show_disclaimer
        except Exception:
            self._need_disclaimer = False
            return
        try:
            accepted = show_disclaimer(self.root)
        except Exception:
            # 弹窗自身出错不应把程序卡死
            accepted = True
        self._need_disclaimer = False
        if accepted:
            try:
                self.cfg.set("disclaimer_accepted", True)
            except Exception:
                pass
        else:
            self._on_close()
