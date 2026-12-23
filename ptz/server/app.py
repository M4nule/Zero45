# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Zero45 – energy transition game: the web pages (NiceGUI).

Pages: / start, /regeln rules, /join join a game, /play/<PIN> team page, /solo single-player game (local mode only),
/host game master, /beamer projector view. Start the server with `python -m ptz.server.app` (see cli.py for the
options); who may open which page is decided in security.py."""
from __future__ import annotations

import asyncio
import copy
import secrets
import sys
import time

from fastapi import Request
from fastapi.responses import RedirectResponse
from nicegui import app, context, ui

from ptz import i18n
from ptz.game import core
from ptz.i18n import tr
from ptz.server import final, host, player, projector, rules, runtime, settings
from ptz.server.options import ARGS
from ptz.server.security import (SecurityHeaders, client_ip, host_allowed, login_blocked, note_wrong_login,
                                 note_wrong_pin, pin_guessing_blocked)
from ptz.server.theme import CSS
from ptz.server.widgets import ask

app.add_middleware(SecurityHeaders)


PRINT_CSS = """<style>
@page { size: A4; margin: 12mm 11mm; }
body { background: #fff !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.ptz-lang, .ptz-noprint { display: none !important; }
.ptz-card, table tr, .ptz-stage { break-inside: avoid; }
.ptz-table { font-size: .8rem !important; }
.ptz-table td, .ptz-table th { white-space: normal !important; padding: 3px 5px !important; }
</style>"""


def game_lang(pin) -> str:
    """Language set for a game when it was created ("" for older games and unknown PINs)."""
    rt = runtime.get(str(pin)) if pin else None
    code = rt.state["cfg"].get("lang", "") if rt else ""
    return code if code in i18n.LANGS else ""


def page_frame(title: str = "Zero45", lang: str = "", printing: bool = False, default: str = ""):
    """Common page setup; also fixes this browser's language for the page. Order: lang (this page only, not stored;
    used to print the documents) – the browser's own choice (EN / DE button, stored per browser) – default (the
    language of the game this page belongs to) – German. printing: page for printing (no language button, white
    background, A4)."""
    if lang not in i18n.LANGS:
        lang = app.storage.user.get("lang") or default
    if lang not in i18n.LANGS:
        lang = i18n.DEFAULT
    context.client.ptz_lang = lang
    # NiceGUI's own messages ("Connection lost …") and Quasar's built-in texts in the viewer's language too. The page
    # object is shared by all browsers of this route, so this browser gets its own copy.
    context.client.page = copy.copy(context.client.page)
    context.client.page.language = "en-GB" if lang == "en" else "de"
    ui.page_title(tr(title))
    ui.add_head_html(CSS)
    ui.colors(primary="#1d4ed8")
    if printing:
        ui.add_head_html(PRINT_CSS)
        return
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
    with ui.column().classes("w-full max-w-3xl mx-auto p-4 gap-4"):
        ui.label(tr("⚡ Zero45 – Energiewende-Spiel")).classes("text-2xl font-bold")
        ui.label(tr("Baut ein Stromsystem für Deutschland bis 2045: zuverlässig, klimaneutral und bezahlbar.")).classes("text-base")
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
def rules_page(request: Request, pin: str = "", lang: str = "", druck: str = ""):
    """Rules page. ?lang=en&druck=1: English, for printing (docs/build_docs.py makes the PDF from it)."""
    rt = runtime.get(pin) if pin and not pin_guessing_blocked(request) else None
    if pin and rt is None:
        note_wrong_pin(request)
    page_frame("Spielregeln", lang, printing=bool(druck), default=game_lang(rt.pin) if rt else "")
    cfg = rt.state["cfg"] if rt else core.default_config()
    stage = rt.state["stage"] if rt else 0
    with ui.column().classes("w-full max-w-6xl mx-auto gap-2" + ("" if druck else " p-4")):
        rules.build_rules(cfg, stage, printing=bool(druck))
        credits_line()


@ui.page("/join")
def join(request: Request, pin: str = "", team: str = "", code: str = ""):
    # a wrong PIN is counted below; while PINs are blocked the page does not look the game up at all
    page_frame("Beitreten", default=game_lang(pin) if pin and not pin_guessing_blocked(request) else "")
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
            ui.label(tr("Ihr seid schon als Team „{0}“ angemeldet.", t['name']))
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
    page_frame("Team", default=game_lang(pin) if app.storage.user.get(f"team_{pin}") else "")
    rt = runtime.get(pin)
    stored = app.storage.user.get(f"team_{pin}")
    if not rt or not stored or stored.get("tid") not in rt.state["teams"] \
            or rt.state["teams"][stored["tid"]]["secret"] != stored.get("secret"):
        ui.navigate.to(f"/join?pin={pin}")
        return
    player.build_player(rt, stored["tid"])


@ui.page("/solo")
def solo(neu: str = ""):
    page_frame("Einzelspiel", default=game_lang(app.storage.user.get("solo_pin")))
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
            name = ui.input(tr("Euer Teamname"), value=tr("Unser Team")).classes("w-64")

            def create(cfg):
                cfg = {**cfg, "timer_minutes": [0] * cfg["stages"]}
                r = runtime.create(cfg, mode="solo")
                core.add_team(r.state, name.value)
                core.start_stage(r.state)
                r.touch()
                app.storage.user["solo_pin"] = r.pin
                ui.navigate.to("/solo")
            settings.settings_form(create, solo=True)
        return
    tid = next(iter(rt.state["teams"]))
    player.build_player(rt, tid, solo=True)


@ui.page("/host")
def host_page(request: Request, neu: str = ""):
    page_frame("Spielleitung", default=game_lang(app.storage.user.get("host_pin"))
               if app.storage.user.get("host_ok") == ARGS["host_token"] else "")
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
                    label = tr("PIN {0} | Stufe {1} | {2} Teams", r.pin, r.state['stage'] + 1, len(r.state['teams']))
                    with ui.row().classes("items-center gap-1"):
                        ui.button(label, on_click=resume).props("outline")
                        delete_running_button(r, label)
                ui.separator()
            saved_games_box()
            settings.system_check_row()

            def create(cfg):
                r = runtime.create(cfg, mode="server")
                app.storage.user["host_pin"] = r.pin
                ui.navigate.to("/host")
            settings.settings_form(create)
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
    page_frame("Beamer", default=game_lang(app.storage.user.get("host_pin"))
               if app.storage.user.get("host_ok") == ARGS["host_token"] else "")
    rt = runtime.get(app.storage.user.get("host_pin") or "")
    if not host_allowed(request) or app.storage.user.get("host_ok") != ARGS["host_token"] or rt is None:
        with ui.column().classes("w-full max-w-md mx-auto p-4 gap-2"):
            ui.label(tr("Die Beamer-Ansicht öffnet sich über die Spielleitung (Knopf „Beamer-Ansicht“).")).classes(
                "text-lg font-bold")
            ui.button(tr("Zur Spielleitung"), on_click=lambda: ui.navigate.to("/host")).props("outline")
        return
    projector.build_projector(rt, ARGS["join_urls"])


@ui.page("/auswertung/{pin}")
def debrief_page(request: Request, pin: str):
    """Printable final page of a finished game (print or save as PDF): for the game master, the game's teams and the
    single player - the same that the projector shows at the end."""
    rt = runtime.get(pin) if not pin_guessing_blocked(request) else None
    if rt is None:
        note_wrong_pin(request)
    page_frame("Auswertung", printing=True, default=game_lang(pin) if rt else "")
    ok = False
    if rt is not None and rt.state["phase"] == "finished":
        user = app.storage.user
        stored = user.get(f"team_{pin}") or {}
        team = rt.state["teams"].get(stored.get("tid"))
        ok = ((host_allowed(request) and user.get("host_ok") == ARGS["host_token"] and user.get("host_pin") == pin)
              or (team is not None and team["secret"] == stored.get("secret"))
              or user.get("solo_pin") == pin)
    if not ok:
        with ui.column().classes("w-full max-w-md mx-auto p-4 gap-2"):
            ui.label(tr("Die Auswertung gibt es am Ende des Spiels – auf den Geräten der Teams und bei der Spielleitung.")).classes(
                "text-lg font-bold")
            ui.button(tr("Zur Startseite"), on_click=lambda: ui.navigate.to("/")).props("outline")
        return
    final.print_page(rt.state)


def delete_running_button(r, label: str):
    """Bin icon next to a running game: delete it for good (abandoned or test games). Not while a stage is being
    calculated – the calculation would write the game back."""
    def delete():
        if r.state["phase"] == "resolving":
            ui.notify(tr("Die Stufe wird gerade berechnet – bitte danach löschen."), type="warning")
            return
        runtime.delete_game(r.pin)
        ui.notify(tr("Spiel {0} gelöscht.", r.pin), type="positive")
        ui.navigate.reload()
    busy = r.state["phase"] == "resolving"
    b = ui.button(icon="delete", on_click=lambda: ask(
        tr("Spiel löschen?"), delete, tr("Löschen"), danger=True, width="max-w-md",
        text=[label, tr("Spielstand, Ergebnisse und Teamnamen werden endgültig entfernt; die Team-Links funktionieren "
                        "danach nicht mehr.")])).props("flat round color=grey-7").mark(f"delete-{r.pin}")
    b.tooltip(tr("Wird gerade berechnet") if busy else tr("Spiel löschen"))
    if busy:
        b.disable()


def saved_games_box():
    """Game master: delete finished games (state, results, team names); note on the automatic clean-up."""
    done = runtime.finished_games()
    with ui.row().classes("items-center gap-2"):
        if done:
            def delete():
                for pin in done:
                    runtime.delete_game(pin)
                ui.notify(tr("{0} beendete Spiele gelöscht.", len(done)), type="positive")
                ui.navigate.reload()
            ui.button(tr("Beendete Spiele löschen ({0})", len(done)), icon="delete_sweep", on_click=lambda: ask(
                tr("{0} beendete Spiele endgültig löschen? Spielstände, Ergebnisse und Teamnamen werden entfernt.",
                   len(done)), delete, tr("Löschen"), danger=True, width="max-w-md")).props("outline color=grey-8")
        if runtime.KEEP_DAYS > 0:
            ui.label(tr("Spielstände ohne Änderung seit {0} Tagen werden beim Start automatisch gelöscht.",
                        f"{runtime.KEEP_DAYS:g}")).classes("ptz-muted")


# ----------------------------------------------------------------------------- main


if __name__ in {"__main__", "__mp_main__"} and "pytest" not in sys.modules:
    if __name__ == "__main__":
        from ptz.server import cli
        cli.main()
