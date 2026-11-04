# Zero45 – setup on Windows (once; again after every update of the game folder)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$UvVersion = "0.13.6"   # uv.lock and the Python version in .python-version need at least this uv version
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv $UvVersion ..." -ForegroundColor Cyan
    # official install script from Astral, fixed version (ExecutionPolicy Bypass only for this call)
    powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/$UvVersion/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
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
