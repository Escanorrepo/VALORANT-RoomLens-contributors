# -*- coding: utf-8 -*-
"""更新包下载、校验与安装拉起（不依赖任何 UI 库，便于单测）。

流程：下载到临时目录（支持断点续传）→ 大小与 SHA256 校验 →
DETACHED 方式拉起 Inno Setup 静默安装 → 主程序退出。
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import subprocess
import time
import urllib.request

CHUNK = 64 * 1024
_UA = "RoomLens-Updater"


def download(url: str, dest: str, total: int = 0, progress=None,
             cancel=None, retries: int = 2, timeout: float = 20.0) -> bool:
    """下载到 dest，支持 Range 续传；progress(done, total) 会被频繁调用。

    cancel 为 threading.Event，置位后尽快返回 False。
    """
    if not url:
        return False
    try:
        folder = os.path.dirname(dest)
        if folder:
            os.makedirs(folder, exist_ok=True)
    except Exception:
        return False

    part = dest + ".part"
    for attempt in range(retries + 1):
        done = os.path.getsize(part) if os.path.exists(part) else 0
        if total and done >= total:
            os.replace(part, dest)
            return True

        headers = {"User-Agent": _UA}
        if done:
            headers["Range"] = f"bytes={done}-"
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                # 服务器不认 Range、回了 200，就从零重写
                if done and response.status != 206:
                    done = 0
                    with open(part, "wb"):
                        pass
                mode = "ab" if done else "wb"
                with open(part, mode) as handle:
                    while True:
                        if cancel is not None and cancel.is_set():
                            return False
                        chunk = response.read(CHUNK)
                        if not chunk:
                            break
                        handle.write(chunk)
                        done += len(chunk)
                        if progress:
                            try:
                                progress(done, total or done)
                            except Exception:
                                pass
            if total and os.path.getsize(part) != total:
                raise IOError("size mismatch")
            os.replace(part, dest)
            return True
        except Exception:
            if attempt >= retries:
                return False
            time.sleep(1.2 * (attempt + 1))
    return False


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(CHUNK), b""):
                digest.update(block)
    except Exception:
        return ""
    return digest.hexdigest()


class _FixedFileInfo(ctypes.Structure):
    _fields_ = [
        ("signature", ctypes.c_uint32),
        ("struct_version", ctypes.c_uint32),
        ("file_version_ms", ctypes.c_uint32),
        ("file_version_ls", ctypes.c_uint32),
    ]


def file_version(path: str) -> str:
    """读 exe 的 FileVersion（如 "1.1.3.0"）；读不到返回空串。"""
    try:
        size = ctypes.windll.version.GetFileVersionInfoSizeW(path, None)
        if not size:
            return ""
        buffer = ctypes.create_string_buffer(size)
        if not ctypes.windll.version.GetFileVersionInfoW(path, 0, size, buffer):
            return ""
        pointer = ctypes.c_void_p()
        length = ctypes.c_uint()
        if not ctypes.windll.version.VerQueryValueW(
            buffer, "\\", ctypes.byref(pointer), ctypes.byref(length)
        ):
            return ""
        info = ctypes.cast(pointer, ctypes.POINTER(_FixedFileInfo)).contents
        ms, ls = int(info.file_version_ms), int(info.file_version_ls)
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        return ""


def verify_package(path: str, size: int = 0, sha256: str = "",
                   min_version: str = "") -> tuple[bool, str]:
    """校验安装包：大小 → SHA256 → exe 内版本号。返回 (是否通过, 失败原因)。"""
    if not os.path.exists(path):
        return False, "文件不存在"
    actual = os.path.getsize(path)
    if size and actual != size:
        return False, f"大小不符（{actual} / {size}）"
    if sha256:
        actual_sha = sha256_file(path)
        if actual_sha != sha256.lower():
            return False, "SHA256 校验失败"
    if min_version:
        version = file_version(path)
        if not version:
            return False, "读不到安装包版本号"
        from .update import parse_version
        if parse_version(version) < parse_version(min_version):
            return False, f"安装包版本过低（{version}）"
    return True, ""


def run_installer(path: str) -> bool:
    """静默拉起 Inno Setup：进度窗 + 自动关旧实例 + 不自动重启。"""
    if not os.path.exists(path):
        return False
    try:
        subprocess.Popen(
            [path, "/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART"],
            close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        return True
    except Exception:
        return False


def cleanup_parts(folder: str) -> None:
    """清掉下载残留（.part），失败静默。"""
    try:
        for name in os.listdir(folder):
            if name.endswith(".part"):
                os.remove(os.path.join(folder, name))
    except Exception:
        pass


def human_size(num: int) -> str:
    if num >= 1024 * 1024:
        return f"{num / 1024 / 1024:.1f} MB"
    if num >= 1024:
        return f"{num / 1024:.0f} KB"
    return f"{num} B"
