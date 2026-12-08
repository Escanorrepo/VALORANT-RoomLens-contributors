# -*- coding: utf-8 -*-
"""从 OCR 文本中提取「3 个字母 + 3 个数字」的房间码。

规则与该类房间码一致（例如 ABC123）；相比原实现做三点增强：
1. 双向纠错（不仅数字→字母，也做字母→数字）；
2. 输出多个候选并按可信度排序，供多帧投票使用；
3. 兼容 OCR 常见的粘连、空格、竖排换行。
"""
from __future__ import annotations

import re

# 屏幕字体里极易混淆的字符
DIGIT_TO_LETTER = {"0": "O", "1": "I", "5": "S", "8": "B", "4": "G"}
LETTER_TO_DIGIT = {"O": "0", "I": "1", "Z": "2", "S": "5", "B": "8", "G": "4"}

STRICT_RE = re.compile(r"^[A-Z]{3}[0-9]{3}$")
TOKEN_RE = re.compile(r"[A-Za-z0-9]{6}")
CLEAN_RE = re.compile(r"[^A-Za-z0-9]")


def clean(text: str) -> str:
    return CLEAN_RE.sub("", text or "").upper()


def correct_token(token: str, fuzzy: bool = True) -> str | None:
    """把 6 位 token 纠正成 3 字母 + 3 数字；无法纠正返回 None。"""
    token = (token or "").upper()
    if len(token) != 6:
        return None

    prefix, suffix = token[:3], token[3:]
    if fuzzy:
        prefix = "".join(DIGIT_TO_LETTER.get(ch, ch) for ch in prefix)
        suffix = "".join(LETTER_TO_DIGIT.get(ch, ch) for ch in suffix)
    candidate = prefix + suffix
    return candidate if STRICT_RE.match(candidate) else None


def extract_candidates(text: str, fuzzy: bool = True, limit: int = 8) -> list[str]:
    """从一段 OCR 文本中提取所有可能的房间码候选，按出现次数排序。"""
    if not text:
        return []

    found: dict[str, int] = {}

    # 先按原始文本切 token，作为出现次数基准
    for token in TOKEN_RE.findall(text):
        code = correct_token(token, fuzzy=fuzzy)
        if code:
            found[code] = found.get(code, 0) + 1

    # 再扫一遍去噪文本，处理空格/标点把码拆开的情况。
    # 这里只补充前面没抓到的候选：同一个码如果已被 TOKEN_RE 计数，
    # 滑动窗口再计一次会翻倍，排序就失真了。
    flat = clean(text)
    for i in range(0, max(0, len(flat) - 5)):
        token = flat[i:i + 6]
        code = correct_token(token, fuzzy=fuzzy)
        if code and code not in found:
            found[code] = 1

    ranked = sorted(found.items(), key=lambda kv: (-kv[1], kv[0]))
    return [code for code, _ in ranked[:limit]]


def best_code(text: str, fuzzy: bool = True) -> str | None:
    cands = extract_candidates(text, fuzzy=fuzzy, limit=1)
    return cands[0] if cands else None
