# -*- coding: utf-8 -*-
"""OCR 引擎抽象层。

引擎一 Tesseract（默认）：外部 exe，单次约 100~150ms，适合高频轮询。
引擎二 RapidOCR  ：PP-OCRv4 ONNX 模型，纯 Python，精度更高，单次约 1s，适合慢速高精度。
引擎三 系统 OCR   ：Windows 自带 OCR（可选，未安装依赖时自动跳过）。

本模块只做"图片 -> 文本"，不做任何业务判断。
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image, ImageOps, ImageStat

from .config import app_dir, data_dir, temp_dir

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# 房间码字符集，缩小搜索空间可显著提升精度
WHITELIST = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def _tesseract_candidates() -> list[Path]:
    """按优先级列出可能的 tesseract.exe 路径（兼容源码运行与 PyInstaller 打包）。"""
    here = app_dir()
    # PyInstaller onedir 会把 --add-data 的内容放到 _internal（sys._MEIPASS）
    bundled = Path(getattr(sys, "_MEIPASS", here))
    out: list[Path] = []
    for base in (bundled, here, here.parent):
        out += [
            base / "tools" / "Tesseract-OCR" / "tesseract.exe",
            base / "Tesseract-OCR" / "tesseract.exe",
            base / "_internal" / "Tesseract-OCR" / "tesseract.exe",
        ]
    # 首次从 tools/Tesseract-OCR.zip 解压后的缓存位置（仅当程序目录里没有自带时才会命中）
    out.append(data_dir() / "engine" / "Tesseract-OCR" / "tesseract.exe")
    out += [
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]
    which = None
    try:
        import shutil

        which = shutil.which("tesseract")
    except Exception:
        pass
    if which:
        out.append(Path(which))
    return out


def extract_bundled_tesseract() -> Path | None:
    """仓库/发布包里带的是 tools/Tesseract-OCR.zip，首次调用时解压到用户缓存目录。

    只在找不到现成引擎、且压缩包存在时执行一次；解压后直接命中缓存，后续零开销。
    用锁保护：后台预热线程正在解压时，识别线程不要跟着再解一遍。
    """
    target_dir = data_dir() / "engine" / "Tesseract-OCR"
    exe = target_dir / "tesseract.exe"
    if exe.is_file():
        return exe

    if not _EXTRACT_LOCK.acquire(blocking=False):
        # 另一个线程正在解压，等它完成即可，这里不阻塞识别线程
        return None
    try:
        if exe.is_file():
            return exe
        here = app_dir()
        bundled = Path(getattr(sys, "_MEIPASS", here))
        for base in (bundled, here):
            archive = base / "tools" / "Tesseract-OCR.zip"
            if not archive.is_file():
                continue
            try:
                import zipfile

                root = data_dir() / "engine"
                root.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(archive) as zf:
                    zf.extractall(root)
            except Exception:
                return None
            if exe.is_file():
                return exe
            for p in root.rglob("tesseract.exe"):
                return p
        return None
    finally:
        _EXTRACT_LOCK.release()


_EXTRACT_LOCK = threading.Lock()
_PREWARM_STARTED = False


def prewarm_tesseract() -> bool:
    """启动时后台把自带的 Tesseract 解压好。

    之前是在第一次识别时同步解压，30MB 压缩包在地速磁盘上要 1~3 秒，
    用户看到的现象就是"第一次按识别卡住"。放到后台线程后首枪也是快的。
    返回是否真的启动了预热（已有现成引擎、没有压缩包时返回 False）。
    """
    global _PREWARM_STARTED
    if _PREWARM_STARTED:
        return False
    _PREWARM_STARTED = True

    target = data_dir() / "engine" / "Tesseract-OCR" / "tesseract.exe"
    if target.is_file():
        return False
    archive = Path(getattr(sys, "_MEIPASS", app_dir())) / "tools" / "Tesseract-OCR.zip"
    if not archive.is_file():
        archive = app_dir() / "tools" / "Tesseract-OCR.zip"
    if not archive.is_file():
        return False

    threading.Thread(
        target=extract_bundled_tesseract, daemon=True, name="TessPrewarm"
    ).start()
    return True


_FIND_CACHE: dict[str, tuple[float, Path | None]] = {}
_FIND_CACHE_TTL = 30.0


def find_tesseract(user_path: str = "") -> Path | None:
    """查找 tesseract.exe，结果缓存 30 秒。

    启动时 UI 会对三个引擎各查一遍，每次都重新扫路径 + shutil.which
    纯属浪费；30 秒 TTL 也保证用户临时装好引擎后不用重启就能用。
    """
    key = user_path or ""
    now = time.time()
    cached = _FIND_CACHE.get(key)
    if cached and now - cached[0] < _FIND_CACHE_TTL:
        path = cached[1]
        if path is None or path.is_file():
            return path

    result: Path | None = None
    user = Path(user_path) if user_path else None
    if user and user.is_file():
        result = user
    if result is None:
        for p in _tesseract_candidates():
            try:
                if p and p.is_file():
                    result = p
                    break
            except Exception:
                continue
    if result is None:
        # 都找不到时才解压仓库自带的压缩包
        result = extract_bundled_tesseract()
    _FIND_CACHE[key] = (now, result)
    return result


def preprocess_variants(img: Image.Image, scale: int, multi: bool = True) -> list[Image.Image]:
    """生成若干张预处理图：原图放大、反色放大、二值化放大。

    屏幕上的房间码可能是浅底深字，也可能是深底浅字，多套变体可显著降低漏识别。
    """
    variants: list[Image.Image] = []

    scale = max(1, int(scale))
    w, h = img.size
    big = img.convert("RGB").resize((w * scale, h * scale), Image.LANCZOS)
    gray = big.convert("L")
    variants.append(gray)

    if not multi:
        return variants

    # 上层只用前两张变体，这里最多就产出两张：暗底优先反色，亮底才做二值化。
    # 之前无条件追加二值化图会造成 1/3 的预处理白算。
    try:
        mean = ImageStat.Stat(img.convert("L")).mean[0]
    except Exception:
        mean = 255
    if mean < 140:
        variants.append(ImageOps.invert(gray))
    else:
        enhanced = ImageOps.autocontrast(gray, cutoff=2)
        variants.append(enhanced.point(lambda p: 255 if p > 150 else 0))
    return variants


class OcrEngine:
    name = "base"

    def recognize(self, img: Image.Image) -> str:
        raise NotImplementedError


_WINOCR_PROBE: dict[str, bool] = {}
_WINOCR_PROBE_LOCK = threading.Lock()


def _probe_winocr() -> bool:
    """在与 Tk 主线程隔离的线程里探测系统 OCR，避免 COM 套间冲突导致崩溃。"""
    with _WINOCR_PROBE_LOCK:
        if "ok" in _WINOCR_PROBE:
            return _WINOCR_PROBE["ok"]

        out: list[bool] = []

        def _run() -> None:
            try:
                from winrt.windows.media.ocr import OcrEngine

                out.append(OcrEngine.try_create_from_user_profile_languages() is not None)
            except Exception:
                out.append(False)

        t = threading.Thread(target=_run, daemon=True, name="WinOcrProbe")
        t.start()
        t.join(3.0)
        ok = bool(out and out[0])
        _WINOCR_PROBE["ok"] = ok
        return ok


class WindowsOcrEngine(OcrEngine):
    """Windows 系统自带 OCR（进程内调用，单次约 13ms，无需外部程序）。

    关键优化（实测）：
    - 缓存 OcrEngine 实例：每次重新创建要重新加载语言数据，单次多花约 55ms；
    - 用 BMP 而非 PNG 送入内存流：省掉 PNG 压缩与解码；
    - 等比缩放用 BILINEAR，大区域按面积自动不放大。
    系统 OCR 对小于约 24px 的文字会漏检，因此小区域默认放大 3 倍。
    """

    name = "winocr"

    def __init__(self, scale: int = 3):
        self.scale = max(1, int(scale))
        self._ok: bool | None = None
        self._lock = threading.Lock()
        self._engine = None
        # 事件循环按线程隔离：Windows OCR 的 async 调用必须在创建 loop 的
        # 线程里跑，thread-local 能防止预热线程与识别线程互相踩
        self._tls = threading.local()
        self._empty_streak = 0

    @property
    def ready(self) -> bool:
        if self._ok is None:
            self._ok = _probe_winocr()
        return bool(self._ok)

    def _get_engine(self):
        if self._engine is None:
            from winrt.windows.media.ocr import OcrEngine

            # 优先英文模型：房间码是纯 ASCII 字母数字，英文 OCR 模型对
            # 这类混合串的切分比中文模型干净，误连字更少。
            # 系统没装 en-US 语言包时回退到用户配置语言。
            try:
                from winrt.windows.globalization import Language

                eng = OcrEngine.try_create_from_language(Language("en-US"))
                if eng is not None:
                    self._engine = eng
                    return self._engine
            except Exception:
                pass
            self._engine = OcrEngine.try_create_from_user_profile_languages()
        return self._engine

    def _scale_for(self, img: Image.Image) -> int:
        """按面积自适应：放大后总像素不超过约 50 万，大区域自动降档以保速度。"""
        w, h = img.size
        s = self.scale
        while s > 1 and (w * s) * (h * s) > 500_000:
            s -= 1
        return max(1, s)

    def recognize(self, img: Image.Image) -> str:
        return self.recognize_scale(img, self._scale_for(img))

    def recognize_scale(self, img: Image.Image, scale: int, sharpen: bool = False) -> str:
        """按指定放大倍数识别一次；sharpen=True 时先锐化（可救回部分粘连字体）。"""
        if not self.ready:
            return ""
        try:
            import asyncio
            import io

            from winrt.windows.graphics.imaging import BitmapDecoder
            from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

            im = img.convert("RGB")
            s = max(1, int(scale))
            if s > 1:
                w, h = im.size
                im = im.resize((w * s, h * s), Image.Resampling.BILINEAR)
            if sharpen:
                from PIL import ImageFilter

                im = im.filter(ImageFilter.SHARPEN)

            buf = io.BytesIO()
            im.save(buf, "BMP")
            data = buf.getvalue()

            async def _run(raw: bytes, eng) -> str:
                stream = InMemoryRandomAccessStream()
                writer = DataWriter(stream)
                writer.write_bytes(raw)
                await writer.store_async()
                writer.detach_stream()
                stream.seek(0)
                decoder = await BitmapDecoder.create_async(stream)
                bitmap = await decoder.get_software_bitmap_async()
                result = await eng.recognize_async(bitmap)
                return result.text or ""

            with self._lock:
                eng = self._get_engine()
                if eng is None:
                    return ""
                # 用常驻事件循环，避免 asyncio.run() 每轮新建/销毁 loop；
                # loop 按线程隔离，跨线程调用也不会冲突
                loop = getattr(self._tls, "loop", None)
                if loop is None:
                    loop = asyncio.new_event_loop()
                    self._tls.loop = loop
                text = loop.run_until_complete(_run(data, eng)).strip()
                # 连续太多轮空结果，可能是引擎实例失效，下一轮重建
                if text:
                    self._empty_streak = 0
                else:
                    self._empty_streak += 1
                    if self._empty_streak > 40:
                        self._engine = None
                        self._empty_streak = 0
                return text
        except Exception:
            with self._lock:
                self._engine = None
            return ""


class TesseractEngine(OcrEngine):
    name = "tesseract"

    def __init__(self, exe_path: str = "", multi: bool = True, scale: int = 3):
        self.exe = find_tesseract(exe_path)
        self.multi = multi
        self.scale = scale
        self._tmpdir = str(temp_dir())
        self._lock = threading.Lock()

    @property
    def ready(self) -> bool:
        return self.exe is not None

    def recognize(self, img: Image.Image) -> str:
        if not self.exe:
            return ""
        texts: list[str] = []
        variants = preprocess_variants(img, self.scale, self.multi)
        with self._lock:
            for idx, variant in enumerate(variants):
                if idx >= 2:  # 最多两张变体，保证速度
                    break
                try:
                    text = self._run_once(variant)
                    if text.strip():
                        texts.append(text)
                except Exception:
                    continue
        return "\n".join(texts)

    def _tess_args(self) -> list[str]:
        """tesseract 通用参数（语言、白名单、单行识别）。"""
        args: list[str] = ["-l", "eng"]
        tessdata = Path(self.exe).parent / "tessdata"
        if tessdata.is_dir():
            args += ["--tessdata-dir", str(tessdata)]
        args += ["--psm", "7", "-c", f"tessedit_char_whitelist={WHITELIST}"]
        return args

    def _run_once(self, img: Image.Image) -> str:
        """调用 tesseract 识别一张图。

        优先走 stdin/stdout 管道：省掉落盘与清理临时文件，单次快 10~20ms。
        个别精简版/老版本 tesseract 不支持 stdin 输入，失败时回退到临时文件。
        """
        buf = io.BytesIO()
        img.save(buf, "PNG")
        data = buf.getvalue()
        cmd = [str(self.exe), "stdin", "stdout"] + self._tess_args()
        try:
            proc = subprocess.run(
                cmd, input=data, capture_output=True, timeout=4,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode == 0:
                return proc.stdout.decode("utf-8", "ignore").strip()
        except Exception:
            pass

        # 回退：临时文件写法（psm 7 失败时换 psm 6 再试一次）
        fd, img_path = tempfile.mkstemp(suffix=".png", dir=self._tmpdir)
        os.close(fd)
        out_base = img_path[:-4]
        out_txt = out_base + ".txt"
        try:
            with open(img_path, "wb") as f:
                f.write(data)
            for psm in ("7", "6"):
                fallback = [str(self.exe), img_path, out_base] + self._tess_args()
                fallback[fallback.index("--psm") + 1] = psm
                try:
                    subprocess.run(
                        fallback, capture_output=True, timeout=4,
                        creationflags=CREATE_NO_WINDOW,
                    )
                except Exception:
                    continue
                if os.path.exists(out_txt):
                    with open(out_txt, "rb") as f:
                        text = f.read().decode("utf-8", "ignore").strip()
                    try:
                        os.remove(out_txt)
                    except Exception:
                        pass
                    if text:
                        return text
            return ""
        finally:
            for p in (img_path, out_txt):
                try:
                    if os.path.exists(p):
                        os.remove(p)
                except Exception:
                    pass


class RapidOcrEngine(OcrEngine):
    name = "rapidocr"

    def __init__(self):
        self._engine = None
        self._lock = threading.Lock()
        self._error = ""

    @property
    def ready(self) -> bool:
        from . import rapidocr_support as rapid

        if rapid.available():
            return True
        self._error = "未安装 RapidOCR 组件"
        return False

    def recognize(self, img: Image.Image) -> str:
        from . import rapidocr_support as rapid

        rapid.activate()
        try:
            from rapidocr_onnxruntime import RapidOCR
        except Exception:
            return ""
        with self._lock:
            if self._engine is None:
                try:
                    self._engine = RapidOCR()
                except Exception:
                    return ""
            try:
                import numpy as np

                arr = np.array(img.convert("RGB"))
                # 只做识别，跳过检测/方向分类，速度提升数倍
                try:
                    result, _ = self._engine(arr, use_det=False, use_cls=False, use_rec=True)
                except TypeError:
                    result, _ = self._engine(arr)
                if not result:
                    return ""
                parts = []
                for item in result:
                    if not isinstance(item, (list, tuple)) or len(item) < 2:
                        continue
                    # 新版返回 [文本, 置信度]，旧版返回 [框, 文本, 置信度]
                    if len(item) >= 3:
                        parts.append(str(item[1]))
                    elif isinstance(item[1], (int, float)):
                        parts.append(str(item[0]))
                    else:
                        parts.append(str(item[1]))
                return "\n".join(parts)
            except Exception:
                return ""


_ENGINES: dict[str, OcrEngine] = {}
_ENGINE_LOCK = threading.Lock()


def get_engine(name: str, tesseract_path: str = "", multi: bool = True, scale: int = 3) -> OcrEngine | None:
    """按名称返回可用引擎；不可用时返回 None（由界面提示）。"""
    cache_key = f"{name}:{tesseract_path}:{multi}:{scale}"
    with _ENGINE_LOCK:
        if cache_key in _ENGINES:
            return _ENGINES[cache_key]
        if name == "winocr":
            eng: OcrEngine = WindowsOcrEngine(scale=scale)
            ok = eng.ready
        elif name == "rapidocr":
            eng = RapidOcrEngine()
            ok = eng.ready
        else:
            eng = TesseractEngine(tesseract_path, multi=multi, scale=scale)
            ok = eng.ready
        if not ok:
            return None
        _ENGINES[cache_key] = eng
        return eng


def engine_status(name: str, tesseract_path: str = "") -> tuple[bool, str]:
    """给界面用的可用性检查。"""
    if name == "winocr":
        if _probe_winocr():
            return True, "系统 OCR 就绪（约 0.015 秒/轮，最快）"
        return False, "系统 OCR 不可用，可改用 Tesseract 引擎"
    if name == "rapidocr":
        from . import rapidocr_support as rapid

        if rapid.available():
            return True, "RapidOCR 就绪（高精度）"
        return False, "未安装 RapidOCR 组件，可在设置里一键下载"
    p = find_tesseract(tesseract_path)
    if p:
        return True, "Tesseract 就绪（约 0.25 秒/次）"
    return False, "未找到 tesseract.exe，请在设置里指定路径"
