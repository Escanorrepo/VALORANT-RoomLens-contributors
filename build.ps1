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

$probeCode = "import customtkinter, mss, PIL; from winrt.windows.media.ocr import OcrEngine"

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
    "--collect-all", "winrt",
    "--collect-submodules", "roomcode",
    "--exclude-module", "rapidocr_onnxruntime",
    "--exclude-module", "onnxruntime",
    "--exclude-module", "numpy",
    "--exclude-module", "matplotlib",
    "--exclude-module", "scipy"
)
if (Test-Path "tools\Tesseract-OCR.zip") {
    if (-not (Test-Path "tools\Tesseract-OCR\tesseract.exe")) {
        Write-Host "[3/4] Expanding tools\Tesseract-OCR.zip (first build only, ~5 s)..."
        Expand-Archive -Path "tools\Tesseract-OCR.zip" -DestinationPath "tools" -Force
    }
    if (Test-Path "tools\Tesseract-OCR\tesseract.exe") {
        Write-Host "      Bundling Tesseract into _internal (portable release)"
        $pyArgs += @("--add-data", "tools\Tesseract-OCR;tools\Tesseract-OCR")
    } else {
        Write-Host "      Expansion failed, skipping the bundled engine"
    }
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
