# VALORANT RoomLens

**极速屏幕 / 直播流房间码识别 · Windows · 开源 · 免费 · hang神上车神器**

[![Release](https://img.shields.io/github/v/release/Escanorrepo/VALORANT-RoomLens-contributors?style=flat-square&color=0f172a)](https://github.com/Escanorrepo/VALORANT-RoomLens-contributors/releases)
[![License](https://img.shields.io/badge/license-MIT-0f172a?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-8b93a1?style=flat-square)]()
[![Python](https://img.shields.io/badge/python-3.10%2B-8b93a1?style=flat-square)]()

> [!WARNING]
> **本项目没有进行过任何反作弊测试。** 没有在 Vanguard 或其他反作弊环境下验证过兼容性，也没有评估过它会不会被判定为第三方辅助工具。是否在开启反作弊的环境中使用、由此产生的账号封禁或其他后果，**完全由使用者自行承担**。程序首次启动会弹出同一份免责声明，确认接受后才能进入主界面。

识别屏幕上的「3 位字母 + 3 位数字」组合（如 `ABC123`），也能直接连抖音直播间，房间码一出现就抓下来，命中即写入剪贴板。
屏幕识别纯本地运行：不联网、不登录、无账号、无额度限制；直播流模式只访问抖音公开的直播接口，不登录。

<p align="left">
  <img src="assets/icon.png" width="96" alt="VALORANT RoomLens">
</p>

---

## 这是什么

**VALORANT RoomLens** 是给《无畏契约》(VALORANT) 玩家用的房间码识别工具。开黑前，好友发来的房间码通常出现在聊天窗或邀请弹窗里，一边看一边手打很容易敲错；这个工具只盯住屏幕上的那一小块区域，认出 6 位房间码后直接放进剪贴板，`Ctrl+V` 就能粘贴。

仓库叫 **VALORANT-RoomLens-contributors**，由 [Escanorrepo](https://github.com/Escanorrepo) 建立并维护。贡献者目前就是作者本人：代码、测试、文档与发布都由一个人完成。仓库对外开放，欢迎其他玩家提 Issue 或 Pull Request。

程序只读取屏幕像素，不读写游戏内存、不注入进程、不修改游戏客户端；与 Riot Games、腾讯及《无畏契约》官方没有任何关联，也未获其背书。

> **这个开源项目没有做过任何游戏反作弊的测试。**
> 既没有在 Vanguard 或其他反作弊环境下验证过兼容性，也没有评估过它会不会被判定为第三方辅助工具。它的实现只做屏幕像素识别、不接触游戏进程，这是设计上的事实，但**不代表**反作弊一定会放行。是否在开启反作弊的环境中使用、由此产生的账号或其他后果，请自行判断并承担。

---

## 界面预览

<p align="left">
  <img src="docs/screenshots/qt_main.png" width="880" alt="RoomLens 主界面">
</p>

左边框一小块屏幕区域，右边是识别结果和本次运行的历史记录。命中即写入剪贴板，右下角是实时扫描节奏（上图这一轮扫描 3 次、单轮 3 ms）。

<p align="left">
  <img src="docs/screenshots/qt_live.png" width="880" alt="RoomLens 直播流识别">
</p>

识别页顶部的「屏幕区域 | 直播流」切到直播后，左边变成直播间输入框、状态行与实时预览，右边同样是识别结果与历史记录；直播模式不走 OCR，房间码单独一套模板匹配。

<p align="left">
  <img src="docs/screenshots/qt_settings.png" width="880" alt="RoomLens 更多设置">
</p>

「更多设置」按识别引擎、快捷键、使用行为、高级、软件更新、排障六组排列，所有配置只保存在本机，改完即时生效。需要录演示时，在「使用行为」里把「对截图 / 录屏隐藏本窗口」关掉，窗口就重新出现在截图和录屏里。

<p align="left">
  <img src="docs/screenshots/qt_update.png" width="520" alt="RoomLens 自动更新">
</p>

发布新版本后，软件启动时会自己查一次；发现新版就在这里直接下载、校验、静默安装并重启，不用打开浏览器。勾选「以后不再提示这个版本」可跳过当前版本。

---

## 特性

- **快**：单轮 15~40 ms，一秒扫 10~20 次，从出现到进剪贴板约 0.1~0.2 秒
- **直播流**：识别页切到「直播流」，粘贴抖音直播间链接或房间号即可；FLV 直连、未开播自动等、断流自动重连，房间码不进 OCR，模板匹配单帧约 1.4 ms
- **准**：多尺度兜底 + Tesseract 二次复核 + 双向字符纠错（`0/O`、`1/I`、`5/S`、`8/B`、`4/G`）
- **轻**：界面用 PySide6（Qt），白色极简；无 Electron、无浏览器内核
- **不认自己**：窗口可对截图 / 录屏隐藏（Windows 10 2004+，默认开启），压在监控区域上也不会把自己的界面当成房间码
- **全局热键**：`F6` 开始/停止、`F7` 框选区域，游戏内不用切窗口
- **三引擎可切**：Windows 系统 OCR（最快）/ Tesseract（兼容）/ RapidOCR（高精度）
- **软件内更新**：启动查一次 Releases，发现新版直接下载并校验 SHA256，静默安装后自动重启
- **本地优先**：识别、截图、配置全在本机；联网只有检查/下载更新（只读请求，默认开启，设置里可关）

## 性能

| 项目 | 数据 |
|---|---|
| 单轮耗时（小区域） | 12~20 ms |
| 单轮耗时（大区域 571×205） | 约 40 ms |
| 首命中延迟 | 0.1~0.2 s |
| 直播模式单帧识别 | 约 1.4 ms（1080p60 每帧都跑） |
| 直播端到端延迟 | FLV 直连，比 HLS 少 3~4 s；码出现到剪贴板约 0.1 s |
| 内存占用 | 约 60 MB |

同类工具常见做法是每轮启动一次外部 OCR 进程，单轮 250~300 ms。本项目的核心差别是**把 OCR 放进进程内并缓存引擎实例**：引擎创建一次要重新加载语言数据，单次多花约 55 ms；缓存后单次从 69 ms 降到 13 ms。

## 快速开始

### 方式一：安装包（推荐）

从 Releases 下载 `RoomLens-1.2.5-setup.exe`，双击按向导安装。装到当前用户目录（`%LOCALAPPDATA%\Programs\RoomLens`），不需要管理员权限，自带开始菜单与卸载项；安装向导会先显示免责声明。

### 方式二：免安装包

从 Releases 下载 `RoomLens-1.2.5-win64.zip`，解压后双击 `RoomLens.exe`。
`_internal` 目录必须与 exe 放在一起。

### 方式三：从源码运行

```powershell
git clone https://github.com/Escanorrepo/VALORANT-RoomLens-contributors.git
cd VALORANT-RoomLens
python -m pip install -r requirements.txt
python app.py
```

要求 Windows 10 1809+ 或 Windows 11，Python 3.10+。系统 OCR 依赖 Windows 自带的语言包，中文系统默认已包含。

仓库自带 `tools/Tesseract-OCR.zip`（约 31 MB）。克隆下来即可完全离线使用：首次触发复核时自动解压到 `%APPDATA%\RoomCodeReader\engine\`，只解压一次（约 1 秒），之后直接命中。

### 方式四：自己打包

```powershell
.\build.ps1
```

产物在 `dist\RoomLens\`，约 70 MB（其中 31 MB 是随包附带的 `Tesseract-OCR.zip`，首次运行时才解压到用户目录）。打包脚本只把压缩包塞进去，不再内嵌解压后的引擎。

## 使用

1. 双击 `RoomLens.exe`。
2. 点「框选区域」或按 `F7`，在屏幕上拖出要识别的范围——**只框目标那一行即可，框得越小越快**。
3. 点「开始识别」或按 `F6`。
4. 命中后大字显示在结果区并自动复制，直接 `Ctrl+V` 粘贴。

| 快捷键 | 作用 |
|---|---|
| `F6` | 开始 / 停止识别 |
| `F7` | 重新框选区域 |

设置项（「更多设置」）：

| 项 | 说明 |
|---|---|
| 识别引擎 | 系统 OCR（最快）/ Tesseract（兼容）/ RapidOCR（高精度，需另装） |
| 扫描间隔 | 50~1000 ms，默认 60 ms |
| 命中后复核 | 用 Tesseract 再验一次，差异 ≤2 字符才自动修正 |
| 连续确认帧 | 默认 2 帧一致才输出，防单帧误报 |
| 自动停止 | 命中后 N 秒停，0 = 不停 |
| 自动复制 / 提示音 | 命中后行为 |
| 检查更新 | 启动时查一次 Releases，只读、可关；发现新版弹窗内直接下载安装 |

### 软件更新怎么走

1. 启动 3 秒后自动查一次 `releases/latest`，平时不联网。
2. 有新版本 → 弹窗显示版本、体积和更新要点；点「立即更新」即开始下载。
3. 下载支持断点续传，完成后校验大小、SHA256、安装包内版本号，再静默覆盖安装。
4. 安装结束自动重新打开新版；任何一步失败都会退回发布页，手动下载兜底。

配置文件：`%APPDATA%\RoomCodeReader\config.json`，卸载时删掉该目录即可。

维护者发布时在 Release 说明里加 `[force]`（或 `[force:1.2.5]` 指定最低版本）即为强制更新：客户端没有「稍后」、不能跳过、关不掉窗口，识别按钮与热键一起冻结，只能更新或退出。不加标记就是普通提示。

### 打赏

工具本身完全免费，打赏纯属自愿，不打赏也能用全部功能。

- 顶栏「打赏」按钮跳转到关于页的收款码卡片，没有弹窗、不拦识别。
- 想换自己的收款码：把图片放到 `%APPDATA%\RoomCodeReader\donate.png`，优先于程序内置的 `assets\donate_alipay.png`，改完重启即可。
- 源码构建且没放图时显示占位提示，功能不受影响。

## 工作原理

```
截图(mss, 仅区域) → 主引擎识别 → 提取候选
                        ↑              ↓
                   多尺度兜底 ← 无候选
                                       ↓
                            连续 N 帧一致 → 复制 + 蜂鸣
                                       ↓
                               Tesseract 复核(异步线程)
                                       ↓
                              差异 ≤2 字符 → 自动修正
```

几个关键设计：

- **进程内 OCR**：调用 `Windows.Media.Ocr`，避免每轮启动外部进程。
- **引擎实例缓存**：`OcrEngine.try_create_from_user_profile_languages()` 只调一次。
- **BMP 而非 PNG**：送进 `BitmapDecoder` 前用 BMP，省掉压缩与解码。
- **面积自适应缩放**：小区域放大 3 倍救小字，大区域降到 1~2 倍保速度。
- **递进兜底**：主尺度读不出才试 `2x+锐化` / `4x`，正常路径不受影响。
- **先输出后复核**：命中的瞬间就让用户能粘贴，复核在独立线程跑，冲突才修正。

## 目录结构

```
RoomLens/
├─ app.py                 入口（DPI 适配、异常日志、--probe 自检）
├─ roomcode/
│  ├─ config.py           配置读写
│  ├─ capture.py          截图封装（mss）
│  ├─ extractor.py        OCR 文本 → 房间码（纠错 + 多候选）
│  ├─ ocr_engine.py       三种引擎的抽象与实现
│  ├─ worker.py           识别线程（多尺度、复核、状态回调）
│  ├─ hotkey.py           全局热键（RegisterHotKey）
│  ├─ clipboard.py        剪贴板与提示音（Win32）
│  ├─ update.py           版本检查（只读 GitHub Releases）
│  └─ ui.py               主窗口 / 框选层 / 设置窗口
├─ tools/                 可选的外部 OCR 引擎（见 tools/README.md）
├─ assets/                图标
├─ build.ps1              一键打包
└─ requirements.txt
```

自检（不开界面，检查引擎是否可用）：

```powershell
.\dist\RoomLens\RoomLens.exe --probe
# 结果写入 %APPDATA%\RoomCodeReader\probe.txt
```

## 常见问题

**识别不出来？**
先确认框选区域里确实有 6 位字符；框得越小越准。若字体特别小，把「扫描间隔」调小没有用，应该把框选区域收紧，让文字占满画面。

**系统 OCR 不可用？**
某些精简版 Windows 移除了 OCR 语言包。此时把设置里的引擎切到 Tesseract，并在 `tools/Tesseract-OCR/` 放入引擎（见 `tools/README.md`）。

**会误识别吗？**
会。所以默认「连续 2 帧一致」+「Tesseract 复核」。如果场景干扰大，可以把确认帧调到 3。

**支持多显示器？**
支持，框选覆盖整个虚拟桌面。

**会联网吗？**
识别过程完全不联网。只有启动时的版本检查会发一个只读 GET 到 GitHub（约 1~2 秒超时，失败静默跳过），设置里关掉就彻底离线。

## 第三方组件

| 组件 | 许可 | 用途 |
|---|---|---|
| [mss](https://github.com/BoboTiG/python-mss) | MIT | 屏幕截图 |
| [Pillow](https://python-pillow.org/) | HPND | 图像处理 |
| [winrt](https://github.com/pywinrt/pywinrt) | MIT | Windows OCR 绑定 |
| [Tesseract](https://github.com/tesseract-ocr/tesseract)（可选） | Apache-2.0 | 二次复核 |
| [RapidOCR](https://github.com/RapidAI/RapidOCR)（可选） | Apache-2.0 | 备用高精度引擎 |

## License

[MIT](LICENSE)


