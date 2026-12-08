# -*- coding: utf-8 -*-
"""RoomLens - 程序入口。"""
from __future__ import annotations

import ctypes
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def enable_dpi_awareness() -> None:
    """让 Tk 与截图坐标都使用物理像素，避免高 DPI 下选区错位。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def install_excepthook() -> None:
    """把未捕获异常写入日志，避免打包后静默崩溃。"""
    try:
        from roomcode.config import data_dir

        log_path = data_dir() / "app.log"
    except Exception:  # pragma: no cover
        log_path = None

    def hook(exc_type, exc_value, exc_tb):
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            if log_path:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(text + "\n")
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(0, text[-1500:], "程序出错", 0x10)
        except Exception:
            pass

    sys.excepthook = hook


def apply_config_env() -> "object":
    """读取配置并应用临时目录覆盖，返回配置对象（供界面复用）。"""
    try:
        from roomcode.config import Config

        cfg = Config()
        t = str(cfg.get("temp_dir") or "").strip()
        if t:
            os.environ["ROOMLENS_TEMP"] = t
        return cfg
    except Exception:
        return None


def run_probe() -> int:
    """无界面自检：把各引擎可用性写入 probe.txt，方便排障。"""
    apply_config_env()
    lines = []
    try:
        from roomcode.config import data_dir, temp_dir
        from roomcode.ocr_engine import WindowsOcrEngine, engine_status, find_tesseract

        ok, desc = engine_status("winocr", "")
        lines.append(f"winocr: {ok} | {desc}")
        try:
            lines.append(f"winocr_instance_ready: {WindowsOcrEngine(3).ready}")
        except Exception as e:
            lines.append(f"winocr_instance_error: {e}")
        ok2, desc2 = engine_status("tesseract", "")
        lines.append(f"tesseract: {ok2} | {desc2}")
        lines.append(f"tesseract_exe: {find_tesseract('')}")
        lines.append(f"temp_dir: {temp_dir()}")
        target = data_dir() / "probe.txt"
    except Exception as e:  # pragma: no cover
        lines.append(f"probe_error: {e}")
        try:
            from pathlib import Path

            target = Path(os.environ.get("APPDATA", ".")) / "RoomCodeReader" / "probe.txt"
        except Exception:
            return 1
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(lines), encoding="utf-8")
    except Exception:
        return 1
    return 0


def main() -> int:
    if "--probe" in sys.argv:
        return run_probe()

    enable_dpi_awareness()
    install_excepthook()

    try:
        from roomcode.ui import MainWindow
    except Exception:
        traceback.print_exc()
        try:
            ctypes.windll.user32.MessageBoxW(0, "缺少运行组件，请确认已安装 requirements.txt 中的依赖。", "启动失败", 0x10)
        except Exception:
            pass
        return 1

    cfg = apply_config_env()
    window = MainWindow(cfg)
    if "--selftest" in sys.argv:
        window.root.after(1500, window.root.destroy)
        window.root.after(300, lambda: print("SELFTEST OK"))
    window.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

