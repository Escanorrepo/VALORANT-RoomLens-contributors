# RoomLens 一键发版：打包 → 安装包 → SHA256
#
# 用法（项目根目录）：
#   .\release.ps1            完整流程（约 1~2 分钟）
#   .\release.ps1 -SkipBuild 只重做安装包（dist 已是最新时）
#
# 产物：release\RoomLens-<版本>-setup.exe 与同名 .sha256
# 自动更新靠这两个文件：安装包给客户端下载，sha256 用于校验。

param([switch]$SkipBuild)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$ver = [regex]::Match((Get-Content roomcode\__init__.py -Raw), '__version__\s*=\s*"([^"]+)"').Groups[1].Value
if (-not $ver) { throw "cannot read version from roomcode\__init__.py" }
Write-Host "Version: $ver"

# installer.iss 里的 AppVersion 永远跟 __init__.py 对齐，避免手改漏改
(Get-Content installer.iss -Raw) -replace '#define AppVersion "[^"]+"', ('#define AppVersion "' + $ver + '"') |
    Set-Content installer.iss -NoNewline -Encoding UTF8

if (-not $SkipBuild) {
    & "$PSScriptRoot\build.ps1"
}

$iscc = "D:\Tools\InnoSetup7\ISCC.exe"
if (-not (Test-Path $iscc)) { $iscc = "D:\InnoSetup6\ISCC.exe" }
if (-not (Test-Path $iscc)) { throw "ISCC.exe not found (install Inno Setup 6/7)" }

& $iscc installer.iss
if ($LASTEXITCODE -ne 0) { throw "ISCC failed" }

$setup = "release\RoomLens-$ver-setup.exe"
if (-not (Test-Path $setup)) { throw "setup not found: $setup" }
$hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
"$hash  RoomLens-$ver-setup.exe" | Set-Content "$setup.sha256" -Encoding ASCII

Write-Host ""
Write-Host "OK: $setup"
Write-Host "SHA256: $hash"
Write-Host "上传 Release 时把 setup.exe 和 .sha256 一起传，客户端就能自动更新。"
