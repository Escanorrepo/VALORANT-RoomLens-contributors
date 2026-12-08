# tools

这里放**可选**的本地 OCR 引擎。程序会自动探测；没有也能用（系统 OCR 是内置的，不需要外部程序）。

## Tesseract-OCR（可选）

仓库里带的是压缩包 `Tesseract-OCR.zip`（约 31 MB，解压后约 72 MB），保证 clone 下来就能完全离线使用。

- **从源码运行**（`python app.py`）：首次用到复核功能时自动解压到 `%APPDATA%\RoomCodeReader\engine\Tesseract-OCR\`，只解压一次，之后直接命中
- **打包**（`build.ps1`）：会先解压到 `tools/Tesseract-OCR/`，再把它放进 `_internal`，所以发布包开箱即用、零等待

压缩包内结构固定为：

```
Tesseract-OCR/
├─ tesseract.exe
├─ *.dll
├─ tessdata/eng.traineddata
└─ LICENSE
```

**想换版本**：把新的 `tesseract.exe` + 依赖 DLL + `tessdata/eng.traineddata` 替换进 `tools/Tesseract-OCR/`，再按同样结构重新压缩成 `tools/Tesseract-OCR.zip` 覆盖即可。只需要 `eng` 语言包，其它语言可以删掉，能省不少体积。

**许可**：Tesseract 为 Apache-2.0，压缩包里保留了原始 `LICENSE`，二次分发时请一并保留。

> 解压后的 `tools/Tesseract-OCR/` 已在 `.gitignore` 中排除，只有 zip 进仓库。
