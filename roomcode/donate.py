# -*- coding: utf-8 -*-
"""打赏（自愿赞助）弹窗的文案与收款码定位。

收款码不是必需品：找不到图就显示一块占位提示，功能完全不受影响。
优先级：
  1. %APPDATA%\\RoomCodeReader\\donate.png   —— 用户/作者随时换码，不用重新打包
  2. 程序内 assets\\donate_alipay.png        —— 打包时带上，开箱可用
"""
from __future__ import annotations

import os

from .assets import asset_path
from .config import data_dir

TITLE = "如果有帮上忙，可以请作者喝杯奶茶"
TEXT = "完全免费，代码也公开。打赏纯属自愿——不打赏同样能用全部功能，没有任何限制。"
NOTE = "完全自愿 · 不打赏也全部功能可用"

AUTO_TITLE = "抢到码了 🎉"
AUTO_TEXT = "如果它真帮你省了时间，可以请作者喝杯奶茶（完全自愿，关掉就行）。"

# 允许的扩展名，方便用户直接丢 jpg/png
_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def qr_path() -> str:
    """返回可用的收款码图片路径，没有则返回空串。"""
    override = os.path.join(str(data_dir()), "donate")
    for ext in _EXTS:
        p = override + ext
        if os.path.isfile(p):
            return p
    for name in ("donate_alipay.png", "donate_alipay.jpg", "donate.png"):
        p = asset_path(name)
        if os.path.isfile(p):
            return p
    return ""


def has_qr() -> bool:
    return bool(qr_path())


def wechat_path() -> str:
    """微信赞赏码：允许用 donate_wechat.* 覆盖，找不到就返回空串。"""
    override = os.path.join(str(data_dir()), "donate_wechat")
    for ext in _EXTS:
        p = override + ext
        if os.path.isfile(p):
            return p
    for name in ("donate_wechat.png", "donate_wechat.jpg", "donate_wechat.webp"):
        p = asset_path(name)
        if os.path.isfile(p):
            return p
    return ""


def has_wechat() -> bool:
    return bool(wechat_path())
