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
    QColor,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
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
from . import clipboard, winhide
from .assets import icon_file
from .config import APP_TITLE, Config, data_dir
from .controller import Controller
from .extractor import STRICT_RE
from .hotkey import HOTKEY_CHOICES, GlobalHotkeys, hotkey_label
from .ocr_engine import engine_status, find_tesseract, prewarm_tesseract
from .update import DEFAULT_REPO

FONT_UI = "Microsoft YaHei UI"
FONT_EN = "Segoe UI"
FONT_MONO = "Consolas"

BG = "#F5F8FC"
CARD = "#FFFFFF"
BORDER = "#E5E5EA"
TEXT = "#111827"
MUTED = "#6B7280"
FAINT = "#9CA3AF"
ACCENT = "#007AFF"
ACCENT_HOVER = "#0066CC"
OK = "#22A552"
OK_SOFT = "#EAF7EF"
WARN = "#D97706"
DANGER = "#FF3B30"
SOFT_BG = "#F4F5F8"

GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$")
DEFAULT_W, DEFAULT_H = 1180, 820


QSS = f"""
QWidget {{
    font-family: "{FONT_UI}";
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, QWidget#Root {{ background: {BG}; }}
QFrame#Card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#HistRow {{
    background: {CARD};
    border: 1px solid #EEF1F5;
    border-radius: 10px;
}}
QFrame#HistRow:hover {{
    background: #F7FAFF;
    border-color: #D8E6FF;
}}
QLabel#Muted {{ color: {MUTED}; font-size: 13px; }}
QLabel#Faint {{ color: {FAINT}; font-size: 12px; }}
QLabel#CardTitle {{ color: {MUTED}; font-size: 13px; font-weight: 600; }}
QLabel#SectionTitle {{ color: {TEXT}; font-size: 15px; font-weight: 600; }}
QPushButton#Primary {{
    background: {ACCENT};
    color: #FFFFFF;
    border: none;
    border-radius: 23px;
    font-size: 16px;
    font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:pressed {{ background: #0059B3; }}
QPushButton#Primary[role="stop"] {{ background: {DANGER}; }}
QPushButton#Primary[role="stop"]:hover {{ background: #E0342B; }}
QPushButton#Ghost {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
    color: {TEXT};
    font-size: 13px;
    padding: 6px 12px;
}}
QPushButton#Ghost:hover {{ background: #F2F3F7; }}
QPushButton#Ghost:pressed {{ background: #E9EBF0; }}
QPushButton#Ghost:disabled {{ color: #C3C8D0; border-color: #EDEFF3; }}
QPushButton#Mini {{
    background: transparent;
    border: 1px solid {BORDER};
    border-radius: 11px;
    color: {TEXT};
    font-size: 12px;
    padding: 3px 10px;
}}
QPushButton#Mini:hover {{ background: #F2F3F7; }}
QPushButton#Link {{
    background: transparent;
    border: none;
    color: {ACCENT};
    font-size: 13px;
    font-weight: 600;
    padding: 0;
}}
QPushButton#Link:hover {{ color: {ACCENT_HOVER}; }}
QComboBox, QLineEdit, QSpinBox {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 6px 8px;
    font-size: 13px;
    selection-background-color: {ACCENT};
}}
QComboBox:focus, QLineEdit:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 4px;
    selection-background-color: #E8F1FF;
    selection-color: {TEXT};
    outline: none;
}}
QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; border: none; background: transparent; }}
QSlider::groove:horizontal {{ height: 6px; background: {BORDER}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {ACCENT};
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
}}
QSlider::handle:horizontal:hover {{ background: {ACCENT_HOVER}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #D3D7DE; border-radius: 4px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: #BFC4CD; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QTextBrowser {{
    background: #F7F8FA;
    border: 1px solid #EFF1F4;
    border-radius: 12px;
    padding: 10px;
    font-size: 13px;
}}
"""


# --------------------------------------------------------------------- 小部件
class Switch(QAbstractButton):
    """iOS 风格开关，带滑动动画。"""

    def __init__(self, checked: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(48, 28)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._t = 1.0 if checked else 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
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
        off = QColor("#D6DAE1")
        on = QColor(ACCENT)
        col = QColor(
            int(off.red() + (on.red() - off.red()) * t),
            int(off.green() + (on.green() - off.green()) * t),
            int(off.blue() + (on.blue() - off.blue()) * t),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        x = 3 + (w - h) * t
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, 3, h - 6, h - 6))


class SegmentedTabs(QWidget):
    """三段式页签，白滑块在浅灰底上滑动。"""

    changed = Signal(int)

    def __init__(self, labels: list[str], seg_width: int = 172, seg_height: int = 48,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._seg_w = seg_width
        self._seg_h = seg_height
        self._n = len(labels)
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
        for i, btn in enumerate(self._btns):
            active = i == self._index
            color = TEXT if active else MUTED
            weight = 600 if active else 400
            btn.setStyleSheet(
                "QPushButton { background: transparent; border: none;"
                f" font-size: 15px; font-weight: {weight}; color: {color}; }}"
                "QPushButton:hover { color: #111827; }"
            )

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h, w = self.height(), self.width()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#EAECF1"))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        x = self._pos * self._seg_w
        p.setBrush(QColor(CARD))
        p.drawRoundedRect(QRectF(x + 3, 3, self._seg_w - 6, h - 6), (h - 6) / 2, (h - 6) / 2)


class Card(QFrame):
    """白底圆角卡片：标题 + 内容区。"""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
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


def repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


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
            "ok": ("#EAF8EF", OK),
            "warn": ("#FFF4E5", WARN),
            "error": ("#FFEDEC", DANGER),
        }
        bg, fg = palette.get(kind, palette["ok"])
        self.setStyleSheet(
            f"QFrame#Toast {{ background: {bg}; border: 1px solid {BORDER}; border-radius: 12px; }}"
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


class UpdateDialog(QDialog):
    """发现新版本：说明更新内容，一键下载并安装，可跳过该版本。"""

    def __init__(self, parent: QWidget | None, info: dict, cfg: Config):
        super().__init__(parent)
        self.info = info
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

        title = QLabel(f"发现新版本  v{info.get('version') or ''}")
        title.setStyleSheet(f"color: {TEXT}; font-size: 19px; font-weight: 700;")

        size_text = updater_size(info.get("asset_size") or 0)
        subtitle = QLabel(f"当前 v{APP_VERSION}   ·   安装包 {size_text}")
        subtitle.setObjectName("Muted")

        lay.addWidget(title)
        lay.addWidget(subtitle)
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
        self.btn_later = QPushButton("稍后")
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
        self._remember_skip()
        self.reject()

    def closeEvent(self, event) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._cancel.set()
        else:
            self._remember_skip()
        super().closeEvent(event)

    def _update(self) -> None:
        if not self.info.get("asset_url"):
            page = self.info.get("page") or self.info.get("zip_url") or ""
            if page:
                webbrowser.open(page)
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
        self._update_dialog: UpdateDialog | None = None
        self._capture_hide_ok = False
        self._selector: AreaSelector | None = None
        self._need_disclaimer = (
            False if skip_disclaimer
            else not bool(self.cfg.get("disclaimer_accepted", False))
        )

        self.setWindowTitle(APP_TITLE)
        self.resize(DEFAULT_W, DEFAULT_H)
        self.setMinimumSize(1080, 740)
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
        })

        self._build_ui()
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

    def _center(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        g = screen.availableGeometry()
        self.move(g.x() + (g.width() - DEFAULT_W) // 2, g.y() + (g.height() - DEFAULT_H) // 2)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(32, 20, 32, 18)
        lay.setSpacing(12)

        lay.addLayout(self._build_header())
        self.tabs = SegmentedTabs(["识别", "关于", "更多设置"])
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

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)

        logo = QLabel(APP_TITLE)
        logo.setStyleSheet(f'color: {TEXT}; font-family: "{FONT_EN}"; font-size: 30px; font-weight: 700;')
        row.addWidget(logo)

        ver = QPushButton(f"v{APP_VERSION}")
        ver.setObjectName("Link")
        ver.setCursor(Qt.CursorShape.PointingHandCursor)
        ver.setStyleSheet(
            f"QPushButton#Link {{ background: transparent; border: none; color: {FAINT};"
            f" font-size: 13px; padding: 0 2px; }}"
            f"QPushButton#Link:hover {{ color: {ACCENT}; }}"
        )
        ver.clicked.connect(lambda: self.tabs.set_index(2))
        row.addWidget(ver, 0, Qt.AlignmentFlag.AlignBottom)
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
            t.move(max(16, self.width() - t.width() - 26), 112)
            t.show()
            t.raise_()
            self._toast = t
        except Exception:
            pass

    # ---------------------------------------------------------------- 识别页
    def _build_main_page(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(14)
        left.addWidget(self._build_area_card())
        left.addWidget(self._build_pace_card(), 1)

        right = QVBoxLayout()
        right.setSpacing(14)
        right.addWidget(self._build_result_card())
        right.addWidget(self._build_history_card(), 1)

        lay.addLayout(left, 0)
        lay.addLayout(right, 1)
        page.setMinimumWidth(0)
        return page

    def _build_area_card(self) -> QWidget:
        card = Card("监控区域")
        card.setFixedWidth(356)

        self.preview_label = QLabel("尚未框选")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setFixedHeight(82)
        self.preview_label.setStyleSheet(
            f"background: {SOFT_BG}; border-radius: 12px; color: {FAINT}; font-size: 12px;"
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
        b1.clicked.connect(self.select_area)
        b2 = QPushButton("手动输入")
        b2.setObjectName("Ghost")
        b2.setCursor(Qt.CursorShape.PointingHandCursor)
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

        more = QPushButton("更多设置")
        more.setObjectName("Ghost")
        more.setCursor(Qt.CursorShape.PointingHandCursor)
        more.clicked.connect(lambda: self.tabs.set_index(2))
        card.body.addWidget(more)
        card.body.addStretch(1)
        return card

    def _code_style(self, hit: bool = False) -> str:
        color = OK if hit else "#C3C8D0"
        bg = OK_SOFT if hit else SOFT_BG
        return (
            f"background: {bg}; border-radius: 16px; color: {color};"
            ' font-family: "Consolas"; font-size: 52px; font-weight: 700;'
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
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self.ctrl.copy_last)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        self.scan_label = QLabel("扫描 0 次 · 单轮 0 ms")
        self.scan_label.setStyleSheet(
            f'color: {FAINT}; font-family: "Consolas"; font-size: 11px;'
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
        clear.clicked.connect(self.ctrl.clear_history)
        head.addWidget(clear)
        card.body.addLayout(head)

        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        self.history_scroll.setStyleSheet(
            f"QScrollArea {{ background: {SOFT_BG}; border-radius: 12px; }}"
        )
        holder = QWidget()
        holder.setStyleSheet(f"background: {SOFT_BG}; border-radius: 12px;")
        self.history_layout = QVBoxLayout(holder)
        self.history_layout.setContentsMargins(10, 10, 10, 10)
        self.history_layout.setSpacing(8)
        self.history_empty = QLabel("暂无记录")
        self.history_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.history_empty.setStyleSheet(f"color: {FAINT}; font-size: 12px; padding: 40px;")
        self.history_layout.addWidget(self.history_empty)
        self.history_layout.addStretch(1)
        self.history_scroll.setWidget(holder)
        self.history_scroll.setMinimumHeight(160)
        card.body.addWidget(self.history_scroll, 1)
        return card

    # ---------------------------------------------------------------- 关于页
    def _build_about_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(8)

        title = QLabel(f"{APP_TITLE}  v{APP_VERSION}")
        title.setStyleSheet(f'font-family: "{FONT_EN}"; font-size: 22px; font-weight: 700; color: {TEXT};')
        lay.addWidget(title)

        sub = QLabel("屏幕房间码识别 · Windows 10 / 11 · 开源免费 · MIT License")
        sub.setObjectName("Muted")
        lay.addWidget(sub)

        author = QLabel("作者：Escanorrepo    github.com/Escanorrepo/VALORANT-RoomLens-contributors")
        author.setObjectName("Muted")
        lay.addWidget(author)

        warning = QLabel("本项目完全免费开源，禁止盗卖、转售或付费代下载牟利。")
        warning.setWordWrap(True)
        warning.setStyleSheet(f"color: {DANGER}; font-size: 13px; font-weight: 600;")
        lay.addWidget(warning)

        card = Card("使用前须知 · 免责声明")
        box = QTextBrowser()
        try:
            from .disclaimer import DISCLAIMER_TEXT
            box.setPlainText(DISCLAIMER_TEXT)
        except Exception:
            box.setPlainText("免责声明文本不可用")
        card.body.addWidget(box, 1)
        lay.addWidget(card, 1)

        row = QHBoxLayout()
        gh = QPushButton("打开 GitHub 仓库")
        gh.setObjectName("Ghost")
        gh.setCursor(Qt.CursorShape.PointingHandCursor)
        gh.clicked.connect(lambda: webbrowser.open(f"https://github.com/{DEFAULT_REPO}"))
        row.addWidget(gh)
        row.addStretch(1)
        diag = QPushButton("复制诊断信息")
        diag.setObjectName("Ghost")
        diag.setCursor(Qt.CursorShape.PointingHandCursor)
        diag.clicked.connect(self._copy_diag)
        row.addWidget(diag)
        lay.addLayout(row)
        return page

    # ---------------------------------------------------------------- 设置页
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        col = QVBoxLayout(holder)
        col.setContentsMargins(2, 2, 2, 2)
        col.setSpacing(14)

        col.addWidget(self._settings_engine())
        col.addWidget(self._settings_hotkey())
        col.addWidget(self._settings_behavior())
        col.addWidget(self._settings_advanced())
        col.addWidget(self._settings_update())
        col.addWidget(self._settings_debug())
        col.addStretch(1)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)

        # 底部操作栏：白底 + 上边框，和可滚动内容明确分开
        bar = QFrame()
        bar.setObjectName("SaveBar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bar.setStyleSheet(
            f"QFrame#SaveBar {{ background: {CARD}; border: none;"
            f" border-top: 1px solid {BORDER}; border-bottom-left-radius: 14px;"
            " border-bottom-right-radius: 14px; }}"
        )
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(16, 10, 16, 10)
        tip = QLabel("改完记得保存，识别中的参数会立即按新值重启。")
        tip.setObjectName("Faint")
        bar_lay.addWidget(tip)
        bar_lay.addStretch(1)
        save = QPushButton("保存设置")
        save.setObjectName("Primary")
        save.setFixedSize(150, 40)
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.clicked.connect(self._save_settings)
        bar_lay.addWidget(save)
        outer.addWidget(bar)
        return page

    def _settings_engine(self) -> QWidget:
        card = Card("识别引擎")
        row = QHBoxLayout()
        t = QLabel("OCR 引擎")
        row.addWidget(t)
        row.addStretch(1)
        self.engine_box = QComboBox()
        self.engine_box.addItem("系统 OCR（最快）", "winocr")
        self.engine_box.addItem("Tesseract（兼容）", "tesseract")
        self.engine_box.addItem("RapidOCR（高精度）", "rapidocr")
        idx = self.engine_box.findData(self.cfg.get("engine"))
        self.engine_box.setCurrentIndex(max(0, idx))
        self.engine_box.setFixedWidth(210)
        self.engine_box.currentIndexChanged.connect(self._refresh_engine_hint)
        row.addWidget(self.engine_box)
        card.body.addLayout(row)

        self.engine_note = QLabel("")
        self.engine_note.setObjectName("Muted")
        self.engine_note.setWordWrap(True)
        card.body.addWidget(self.engine_note)

        card.body.addWidget(self._switch_row(
            "自动复核", "确认后再多扫几帧，发现更准确的码会自动更正", "verify_enabled"))
        card.body.addWidget(self._switch_row(
            "模糊模式", "画面糊、字体发虚时放宽匹配；清晰画面不要开", "fuzzy_mode"))
        card.body.addWidget(self._spin_row("连续确认帧数", "连续几帧一致才算数，1 最快", "confirm_frames", 1, 5))
        return card

    def _settings_hotkey(self) -> QWidget:
        card = Card("快捷键")
        card.body.addWidget(self._switch_row(
            "启用全局热键", "在任何窗口都生效（游戏无边框全屏也有效）", "hotkey_toggle"))
        self.hk_toggle_edit = QKeySequenceEdit(QKeySequence(self.hk_toggle))
        self.hk_area_edit = QKeySequenceEdit(QKeySequence(self.hk_area))
        for edit in (self.hk_toggle_edit, self.hk_area_edit):
            edit.setFixedWidth(160)
            edit.setStyleSheet(
                f"QKeySequenceEdit {{ background: {CARD}; border: 1px solid {BORDER};"
                " border-radius: 10px; padding: 4px 8px; }}"
            )
        card.body.addWidget(self._labeled_row("开始 / 停止", self.hk_toggle_edit))
        card.body.addWidget(self._labeled_row("框选区域", self.hk_area_edit))
        tip = QLabel("只支持 F1–F12，两个键不能重复。改完点保存生效。")
        tip.setObjectName("Faint")
        card.body.addWidget(tip)
        return card

    def _settings_behavior(self) -> QWidget:
        card = Card("使用行为")
        card.body.addWidget(self._switch_row("识别后自动复制", "把房间码直接放进剪贴板，进游戏 Ctrl+V", "auto_copy"))
        card.body.addWidget(self._switch_row("识别成功提示音", "听到一声提示就知道抓到了", "play_sound"))
        card.body.addWidget(self._switch_row(
            "对截图 / 录屏隐藏本窗口", "防止软件窗口压住监控区域时自己识别自己", "hide_from_capture"))
        card.body.addWidget(self._switch_row("启动时检查更新", "有新版本在顶栏显示提示", "check_update"))
        card.body.addWidget(self._spin_row(
            "命中后自动停止（秒）", "0 表示不停止，抓到码就停，适合只上车一次的场景", "auto_stop_after", 0, 120))
        return card

    def _settings_advanced(self) -> QWidget:
        card = Card("高级")
        card.body.addWidget(self._switch_row("多尺度预处理", "放大 + 锐化再识别，提升小字命中率", "preprocess"))
        card.body.addWidget(self._spin_row("扫描间隔（毫秒）", "越小越快，也越吃 CPU", "interval_ms", 50, 1000, step=10))
        card.body.addWidget(self._spin_row("历史保留条数", "超过后自动丢掉最旧的", "history_limit", 10, 200, step=10))

        row = QHBoxLayout()
        t = QLabel("Tesseract 路径")
        row.addWidget(t)
        row.addStretch(1)
        self.tess_edit = QLineEdit(str(self.cfg.get("tesseract_path") or ""))
        self.tess_edit.setFixedWidth(260)
        row.addWidget(self.tess_edit)
        browse = QPushButton("浏览")
        browse.setObjectName("Ghost")
        browse.setCursor(Qt.CursorShape.PointingHandCursor)
        browse.clicked.connect(self._browse_tesseract)
        row.addWidget(browse)
        card.body.addLayout(row)
        return card

    def _settings_update(self) -> QWidget:
        card = Card("软件更新")
        row = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(2)
        cur = QLabel(f"当前版本  v{APP_VERSION}")
        cur.setStyleSheet(f"color: {TEXT}; font-size: 13px;")
        self.ver_latest = QLabel("最新版本：尚未检查")
        self.ver_latest.setObjectName("Faint")
        left.addWidget(cur)
        left.addWidget(self.ver_latest)
        row.addLayout(left, 1)
        self.btn_check = QPushButton("检查更新")
        self.btn_check.setObjectName("Ghost")
        self.btn_check.setFixedSize(110, 36)
        self.btn_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_check.clicked.connect(self._manual_check)
        row.addWidget(self.btn_check)
        card.body.addLayout(row)
        note = QLabel("只在启动时自动检查一次，发现新版本才提示；平时不联网、不占带宽。")
        note.setObjectName("Faint")
        note.setWordWrap(True)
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
        diag.clicked.connect(self._copy_diag)
        row.addWidget(diag)
        folder = QPushButton("打开配置目录")
        folder.setObjectName("Ghost")
        folder.setCursor(Qt.CursorShape.PointingHandCursor)
        folder.clicked.connect(self._open_data_dir)
        row.addWidget(folder)
        row.addStretch(1)
        card.body.addLayout(row)
        return card

    def _switch_row(self, title: str, desc: str, key: str) -> QWidget:
        row = QFrame()
        row.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet(f"color: {TEXT}; font-size: 13px;")
        left.addWidget(t)
        d = QLabel(desc)
        d.setObjectName("Faint")
        d.setWordWrap(True)
        left.addWidget(d)
        lay.addLayout(left, 1)
        sw = Switch(bool(self.cfg.get(key)))
        sw.setObjectName(f"sw_{key}")
        lay.addWidget(sw)
        return row

    def _switch_by_key(self, key: str) -> Switch | None:
        for sw in self.findChildren(Switch, f"sw_{key}"):
            return sw
        return None

    def _spin_row(self, title: str, desc: str, key: str, lo: int, hi: int,
                  step: int = 1) -> QWidget:
        row = QFrame()
        row.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 4, 0, 4)
        left = QVBoxLayout()
        left.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet(f"color: {TEXT}; font-size: 13px;")
        left.addWidget(t)
        d = QLabel(desc)
        d.setObjectName("Faint")
        left.addWidget(d)
        lay.addLayout(left, 1)
        spin = QSpinBox()
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.setValue(int(self.cfg.get(key) or lo))
        spin.setFixedWidth(120)
        spin.setFixedHeight(36)
        spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        spin.setObjectName(f"spin_{key}")
        lay.addWidget(spin)
        return row

    def _spin_by_key(self, key: str) -> QSpinBox | None:
        for sp in self.findChildren(QSpinBox, f"spin_{key}"):
            return sp
        return None

    def _labeled_row(self, title: str, widget: QWidget) -> QWidget:
        row = QFrame()
        row.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 4, 0, 4)
        t = QLabel(title)
        t.setStyleSheet(f"color: {TEXT}; font-size: 13px;")
        lay.addWidget(t, 1)
        lay.addWidget(widget)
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
            self.result_hint.setText("正在扫描监控区域…")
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
        row.setStyleSheet(
            "QFrame { background: #FFFFFF; border: 1px solid #EEF1F5; border-radius: 10px; }"
            "QFrame:hover { background: #F7FAFF; border-color: #D8E6FF; }"
        )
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
        try:
            w, h = img.size
            scale = min(300 / max(1, w), 82 / max(1, h), 4)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            resized = img.convert("RGB").resize((nw, nh), Image.Resampling.BILINEAR)
            data = resized.tobytes("raw", "RGB")
            qimg = QImage(data, nw, nh, nw * 3, QImage.Format.Format_RGB888).copy()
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
        if not manual and skip == str(info.get("tag") or ""):
            return

        self.update_hint.setText(f"↑ 新版本 {latest}")
        self.update_hint.show()
        self._show_update(info)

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
        dialog = UpdateDialog(self, info, self.cfg)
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
        if obj is self.code_label and event.type() == QEvent.Type.MouseButtonDblClick:
            self.ctrl.copy_last()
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
        for key in ("verify_enabled", "fuzzy_mode", "auto_copy", "play_sound",
                    "hide_from_capture", "check_update", "preprocess", "hotkey_toggle"):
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
