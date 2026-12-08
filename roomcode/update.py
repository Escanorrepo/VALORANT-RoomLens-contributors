# -*- coding: utf-8 -*-
"""版本检查：只读 GitHub Releases 的最新 tag，不上传任何信息。

设计原则：
- 只在启动时查一次，失败静默（超时 2.5 秒，不阻塞界面）；
- 只发一个 GET，不携带任何本机信息；
- 可以在设置里彻底关闭。
"""
from __future__ import annotations

import json
import re
import urllib.request

from . import __version__

# 仓库地址：格式 "用户名/仓库名"。留空则完全不检查。
# 建好仓库后改这一行即可（也可以在 config.json 的 update_repo 里覆盖）。
DEFAULT_REPO = "Escanorrepo/VALORANT-RoomLens-contributors"

API_LATEST = "https://api.github.com/repos/{repo}/releases/latest"


def parse_version(text: str) -> tuple[int, ...]:
    """从 "v1.2.3" / "1.2.3-beta" 里取出 (1, 2, 3)。"""
    nums = re.findall(r"\d+", text or "")
    if not nums:
        return (0,)
    return tuple(int(n) for n in nums[:3])


def is_newer(latest: str, current: str = __version__) -> bool:
    return parse_version(latest) > parse_version(current)


def check_latest(repo: str = "", timeout: float = 2.5) -> tuple[str, str] | None:
    """返回 (最新版本号, 发布页地址)；无更新、无仓库或请求失败都返回 None。"""
    repo = (repo or DEFAULT_REPO or "").strip().strip("/")
    if "/" not in repo:
        return None

    request = urllib.request.Request(
        API_LATEST.format(repo=repo),
        headers={
            "User-Agent": f"RoomLens/{__version__}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "ignore"))
    except Exception:
        return None

    tag = str(payload.get("tag_name") or "").strip()
    page = str(payload.get("html_url") or "").strip()
    if not tag or not page:
        return None
    if not is_newer(tag, __version__):
        return None
    return tag, page
