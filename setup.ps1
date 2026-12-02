# Zero45 – setup on Windows (once; again after every update of the game folder)
#   -X64   Windows on ARM only: use the x64 Python under emulation instead of the native ARM64 Python (fallback)
param([switch]$X64)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
# Windows on ARM: the game runs natively with the ARM64 Python (all packages it needs have ARM64 builds). The Python
# architecture is requested explicitly; an existing .venv with the other architecture is recreated.
$nativeArch = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" -ErrorAction SilentlyContinue).PROCESSOR_ARCHITECTURE
if ($nativeArch -eq "ARM64" -or $env:PROCESSOR_ARCHITECTURE -eq "ARM64" -or $env:PROCESSOR_ARCHITEW6432 -eq "ARM64") {
    $arch = if ($X64) { "x86_64" } else { "aarch64" }
    $env:UV_PYTHON = (Get-Content (Join-Path $PSScriptRoot ".python-version") -TotalCount 1).Trim() + "-$arch"
    if ($X64) { Write-Host "Windows on ARM: using the x64 Python $env:UV_PYTHON (emulated)" -ForegroundColor Cyan }
    else { Write-Host "Windows on ARM: using the native ARM64 Python $env:UV_PYTHON" -ForegroundColor Cyan }
    $cfg = Join-Path $PSScriptRoot ".venv\pyvenv.cfg"
    if ((Test-Path $cfg) -and -not ((Get-Content $cfg -Raw) -match "-$arch-")) {
        Write-Host "Replacing the existing .venv (other processor architecture) ..." -ForegroundColor Cyan
        Remove-Item -Recurse -Force (Join-Path $PSScriptRoot ".venv")
    }
}
$UvVersion = "0.13.6"   # uv.lock and the Python version in .python-version need at least this uv version
# SHA-256 of the uv downloads of this version, as published with the GitHub release (uv-…-pc-windows-msvc.zip.sha256)
$UvSha256 = @{ "x86_64" = "a2a8820d5eea32f08ef467ef3b7f66883a9b076d5737a2fc2fbb5f458d1bb50f"
               "aarch64" = "c2426c0c8e28b53d8c440e47a18d96ad4db51e159866c0e81435b196d7f0081c" }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv $UvVersion ..." -ForegroundColor Cyan
    # uv from its GitHub release, checked against the SHA-256 above; no install script is run
    $uvArch = if ($nativeArch -eq "ARM64" -or $env:PROCESSOR_ARCHITECTURE -eq "ARM64" -or $env:PROCESSOR_ARCHITEW6432 -eq "ARM64") { "aarch64" } else { "x86_64" }
    $zip = Join-Path $env:TEMP "uv-$UvVersion-$uvArch.zip"
    $ProgressPreference = "SilentlyContinue"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -OutFile $zip -Uri "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-$uvArch-pc-windows-msvc.zip"
    if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $UvSha256[$uvArch]) {
        Remove-Item $zip
        Write-Host "The uv download has the wrong checksum - setup stopped. Try again later." -ForegroundColor Red
        exit 1
    }
    $bin = Join-Path $env:USERPROFILE ".local\bin"
    New-Item -ItemType Directory -Force $bin | Out-Null
    Expand-Archive -Path $zip -DestinationPath $bin -Force
    Remove-Item $zip
    $env:Path = "$bin;$env:Path"
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not (($userPath -split ";") -contains $bin)) {   # like the official installer: uv also in new windows
        [Environment]::SetEnvironmentVariable("Path", ($(if ($userPath) { "$bin;$userPath" } else { $bin })), "User")
    }
} else {
    $current = ((uv --version) -split " ")[1]
    if ([version]$current -lt [version]$UvVersion) {
        Write-Host "Updating uv $current -> $UvVersion ..." -ForegroundColor Cyan
        uv self update $UvVersion
        if ($LASTEXITCODE -ne 0) {
            Write-Host "uv could not update itself (installed with pip, winget or similar?). Please install uv $UvVersion or newer:" -ForegroundColor Yellow
            Write-Host "  powershell -ExecutionPolicy Bypass -c `"irm https://astral.sh/uv/$UvVersion/install.ps1 | iex`"" -ForegroundColor Yellow
            exit 1
        }
    }
}
Write-Host "Installing Python and packages (1-3 minutes) ..." -ForegroundColor Cyan
# --frozen: installs exactly the versions from uv.lock (with checksums), nothing newer; Python from .python-version
uv sync --frozen
if ($LASTEXITCODE -ne 0) { Write-Host "Setup failed (see the messages above)." -ForegroundColor Red; exit 1 }
Write-Host "Test: the model calculates one year ..." -ForegroundColor Cyan
uv run --frozen python -c "from ptz.game.runner import warmup; warmup(); print('OK')"
if ($LASTEXITCODE -ne 0) { Write-Host "Test failed (see the messages above)." -ForegroundColor Red; exit 1 }
Write-Host "`nDone. Start with:  .\start_spiel.ps1   (single-player game: .\start_spiel.ps1 -Solo)" -ForegroundColor Green
