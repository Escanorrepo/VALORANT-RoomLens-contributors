# -*- coding: utf-8 -*-
"""配置管理：本地 JSON 持久化，不联网、不需登录。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "RoomCodeReader"
APP_TITLE = "RoomLens"

# 默认配置
DEFAULTS = {
    "area": [549, 362, 93, 37],       # [x, y, w, h]，首次使用请自行框选
    "engine": "winocr",               # winocr（最快） | tesseract | rapidocr
    "interval_ms": 60,                # 扫描间隔
    "scale": 2,                       # 放大倍数（仅 Tesseract 使用）
    "preprocess": True,               # 多套预处理投票
    "auto_copy": True,                # 命中后自动复制到剪贴板
    "auto_stop_after": 0,             # 命中后 N 秒自动停止，0 = 不停止
    "play_sound": True,               # 命中提示音
    "confirm_frames": 2,              # 连续命中几帧才确认（1 = 立即）
    "verify_enabled": True,           # 命中后用 Tesseract 复核，锁死准确率
    "tesseract_path": "",             # 留空则自动探测
    "temp_dir": "",                   # 临时文件目录，留空则用系统 TEMP
    "fuzzy_mode": True,               # 开启 0/O、1/I、5/S、8/B、4/G 双向纠错
    "theme": "light",
    "hotkey_toggle": True,            # F6 开始/停止
    "hotkey_area": True,              # F7 框选区域
    "hotkey_toggle_key": "F6",        # 开始/停止用哪个键（F1~F12）
    "hotkey_area_key": "F7",          # 框选区域用哪个键（F1~F12）
    "history_limit": 50,
    "check_update": True,             # 启动时检查新版本（只读请求，可关闭）
    "update_repo": "",                # "用户名/仓库名"，留空则不检查
    "update_skip_version": "",        # 用户勾选「以后不再提示」的版本 tag，如 "v1.1.3"
    "disclaimer_accepted": False,     # 是否已确认免责声明（首次启动弹窗）
    "window_geometry": "",            # 上次关闭时的窗口位置与大小，如 "1180x820+300+120"
    "hide_from_capture": True,        # 让窗口从截屏/录屏中消失，避免把自己的界面当成房间码
    # ---- 直播流 ----
    "source": "screen",               # 识别来源：screen = 屏幕区域，live = 抖音直播流
    "live_url": "",                   # 上次连接过的直播间（链接或房间号）
    "live_quality": "FULL_HD1",       # 直播档位：FULL_HD1 / HD1 / SD1 / SD2
    "live_low_latency": True,         # FLV 低延迟模式（关掉会走 HLS，延迟 +4 秒）
    "live_auto_connect": True,        # 未开播时每 30 秒自动探测，开播自动连
}


def app_dir() -> Path:
    """程序所在目录（打包后是 exe 所在目录）。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def temp_dir() -> Path:
    """临时文件目录：优先环境变量 ROOMLENS_TEMP，其次系统临时目录。"""
    override = os.environ.get("ROOMLENS_TEMP", "").strip()
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    candidates.append(Path(os.environ.get("TEMP", ".")) / APP_NAME)
    candidates.append(Path(os.environ.get("LOCALAPPDATA", ".")) / APP_NAME / "tmp")
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        except Exception:
            continue
    # 全部失败也不能回退到当前工作目录：打包后从只读盘/受限目录启动时，
    # 往 exe 同级写文件会直接抛异常。退回用户数据目录最稳。
    try:
        return data_dir()
    except Exception:
        return Path(".")


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "config.json")
        self.data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        if k in DEFAULTS:
                            self.data[k] = v
        except Exception:
            pass

    def save(self) -> None:
        """先写临时文件再原子替换，避免断电/崩溃时把配置写成半截 JSON。"""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except Exception:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value, save: bool = True) -> None:
        self.data[key] = value
        if save:
            self.save()

    @property
    def area(self) -> tuple[int, int, int, int]:
        try:
            a = self.data.get("area") or DEFAULTS["area"]
            x, y, w, h = [int(v) for v in a[:4]]
            if w <= 0 or h <= 0:
                raise ValueError
            return x, y, w, h
        except Exception:
            return tuple(DEFAULTS["area"])
