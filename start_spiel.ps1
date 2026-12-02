# Zero45 – start the game (Windows)
#   .\start_spiel.ps1            network mode (teams in the Wi-Fi)
#   .\start_spiel.ps1 -Local     local mode with single-player game   (-Solo: opens the single-player game directly)
# Network mode: asks which network the teams are in (if there are several) and, after one Windows confirmation, opens
# the game port in the firewall for that network only, until the game ends.
#   -Bind 192.168.1.10   network of the teams given directly (no question)
#   -NoFirewall          change nothing in the firewall; prints the commands to do it by hand (firewall.ps1)
#   -MaxHours 8          stop the server automatically after 8 hours (default; 0 = never)
#   -Password secret     changes the game master password (better: $env:PTZ_PASSWORD = "secret" before the start)
#   -HostRemote          game master page from other devices too (default: this computer only; needs own password)
#   -Workers 3           number of simultaneous simulation processes (default: automatic, by free memory)
param([int]$Port = 8000, [switch]$Local, [switch]$Solo, [string]$Password = "", [switch]$HostRemote, [int]$Workers = 0,
      [string]$Bind = "", [switch]$NoFirewall, [int]$MaxHours = -1)
Set-Location $PSScriptRoot
# Windows on ARM: use the Python architecture the setup installed (native ARM64 by default, x64 after setup.ps1 -X64),
# requested explicitly so that uv does not switch the .venv on its own.
$nativeArch = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" -ErrorAction SilentlyContinue).PROCESSOR_ARCHITECTURE
if ($nativeArch -eq "ARM64" -or $env:PROCESSOR_ARCHITECTURE -eq "ARM64" -or $env:PROCESSOR_ARCHITEW6432 -eq "ARM64") {
    $cfg = Join-Path $PSScriptRoot ".venv\pyvenv.cfg"
    $arch = if ((Test-Path $cfg) -and ((Get-Content $cfg -Raw) -match "-x86_64-")) { "x86_64" } else { "aarch64" }
    $env:UV_PYTHON = (Get-Content (Join-Path $PSScriptRoot ".python-version") -TotalCount 1).Trim() + "-$arch"
}
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
$args_ = @("run", "--frozen", "python", "-m", "ptz.server.app", "--port", "$Port")
if ($Local) { $args_ += "--local" }
if ($Solo) { $args_ += "--solo" }
if ($Password) { $args_ += @("--password", $Password) }
if ($HostRemote) { $args_ += "--host-remote" }
if ($Workers -gt 0) { $args_ += @("--workers", "$Workers") }
if ($Bind) { $args_ += @("--bind", $Bind) }
if ($NoFirewall) { $args_ += "--no-firewall" }
if ($MaxHours -ge 0) { $args_ += @("--max-hours", "$MaxHours") }
& uv @args_
