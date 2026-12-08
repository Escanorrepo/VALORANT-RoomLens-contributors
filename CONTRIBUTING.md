# 贡献指南

欢迎提 Issue。改动代码之前建议先开一个 Issue 说明要解决什么，避免做完发现方向不对。

## 报告问题

用仓库里的两个模板填：

- **Bug 报告**：识别不出来、识别错字、界面异常、打包后跑不起来
- **功能建议**：想加、想改、想去掉的功能

识别类问题请务必带上：Windows 版本、监控区域尺寸、当前引擎、期望结果、实际结果、监控区域原图。缺了这些基本没法定位，只能来回追问。

## 本地开发

```powershell
git clone https://github.com/Escanorrepo/VALORANT-RoomLens-contributors.git
cd VALORANT-RoomLens-contributors
python -m pip install -r requirements.txt
python app.py
```

要求 Python 3.10+，Windows 10 1809+ 或 Windows 11。系统 OCR 依赖 Windows 自带语言包，中文系统默认已包含。

## 代码结构

| 文件 | 职责 |
|---|---|
| `app.py` | 入口：DPI 适配、异常日志、`--probe` 自检 |
| `roomcode/config.py` | 配置读写、目录约定 |
| `roomcode/capture.py` | 截图封装（mss） |
| `roomcode/extractor.py` | OCR 文本 → 房间码（纠错 + 候选） |
| `roomcode/ocr_engine.py` | 三种引擎的抽象与实现 |
| `roomcode/worker.py` | 识别线程：多尺度、复核、状态回调 |
| `roomcode/update.py` | 版本检查（只读 GitHub Releases） |
| `roomcode/hotkey.py` | 全局热键（RegisterHotKey） |
| `roomcode/clipboard.py` | 剪贴板与提示音 |
| `roomcode/ui.py` | 主窗口、框选层、设置窗口 |

## 提交前自检

```powershell
python -m py_compile app.py roomcode/*.py
python app.py --selftest        # 期望输出 SELFTEST OK
```

改到引擎或打包相关时，再跑一次打包和自检：

```powershell
.\build.ps1
.\dist\RoomLens\RoomLens.exe --probe
```

`probe.txt` 里 `winocr` 和 `tesseract` 必须都是 `True`。

## 提交信息

用前缀 + 一句话：

- `feat:` 新功能
- `fix:` 修 bug
- `perf:` 性能优化
- `docs:` 文档
- `refactor:` 重构
- `chore:` 杂项

## 代码风格

没有强制格式化工具，但请保持现有风格：4 空格缩进、类型标注、中文注释。

几条硬性约束：

- 界面只用 customtkinter，不引入新的 GUI 框架
- 识别路径上不放同步阻塞调用，耗时操作一律丢进线程
- 不引入需要联网的运行时依赖
- 不读写游戏内存、不注入进程、不修改任何游戏客户端文件；这类改动不会合并
