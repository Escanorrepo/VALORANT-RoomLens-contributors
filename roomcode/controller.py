# -*- coding: utf-8 -*-
"""应用核心：与 UI 框架无关的状态和业务动作。

界面只负责「显示」和「把用户操作转发进来」。识别线程、事件队列、
历史记录、剪贴板、更新检查都在这里，以后换 Qt / Web 只换界面层。
"""
from __future__ import annotations

import queue
import threading
import time
from typing import Callable

from .capture import ScreenCapture
from .clipboard import beep, copy_text
from .config import Config
from .ocr_engine import engine_status
from .screen import clamp_area
from .update import DEFAULT_REPO, fetch_release
from .worker import RecognitionWorker


class Controller:
    """业务核心。所有对外通知都通过 hooks 回调，不依赖任何 UI 库。"""

    def __init__(self, cfg: Config, hooks: dict[str, Callable] | None = None):
        self.cfg = cfg
        self.hooks: dict[str, Callable] = hooks or {}

        self.worker: RecognitionWorker | None = None
        self.running = False
        self.last_code = ""
        self.history: list[tuple[str, str]] = []   # [(时间, 房间码)]
        self.update_page = ""

        self.code_queue: queue.Queue[str] = queue.Queue()
        self.correction_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self.status_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self.update_queue: queue.Queue[dict] = queue.Queue()

        self.scan_count = 0
        self.scan_ms = 0.0
        self.preview_latest = None
        self._preview_ts = 0.0

    # ---------------------------------------------------------------- 通知
    def _hook(self, name: str, *args) -> None:
        fn = self.hooks.get(name)
        if fn is None:
            return
        try:
            fn(*args)
        except Exception:
            pass

    # ---------------------------------------------------------------- 运行
    def toggle(self) -> None:
        if self.running:
            self.stop()
        else:
            ok, reason = self.start()
            if not ok:
                self._hook("start_failed", reason)

    def start(self) -> tuple[bool, str]:
        """启动识别。返回 (是否成功, 失败原因)。"""
        if self.running:
            return True, ""
        ok, desc = engine_status(self.cfg.get("engine"), self.cfg.get("tesseract_path") or "")
        if not ok:
            return False, desc

        fixed = clamp_area(self.cfg.area)
        corrected = tuple(fixed) != tuple(self.cfg.area)
        if corrected:
            self.cfg.set("area", list(fixed))
        self.cfg.save()

        self.running = True
        self._hook("state", True)
        if corrected:
            self._hook("area", self.cfg.area)
            self._hook("status", "监控区域超出屏幕，已自动修正", "warn")
        self._start_worker()
        return True, ""

    def _start_worker(self) -> None:
        engine_name = self.cfg.get("engine")
        scale = 3 if engine_name == "winocr" else int(self.cfg.get("scale"))
        self.worker = RecognitionWorker(
            area=self.cfg.area,
            engine_name=engine_name,
            interval_ms=int(self.cfg.get("interval_ms")),
            scale=scale,
            multi=bool(self.cfg.get("preprocess")),
            fuzzy=bool(self.cfg.get("fuzzy_mode")),
            confirm_frames=int(self.cfg.get("confirm_frames") or 1),
            auto_stop_after=int(self.cfg.get("auto_stop_after") or 0),
            verify=bool(self.cfg.get("verify_enabled")),
            tesseract_path=self.cfg.get("tesseract_path") or "",
            on_code=lambda c: self.code_queue.put(c),
            on_correction=lambda o, n: self.correction_queue.put((o, n)),
            on_status=lambda m, l: self.status_queue.put((m, l)),
            on_scan=self._scan_from_thread,
            on_preview=self._preview_from_thread,
        )
        self.worker.start()

    def stop(self, silent: bool = False) -> None:
        was_running = self.running
        self.running = False
        if self.worker:
            self.worker.stop()
            self.worker = None
        if not silent and was_running:
            self._hook("state", False)

    def restart(self) -> None:
        self.stop(silent=True)
        self.start()

    # ---------------------------------------------------------------- 队列
    def _scan_from_thread(self, count: int, cost: float) -> None:
        self.scan_count = count
        self.scan_ms = cost

    def _preview_from_thread(self, img) -> None:
        self.preview_latest = img

    def pump(self, preview_interval: float = 0.2) -> None:
        """界面定时调用：把工作线程的事件转成回调。"""
        try:
            while True:
                self._on_code(self.code_queue.get_nowait())
        except queue.Empty:
            pass
        try:
            while True:
                old, new = self.correction_queue.get_nowait()
                self._on_correction(old, new)
        except queue.Empty:
            pass
        try:
            while True:
                msg, level = self.status_queue.get_nowait()
                if msg == "__toggle__":
                    self.toggle()
                    continue
                if msg == "__area__":
                    self._hook("hotkey_area")
                    continue
                if msg.startswith("__update__"):
                    self.update_page = level
                    self._hook("update", msg[len("__update__"):], level)
                    continue
                self._hook("status", msg, level)
        except queue.Empty:
            pass
        try:
            while True:
                info = self.update_queue.get_nowait()
                self.update_page = str(info.get("page") or "")
                self._hook("update_found", info)
        except queue.Empty:
            pass

        now = time.time()
        if self.preview_latest is not None and now - self._preview_ts >= preview_interval:
            frame = self.preview_latest
            self.preview_latest = None
            self._preview_ts = now
            self._hook("preview", frame)

        self._hook("scan", self.scan_count, self.scan_ms)

    # ---------------------------------------------------------------- 结果
    def _on_code(self, code: str) -> None:
        self.last_code = code
        at = time.strftime("%H:%M:%S")
        self._add_history(at, code)
        copied = False
        if self.cfg.get("auto_copy"):
            copied = copy_text(code)
        if self.cfg.get("play_sound"):
            beep(True)
        self._hook("code", code, copied, at)

    def _on_correction(self, old: str, new: str) -> None:
        if self.last_code != old:
            return
        self.last_code = new
        if self.cfg.get("auto_copy"):
            copy_text(new)
        if self.cfg.get("play_sound"):
            beep(True)
        self.history = [(t, new if c == old else c) for t, c in self.history]
        self._hook("correction", old, new)
        self._hook("history", list(self.history))

    def _add_history(self, at: str, code: str) -> None:
        self.history.append((at, code))
        limit = max(1, int(self.cfg.get("history_limit") or 50))
        if len(self.history) > limit:
            self.history = self.history[-limit:]
        self._hook("history", list(self.history))

    def clear_history(self) -> None:
        self.history.clear()
        self._hook("history", [])

    def copy_code(self, code: str) -> bool:
        ok = copy_text(code)
        if ok:
            self._hook("copied", code)
        return ok

    def copy_last(self) -> bool:
        return self.copy_code(self.last_code) if self.last_code else False

    # ---------------------------------------------------------------- 区域
    def set_area(self, area) -> tuple[int, int, int, int]:
        fixed = clamp_area(area)
        self.cfg.set("area", list(fixed))
        self.cfg.save()
        self._hook("area", fixed)
        if self.running:
            self.restart()
        return fixed

    def grab_once(self) -> None:
        """立刻截一张监控区域的画面推给界面（框选或启动后立即看到内容）。"""
        try:
            cap = ScreenCapture()
            try:
                img = cap.grab(self.cfg.area)
            finally:
                cap.close()
            self._hook("preview", img)
        except Exception:
            pass

    # ---------------------------------------------------------------- 设置
    def apply_settings(self) -> None:
        """设置保存后调用：配置已落盘，运行中的识别需要按新参数重启。"""
        if self.running:
            self.restart()

    # ---------------------------------------------------------------- 更新
    def check_update_async(self, force: bool = False) -> None:
        """后台查一次最新 Release。force=True 供「检查更新」按钮忽略开关。"""
        if not force and not self.cfg.get("check_update"):
            return
        repo = str(self.cfg.get("update_repo") or DEFAULT_REPO or "").strip()
        if "/" not in repo:
            return

        def _run() -> None:
            info = fetch_release(repo)
            if info is None:
                self.update_queue.put({"error": True, "manual": force})
                return
            info["manual"] = force
            self.update_queue.put(info)

        try:
            threading.Thread(target=_run, daemon=True, name="UpdateCheck").start()
        except Exception:
            pass
