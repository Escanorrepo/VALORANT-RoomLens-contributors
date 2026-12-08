# -*- coding: utf-8 -*-
"""首次启动的使用前须知 / 免责声明弹窗。

未确认前不进入主界面；确认后写入配置，之后不再弹出。
"""
from __future__ import annotations

import customtkinter as ctk

BG = "#F2F2F7"
CARD = "#FFFFFF"
SOFT = "#F2F2F7"
BORDER = "#E5E5EA"
TEXT = "#000000"
MUTED = "#000000"
DANGER = "#FF3B30"
ACCENT = "#007AFF"
ACCENT_HOVER = "#0066CC"

FONT_UI = "Microsoft YaHei UI"

DISCLAIMER_TITLE = "使用前须知"

DISCLAIMER_TEXT = """【免责声明】

1. 本项目是开源软件（MIT License）。它只读取屏幕像素、识别画面上的房间码，不读取游戏内存、不注入游戏进程、不修改游戏客户端，也不与游戏服务器通信。

2. 本项目没有进行过任何游戏反作弊测试。作者没有在 Vanguard、腾讯游戏安全或任何其他反作弊环境下验证过兼容性，也没有评估过它是否会被判定为第三方辅助工具。实现上只做屏幕识别这一事实，不代表反作弊系统一定会放行。

3. 是否在开启反作弊的环境中使用本工具，由使用者自行判断。由此产生的账号封禁、处罚或其他任何直接、间接后果，均由使用者自行承担；作者不提供任何形式的保证，也不承担任何责任。

4. 请遵守游戏服务条款以及当地法律法规。若不同意以上任何一条，请不要使用本程序。
"""

DISCLAIMER_ACCEPT_HINT = "点击下方「我已知悉，自行承担风险」，表示你已阅读、理解并接受上述全部内容。"


def show_disclaimer(root) -> bool:
    """显示模态免责声明。

    返回 True 表示用户接受，False 表示拒绝或直接关闭窗口。
    """
    result = {"ok": False}

    win = ctk.CTkToplevel(root)
    win.title(DISCLAIMER_TITLE + " · RoomLens")
    win.configure(fg_color=BG)
    win.resizable(False, False)
    win.transient(root)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass

    w, h = 720, 620
    root.update_idletasks()
    rx, ry = root.winfo_rootx(), root.winfo_rooty()
    rw, rh = max(root.winfo_width(), 900), max(root.winfo_height(), 600)
    x = max(0, rx + (rw - w) // 2)
    y = max(0, ry + (rh - h) // 2)
    win.geometry(f"{w}x{h}+{x}+{y}")

    card = ctk.CTkFrame(
        win, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER,
    )
    card.pack(fill="both", expand=True, padx=16, pady=16)

    ctk.CTkLabel(
        card, text="使用前须知",
        font=ctk.CTkFont(FONT_UI, 22, "bold"), text_color=TEXT,
    ).pack(anchor="w", padx=24, pady=(18, 4))

    ctk.CTkLabel(
        card, text="本工具没有做过任何反作弊测试，请自行判断并承担使用风险。",
        font=ctk.CTkFont(FONT_UI, 15), text_color=DANGER,
    ).pack(anchor="w", padx=24, pady=(0, 10))

    body = ctk.CTkTextbox(
        card, fg_color=SOFT, border_width=0, corner_radius=10,
        wrap="word", font=ctk.CTkFont(FONT_UI, 15), text_color=TEXT,
    )
    body.pack(fill="both", expand=True, padx=24, pady=(0, 12))
    body.insert("1.0", DISCLAIMER_TEXT + "\n\n" + DISCLAIMER_ACCEPT_HINT)
    body.configure(state="disabled")

    btns = ctk.CTkFrame(card, fg_color="transparent")
    btns.pack(fill="x", padx=24, pady=(0, 18))

    def _quit() -> None:
        result["ok"] = False
        win.destroy()

    def _accept() -> None:
        result["ok"] = True
        win.destroy()

    ctk.CTkButton(
        btns, text="退出", width=110, height=38,
        fg_color=SOFT, hover_color="#ECEEF2", text_color=MUTED,
        corner_radius=19, command=_quit,
    ).pack(side="left")

    ctk.CTkButton(
        btns, text="我已知悉，自行承担风险", width=220, height=38,
        fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#FFFFFF",
        corner_radius=19, command=_accept,
    ).pack(side="right")

    win.protocol("WM_DELETE_WINDOW", _quit)

    def _grab() -> None:
        try:
            win.grab_set()
            win.focus_force()
        except Exception:
            pass

    win.after(80, _grab)
    root.wait_window(win)
    return bool(result["ok"])
