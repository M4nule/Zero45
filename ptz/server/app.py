# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Zero45 – energy transition game. Web server (NiceGUI).

Start:
    uv run python -m ptz.server.app                 # network mode (game master + teams in the Wi-Fi)
    uv run python -m ptz.server.app --local         # local mode: this computer only, with single-player game
    uv run python -m ptz.server.app --solo          # like --local, opens the single-player game directly
Options: --port 8000  --password <host password>  --host-remote (game master page from other devices too)
Network mode: --bind <IP> (network of the teams; asked if there are several)  --no-firewall (change nothing in the
firewall, print the commands instead)  --max-hours 8 (stop automatically; 0 = never). See ptz/server/netsetup.py.
The single-player game (/solo) only exists in local mode, so teams in the network cannot start their own games.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import logging
import os
import secrets
import socket
import sys
import time

from fastapi import Request
from fastapi.responses import RedirectResponse
from nicegui import app, context, run, ui
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ptz import i18n
from ptz.game import core
from ptz.server import host, netsetup, player, projector, rules, runtime
from ptz.i18n import tr

DEFAULT_PASSWORD = "energiewende"
ARGS = {"password": os.environ.get("PTZ_PASSWORD") or DEFAULT_PASSWORD, "join_urls": [], "local": False,
        "host_remote": False, "own_ips": {"127.0.0.1", "::1"}, "stop_at": None,
        # game master logins are valid until the server stops (the browser storage itself is kept on disk)
        "host_token": secrets.token_hex(16)}


def is_this_computer(request: Request) -> bool:
    ip = request.client.host if request.client else ""
    return ip in ARGS["own_ips"] or ip.startswith("127.")


def host_allowed(request: Request) -> bool:
    """In network mode the host pages only open on the game laptop itself (unless --host-remote)."""
    return ARGS["local"] or ARGS["host_remote"] or is_this_computer(request)


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp


app.add_middleware(SecurityHeaders)


# wrong PINs per client address: slows down guessing the PIN of a running game
FAILED_PINS: dict[str, list[float]] = {}
PIN_TRIES_PER_MINUTE = 10


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def pin_guessing_blocked(request: Request) -> bool:
    now = time.monotonic()
    ip = client_ip(request)
    recent = [t for t in FAILED_PINS.get(ip, []) if now - t < 60]
    FAILED_PINS[ip] = recent
    return len(recent) >= PIN_TRIES_PER_MINUTE


def note_wrong_pin(request: Request):
    FAILED_PINS.setdefault(client_ip(request), []).append(time.monotonic())


# wrong game master passwords from other devices (the /host page only opens there with --host-remote). Counted per
# device and for all devices together, so neither parallel attempts nor several devices get around the limit. The game
# laptop itself is never locked out (whoever sits there does not need to guess).
FAILED_LOGINS: dict[str, list[float]] = {}
LOGIN_WINDOW_S = 600
LOGIN_TRIES_PER_DEVICE = 5
LOGIN_TRIES_ALL_DEVICES = 20


def login_blocked(request: Request) -> bool:
    if is_this_computer(request):
        return False
    now = time.monotonic()
    for ip in list(FAILED_LOGINS):
        FAILED_LOGINS[ip] = [t for t in FAILED_LOGINS[ip] if now - t < LOGIN_WINDOW_S]
        if not FAILED_LOGINS[ip]:
            del FAILED_LOGINS[ip]
    return (len(FAILED_LOGINS.get(client_ip(request), [])) >= LOGIN_TRIES_PER_DEVICE
            or sum(map(len, FAILED_LOGINS.values())) >= LOGIN_TRIES_ALL_DEVICES)


def note_wrong_login(request: Request):
    if not is_this_computer(request):
        FAILED_LOGINS.setdefault(client_ip(request), []).append(time.monotonic())


def page_frame(title: str = "Zero45"):
    """Common page setup; also fixes this browser's language for the page (stored per browser)."""
    lang = app.storage.user.get("lang", i18n.DEFAULT)
    if lang not in i18n.LANGS:
        lang = i18n.DEFAULT
    context.client.ptz_lang = lang
    # NiceGUI's own messages ("Connection lost …") and Quasar's built-in texts in the viewer's language too. The page
    # object is shared by all browsers of this route, so this browser gets its own copy.
    context.client.page = copy.copy(context.client.page)
    context.client.page.language = "en-GB" if lang == "en" else "de"
    ui.page_title(tr(title))
    ui.colors(primary="#1d4ed8")
    ui.query("body").style("background:#f5f7fb")

    def switch():
        app.storage.user["lang"] = "en" if lang == "de" else "de"
        ui.navigate.reload()
    ui.button("EN" if lang == "de" else "DE", icon="translate", on_click=switch).props(
        "dense no-caps unelevated size=sm color=white text-color=grey-9").classes("ptz-lang").style(
        "position:fixed;left:4px;bottom:4px;z-index:3000;border:1px solid #d1d5db;border-radius:8px;opacity:.9").tooltip(
        "Switch to English" if lang == "de" else "Auf Deutsch umschalten")


# ----------------------------------------------------------------------------- pages
@ui.page("/")
def index(request: Request):
    page_frame()
    ui.add_head_html(player.CSS)
    with ui.column().classes("w-full max-w-3xl mx-auto p-4 gap-4"):
        ui.label(tr("⚡ Zero45 – Energiewende-Spiel")).classes("text-2xl font-bold")
        ui.label(tr("Baue ein Stromsystem für Deutschland bis 2045: zuverlässig, klimaneutral und bezahlbar.")).classes("text-base")
        ui.button(tr("Spielregeln & Überblick"), icon="menu_book", on_click=lambda: ui.navigate.to("/regeln")).props(
            "outline")
        with ui.card().classes("w-full ptz-card"):
            ui.label(tr("Einem Spiel beitreten")).classes("text-lg font-bold")
            pin = ui.input(tr("Spiel-PIN")).props("inputmode=numeric").classes("w-48")
            ui.button(tr("Weiter"), on_click=lambda: ui.navigate.to(f"/join?pin={pin.value.strip()}")).props("color=primary")
        with ui.row().classes("gap-4 w-full"):
            if host_allowed(request):
                with ui.card().classes("ptz-card flex-1"):
                    ui.label(tr("Spiel leiten")).classes("text-lg font-bold")
                    ui.label(tr("Für die Spielleitung am Hauptrechner/Beamer.")).classes("ptz-muted")
                    ui.button(tr("Zur Spielleitung"), on_click=lambda: ui.navigate.to("/host")).props("outline")
            if ARGS["local"]:
                with ui.card().classes("ptz-card flex-1"):
                    ui.label(tr("Einzelspiel")).classes("text-lg font-bold")
                    ui.label(tr("Alleine spielen, ohne Spielleitung.")).classes("ptz-muted")
                    ui.button(tr("Einzelspiel starten"), on_click=lambda: ui.navigate.to("/solo")).props("outline")
        credits_line()


def credits_line():
    """Attribution of the original game and the licence (start page and rules page)."""
    ui.label(tr("Spielidee nach „Path to Zero“ von Jesse D. Jenkins und dem Princeton ZERO Lab · Freie Software (GPL-2.0-or-later) · Lernspiel, keine Prognose")).classes("ptz-muted text-xs mt-4")


@ui.page("/regeln")
def rules_page(request: Request, pin: str = ""):
    page_frame("Spielregeln")
    ui.add_head_html(player.CSS)
    rt = runtime.get(pin) if pin and not pin_guessing_blocked(request) else None
    if pin and rt is None:
        note_wrong_pin(request)
    cfg = rt.state["cfg"] if rt else core.default_config()
    stage = rt.state["stage"] if rt else 0
    with ui.column().classes("w-full max-w-6xl mx-auto p-4 gap-2"):
        rules.build_rules(cfg, stage)
        credits_line()


@ui.page("/join")
def join(request: Request, pin: str = "", team: str = "", code: str = ""):
    page_frame("Beitreten")
    ui.add_head_html(player.CSS)
    with ui.column().classes("w-full max-w-md mx-auto p-4 gap-3"):
        ui.label(tr("⚡ Zero45 – Beitreten")).classes("text-xl font-bold")
        if pin_guessing_blocked(request):
            ui.label(tr("Zu viele falsche PINs. Bitte eine Minute warten.")).classes("text-red-700")
            return
        rt = runtime.get(pin)
        if not rt or rt.state["mode"] != "server":
            if pin:
                note_wrong_pin(request)
            ui.label(tr("Kein laufendes Spiel mit dieser PIN gefunden.")).classes("text-red-700")
            p = ui.input(tr("Spiel-PIN"), value=pin)
            ui.button(tr("Erneut versuchen"), on_click=lambda: ui.navigate.to(f"/join?pin={p.value.strip()}"))
            return
        if team or code:   # team link for another device ("Weiteres Gerät verbinden"), also when joining is closed
            if core.team_code_ok(rt.state, team, code):
                app.storage.user[f"team_{pin}"] = {"tid": team, "secret": rt.state["teams"][team]["secret"]}
                return RedirectResponse(f"/play/{pin}")
            note_wrong_pin(request)
            ui.label(tr("Dieser Team-Link gilt nicht (mehr) – vielleicht wurde das Team entfernt. Bitte um einen neuen Link.")
                     ).classes("text-red-700")
            return
        stored = app.storage.user.get(f"team_{pin}")
        if stored and (stored.get("tid") not in rt.state["teams"]
                       or rt.state["teams"][stored["tid"]]["secret"] != stored.get("secret")):
            app.storage.user.pop(f"team_{pin}", None)   # team removed, or a new link and code: join again
            ui.label(tr("Dieses Gerät ist nicht mehr in seinem Team angemeldet (Team entfernt oder neuer Team-Code).")
                     ).classes("text-orange-700")
            stored = None
        if stored:
            t = rt.state["teams"][stored["tid"]]
            ui.label(tr("Du bist bereits als Team „{0}“ angemeldet.", t['name']))
            ui.button(tr("Weiter zum Spiel"), on_click=lambda: ui.navigate.to(f"/play/{pin}")).props("color=primary")
            ui.button(tr("Als anderes Team beitreten"), on_click=lambda: (app.storage.user.pop(f"team_{pin}", None),
                                                                      ui.navigate.to(f"/join?pin={pin}"))).props("flat")
            return
        ui.label(tr("Spiel {0} | {1} Teams angemeldet", pin, len(rt.state['teams']))).classes("ptz-muted")
        why = core.can_join(rt.state)
        if why and (rt.state["phase"] == "finished" or rt.state.get("join_closed")):
            ui.label(why).classes("text-orange-700")
            team_code_box(request, rt, pin)   # devices of existing teams can still come in
            return
        name = ui.input(tr("Teamname")).props("maxlength=30 autofocus")

        def do_join():
            why = core.can_join(rt.state)
            if why:
                ui.notify(why, type="warning")
                return
            tid, secret = core.add_team(rt.state, name.value)
            rt.ips[tid] = client_ip(request)
            if rt.state["phase"] == "build":
                core.reset_draft(rt.state, tid)
            app.storage.user[f"team_{pin}"] = {"tid": tid, "secret": secret}
            rt.touch()
            ui.navigate.to(f"/play/{pin}")
        ui.button(tr("Beitreten"), on_click=do_join).props("color=primary")
        if rt.state["stage"] > 0:
            ui.label(tr("Hinweis: Das Spiel läuft schon – neue Teams starten in der aktuellen Stufe.")).classes("ptz-muted")
        team_code_box(request, rt, pin)


def team_code_box(request: Request, rt: runtime.Runtime, pin: str):
    """Join an existing team with its short team code (another device, or after a phone died)."""
    ui.separator().classes("my-2")
    ui.label(tr("Schon in einem Team? Mit dem Team-Code dazukommen:")).classes("font-bold")
    ui.label(tr("Den Code zeigt jedes Gerät des Teams über das Geräte-Symbol – oder die Spielleitung.")).classes("ptz-muted")
    code = ui.input(tr("Team-Code"), placeholder="ABC-123").props("maxlength=12 autocapitalize=characters "
                                                                  "autocomplete=off spellcheck=false")

    def by_code():
        if pin_guessing_blocked(request):
            ui.notify(tr("Zu viele falsche PINs. Bitte eine Minute warten."), type="warning")
            return
        tid = core.team_by_short_code(rt.state, code.value)
        if tid is None:
            note_wrong_pin(request)   # same brake as for PINs
            ui.notify(tr("Kein Team mit diesem Code in diesem Spiel."), type="warning")
            return
        app.storage.user[f"team_{pin}"] = {"tid": tid, "secret": rt.state["teams"][tid]["secret"]}
        ui.navigate.to(f"/play/{pin}")
    code.on("keydown.enter", by_code)
    ui.button(tr("Mit Team-Code beitreten"), on_click=by_code).props("outline")


@ui.page("/play/{pin}")
def play(pin: str):
    page_frame("Team")
    rt = runtime.get(pin)
    stored = app.storage.user.get(f"team_{pin}")
    if not rt or not stored or stored.get("tid") not in rt.state["teams"] \
            or rt.state["teams"][stored["tid"]]["secret"] != stored.get("secret"):
        ui.navigate.to(f"/join?pin={pin}")
        return
    player.build_player(rt, stored["tid"])


@ui.page("/solo")
def solo(neu: str = ""):
    page_frame("Einzelspiel")
    ui.add_head_html(player.CSS)
    if not ARGS["local"]:
        with ui.column().classes("w-full max-w-md mx-auto p-4 gap-2"):
            ui.label(tr("Das Einzelspiel ist im Netzwerk-Modus ausgeschaltet.")).classes("text-lg font-bold")
            ui.label(tr("Zum alleine Spielen den Server im lokalen Modus starten (start_spiel -Local bzw. --local).")).classes(
                "ptz-muted")
            ui.button(tr("Zur Startseite"), on_click=lambda: ui.navigate.to("/")).props("outline")
        return
    pin = app.storage.user.get("solo_pin")
    rt = runtime.get(pin) if pin and not neu else None
    if rt is None:
        with ui.column().classes("w-full max-w-4xl mx-auto p-4"):
            name = ui.input(tr("Dein Teamname"), value=tr("Mein Team")).classes("w-64")

            def create(cfg):
                cfg = {**cfg, "timer_minutes": [0] * cfg["stages"]}
                r = runtime.create(cfg, mode="solo")
                core.add_team(r.state, name.value)
                core.start_stage(r.state)
                r.touch()
                app.storage.user["solo_pin"] = r.pin
                ui.navigate.to("/solo")
            host.settings_form(create, solo=True)
        return
    tid = next(iter(rt.state["teams"]))
    player.build_player(rt, tid, solo=True)


@ui.page("/host")
def host_page(request: Request, neu: str = ""):
    page_frame("Spielleitung")
    ui.add_head_html(player.CSS)
    if not host_allowed(request):
        with ui.column().classes("w-full max-w-md mx-auto p-4 gap-2"):
            ui.label(tr("Die Spielleitung ist nur am Spielleitungs-Rechner erreichbar.")).classes("text-lg font-bold")
            ui.button(tr("Zur Startseite"), on_click=lambda: ui.navigate.to("/")).props("outline")
        return
    if app.storage.user.get("host_ok") != ARGS["host_token"]:
        with ui.column().classes("w-full max-w-sm mx-auto p-4 gap-2"):
            ui.label(tr("Spielleitung – Anmeldung")).classes("text-xl font-bold")
            pw = ui.input(tr("Passwort"), password=True, password_toggle_button=True)

            async def login():
                if login_blocked(request):
                    ui.notify(tr("Zu viele falsche Passwörter. Bitte in 10 Minuten erneut versuchen."), type="negative")
                    return
                if secrets.compare_digest((pw.value or "").encode("utf-8"), ARGS["password"].encode("utf-8")):
                    app.storage.user["host_ok"] = ARGS["host_token"]
                    ui.navigate.to("/host")
                else:
                    note_wrong_login(request)   # before the delay: attempts sent in parallel are counted too
                    await asyncio.sleep(1.0)   # slows down guessing
                    ui.notify(tr("Falsches Passwort"), type="negative")
            pw.on("keydown.enter", login)
            ui.button(tr("Anmelden"), on_click=login).props("color=primary")
        return
    pin = app.storage.user.get("host_pin")
    rt = runtime.get(pin) if pin and not neu else None
    if rt is None:
        with ui.column().classes("w-full max-w-4xl mx-auto p-4 gap-2"):
            running = [r for r in runtime.REGISTRY.values() if r.state["mode"] == "server" and r.state["phase"] != "finished"]
            if running:
                ui.label(tr("Laufende Spiele fortsetzen")).classes("text-lg font-bold")
                for r in running:
                    def resume(r=r):
                        app.storage.user["host_pin"] = r.pin
                        ui.navigate.to("/host")
                    ui.button(tr("PIN {0} | Stufe {1} | {2} Teams", r.pin, r.state['stage'] + 1, len(r.state['teams'])),
                              on_click=resume).props("outline")
                ui.separator()
            saved_games_box()
            host.system_check_row()

            def create(cfg):
                r = runtime.create(cfg, mode="server")
                app.storage.user["host_pin"] = r.pin
                ui.navigate.to("/host")
            host.settings_form(create)
        return
    def logout():
        app.storage.user.pop("host_ok", None)
        ui.navigate.to("/")
    with ui.row().classes("w-full max-w-7xl mx-auto px-3 justify-end"):
        if ARGS["stop_at"]:
            ui.label(tr("Server endet automatisch um {0} Uhr", time.strftime("%H:%M", time.localtime(ARGS["stop_at"])))
                     ).classes("ptz-muted self-center")
        ui.button(tr("Neues Spiel"), on_click=lambda: ui.navigate.to("/host?neu=1")).props("flat dense")
        ui.button(tr("Abmelden"), on_click=logout).props("flat dense")
    host.build_host(rt, ARGS["join_urls"])


@ui.page("/beamer")
def beamer_page(request: Request):
    """Projector view of the game master's current game: only what the whole room may see."""
    page_frame("Beamer")
    ui.add_head_html(player.CSS)
    rt = runtime.get(app.storage.user.get("host_pin") or "")
    if not host_allowed(request) or app.storage.user.get("host_ok") != ARGS["host_token"] or rt is None:
        with ui.column().classes("w-full max-w-md mx-auto p-4 gap-2"):
            ui.label(tr("Die Beamer-Ansicht öffnet sich über die Spielleitung (Knopf „Beamer-Ansicht“).")).classes(
                "text-lg font-bold")
            ui.button(tr("Zur Spielleitung"), on_click=lambda: ui.navigate.to("/host")).props("outline")
        return
    projector.build_projector(rt, ARGS["join_urls"])


def saved_games_box():
    """Game master: delete finished games (state, results, team names); note on the automatic clean-up."""
    done = runtime.finished_games()
    with ui.row().classes("items-center gap-2"):
        if done:
            def ask():
                with ui.dialog() as dlg, ui.card().classes("ptz-card max-w-md"):
                    ui.label(tr("{0} beendete Spiele endgültig löschen? Spielstände, Ergebnisse und Teamnamen werden "
                                "entfernt.", len(done)))

                    def yes():
                        for pin in done:
                            runtime.delete_game(pin)
                        dlg.close()
                        ui.notify(tr("{0} beendete Spiele gelöscht.", len(done)), type="positive")
                        ui.navigate.reload()
                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button(tr("Abbrechen"), on_click=dlg.close).props("flat")
                        ui.button(tr("Löschen"), on_click=yes).props("color=negative unelevated")
                dlg.open()
            ui.button(tr("Beendete Spiele löschen ({0})", len(done)), icon="delete_sweep", on_click=ask).props(
                "outline color=grey-8")
        if runtime.KEEP_DAYS > 0:
            ui.label(tr("Spielstände ohne Änderung seit {0} Tagen werden beim Start automatisch gelöscht.",
                        f"{runtime.KEEP_DAYS:g}")).classes("ptz-muted")


# ----------------------------------------------------------------------------- main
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
