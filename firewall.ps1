# Zero45 – open the game port in the Windows Firewall for ONE network (needs administrator rights)
#
# Normally you do not call this script yourself: start_spiel.ps1 runs it after a Windows confirmation. The rule then
# allows only the game's Python, only the game port and only the chosen network, and it is removed when the game ends.
#
# By hand (PowerShell as administrator, in the game folder) – e.g. after starting with -NoFirewall, which prints the
# exact command for your network:
#   .\firewall.ps1 -Port 8000 -Interface "WLAN" -RemoteAddress 192.168.43.0/24   open the port (stays until -Off)
#   .\firewall.ps1 -Off                                                         remove the rule again
# Both also remove firewall blocks for the game's Python (created when the Windows firewall prompt is cancelled).
# "Get-NetConnectionProfile" shows the interface names. Never run Remove-NetFirewallRule without -Name or
# -DisplayName: without them it deletes ALL firewall rules.
#Requires -RunAsAdministrator
param(
    [int]$Port = 8000,
    [string]$Interface = "",                # interface alias, e.g. "WLAN" or "Ethernet 2" (empty: all interfaces)
    [string]$RemoteAddress = "LocalSubnet", # who may connect, e.g. 192.168.43.0/24
    [string]$LocalAddress = "Any",          # the game's own address in that network
    [string]$Program = "",                  # only this program (full path of the game's python.exe)
    [int]$WatchPid = 0,                     # remove the rule when this process ends
    [string]$Status = "",                   # write progress to this file instead of the console
    [switch]$Off
)
$ErrorActionPreference = "Stop"
$name = "Zero45 game"

function Say([string]$text) {
    if ($Status) { Add-Content -LiteralPath $Status -Value $text -Encoding UTF8 } else { Write-Host $text }
}

function Remove-GameRules {
    foreach ($r in @(Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue)) {
        if ($r.Name) { Remove-NetFirewallRule -Name $r.Name }
    }
}

# Cancelling the Windows firewall prompt creates block rules for Python. Block rules win over every allow rule.
# Remove only blocks for the game's Python: the given -Program, otherwise Python installed by uv for this user.
# One query for all program filters and one for the block rules: a query per rule takes minutes on PCs with many
# app rules. A program filter has the same ID as its rule.
function Remove-PythonBlocks {
    $uv = "$env:APPDATA\uv\python\"
    $programs = @{}
    foreach ($f in @(Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue)) {
        if ($f.Program -and $f.Program -ne "Any") { $programs[$f.InstanceID] = $f.Program }
    }
    foreach ($r in @(Get-NetFirewallRule -Direction Inbound -Action Block -ErrorAction SilentlyContinue)) {
        if (-not $r.Name -or -not $programs.ContainsKey($r.Name)) { continue }
        $prog = [Environment]::ExpandEnvironmentVariables($programs[$r.Name])
        $hit = if ($Program) { $prog -eq $Program } else { $prog -like "$uv*" }
        if ($hit) {
            Remove-NetFirewallRule -Name $r.Name
            Say "removed block rule '$($r.DisplayName)' for $prog"
        }
    }
}

if ($Status) { Say "started" }   # tells the game that the prompt was confirmed
try {
    Remove-GameRules
    if ($Off) { Remove-PythonBlocks; Say "Rule '$name' removed."; exit 0 }

    $p = @{ DisplayName = $name; Description = "Zero45 game port for the teams (removed when the game ends)"
            Direction = "Inbound"; Protocol = "TCP"; LocalPort = $Port; Action = "Allow"; Profile = "Any"
            RemoteAddress = $RemoteAddress; LocalAddress = $LocalAddress }
    if ($Interface) { $p.InterfaceAlias = $Interface }
    if ($Program) { $p.Program = $Program }
    New-NetFirewallRule @p | Out-Null

    # firewall managed by the organisation (group policy / Intune) may ignore local rules
    $managed = @(Get-NetFirewallProfile -PolicyStore ActiveStore | Where-Object { "$($_.AllowLocalFirewallRules)" -eq "False" })
    if ($managed) { Say "managed: local rules ignored in profile(s) $($managed.Name -join ', ')" }
    Say "ok"
    Remove-PythonBlocks   # after "ok": the game does not have to wait for this
    if (-not $Status) {
        Get-NetFirewallRule -DisplayName $name | Format-Table DisplayName, Enabled, Action, Profile
        Write-Host "Remove after the game: .\firewall.ps1 -Off"
    }
} catch {
    Say "error: $($_.Exception.Message)"
    exit 1
}

if ($WatchPid) {
    try {
        $i = 0
        while (Get-Process -Id $WatchPid -ErrorAction SilentlyContinue) {
            Start-Sleep -Seconds 3
            $i++
            # a firewall prompt (and its block rules) can only come right after the game starts listening
            if ($i -le 60 -and $i % 5 -eq 0) { try { Remove-PythonBlocks } catch { } }
        }
    } finally {
        Remove-GameRules
    }
}
