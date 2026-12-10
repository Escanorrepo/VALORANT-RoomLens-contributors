# 第三方组件与许可

RoomLens 本体以 MIT License 发布。随程序分发或在运行时下载的第三方组件如下，各自遵循其原许可；分发本程序时请保留本文件与 `LICENSE`。

## 打包进程序（PyInstaller 收集）

| 组件 | 许可 | 用途 |
|---|---|---|
| PySide6 / Qt for Python | LGPL-3.0（动态链接） | 界面框架 |
| shiboken6 | LGPL-3.0 | Qt 绑定 |
| Pillow | HPND | 图像处理 |
| qtawesome | MIT（图标字体 Material Design Icons 为 Apache-2.0） | 图标 |
| winrt / Windows Runtime Python | MIT | 系统 OCR |
| mss | MIT | 屏幕截图 |
| Tesseract OCR（tools 内 zip，首次运行解压） | Apache-2.0 | 备用 OCR 引擎 |
| Material Design Icons（字体文件） | Apache-2.0 | qtawesome 图标字体 |

## 内置在源码中的算法（roomcode/_vendor）

| 组件 | 许可 | 用途 |
|---|---|---|
| f2 的 `abogus.py` | Apache-2.0 | 抖音 webcast 接口 a_bogus 签名 |
| gmssl | MIT | SM3 哈希（abogus 依赖） |

## 运行时按需下载（engines/）

| 组件 | 许可 | 用途 |
|---|---|---|
| rapidocr-onnxruntime | Apache-2.0 | 高精度 OCR |
| onnxruntime | MIT | RapidOCR 推理后端 |
| numpy | BSD-3-Clause | 数值计算（模板匹配、直播解码） |
| PyAV (av) | BSD-3-Clause（捆绑 FFmpeg，LGPL-2.1+） | FLV 直播解码 |
| pycryptodomex | BSD-2-Clause | PyAV 依赖 |

## 许可全文

各项目的完整许可文本见其官方仓库（README 的「第三方组件」表附有链接）。本文件只做汇总说明，不改变任何第三方组件的许可条款。
