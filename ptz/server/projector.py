# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Projector view (/beamer): what the whole room may see, following the game by itself.

No buttons that change the game, no team links or codes, no IP addresses. The game master keeps working on /host and
drags this tab to the projector. Shared result blocks are in standings.py, the week replay in replay.py."""
from __future__ import annotations

import html

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server import rules, runtime
from ptz.server.replay import REPLAY_JS, replay_dialog
from ptz.server.standings import debrief, last_result_stage, podium, ranking_table, stage_charts
from ptz.server.theme import PHASE_DE, SEP, STAGE_LABELS, join_address, qr_svg
from ptz.server.widgets import event_lines, icon_line, timer_text

PROJ_CSS = """<style>
.ptz-proj { font-size: 20px; }
.ptz-proj .q-table td, .ptz-proj .q-table th { font-size: 1.1rem; }
.ptz-proj-timer { font-size: 5rem; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
.ptz-team-chip { display:inline-block; border-radius: 999px; padding: 4px 14px; margin: 3px; font-size: 1.2rem;
                 font-weight: 600; }
</style>"""

def events_dialog(container, st: dict, s: int, on_replay=None):
    """What happened by chance in stage s: weather year, demand, disaster, backlash - for the whole room."""
    with container, ui.dialog() as dlg, ui.card().classes("ptz-card").style("min-width:min(900px,95vw)"):
        ui.label(tr("Stufe {0} ({1}): Was ist passiert?", s + 1, core.stage_years()[s])).classes(
            "text-3xl font-extrabold")
        luck = st["luck"][s] or {}
        event_lines(luck, big=True)
        if luck.get("event"):
            shielded = [t["name"] for t in st["teams"].values() if t["influence_used"].get("resilience", 99) <= s]
            if shielded:
                icon_line("shield", tr("Halb so schlimm dank Klimaresilienz: ") + ", ".join(shielded), "", True)
        for t in st["teams"].values():
            for h in t["history"]:
                if h["stage"] == s and h["backlash"]:
                    icon_line("campaign", tr("Gegenreaktion bei {0}: ", t["name"])
                              + ", ".join(core.LABELS[b] for b in h["backlash"]), "font-bold text-red-700", True)
        with ui.row().classes("w-full justify-end mt-2 gap-2"):
            if on_replay:
                ui.button(tr("Woche abspielen"), icon="play_circle",
                          on_click=lambda: (dlg.close(), on_replay(s))).props("outline size=lg")
            ui.button(tr("Zu den Ergebnissen"), on_click=dlg.close).props("color=primary unelevated size=lg")
    dlg.open()
    return dlg


def build_projector(rt: runtime.Runtime, join_urls: list[str]):
    st = rt.state
    cfg = st["cfg"]
    ui.add_head_html(PROJ_CSS)
    ui.add_body_html(REPLAY_JS)
    state = {"key": None, "popup_shown": set(), "dlg": None, "replay_seen": rt.replay_request[1]}

    def replay_on() -> bool:
        return bool(cfg.get("projector_replay"))

    def play_week(s: int, autoplay: bool = False):
        if state["dlg"] is not None:
            state["dlg"].close()
        if state.get("replay") is not None:   # one replay at a time: its charts are large
            state["replay"].delete()
        state["dlg"] = state["replay"] = replay_dialog(dialog_host, st, rt, s, autoplay)

    def show_events(s: int):
        state["dlg"] = events_dialog(dialog_host, st, s, play_week if replay_on() else None)
    # results already on screen when the page opens: no pop-up for them (only for stages calculated from now on)
    if st["phase"] in ("results", "finished") and last_result_stage(st) is not None:
        state["popup_shown"].add(last_result_stage(st))

    def view_key():
        ready = sum(1 for t in st["teams"].values() if t.get("ready"))
        names = tuple(t["name"] for t in st["teams"].values())
        return (st["phase"], st["stage"], ready, names, last_result_stage(st), bool(st.get("join_closed")),
                replay_on())

    def header():
        s = st["stage"]
        with ui.row().classes("w-full items-center justify-between flex-wrap"):
            with ui.column().classes("gap-0"):
                ui.label(tr("⚡ Zero45 – Energiewende")).classes("text-3xl font-extrabold")
                ui.label(tr("Stufe {0}/{1}{2}{3}{4}{5}", s + 1, cfg['stages'], SEP, STAGE_LABELS[s], SEP,
                            PHASE_DE[st['phase']])).classes("text-2xl")
            if st["phase"] not in ("finished",):
                with ui.column().classes("items-center gap-0"):
                    ui.label(tr("Spiel-PIN")).classes("ptz-muted")
                    ui.label(st["pin"]).classes("text-5xl font-extrabold tracking-widest")
                    if join_urls:   # for latecomers, a second device of a team, or a phone that lost the page
                        ui.label(join_address(join_urls)).classes("text-2xl font-mono")

    def team_chips(ready_colors: bool):
        chips = []
        for t in st["teams"].values():
            bg = ("#bbf7d0" if t.get("ready") else "#e5e7eb") if ready_colors else "#dbeafe"
            mark = "✓ " if ready_colors and t.get("ready") else ""
            chips.append(f'<span class="ptz-team-chip" style="background:{bg}">{mark}{html.escape(t["name"])}</span>')
        ui.html("".join(chips) or f'<span class="ptz-muted">{tr("Noch keine Teams.")}</span>')

    @ui.refreshable
    def main():
        ph, s = st["phase"], st["stage"]
        header()
        if ph == "lobby":
            with ui.card().classes("w-full ptz-card"):
                with ui.row().classes("items-center gap-8 flex-wrap"):
                    url = f"{join_urls[0]}/join?pin={st['pin']}" if join_urls else f"/join?pin={st['pin']}"
                    ui.html(qr_svg(url)).classes("w-72 h-72")
                    with ui.column():
                        if st.get("join_closed"):
                            ui.label(tr("Beitritt geschlossen")).classes("text-2xl font-bold text-red-700")
                        ui.label(tr("Beitreten: QR-Code scannen oder Adresse öffnen")).classes("text-2xl font-bold")
                        for u in join_urls:
                            ui.label(f"{u}/join").classes("text-4xl font-mono")
                        ui.label(tr("PIN {0}", st["pin"])).classes("text-4xl font-mono font-bold")
            ui.label(tr("Teams ({0})", len(st["teams"]))).classes("ptz-h2")
            team_chips(False)
            rules.stage_timeline(cfg, 0)
            rules.stage_goals(cfg, 0)
        elif ph == "build":
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-4"):
                ui.label("").classes("ptz-proj-timer text-red-700").bind_text_from(clock, "text")
                ready = sum(1 for t in st["teams"].values() if t.get("ready"))
                with ui.column().classes("gap-1 items-end"):
                    ui.label(tr("{0} von {1} Teams fertig", ready, len(st["teams"]))).classes("text-3xl font-bold")
            team_chips(True)
            rules.stage_banner(cfg, s, goals=False)
            rules.stage_goals(cfg, s)
        elif ph == "resolving":
            with ui.row().classes("items-center gap-4 mt-8"):
                ui.spinner(size="xl")
                ui.label(tr("Das Jahr wird simuliert …")).classes("text-4xl font-bold")
            ui.label("").classes("text-2xl ptz-muted").bind_text_from(clock, "progress")
        elif ph in ("results", "finished"):
            s_res = last_result_stage(st)
            if s_res is None:
                ui.label(tr("Keine Ergebnisse.")).classes("text-2xl")
                return
            with ui.row().classes("items-center gap-3"):
                ui.label(tr("Ergebnisse Stufe {0}", s_res + 1) if ph == "results" else tr("Endstand")).classes(
                    "text-3xl font-extrabold")
                ui.button(tr("Ereignisse zeigen"), icon="bolt", on_click=lambda: show_events(s_res)).props("outline")
                if replay_on():
                    ui.button(tr("Woche abspielen"), icon="play_circle", on_click=lambda: play_week(s_res)).props(
                        "outline")
            with ui.card().classes("w-full ptz-card bg-amber-50"):
                ui.label(tr("Ereignisse Stufe {0}: ", s_res + 1) + core.describe_luck(st["luck"][s_res])).classes("text-xl")
            lb = core.leaderboard(st)
            if ph == "finished":
                podium(lb)
            ui.label(tr("Rangliste (alle bisherigen Stufen)")).classes("ptz-h2")
            ranking_table(st, lb)
            if ph == "results" and s_res + 1 < cfg["stages"]:
                rules.stage_goals(cfg, s_res + 1, tr("Nächste Stufe {0} ({1}): Ziele", s_res + 2, STAGE_LABELS[s_res + 1]))
            if ph == "finished":
                debrief(st)
            stage_charts(st, s_res, table=False)

    clock = {"text": "", "progress": ""}

    def tick():
        clock["text"] = timer_text(st)[0]
        if st["phase"] == "resolving":
            done, tot = rt.resolve_progress
            clock["progress"] = tr("{0} von {1} Teams berechnet", done, tot) if tot else ""
        key = view_key()
        if key != state["key"]:
            state["key"] = key
            main.refresh()
            s_res = last_result_stage(st)
            if st["phase"] in ("results", "finished") and s_res is not None and s_res not in state["popup_shown"]:
                state["popup_shown"].add(s_res)
                show_events(s_res)
        stage, n = rt.replay_request
        if n != state["replay_seen"]:   # the game master pressed "Woche auf dem Beamer abspielen"
            state["replay_seen"] = n
            if stage is not None and replay_on():
                play_week(stage, autoplay=True)

    with ui.column().classes("w-full max-w-7xl mx-auto p-4 gap-3 ptz-proj"):
        main()
    dialog_host = ui.element("div")   # stable parent for the pop-up (main() is rebuilt when the game moves on)
    state["key"] = view_key()
    tick()
    ui.timer(1.0, tick)
