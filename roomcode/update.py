# -*- coding: utf-8 -*-
"""版本检查与服务端信息：只读 GitHub Releases，不上传任何信息。

设计原则：
- 只发 GET，不携带任何本机信息；
- 调用方自行决定何时查（当前是启动时查一次，手动「检查更新」也可主动查）；
- 网络失败一律返回 None，绝不影响主功能。
"""
from __future__ import annotations

import json
import re
import urllib.request

from . import __version__

# 仓库地址：格式 "用户名/仓库名"。留空则完全不检查。
DEFAULT_REPO = "Escanorrepo/VALORANT-RoomLens-contributors"

API_LATEST = "https://api.github.com/repos/{repo}/releases/latest"

_UA = f"RoomLens/{__version__}"
_SHA_RE = re.compile(r"[0-9a-fA-F]{64}")


def parse_version(text: str) -> tuple[int, ...]:
    """从 "v1.2.3" / "1.2.3-beta" 里取出 (1, 2, 3)。"""
    nums = re.findall(r"\d+", text or "")
    if not nums:
        return (0,)
    return tuple(int(n) for n in nums[:3])


def is_newer(latest: str, current: str = __version__) -> bool:
    return parse_version(latest) > parse_version(current)


def _get_json(url: str, timeout: float) -> dict | None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": _UA, "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "ignore"))


def _pick(assets: list, suffix: str) -> dict | None:
    for asset in assets:
        name = str(asset.get("name") or "").lower()
        if name.endswith(suffix):
            return asset
    return None


def _read_sha256(asset: dict | None, timeout: float) -> str:
    """下载 .sha256 附件（几十字节），取第一个 64 位十六进制。"""
    if not asset:
        return ""
    url = str(asset.get("browser_download_url") or "")
    if not url:
        return ""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read(2048).decode("utf-8", "ignore")
        match = _SHA_RE.search(text)
        return match.group(0).lower() if match else ""
    except Exception:
        return ""


def fetch_release(repo: str = "", timeout: float = 4.0) -> dict | None:
    """拉最新 Release 的完整信息；网络失败或没有发布记录返回 None。

    返回字段：
        tag / version / page / body / published / newer
        asset_name / asset_url / asset_size / sha256   （安装包）
        zip_url                                        （绿色版兜底）
    """
    repo = (repo or DEFAULT_REPO or "").strip().strip("/")
    if "/" not in repo:
        return None
    try:
        payload = _get_json(API_LATEST.format(repo=repo), timeout)
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None

    tag = str(payload.get("tag_name") or "").strip()
    page = str(payload.get("html_url") or "").strip()
    if not tag:
        return None

    assets = payload.get("assets") or []
    setup = _pick(assets, "setup.exe")
    zip_asset = _pick(assets, "win64.zip")
    sha_asset = None
    if setup:
        for asset in assets:
            if str(asset.get("name") or "") == str(setup.get("name") or "") + ".sha256":
                sha_asset = asset
                break

    return {
        "tag": tag,
        "version": tag.lstrip("vV"),
        "page": page,
        "body": str(payload.get("body") or ""),
        "published": str(payload.get("published_at") or ""),
        "newer": is_newer(tag, __version__),
        "asset_name": str(setup.get("name") or "") if setup else "",
        "asset_url": str(setup.get("browser_download_url") or "") if setup else "",
        "asset_size": int(setup.get("size") or 0) if setup else 0,
        "sha256": _read_sha256(sha_asset, min(timeout, 3.0)),
        "zip_url": str(zip_asset.get("browser_download_url") or "") if zip_asset else "",
    }


def check_latest(repo: str = "", timeout: float = 2.5) -> tuple[str, str] | None:
    """旧接口（Tk 回退界面用）：返回 (最新版本号, 发布页地址)；无更新或失败返回 None。"""
    info = fetch_release(repo, timeout)
    if not info or not info.get("newer") or not info.get("page"):
        return None
    return info["tag"], info["page"]
