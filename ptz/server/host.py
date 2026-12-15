# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Game master page of a running game (/host): lobby with QR code, stage control, team list, results.

The settings for a new game are in settings.py, the results of all teams in standings.py."""
from __future__ import annotations

import asyncio
import csv
import io
import time

from nicegui import ui

from ptz.engine.model import assumptions, demand_total_twh
from ptz.game import core
from ptz.i18n import tr
from ptz.server import rules, runtime, standings
from ptz.server.facilitator import facilitator_card
from ptz.server.settings import system_check_row
from ptz.server.theme import PHASE_DE, SEP, STAGE_LABELS, de, qr_svg
from ptz.server.widgets import ask, show_timer, team_link_dialog, team_link_url

HOST_CSS = "<style>.ptz-host { font-size: 18px; } .ptz-host .q-table td, .ptz-host .q-table th { font-size: 1.05rem; }</style>"


def csv_cell(v):
    """Neutralise spreadsheet formulas in text cells (CSV injection via team names)."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


# ----------------------------------------------------------------------------- dashboard
def build_host(rt: runtime.Runtime, join_urls: list[str]):
    st = rt.state
    cfg = st["cfg"]
    ui.add_head_html(HOST_CSS)
    seen = {"v": None}

    @ui.refreshable
    def top():
        s = st["stage"]
        with ui.card().classes("w-full ptz-card bg-blue-50"):
            with ui.row().classes("w-full items-center justify-between flex-wrap"):
                with ui.column().classes("gap-0"):
                    ui.label(tr("⚡ Zero45 – Energiewende")).classes("text-2xl font-extrabold")
                    ui.label(tr("Stufe {0}/{1}{2}{3}{4}{5}", s + 1, cfg['stages'], SEP, STAGE_LABELS[s], SEP, PHASE_DE[st['phase']])).classes(
                        "text-xl")
                    year = core.stage_years()[s]
                    a = assumptions()
                    ui.label(tr("Annahmen {0}: Verbrauch {1} TWh{2}CO₂-Preis {3} €/t{4}Erdgas {5} €/MWh", year, de(demand_total_twh(year), 0), SEP, de(a['prices']['co2'][year], 0), SEP, de(a['prices']['natural_gas'][year]))
                             ).classes("ptz-sub")
                with ui.column().classes("items-center gap-1"):
                    ui.label(tr("Spiel-PIN")).classes("ptz-muted")
                    ui.label(st["pin"]).classes("text-5xl font-extrabold tracking-widest")
                    ui.button(tr("Beamer-Ansicht"), icon="cast",
                              on_click=lambda: ui.navigate.to("/beamer", new_tab=True)).props("outline dense").tooltip(
                        tr("Öffnet in einem neuen Tab, was alle sehen dürfen (ohne Team-Links und Steuerung) – "
                           "dieses Fenster auf den Beamer ziehen."))

                    def set_replay(e):
                        cfg["projector_replay"] = bool(e.value)
                        rt.touch()
                        controls.refresh()
                    ui.switch(tr("Woche abspielen"), value=cfg.get("projector_replay", False),
                              on_change=set_replay).props("dense").tooltip(
                        tr("Nach jeder Stufe die Woche mit der Katastrophe (oder die schwierigste Woche) auf dem "
                           "Beamer abspielen können."))
            rules.stage_timeline(cfg, s)
        if st["phase"] in ("lobby", "build"):
            rules.stage_banner(cfg, s)


    @ui.refreshable
    def controls():
        ph = st["phase"]
        with ui.row().classes("gap-2 items-center flex-wrap"):
            if ph == "lobby":
                def start_first():
                    if st["phase"] != "lobby":   # second host tab / double click: already started
                        return refresh()
                    core.start_stage(st)
                    rt.touch()
                    refresh()
                ui.button(tr("Stufe 1 starten"), on_click=start_first).props(
                    "color=primary size=lg" + ("" if st["teams"] else " disable"))
                if not st["teams"]:
                    ui.label(tr("Warte auf Teams …")).classes("ptz-muted")
            elif ph == "build":
                async def close_now():
                    btn.props("loading")
                    await rt.close_and_resolve()
                    refresh()

                async def close():
                    """One accidental click would calculate everyone's half-finished plans: ask while teams are not
                    ready (with all teams ready, end at once)."""
                    if st["phase"] != "build":   # second host tab / double click
                        return refresh()
                    waiting = [t["name"] for t in st["teams"].values() if not t.get("ready")]
                    if not waiting:
                        return await close_now()
                    ask(tr("Bauphase wirklich beenden?"), close_now, tr("Trotzdem beenden"), container=dialog_host,
                        text=[tr("{0} von {1} Teams haben noch nicht „Fertig“ gemeldet: {2}", len(waiting),
                                 len(st["teams"]), ", ".join(waiting)),
                              tr("Ihre Pläne werden so berechnet, wie sie gerade sind. Das lässt sich nicht rückgängig "
                                 "machen.")])
                btn = ui.button(tr("Bauphase beenden & Jahr simulieren"), on_click=close).props("color=positive size=lg")

                def add_time(m):
                    if m < 0 and not st.get("timer_end"):
                        return
                    # never below "now": shortening ends at 0:00 ("time is up"), the host still ends the phase
                    st["timer_end"] = max(max(st.get("timer_end") or time.time(), time.time()) + m * 60, time.time())
                    rt.touch()
                no_timer = "" if st.get("timer_end") else " disable"
                ui.button(tr("−5 Min."), on_click=lambda: add_time(-5)).props("outline" + no_timer)
                ui.button(tr("−2 Min."), on_click=lambda: add_time(-2)).props("outline" + no_timer)
                ui.button(tr("+2 Min."), on_click=lambda: add_time(2)).props("outline")
                ui.button(tr("+5 Min."), on_click=lambda: add_time(5)).props("outline")
            elif ph == "resolving":
                done, tot = rt.resolve_progress
                ui.spinner(size="lg")
                ui.label(tr("Berechne Stufe … {0}/{1} Teams", done, tot)).classes("text-lg")
            elif ph == "results" and rt.lock.locked():   # failed teams are being calculated again
                done, tot = rt.resolve_progress
                ui.spinner(size="lg")
                ui.label(tr("Berechne Stufe … {0}/{1} Teams", done, tot)).classes("text-lg")
            elif ph == "results":
                last = st["stage"] >= cfg["stages"] - 1
                failed = rt.failed_teams()

                def nxt():
                    if st["phase"] != "results" or rt.lock.locked():   # second host tab / double click / retry running
                        return refresh()
                    core.next_stage(st)
                    rt.touch()
                    refresh()

                async def retry():
                    job = asyncio.create_task(rt.retry_failed())
                    await asyncio.sleep(0)   # let the job take the lock, so the controls show the progress
                    refresh()
                    await job
                    refresh()
                if failed:
                    names = ", ".join(st["teams"][t]["name"] for t in failed)
                    ui.button(tr("Fehlgeschlagene Teams neu berechnen ({0})", len(failed)), icon="refresh",
                                          on_click=retry).props("color=negative size=lg")
                    ui.label(tr("Berechnung fehlgeschlagen: {0}. Ohne Neuberechnung bekommen diese Teams für die Stufe keine Punkte.", names)
                             ).classes("text-red-700")
                ui.button(tr("Spiel beenden & Siegerehrung") if last else tr("Stufe {0} starten", st['stage'] + 2),
                          on_click=nxt).props("color=primary size=lg" + (" outline" if failed else ""))
                if cfg.get("projector_replay"):
                    def replay():
                        rt.replay_request = (st["stage"], rt.replay_request[1] + 1)
                        ui.notify(tr("Die Beamer-Ansicht spielt die Woche ab (Tab „Beamer-Ansicht“ muss offen sein)."))
                    ui.button(tr("Woche auf dem Beamer abspielen"), icon="play_circle", on_click=replay).props(
                        "outline size=lg")
            elif ph == "finished":
                ui.label(tr("🏆 Spiel beendet")).classes("text-xl font-bold")
            if ph != "finished":
                closed = st.get("join_closed", False)

                def toggle_join():
                    st["join_closed"] = not st.get("join_closed", False)
                    rt.touch()
                    refresh()
                ui.button(tr("Beitritt öffnen") if closed else tr("Beitritt schließen"),
                          icon="lock_open" if closed else "lock", on_click=toggle_join).props("outline").tooltip(
                    tr("Neue Teams können beitreten.") if closed else tr("Danach können keine neuen Teams beitreten. Angemeldete Teams spielen weiter."))
            ui.button(tr("Regeln zeigen"), icon="menu_book",
                      on_click=lambda: ui.navigate.to(f"/regeln?pin={st['pin']}", new_tab=True)).props("outline")
            ui.button(tr("Ergebnisse als CSV"), icon="download", on_click=export_csv).props("flat")

    @ui.refreshable
    def lobby_box():
        if st["phase"] != "lobby" and st["stage"] > 0:   # later stages: only a short line for teams joining late
            if join_urls and st["phase"] != "finished" and not st.get("join_closed"):
                ui.label(f"{tr('Beitreten')}: {join_urls[0]}/join{SEP}PIN {st['pin']}").classes("ptz-muted")
            return
        with ui.card().classes("w-full ptz-card"):
            with ui.row().classes("items-center gap-6 flex-wrap"):
                url = f"{join_urls[0]}/join?pin={st['pin']}" if join_urls else f"/join?pin={st['pin']}"
                ui.html(qr_svg(url)).classes("w-56 h-56")
                with ui.column():
                    if st.get("join_closed"):
                        ui.label(tr("Beitritt geschlossen")).classes("text-lg font-bold text-red-700")
                    ui.label(tr("Beitreten: QR-Code scannen oder Adresse öffnen")).classes("text-lg font-bold")
                    for u in join_urls:
                        ui.label(f"{u}/join{SEP}PIN {st['pin']}").classes("text-2xl font-mono")

    @ui.refreshable
    def teams_box():
        rows = []
        for t in st["teams"].values():
            limit = cfg["simulations_per_stage"] + t.get("sims_extra", 0)
            ips = rt.device_ips(t["id"]) or ([rt.ips[t["id"]]] if t["id"] in rt.ips else [])
            rows.append({"id": t["id"], "name": t["name"], "ip": ", ".join(ips), "devices": rt.device_count(t["id"]),
                         "status": tr(t["status"]) + (" ✔" if t.get("ready") else ""),
                         "sims": f"{t['sims_used']}/{limit}",
                         "token": core.tokens_left(st, t["id"]) if st["phase"] == "build" else "",
                         "punkte": core.total_points(t)})
        ui.label(tr("Teams ({0})", len(rows))).classes("text-lg font-bold")
        cols = [{"name": "name", "label": tr("Team"), "field": "name", "align": "left"},
                {"name": "devices", "label": tr("Geräte"), "field": "devices"},
                {"name": "status", "label": tr("Status"), "field": "status"},
                {"name": "token", "label": tr("Token übrig"), "field": "token"},
                {"name": "sims", "label": tr("Simulationen"), "field": "sims"},
                {"name": "punkte", "label": tr("Punkte"), "field": "punkte"}]
        tbl = ui.table(rows=rows, columns=cols, row_key="id").props(f'no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")
        tbl.add_slot("body-cell-devices", """
            <q-td :props="props" :title="props.row.ip">{{ props.value }}</q-td>""")   # hover: device addresses
        tbl.add_slot("body-cell-sims", """
            <q-td :props="props">
              <q-btn dense flat size="sm" icon="remove" @click="$parent.$emit('fewer', props.row.id)" title="MINUS"/>
              {{ props.value }}
              <q-btn dense flat size="sm" icon="add" @click="$parent.$emit('extra', props.row.id)" title="TITLE"/>
            </q-td>""".replace("TITLE", tr("+1 Simulation")).replace("MINUS", tr("−1 Simulation")))
        tbl.add_slot("body-cell-name", """
            <q-td :props="props" :title="props.row.ip">{{ props.value }}
              <q-btn dense flat size="sm" icon="devices" color="grey" @click="$parent.$emit('link', props.row.id)"
                     title="LINK"/>
              <q-btn dense flat size="sm" icon="delete" color="grey" @click="$parent.$emit('remove', props.row.id)"
                     title="TITLE"/>
            </q-td>""".replace("TITLE", tr("Team entfernen")).replace("LINK", tr("Gerät für dieses Team verbinden")))

        def link(e):
            t = st["teams"].get(e.args)
            if not t:
                return
            base = join_urls[0] if join_urls else ""

            def reset():
                if t["id"] in st["teams"]:
                    core.reset_team_access(st, t["id"])
                    rt.touch()
                    ui.notify(tr("Neuer Link und Code für „{0}“ – alle Geräte des Teams wurden abgemeldet.", t["name"]),
                              type="positive")
                    link(e)   # show the new code at once
            team_link_dialog(dialog_host, team_link_url(base, st["pin"], t["id"], t["secret"]), t["name"],
                             core.team_short_code(st, t["id"]), f"{base}/join", st["pin"], for_host=True, on_reset=reset)
            rt.touch()
        tbl.on("link", link)

        def remove(e):
            t = st["teams"].get(e.args)
            if not t:
                return
            if st["phase"] == "resolving":
                ui.notify(tr("Während der Berechnung nicht möglich."), type="warning")
                return
            def yes():
                if t["id"] in st["teams"] and st["phase"] != "resolving":
                    core.remove_team(st, t["id"])
                    rt.touch()
                refresh()
            # in dialog_host, not inside the table: the table is rebuilt every second
            ask(tr("Team „{0}“ endgültig entfernen?", t['name']), yes, tr("Entfernen"), container=dialog_host,
                danger=True, width="max-w-md")
        tbl.on("remove", remove)

        def extra(e):
            t = st["teams"].get(e.args)
            if t:
                t["sims_extra"] = t.get("sims_extra", 0) + 1
                rt.touch()
                teams_box.refresh()
        tbl.on("extra", extra)

        def fewer(e):
            t = st["teams"].get(e.args)
            if not t:
                return
            if cfg["simulations_per_stage"] + t.get("sims_extra", 0) <= t["sims_used"]:
                ui.notify(tr("Bereits genutzte Simulationen lassen sich nicht abziehen."), type="warning")
                return
            t["sims_extra"] = t.get("sims_extra", 0) - 1
            rt.touch()
            teams_box.refresh()
        tbl.on("fewer", fewer)

    def sims_all():
        """Limit for all teams; kept outside teams_box so typing is not interrupted by table refreshes."""
        def apply(e):
            if e.value is None:
                return
            cfg["simulations_per_stage"] = max(0, int(e.value))
            rt.touch()
            teams_box.refresh()
        with ui.row().classes("items-center gap-1"):
            ui.label(tr("Simulationen pro Stufe für alle Teams:")).classes("font-bold")
            ui.button(icon="remove", on_click=lambda: num.set_value(max(0, int(num.value or 0) - 1))).props(
                "dense flat round")
            num = ui.number(value=cfg["simulations_per_stage"], min=0, max=50, step=1, on_change=apply).props(
                "dense outlined").classes("w-20")
            ui.button(icon="add", on_click=lambda: num.set_value(min(50, int(num.value or 0) + 1))).props(
                "dense flat round")
            ui.label(tr("Gilt sofort und für die weiteren Stufen. +/− in der Tabelle: nur dieses Team, nur diese Stufe."
                        )).classes("ptz-muted")

    def teams_limit():
        """Max. number of teams, changeable during the game. Below the number of teams: nobody is removed, only
        new teams cannot join."""
        def apply(e):
            if e.value is None:
                return
            cfg["max_teams"] = max(1, min(50, int(e.value)))
            rt.touch()
        if st["phase"] == "finished":
            return
        with ui.row().classes("items-center gap-1"):
            ui.label(tr("Max. Teams:")).classes("font-bold")
            ui.button(icon="remove", on_click=lambda: num.set_value(max(1, int(num.value or 1) - 1))).props(
                "dense flat round")
            num = ui.number(value=cfg["max_teams"], min=1, max=50, step=1, on_change=apply).props(
                "dense outlined").classes("w-20")
            ui.button(icon="add", on_click=lambda: num.set_value(min(50, int(num.value or 1) + 1))).props(
                "dense flat round")
            ui.label(tr("Gilt sofort. Weniger als angemeldet entfernt niemanden – es kommen nur keine neuen Teams dazu."
                        )).classes("ptz-muted")

    @ui.refreshable
    def results_box():
        standings.results_content(st)
        if st["phase"] == "finished":
            standings.debrief(st)

    def export_csv():
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow([tr("Team"), tr("Stufe"), tr("Jahr"), tr("Punkte Versorgung"), tr("Punkte Klimaschutz"), tr("davon Anteil"), tr("davon Ausstoß"),
                    tr("Punkte Kosten"), tr("Lücken-Stunden"),
                    tr("CO2-frei %"), tr("Erzeugungs- und Speicherkosten €/MWh"), tr("CO2 Mt"), tr("g CO2/kWh"), tr("g CO2/kWh mit Import-CO2"), tr("Gegenreaktion")])
        for t in st["teams"].values():
            for h in t["history"]:
                w.writerow([csv_cell(x) for x in
                            [t["name"], h["stage"] + 1, h["year"], h["points"]["reliability"], h["points"]["clean"],
                             h.get("clean_detail", {}).get("share", ""), h.get("clean_detail", {}).get("co2", ""),
                             h["points"]["cost"], h["summary"]["lole_hours"], h["summary"]["clean_share"],
                             h["cost"]["eur_per_mwh"], h["summary"]["co2_mt"], round(core.co2_intensity(h["summary"])), round(core.co2_intensity_with_imports(h["summary"])),
                             " ".join(h["backlash"])]])
        ui.download.content(buf.getvalue().encode("utf-8-sig"), f"zero45_{st['pin']}.csv")

    note_view = {"open": True}   # the facilitator card stays open or closed across redraws

    @ui.refreshable
    def notes_box():
        facilitator_card(st, note_view)

    def refresh():
        seen["v"] = rt.version
        top.refresh()
        controls.refresh()
        notes_box.refresh()
        lobby_box.refresh()
        teams_box.refresh()
        results_box.refresh()

    def tick():
        show_timer(timer, st)
        if seen["v"] != rt.version:
            seen["v"] = rt.version
            controls.refresh()
            notes_box.refresh()
            teams_box.refresh()
            if st["phase"] in ("results", "finished", "lobby"):
                top.refresh()
                lobby_box.refresh()
                results_box.refresh()

    with ui.column().classes("w-full max-w-7xl mx-auto p-3 gap-3 ptz-host"):
        top()
        timer = ui.label("").classes("text-4xl font-bold text-red-700")
        controls()
        notes_box()
        lobby_box()
        sims_all()
        teams_limit()
        system_check_row(lambda: len(st["teams"]), cfg["max_teams"])
        teams_box()
        results_box()
    dialog_host = ui.element("div")   # stable parent for dialogs (the boxes above are rebuilt when something changes)
    seen["v"] = rt.version
    ui.timer(1.0, tick)
