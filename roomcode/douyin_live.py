# -*- coding: utf-8 -*-
"""抖音直播间解析：分享链接/房间号 → 开播状态 + FLV/HLS 多档流地址。

设计：
- 只用标准库 + 内置签名实现（roomcode._vendor），不新增第三方依赖；
- ttwid 进程内缓存，空响应时自动换新再试一次；
- resolve() 同步解析（约 0.8s），LivePoller 负责 30 秒轮询开播状态。

接口链路：
    web_rid → https://live.douyin.com/webcast/room/web/enter/ （带 a_bogus 签名）
            → data.data[0].stream_url.flv_pull_url / hls_pull_url_map
"""
from __future__ import annotations

import json
import random
import re
import ssl
import string
import threading
import time
import urllib.request
from urllib.parse import urlencode

from ._vendor.abogus import ABogus

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)
TIMEOUT = 12
_CTX = ssl.create_default_context()
_RE_WEB_RID = re.compile(r"live\.douyin\.com/(\d+)")

BASE_PARAMS = {
    "aid": "6383",
    "app_name": "douyin_web",
    "live_id": "1",
    "device_platform": "web",
    "language": "zh-CN",
    "enter_from": "web_live",
    "cookie_enabled": "true",
    "screen_width": "1920",
    "screen_height": "1080",
    "browser_language": "zh-CN",
    "browser_platform": "Win32",
    "browser_name": "Edge",
    "browser_version": "131.0.0.0",
    "browser_online": "true",
    "engine_name": "Blink",
    "engine_version": "131.0.0.0",
    "os_name": "Windows",
    "os_version": "10",
    "cpu_core_num": "12",
    "device_memory": "8",
    "platform": "PC",
    "downlink": "10",
    "effective_type": "4g",
    "round_trip_time": "50",
}

# 直播状态：2 = 直播中；4 = 已结束；其余按未开播处理
LIVE_STATUS = 2

_TTWID = ""
_TTWID_LOCK = threading.Lock()


def _get(url: str, cookie: str = "", referer: str = "https://live.douyin.com/", read: int = 0):
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Cookie": cookie, "Referer": referer}
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=_CTX) as r:
        body = r.read(read) if read else r.read()
        return r.status, (r.headers.get_all("Set-Cookie") or []), body


def fetch_ttwid(force: bool = False) -> str:
    """取匿名 ttwid（公开直播无需登录）。缓存到进程退出，force 时重新获取。"""
    global _TTWID
    with _TTWID_LOCK:
        if _TTWID and not force:
            return _TTWID
        ttwid = ""
        try:
            _, cookies, _ = _get("https://live.douyin.com/", read=256)
            ttwid = next((c.split(";")[0] for c in cookies if c.startswith("ttwid=")), "")
        except Exception:
            ttwid = ""
        # 只保留 key=value，避免把 Path/Domain 带进请求头
        if ttwid:
            _TTWID = ttwid
        elif force:
            _TTWID = ""
        return _TTWID


def parse_web_rid(text: str) -> str:
    """把任意形态的直播间输入转成 web_rid。

    支持：纯数字、live.douyin.com/xxx 网页地址、v.douyin.com 短链、带参数分享链接。
    """
    text = (text or "").strip()
    if not text:
        return ""
    if text.isdigit():
        return text
    m = _RE_WEB_RID.search(text)
    if m:
        return m.group(1)
    # 短链/分享页：跟随跳转，再从落地 URL 或页面里找
    try:
        req = urllib.request.Request(text, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_CTX) as r:
            real = r.geturl() or ""
            m = _RE_WEB_RID.search(real)
            if m:
                return m.group(1)
            html = r.read(262144).decode("utf-8", "ignore")
        for pat in (r'"web_rid"\s*:\s*"(\d+)"', r"live\.douyin\.com/(\d+)", r'"roomId"\s*:\s*"(\d+)"'):
            m = re.search(pat, html)
            if m:
                return m.group(1)
    except Exception:
        return ""
    return ""


def _signed_enter_url(web_rid: str) -> str:
    ms = "".join(random.choices(string.ascii_letters + string.digits, k=182)) + "=="
    params = dict(BASE_PARAMS, web_rid=web_rid, msToken=ms)
    qs = urlencode(params)
    signed, _, _, _ = ABogus(user_agent=UA).generate_abogus(qs)
    return "https://live.douyin.com/webcast/room/web/enter/?" + signed


def resolve(web_rid: str) -> dict:
    """解析直播间当前状态与流地址。

    返回 dict：
        ok / room_id / status / title / flv / hls / ttwid / error / reason / elapsed_ms
    reason 取值："" | "ttwid" | "empty" | "json" | "no_room" | "network" | "offline"
    """
    out = {
        "ok": False, "room_id": "", "status": 0, "title": "",
        "flv": {}, "hls": {}, "ttwid": "", "error": "", "reason": "", "elapsed_ms": 0,
    }
    t0 = time.perf_counter()
    ttwid = fetch_ttwid()
    out["ttwid"] = ttwid
    if not ttwid:
        out["reason"] = "ttwid"
        out["error"] = "初始化会话失败（ttwid 获取不到），检查网络后重试"
        return out

    for attempt in range(2):
        if attempt == 1:
            ttwid = fetch_ttwid(force=True)
            out["ttwid"] = ttwid
            if not ttwid:
                break
        try:
            _, _, body = _get(_signed_enter_url(web_rid), ttwid, f"https://live.douyin.com/{web_rid}")
        except Exception as e:
            out["reason"] = "network"
            out["error"] = f"网络请求失败：{e}"
            break
        text = body.decode("utf-8", "ignore")
        if not text:
            # 空响应一般是签名/会话失效，换新 ttwid 再试一次
            out["reason"] = "empty"
            out["error"] = "抖音返回空数据（会话失效或被风控）"
            continue
        try:
            data = json.loads(text)
        except Exception:
            out["reason"] = "json"
            out["error"] = "接口返回不是 JSON，可能被风控"
            break
        rooms = (data.get("data") or {}).get("data") or []
        if not rooms:
            out["reason"] = "no_room"
            out["error"] = "没找到这个直播间，确认房间号再说"
            break
        r0 = rooms[0]
        su = r0.get("stream_url") or {}
        out.update(
            ok=True,
            room_id=str(r0.get("id_str") or ""),
            status=int(r0.get("status") or 0),
            title=str(r0.get("title") or ""),
            flv={k: v for k, v in (su.get("flv_pull_url") or {}).items() if v},
            hls={k: v for k, v in (su.get("hls_pull_url_map") or {}).items() if v},
            error="",
            reason="" if int(r0.get("status") or 0) == LIVE_STATUS else "offline",
        )
        if out["status"] != LIVE_STATUS:
            out["error"] = "主播未开播" if out["status"] != 4 else "本场直播已结束"
        break
    out["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
    return out


def pick_stream(info: dict, prefer: str = "FULL_HD1") -> str:
    """按档位优先级挑一条流地址：FLV 优先（延迟更低），HLS 兜底。"""
    order = [prefer, "HD1", "SD1", "SD2", "FULL_HD1"]
    for table in (info.get("flv") or {}, info.get("hls") or {}):
        for key in order:
            url = table.get(key)
            if url:
                return str(url)
        for url in table.values():
            if url:
                return str(url)
    return ""


class LivePoller(threading.Thread):
    """后台轮询直播间状态：开播/下播变化通过 on_result 回调（回调在工作线程）。"""

    def __init__(self, web_rid: str, on_result, interval: float = 30.0):
        super().__init__(daemon=True, name="LivePoller")
        self.web_rid = web_rid
        self.on_result = on_result
        self.interval = max(10.0, float(interval))
        self._stop = threading.Event()
        self.last: dict = {}

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            info = resolve(self.web_rid)
            self.last = info
            try:
                self.on_result(info)
            except Exception:
                pass
            self._stop.wait(self.interval)
