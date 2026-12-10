"""RapidOCR 组件的按需安装。

安装包故意不带 rapidocr / onnxruntime / numpy（约 200 MB），
用户第一次把引擎切到 RapidOCR 时，才从 GitHub Release 下载压缩包，
解到 %APPDATA%\\RoomCodeReader\\engines\\rapidocr，之后加进 sys.path。
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile

ASSET = "RapidOCR-pack.zip"
REPO = "Escanorrepo/VALORANT-RoomLens-contributors"
# 组件包固定在 v1.2.3 Release，与该文件的 SHA256 常量一一对应（latest 会随版本漂移）
GITHUB_URL = f"https://github.com/{REPO}/releases/download/v1.2.3/{ASSET}"
# 国内直连 GitHub 大文件经常卡住，走 CDN 主源，GitHub 作兜底
CDN_URL = "https://aka.doubaocdn.com/s/myOGoovEmN"
URLS = [CDN_URL, GITHUB_URL]
APPROX_MB = 105
# 组件包哈希（换成新包时同步更新，防 CDN 内容被替换或下载损坏）
SHA256 = "2906f2db501a91b0f29d92d9a785c557c30108a2a4f3be649ba422c717a200e1"


def _verify_sha256(path: str, expected: str) -> None:
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest().lower() != expected.lower():
        raise RuntimeError("组件包校验失败（哈希不匹配）")


def vendor_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "RoomCodeReader", "engines", "rapidocr")


def installed() -> bool:
    return os.path.isdir(os.path.join(vendor_dir(), "rapidocr_onnxruntime"))


def activate() -> None:
    """把用户目录插到 sys.path 最前面，重复调用无副作用。"""
    d = vendor_dir()
    if installed() and d not in sys.path:
        sys.path.insert(0, d)


def available() -> bool:
    activate()
    try:
        import rapidocr_onnxruntime  # noqa: F401

        return True
    except Exception:
        return False


def _fetch(url: str, dst: str, on_progress=None) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "RoomLens"})
    with urllib.request.urlopen(req, timeout=45) as resp, open(dst, "wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            fh.write(chunk)
            done += len(chunk)
            if on_progress:
                on_progress(done, total)


def download(on_progress=None) -> str:
    """按顺序尝试多个源，返回本地 zip 路径；on_progress(已下载字节, 总字节)。"""
    last_error: Exception | None = None
    for url in URLS:
        tmp = tempfile.mkdtemp(prefix="roomlens-rapid-")
        dst = os.path.join(tmp, ASSET)
        try:
            _fetch(url, dst, on_progress)
            if not os.path.isfile(dst) or os.path.getsize(dst) < 1024 * 1024:
                raise RuntimeError("下载的组件包不完整")
            _verify_sha256(dst, SHA256)
            return dst
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            shutil.rmtree(tmp, ignore_errors=True)
    raise RuntimeError(f"下载失败：{last_error}")


def install(zip_path: str) -> None:
    """解压到临时目录，校验结构后再替换正式目录，避免半截安装。"""
    tmp = tempfile.mkdtemp(prefix="roomlens-rapid-x-")
    try:
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                norm = name.replace("\\", "/")
                if norm.startswith("/") or ".." in norm.split("/"):
                    raise ValueError("组件包内容异常")
            zf.extractall(tmp)

        root = tmp
        if not os.path.isdir(os.path.join(root, "rapidocr_onnxruntime")):
            subs = [p for p in os.listdir(root) if os.path.isdir(os.path.join(root, p))]
            if len(subs) == 1 and os.path.isdir(os.path.join(root, subs[0], "rapidocr_onnxruntime")):
                root = os.path.join(root, subs[0])
            else:
                raise ValueError("组件包结构不对，缺少 rapidocr_onnxruntime")

        dest = vendor_dir()
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.isdir(dest):
            shutil.rmtree(dest, ignore_errors=True)
        shutil.move(root, dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def remove() -> None:
    shutil.rmtree(vendor_dir(), ignore_errors=True)
