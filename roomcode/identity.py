# -*- coding: utf-8 -*-
"""作者、官方渠道与反盗卖文案。

全软件唯一来源：关于页、诊断信息、启动日志都引用这里，改一处处处生效。
"""
from __future__ import annotations

AUTHOR = "Escanorrepo"
OFFICIAL_REPO = "Escanorrepo/VALORANT-RoomLens-contributors"
OFFICIAL_URL = f"https://github.com/{OFFICIAL_REPO}"
LICENSE_NAME = "MIT"

ANTI_PIRACY_TITLE = "本软件完全免费开源，严禁盗卖"
ANTI_PIRACY_TEXT = (
    "如果你是花钱买的——你被骗了。官方唯一下载渠道是 GitHub Releases，"
    "请向卖家退款并举报。"
)
VERIFY_TEXT = "官方包校验：与 Release 页的 setup.exe.sha256 比对，对不上就是被改过"


def build_fingerprint() -> str:
    """构建指纹，如 Build 00aaa4c · 2026-12-10；源码直接运行显示 Build dev。"""
    try:
        from . import _build_info as bi
    except Exception:  # pragma: no cover
        return "Build dev"
    commit = (getattr(bi, "BUILD_COMMIT", "") or "").strip()
    date = (getattr(bi, "BUILD_DATE", "") or "").strip()
    if not commit and not date:
        return "Build dev"
    return f"Build {commit or 'dev'} · {date or 'dev'}"
