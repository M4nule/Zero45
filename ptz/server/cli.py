# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Start of the server: command line, network set-up, start-up and shutdown tasks, then NiceGUI.

Start (the pages are in app.py, which calls main() here):
    uv run python -m ptz.server.app                 # network mode (game master + teams in the Wi-Fi)
    uv run python -m ptz.server.app --local         # local mode: this computer only, with single-player game
    uv run python -m ptz.server.app --solo          # like --local, opens the single-player game directly
Options: --port 8000  --password <host password>  --host-remote (game master page from other devices too)
Network mode: --bind <IP> (network of the teams; asked if there are several)  --no-firewall (change nothing in the
firewall, print the commands instead)  --max-hours 8 (stop automatically; 0 = never). See netsetup.py.
The single-player game (/solo) only exists in local mode, so teams in the network cannot start their own games."""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import secrets
import socket
import sys
import time

from nicegui import app, run, ui
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ptz.server import netsetup, runtime
from ptz.server.options import ARGS, DEFAULT_PASSWORD


def main():
    ap = argparse.ArgumentParser(description="Zero45 – energy transition game")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--local", action="store_true", help="local mode: this computer only, with single-player game")
    ap.add_argument("--solo", action="store_true", help="like --local, opens the single-player game directly")
    ap.add_argument("--password", default=None, help="password for the game master page (better: environment variable PTZ_PASSWORD)")
    ap.add_argument("--workers", type=int, default=None, help="number of parallel simulation processes (default: automatic)")
    ap.add_argument("--host-remote", action="store_true",
                    help="allow the game master page (/host) from other devices in the network (default: this computer only)")
    ap.add_argument("--bind", metavar="IP", default=None,
                    help="network mode: listen only on this address of this computer (default: the network of the teams; asked if there are several)")
    ap.add_argument("--no-firewall", action="store_true",
                    help="network mode: do not change the firewall; print the commands to do it by hand")
    ap.add_argument("--max-hours", type=float, default=8.0,
                    help="network mode: stop the server after this many hours (default 8; 0 = never)")
    a = ap.parse_args()
    if a.password:
        ARGS["password"] = a.password
    own_password = ARGS["password"] != DEFAULT_PASSWORD
    local = a.local or a.solo
    ARGS["local"] = local
    ARGS["host_remote"] = a.host_remote and not local
    if ARGS["host_remote"] and not own_password:
        sys.exit("\n  --host-remote needs your own password (the default password is written in the README):\n"
                 "  PowerShell: $env:PTZ_PASSWORD = \"<secret>\"    Mac/Linux: export PTZ_PASSWORD='<secret>'")
    print("\n  ⚡ Zero45 – energy transition game", flush=True)
    print("  " + "─" * 50)
    if local:
        host_ip = "127.0.0.1"
        port = free_port(host_ip, a.port)
        net = None
    else:
        nets = netsetup.addresses()
        info = netsetup.windows_info(nets) if sys.platform == "win32" else {}
        net = netsetup.choose(nets, a.bind)
        netsetup.check(net)
        ARGS["own_ips"] |= {n.ip for n in nets}
        host_ip = net.ip
        port = free_port(host_ip, a.port)
        if a.no_firewall:
            netsetup.manual(net, port, info)
        else:
            netsetup.open_port(net, port, info)
    if port != a.port:
        print(f"  Note: port {a.port} is in use – using port {port} instead.")
    base = f"http://{host_ip}:{port}" if not local else f"http://localhost:{port}"
    ARGS["join_urls"] = [base]
    if not local and a.max_hours > 0:
        ARGS["stop_at"] = time.time() + a.max_hours * 3600
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    runtime.delete_old_games()   # games untouched for 30 days (PTZ_KEEP_DAYS)
    runtime.load_all()
    if not local:
        print("  " + "─" * 50)
    if local:
        print("  Mode:             local (this computer only, with single-player game)")
        print(f"  Open:             {base}")
    else:
        print(f"  Mode:             network – teams in '{net.label or net.name}' ({net.subnet})")
        print(f"  Teams:            {base}/join   (QR code on the game master page)")
        print(f"  Game master:      {base}/host   " + ("(this computer only)" if not a.host_remote else "(also from other devices)"))
        print("  Password:         " + ("set via PTZ_PASSWORD / --password" if own_password else f"{DEFAULT_PASSWORD} (default)"))
        if ARGS["stop_at"]:
            print(f"  Stops at:         {time.strftime('%H:%M', time.localtime(ARGS['stop_at']))} (--max-hours; 0 = never)")
        print("  Teams cannot connect?  See \"Network and security\" in the README.")
    print("  Quit: Ctrl+C\n")
    storage_secret = os.environ.get("PTZ_SECRET") or _secret_file()
    run.process_pool_start_method = "spawn"
    if a.workers:
        runtime.WORKERS["n"] = max(1, a.workers)

    async def warm():
        from ptz.game.runner import warmup
        n = runtime.WORKERS["n"] or runtime.default_workers()
        try:
            await asyncio.gather(*[runtime.run_job(warmup) for _ in range(n)])
            logging.info("Solver processes ready (%d)", n)
        except Exception:
            logging.exception("warm-up failed")

    async def auto_stop():
        """A server that was forgotten after the game should not stay reachable in the network."""
        await asyncio.sleep(max(0.0, ARGS["stop_at"] - time.time() - 900))
        logging.warning("The server stops in 15 minutes (--max-hours). Saved games continue after a restart.")
        await asyncio.sleep(max(0.0, ARGS["stop_at"] - time.time()))
        logging.warning("Stopping the server (--max-hours).")
        app.shutdown()

    def stop_pool():
        runtime.flush_all()      # changes still waiting for their delayed save
        if runtime._POOL is not None:
            runtime._POOL.shutdown(wait=False, cancel_futures=True)
    app.on_startup(warm)
    if ARGS["stop_at"]:
        app.on_startup(auto_stop)
    app.on_shutdown(stop_pool)
    # Only answer to the addresses the game uses: protects against DNS rebinding (a web page in the game master's
    # browser that renames itself to this computer's address)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted({host_ip, "localhost", "127.0.0.1"}))
    show = ("/solo" if a.solo else "/") if local else "/host"
    # proxy_headers=False: no reverse proxy - the client address must come from the connection itself
    # (it decides whether /host is allowed), never from an X-Forwarded-For header
    ui.run(host=host_ip, port=port, title="Zero45", reload=False, show=show, proxy_headers=False,
           storage_secret=storage_secret, language="de", favicon="⚡", show_welcome_message=False,
           reconnect_timeout=30)


def free_port(host_ip: str, port: int, tries: int = 20) -> int:
    """First port >= port that can be bound (8000 is sometimes taken by other dev servers)."""
    for p in range(port, port + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if os.name != "nt":   # like uvicorn; on Windows this flag would allow sharing a used port
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host_ip, p))
                return p
            except OSError:
                continue
    return port


def _secret_file() -> str:
    p = runtime.GAMES_DIR / ".secret"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text(secrets.token_hex(16))
    return p.read_text().strip()


if __name__ in {"__main__", "__mp_main__"} and "pytest" not in sys.modules:
    if __name__ == "__main__":
        main()
