# -*- coding: utf-8 -*-
"""Qt 界面层（PySide6）。与 ui.py 并存，用 --qt 启动。

业务全在 roomcode.controller，这里只负责显示与转发。视觉参考同类
OCR 工具的成熟骨架：顶栏状态 + 分段页签 + 左参数右结果。
"""
from __future__ import annotations

import json
import os
import platform
import re
import sys
import threading
import time
import webbrowser

from PIL import Image
from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import __version__ as APP_VERSION
from . import clipboard, donate, glass, identity, live_support, rapidocr_support, winhide
from .assets import icon_file
from .config import APP_TITLE, Config, data_dir
from .controller import Controller
from .extractor import STRICT_RE
from .hotkey import HOTKEY_CHOICES, GlobalHotkeys, hotkey_label
from .ocr_engine import engine_status, find_tesseract, prewarm_tesseract
from .update import DEFAULT_REPO, forced as update_forced  # noqa: F401  (保留 DEFAULT_REPO 供更新模块复用)

FONT_UI = "Segoe UI Variable"
FONT_EN = "Segoe UI Variable"
FONT_MONO = "Consolas"
# Qt 的字体回退按列表顺序找，中文落到雅黑，拉丁字母优先用可变版 Segoe UI
FONT_STACK = '"Segoe UI Variable", "Microsoft YaHei UI", "Segoe UI"'

# ---------------------------------------------------------------- 主题
# 两套配色都按「设计 token」组织，QSS 由 build_qss 统一生成，切换主题只换字典。
# 深色参考 Adobe 系列（#1E1E1E 底 / #252526 面板 / #E6E6E6 字）和 OBS（冷灰 + 高亮蓝）。
LIGHT = {
    "BG": "qradialgradient(cx:0.12, cy:-0.18, radius:1.7, fx:0.12, fy:-0.18, stop:0 #FFFFFF, stop:0.28 #FAFCFF, stop:0.66 #ECF3FC, stop:1 #DEE9F7)",
    "BG_STOPS": [
        (0.00, (255, 255, 255)),
        (0.28, (250, 252, 255)),
        (0.66, (236, 243, 252)),
        (1.00, (222, 233, 247)),
    ],
    "BG_CENTER": (0.12, -0.18),
    "BG_RADIUS": 1.7,
    "CARD": "rgba(255, 255, 255, 240)",
    "CARD_SOLID": "#FFFFFF",
    "BORDER": "rgba(194, 208, 232, 215)",
    "TEXT": "#111827",
    "MUTED": "#6B7280",
    "FAINT": "#9CA3AF",
    "ACCENT": "#007AFF",
    "ACCENT_HOVER": "#0066CC",
    "ACCENT_PRESS": "#0059B3",
    # 主按钮：顶部一道细高光 + 纯色主体，比三段渐变干净，不会出现塑料色带
    "BTN_TOP": "#2E90FF",
    "BTN": "#007AFF",
    "BTN_HOVER_TOP": "#5AA4FF",
    "BTN_HOVER": "#1A88FF",
    "BTN_PRESS": "#0062CC",
    "GHOST_BG": "rgba(255, 255, 255, 168)",
    "GHOST_HOVER": "rgba(255, 255, 255, 228)",
    "OK": "#22A552",
    "OK_SOFT": "rgba(52, 199, 89, 10)",
    "WARN": "#D97706",
    "DANGER": "#FF3B30",
    "SOFT_BG": "#F4F5F8",
    "INPUT": "rgba(255, 255, 255, 245)",
    "ROW_BORDER": "#F1F3F7",
    "HOVER": "#F2F3F7",
    "PRESS": "#E9EBF0",
    "HIST_BORDER": "#EEF1F5",
    "HIST_HOVER": "#F7FAFF",
    "HIST_HOVER_BORDER": "#D8E6FF",
    "SEL_BG": "#E8F1FF",
    "SCROLL": "#D3D7DE",
    "SCROLL_HOVER": "#BFC4CD",
    "BROWSER_BG": "#F7F8FA",
    "BROWSER_BORDER": "#EFF1F4",
    "DISABLED": "#C3C8D0",
    "DISABLED_BORDER": "#EDEFF3",
    "STOP": "#2B303B",
    "STOP_HOVER": "#3A4150",
    "STOP_PRESS": "#22262F",
    "SHADOW": "30, 48, 86, 22",
    "SEG_TRACK": "#EAECF1",
    "SEG_THUMB": "#FFFFFF",
    "SWITCH_OFF": "#D6DAE1",
    "KEYCAP_BG": "rgba(255, 255, 255, 245)",
    "KEYCAP_BORDER": "#D7DFEC",
    "KEYCAP_FG": "#1F2937",
    "CODE_EMPTY": "#C3C8D0",
    "CODE_DASH": "#E2E7EF",
    "PREVIEW_EMPTY": "#CFD6E2",
    "PREVIEW_BG": "#0F1319",
    "TOAST_OK_BG": "#EAF8EF",
    "TOAST_WARN_BG": "#FFF4E5",
    "TOAST_ERR_BG": "#FFEDEC",
    "TITLEBAR": "#F7FAFF",
    # Liquid Glass：卡片自绘用的分层颜色（填充 / 顶部高光 / 描边 / 底部暗边）
    "GLASS_FILL": (255, 255, 255, 124),
    "GLASS_TOP": (255, 255, 255, 86),
    "GLASS_EDGE": (255, 255, 255, 190),
    "GLASS_SHADE": (70, 110, 180, 36),
    "GLASS_HI": "#FFFFFF",
    "GLASS_LO": "#F1F5FC",
    "EDGE_LINE": (186, 202, 228, 205),
    "EDGE_QSS": "rgba(186, 202, 228, 205)",
    "AURORA": [
        (0.04, -0.06, 0.86, (96, 170, 255, 44)),
        (0.94, 0.10, 0.68, (152, 132, 255, 28)),
        (0.30, 1.08, 0.74, (58, 130, 242, 36)),
        (0.78, 0.66, 0.52, (176, 156, 255, 18)),
    ],
    "CARD_DISP": [
        (0.00, (120, 200, 255, 70)),
        (0.34, (255, 255, 255, 132)),
        (0.70, (198, 158, 255, 74)),
        (1.00, (140, 186, 255, 60)),
    ],
    # iOS 设置页图标的七种色，只用在图标底板上，界面主体仍是蓝白
    "T_BLUE": "#007AFF",
    "T_GREEN": "#34C759",
    "T_ORANGE": "#FF9500",
    "T_PURPLE": "#AF52DE",
    "T_CYAN": "#32ADE6",
    "T_GRAY": "#8E8E93",
    "T_RED": "#FF3B30",
}

DARK = {
    "BG": "qradialgradient(cx:0.12, cy:-0.18, radius:1.7, fx:0.12, fy:-0.18, stop:0 #3A4252, stop:0.30 #22262E, stop:1 #101216)",
    "BG_STOPS": [
        (0.00, (58, 66, 82)),
        (0.30, (34, 38, 46)),
        (1.00, (16, 18, 22)),
    ],
    "BG_CENTER": (0.12, -0.18),
    "BG_RADIUS": 1.7,
    "CARD": "rgba(41, 47, 58, 244)",
    "CARD_SOLID": "#292F3A",
    "BORDER": "rgba(78, 88, 105, 210)",
    "TEXT": "#E7EBF3",
    "MUTED": "#A3ACBC",
    "FAINT": "#727B8C",
    "ACCENT": "#3D8BFD",
    "ACCENT_HOVER": "#5AA0FF",
    "ACCENT_PRESS": "#2F79E8",
    "BTN_TOP": "#3D9BFF",
    "BTN": "#0A84FF",
    "BTN_HOVER_TOP": "#63B0FF",
    "BTN_HOVER": "#1E8CFF",
    "BTN_PRESS": "#006FDD",
    "GHOST_BG": "rgba(255, 255, 255, 20)",
    "GHOST_HOVER": "rgba(255, 255, 255, 38)",
    "OK": "#4ADE80",
    "OK_SOFT": "rgba(48, 209, 88, 24)",
    "WARN": "#FBBF24",
    "DANGER": "#F87171",
    "SOFT_BG": "#20242C",
    "INPUT": "rgba(46, 53, 66, 248)",
    "ROW_BORDER": "#333A46",
    "HOVER": "#333A47",
    "PRESS": "#3C4452",
    "HIST_BORDER": "#39414E",
    "HIST_HOVER": "#2E3644",
    "HIST_HOVER_BORDER": "#4A6288",
    "SEL_BG": "#2C3E58",
    "SCROLL": "#3F4754",
    "SCROLL_HOVER": "#515B6B",
    "BROWSER_BG": "#20242C",
    "BROWSER_BORDER": "#333A46",
    "DISABLED": "#5C6676",
    "DISABLED_BORDER": "#2E3542",
    "STOP": "#40485A",
    "STOP_HOVER": "#4C566B",
    "STOP_PRESS": "#363D4C",
    "SHADOW": "0, 0, 0, 95",
    "SEG_TRACK": "#1E232B",
    "SEG_THUMB": "#3A424F",
    "SWITCH_OFF": "#4A5364",
    "KEYCAP_BG": "rgba(58, 66, 79, 250)",
    "KEYCAP_BORDER": "#4B5464",
    "KEYCAP_FG": "#E7EBF3",
    "CODE_EMPTY": "#6B7485",
    "CODE_DASH": "#3A424F",
    "PREVIEW_EMPTY": "#4A5364",
    "PREVIEW_BG": "#0B0E12",
    "TOAST_OK_BG": "#17392A",
    "TOAST_WARN_BG": "#3A2E12",
    "TOAST_ERR_BG": "#3B1D1D",
    "TITLEBAR": "#1A1E25",
    "GLASS_FILL": (46, 54, 68, 148),
    "GLASS_TOP": (255, 255, 255, 26),
    "GLASS_EDGE": (255, 255, 255, 52),
    "GLASS_SHADE": (0, 0, 0, 76),
    "GLASS_HI": "#3A4250",
    "GLASS_LO": "#2A303B",
    "EDGE_LINE": (88, 100, 120, 225),
    "EDGE_QSS": "rgba(88, 100, 120, 225)",
    "AURORA": [
        (0.04, -0.06, 0.88, (52, 118, 234, 70)),
        (0.94, 0.06, 0.70, (122, 70, 212, 42)),
        (0.32, 1.08, 0.76, (26, 78, 172, 58)),
    ],
    "CARD_DISP": [
        (0.00, (96, 184, 255, 88)),
        (0.34, (255, 255, 255, 56)),
        (0.70, (182, 126, 255, 82)),
        (1.00, (110, 152, 255, 62)),
    ],
    "T_BLUE": "#0A84FF",
    "T_GREEN": "#30D158",
    "T_ORANGE": "#FF9F0A",
    "T_PURPLE": "#BF5AF2",
    "T_CYAN": "#64D2FF",
    "T_GRAY": "#8E8E93",
    "T_RED": "#FF453A",
}

# ---------------------------------------------------------------- App Craft Clear
# 表镜无色版：天光柔底、去掉紫粉光晕、卡片压薄、玻璃高光收窄。
# 只改配色与视觉参数，不动布局与任何识别逻辑。
LIGHT.update({
    "BG": "qradialgradient(cx:0.06, cy:-0.20, radius:1.7, fx:0.06, fy:-0.20, stop:0 #FFFFFF, stop:0.30 #F7FAFE, stop:0.68 #E8F0F9, stop:1 #DDE8F4)",
    "BG_STOPS": [(0.00, (255, 255, 255)), (0.30, (247, 250, 254)), (0.68, (232, 240, 249)), (1.00, (221, 232, 244))],
    "BG_CENTER": (0.06, -0.20),
    "CARD": "rgba(255, 255, 255, 214)",
    "CARD_SOLID": "#FFFFFF",
    "BORDER": "rgba(16, 40, 68, 34)",
    "TEXT": "#16202C",
    "MUTED": "#4C5C70",
    "FAINT": "#6E7E92",
    "ACCENT": "#2E86D8",
    "ACCENT_HOVER": "#3F97E8",
    "ACCENT_PRESS": "#2470BC",
    "BTN_TOP": "#64B6F2",
    "BTN": "#2E86D8",
    "BTN_HOVER_TOP": "#7CC4F7",
    "BTN_HOVER": "#3F97E8",
    "BTN_PRESS": "#2470BC",
    "GHOST_BG": "rgba(255, 255, 255, 150)",
    "GHOST_HOVER": "rgba(255, 255, 255, 210)",
    "OK": "#0E9C7E",
    "OK_SOFT": "rgba(14, 156, 126, 18)",
    "WARN": "#C77A1E",
    "DANGER": "#D24B3E",
    "SOFT_BG": "#EEF2F7",
    "INPUT": "rgba(255, 255, 255, 230)",
    "ROW_BORDER": "#E4EAF1",
    "HOVER": "#EDF1F7",
    "PRESS": "#E3E9F1",
    "HIST_BORDER": "#E4EAF1",
    "HIST_HOVER": "#F6F9FD",
    "HIST_HOVER_BORDER": "#CADFF5",
    "SEL_BG": "#E3F0FC",
    "SCROLL": "#CBD5E1",
    "SCROLL_HOVER": "#B4C1D1",
    "BROWSER_BG": "#F6F8FB",
    "BROWSER_BORDER": "#E7EDF4",
    "DISABLED": "#B9C2CE",
    "DISABLED_BORDER": "#E7ECF3",
    "STOP": "#3E4753",
    "STOP_HOVER": "#4C5664",
    "STOP_PRESS": "#333B46",
    "SHADOW": "23, 42, 68, 26",
    "SEG_TRACK": "#E6EBF2",
    "SEG_THUMB": "#FFFFFF",
    "SWITCH_OFF": "#D3DAE3",
    "KEYCAP_BG": "rgba(255, 255, 255, 235)",
    "KEYCAP_BORDER": "#DCE4EE",
    "KEYCAP_FG": "#24303D",
    "CODE_EMPTY": "#BCC7D4",
    "CODE_DASH": "#DFE6EF",
    "PREVIEW_EMPTY": "#C2CCD9",
    "PREVIEW_BG": "#0E141C",
    "TOAST_OK_BG": "#E9F7F1",
    "TOAST_WARN_BG": "#FBF2E4",
    "TOAST_ERR_BG": "#FBEBE9",
    "TITLEBAR": "#F5F9FD",
    "GLASS_FILL": (255, 255, 255, 150),
    "GLASS_TOP": (255, 255, 255, 46),
    "GLASS_EDGE": (255, 255, 255, 170),
    "GLASS_SHADE": (40, 86, 140, 18),
    "GLASS_HI": "#FFFFFF",
    "GLASS_LO": "#F0F5FB",
    "EDGE_LINE": (16, 40, 68, 26),
    "EDGE_QSS": "rgba(16, 40, 68, 26)",
    "AURORA": [
        (0.02, -0.08, 0.92, (120, 186, 255, 26)),
        (0.96, 0.02, 0.66, (255, 226, 188, 18)),
        (0.26, 1.06, 0.82, (96, 210, 196, 18)),
    ],
    "CARD_DISP": [
        (0.00, (255, 255, 255, 150)),
        (0.36, (255, 255, 255, 60)),
        (0.72, (150, 196, 240, 40)),
        (1.00, (255, 255, 255, 90)),
    ],
    "T_BLUE": "#2E86D8",
    "T_GREEN": "#0E9C7E",
    "T_ORANGE": "#C77A1E",
    "T_PURPLE": "#5B7FA6",
    "T_CYAN": "#2AA3B8",
    "T_GRAY": "#7E8B9C",
    "T_RED": "#D24B3E",
})

DARK.update({
    "BG": "qradialgradient(cx:0.06, cy:-0.20, radius:1.7, fx:0.06, fy:-0.20, stop:0 #1A2431, stop:0.32 #121A24, stop:1 #0B0F15)",
    "BG_STOPS": [(0.00, (26, 36, 49)), (0.32, (18, 26, 36)), (1.00, (11, 15, 21))],
    "CARD": "rgba(255, 255, 255, 13)",
    "CARD_SOLID": "#161D27",
    "BORDER": "rgba(255, 255, 255, 22)",
    "TEXT": "#E9EFF7",
    "MUTED": "#A9B6C7",
    "FAINT": "#78889C",
    "ACCENT": "#6FC3FF",
    "ACCENT_HOVER": "#8FD2FF",
    "ACCENT_PRESS": "#4FA9E8",
    "BTN_TOP": "#7FD0FF",
    "BTN": "#3E9CD8",
    "BTN_HOVER_TOP": "#9DDCFF",
    "BTN_HOVER": "#55ABE4",
    "BTN_PRESS": "#2F86BE",
    "GHOST_BG": "rgba(255, 255, 255, 18)",
    "GHOST_HOVER": "rgba(255, 255, 255, 34)",
    "OK": "#5FE3C0",
    "OK_SOFT": "rgba(95, 227, 192, 20)",
    "WARN": "#E0A24A",
    "DANGER": "#E3705F",
    "SOFT_BG": "#131A24",
    "INPUT": "rgba(255, 255, 255, 14)",
    "ROW_BORDER": "#1F2A36",
    "HOVER": "#1A2431",
    "PRESS": "#22303F",
    "HIST_BORDER": "#1F2A36",
    "HIST_HOVER": "#1A2431",
    "HIST_HOVER_BORDER": "#2C4763",
    "SEL_BG": "#1D3A52",
    "SCROLL": "#2C3A49",
    "SCROLL_HOVER": "#3B4C5E",
    "BROWSER_BG": "#101823",
    "BROWSER_BORDER": "#1F2A36",
    "DISABLED": "#4A5768",
    "DISABLED_BORDER": "#202B38",
    "STOP": "#2B3542",
    "STOP_HOVER": "#394554",
    "STOP_PRESS": "#222A35",
    "SHADOW": "0, 0, 0, 110",
    "SEG_TRACK": "#131A24",
    "SEG_THUMB": "#27323F",
    "SWITCH_OFF": "#34404F",
    "KEYCAP_BG": "rgba(255, 255, 255, 12)",
    "KEYCAP_BORDER": "#2A3644",
    "KEYCAP_FG": "#DCE6F1",
    "CODE_EMPTY": "#5C6B7E",
    "CODE_DASH": "#2A3644",
    "PREVIEW_EMPTY": "#465366",
    "PREVIEW_BG": "#080C11",
    "TOAST_OK_BG": "#12332A",
    "TOAST_WARN_BG": "#33280F",
    "TOAST_ERR_BG": "#331A18",
    "TITLEBAR": "#0F151D",
    "GLASS_FILL": (28, 36, 47, 140),
    "GLASS_TOP": (255, 255, 255, 18),
    "GLASS_EDGE": (255, 255, 255, 36),
    "GLASS_SHADE": (0, 0, 0, 60),
    "GLASS_HI": "#1B2431",
    "GLASS_LO": "#121923",
    "EDGE_LINE": (255, 255, 255, 24),
    "EDGE_QSS": "rgba(255, 255, 255, 24)",
    "AURORA": [
        (0.02, -0.08, 0.90, (60, 130, 220, 40)),
        (0.94, 0.04, 0.70, (40, 180, 160, 24)),
        (0.30, 1.05, 0.80, (30, 90, 170, 34)),
    ],
    "CARD_DISP": [
        (0.00, (255, 255, 255, 60)),
        (0.36, (255, 255, 255, 18)),
        (0.72, (110, 180, 230, 28)),
        (1.00, (255, 255, 255, 34)),
    ],
    "T_BLUE": "#6FC3FF",
    "T_GREEN": "#5FE3C0",
    "T_ORANGE": "#E0A24A",
    "T_PURPLE": "#8FA8C8",
    "T_CYAN": "#58C4D8",
    "T_GRAY": "#8E9AAB",
    "T_RED": "#E3705F",
})

PAL = dict(LIGHT)
BG = PAL["BG"]
CARD = PAL["CARD"]
BORDER = PAL["BORDER"]
TEXT = PAL["TEXT"]
MUTED = PAL["MUTED"]
FAINT = PAL["FAINT"]
ACCENT = PAL["ACCENT"]
ACCENT_HOVER = PAL["ACCENT_HOVER"]
OK = PAL["OK"]
OK_SOFT = PAL["OK_SOFT"]
WARN = PAL["WARN"]
DANGER = PAL["DANGER"]
SOFT_BG = PAL["SOFT_BG"]

GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$")
DEFAULT_W, DEFAULT_H = 1240, 860


def squircle_path(rect: QRectF, radius: float) -> QPainterPath:
    """连续曲率圆角（iOS squircle 的近似）。

    普通 border-radius 是正圆弧，拐角和直线交接处有明显折点；
    这里把贝塞尔控制点往角心外拉，曲率连续过渡，视觉上更「饱满」。
    """
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    r = min(radius, w / 2.0, h / 2.0)
    c = r * 0.58
    k = r * 0.92
    path = QPainterPath()
    path.moveTo(x + r, y)
    path.lineTo(x + w - r, y)
    path.cubicTo(x + w - r + c, y, x + w, y + r - k, x + w, y + r)
    path.lineTo(x + w, y + h - r)
    path.cubicTo(x + w, y + h - r + c, x + w - r + k, y + h, x + w - r, y + h)
    path.lineTo(x + r, y + h)
    path.cubicTo(x + r - c, y + h, x, y + h - r + k, x, y + h - r)
    path.lineTo(x, y + r)
    path.cubicTo(x, y + r - c, x + r - k, y, x + r, y)
    path.closeSubpath()
    return path


def build_qss(p: dict) -> str:
    """按配色 token 生成整套 QSS，切换主题时整块重建。"""
    return f"""
QWidget {{
    font-family: {FONT_STACK};
    font-size: 13px;
    color: {p['TEXT']};
}}
QMainWindow, QWidget#Root {{ background: transparent; }}
QWidget#Page {{ background: transparent; }}
QFrame#Card {{
    background: transparent;
    border: none;
}}
QFrame#SaveBar {{
    background: transparent;
    border: none;
}}
QFrame#Row {{
    background: transparent;
    border: none;
    border-bottom: 1px solid {p['ROW_BORDER']};
}}
QLabel#RowTitle {{
    background: transparent;
    color: {p['TEXT']};
    font-size: 15px;
    font-weight: 500;
}}
QFrame#HistRow {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {p['GLASS_HI']}, stop:1 {p['GLASS_LO']});
    border: 1px solid {p['EDGE_QSS']};
    border-radius: 14px;
}}
QFrame#HistRow:hover {{
    background: {p['HIST_HOVER']};
    border-color: {p['HIST_HOVER_BORDER']};
}}
QLabel#Muted {{ color: {p['MUTED']}; font-size: 13px; }}
QLabel#Faint {{ color: {p['FAINT']}; font-size: 12px; }}
QLabel#CardTitle {{ color: {p['MUTED']}; font-size: 12px; font-weight: 600; letter-spacing: 0.6px; }}
QLabel#SectionTitle {{ color: {p['TEXT']}; font-size: 15px; font-weight: 600; }}
QPushButton#Primary {{
    background: {p['BTN']};
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 24%);
    border-radius: 23px;
    font-size: 15px;
    font-weight: 600;
}}
QPushButton#Primary:hover {{
    background: {p['BTN_HOVER']};
}}
QPushButton#Primary:pressed {{
    background: {p['BTN_PRESS']};
    border-color: rgba(255, 255, 255, 18%);
}}
/* 停止是常规动作，不该用危险红；红色只留给真正的错误 */
QPushButton#Primary[role="stop"] {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #3A404D, stop:1 #232833);
    border: 1px solid rgba(255, 255, 255, 16%);
}}
QPushButton#Primary[role="stop"]:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #454C5C, stop:1 #2B303B);
}}
QPushButton#Primary[role="stop"]:pressed {{ background: #1E222A; }}
QPushButton#Ghost {{
    background: {p['GHOST_BG']};
    border: 1px solid {p['EDGE_QSS']};
    border-radius: 15px;
    color: {p['TEXT']};
    font-size: 13px;
    font-weight: 500;
    padding: 7px 16px;
}}
QPushButton#Ghost:hover {{
    background: {p['GHOST_HOVER']};
    border-color: {p['HIST_HOVER_BORDER']};
}}
QPushButton#Ghost:pressed {{
    background: {p['PRESS']};
    border-color: {p['EDGE_QSS']};
}}
QPushButton#Ghost:disabled {{ color: {p['DISABLED']}; border-color: {p['DISABLED_BORDER']}; }}
QPushButton#Mini {{
    background: {p['GHOST_BG']};
    border: 1px solid {p['EDGE_QSS']};
    border-radius: 11px;
    color: {p['TEXT']};
    font-size: 12px;
    padding: 3px 10px;
}}
QPushButton#Mini:hover {{ background: {p['GHOST_HOVER']}; border-color: {p['HIST_HOVER_BORDER']}; }}
QPushButton#Mini:pressed {{ background: {p['PRESS']}; }}
QPushButton#Link {{
    background: transparent;
    border: none;
    color: {p['ACCENT']};
    font-size: 13px;
    font-weight: 600;
    padding: 0;
}}
QPushButton#Link:hover {{ color: {p['ACCENT_HOVER']}; }}
QComboBox, QLineEdit, QSpinBox {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0.00 {p['GLASS_HI']}, stop:1.00 {p['GLASS_LO']});
    border: 1px solid {p['EDGE_QSS']};
    border-radius: 14px;
    padding: 7px 12px;
    font-size: 13px;
    selection-background-color: {p['ACCENT']};
}}
QComboBox:focus, QLineEdit:focus, QSpinBox:focus {{ border-color: {p['ACCENT']}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {p['CARD_SOLID']};
    border: 1px solid {p['BORDER']};
    border-radius: 10px;
    padding: 4px;
    selection-background-color: {p['SEL_BG']};
    selection-color: {p['TEXT']};
    outline: none;
}}
QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; border: none; background: transparent; }}
QSlider::groove:horizontal {{ height: 6px; background: {p['BORDER']}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {p['ACCENT']}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {p['ACCENT']};
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
}}
QSlider::handle:horizontal:hover {{ background: {p['ACCENT_HOVER']}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QStackedWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['SCROLL']}; border-radius: 4px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {p['SCROLL_HOVER']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QTextBrowser {{
    background: {p['BROWSER_BG']};
    border: 1px solid {p['BROWSER_BORDER']};
    border-radius: 16px;
    padding: 10px;
    font-size: 13px;
}}
"""


QSS = build_qss(PAL)


def apply_palette(name: str) -> str:
    """换一套配色 token 并重建 QSS，返回新的 QSS 供调用方 setStyleSheet。"""
    global PAL, BG, CARD, BORDER, TEXT, MUTED, FAINT, ACCENT, ACCENT_HOVER
    global OK, OK_SOFT, WARN, DANGER, SOFT_BG, QSS
    PAL = dict(DARK if name == "dark" else LIGHT)
    for key in ("BG", "CARD", "BORDER", "TEXT", "MUTED", "FAINT", "ACCENT",
                "ACCENT_HOVER", "OK", "OK_SOFT", "WARN", "DANGER", "SOFT_BG"):
        globals()[key] = PAL[key]
    QSS = build_qss(PAL)
    return QSS


def _shadow_color() -> QColor:
    r, g, b, a = [int(v) for v in PAL["SHADOW"].split(",")]
    return QColor(r, g, b, a)


def _make_icon(name: str, color: str | None = None) -> QIcon:
    """取一个线性图标；qtawesome 缺失或字体异常时返回空图标，界面照常可用。"""
    try:
        import qtawesome as qta
        return qta.icon(name, color=color or TEXT)
    except Exception:
        return QIcon()


def _set_btn_icon(btn: QPushButton, name: str, color: str | None = None, size: int = 16) -> None:
    ic = _make_icon(name, color or MUTED)
    if not ic.isNull():
        btn.setIcon(ic)
        btn.setIconSize(QSize(size, size))
    try:
        btn.setProperty("icon_name", name)
        btn.setProperty("icon_size", size)
    except Exception:
        pass



# --------------------------------------------------------------------- 小部件
class Switch(QAbstractButton):
    """iOS 风格开关，带滑动动画。"""

    def __init__(self, checked: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(52, 31)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._t = 1.0 if checked else 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_value)
        self.toggled.connect(self._animate)

    def _on_value(self, value) -> None:
        self._t = float(value)
        self.update()

    def _animate(self, on: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h, w = self.height(), self.width()
        t = self._t
        off = QColor(PAL["SWITCH_OFF"])
        on = QColor(ACCENT)
        col = QColor(
            int(off.red() + (on.red() - off.red()) * t),
            int(off.green() + (on.green() - off.green()) * t),
            int(off.blue() + (on.blue() - off.blue()) * t),
        )
        track = QRectF(0.5, 0.5, w - 1, h - 1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(track, (h - 1) / 2, (h - 1) / 2)
        # 轨道顶部一层内高光，玻璃感就出来了
        gloss = QLinearGradient(0, 0, 0, h)
        gloss.setColorAt(0.0, QColor(255, 255, 255, 46))
        gloss.setColorAt(0.55, QColor(255, 255, 255, 0))
        p.setBrush(gloss)
        p.drawRoundedRect(track.adjusted(1, 1, -1, -1), (h - 3) / 2, (h - 3) / 2)

        d = h - 6
        x = 3 + (w - h) * t
        ball = QRectF(x, 3, d, d)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(ball.translated(0, 1))
        knob = QLinearGradient(0, ball.top(), 0, ball.bottom())
        knob.setColorAt(0.0, QColor("#FFFFFF"))
        knob.setColorAt(1.0, QColor("#F1F3F8"))
        p.setBrush(knob)
        p.setPen(QPen(QColor(0, 0, 0, 22), 1))
        p.drawEllipse(ball)


class SegmentedTabs(QWidget):
    """三段式页签，白滑块在浅灰底上滑动。"""

    changed = Signal(int)

    def __init__(self, labels: list[str], seg_width: int = 172, seg_height: int = 48,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._seg_w = seg_width
        self._seg_h = seg_height
        self._n = len(labels)
        self._labels = list(labels)
        self._index = 0
        self._pos = 0.0
        self.setFixedSize(seg_width * self._n, seg_height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_pos)

        self._btns: list[QPushButton] = []
        for i, label in enumerate(labels):
            btn = QPushButton(label, self)
            btn.setGeometry(i * seg_width, 0, seg_width, seg_height)
            btn.setFlat(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(lambda _=False, i=i: self.set_index(i))
            self._btns.append(btn)
        self._restyle_buttons()

    def _on_pos(self, value) -> None:
        self._pos = float(value)
        self.update()

    def set_index(self, index: int) -> None:
        if index < 0 or index >= self._n:
            return
        if index == self._index and self._pos == float(index):
            return
        self._index = index
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(float(index))
        self._anim.start()
        self._restyle_buttons()
        self.changed.emit(index)

    def _restyle_buttons(self) -> None:
        # 文字交给 paintEvent 画：QPushButton 在深色主题下会继承错的前景色，
        # 干脆让按钮只负责接收点击，视觉全部自绘
        for btn in self._btns:
            btn.setText("")
            btn.setStyleSheet(
                "QPushButton { background: transparent; border: none; color: transparent; }"
            )
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h, w = self.height(), self.width()
        track = QRectF(0.5, 0.5, w - 1, h - 1)
        path = squircle_path(track, h / 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PAL["SEG_TRACK"]))
        p.drawPath(path)
        p.save()
        p.setClipPath(path)
        shade = QLinearGradient(0, 0, 0, h * 0.5)
        shade.setColorAt(0.0, QColor(0, 0, 0, 26))
        shade.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(track, shade)
        p.restore()

        x = self._pos * self._seg_w
        thumb = QRectF(x + 3, 3, self._seg_w - 6, h - 6)
        tpath = squircle_path(thumb, (h - 6) / 2)
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawPath(tpath.translated(0, 1))
        p.setBrush(QColor(PAL["SEG_THUMB"]))
        p.drawPath(tpath)

        hi = QColor(*PAL["GLASS_TOP"])
        hi.setAlpha(min(255, hi.alpha() // 2))
        p.save()
        p.setClipPath(tpath)
        gloss = QLinearGradient(0, thumb.top(), 0, thumb.top() + thumb.height() * 0.7)
        gloss.setColorAt(0.0, hi)
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(thumb, gloss)
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(*PAL["GLASS_EDGE"]), 1))
        p.drawPath(tpath)

        # 文字自绘：选中项用正文色 + 半粗，未选中用次要灰
        for i, label in enumerate(self._labels):
            sel = i == self._index
            f = QFont(FONT_UI)
            f.setPixelSize(15)
            f.setWeight(QFont.Weight.DemiBold if sel else QFont.Weight.Normal)
            p.setFont(f)
            p.setPen(QColor(PAL["TEXT"] if sel else PAL["MUTED"]))
            p.drawText(
                QRectF(i * self._seg_w, 0, self._seg_w, h),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )


class Aurora(QWidget):
    """底层彩色光晕。卡片半透明后能透出不同色温，玻璃才有东西可透。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = max(1, self.width()), max(1, self.height())
        # 壁纸层：径向渐变打底，和原来的窗口底色一致，只是搬到自绘，方便被 Card 抓去做模糊
        cx0, cy0 = PAL["BG_CENTER"]
        g0 = QRadialGradient(cx0 * w, cy0 * h, PAL["BG_RADIUS"] * max(w, h))
        for pos, col in PAL["BG_STOPS"]:
            g0.setColorAt(pos, QColor(*col))
        p.fillRect(self.rect(), g0)
        for cx, cy, rr, color in PAL["AURORA"]:
            base = QColor(*color)
            g = QRadialGradient(cx * w, cy * h, rr * max(w, h))
            g.setColorAt(0.0, base)
            mid = QColor(base)
            mid.setAlpha(int(base.alpha() * 0.45))
            g.setColorAt(0.42, mid)
            g.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
            p.fillRect(self.rect(), g)


class LogoMark(QWidget):
    """RL 字标：squircle 底板 + 蓝色渐变 + 顶部高光，和 iOS 图标一个做法。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(38, 38)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        path = squircle_path(r, 11)
        grad = QLinearGradient(r.left(), r.top(), r.right(), r.bottom())
        grad.setColorAt(0.0, QColor("#5B98FF"))
        grad.setColorAt(1.0, QColor("#0A56C8"))
        p.setPen(Qt.PenStyle.NoPen)
        p.fillPath(path, grad)
        p.save()
        p.setClipPath(path)
        gloss = QLinearGradient(r.left(), r.top(), r.left(), r.top() + r.height() * 0.6)
        gloss.setColorAt(0.0, QColor(255, 255, 255, 118))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(r, gloss)
        p.restore()
        pen = QPen(QColor(255, 255, 255, 70))
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        f = QFont(FONT_EN)
        f.setPixelSize(18)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "RL")


class Card(QWidget):
    """Liquid Glass 卡片：连续曲率圆角 + 顶部内高光 + 底部内暗边，靠投影浮起来。"""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 20)
        outer.setSpacing(10)
        head = QLabel(title)
        head.setObjectName("CardTitle")
        outer.addWidget(head)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        outer.addLayout(self.body)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 8)
        shadow.setColor(_shadow_color())
        self.setGraphicsEffect(shadow)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = squircle_path(r, 26)

        # 真正的毛玻璃：把窗口底图按本卡位置裁一块模糊背景垫在下面，
        # 这就是 iOS 26 / Windows Acrylic 的做法，比单纯半透明白更像玻璃
        blur = getattr(self.window(), "_blur_bg", None)
        if blur is not None and not blur.isNull():
            off = self.mapTo(self.window(), QPoint(0, 0))
            piece = blur.copy(off.x(), off.y(), self.width(), self.height())
            p.save()
            p.setClipPath(path)
            p.drawPixmap(0, 0, piece)
            p.restore()

        p.setPen(Qt.PenStyle.NoPen)
        p.fillPath(path, QColor(*PAL["GLASS_FILL"]))

        p.save()
        p.setClipPath(path)
        top = QLinearGradient(r.left(), r.top(), r.left(), r.top() + r.height() * 0.55)
        top.setColorAt(0.0, QColor(*PAL["GLASS_TOP"]))
        top.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(r, top)

        # 左上一团镜面反光，玻璃才有「光打在上面」的实感
        hi = QColor(*PAL["GLASS_TOP"])
        spec = QRadialGradient(
            r.left() + r.width() * 0.24, r.top() + r.height() * 0.08,
            min(r.width(), r.height()) * 0.62,
        )
        spec.setColorAt(0.0, hi)
        soft = QColor(hi)
        soft.setAlpha(int(hi.alpha() * 0.32))
        spec.setColorAt(0.55, soft)
        spec.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(r, spec)

        bottom = QLinearGradient(r.left(), r.bottom(), r.left(), r.bottom() - r.height() * 0.30)
        bottom.setColorAt(0.0, QColor(*PAL["GLASS_SHADE"]))
        bottom.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(r, bottom)

        # 内侧 1px 折光环：只留一道薄棱，不再糊成一圈厚白
        stroker = QPainterPathStroker()
        stroker.setWidth(1.0)
        ring = stroker.createStroke(path).intersected(path)
        p.fillPath(ring, QColor(255, 255, 255, 16))
        p.restore()

        # 边缘色散带：压到 1px，颜色只走 白→蓝→白，去掉了紫段
        ds = QPainterPathStroker()
        ds.setWidth(1.0)
        band = ds.createStroke(path)
        lg = QLinearGradient(r.topLeft(), r.bottomRight())
        for pos, col in PAL["CARD_DISP"]:
            lg.setColorAt(pos, QColor(*col))
        p.setBrush(QBrush(lg))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(band)

        pen = QPen(QColor(*PAL["EDGE_LINE"]))
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        # 再往里收 1px 画一道白高光，玻璃边缘才有厚度
        inner = squircle_path(r.adjusted(1, 1, -1, -1), 25)
        p.setPen(QPen(QColor(*PAL["GLASS_EDGE"]), 1))
        p.drawPath(inner)


def repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class IconBadge(QWidget):
    """iOS 设置页左侧的彩色圆角图标：squircle 实底 + 顶部内高光 + 白色线性图标。"""

    def __init__(self, icon: str, tint: str = "blue", parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self._icon = icon
        self._tint = tint

    def set_tint(self, tint: str, icon: str | None = None) -> None:
        self._tint = tint
        if icon:
            self._icon = icon
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        path = squircle_path(r, 10)
        base = QColor(PAL.get("T_" + self._tint.upper(), PAL["ACCENT"]))
        grad = QLinearGradient(r.left(), r.top(), r.left(), r.bottom())
        grad.setColorAt(0.0, base.lighter(118))
        grad.setColorAt(1.0, base)
        p.setPen(Qt.PenStyle.NoPen)
        p.fillPath(path, grad)

        p.save()
        p.setClipPath(path)
        gloss = QLinearGradient(r.left(), r.top(), r.left(), r.top() + r.height() * 0.52)
        gloss.setColorAt(0.0, QColor(255, 255, 255, 52))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(r, gloss)
        p.restore()

        p.setPen(QPen(QColor(255, 255, 255, 66), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        try:
            import qtawesome as qta

            pm = qta.icon(self._icon, color="#FFFFFF").pixmap(21, 21)
            if not pm.isNull():
                p.drawPixmap(int((self.width() - 21) / 2), int((self.height() - 21) / 2), pm)
        except Exception:
            pass


class SettingRow(QWidget):
    """iOS 分组列表的一行：左图标 + 标题/说明 + 右侧控件，底部一条缩进分隔线。

    分隔线从文字起点（图标右侧）开始，这是 iOS 列表最显眼的细节；
    整行自绘，避免 QSS 的 border-bottom 只能画通栏。
    """

    def __init__(self, icon: str = "", tint: str = "blue", parent: QWidget | None = None):
        super().__init__(parent)
        self._last = False
        self.setMinimumHeight(70)
        self.row_layout = QHBoxLayout(self)
        self.row_layout.setContentsMargins(0, 10, 0, 10)
        self.row_layout.setSpacing(14)
        self.badge: IconBadge | None = None
        if icon:
            self.badge = IconBadge(icon, tint)
            self.row_layout.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            self.row_layout.addSpacing(2)
        self.text_col = QVBoxLayout()
        self.text_col.setSpacing(3)
        self.row_layout.addLayout(self.text_col, 1)

    def set_last(self, last: bool) -> None:
        self._last = last
        self.update()

    def paintEvent(self, _event) -> None:
        if self._last:
            return
        p = QPainter(self)
        p.setPen(QPen(QColor(PAL["ROW_BORDER"]), 1))
        p.drawLine(54, self.height() - 1, self.width(), self.height() - 1)


class Toast(QFrame):
    """右上角轻提示：淡入 → 停留 → 淡出。

    交互参考 pyqt-toast-notification / QFluentWidgets InfoBar 的成熟做法：
    不抢焦点、不阻塞、可被下一条覆盖。不引入第三方依赖。
    """

    def __init__(self, parent: QWidget, text: str, kind: str = "ok", duration: int = 1600):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        palette = {
            "ok": (PAL["TOAST_OK_BG"], OK),
            "warn": (PAL["TOAST_WARN_BG"], WARN),
            "error": (PAL["TOAST_ERR_BG"], DANGER),
        }
        bg, fg = palette.get(kind, palette["ok"])
        self.setStyleSheet(
            f"QFrame#Toast {{ background: {bg}; border: 1px solid {BORDER}; border-radius: 18px; }}"
            f"QFrame#Toast QLabel {{ color: {fg}; font-size: 13px; font-weight: 600; background: transparent; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 16, 8)
        lay.addWidget(QLabel(text))
        self.adjustSize()

        self._fade = QGraphicsOpacityEffect(self)
        self._fade.setOpacity(0.0)
        self.setGraphicsEffect(self._fade)
        self._in = QPropertyAnimation(self._fade, b"opacity", self)
        self._in.setDuration(170)
        self._in.setStartValue(0.0)
        self._in.setEndValue(1.0)
        self._in.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._in.finished.connect(lambda: QTimer.singleShot(duration, self._out_start))
        self._out = QPropertyAnimation(self._fade, b"opacity", self)
        self._out.setDuration(240)
        self._out.setStartValue(1.0)
        self._out.setEndValue(0.0)
        self._out.finished.connect(self.deleteLater)
        self._in.start()

    def _out_start(self) -> None:
        try:
            self._out.start()
        except Exception:
            self.deleteLater()


# --------------------------------------------------------------------- 更新
class DownloadThread(QThread):
    """后台下载更新包，进度通过信号回到 UI 线程。"""

    progress = Signal(int, int)
    done = Signal(bool, str)

    def __init__(self, url: str, dest: str, total: int, cancel, parent=None):
        super().__init__(parent)
        self._url = url
        self._dest = dest
        self._total = total
        self._cancel = cancel

    def run(self) -> None:
        from . import updater
        ok = updater.download(
            self._url, self._dest, self._total,
            lambda done, total: self.progress.emit(done, total),
            self._cancel,
        )
        self.done.emit(bool(ok), self._dest if ok else "")


class RapidInstallThread(QThread):
    """后台下载并安装 RapidOCR 组件，进度回 UI。"""

    progress = Signal(int, int)
    done = Signal()
    failed = Signal(str)

    def run(self) -> None:
        try:
            path = rapidocr_support.download(lambda done, total: self.progress.emit(done, total))
            rapidocr_support.install(path)
            rapidocr_support.activate()
            try:
                import os

                os.remove(path)
            except OSError:
                pass
            self.done.emit()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc)[:200] or exc.__class__.__name__)


class LiveInstallThread(QThread):
    """后台下载并安装直播组件（PyAV + numpy），进度回 UI。"""

    progress = Signal(int, int)
    done = Signal()
    failed = Signal(str)

    def run(self) -> None:
        try:
            path = live_support.download(lambda done, total: self.progress.emit(done, total))
            live_support.install(path)
            live_support.activate()
            try:
                os.remove(path)
            except OSError:
                pass
            self.done.emit()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc)[:200] or exc.__class__.__name__)


class UpdateDialog(QDialog):
    """发现新版本：说明更新内容，一键下载并安装，可跳过该版本。"""

    def __init__(self, parent: QWidget | None, info: dict, cfg: Config, force: bool = False):
        super().__init__(parent)
        self.info = info
        self.force = force
        self.cfg = cfg
        self._thread: DownloadThread | None = None
        self._cancel = threading.Event()
        self._dest = os.path.join(_update_dir(), info.get("asset_name") or "RoomLens-setup.exe")

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setFixedWidth(480)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        card = QFrame()
        card.setObjectName("UpdateCard")
        card.setStyleSheet(
            f"QFrame#UpdateCard {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 18px; }}"
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(17, 24, 39, 60))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(12)

        title = QLabel(
            f"必须更新  v{info.get('version') or ''}" if self.force
            else f"发现新版本  v{info.get('version') or ''}"
        )
        title.setStyleSheet(f"color: {TEXT}; font-size: 19px; font-weight: 700;")

        size_text = updater_size(info.get("asset_size") or 0)
        subtitle = QLabel(
            f"当前 v{APP_VERSION} 已被停用   ·   安装包 {size_text}" if self.force
            else f"当前 v{APP_VERSION}   ·   安装包 {size_text}"
        )
        subtitle.setObjectName("Muted")

        lay.addWidget(title)
        lay.addWidget(subtitle)
        if self.force:
            must = QLabel("这一版加了打赏入口，所有旧版本从这里统一升上去；更新前无法开始识别。")
            must.setWordWrap(True)
            must.setStyleSheet(f"color: {DANGER}; font-size: 12px;")
            lay.addWidget(must)
        lay.addSpacing(2)

        notes = _clean_notes(info.get("body") or "")
        if notes:
            box = QTextBrowser()
            box.setPlainText(notes)
            box.setFixedHeight(112)
            box.setStyleSheet(
                f"QTextBrowser {{ background: #F7F9FC; border: none; border-radius: 10px;"
                f" padding: 8px 10px; color: {MUTED}; font-size: 12px; }}"
            )
            lay.addWidget(box)
        else:
            lay.addSpacing(4)

        self.skip_box = QCheckBox("以后不再提示这个版本")
        self.skip_box.setStyleSheet(f"QCheckBox {{ color: {MUTED}; font-size: 12px; }}"
                                    f"QCheckBox::indicator {{ width: 15px; height: 15px; }}")
        if self.force:
            self.skip_box.hide()
        lay.addWidget(self.skip_box)

        # 进度区（下载时才显示）
        self.progress_wrap = QWidget()
        pw = QVBoxLayout(self.progress_wrap)
        pw.setContentsMargins(0, 0, 0, 0)
        pw.setSpacing(6)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFixedHeight(8)
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet(
            "QProgressBar { background: #EEF1F5; border: none; border-radius: 4px; }"
            f"QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}"
        )
        self.progress_text = QLabel("")
        self.progress_text.setObjectName("Faint")
        pw.addWidget(self.bar)
        pw.addWidget(self.progress_text)
        self.progress_wrap.hide()
        lay.addWidget(self.progress_wrap)

        self.fail_text = QLabel("")
        self.fail_text.setOpenExternalLinks(True)
        self.fail_text.setWordWrap(True)
        self.fail_text.setStyleSheet(f"color: {DANGER}; font-size: 12px;")
        self.fail_text.hide()
        lay.addWidget(self.fail_text)

        lay.addSpacing(4)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.btn_later = QPushButton("退出程序" if self.force else "稍后")
        self.btn_later.setObjectName("Ghost")
        self.btn_later.setFixedHeight(38)
        self.btn_later.setMinimumWidth(96)
        self.btn_later.clicked.connect(self._later)
        self.btn_update = QPushButton("立即更新")
        self.btn_update.setObjectName("UpdatePrimary")
        self.btn_update.setFixedHeight(38)
        self.btn_update.setMinimumWidth(132)
        self.btn_update.setStyleSheet(
            f"QPushButton#UpdatePrimary {{ background: {ACCENT}; color: #fff; border: none;"
            f" border-radius: 10px; font-size: 14px; font-weight: 600; }}"
            f"QPushButton#UpdatePrimary:hover {{ background: {ACCENT_HOVER}; }}"
            f"QPushButton#UpdatePrimary:disabled {{ background: #C7D9FF; }}"
        )
        self.btn_update.clicked.connect(self._update)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_later)
        buttons.addWidget(self.btn_update)
        lay.addLayout(buttons)

    # -------------------------------------------------------------- 行为
    def _remember_skip(self) -> None:
        if self.skip_box.isChecked() and self.info.get("tag"):
            try:
                self.cfg.set("update_skip_version", self.info["tag"])
            except Exception:
                pass

    def _later(self) -> None:
        if self._thread is not None:
            self._cancel.set()
            return
        if self.force:
            QApplication.quit()
            return
        self._remember_skip()
        self.reject()

    def closeEvent(self, event) -> None:
        # 强制更新时不允许把窗口关掉溜回主界面，只能更新或退出程序
        if self.force and not (self._thread is not None and self._thread.isRunning()):
            event.ignore()
            return
        if self._thread is not None and self._thread.isRunning():
            self._cancel.set()
        else:
            self._remember_skip()
        super().closeEvent(event)

    def keyPressEvent(self, event) -> None:
        if self.force and event.key() == Qt.Key.Key_Escape:
            event.ignore()
            return
        super().keyPressEvent(event)

    def _update(self) -> None:
        if not self.info.get("asset_url"):
            page = self.info.get("page") or self.info.get("zip_url") or ""
            if page:
                webbrowser.open(page)
            if self.force:
                QApplication.quit()
                return
            self.reject()
            return

        self.skip_box.hide()
        self.btn_update.setEnabled(False)
        self.btn_update.setText("正在下载…")
        self.btn_later.setText("取消")
        self.progress_wrap.show()
        self.fail_text.hide()

        self._cancel.clear()
        self._thread = DownloadThread(
            self.info["asset_url"], self._dest,
            int(self.info.get("asset_size") or 0), self._cancel, self,
        )
        self._thread.progress.connect(self._on_progress)
        self._thread.done.connect(self._on_downloaded)
        self._thread.start()

    def _on_progress(self, done: int, total: int) -> None:
        total = total or int(self.info.get("asset_size") or 0) or 1
        self.bar.setValue(min(1000, int(done * 1000 / total)))
        self.progress_text.setText(
            f"正在下载 {updater_size(done)} / {updater_size(total)}"
        )

    def _on_downloaded(self, ok: bool, path: str) -> None:
        from . import updater

        if not ok or not path:
            self._fail("下载中断或被取消")
            return

        self.progress_text.setText("校验安装包…")
        valid, why = updater.verify_package(
            path,
            int(self.info.get("asset_size") or 0),
            self.info.get("sha256") or "",
            self.info.get("version") or "",
        )
        if not valid:
            try:
                os.remove(path)
            except Exception:
                pass
            self._fail(f"安装包校验失败：{why}")
            return

        self.progress_text.setText("正在安装，软件会自动关闭并重新打开…")
        if not updater.run_installer(path):
            self._fail("安装程序启动失败")
            return
        QTimer.singleShot(600, QApplication.quit)

    def _fail(self, reason: str) -> None:
        self._thread = None
        self.btn_update.setEnabled(True)
        self.btn_update.setText("重试")
        self.btn_later.setText("稍后")
        self.progress_wrap.hide()
        page = self.info.get("page") or ""
        link = f' <a href="{page}">手动下载</a>' if page else ""
        self.fail_text.setText(f"自动更新失败：{reason}。{link}")
        self.fail_text.show()


def updater_size(num: int) -> str:
    from . import updater
    return updater.human_size(int(num or 0))


def _update_dir() -> str:
    base = os.environ.get("TEMP") or os.environ.get("TMP") or "."
    return os.path.join(base, "RoomLens", "update")


def _clean_notes(body: str) -> str:
    """把 Release 说明压成纯文本，最多 7 行，去掉 markdown 符号。"""
    lines = []
    for raw in (body or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        line = re.sub(r"^\s*[-*+]\s*", "· ", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"`(.+?)`", r"\1", line)
        line = re.sub(r"\[(.+?)\]\((.+?)\)", r"\1", line)
        # 强制更新是给程序看的标记，不当作更新说明显示给用户
        line = re.sub(r"\[\s*force(?:\s*:\s*v?[0-9.]*)?\s*\]", "", line, flags=re.I).strip()
        if not line:
            continue
        lines.append(line)
        if len(lines) >= 7:
            break
    return "\n".join(lines)


# --------------------------------------------------------------------- 区域框选
class AreaSelector(QWidget):
    """全屏半透明遮罩，按住拖出监控区域。"""

    done = Signal(object)

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        geo = QRect()
        for screen in QGuiApplication.screens():
            geo = geo.united(screen.geometry())
        self.setGeometry(geo)
        self._origin: QPoint | None = None
        self._cur: QPoint | None = None

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(12, 16, 22, 118))

        cur = self._cur
        # 还没按下时也画全屏十字准心，方便对准（Flameshot / Snipaste 的做法）
        if cur is not None and self._origin is None:
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.drawLine(0, cur.y(), self.width(), cur.y())
            p.drawLine(cur.x(), 0, cur.x(), self.height())

        if self._origin is None or cur is None:
            return
        r = QRect(self._origin, cur).normalized()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.fillRect(r, QColor(0, 0, 0, 0))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

        p.setPen(QPen(QColor(ACCENT), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r)

        # 尺寸气泡贴着鼠标走，出屏自动翻到内侧
        label = f"{r.width()} × {r.height()}"
        p.setFont(QFont(FONT_UI, 10))
        fm = p.fontMetrics()
        bw = fm.horizontalAdvance(label) + 20
        bh = fm.height() + 10
        bx = cur.x() + 14
        by = cur.y() + 14
        if bx + bw > self.width() - 6:
            bx = cur.x() - bw - 14
        if by + bh > self.height() - 6:
            by = cur.y() - bh - 14
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(17, 24, 39, 225))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 9, 9)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(bx, by, bw, bh), Qt.AlignmentFlag.AlignCenter, label)

    def mousePressEvent(self, event) -> None:
        self._origin = event.position().toPoint()
        self._cur = self._origin
        self.update()

    def mouseMoveEvent(self, event) -> None:
        self._cur = event.position().toPoint()
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._origin is None:
            return
        self._cur = event.position().toPoint()
        r = QRect(self._origin, self._cur).normalized()
        self._origin = None
        self._cur = None
        if r.width() < 8 or r.height() < 8:
            self.close()
            self.done.emit(None)
            return
        dpr = QGuiApplication.primaryScreen().devicePixelRatio()
        g = self.geometry()
        area = (
            int((g.x() + r.x()) * dpr),
            int((g.y() + r.y()) * dpr),
            int(r.width() * dpr),
            int(r.height() * dpr),
        )
        self.close()
        self.done.emit(area)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            self.done.emit(None)


# --------------------------------------------------------------------- 免责声明
class DisclaimerDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("使用前须知")
        self.setMinimumSize(720, 560)
        self.setStyleSheet(QSS)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(14)

        title = QLabel("使用前须知 · 免责声明")
        title.setObjectName("SectionTitle")
        lay.addWidget(title)

        tip = QLabel("请完整阅读下面的说明后，再决定是否使用本工具。")
        tip.setObjectName("Muted")
        lay.addWidget(tip)

        box = QTextBrowser()
        box.setOpenExternalLinks(False)
        try:
            from .disclaimer import DISCLAIMER_TEXT
            box.setPlainText(DISCLAIMER_TEXT)
        except Exception:
            box.setPlainText("免责声明文本不可用，请到仓库查看完整版本。")
        lay.addWidget(box, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        quit_btn = QPushButton("不同意，退出")
        quit_btn.setObjectName("Ghost")
        quit_btn.clicked.connect(self.reject)
        row.addWidget(quit_btn)
        ok_btn = QPushButton("我已阅读并同意")
        ok_btn.setObjectName("Primary")
        ok_btn.setFixedSize(200, 44)
        ok_btn.clicked.connect(self.accept)
        row.addWidget(ok_btn)
        lay.addLayout(row)

    @staticmethod
    def ask(parent: QWidget | None = None) -> bool:
        dlg = DisclaimerDialog(parent)
        return dlg.exec() == QDialog.DialogCode.Accepted


# --------------------------------------------------------------------- 直播大窗
class LivePreviewDialog(QDialog):
    """直播画面放大查看：独立窗口，按窗口比例缩放，Esc 关闭。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("直播预览")
        self.resize(1280, 720)
        self.setMinimumSize(720, 420)
        self.setStyleSheet(QSS)
        self._frame: Image.Image | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 10)
        lay.setSpacing(8)

        self.label = QLabel("等待直播画面…")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.label.setStyleSheet(
            f"background: {PAL['PREVIEW_BG']}; border: none; border-radius: 12px;"
            f" color: {FAINT}; font-size: 13px;"
        )
        lay.addWidget(self.label, 1)

        tip = QLabel("Esc 关闭 · 画面按窗口比例缩放")
        tip.setObjectName("Faint")
        lay.addWidget(tip)

    def set_frame(self, img: Image.Image) -> None:
        self._frame = img
        self._render()

    def _render(self) -> None:
        if self._frame is None:
            return
        try:
            w = max(1, self.label.width())
            h = max(1, self.label.height())
            sw, sh = self._frame.size
            scale = min(w / max(1, sw), h / max(1, sh))
            nw, nh = max(1, int(sw * scale)), max(1, int(sh * scale))
            resized = self._frame.convert("RGB").resize((nw, nh), Image.Resampling.BILINEAR)
            data = resized.tobytes("raw", "RGB")
            qimg = QImage(data, nw, nh, nw * 3, QImage.Format.Format_RGB888).copy()
            self.label.setPixmap(QPixmap.fromImage(qimg))
        except Exception:
            pass

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._render()


# --------------------------------------------------------------------- 主窗口
class QtMainWindow(QMainWindow):
    def __init__(self, cfg: Config | None = None, skip_disclaimer: bool = False):
        super().__init__()
        self.cfg = cfg or Config()
        self.hotkeys = GlobalHotkeys()
        self.hk_toggle, self.hk_area = hotkey_label(self.cfg)
        self._scan_text = ""
        self._hist_cache = None
        self._update_page = ""
        self._latest_info: dict | None = None
        self._live_dialog: LivePreviewDialog | None = None
        self._live_frame_img: Image.Image | None = None
        self._update_dialog: UpdateDialog | None = None
        self._capture_hide_ok = False
        self._selector: AreaSelector | None = None
        self._glass = False
        self._glass_tried = False
        self._need_disclaimer = (
            False if skip_disclaimer
            else not bool(self.cfg.get("disclaimer_accepted", False))
        )

        self.setWindowTitle(APP_TITLE)
        self.resize(DEFAULT_W, DEFAULT_H)
        self.setMinimumSize(1100, 780)
        apply_palette(str(self.cfg.get("theme") or "light"))
        self._theme = str(self.cfg.get("theme") or "light")
        self._theming = False
        self.setStyleSheet(QSS)
        self._restore_geometry()

        self.ctrl = Controller(self.cfg, {
            "state": self.on_state,
            "code": self.on_code,
            "correction": self.on_correction,
            "history": self.on_history,
            "status": self.on_status,
            "preview": self.on_preview,
            "scan": self.on_scan,
            "update": self.on_update,
            "update_found": self.on_update_found,
            "area": self.on_area,
            "copied": self.on_copied,
            "start_failed": self.on_start_failed,
            "hotkey_area": self.select_area,
            "live_info": self.on_live_info,
        })

        self._build_ui()
        self._restyle_dynamic()
        self._refresh_engine_hint()
        self._bind_hotkeys()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(120)

        # 识别中状态点的呼吸效果，只在运行时跑，停止即停
        self._pulse_state = 0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(620)
        self._pulse_timer.timeout.connect(self._pulse_tick)

        # 启动 3 秒后再查更新：先把首屏让出来，只在发现新版本时打扰一次
        QTimer.singleShot(3000, self.ctrl.check_update_async)
        QTimer.singleShot(220, self.ctrl.grab_once)
        QTimer.singleShot(160, self._apply_capture_hide)
        try:
            prewarm_tesseract()
        except Exception:
            pass

    # ---------------------------------------------------------------- 框架
    def _restore_geometry(self) -> None:
        geo = str(self.cfg.get("window_geometry") or "")
        m = GEOMETRY_RE.match(geo)
        if not m:
            self._center()
            return
        w, h, x, y = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        if w < 900 or h < 620:
            self._center()
            return
        area = QRect(x, y, w, h)
        visible = False
        for screen in QGuiApplication.screens():
            inter = screen.availableGeometry().intersected(area)
            if inter.width() >= 200 and inter.height() >= 80:
                visible = True
                break
        if visible:
            self.setGeometry(area)
        else:
            self._center()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        root = self.centralWidget()
        aurora = getattr(self, "_aurora", None)
        if aurora is not None and root is not None:
            aurora.setGeometry(root.rect())
            aurora.lower()
            self._schedule_blur_bg()
        fade = getattr(self, "_crossfade", None)
        if fade is not None:
            fade.setGeometry(0, 0, self.width(), self.height())
        self._toast_reposition()

    def _schedule_blur_bg(self) -> None:
        """防抖后重建模糊底图，拖窗口时不至于每帧都跑一次高斯。"""
        t = getattr(self, "_bg_timer", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self._rebuild_blur_bg)
            self._bg_timer = t
        t.start(90)

    def _rebuild_blur_bg(self) -> None:
        """把背景层抓成位图做高斯模糊，卡片再从中裁自己那块当底。

        这就是 Windows Acrylic 和 iOS 26 液态玻璃的实际做法：不是纯半透明，
        而是「背景被磨砂过」。窗口内背景是我们自己画的，所以缩小再放大做近似，
        一次 resize 只算一次，成本可控。
        """
        aurora = getattr(self, "_aurora", None)
        if aurora is None:
            return
        pm = aurora.grab()
        if pm.isNull() or pm.width() < 16 or pm.height() < 16:
            return
        try:
            from PIL import Image, ImageEnhance, ImageFilter

            img = pm.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
            w, h = img.width(), img.height()
            data = bytes(img.constBits())
            pil = Image.frombytes("RGBA", (w, h), data, "raw", "RGBA", img.bytesPerLine(), 1)
            sw, sh = max(1, w // 4), max(1, h // 4)
            small = pil.resize((sw, sh), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
            big = small.resize((w, h), Image.BICUBIC)
            # Acrylic 的 vibrancy：玻璃会把后面的颜色提饱和，透出来才鲜活
            big = ImageEnhance.Color(big).enhance(1.35)
            qimg = QImage(big.tobytes(), w, h, QImage.Format.Format_RGBA8888)
            self._blur_bg = QPixmap.fromImage(qimg)
        except Exception:
            self._blur_bg = pm
        for c in self.findChildren(Card):
            c.update()

    def _toast_reposition(self) -> None:
        t = getattr(self, "_toast", None)
        if t is not None:
            try:
                t.move(int((self.width() - t.width()) / 2),
                       self.height() - t.height() - 26)
            except Exception:
                pass

    def _center(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        g = screen.availableGeometry()
        self.move(g.x() + (g.width() - DEFAULT_W) // 2, g.y() + (g.height() - DEFAULT_H) // 2)

    # ------------------------------------------------------------ 背景材质
    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._glass_tried:
            self._glass_tried = True
            QTimer.singleShot(0, self._apply_glass)

    def _apply_glass(self) -> None:
        """仿玻璃已经写在 QSS 里，这里只负责把系统标题栏染成同一色系。

        真 DWM 材质没有采用：它取桌面壁纸的色，深色壁纸下会整片发黑，
        和这套界面冲突。
        """
        glass.tint_titlebar(self, PAL["TITLEBAR"])
        glass.tint_titlebar_text(self, TEXT)
        glass.set_dark_mode(self, self._theme == "dark")

    # ------------------------------------------------------------ 主题切换
    def _sync_theme_button(self) -> None:
        name = "mdi6.weather-sunny" if self._theme == "dark" else "mdi6.weather-night"
        _set_btn_icon(self.theme_btn, name, MUTED, 17)
        if hasattr(self, "donate_btn"):
            _set_btn_icon(self.donate_btn, "mdi6.heart-outline", "#E5484D", 16)

    def _toggle_theme(self) -> None:
        self._switch_theme("light" if self._theme == "dark" else "dark")

    def _switch_theme(self, name: str) -> None:
        """交叉淡变：先把当前界面截一张盖上来，换完配色再让旧图淡出。

        视觉上是一层旧皮慢慢透出新皮，不会出现换色那一下的生硬闪光。
        截图只抓一帧，320ms 的淡出由 GPU 合成，开销可以忽略。
        """
        if self._theming or name == self._theme:
            return
        self._theming = True

        shot = self.grab()
        overlay = QLabel(self)
        overlay.setObjectName("Crossfade")
        overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        overlay.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        overlay.setPixmap(shot)
        overlay.setGeometry(0, 0, self.width(), self.height())
        overlay.show()
        overlay.raise_()
        self._crossfade = overlay

        apply_palette(name)
        self._theme = name
        self.cfg.set("theme", name)
        self.setStyleSheet(QSS)
        self._restyle_dynamic()
        self._refresh_icons()
        glass.tint_titlebar(self, PAL["TITLEBAR"])
        glass.tint_titlebar_text(self, TEXT)
        glass.set_dark_mode(self, name == "dark")
        self._sync_theme_button()
        self.update()

        eff = QGraphicsOpacityEffect(overlay)
        overlay.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(320)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        anim.finished.connect(self._theme_done)
        self._theme_anim = anim
        anim.start()

    def _theme_done(self) -> None:
        try:
            if self._crossfade is not None:
                self._crossfade.deleteLater()
                self._crossfade = None
        except Exception:
            pass
        self._theming = False

    def _refresh_icons(self) -> None:
        """图标是静态 pixmap，换主题后必须按新颜色重建。"""
        for btn in self.findChildren(QPushButton):
            if not btn.property("icon_name"):
                continue
            _set_btn_icon(btn, btn.property("icon_name"), MUTED,
                          int(btn.property("icon_size") or 16))

    def _restyle_dynamic(self) -> None:
        """QSS 管不到、代码里直接 setStyleSheet 过的控件，在这里统一重刷。"""
        self._style_anti_piracy()
        try:
            self.logo.setStyleSheet(
                f"color: {TEXT}; font-family: {FONT_STACK}; font-size: 24px;"
                ' font-weight: 600; letter-spacing: 0.2px;'
            )
        except Exception:
            pass
        try:
            self.ver_btn.setStyleSheet(
                f"QPushButton#Link {{ background: transparent; border: none; color: {FAINT};"
                f" font-size: 13px; padding: 0 2px; }}"
                f"QPushButton#Link:hover {{ color: {ACCENT}; }}"
            )
        except Exception:
            pass
        try:
            self._set_pill(bool(self.ctrl.running))
        except Exception:
            pass
        try:
            for label in (self.interval_show, self.area_label):
                label.setStyleSheet(
                    f'color: {MUTED}; font-family: "Consolas"; font-size: 12px;'
                )
            self.scan_label.setStyleSheet(
                f'color: {FAINT}; font-family: "Consolas"; font-size: 12px;'
            )
        except Exception:
            pass
        try:
            pix = self.preview_label.pixmap()
            if pix is not None and not pix.isNull():
                self.preview_label.setStyleSheet(
                    f"background: {PAL['PREVIEW_BG']}; border: none; border-radius: 14px;"
                )
            else:
                self.preview_label.setStyleSheet(
                    f"background: transparent; border: 1px dashed {PAL['PREVIEW_EMPTY']};"
                    f" border-radius: 14px; color: {FAINT}; font-size: 12px;"
                )
        except Exception:
            pass
        try:
            pix = self.live_preview.pixmap()
            self.live_preview.setStyleSheet(
                self._live_preview_style(pix is not None and not pix.isNull())
            )
            self.live_status.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        except Exception:
            pass
        try:
            self.history_scroll.setStyleSheet("QScrollArea { background: transparent; }")
            self.history_holder.setStyleSheet("background: transparent;")
            self.history_empty.setStyleSheet(
                f"color: {MUTED}; font-size: 12px; padding: 36px;"
            )
        except Exception:
            pass
        try:
            self._aurora.update()
            self._schedule_blur_bg()
            self._toast_reposition()
        except Exception:
            pass
        try:
            self.code_label.setStyleSheet(self._code_style(self.copy_btn.isEnabled()))
        except Exception:
            pass
        try:
            self.settings_scroll.setStyleSheet(
                "QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }"
                f"QScrollBar::handle:vertical {{ background: {PAL['SCROLL']};"
                " border-radius: 4px; min-height: 32px; }"
                f"QScrollBar::handle:vertical:hover {{ background: {PAL['SCROLL_HOVER']}; }}"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
                "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical"
                " { background: transparent; }"
            )
        except Exception:
            pass
        try:
            self.tabs._restyle_buttons()
        except Exception:
            pass
        for k in getattr(self, "_keycaps", []):
            k.setStyleSheet(
                'font-family: "Consolas"; font-size: 12px; font-weight: 700;'
                f" color: {PAL['KEYCAP_FG']}; background: {PAL['KEYCAP_BG']};"
                f" border: 1px solid {PAL['KEYCAP_BORDER']}; border-radius: 6px;"
                " padding: 3px 9px;"
            )
        for card in self.findChildren(Card):
            eff = card.graphicsEffect()
            if isinstance(eff, QGraphicsDropShadowEffect):
                eff.setColor(_shadow_color())
        if self._hist_cache:
            self.on_history(self._hist_cache)

    def _restyle_save_bar(self) -> None:
        pass

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        # 底层光晕先铺上，后面所有半透明卡片都能透到它
        self._aurora = Aurora(root)
        self._aurora.setGeometry(root.rect())
        self._aurora.lower()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(32, 20, 32, 18)
        lay.setSpacing(12)

        lay.addLayout(self._build_header())
        self.tabs = SegmentedTabs(["识别", "关于", "更多设置"], seg_width=160, seg_height=40)
        self.tabs.changed.connect(self._switch_page)
        lay.addWidget(self.tabs, 0, Qt.AlignmentFlag.AlignLeft)

        self.pages = QStackedWidget()
        self.pages.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        for page in (
            self._build_main_page(),
            self._build_about_page(),
            self._build_settings_page(),
        ):
            page.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            self.pages.addWidget(page)
        lay.addWidget(self.pages, 1)

        lay.addLayout(self._build_footer())
        self._blur_bg = None
        # iOS 触感：所有可点控件都用手型光标
        for w_ in self.findChildren(QPushButton) + self.findChildren(QComboBox):
            w_.setCursor(Qt.CursorShape.PointingHandCursor)
        QTimer.singleShot(140, self._rebuild_blur_bg)

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(11)

        # RL 品牌字标：squircle 底板 + 蓝色渐变，和 iOS 图标一样有内高光
        mark = LogoMark()
        row.addWidget(mark, 0, Qt.AlignmentFlag.AlignVCenter)

        logo = QLabel(APP_TITLE)
        logo.setStyleSheet(
            f"color: {TEXT}; font-family: {FONT_STACK}; font-size: 24px;"
            ' font-weight: 600; letter-spacing: 0.2px;'
        )
        self.logo = logo
        row.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)

        ver = QPushButton(f"v{APP_VERSION}")
        ver.setObjectName("Link")
        ver.setCursor(Qt.CursorShape.PointingHandCursor)
        ver.setStyleSheet(
            f"QPushButton#Link {{ background: transparent; border: none; color: {FAINT};"
            f" font-size: 13px; padding: 0 2px; }}"
            f"QPushButton#Link:hover {{ color: {ACCENT}; }}"
        )
        ver.clicked.connect(lambda: self.tabs.set_index(2))
        self.ver_btn = ver
        row.addWidget(ver, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)

        self.update_hint = QPushButton("")
        self.update_hint.setObjectName("Link")
        self.update_hint.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_hint.clicked.connect(self._open_update_hint)
        self.update_hint.hide()
        row.addWidget(self.update_hint)

        self.engine_pill = QLabel("系统 OCR")
        self.engine_pill.setObjectName("Faint")
        row.addWidget(self.engine_pill)

        self.status_pill = QLabel("●  就绪")
        self.status_pill.setStyleSheet(f"color: {OK}; font-size: 14px; font-weight: 600;")
        row.addWidget(self.status_pill)

        # 打赏：和主题按钮并排的小胶囊，心形图标，不弹窗、进出都不打扰
        self.donate_btn = QPushButton("打赏")
        self.donate_btn.setObjectName("Ghost")
        self.donate_btn.setFixedHeight(30)
        self.donate_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.donate_btn.setToolTip("支持作者（完全自愿，不打赏也能用全部功能）")
        _set_btn_icon(self.donate_btn, "mdi6.heart-outline", "#E5484D", 16)
        self.donate_btn.clicked.connect(self._jump_donate)
        row.addWidget(self.donate_btn)

        # 主题切换：浅色显示月亮（去深夜），深色显示太阳（回到白天）
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("Mini")
        self.theme_btn.setFixedSize(34, 30)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setToolTip("切换浅色 / 深色主题")
        self.theme_btn.clicked.connect(self._toggle_theme)
        row.addWidget(self.theme_btn)
        self._sync_theme_button()
        return row

    def _build_footer(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.main_btn = QPushButton(f"开始识别  {self.hk_toggle}")
        self.main_btn.setObjectName("Primary")
        self.main_btn.setFixedSize(206, 46)
        self.main_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.main_btn.clicked.connect(self.ctrl.toggle)
        row.addWidget(self.main_btn)
        row.addStretch(1)

        self.footer_hint = QLabel(self._hotkey_hint_text())
        self.footer_hint.setObjectName("Muted")
        row.addWidget(self.footer_hint)
        return row

    def _hotkey_hint_text(self) -> str:
        return f"{self.hk_toggle}  开始 / 停止      {self.hk_area}  框选区域"

    def show_toast(self, text: str, kind: str = "ok", duration: int = 1600) -> None:
        """右上角轻提示，新的一条会顶掉旧的一条。"""
        old = getattr(self, "_toast", None)
        if old is not None:
            try:
                old.deleteLater()
            except Exception:
                pass
        try:
            t = Toast(self, text, kind, duration)
            # iOS 26 的提示条落在底部居中，避开左下角的开始识别按钮
            t.move(int((self.width() - t.width()) / 2), self.height() - t.height() - 26)
            t.show()
            t.raise_()
            self._toast = t
        except Exception:
            pass

    # ---------------------------------------------------------------- 识别页
    def _build_main_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        # 识别来源：屏幕区域（原有玩法） / 直播流（1.2.0 新增）
        self.source_seg = SegmentedTabs(["屏幕区域", "直播流"], seg_width=148, seg_height=38)
        self.source_seg.changed.connect(self._on_source)
        outer.addWidget(self.source_seg, 0, Qt.AlignmentFlag.AlignHCenter)

        body = QHBoxLayout()
        body.setSpacing(14)

        self.left_stack = QStackedWidget()
        self.left_stack.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.left_stack.addWidget(self._build_screen_left())
        self.left_stack.addWidget(self._build_live_left())

        right = QVBoxLayout()
        right.setSpacing(14)
        right.addWidget(self._build_result_card())
        right.addWidget(self._build_history_card(), 1)

        body.addWidget(self.left_stack, 0)
        body.addLayout(right, 1)
        outer.addLayout(body, 1)
        page.setMinimumWidth(0)

        idx = 1 if str(self.cfg.get("source") or "screen") == "live" else 0
        try:
            self.left_stack.setCurrentIndex(idx)
            if idx:
                self.source_seg.set_index(idx)
        except Exception:
            pass
        self._set_left_width(idx == 1)
        return page

    def _set_left_width(self, live: bool) -> None:
        try:
            self.left_stack.setFixedWidth(480 if live else 356)
        except Exception:
            pass

    def _build_screen_left(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(356)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        v.addWidget(self._build_area_card())
        v.addWidget(self._build_pace_card())
        v.addWidget(self._build_shortcut_card())
        v.addStretch(1)
        return w

    def _build_live_left(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(480)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)

        card = Card("直播源")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.live_input = QLineEdit(str(self.cfg.get("live_url") or ""))
        self.live_input.setPlaceholderText("粘贴直播间链接或房间号")
        self.live_input.setFixedHeight(36)
        self.live_input.returnPressed.connect(self._connect_live)
        row.addWidget(self.live_input, 1)
        self.live_btn = QPushButton("连接")
        self.live_btn.setObjectName("Primary")
        self.live_btn.setFixedSize(74, 36)
        self.live_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.live_btn.clicked.connect(self._connect_live)
        row.addWidget(self.live_btn)
        card.body.addLayout(row)

        self.live_status = QLabel("未连接 · 粘贴直播间链接后点「连接」")
        self.live_status.setObjectName("Muted")
        self.live_status.setWordWrap(True)
        self.live_status.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        card.body.addWidget(self.live_status)

        self.live_preview = QLabel("直播画面会显示在这里")
        self.live_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_preview.setFixedHeight(270)
        self.live_preview.setWordWrap(True)
        self.live_preview.setStyleSheet(self._live_preview_style(False))
        self.live_preview.installEventFilter(self)
        card.body.addWidget(self.live_preview)

        preview_row = QHBoxLayout()
        preview_row.addStretch(1)
        self.live_expand_btn = QPushButton("放大查看")
        self.live_expand_btn.setObjectName("Ghost")
        self.live_expand_btn.setFixedHeight(30)
        self.live_expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.live_expand_btn.clicked.connect(self._open_live_preview)
        preview_row.addWidget(self.live_expand_btn)
        card.body.addLayout(preview_row)

        tip = QLabel("裁取位置按 1080p 实测锁定，其他分辨率自动换算，不用手动框选。")
        tip.setObjectName("Faint")
        tip.setWordWrap(True)
        card.body.addWidget(tip)
        v.addWidget(card)

        tips = Card("开播监听")
        for text in (
            "未开播：每 30 秒探一次，开播自动连",
            "断流：2 秒后自动重连，不闪屏",
            "FLV 优先，延迟比 HLS 少 3~4 秒",
        ):
            t = QLabel(f"·  {text}")
            t.setObjectName("Muted")
            t.setWordWrap(True)
            tips.body.addWidget(t)
        v.addWidget(tips)
        v.addStretch(1)
        return w

    def _live_preview_style(self, has_pixmap: bool) -> str:
        if has_pixmap:
            return f"background: {PAL['PREVIEW_BG']}; border: none; border-radius: 14px;"
        return (
            f"background: transparent; border: 1px dashed {PAL['PREVIEW_EMPTY']};"
            f" border-radius: 14px; color: {FAINT}; font-size: 12px;"
        )

    def _on_source(self, index: int) -> None:
        source = "live" if index == 1 else "screen"
        try:
            self.left_stack.setCurrentIndex(index)
        except Exception:
            pass
        self._set_left_width(index == 1)
        try:
            self.ctrl.set_source(source)
        except Exception:
            pass
        self.cfg.set("source", source, save=False)
        run = bool(self.ctrl.running)
        btn = getattr(self, "main_btn", None)  # 构造期 source_seg 先于主按钮创建
        if btn is not None:
            btn.setText(f"{'停止' if run else '开始'}识别  {self.hk_toggle}")
        self.result_hint.setText(
            "粘贴直播间链接，点「连接」开始" if source == "live" else "等待开始识别"
        )
        self.result_hint.setStyleSheet(f"color: {MUTED};")

    def _connect_live(self) -> None:
        url = (self.live_input.text() or "").strip()
        if not url:
            self.show_toast("先粘贴直播间链接或房间号", "warn")
            return
        self.cfg.set("live_url", url, save=False)
        self.cfg.save()
        self.live_status.setText("正在解析直播间…")
        self.live_status.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        ok, reason = self.ctrl.start_live(url)
        if not ok:
            self.live_status.setText(f"连接失败：{reason}")
            self.live_status.setStyleSheet(f"color: {WARN}; font-size: 12px;")
            self.show_toast(reason or "连接失败", "error")

    def on_live_info(self, info: dict) -> None:
        if getattr(self.ctrl, "source", "screen") != "live":
            return
        status = info.get("status")
        title = str(info.get("title") or "")
        if status == 2:
            self.live_status.setText(f"● 直播中 · {title}" if title else "● 直播中")
            self.live_status.setStyleSheet(f"color: {OK}; font-size: 12px;")
        elif status == 4:
            self.live_status.setText("● 本场直播已结束")
            self.live_status.setStyleSheet(f"color: {WARN}; font-size: 12px;")
        else:
            self.live_status.setText("● 未开播 · 每 30 秒自动探测，开播自动连")
            self.live_status.setStyleSheet(f"color: {WARN}; font-size: 12px;")

    def _open_live_preview(self) -> None:
        if self._live_dialog is None:
            self._live_dialog = LivePreviewDialog(self)
        if self._live_frame_img is not None:
            self._live_dialog.set_frame(self._live_frame_img)
        self._live_dialog.show()
        self._live_dialog.raise_()
        self._live_dialog.activateWindow()

    def _show_live_preview(self, img: Image.Image) -> None:
        try:
            self._live_frame_img = img.copy()
            w, h = img.size
            bw = max(1, self.live_preview.width() - 8)
            bh = max(1, self.live_preview.height() - 8)
            scale = min(bw / max(1, w), bh / max(1, h))
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            resized = img.convert("RGB").resize((nw, nh), Image.Resampling.BILINEAR)
            data = resized.tobytes("raw", "RGB")
            qimg = QImage(data, nw, nh, nw * 3, QImage.Format.Format_RGB888).copy()
            self.live_preview.setStyleSheet(self._live_preview_style(True))
            self.live_preview.setPixmap(QPixmap.fromImage(qimg))
            if self._live_dialog is not None and self._live_dialog.isVisible():
                self._live_dialog.set_frame(self._live_frame_img)
        except Exception:
            pass

    def _build_area_card(self) -> QWidget:
        card = Card("监控区域")
        card.setFixedWidth(356)

        self.preview_label = QLabel("尚未框选监控区域\n按 F7 或点下方「框选区域」")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setFixedHeight(92)
        self.preview_label.setWordWrap(True)
        self.preview_label.setStyleSheet(
            f"background: transparent; border: 1px dashed {PAL['PREVIEW_EMPTY']}; border-radius: 14px;"
            f" color: {FAINT}; font-size: 12px;"
        )
        card.body.addWidget(self.preview_label)

        self.area_label = QLabel(self._area_text())
        self.area_label.setStyleSheet(f'color: {MUTED}; font-family: "Consolas"; font-size: 12px;')
        card.body.addWidget(self.area_label)

        row = QHBoxLayout()
        row.setSpacing(8)
        b1 = QPushButton("框选区域")
        b1.setObjectName("Ghost")
        b1.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(b1, "mdi6.crop-free")
        b1.clicked.connect(self.select_area)
        b2 = QPushButton("手动输入")
        b2.setObjectName("Ghost")
        b2.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(b2, "mdi6.keyboard-outline")
        b2.clicked.connect(self._manual_area)
        row.addWidget(b1, 1)
        row.addWidget(b2, 1)
        card.body.addLayout(row)
        return card

    def _build_pace_card(self) -> QWidget:
        card = Card("识别节奏")
        card.setFixedWidth(356)

        self.engine_desc = QLabel("引擎检查中…")
        self.engine_desc.setWordWrap(True)
        self.engine_desc.setObjectName("Muted")
        card.body.addWidget(self.engine_desc)

        row = QHBoxLayout()
        t = QLabel("扫描间隔")
        t.setStyleSheet(f"color: {TEXT}; font-size: 13px;")
        row.addWidget(t)
        row.addStretch(1)
        self.interval_show = QLabel(f"{self.cfg.get('interval_ms')} ms")
        self.interval_show.setStyleSheet(f'color: {MUTED}; font-family: "Consolas"; font-size: 12px;')
        row.addWidget(self.interval_show)
        card.body.addLayout(row)

        self.interval_slider = QSlider(Qt.Orientation.Horizontal)
        self.interval_slider.setRange(50, 1000)
        self.interval_slider.setSingleStep(10)
        self.interval_slider.setPageStep(50)
        self.interval_slider.setValue(int(self.cfg.get("interval_ms")))
        self.interval_slider.valueChanged.connect(self._on_interval)
        card.body.addWidget(self.interval_slider)
        return card

    def _build_shortcut_card(self) -> QWidget:
        card = Card("快捷键")
        self._keycaps = []
        for key, desc in (
            (self.hk_toggle, "开始 / 停止识别"),
            (self.hk_area, "框选监控区域"),
        ):
            row = QHBoxLayout()
            row.setSpacing(10)
            k = QLabel(key)
            k.setStyleSheet(
                'font-family: "Consolas"; font-size: 12px; font-weight: 700;'
                f" color: {PAL['KEYCAP_FG']}; background: {PAL['KEYCAP_BG']};"
                f" border: 1px solid {PAL['KEYCAP_BORDER']}; border-radius: 6px;"
                " padding: 3px 9px;"
            )
            self._keycaps.append(k)
            row.addWidget(k)
            d = QLabel(desc)
            d.setObjectName("Muted")
            row.addWidget(d)
            row.addStretch(1)
            card.body.addLayout(row)
        return card

    def _code_style(self, hit: bool = False) -> str:
        if hit:
            return (
                f"background: transparent; border: none; border-radius: 20px; color: {OK};"
                ' font-family: "Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI";'
                " font-size: 46px; font-weight: 600;"
                " letter-spacing: 2px;"
            )
        # 没抓到之前不铺色块，留一块干净的占位，别让空白变成视觉噪音
        return (
            f"background: transparent; border: 1px dashed {PAL['CODE_DASH']};"
            " border-radius: 20px;"
            f' color: {PAL["CODE_EMPTY"]}; font-family: "Segoe UI Variable Display", "Segoe UI";'
            " font-size: 46px; font-weight: 600; letter-spacing: 2px;"
        )

    def _build_result_card(self) -> QWidget:
        card = Card("识别结果")
        self.code_label = QLabel("------")
        self.code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code_label.setFixedHeight(150)
        self.code_label.setFont(QFont(FONT_MONO, 40, QFont.Weight.Bold))
        self.code_label.setStyleSheet(self._code_style())
        self.code_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.code_label.setToolTip("双击复制这个房间码")
        self.code_label.installEventFilter(self)
        card.body.addWidget(self.code_label)

        self.result_hint = QLabel("等待开始识别")
        self.result_hint.setObjectName("Muted")
        card.body.addWidget(self.result_hint)

        row = QHBoxLayout()
        self.copy_btn = QPushButton("复制结果")
        self.copy_btn.setObjectName("Ghost")
        self.copy_btn.setFixedWidth(104)
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(self.copy_btn, "mdi6.content-copy")
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self.ctrl.copy_last)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        self.scan_label = QLabel("扫描 0 次 · 单轮 0 ms")
        self.scan_label.setStyleSheet(
            f'color: {FAINT}; font-family: "Consolas"; font-size: 12px;'
        )
        row.addWidget(self.scan_label)
        card.body.addLayout(row)
        return card

    def _build_history_card(self) -> QWidget:
        card = Card("识别历史")
        head = QHBoxLayout()
        t = QLabel("本次运行命中的房间码")
        t.setObjectName("Muted")
        head.addWidget(t)
        head.addStretch(1)
        clear = QPushButton("清空")
        clear.setObjectName("Mini")
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(clear, "mdi6.broom", MUTED, 14)
        clear.clicked.connect(self.ctrl.clear_history)
        head.addWidget(clear)
        card.body.addLayout(head)

        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        self.history_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.history_scroll.setStyleSheet("QScrollArea { background: transparent; }")
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        self.history_holder = holder
        self.history_layout = QVBoxLayout(holder)
        self.history_layout.setContentsMargins(10, 10, 10, 10)
        self.history_layout.setSpacing(8)
        self.history_empty = QLabel("还没有抓到房间码\n开始识别后，命中的码会按时间排在这里")
        self.history_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.history_empty.setWordWrap(True)
        self.history_empty.setStyleSheet(f"color: {MUTED}; font-size: 12px; padding: 36px;")
        self.history_layout.addWidget(self.history_empty)
        self.history_layout.addStretch(1)
        self.history_scroll.setWidget(holder)
        self.history_scroll.setMinimumHeight(160)
        card.body.addWidget(self.history_scroll, 1)
        return card

    # ---------------------------------------------------------------- 关于页
    def _style_anti_piracy(self) -> None:
        """警示条配色跟随主题：浅色用暖白底，深色改成暗红玻璃，不刺眼。"""
        banner = getattr(self, "_piracy_banner", None)
        if banner is None:
            return
        if getattr(self, "_theme", "light") == "dark":
            bg, bd = "rgba(192, 57, 43, 0.22)", "rgba(255, 122, 100, 0.34)"
            t1c, t2c = "#FF9182", "#DFB3AB"
        else:
            bg, bd = "#FFF2EE", "#FFD0C2"
            t1c, t2c = "#C0392B", "#8A4B3A"
        banner.setStyleSheet(
            f"QFrame#AntiPiracyBanner {{ background: {bg}; border: 1px solid {bd};"
            " border-radius: 16px; }"
        )
        self._piracy_title.setStyleSheet(f"color: {t1c}; font-size: 19px; font-weight: 700;")
        self._piracy_text.setStyleSheet(f"color: {t2c}; font-size: 12px;")

    def _build_about_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        self.about_scroll = scroll
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(12)

        banner = QFrame()
        banner.setObjectName("AntiPiracyBanner")
        bl = QVBoxLayout(banner)
        bl.setContentsMargins(18, 14, 18, 14)
        bl.setSpacing(6)
        t1 = QLabel(identity.ANTI_PIRACY_TITLE)
        t2 = QLabel(identity.ANTI_PIRACY_TEXT)
        t2.setWordWrap(True)
        bl.addWidget(t1)
        bl.addWidget(t2)
        self._piracy_banner = banner
        self._piracy_title = t1
        self._piracy_text = t2
        self._style_anti_piracy()
        lay.addWidget(banner)

        two = QHBoxLayout()
        two.setSpacing(14)

        info = Card("关于")
        info.body.setSpacing(6)
        head = SettingRow("mdi6.shield-check-outline", "blue")
        name = QLabel("RoomLens")
        name.setStyleSheet(f"color: {TEXT}; font-size: 17px; font-weight: 600;")
        head.text_col.addWidget(name)
        tag = QLabel(f"v{APP_VERSION} · 开源免费 · {identity.LICENSE_NAME} License")
        tag.setObjectName("Faint")
        head.text_col.addWidget(tag)
        info.body.addWidget(head)

        sub = QLabel("屏幕房间码识别 · Windows 10 / 11")
        sub.setObjectName("Muted")
        sub.setContentsMargins(54, 0, 0, 0)
        info.body.addWidget(sub)

        author = QLabel(f"作者 {identity.AUTHOR}    {identity.OFFICIAL_URL}")
        author.setObjectName("Muted")
        author.setWordWrap(True)
        author.setContentsMargins(54, 0, 0, 0)
        info.body.addWidget(author)

        fp = QLabel(identity.build_fingerprint())
        fp.setObjectName("Faint")
        fp.setContentsMargins(54, 0, 0, 0)
        info.body.addWidget(fp)

        verify = QLabel(identity.VERIFY_TEXT)
        verify.setObjectName("Faint")
        verify.setWordWrap(True)
        verify.setContentsMargins(54, 0, 0, 0)
        info.body.addWidget(verify)

        info.body.addStretch(1)
        row = QHBoxLayout()
        row.setContentsMargins(54, 0, 0, 0)
        row.setSpacing(8)
        gh = QPushButton("打开 GitHub 仓库")
        gh.setObjectName("Ghost")
        gh.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(gh, "mdi6.github", MUTED)
        gh.clicked.connect(lambda: webbrowser.open(identity.OFFICIAL_URL))
        row.addWidget(gh)
        row.addStretch(1)
        diag = QPushButton("复制诊断信息")
        diag.setObjectName("Ghost")
        diag.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(diag, "mdi6.clipboard-text-outline", MUTED)
        diag.clicked.connect(self._copy_diag)
        row.addWidget(diag)
        info.body.addLayout(row)
        two.addWidget(info, 3)

        two.addWidget(self._build_donate_card(), 2)
        lay.addLayout(two)

        card = Card("使用前须知 · 免责声明")
        box = QTextBrowser()
        try:
            from .disclaimer import DISCLAIMER_TEXT
            box.setPlainText(DISCLAIMER_TEXT)
        except Exception:
            box.setPlainText("免责声明文本不可用")
        box.setFixedHeight(76)
        card.body.addWidget(box)
        lay.addWidget(card)
        lay.addStretch(1)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)
        return page

    def _build_donate_card(self) -> Card:
        """打赏卡片：支付宝与微信两张码并排，不弹窗、不锁功能、不校验。"""
        card = Card("支持作者")
        self.donate_card = card

        def qr_box(path: str, fallback: str, caption: str) -> QWidget:
            box = QWidget()
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(6)

            holder = QFrame()
            holder.setObjectName("DonateQR")
            holder.setFixedSize(140, 140)
            holder.setStyleSheet(
                "QFrame#DonateQR { background: #FFFFFF; border: 1px solid #E6EAF2;"
                " border-radius: 14px; }"
            )
            hl = QVBoxLayout(holder)
            hl.setContentsMargins(8, 8, 8, 8)
            pix = QPixmap(path) if path else QPixmap()
            if not pix.isNull():
                pic = QLabel()
                pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
                pic.setPixmap(
                    pix.scaled(
                        124,
                        124,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                hl.addWidget(pic)
            else:
                miss = QLabel(fallback)
                miss.setAlignment(Qt.AlignmentFlag.AlignCenter)
                miss.setWordWrap(True)
                miss.setStyleSheet(f"color: {FAINT}; font-size: 10px; border: none;")
                hl.addWidget(miss)

            col.addWidget(holder, 0, Qt.AlignmentFlag.AlignHCenter)
            cap = QLabel(caption)
            cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cap.setStyleSheet(f"color: {FAINT}; font-size: 10.5px;")
            col.addWidget(cap)
            return box

        qr_row = QHBoxLayout()
        qr_row.setSpacing(14)
        qr_row.addStretch(1)
        qr_row.addWidget(
            qr_box(donate.qr_path(), "收款码未放置\n\nassets\\donate_alipay.png", "支付宝")
        )
        qr_row.addWidget(
            qr_box(donate.wechat_path(), "赞赏码未放置\n\nassets\\donate_wechat.png", "微信赞赏")
        )
        qr_row.addStretch(1)
        card.body.addLayout(qr_row)

        t = QLabel("请作者喝杯奶茶")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"color: {TEXT}; font-size: 14px; font-weight: 600;")
        d = QLabel(donate.TEXT)
        d.setWordWrap(True)
        d.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
        note = QLabel("支付宝 / 微信扫码 · " + donate.NOTE)
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        note.setStyleSheet(f"color: {FAINT}; font-size: 11px;")
        card.body.addWidget(t)
        card.body.addWidget(d)
        card.body.addWidget(note)
        card.body.addStretch(1)
        return card

    # ---------------------------------------------------------------- 设置页
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("Page")
        page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        scroll = QScrollArea()
        self.settings_scroll = scroll
        scroll.setWidgetResizable(True)
        # iOS 风格：滚动条不常驻，滚轮 / 触控板照常滚，靠卡片被裁切暗示还有内容
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        col = QVBoxLayout(holder)
        col.setContentsMargins(2, 2, 2, 2)
        col.setSpacing(14)

        col.addWidget(self._settings_live())
        col.addWidget(self._settings_engine())
        col.addWidget(self._settings_hotkey())
        col.addWidget(self._settings_behavior())
        col.addWidget(self._settings_advanced())
        col.addWidget(self._settings_update())
        col.addWidget(self._settings_debug())
        col.addStretch(1)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)
        # 每个分组最后一行不画分隔线，和 iOS 列表一致
        for card in holder.findChildren(Card):
            lay = card.body
            for i in range(lay.count() - 1, -1, -1):
                it = lay.itemAt(i)
                wgt = it.widget() if it else None
                if isinstance(wgt, SettingRow):
                    wgt.set_last(True)
                    break

        # 底部操作栏：白底 + 上边框，和可滚动内容明确分开
        bar = QFrame()
        self.save_bar = bar
        bar.setObjectName("SaveBar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(16, 4, 16, 8)
        tip = QLabel("改完记得保存，识别中的参数会立即按新值重启。")
        tip.setObjectName("Faint")
        bar_lay.addWidget(tip)
        bar_lay.addStretch(1)
        save = QPushButton("保存设置")
        save.setObjectName("Primary")
        save.setFixedSize(156, 46)
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.clicked.connect(self._save_settings)
        bar_lay.addWidget(save)
        outer.addWidget(bar)
        return page

    def _settings_live(self) -> QWidget:
        card = Card("直播流")
        row = SettingRow("mdi6.access-point", "purple")
        t = QLabel("默认清晰度")
        t.setObjectName("RowTitle")
        row.text_col.addWidget(t)
        self.live_quality_box = QComboBox()
        for label, val in (
            ("FULL_HD1 · 1080p 60fps", "FULL_HD1"),
            ("HD1 · 720p 60fps", "HD1"),
            ("SD1 · 流畅", "SD1"),
            ("SD2 · 省流", "SD2"),
        ):
            self.live_quality_box.addItem(label, val)
        idx = self.live_quality_box.findData(str(self.cfg.get("live_quality") or "FULL_HD1"))
        self.live_quality_box.setCurrentIndex(max(0, idx))
        self.live_quality_box.setFixedWidth(210)
        row.row_layout.addWidget(self.live_quality_box, 0, Qt.AlignmentFlag.AlignVCenter)
        card.body.addWidget(row)
        card.body.addWidget(self._switch_row(
            "低延迟模式", "FLV 直连，比 HLS 少 3~4 秒延迟", "live_low_latency",
            "mdi6.rocket-launch-outline", "orange"))
        card.body.addWidget(self._switch_row(
            "自动等待开播", "未开播时每 30 秒探测，开播自动连接", "live_auto_connect",
            "mdi6.clock-outline", "green"))

        # 直播组件（PyAV + numpy，约 110 MB，按需下载）
        self.live_pack_row = QWidget()
        self.live_pack_row.setObjectName("Page")
        lp = QHBoxLayout(self.live_pack_row)
        lp.setContentsMargins(54, 2, 0, 6)
        lp.setSpacing(10)
        self.live_pack_btn = QPushButton(f"下载直播组件（约 {live_support.APPROX_MB} MB）")
        self.live_pack_btn.setObjectName("Ghost")
        self.live_pack_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.live_pack_btn.clicked.connect(self._install_live_pack)
        self.live_pack_note = QLabel("")
        self.live_pack_note.setObjectName("Faint")
        lp.addWidget(self.live_pack_btn)
        lp.addWidget(self.live_pack_note)
        lp.addStretch(1)
        card.body.addWidget(self.live_pack_row)
        self._refresh_live_pack_row()
        return card

    def _settings_engine(self) -> QWidget:
        card = Card("识别引擎")
        row = SettingRow("mdi6.cog-outline", "blue")
        t = QLabel("OCR 引擎")
        t.setObjectName("RowTitle")
        row.text_col.addWidget(t)
        self.engine_box = QComboBox()
        self.engine_box.addItem("系统 OCR（最快）", "winocr")
        self.engine_box.addItem("Tesseract（兼容）", "tesseract")
        self.engine_box.addItem("RapidOCR（高精度）", "rapidocr")
        idx = self.engine_box.findData(self.cfg.get("engine"))
        self.engine_box.setCurrentIndex(max(0, idx))
        self.engine_box.setFixedWidth(210)
        self.engine_box.currentIndexChanged.connect(self._refresh_engine_hint)
        row.row_layout.addWidget(self.engine_box, 0, Qt.AlignmentFlag.AlignVCenter)
        card.body.addWidget(row)

        self.engine_note = QLabel("")
        self.engine_note.setObjectName("Muted")
        self.engine_note.setWordWrap(True)
        self.engine_note.setContentsMargins(54, 0, 0, 0)
        card.body.addWidget(self.engine_note)

        self.rapid_row = QWidget()
        self.rapid_row.setObjectName("Page")
        rl = QHBoxLayout(self.rapid_row)
        rl.setContentsMargins(54, 2, 0, 6)
        rl.setSpacing(10)
        self.rapid_install_btn = QPushButton(
            f"下载高精度组件（约 {rapidocr_support.APPROX_MB} MB）"
        )
        self.rapid_install_btn.setObjectName("Ghost")
        self.rapid_install_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rapid_install_btn.clicked.connect(self._install_rapid)
        self.rapid_note = QLabel("只下一次，装在当前用户目录")
        self.rapid_note.setObjectName("Faint")
        rl.addWidget(self.rapid_install_btn)
        rl.addWidget(self.rapid_note)
        rl.addStretch(1)
        card.body.addWidget(self.rapid_row)
        self.rapid_row.setVisible(False)

        card.body.addWidget(self._switch_row(
            "自动复核", "确认后再多扫几帧，发现更准确的码会自动更正", "verify_enabled",
            "mdi6.check-decagram-outline", "blue"))
        card.body.addWidget(self._switch_row(
            "模糊模式", "画面糊、字体发虚时放宽匹配；清晰画面不要开", "fuzzy_mode",
            "mdi6.blur", "purple"))
        card.body.addWidget(self._spin_row(
            "连续确认帧数", "连续几帧一致才算数，1 最快", "confirm_frames", 1, 5,
            icon="mdi6.counter", tint="cyan"))
        return card

    def _settings_hotkey(self) -> QWidget:
        card = Card("快捷键")
        card.body.addWidget(self._switch_row(
            "启用全局热键", "在任何窗口都生效（游戏无边框全屏也有效）", "hotkey_toggle",
            "mdi6.keyboard-outline", "blue"))
        self.hk_toggle_edit = QKeySequenceEdit(QKeySequence(self.hk_toggle))
        self.hk_area_edit = QKeySequenceEdit(QKeySequence(self.hk_area))
        for edit in (self.hk_toggle_edit, self.hk_area_edit):
            edit.setFixedWidth(160)
            edit.setStyleSheet(
                f"QKeySequenceEdit {{ background: {CARD}; border: 1px solid {BORDER};"
                " border-radius: 10px; padding: 4px 8px; }}"
            )
        card.body.addWidget(self._labeled_row(
            "开始 / 停止", self.hk_toggle_edit, "mdi6.play-circle-outline", "green"))
        card.body.addWidget(self._labeled_row(
            "框选区域", self.hk_area_edit, "mdi6.crop-square", "orange"))
        tip = QLabel("只支持 F1–F12，两个键不能重复。改完点保存生效。")
        tip.setObjectName("Faint")
        tip.setContentsMargins(54, 0, 0, 0)
        card.body.addWidget(tip)
        return card

    def _settings_behavior(self) -> QWidget:
        card = Card("使用行为")
        card.body.addWidget(self._switch_row(
            "识别后自动复制", "把房间码直接放进剪贴板，进游戏 Ctrl+V", "auto_copy",
            "mdi6.content-copy", "blue"))
        card.body.addWidget(self._switch_row(
            "识别成功提示音", "听到一声提示就知道抓到了", "play_sound",
            "mdi6.volume-high", "purple"))
        card.body.addWidget(self._switch_row(
            "对截图 / 录屏隐藏本窗口", "防止软件窗口压住监控区域时自己识别自己", "hide_from_capture",
            "mdi6.eye-off-outline", "gray"))
        card.body.addWidget(self._switch_row(
            "启动时检查更新", "有新版本在顶栏显示提示", "check_update",
            "mdi6.update", "green"))
        card.body.addWidget(self._spin_row(
            "命中后自动停止（秒）", "0 表示不停止，抓到码就停，适合只上车一次的场景",
            "auto_stop_after", 0, 120, icon="mdi6.timer-outline", tint="orange"))
        return card

    def _settings_advanced(self) -> QWidget:
        card = Card("高级")
        card.body.addWidget(self._switch_row(
            "多尺度预处理", "放大 + 锐化再识别，提升小字命中率", "preprocess",
            "mdi6.image-multiple-outline", "blue"))
        card.body.addWidget(self._spin_row(
            "扫描间隔（毫秒）", "越小越快，也越吃 CPU", "interval_ms", 50, 1000, step=10,
            icon="mdi6.speedometer", tint="cyan"))
        card.body.addWidget(self._spin_row(
            "历史保留条数", "超过后自动丢掉最旧的", "history_limit", 10, 200, step=10,
            icon="mdi6.history", tint="gray"))

        row = SettingRow("mdi6.file-cog-outline", "purple")
        t = QLabel("Tesseract 路径")
        t.setObjectName("RowTitle")
        row.text_col.addWidget(t)
        self.tess_edit = QLineEdit(str(self.cfg.get("tesseract_path") or ""))
        self.tess_edit.setFixedWidth(240)
        row.row_layout.addWidget(self.tess_edit, 0, Qt.AlignmentFlag.AlignVCenter)
        browse = QPushButton("浏览")
        browse.setObjectName("Ghost")
        browse.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(browse, "mdi6.folder-open-outline", MUTED)
        browse.clicked.connect(self._browse_tesseract)
        row.row_layout.addWidget(browse, 0, Qt.AlignmentFlag.AlignVCenter)
        card.body.addWidget(row)
        return card

    def _settings_update(self) -> QWidget:
        card = Card("软件更新")
        row = SettingRow("mdi6.cloud-download-outline", "green")
        cur = QLabel(f"当前版本  v{APP_VERSION}")
        cur.setStyleSheet(f"color: {TEXT}; font-size: 15px;")
        row.text_col.addWidget(cur)
        self.ver_latest = QLabel("最新版本：尚未检查")
        self.ver_latest.setObjectName("Faint")
        row.text_col.addWidget(self.ver_latest)
        self.btn_check = QPushButton("检查更新")
        self.btn_check.setObjectName("Ghost")
        self.btn_check.setFixedSize(110, 36)
        self.btn_check.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(self.btn_check, "mdi6.autorenew", MUTED)
        self.btn_check.clicked.connect(self._manual_check)
        row.row_layout.addWidget(self.btn_check, 0, Qt.AlignmentFlag.AlignVCenter)
        card.body.addWidget(row)
        note = QLabel("只在启动时自动检查一次，发现新版本才提示；平时不联网、不占带宽。")
        note.setObjectName("Faint")
        note.setWordWrap(True)
        note.setContentsMargins(54, 0, 0, 0)
        card.body.addWidget(note)
        return card

    def _settings_debug(self) -> QWidget:
        card = Card("排障")
        tip = QLabel("识别不准时先复制诊断信息，能看出是区域、引擎还是清晰度的问题。")
        tip.setObjectName("Muted")
        tip.setWordWrap(True)
        card.body.addWidget(tip)
        row = QHBoxLayout()
        diag = QPushButton("复制诊断信息")
        diag.setObjectName("Ghost")
        diag.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(diag, "mdi6.clipboard-text-outline", MUTED)
        diag.clicked.connect(self._copy_diag)
        row.addWidget(diag)
        folder = QPushButton("打开配置目录")
        folder.setObjectName("Ghost")
        folder.setCursor(Qt.CursorShape.PointingHandCursor)
        _set_btn_icon(folder, "mdi6.folder-outline", MUTED)
        folder.clicked.connect(self._open_data_dir)
        row.addWidget(folder)
        row.addStretch(1)
        card.body.addLayout(row)
        return card

    def _switch_row(self, title: str, desc: str, key: str,
                    icon: str = "", tint: str = "blue") -> QWidget:
        row = SettingRow(icon, tint)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        row.text_col.addWidget(t)
        d = QLabel(desc)
        d.setObjectName("Faint")
        d.setWordWrap(True)
        row.text_col.addWidget(d)
        sw = Switch(bool(self.cfg.get(key)))
        sw.setObjectName(f"sw_{key}")
        row.row_layout.addWidget(sw, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _switch_by_key(self, key: str) -> Switch | None:
        for sw in self.findChildren(Switch, f"sw_{key}"):
            return sw
        return None

    def _spin_row(self, title: str, desc: str, key: str, lo: int, hi: int,
                  step: int = 1, icon: str = "", tint: str = "blue") -> QWidget:
        row = SettingRow(icon, tint)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        row.text_col.addWidget(t)
        d = QLabel(desc)
        d.setObjectName("Faint")
        d.setWordWrap(True)
        row.text_col.addWidget(d)
        spin = QSpinBox()
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.setValue(int(self.cfg.get(key) or lo))
        spin.setFixedWidth(120)
        spin.setFixedHeight(36)
        spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        spin.setObjectName(f"spin_{key}")
        row.row_layout.addWidget(spin, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _spin_by_key(self, key: str) -> QSpinBox | None:
        for sp in self.findChildren(QSpinBox, f"spin_{key}"):
            return sp
        return None

    def _labeled_row(self, title: str, widget: QWidget,
                     icon: str = "", tint: str = "blue") -> QWidget:
        row = SettingRow(icon, tint)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        row.text_col.addWidget(t)
        row.row_layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _browse_tesseract(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择 Tesseract 目录")
        if path:
            self.tess_edit.setText(path)

    def _open_data_dir(self) -> None:
        try:
            import os
            os.startfile(str(data_dir()))
        except Exception as e:
            QMessageBox.warning(self, APP_TITLE, f"打不开目录：{e}")

    # ---------------------------------------------------------------- 业务转发
    def _tick(self) -> None:
        self.ctrl.pump(0.2)
        self.timer.setInterval(80 if self.ctrl.running else 250)
        if getattr(self.ctrl, "source", "screen") == "live" and self.ctrl.running:
            self._live_ticks = getattr(self, "_live_ticks", 0) + 1
            if self._live_ticks % 8 == 0:
                self._refresh_live_line()

    def _refresh_live_line(self) -> None:
        info = getattr(self.ctrl, "live_info", None) or {}
        if info.get("status") != 2:
            return
        feed = getattr(self.ctrl, "live_feed", None)
        w = getattr(feed, "width", 0) if feed else 0
        h = getattr(feed, "height", 0) if feed else 0
        fps = info.get("fps") or (getattr(feed, "fps", 0) if feed else 0)
        title = str(info.get("title") or "")
        parts = ["● 直播中"]
        if w and h:
            parts.append(f"{w}x{h}")
        if fps:
            parts.append(f"{float(fps):.0f}fps")
        if title:
            parts.append(title)
        try:
            self.live_status.setText(" · ".join(parts))
            self.live_status.setStyleSheet(f"color: {OK}; font-size: 12px;")
        except Exception:
            pass

    def _on_interval(self, value: int) -> None:
        v = int(round(value / 10) * 10)
        self.cfg.set("interval_ms", v, save=False)
        self.interval_show.setText(f"{v} ms")

    def _switch_page(self, index: int) -> None:
        if index == self.pages.currentIndex():
            return
        self.pages.setCurrentIndex(index)
        self._fade_in(self.pages.currentWidget(), 190, 0.2)

    def _fade_in(self, widget: QWidget, duration: int = 220, start: float = 0.3) -> None:
        """轻量淡入。结束后立刻移除透明度特效，不让它长期挂在控件上拖慢重绘。"""
        try:
            if widget.graphicsEffect() is not None:
                widget.setGraphicsEffect(None)
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", self)
            anim.setDuration(duration)
            anim.setStartValue(start)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.finished.connect(lambda w=widget: w.setGraphicsEffect(None))
            anim.start()
            self._fade_anims = (getattr(self, "_fade_anims", []) + [anim])[-6:]
        except Exception:
            pass

    def _set_pill(self, running: bool) -> None:
        if running:
            dot = WARN if self._pulse_state else "#F0B36A"
            self.status_pill.setText(
                f'<span style="color:{dot};">●</span>'
                f'  <span style="color:{WARN};">识别中</span>'
            )
        else:
            self.status_pill.setText(
                f'<span style="color:{OK};">●</span>'
                f'  <span style="color:{OK};">就绪</span>'
            )
        self.status_pill.setStyleSheet("font-size: 14px; font-weight: 600; background: transparent;")

    def _pulse_tick(self) -> None:
        self._pulse_state ^= 1
        self._set_pill(True)

    def on_state(self, running: bool) -> None:
        if running:
            self.main_btn.setText(f"停止识别  {self.hk_toggle}")
            self.main_btn.setProperty("role", "stop")
            repolish(self.main_btn)
            self._pulse_state = 0
            self._set_pill(True)
            self._pulse_timer.start()
            self.result_hint.setText(
                "正在监听直播画面…" if getattr(self.ctrl, "source", "screen") == "live"
                else "正在扫描监控区域…"
            )
            self.result_hint.setStyleSheet(f"color: {MUTED};")
        else:
            self._pulse_timer.stop()
            self.main_btn.setText(f"开始识别  {self.hk_toggle}")
            self.main_btn.setProperty("role", "")
            repolish(self.main_btn)
            self._set_pill(False)
            self.result_hint.setText("已停止识别")
            self.result_hint.setStyleSheet(f"color: {MUTED};")

    def on_code(self, code: str, copied: bool, at: str) -> None:
        self.code_label.setText(code)
        self.code_label.setStyleSheet(self._code_style(True))
        self._fade_in(self.code_label, 240, 0.25)
        self.copy_btn.setEnabled(True)
        if self.cfg.get("auto_copy"):
            self.result_hint.setText(
                f"已复制到剪贴板（{at}）" if copied else "识别成功，但复制失败"
            )
            self.result_hint.setStyleSheet(f"color: {OK if copied else WARN};")
            if copied:
                self.show_toast(f"已复制  {code}")
        else:
            self.result_hint.setText(f"识别成功（{at}）")
            self.result_hint.setStyleSheet(f"color: {OK};")

    def _jump_donate(self) -> None:
        """顶部打赏按钮：跳到关于页的打赏卡片。"""
        self.tabs.set_index(1)
        QTimer.singleShot(160, self._reveal_donate)

    def _reveal_donate(self) -> None:
        card = getattr(self, "donate_card", None)
        if card is None:
            return
        try:
            self.about_scroll.ensureWidgetVisible(card, 0, 18)
        except Exception:
            pass

    def on_correction(self, old: str, new: str) -> None:
        self.code_label.setText(new)
        self.code_label.setStyleSheet(self._code_style(True))
        self.result_hint.setText(f"复核修正为 {new}（已重新复制）")
        self.result_hint.setStyleSheet(f"color: {WARN};")

    def on_history(self, rows) -> None:
        cache = self._hist_cache
        if cache is not None and len(rows) == len(cache) + 1 and rows[: len(cache)] == cache:
            self._hist_cache = rows
            self.history_empty.hide()
            self._history_row(*rows[-1])
            self._scroll_to_bottom()
            return

        self._hist_cache = rows
        for i in reversed(range(self.history_layout.count())):
            item = self.history_layout.itemAt(i)
            if item is None:
                continue
            w = item.widget()
            if w is not None and w is not self.history_empty:
                self.history_layout.removeWidget(w)
                w.deleteLater()
        if not rows:
            self.history_empty.show()
            return
        self.history_empty.hide()
        for at, code in rows:
            self._history_row(at, code, prepend=False)
        self._scroll_to_bottom()

    def _history_row(self, at: str, code: str, prepend: bool = False) -> None:
        row = QFrame()
        row.setObjectName("HistRow")
        row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(12, 8, 10, 8)
        lay.setSpacing(10)
        t = QLabel(at)
        t.setStyleSheet(f'color: {MUTED}; font-family: "Consolas"; font-size: 12px;')
        t.setFixedWidth(64)
        lay.addWidget(t)
        c = QLabel(code)
        c.setStyleSheet(f'color: {TEXT}; font-family: "Consolas"; font-size: 16px; font-weight: 700;')
        lay.addWidget(c)
        lay.addStretch(1)
        btn = QPushButton("复制")
        btn.setObjectName("Mini")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _=False, v=code: self.ctrl.copy_code(v))
        lay.addWidget(btn)

        # 插在 stretch 之前
        idx = self.history_layout.count() - 1
        self.history_layout.insertWidget(max(0, idx), row)

    def _scroll_to_bottom(self) -> None:
        bar = self.history_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def on_scan(self, count: int, cost: float) -> None:
        if not self.ctrl.running:
            return
        text = f"扫描 {count} 次 · 单轮 {int(cost)} ms"
        if text != self._scan_text:
            self._scan_text = text
            self.scan_label.setText(text)

    def on_preview(self, img: Image.Image) -> None:
        if getattr(self.ctrl, "source", "screen") == "live":
            self._show_live_preview(img)
            return
        try:
            w, h = img.size
            scale = min(300 / max(1, w), 86 / max(1, h), 4)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            resized = img.convert("RGB").resize((nw, nh), Image.Resampling.BILINEAR)
            data = resized.tobytes("raw", "RGB")
            qimg = QImage(data, nw, nh, nw * 3, QImage.Format.Format_RGB888).copy()
            self.preview_label.setStyleSheet(
                f"background: {PAL['PREVIEW_BG']}; border: none; border-radius: 14px;"
            )
            self.preview_label.setPixmap(QPixmap.fromImage(qimg))
        except Exception:
            pass

    def on_status(self, message: str, level: str) -> None:
        color = {"error": DANGER, "ok": OK, "warn": WARN}.get(level, MUTED)
        self.result_hint.setText(message)
        self.result_hint.setStyleSheet(f"color: {color};")

    def on_update(self, version: str, page: str) -> None:
        # 兼容旧状态通道：只在顶栏挂一条提示，详细弹窗走 on_update_found
        self._update_page = page
        self.update_hint.setText(f"↑ 新版本 {version}")
        self.update_hint.show()

    def on_update_found(self, info: dict) -> None:
        manual = bool(info.get("manual"))
        if hasattr(self, "btn_check"):
            self.btn_check.setEnabled(True)
            self.btn_check.setText("检查更新")

        if info.get("error"):
            if manual:
                self.show_toast("检查更新失败，稍后再试", "warn")
            return

        self._latest_info = info
        latest = f"v{info.get('version')}"
        if hasattr(self, "ver_latest"):
            self.ver_latest.setText(
                f"最新版本  {latest}" if info.get("newer") else f"已是最新（{latest}）"
            )

        if not info.get("newer"):
            if manual:
                self.show_toast(f"已经是最新版本  v{APP_VERSION}")
            return

        skip = str(self.cfg.get("update_skip_version") or "")
        if not manual and skip == str(info.get("tag") or "") and not update_forced(info):
            return

        self.update_hint.setText(f"↑ 新版本 {latest}")
        self.update_hint.show()
        if update_forced(info):
            self._lock_for_update(info)
        self._show_update(info)

    def _lock_for_update(self, info: dict) -> None:
        """强制更新期间冻结识别：按钮禁用、热键不再生效。"""
        self._update_lock = True
        try:
            self.ctrl.stop()
        except Exception:
            pass
        try:
            self.main_btn.setEnabled(False)
            self.main_btn.setText("请先更新")
        except Exception:
            pass
        self.result_hint.setText(
            f"v{info.get('version')} 为强制更新，装好之后才能继续识别"
        )
        self.result_hint.setStyleSheet(f"color: {WARN};")

    def _open_update_hint(self) -> None:
        if self._latest_info:
            self._show_update(self._latest_info)
        else:
            self.tabs.set_index(2)

    def _manual_check(self) -> None:
        if hasattr(self, "btn_check"):
            self.btn_check.setEnabled(False)
            self.btn_check.setText("检查中…")
        self.ctrl.check_update_async(force=True)

    def _show_update(self, info: dict) -> None:
        if self._update_dialog is not None and self._update_dialog.isVisible():
            return
        dialog = UpdateDialog(self, info, self.cfg, force=update_forced(info))
        dialog.adjustSize()
        geo = self.geometry()
        dialog.move(
            geo.center().x() - dialog.width() // 2,
            geo.center().y() - dialog.height() // 2,
        )
        self._update_dialog = dialog
        dialog.finished.connect(lambda _r=0: setattr(self, "_update_dialog", None))
        dialog.exec()

    def eventFilter(self, obj, event) -> bool:
        # 双击结果大字直接复制，比去点小按钮顺手
        if obj is getattr(self, "code_label", None) and event.type() == QEvent.Type.MouseButtonDblClick:
            self.ctrl.copy_last()
            return True
        # 双击直播预览直接开大窗
        if obj is getattr(self, "live_preview", None) and event.type() == QEvent.Type.MouseButtonDblClick:
            self._open_live_preview()
            return True
        return super().eventFilter(obj, event)

    def on_area(self, area) -> None:
        self.area_label.setText(self._area_text())

    def on_copied(self, code: str) -> None:
        self.result_hint.setText(f"已复制 {code}")
        self.result_hint.setStyleSheet(f"color: {OK};")
        self.show_toast(f"已复制  {code}")

    def on_start_failed(self, reason: str) -> None:
        QMessageBox.warning(self, "引擎不可用", reason)
        self.tabs.set_index(2)

    # ---------------------------------------------------------------- 区域
    def _area_text(self) -> str:
        x, y, w, h = self.cfg.area
        return f"X {x}    Y {y}    {w} x {h}"

    def _manual_area(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(
            self, "手动输入监控区域",
            "按 X Y 宽度 高度 输入 4 个整数：",
            text=f"{self.cfg.area[0]} {self.cfg.area[1]} {self.cfg.area[2]} {self.cfg.area[3]}",
        )
        if not ok or not text.strip():
            return
        try:
            parts = [int(p) for p in text.replace(",", " ").split()]
            if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
                raise ValueError
        except Exception:
            QMessageBox.showerror("输入有误", "请按 X Y 宽度 高度 的格式输入 4 个整数")
            return
        self.ctrl.set_area(parts)
        self.on_status("监控区域已更新", "ok")
        self.ctrl.grab_once()

    def select_area(self) -> None:
        self.hide()
        QTimer.singleShot(140, self._show_selector)

    def _show_selector(self) -> None:
        try:
            self._selector = AreaSelector()
            self._selector.done.connect(self._area_picked)
            self._selector.show()
            self._selector.raise_()
            self._selector.activateWindow()
        except Exception as e:
            self.show()
            QMessageBox.showerror("框选失败", str(e))

    def _area_picked(self, area) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        if area:
            self.ctrl.set_area(area)
            self.on_status("监控区域已更新", "ok")
            self.ctrl.grab_once()

    # ---------------------------------------------------------------- 设置
    def _refresh_engine_hint(self, *_args) -> None:
        name = self.engine_box.currentData() if hasattr(self, "engine_box") else self.cfg.get("engine")
        ok, desc = engine_status(name, self.cfg.get("tesseract_path") or "")
        self.engine_pill.setText({
            "winocr": "系统 OCR",
            "tesseract": "Tesseract",
            "rapidocr": "RapidOCR",
        }.get(name, "OCR"))
        self.engine_desc.setText(desc)
        self.engine_desc.setStyleSheet(f"color: {MUTED if ok else DANGER};")
        if hasattr(self, "engine_note"):
            self.engine_note.setText(desc)
            self.engine_note.setStyleSheet(
                f"color: {MUTED if ok else DANGER}; font-size: 12px;"
            )
        if hasattr(self, "status_pill"):
            self.status_pill.setText("●  就绪" if ok else "●  不可用")
            self.status_pill.setStyleSheet(
                f"color: {OK if ok else DANGER}; font-size: 14px; font-weight: 600;"
            )
        if hasattr(self, "rapid_row"):
            need = name == "rapidocr" and not ok
            self.rapid_row.setVisible(need)
            if not need and getattr(self, "_rapid_thread", None) is None:
                self.rapid_install_btn.setEnabled(True)
                self.rapid_install_btn.setText(
                    f"下载高精度组件（约 {rapidocr_support.APPROX_MB} MB）"
                )
                self.rapid_note.setText("只下一次，装在当前用户目录")

    def _install_rapid(self) -> None:
        if getattr(self, "_rapid_thread", None) is not None:
            return
        self.rapid_install_btn.setEnabled(False)
        self.rapid_install_btn.setText("正在下载 0%")
        self.rapid_note.setText("下载完自动解压，不用重启")
        t = RapidInstallThread(self)
        t.progress.connect(self._on_rapid_progress)
        t.done.connect(self._on_rapid_done)
        t.failed.connect(self._on_rapid_failed)
        self._rapid_thread = t
        t.start()

    def _on_rapid_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.rapid_install_btn.setText(f"正在下载 {int(done * 100 / total)}%")
        else:
            self.rapid_install_btn.setText(f"正在下载 {done // 1048576} MB")

    def _on_rapid_done(self) -> None:
        self._rapid_thread = None
        self.rapid_install_btn.setEnabled(True)
        self.rapid_install_btn.setText("安装完成，正在检测…")
        self.rapid_note.setText("组件已装好，引擎可以直接用了")
        self.show_toast("RapidOCR 组件已安装", "ok")
        self._refresh_engine_hint()

    def _on_rapid_failed(self, msg: str) -> None:
        self._rapid_thread = None
        self.rapid_install_btn.setEnabled(True)
        self.rapid_install_btn.setText("下载失败，点这里重试")
        self.rapid_note.setText(msg)
        self.show_toast("组件下载失败，检查网络后重试", "error")

    def _refresh_live_pack_row(self) -> None:
        if not hasattr(self, "live_pack_btn"):
            return
        if live_support.installed():
            self.live_pack_btn.setEnabled(False)
            self.live_pack_btn.setText("直播组件已安装")
            self.live_pack_note.setText("直播流识别可以直接用")
        else:
            self.live_pack_btn.setEnabled(True)
            self.live_pack_btn.setText(f"下载直播组件（约 {live_support.APPROX_MB} MB）")
            self.live_pack_note.setText("连接直播流前需要安装，只下一次")

    def _install_live_pack(self) -> None:
        if getattr(self, "_live_pack_thread", None) is not None:
            return
        self.live_pack_btn.setEnabled(False)
        self.live_pack_btn.setText("正在下载 0%")
        self.live_pack_note.setText("下载完自动解压，不用重启")
        t = LiveInstallThread(self)
        t.progress.connect(self._on_live_pack_progress)
        t.done.connect(self._on_live_pack_done)
        t.failed.connect(self._on_live_pack_failed)
        self._live_pack_thread = t
        t.start()

    def _on_live_pack_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.live_pack_btn.setText(f"正在下载 {int(done * 100 / total)}%")
        else:
            self.live_pack_btn.setText(f"正在下载 {done // 1048576} MB")

    def _on_live_pack_done(self) -> None:
        self._live_pack_thread = None
        self.show_toast("直播组件已安装，可以直接连直播间了", "ok")
        self._refresh_live_pack_row()

    def _on_live_pack_failed(self, msg: str) -> None:
        self._live_pack_thread = None
        self.live_pack_btn.setEnabled(True)
        self.live_pack_btn.setText("下载失败，点这里重试")
        self.live_pack_note.setText(msg)
        self.show_toast("直播组件下载失败，检查网络后重试", "error")

    def _save_settings(self) -> None:
        old_toggle, old_area = self.hk_toggle, self.hk_area
        toggle = self.hk_toggle_edit.keySequence().toString().upper() or "F6"
        area = self.hk_area_edit.keySequence().toString().upper() or "F7"
        if toggle not in HOTKEY_CHOICES:
            toggle = "F6"
        if area not in HOTKEY_CHOICES or area == toggle:
            area = "F7" if toggle != "F7" else "F8"
            QMessageBox.information(self, APP_TITLE, "两个快捷键不能重复，框选键已自动调整为 " + area)

        self.cfg.set("hotkey_toggle_key", toggle)
        self.cfg.set("hotkey_area_key", area)
        self.hk_toggle, self.hk_area = toggle, area
        self.hk_toggle_edit.setKeySequence(QKeySequence(toggle))
        self.hk_area_edit.setKeySequence(QKeySequence(area))

        self.cfg.set("engine", self.engine_box.currentData())
        try:
            self.cfg.set("live_quality", self.live_quality_box.currentData())
        except Exception:
            pass
        for key in ("verify_enabled", "fuzzy_mode", "auto_copy", "play_sound",
                    "hide_from_capture", "check_update", "preprocess", "hotkey_toggle",
                    "live_low_latency", "live_auto_connect"):
            sw = self._switch_by_key(key)
            if sw is not None:
                self.cfg.set(key, bool(sw.isChecked()))
        for key in ("confirm_frames", "interval_ms", "history_limit", "auto_stop_after"):
            sp = self._spin_by_key(key)
            if sp is not None:
                self.cfg.set(key, int(sp.value()))
        self.cfg.set("tesseract_path", self.tess_edit.text().strip())

        self.cfg.save()
        self.interval_slider.setValue(int(self.cfg.get("interval_ms")))
        self.interval_show.setText(f"{self.cfg.get('interval_ms')} ms")
        self.main_btn.setText(
            f"{'停止' if self.ctrl.running else '开始'}识别  {self.hk_toggle}"
        )
        self.footer_hint.setText(self._hotkey_hint_text())
        self._refresh_engine_hint()
        self._bind_hotkeys()
        self.ctrl.apply_settings()
        self._apply_capture_hide(notify=True)
        self.on_status("设置已保存", "ok")
        self.show_toast("设置已保存")

    def _bind_hotkeys(self) -> None:
        if not self.cfg.get("hotkey_toggle"):
            try:
                self.hotkeys.stop()
            except Exception:
                pass
            self.footer_hint.setText("全局热键已关闭，可用下方按钮启停")
            self.footer_hint.setStyleSheet(f"color: {MUTED}; font-size: 13px;")
            return
        failed = self.hotkeys.start(
            {self.hk_toggle: "toggle", self.hk_area: "area"}, self._on_hotkey
        )
        if failed:
            self.footer_hint.setText(
                f"{' / '.join(failed)} 已被其他程序占用，可在设置里换一个键"
            )
            self.footer_hint.setStyleSheet(f"color: {WARN}; font-size: 13px;")
        else:
            self.footer_hint.setText(self._hotkey_hint_text())
            self.footer_hint.setStyleSheet(f"color: {MUTED}; font-size: 13px;")

    def _on_hotkey(self, action: str) -> None:
        if getattr(self, "_update_lock", False):
            return
        if action == "toggle":
            self.ctrl.status_queue.put(("__toggle__", "hotkey"))
        elif action == "area":
            self.ctrl.status_queue.put(("__area__", "hotkey"))

    # ---------------------------------------------------------------- 窗口
    def _apply_capture_hide(self, notify: bool = False) -> bool:
        want = bool(self.cfg.get("hide_from_capture", True))
        if want and not winhide.supported():
            want = False
        ok = winhide.set_hidden(int(self.winId()), want)
        self._capture_hide_ok = ok
        if notify and want and not ok:
            QMessageBox.warning(
                self, APP_TITLE,
                "窗口隐藏没有设置成功。\n\n这一项需要 Windows 10 2004 及以上；"
                "请确认系统版本，或在设置里把它关掉。",
            )
        return True if not want else ok

    def _copy_diag(self) -> None:
        lines = [
            f"{APP_TITLE} v{APP_VERSION}",
            identity.build_fingerprint(),
            f"作者：{identity.AUTHOR}",
            f"系统：{platform.platform()}",
            f"Python：{sys.version.split()[0]}",
            f"引擎：{self.cfg.get('engine')}  （{engine_status(self.cfg.get('engine'), self.cfg.get('tesseract_path') or '')[1]}）",
            f"监控区域：{self.cfg.area}",
            f"扫描间隔：{self.cfg.get('interval_ms')} ms",
            f"连续确认帧数：{self.cfg.get('confirm_frames')}",
            f"热键：{self.hk_toggle} / {self.hk_area}",
            f"窗口隐藏：{winhide.state_text(int(self.winId()))}",
            f"Tesseract：{find_tesseract(self.cfg.get('tesseract_path') or '') or '未找到'}",
        ]
        text = "\n".join(lines)
        if clipboard.copy_text(text):
            self.show_toast("诊断信息已复制")
        else:
            QMessageBox.warning(self, APP_TITLE, "复制失败，请手动截图")

    def closeEvent(self, event) -> None:
        try:
            geo = self.geometry()
            if geo.width() >= 900:
                self.cfg.set(
                    "window_geometry",
                    f"{geo.width()}x{geo.height()}+{geo.x()}+{geo.y()}",
                    save=False,
                )
        except Exception:
            pass
        try:
            self.cfg.save()
        except Exception:
            pass
        try:
            self.ctrl.stop(silent=True)
        except Exception:
            pass
        try:
            self.hotkeys.stop()
        except Exception:
            pass
        super().closeEvent(event)

    def _ask_disclaimer(self) -> None:
        try:
            accepted = DisclaimerDialog.ask(self)
        except Exception:
            accepted = True
        self._need_disclaimer = False
        if accepted:
            try:
                self.cfg.set("disclaimer_accepted", True)
                self.cfg.save()
            except Exception:
                pass
        else:
            self.close()


# --------------------------------------------------------------------- 入口
def run(cfg: Config | None = None, skip_disclaimer: bool = False,
        auto_close_ms: int = 0) -> None:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    icon_path = icon_file()
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))
    win = QtMainWindow(cfg, skip_disclaimer=skip_disclaimer)
    win.show()
    if win._need_disclaimer:
        QTimer.singleShot(150, win._ask_disclaimer)
    if auto_close_ms > 0:
        QTimer.singleShot(auto_close_ms, app.quit)
        QTimer.singleShot(300, lambda: print("SELFTEST OK"))
    app.exec()




