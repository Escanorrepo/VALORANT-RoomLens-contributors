# -*- coding: utf-8 -*-
"""资源路径：开发环境读仓库根 assets/，打包后读 PyInstaller 的 _internal/assets。"""
from __future__ import annotations

import os
import sys


def asset_path(name: str) -> str:
    if getattr(sys, "frozen", False):
        base = os.path.join(
            getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable))),
            "assets",
        )
    else:
        base = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets"
        )
    return os.path.join(base, name)


def icon_file() -> str:
    """优先 .ico（Windows 多尺寸），退化为 .png。"""
    for name in ("icon.ico", "icon.png"):
        path = asset_path(name)
        if os.path.exists(path):
            return path
    return ""
