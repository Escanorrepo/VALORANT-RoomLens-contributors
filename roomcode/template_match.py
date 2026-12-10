# -*- coding: utf-8 -*-
"""模板匹配识别：直播画面 → 6 位房间码（3 字母 + 3 数字）。

为什么不用 OCR：游戏字体固定、码位置固定，模板匹配比 OCR 快一个数量级
（单帧 <2ms 对比 50~250ms），且在弱机上也稳。

流程：
    画面比例裁 ROI → 灰度 → 4x LANCZOS 放大 → 二值化（>165 为白字）
    → 列投影切 6 个字符 → 归一化到 64x64（高 56）→ NCC 模板匹配
    → 位置约束（前 3 位只比 A-Z，后 3 位只比 0-9）→ 拼码

ROI 比例来自 1920x1080 实测弹窗（房间代码输入框内文字区），
按画面宽高等比换算，720p/900p/1440p 都适用。
"""
from __future__ import annotations

import os

try:
    import numpy as np
except ImportError:  # 直播组件按需安装：没装时模块仍能导入，识别时再补
    np = None

from PIL import Image

from .assets import asset_path

TPL_SIZE = 64
TALL = 56
UP = 4
BIN_THRESHOLD = 165
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"

# 文字区比例（x0, y0, x1, y1）
BASE_ROI = (0.3880, 0.4574, 0.4297, 0.4787)
# 主播窗口/分辨率可能有细微差异：在主 ROI 周围再做几组小幅放宽的尝试
ROI_VARIANTS = (
    BASE_ROI,
    (0.3850, 0.4550, 0.4330, 0.4810),
    (0.3905, 0.4590, 0.4270, 0.4770),
    (0.3865, 0.4535, 0.4315, 0.4825),
)

# 单字符最低相关性，低于此值认为不是房间码。真码实测最低 0.79，
# 阈值放在 0.70：卡牌/装饰文字切出的"假 6 段"会被挡掉。
MIN_CHAR_SCORE = 0.70

_templates: dict[str, np.ndarray] | None = None
_templates_aspect: dict[str, float] = {}
_batches: dict = {}


class _Batch:
    """一组字符模板的向量化表示，供整批 NCC/L1 一次算完。"""

    __slots__ = ("mat", "mat0", "norm", "aspect", "chars")

    def __init__(self, chars: str, templates: dict[str, np.ndarray]):
        self.chars = chars
        rows = np.stack([templates[ch].reshape(-1) for ch in chars])
        self.mat = rows
        mean = rows.mean(axis=1, keepdims=True)
        self.mat0 = rows - mean
        self.norm = np.sqrt((self.mat0 ** 2).sum(axis=1)) + 1e-6
        self.aspect = np.array([_templates_aspect[ch] for ch in chars], dtype=np.float32)

    def score(self, norm: np.ndarray, aspect: float) -> tuple[int, float]:
        i0 = norm - norm.mean()
        i_norm = float(np.sqrt((i0 ** 2).sum())) + 1e-6
        corr = (self.mat0 @ i0) / (self.norm * i_norm)
        l1 = np.abs(self.mat - norm).mean(axis=1)
        s = corr - 0.6 * l1
        s[np.abs(self.aspect - aspect) > 0.18] -= 0.08
        idx = int(np.argmax(s))
        return idx, float(s[idx])


def _char_aspect(mask: np.ndarray) -> float:
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return 1.0
    return (xs.max() - xs.min() + 1) / max(1, (ys.max() - ys.min() + 1))


def load_templates() -> dict[str, np.ndarray]:
    """延迟加载 36 个字符模板（64x64，白底黑字 → 归一化浮点）。"""
    global _templates
    if _templates is not None:
        return _templates
    out: dict[str, np.ndarray] = {}
    out_aspect: dict[str, float] = {}
    for ch in LETTERS + DIGITS:
        path = asset_path(os.path.join("font_tpl", f"{ch}.png"))
        if not os.path.exists(path):
            continue
        with Image.open(path) as im:
            arr = np.asarray(im.convert("L"), dtype=np.float32) / 255.0
        out[ch] = arr
        out_aspect[ch] = _char_aspect(arr > 0.5)
    if len(out) < 30:
        raise FileNotFoundError(f"字符模板缺失（只有 {len(out)} 个）：{asset_path('font_tpl')}")
    _templates = out
    _templates_aspect.clear()
    _templates_aspect.update(out_aspect)
    _batches.clear()
    _batches["letters"] = _Batch(LETTERS, out)
    _batches["digits"] = _Batch(DIGITS, out)
    return out


def _normalize(mask: np.ndarray) -> np.ndarray | None:
    """裁到字符实际 bbox，等比缩放到高 56，贴在 64x64 画布中间。"""
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return None
    sub = mask[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    img = Image.fromarray((sub * 255).astype(np.uint8))
    w = max(1, round(img.width * TALL / max(1, img.height)))
    if w > TPL_SIZE:  # 极宽字符等比缩回去
        w = TPL_SIZE
    img = img.resize((w, TALL), Image.Resampling.LANCZOS)
    canvas = Image.new("L", (TPL_SIZE, TPL_SIZE), 0)
    canvas.paste(img, ((TPL_SIZE - w) // 2, (TPL_SIZE - TALL) // 2))
    return np.asarray(canvas, dtype=np.float32) / 255.0


def _cut_chars(mask: np.ndarray) -> list[np.ndarray]:
    """列投影切字符，返回每个字符的二值 mask。"""
    cols = mask.any(axis=0)
    segs: list[tuple[int, int]] = []
    start = None
    for i, v in enumerate(cols):
        if v and start is None:
            start = i
        elif not v and start is not None:
            segs.append((start, i - 1))
            start = None
    if start is not None:
        segs.append((start, len(cols) - 1))

    chars: list[np.ndarray] = []
    for x0, x1 in segs:
        block = mask[:, x0: x1 + 1]
        rows = np.where(block.any(axis=1))[0]
        if len(rows) == 0:
            continue
        chars.append(block[rows.min(): rows.max() + 1, :])
    return chars


def _ncc(t: np.ndarray, i: np.ndarray) -> float:
    """相关性 + L1 距离的混合分数。

    只比相关性时 D/Q 会和 O 打平（三者轮廓接近），叠加像素级 L1 距离后，
    笔画位置/缺口差异会被放大，实测能稳定区分 D/Q/O 与 0/O 这类对子。
    """
    t0 = t - t.mean()
    i0 = i - i.mean()
    denom = (np.sqrt((t0 * t0).sum()) * np.sqrt((i0 * i0).sum())) + 1e-6
    corr = float((t0 * i0).sum() / denom)
    l1 = float(np.abs(t - i).mean())
    return corr - 0.6 * l1


def _recognize_roi(frame_gray: np.ndarray, roi: tuple[float, float, float, float]):
    h, w = frame_gray.shape
    x0, y0, x1, y1 = roi
    box = (round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h))
    if box[2] - box[0] < 12 or box[3] - box[1] < 6:
        return None
    crop = frame_gray[box[1]: box[3], box[0]: box[2]]
    up = np.asarray(
        Image.fromarray(crop).resize(
            (crop.shape[1] * UP, crop.shape[0] * UP), Image.Resampling.LANCZOS
        ),
        dtype=np.uint8,
    )
    mask = up > BIN_THRESHOLD
    chars = _cut_chars(mask)
    if len(chars) != 6:  # 照片弹窗里偶尔 5/7 段，全部交给下一组 ROI 变体重试
        return None

    templates = load_templates()
    code_parts: list[str] = []
    scores: list[float] = []
    for idx, ch_mask in enumerate(chars):
        norm = _normalize(ch_mask)
        if norm is None:
            return None
        aspect = _char_aspect(ch_mask)
        batch = _batches["letters" if idx < 3 else "digits"]
        best_i, best_score = batch.score(norm.reshape(-1), aspect)
        if best_score < MIN_CHAR_SCORE:
            return None
        code_parts.append(batch.chars[best_i])
        scores.append(best_score)
    return "".join(code_parts), min(scores), scores


def _ensure_numpy():
    """直播组件未安装时，先从用户组件目录激活再导入 numpy。"""
    global np
    if np is None:
        from . import live_support

        live_support.activate()
        import numpy as _np

        np = _np
    return np


# 覆盖全部 ROI 变体的外框（先裁这一小块再转灰度，避免对 1080p 整帧做转换）
OUTER_ROI = (0.3780, 0.4480, 0.4420, 0.4880)


def recognize(frame: Image.Image) -> dict | None:
    """识别一帧画面。

    返回 {"code": "VQA885", "score": 0.98, "chars": [...], "roi": (...)}；
    没看到房间码返回 None。
    """
    if not isinstance(frame, Image.Image):
        return None
    _ensure_numpy()
    w, h = frame.size
    ox0, oy0, ox1, oy1 = OUTER_ROI
    box = (round(ox0 * w), round(oy0 * h), round(ox1 * w), round(oy1 * h))
    if box[2] - box[0] < 12 or box[3] - box[1] < 6:
        return None
    # 只转换这一小块（约 100x40），比对整帧转灰度快一个数量级
    gray = np.asarray(frame.crop(box).convert("L"), dtype=np.uint8)
    cw, chh = gray.shape[1], gray.shape[0]
    for roi in ROI_VARIANTS:
        local = (
            (roi[0] * w - box[0]) / cw,
            (roi[1] * h - box[1]) / chh,
            (roi[2] * w - box[0]) / cw,
            (roi[3] * h - box[1]) / chh,
        )
        try:
            hit = _recognize_roi(gray, local)
        except Exception:
            continue
        if hit is None:
            continue
        code, score, chars = hit
        return {"code": code, "score": round(score, 4), "chars": [round(c, 3) for c in chars], "roi": roi}
    return None


def recognize_image_file(path: str) -> dict | None:
    """测试用：从图片文件识别。"""
    _ensure_numpy()
    with Image.open(path) as im:
        return recognize(im.convert("RGB"))

