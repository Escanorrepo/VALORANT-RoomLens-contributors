# RoomLens build script (PowerShell)
#
# Usage: run in the project root:  .\build.ps1
# Output: dist\RoomLens\  (onedir, portable, ship the whole folder)
#
# Optional environment variables:
#   PYTHON       path to a Python interpreter
#   BUNDLE_TESS  set to 1 to require the bundled Tesseract
#
# This file is intentionally ASCII-only so it parses under both
# Windows PowerShell 5.1 and PowerShell 7 regardless of code page.

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$probeCode = "import mss, PIL; from winrt.windows.media.ocr import OcrEngine"

$candidates = @(
    @{ Exe = "python"; Pre = @() },
    @{ Exe = "py";     Pre = @("-3.10") },
    @{ Exe = "py";     Pre = @() }
)
if ($env:PYTHON) {
    $candidates = @(@{ Exe = $env:PYTHON; Pre = @() }) + $candidates
}

Write-Host "[1/4] Checking Python dependencies..."
$py = $null
$pyPre = @()
foreach ($c in $candidates) {
    $exe = $c.Exe
    $pre = $c.Pre
    # A candidate may fail (missing deps): keep stderr from aborting the probe.
    $ErrorActionPreference = "Continue"
    & $exe @pre -c $probeCode *> $null
    $code = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($code -eq 0) { $py = $exe; $pyPre = $pre; break }
}
if (-not $py) {
    throw "No Python with dependencies found. Run: python -m pip install -r requirements.txt (or set PYTHON env var)"
}
Write-Host "      Interpreter: $py $($pyPre -join ' ')"

Write-Host "[2/4] Cleaning old output..."
if (Test-Path .\build) { Remove-Item .\build -Recurse -Force }
if (Test-Path .\dist)  { Remove-Item .\dist  -Recurse -Force }

$pyArgs = @(
    "--noconfirm", "--onedir", "--windowed",
    "--name", "RoomLens",
    "--icon", "assets\icon.ico",
    "--add-data", "assets\icon.ico;assets",
    "--add-data", "assets\font_tpl;assets\font_tpl",
    "--collect-data", "qtawesome",
    "--collect-all", "winrt",
    "--collect-submodules", "roomcode",
    # RapidOCR is a selectable engine in the UI, so ship it instead of stubbing it out.
    # numpy/onnxruntime/opencv come along as its runtime deps (that is the bulk of the size).
    "--collect-all", "rapidocr_onnxruntime",
    "--collect-all", "onnxruntime",
    "--exclude-module", "matplotlib",
    "--exclude-module", "scipy"
)
if (Test-Path "version_info.txt") {
    # 让 exe 右键属性里能看到版本号/产品名，而不是一片空白
    $pyArgs += @("--version-file", "version_info.txt")
}

# Donation QR is not in git (personal payment code); bundle it only when present
$donated = 0
foreach ($qr in @("donate_alipay.png", "donate_wechat.png")) {
    if (Test-Path "assets\$qr") {
        $pyArgs += @("--add-data", "assets\$qr;assets")
        $donated++
    }
}
if ($donated -gt 0) {
    Write-Host "      Donation QR: bundled ($donated)"
} else {
    Write-Host "      Donation QR: not present (about page will show a placeholder)"
}

# Build fingerprint (short commit + date) shown in the About page and diag copy
$buildCommit = "dev"
try { $buildCommit = (& git rev-parse --short HEAD 2>$null) } catch { }
if (-not $buildCommit) { $buildCommit = "dev" }
$buildDate = Get-Date -Format "yyyy-MM-dd"
$buildFile = Join-Path $PSScriptRoot "roomcode\_build_info.py"
$buildContent = "# -*- coding: utf-8 -*-`nBUILD_COMMIT = `"$buildCommit`"`nBUILD_DATE = `"$buildDate`"`nBUILD_CHANNEL = `"`"`n"
[System.IO.File]::WriteAllText($buildFile, $buildContent, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "      Build fingerprint: $buildCommit $buildDate"
if (Test-Path "tools\Tesseract-OCR.zip") {
    # 只打包压缩包（31 MB），首次运行时解压到 %APPDATA%\RoomCodeReader\engine。
    # 之前是把解压后的 72 MB 目录塞进 _internal，安装包白白大了 40 MB。
    Write-Host "[3/4] Bundling tools\Tesseract-OCR.zip (expands on first run)"
    $pyArgs += @("--add-data", "tools\Tesseract-OCR.zip;tools")
} elseif (Test-Path "tools\Tesseract-OCR\tesseract.exe") {
    Write-Host "[3/4] Using local Tesseract folder..."
    $pyArgs += @("--add-data", "tools\Tesseract-OCR;tools\Tesseract-OCR")
} else {
    Write-Host "[3/4] No Tesseract found, skipping (Windows OCR still works)"
}

& $py @pyPre -m PyInstaller @pyArgs app.py
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

Write-Host "[4/4] Self-check..."
& ".\dist\RoomLens\RoomLens.exe" --probe
Start-Sleep -Seconds 2
$probe = Join-Path $env:APPDATA "RoomCodeReader\probe.txt"
if (Test-Path $probe) { Get-Content $probe }

Write-Host ""
Write-Host "Done: dist\RoomLens\RoomLens.exe"
