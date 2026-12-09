# -*- coding: utf-8 -*-
"""识别工作线程：截图 -> 快速 OCR（递进多尺度） -> 纠错提取 -> 先输出 -> 后复核。

速度设计：
- 常态扫描走系统 OCR（进程内，单尺度约 50~70ms），比调用外部 tesseract 快 4~5 倍；
- 主尺度读不出候选时，才依次换 2x / 4x 再试一次（每档约 50ms），保证小字不漏；
- 命中后立即回调界面（用户马上看到、能粘贴），随后用 Tesseract 复核一次（约 0.25s）；
  若复核结果不同，再回调修正，做到"快"与"准"兼得。
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Callable

from PIL import Image

from .capture import ScreenCapture
from .extractor import extract_candidates
from .ocr_engine import get_engine

DEEP_FALLBACK_EVERY = 12  # 连续这么多轮没候选，才用 Tesseract 兜底一次
FAIL_HINT_AFTER = 2.5  # 连续没读出候选多少秒后，给一句“为什么没认出来”


class RecognitionWorker(threading.Thread):
    """后台轮询识别。所有回调都在工作线程触发，界面层需自行调度到主线程。"""

    def __init__(
        self,
        area: tuple[int, int, int, int],
        engine_name: str,
        interval_ms: int = 60,
        scale: int = 3,
        multi: bool = True,
        fuzzy: bool = True,
        confirm_frames: int = 2,
        auto_stop_after: int = 0,
        tesseract_path: str = "",
        verify: bool = True,
        on_code: Callable[[str], None] | None = None,
        on_correction: Callable[[str, str], None] | None = None,
        on_status: Callable[[str, str], None] | None = None,
        on_scan: Callable[[int, float], None] | None = None,
        on_preview: Callable[[object], None] | None = None,
    ):
        super().__init__(daemon=True, name="RecognitionWorker")
        self.area = area
        self.engine_name = engine_name
        self.interval = max(20, int(interval_ms)) / 1000.0
        self.scale = scale
        self.multi = multi
        self.fuzzy = fuzzy
        self.confirm_needed = max(1, int(confirm_frames))
        self.auto_stop_after = max(0, int(auto_stop_after))
        self.tesseract_path = tesseract_path
        self.verify = bool(verify)

        self.on_code = on_code
        self.on_correction = on_correction
        self.on_status = on_status
        self.on_scan = on_scan
        self.on_preview = on_preview

        self._stop_event = threading.Event()
        self._paused = threading.Event()
        # 用有序字典当 LRU：长时间挂机时不会无限累积（之前是裸 set）
        self._accepted: OrderedDict[str, bool] = OrderedDict()
        self._verified: OrderedDict[str, bool] = OrderedDict()
        self._miss_streak = 0
        self._last_code = ""
        self._streak = 0
        self._scan_count = 0
        self._stop_deadline: float | None = None
        self._last_frame_sig: bytes | None = None
        self._last_candidates: list[str] = []
        self._votes: list[list[str]] = []
        self._last_text = ""          # 最近一轮 OCR 读到的原文（给失败诊断用）
        self._fail_since: float | None = None
        self._last_hint = ""
        self._hint_at = 0.0
        self.last_loop_ms = 0.0

    # ---- 外部控制 ----
    def stop(self) -> None:
        self._stop_event.set()

    def pause(self) -> None:
        self._paused.set()

    def resume(self) -> None:
        self._paused.clear()

    @property
    def stopped(self) -> bool:
        return self._stop_event.is_set()

    # ---- 内部工具 ----
    _MEMORY_LIMIT = 200

    def _remember(self, store: OrderedDict, code: str) -> None:
        """记住已处理过的码，并按 LRU 限制总量，避免长时间运行无限增长。"""
        store[code] = True
        store.move_to_end(code)
        while len(store) > self._MEMORY_LIMIT:
            store.popitem(last=False)

    def _frame_sig(self, img) -> bytes | None:
        """画面指纹：把截图缩到 64×32 取原始字节。

        画面完全静止时（挂机、过场动画、菜单），每轮重跑 OCR 纯属浪费；
        比对指纹相同就直接复用上一轮候选，CPU 占用可降到接近 0。
        """
        try:
            return img.resize((64, 32), Image.Resampling.BILINEAR).tobytes()
        except Exception:
            return None

    _VOTE_WINDOW = 5

    def _vote_candidates(self, candidates: list[str]) -> str | None:
        """最近若干帧的候选做多数投票（借鉴车牌识别里的 track-level voting）。

        单帧 OCR 偶尔会读错一位（ABC123 → ABC128）：只按"连续相同"判断时，
        读错一帧就把 streak 清零；而把最近 5 帧放在一起投票，正确码通常
        占多数，既更稳也不会拖慢确认。最终仍由 Tesseract 复核兜底。
        """
        self._votes.append(list(candidates[:3]))
        while len(self._votes) > self._VOTE_WINDOW:
            self._votes.pop(0)
        if not candidates:
            return None
        counts: dict[str, int] = {}
        for frame in self._votes:
            for code in frame:
                counts[code] = counts.get(code, 0) + 1
        if not counts:
            return None
        best, votes = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
        if votes >= self.confirm_needed and len(self._votes) >= self.confirm_needed:
            return best
        return None

    # ---- 失败诊断 ----
    _HINT_COOLDOWN = 6.0  # 两条失败提示之间至少隔这么久，避免画面抖动时来回刷

    def _note_miss(self, img) -> None:
        """连续没读出候选时，隔一段时间给一次「为什么」的说明。

        只在原因变化时发一次，且两条提示之间至少隔 6 秒，不刷屏；
        重新命中后由 run 循环清空，下次再失败会重新计时。
        """
        now = time.time()
        if self._fail_since is None:
            self._fail_since = now
            return
        if now - self._fail_since < FAIL_HINT_AFTER:
            return
        if now - self._hint_at < self._HINT_COOLDOWN:
            return
        hint = self._diagnose(img)
        if not hint or hint == self._last_hint:
            return
        self._last_hint = hint
        self._hint_at = now
        self._emit_status(hint, "warn")

    def _diagnose(self, img) -> str:
        """看这一帧到底是因为什么没认出码。"""
        try:
            w, h = img.size
        except Exception:
            return ""
        if w < 60 or h < 22:
            return f"区域太小（{w}×{h}），框大一点再试"
        try:
            from PIL import ImageStat

            var = ImageStat.Stat(img.convert("L")).var[0]
        except Exception:
            var = -1.0
        if 0 <= var < 10:
            return "区域几乎是纯色，可能被别的窗口挡住，或者框错了位置"
        if (self._last_text or "").strip():
            return "看到文字了，但里面没有「3 字母 + 3 数字」格式的码"
        return "区域内没看到文字，框选位置可能不对"

    # ---- 引擎 ----
    def _build_engines(self):
        fast = get_engine(
            self.engine_name,
            tesseract_path=self.tesseract_path,
            multi=self.multi,
            scale=self.scale,
        )
        verifier = None
        if self.verify and self.engine_name != "tesseract":
            verifier = get_engine("tesseract", tesseract_path=self.tesseract_path, multi=self.multi, scale=2)
        return fast, verifier

    def _recognize_fast(self, fast, img) -> list[str]:
        """主尺度识别；读不出候选时依次换缩放/锐化组合兜底。"""
        text = ""
        try:
            text = fast.recognize(img)
        except Exception as e:
            self._emit_status(f"OCR 异常：{e}", "error")
        cands = extract_candidates(text, fuzzy=self.fuzzy, limit=4) if text else []
        self._last_text = text
        if cands:
            return cands
        recognize_scale = getattr(fast, "recognize_scale", None)
        if not callable(recognize_scale):
            return []
        # 读到文字但提取不出码 → 多半是字体粘连，锐化 + 2x 再试；
        # 完全没读到文字   → 多半字太小或太大，试 4x / 2x。
        w, h = img.size
        big_area = w * h > 100_000
        if text.strip():
            attempts = ((2, True), (4, False)) if not big_area else ((2, True),)
        else:
            attempts = ((4, False), (2, False)) if not big_area else ((2, False),)
        for s, sharpen in attempts:
            if s == self.scale and not sharpen:
                continue
            try:
                try:
                    t2 = recognize_scale(img, s, sharpen)
                except TypeError:
                    t2 = recognize_scale(img, s)
            except Exception:
                t2 = ""
            if not t2:
                continue
            c2 = extract_candidates(t2, fuzzy=self.fuzzy, limit=4)
            if c2:
                self._last_text = t2
                return c2
        return []

    # ---- 主循环 ----
    def run(self) -> None:
        capture = None
        try:
            capture = ScreenCapture()
            fast, verifier = self._build_engines()
            if fast is None:
                self._emit_status("OCR 引擎不可用，请检查设置", "error")
                return

            self._emit_status("识别已启动", "ok")

            # 预热：系统 OCR 首次调用要加载语言模型（约 50ms 冷启动），
            # 先在 worker 线程跑一张空图，别让第一次真实命中承担这笔开销。
            if getattr(fast, "name", "") == "winocr":
                try:
                    fast.recognize(Image.new("RGB", (16, 16), "white"))
                except Exception:
                    pass
            while not self._stop_event.is_set():
                if self._paused.is_set():
                    # 暂停时用 wait 而不是 sleep 空转：几乎不占 CPU，
                    # 且 stop() 能立刻打断等待
                    self._stop_event.wait(0.1)
                    continue
                if self._stop_deadline is not None and time.time() >= self._stop_deadline:
                    self._emit_status("已触发自动停止，识别结束", "ok")
                    break

                loop_start = time.time()
                try:
                    img = capture.grab(self.area)
                except Exception as e:
                    self._emit_status(f"截图失败：{e}", "error")
                    time.sleep(0.5)
                    continue

                # 静帧跳过：画面和上一轮完全一样就不重跑 OCR，直接复用候选
                sig = self._frame_sig(img)
                static_frame = sig is not None and sig == self._last_frame_sig
                if static_frame:
                    candidates = list(self._last_candidates)
                else:
                    self._last_frame_sig = sig
                    if self.on_preview:
                        try:
                            self.on_preview(img)
                        except Exception:
                            pass
                    candidates = self._recognize_fast(fast, img)
                    self._last_candidates = list(candidates)

                # 深度兜底：连续多轮读不出，用 Tesseract 慢速高精度引擎补一次。
                # 画面没变化时不做兜底：同一张图重跑结果一样，纯粹白花 250ms。
                if not candidates and verifier is not None and not static_frame:
                    self._miss_streak += 1
                    if self._miss_streak >= DEEP_FALLBACK_EVERY:
                        self._miss_streak = 0
                        try:
                            vtext = verifier.recognize(img)
                        except Exception:
                            vtext = ""
                        if vtext:
                            candidates = extract_candidates(vtext, fuzzy=self.fuzzy, limit=4)
                            if candidates:
                                self._remember(self._verified, candidates[0])
                                self._emit_status("Tesseract 兜底命中", "info")
                else:
                    self._miss_streak = 0

                if candidates:
                    self._fail_since = None
                    self._last_hint = ""
                    code = candidates[0]
                    if code == self._last_code:
                        self._streak += 1
                    else:
                        self._last_code = code
                        self._streak = 1

                    # 优先用"连续 N 帧"；不够时再看最近 5 帧的多数投票，
                    # 抖动的单帧不会再把进度清零
                    confirmed = code if self._streak >= self.confirm_needed else self._vote_candidates(candidates)
                    if confirmed and confirmed not in self._accepted:
                        self._remember(self._accepted, confirmed)
                        self._scan_count += 1
                        # 1) 先输出，用户立刻可用
                        if self.on_code:
                            try:
                                self.on_code(confirmed)
                            except Exception:
                                pass
                        # 2) 再复核，冲突则修正（放独立线程，不阻塞下一轮扫描）
                        if verifier is not None and confirmed not in self._verified:
                            self._remember(self._verified, confirmed)
                            try:
                                snap = img.copy()
                            except Exception:
                                snap = img
                            threading.Thread(
                                target=self._verify_job,
                                args=(verifier, snap, confirmed),
                                daemon=True,
                                name="VerifyJob",
                            ).start()
                        if self.auto_stop_after and self._stop_deadline is None:
                            self._stop_deadline = time.time() + self.auto_stop_after
                else:
                    self._last_code = ""
                    self._streak = 0
                    self._vote_candidates([])
                    self._note_miss(img)

                self.last_loop_ms = (time.time() - loop_start) * 1000
                if self.on_scan:
                    try:
                        self.on_scan(self._scan_count, self.last_loop_ms)
                    except Exception:
                        pass

                remain = self.interval - (time.time() - loop_start)
                if remain > 0:
                    self._stop_event.wait(remain)
        finally:
            try:
                if capture is not None:
                    capture.close()
            except Exception:
                pass
            self._emit_status("识别已停止", "idle")

    def _verify_job(self, verifier, img, code: str) -> None:
        """复核任务：在独立线程里用 Tesseract 复核，结果不同则修正。"""
        try:
            vtext = verifier.recognize(img)
        except Exception:
            return
        cands = extract_candidates(vtext, fuzzy=self.fuzzy, limit=4) if vtext else []
        if not cands or cands[0] == code:
            return
        new = cands[0]
        if new in self._accepted:
            return
        # 复核结果与主结果差异过大时不自动改写，只提示存疑，避免把正确结果改错
        diff = sum(1 for a, b in zip(code, new) if a != b)
        if diff > 2:
            self._emit_status(f"复核结果存疑：主 {code} / 复核 {new}", "warn")
            return
        self._remember(self._accepted, new)
        self._emit_status(f"复核修正：{code} → {new}", "info")
        if self.on_correction:
            try:
                self.on_correction(code, new)
            except Exception:
                pass

    def _emit_status(self, message: str, level: str = "info") -> None:
        if self.on_status:
            try:
                self.on_status(message, level)
            except Exception:
                pass
