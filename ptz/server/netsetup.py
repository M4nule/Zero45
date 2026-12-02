# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Network mode: choose the network the teams are in, warn about risky networks and open the game port in the
operating system's firewall for that network only, for as long as the game runs.

- The game listens only on the address of the chosen network, so it cannot be reached from other networks.
- Windows: firewall.ps1 runs with administrator rights (one Windows confirmation). Its rule allows only this Python,
  only the game port and only the chosen network; it is removed when the game process ends.
- Linux: the same with ufw or firewalld via sudo.
- macOS: the application firewall only knows programs, not ports or networks; macOS asks itself.
With --no-firewall nothing is changed; the commands to do it by hand are printed instead.
"""
from __future__ import annotations

import atexit
import base64
import ipaddress
import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE = "Zero45 game"
VIRTUAL_HINTS = ("vethernet", "virtualbox", "vmware", "wsl", "hyper-v", "docker", "veth", "br-", "tailscale",
                 "zerotier", "vpn", "tap", "tun", "utun", "loopback", "bluetooth", "npcap", "anyconnect", "wireguard")
CATEGORY_TEXT = {"Public": "Public", "Private": "Private", "DomainAuthenticated": "company network (domain)"}
MAC_FW = "/usr/libexec/ApplicationFirewall/socketfilterfw"


def say(text: str = "", warn: bool = False):
    color = warn and sys.platform != "win32" and sys.stdout.isatty()   # older Windows consoles show the codes as text
    print(("\033[33m" + text + "\033[0m") if color else text, flush=True)


@dataclass
class Net:
    name: str               # interface name (Windows: InterfaceAlias, e.g. "WLAN", "Ethernet 2")
    ip: str
    prefix: int = 24
    virtual: bool = False   # looks like a VPN or virtual adapter
    category: str = ""      # Windows network profile: Public, Private, DomainAuthenticated
    label: str = ""         # Windows network name (e.g. the Wi-Fi name)

    @property
    def subnet(self) -> str:
        return str(ipaddress.ip_network(f"{self.ip}/{self.prefix}", strict=False))

    def describe(self) -> str:
        extra = [CATEGORY_TEXT.get(self.category, self.category)] if self.category else []
        if self.label:
            extra.append(f'"{self.label}"')
        if self.virtual:
            extra.append("virtual adapter/VPN")
        return f"{self.name:<20} {self.ip + '/' + str(self.prefix):<19} {', '.join(extra)}"


# ----------------------------------------------------------------------------- find and choose the network
def default_route_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))   # no packet is sent; only picks the outgoing interface
            return s.getsockname()[0]
    except OSError:
        return None


def _prefix(netmask) -> int:
    try:
        return ipaddress.IPv4Network(f"0.0.0.0/{netmask}").prefixlen
    except (ValueError, TypeError):
        return 24


def addresses() -> list[Net]:
    """All active IPv4 networks of this computer; real adapters first, the one with the default route first."""
    out: list[Net] = []
    try:
        import psutil
        stats = psutil.net_if_stats()
        for name, addrs in psutil.net_if_addrs().items():
            if name in stats and not stats[name].isup:
                continue
            for ad in addrs:
                ip = ad.address
                if ad.family == socket.AF_INET and not ip.startswith(("127.", "169.254.")):
                    out.append(Net(name, ip, _prefix(ad.netmask), any(h in name.lower() for h in VIRTUAL_HINTS)))
    except Exception:
        pass
    default = default_route_ip()
    if default and not default.startswith("127.") and default not in [n.ip for n in out]:
        out.append(Net("default connection", default))
    out.sort(key=lambda n: (n.virtual, n.ip != default))
    return out


def _ask(prompt: str) -> str | None:
    if not sys.stdin or not sys.stdin.isatty():
        return None
    try:
        return input(prompt).strip()
    except EOFError:
        return None


def choose(nets: list[Net], bind: str | None = None) -> Net:
    """The network for the teams: --bind, the only real network, or ask."""
    if bind:
        for n in nets:
            if n.ip == bind:
                return n
        sys.exit(f"\n  --bind {bind}: this computer has no such address. Its addresses: "
                 + (", ".join(n.ip for n in nets) or "none"))
    real = [n for n in nets if not n.virtual] or nets
    if not real:
        sys.exit("\n  No network connection found. Connect to the Wi-Fi/hotspot of the game first"
                 " (or start in local mode: -Local / --local).")
    if len(real) == 1:
        return real[0]
    say("\n  This computer is in several networks. Which one are the teams in?")
    for i, n in enumerate(real, 1):
        say(f"    [{i}] {n.describe()}")
    while True:
        ans = _ask("  Number [1]: ")
        if ans is None:
            say("  (no input possible - using [1]; choose with -Bind <IP> / --bind <IP>)", warn=True)
            return real[0]
        ans = ans or "1"
        if ans.isdigit() and 1 <= int(ans) <= len(real):
            return real[int(ans) - 1]


def check(net: Net):
    """Warnings for networks in which more people than the teams can reach the game."""
    if net.virtual:
        say(f"  Note: '{net.name}' looks like a VPN or virtual adapter - teams usually cannot reach it.", warn=True)
    if net.category == "Private":
        say(f"  Note: Windows treats '{net.label or net.name}' as a 'Private' (trusted) network. Everything ever allowed"
            " for private networks (e.g. file sharing) is open to everyone in it.\n"
            "        With people you do not know, switch it to 'Public' - the game works there too:\n"
            "        Settings > Network & Internet > (this network) > Network profile type: Public", warn=True)
    if net.prefix < 22:
        say(f"  Note: large network ({net.subnet}) - many devices besides the teams can reach the game.", warn=True)
    if net.category == "DomainAuthenticated":
        say("  WARNING: this is a company network (Windows domain). Everyone in it could reach the game, and your IT"
            " may not allow it.\n           Better: your own hotspot or router for the game.", warn=True)
        if (_ask("  Start in this network anyway? [y/N]: ") or "").lower() not in ("y", "yes", "j", "ja"):
            sys.exit("  Not started.")


# ----------------------------------------------------------------------------- Windows
def game_exe() -> str:
    """The program that actually listens: with uv's venv on Windows, .venv\\Scripts\\python.exe only starts it."""
    try:
        import psutil
        return psutil.Process().exe()
    except Exception:
        return getattr(sys, "_base_executable", "") or sys.executable


def _powershell(script: str, env: dict | None = None, timeout: int = 40) -> str | None:
    code = base64.b64encode(("[Console]::OutputEncoding = [Text.Encoding]::UTF8\n" + script).encode("utf-16-le"))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", code.decode()],
                           capture_output=True, timeout=timeout, env={**os.environ, **(env or {})})
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


WIN_INFO = r"""
$programs = @{}   # one query for all program filters (one query per rule takes minutes on some PCs)
foreach ($f in @(Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue)) {
    if ($f.Program -and $f.Program -ne "Any") { $programs[$f.InstanceID] = $f.Program }
}
$blocks = 0
foreach ($r in @(Get-NetFirewallRule -Direction Inbound -Action Block -Enabled True -ErrorAction SilentlyContinue)) {
    if ($programs.ContainsKey($r.Name) -and [Environment]::ExpandEnvironmentVariables($programs[$r.Name]) -eq $env:ZERO45_EXE) { $blocks++ }
}
[ordered]@{
    profiles = @(Get-NetConnectionProfile -ErrorAction SilentlyContinue | ForEach-Object {
        [ordered]@{ alias = $_.InterfaceAlias; name = $_.Name; category = "$($_.NetworkCategory)" } })
    leftover = @(Get-NetFirewallRule -DisplayName "Zero45 game" -ErrorAction SilentlyContinue).Count
    blocks = $blocks
} | ConvertTo-Json -Compress -Depth 4
"""


def windows_info(nets: list[Net]) -> dict:
    """Read-only, no administrator rights: network profiles, old game rules, firewall blocks for this Python."""
    out = _powershell(WIN_INFO, {"ZERO45_EXE": game_exe()})
    try:
        info = json.loads(out) if out else {}
    except ValueError:
        info = {}
    profiles = info.get("profiles") or []
    if isinstance(profiles, dict):
        profiles = [profiles]
    by_alias = {p.get("alias"): p for p in profiles}
    for n in nets:
        p = by_alias.get(n.name)
        if p:
            n.category, n.label = p.get("category") or "", p.get("name") or ""
    return info


def _windows_open(net: Net, port: int) -> bool:
    import ctypes
    # Status file for the elevated helper. Created here, so this user owns it and can read what the helper writes.
    # Not in tempfile.mkdtemp(): since Python 3.12.4 that folder only lets in the owner, SYSTEM and administrators -
    # the file would then belong to the elevated helper and this (non-elevated) process could not read it.
    fd, name = tempfile.mkstemp(prefix="zero45-firewall-", suffix=".txt")
    os.close(fd)
    status = Path(name)
    atexit.register(lambda: status.unlink(missing_ok=True))
    args = ["-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(ROOT / "firewall.ps1"),
            "-Port", str(port), "-Interface", net.name, "-RemoteAddress", net.subnet, "-LocalAddress", net.ip,
            "-Program", game_exe(), "-WatchPid", str(os.getpid()), "-Status", str(status)]
    say("  Firewall: please confirm the Windows prompt (administrator rights). It opens the game port only for"
        " this network, only until the game ends.")
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe", subprocess.list2cmdline(args), None, 0)
    if rc <= 32:
        say("  Firewall: not confirmed - nothing changed.", warn=True)
        return False
    end, done, started, errors = time.time() + 120, 0, False, 0   # 2 minutes for the Windows prompt
    while time.time() < end:
        try:
            text = status.read_text(encoding="utf-8-sig", errors="replace")
            lines = text.splitlines() if text.endswith("\n") else text.splitlines()[:-1]   # only complete lines
            errors = 0
        except OSError as e:   # briefly locked while the helper writes - or not readable at all
            errors += 1
            if errors < 10:
                time.sleep(0.5)
                continue
            say(f"  Firewall: cannot read the status of the Windows helper ({e}). Check with (PowerShell):\n"
                f'    Get-NetFirewallRule -DisplayName "{RULE}"', warn=True)
            return False
        for ln in lines[done:]:
            done += 1
            if ln == "started" and not started:   # prompt confirmed: creating the rule takes a few seconds
                started, end = True, time.time() + 60
            elif ln.startswith("managed"):
                say("  Note: your organisation manages this computer's firewall - its own rules may have no effect."
                    " If teams cannot connect, ask your IT.", warn=True)
            elif ln.startswith("removed"):
                say(f"  Firewall: {ln}")
            elif ln.startswith("error"):
                say(f"  Firewall: {ln}", warn=True)
                return False
            elif ln == "ok":
                say(f"  Firewall: port {port} open for {net.subnet} on '{net.name}' while the game runs.")
                return True
        time.sleep(0.5)
    if started:
        say("  Firewall: the rule is taking unusually long - it may still appear. Check later (PowerShell):\n"
            f'    Get-NetFirewallRule -DisplayName "{RULE}"', warn=True)
    else:
        say("  Firewall: the Windows prompt was not answered within 2 minutes - continuing without.", warn=True)
    return False


# ----------------------------------------------------------------------------- Linux
def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30, **kw)
    except (OSError, subprocess.SubprocessError):
        return None


def linux_firewall() -> str | None:
    """'ufw' or 'firewalld' if one of them is active, else None."""
    try:
        if "ENABLED=yes" in Path("/etc/ufw/ufw.conf").read_text().replace(" ", "") \
                and (shutil.which("ufw") or Path("/usr/sbin/ufw").exists()):
            return "ufw"
    except OSError:
        pass
    r = _run(["systemctl", "is-active", "firewalld"])
    if r is not None and r.stdout.strip() == "active":
        return "firewalld"
    if shutil.which("firewall-cmd"):
        r = _run(["firewall-cmd", "--state"])
        if r is not None and r.stdout.strip() == "running":
            return "firewalld"
    return None


def _rich_rule(net: Net, port: int) -> str:
    return (f'rule family="ipv4" source address="{net.subnet}" destination address="{net.ip}" '
            f'port port="{port}" protocol="tcp" accept')


def linux_commands(tool: str, net: Net, port: int, zone: str = "") -> tuple[list[str], list[str]]:
    """Commands (to run as root) that open and close the game port for this network."""
    if tool == "ufw":
        spec = ["in", "on", net.name, "from", net.subnet, "to", net.ip, "port", str(port), "proto", "tcp"]
        return ["ufw", "allow", *spec, "comment", RULE], ["ufw", "delete", "allow", *spec]
    z = [f"--zone={zone}"] if zone else []
    return (["firewall-cmd", *z, f"--add-rich-rule={_rich_rule(net, port)}"],
            ["firewall-cmd", *z, f"--remove-rich-rule={_rich_rule(net, port)}"])


def _ufw_remove_leftovers():
    """Rules of an earlier game that ended without cleaning up (power loss, reboot): ufw keeps them."""
    r = _run(["sudo", "-n", "ufw", "status", "numbered"])
    nums = []
    for ln in (r.stdout.splitlines() if r and r.returncode == 0 else []):
        if ln.rstrip().endswith("# " + RULE) and ln.startswith("[") and "]" in ln:
            num = ln[1:ln.index("]")].strip()
            if num.isdigit():
                nums.append(int(num))
    for num in sorted(nums, reverse=True):
        _run(["sudo", "-n", "ufw", "--force", "delete", str(num)])


def _linux_open(net: Net, port: int, tool: str) -> bool:
    if not shutil.which("sudo"):
        return False
    say(f"  Firewall ({tool}): opening port {port} for {net.subnet} needs administrator rights (sudo) once.")
    try:
        if subprocess.run(["sudo", "-v"]).returncode != 0:
            say("  Firewall: no sudo rights - nothing changed.", warn=True)
            return False
    except OSError:
        return False
    zone = ""
    if tool == "ufw":
        _ufw_remove_leftovers()
    else:
        r = _run(["sudo", "-n", "firewall-cmd", f"--get-zone-of-interface={net.name}"])
        zone = r.stdout.strip() if r and r.returncode == 0 else ""
    add, remove = linux_commands(tool, net, port, zone)
    r = _run(["sudo", "-n", *add])
    if r is None or r.returncode != 0:
        say(f"  Firewall: '{shlex.join(add)}' failed: {(r.stderr or r.stdout).strip() if r else ''}", warn=True)
        return False
    # watcher in its own session (survives Ctrl+C), removes the rule when the game process ends
    watcher = (f"cleanup() {{ {shlex.join(remove)} >/dev/null 2>&1; exit 0; }}; trap '' INT HUP; trap cleanup TERM; "
               f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 3; done; cleanup")
    try:
        subprocess.Popen(["sudo", "-n", "sh", "-c", watcher], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        _run(["sudo", "-n", *remove])
        return False
    say(f"  Firewall ({tool}): port {port} open for {net.subnet} on '{net.name}' while the game runs.")
    return True


# ----------------------------------------------------------------------------- macOS
def mac_firewall() -> tuple[bool | None, bool]:
    """(application firewall on - None if unknown, 'block all incoming connections' on)."""
    r = _run([MAC_FW, "--getglobalstate"])
    s = (r.stdout if r and r.returncode == 0 else "").lower()
    on = None if not s else ("enabled" in s or "state = 1" in s or "state = 2" in s)
    r = _run([MAC_FW, "--getblockall"])
    b = (r.stdout if r and r.returncode == 0 else "").lower()
    block_all = "state = 2" in s or ("enabled" in b and "disabled" not in b)
    return on, block_all


def _mac_notes():
    on, block_all = mac_firewall()
    if block_all:
        say("  Firewall (macOS): 'Block all incoming connections' is on - teams cannot connect. Turn it off for the game:"
            "\n           System Settings > Network > Firewall > Options", warn=True)
    elif on is False:
        say("  Firewall (macOS): off - nothing to open. The game only listens in the chosen network.")
    else:
        say("  Firewall (macOS): if macOS asks whether Python may accept incoming network connections, click 'Allow'."
            "\n           (macOS cannot limit this to one network; the game itself only listens in the chosen network.)")


# ----------------------------------------------------------------------------- entry points
def manual(net: Net, port: int, info: dict | None = None):
    """What to do by hand (--no-firewall, or when the automatic step did not work)."""
    info = info or {}
    if sys.platform == "win32":
        if info.get("blocks"):
            say("  Windows Firewall blocks this Python (rule created when its prompt was cancelled) - teams cannot"
                " connect.", warn=True)
        if info.get("leftover"):
            say(f"  Note: a firewall rule '{RULE}' from an earlier start still exists.", warn=True)
        say("  Open the game port yourself - PowerShell as administrator, in the game folder:\n"
            f'    .\\firewall.ps1 -Port {port} -Interface "{net.name}" -RemoteAddress {net.subnet}\n'
            "  This also removes firewall blocks for the game's Python. Close it again after the game:\n"
            "    .\\firewall.ps1 -Off")
    elif sys.platform == "darwin":
        _mac_notes()
    else:
        tool = linux_firewall()
        if tool is None:
            say("  Firewall: no active firewall (ufw/firewalld) found - nothing to open.")
            return
        add, remove = linux_commands(tool, net, port)
        say(f"  Open the game port yourself:   sudo {shlex.join(add)}\n"
            f"  and close it after the game:   sudo {shlex.join(remove)}")


def open_port(net: Net, port: int, info: dict | None = None):
    """Open the game port for this network while the game runs; falls back to printing the manual steps."""
    if sys.platform == "darwin":
        _mac_notes()
        return
    if sys.platform == "win32":
        ok = _windows_open(net, port)
    else:
        tool = linux_firewall()
        if tool is None:
            say("  Firewall: no active firewall (ufw/firewalld) found - nothing to open."
                " The game only listens in the chosen network.")
            return
        ok = _linux_open(net, port, tool)
    if not ok:
        say("  Teams can only connect if the firewall already allows it.")
        manual(net, port, info)
