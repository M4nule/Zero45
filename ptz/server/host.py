# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Host (game leader) pages: settings window, lobby with QR code, stage control, dashboard."""
from __future__ import annotations

import asyncio
import copy
import csv
import io
import math
import re
import time
from pathlib import Path

import yaml
from nicegui import ui

from ptz.game import core
from ptz.server import projector, runtime
from ptz.engine.model import assumptions, demand_total_twh
from ptz.server import rules
from ptz.server.player import PHASE_DE, STAGE_LABELS, team_link_dialog, team_link_url
from ptz.server.theme import CSS, SEP, de, qr_svg
from ptz.i18n import tr

HOST_CSS = "<style>.ptz-host { font-size: 18px; } .ptz-host .q-table td, .ptz-host .q-table th { font-size: 1.05rem; }</style>"

PRESETS = Path(__file__).resolve().parents[2] / "presets"


def safe_preset_name(name: str) -> str:
    """Only letters, digits, space, - and _ (no path separators or dots)."""
    return re.sub(r"[^\w \-]", "", name or "", flags=re.UNICODE).strip()[:40]


def csv_cell(v):
    """Neutralise spreadsheet formulas in text cells (CSV injection via team names)."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


# presets that come with the game (read-only; the game master's own presets are in PRESETS)
BUILTIN_PRESETS = Path(__file__).resolve().parents[1] / "config" / "presets"
BUILTIN_LABELS = {"1_workshop_90": "Workshop 90 Min. (1. Runde)", "2_round_2": "2. Runde / erfahrene Gruppen"}


def list_presets() -> dict[str, Path]:
    PRESETS.mkdir(exist_ok=True)
    return {p.stem: p for p in sorted(PRESETS.glob("*.yaml"))}


def builtin_presets() -> dict[str, Path]:
    return {f"builtin:{p.stem}": p for p in sorted(BUILTIN_PRESETS.glob("*.yaml"))}


def preset_options() -> dict[str, str]:
    """Select options: Standard, the built-in presets (translated), then the game master's own presets."""
    opts = {"Standard": tr("Standard")}
    for key, p in builtin_presets().items():
        opts[key] = tr(BUILTIN_LABELS.get(p.stem, p.stem))
    opts.update({k: k for k in list_presets()})
    return opts


# ----------------------------------------------------------------------------- settings window
def settings_form(on_create, solo: bool = False):
    cfg = copy.deepcopy(core.default_config())
    holder = {"cfg": cfg, "bad": set(), "preset": "Standard"}   # bad: threshold fields that are not 5 numbers

    @ui.refreshable
    def form():
        c = holder["cfg"]
        ui.label(tr("Spiel-Einstellungen")).classes("text-xl font-bold")
        with ui.row().classes("items-end gap-2"):
            presets = {**builtin_presets(), **list_presets()}
            options = preset_options()
            sel = ui.select(options, value=holder["preset"] if holder["preset"] in options else "Standard",
                            label=tr("Vorlage laden")).classes("w-72")

            def load_preset():
                if sel.value == "Standard" or sel.value not in presets:
                    holder["cfg"] = copy.deepcopy(core.default_config())
                else:
                    cfg = {**copy.deepcopy(core.default_config()),
                           **(yaml.safe_load(presets[sel.value].read_text(encoding="utf-8")) or {})}
                    if not core.thresholds_ok(cfg):
                        ui.notify(tr("Vorlage „{0}“ nicht geladen: Jede Punkteschwelle braucht genau 5 Werte.",
                                     options[sel.value]), type="warning")
                        return
                    holder["cfg"] = cfg
                holder["preset"] = sel.value
                holder["bad"].clear()
                form.refresh()
            ui.button(tr("Laden"), on_click=load_preset).props("outline dense")

        with ui.expansion(tr("Ablauf"), icon="schedule", value=True).classes("w-full"):
            with ui.row().classes("gap-2 flex-wrap"):
                for i in range(c["stages"]):
                    ui.number(tr("Timer Stufe {0} (Min., 0 = aus)", i + 1), value=c["timer_minutes"][i], min=0, max=120,
                              on_change=lambda e, i=i: c["timer_minutes"].__setitem__(i, int(e.value or 0))).classes("w-40")
            with ui.row().classes("gap-2 flex-wrap"):
                ui.number(tr("Simulationen pro Stufe"), value=c["simulations_per_stage"], min=0, max=50,
                          on_change=lambda e: e.value is not None and c.update(simulations_per_stage=int(e.value))).classes("w-48")
                ui.number(tr("Max. Teams"), value=c["max_teams"], min=1, max=50,
                          on_change=lambda e: c.update(max_teams=int(e.value or 1))).classes("w-32")
                ui.number(tr("Zufalls-Seed (leer = zufällig)"), value=c.get("seed"),
                          on_change=lambda e: c.update(seed=int(e.value) if e.value not in (None, "") else None)).classes("w-56")
                ui.switch(tr("Woche abspielen (Beamer)"), value=c.get("projector_replay", False),
                          on_change=lambda e: c.update(projector_replay=e.value)).tooltip(
                    tr("Nach jeder Stufe kann die Spielleitung die Woche mit der Katastrophe (oder die schwierigste "
                       "Woche) auf dem Beamer abspielen. Aus: kein Knopf, keine Wiedergabe."))
        with ui.expansion(tr("Budget & Token"), icon="savings").classes("w-full"):
            with ui.row().classes("gap-2 flex-wrap"):
                ui.number(tr("Wert eines Bau-Tokens (Mrd. €)"), value=c["token_value_bn"], min=1, max=100, step=1,
                          on_change=lambda e: c.update(token_value_bn=float(e.value or 10))).classes("w-56")
                for i in range(c["stages"]):
                    ui.number(tr("Bau-Token Stufe {0}", i + 1), value=c["build_tokens"][i], min=0, max=100,
                              on_change=lambda e, i=i: c["build_tokens"].__setitem__(i, int(e.value or 0))).classes("w-36")
            with ui.row().classes("gap-2 flex-wrap"):
                ui.number(tr("Max. Kredit-Token pro Stufe"), value=c["max_borrow_tokens"], min=0, max=20,
                          on_change=lambda e: c.update(max_borrow_tokens=int(e.value or 0))).classes("w-56")
                ui.number(tr("Einfluss-Token zu Beginn"), value=c["influence_tokens_start"], min=0, max=4,
                          on_change=lambda e: c.update(influence_tokens_start=int(e.value or 0))).classes("w-48")
        with ui.expansion(tr("Zufall & Ereignisse"), icon="casino").classes("w-full"):
            with ui.row().classes("gap-2 flex-wrap items-center"):
                wp = c.setdefault("weather_probabilities", {"normal": 0.6, "hard": 0.3, "extreme": 0.1})

                def set_wp(key, v):
                    wp[key] = float(v or 0)
                    wp["normal"] = max(0.0, 1.0 - wp["hard"] - wp["extreme"])
                ui.number(tr("Wahrsch. schwieriges Jahr (1995)"), value=wp["hard"], min=0, max=1, step=0.05,
                          on_change=lambda e: set_wp("hard", e.value)).classes("w-60")
                ui.number(tr("Wahrsch. extremer Winter (2009)"), value=wp["extreme"], min=0, max=1, step=0.05,
                          on_change=lambda e: set_wp("extreme", e.value)).classes("w-60")
                ui.number(tr("Nachfrageschock (Std.-Abw.)"), value=c["demand_shock_sd"], min=0, max=0.1, step=0.01,
                          on_change=lambda e: c.update(demand_shock_sd=float(e.value or 0))).classes("w-56")
                ui.switch(tr("Katastrophen"), value=c["disasters_enabled"],
                          on_change=lambda e: c.update(disasters_enabled=e.value))
                ui.switch(tr("Gesellschaftliche Gegenreaktionen"), value=c["backlash_enabled"],
                          on_change=lambda e: c.update(backlash_enabled=e.value))
            with ui.row().classes("gap-2 flex-wrap"):
                for i in range(c["stages"]):
                    ui.number(tr("Katastrophe Stufe {0}", i + 1), value=c["disaster_probability"][i], min=0, max=1, step=0.05,
                              on_change=lambda e, i=i: c["disaster_probability"].__setitem__(i, float(e.value or 0))).classes("w-40")
        with ui.expansion(tr("Punkteschwellen (Fortgeschritten)"), icon="tune").classes("w-full"):
            ui.label(tr("Werte für 5, 4, 3, 2, 1 Punkte, kommagetrennt.")).classes("ptz-muted")
            bad = holder["bad"]
            ui.input(tr("Versorgungslücke (Stunden)"), value=", ".join(map(str, c["lole_thresholds"])), validation=_list_error,
                     on_change=lambda e: _set_list(c, "lole_thresholds", e.value, bad)).classes("w-96")
            for i in range(c["stages"]):
                with ui.row().classes("gap-2"):
                    ui.input(tr("CO₂-frei % Stufe {0}", i + 1), value=", ".join(map(str, c["clean_thresholds"][i])), validation=_list_error,
                             on_change=lambda e, i=i: _set_list(c["clean_thresholds"], i, e.value, bad)).classes("w-64")
                    if c.get("co2_mt_thresholds"):
                        ui.input(tr("CO₂ Mt Stufe {0}", i + 1), value=", ".join(map(str, c["co2_mt_thresholds"][i])), validation=_list_error,
                                 on_change=lambda e, i=i: _set_list(c["co2_mt_thresholds"], i, e.value, bad)).classes("w-64")
                    ui.input(tr("Kosten €/MWh Stufe {0}", i + 1), value=", ".join(map(str, c["cost_thresholds"][i])), validation=_list_error,
                             on_change=lambda e, i=i: _set_list(c["cost_thresholds"], i, e.value, bad)).classes("w-72")
        with ui.row().classes("items-end gap-2 mt-2"):
            name = ui.input(tr("Als Vorlage speichern unter")).classes("w-56")

            def save_preset():
                if not thresholds_valid():
                    return
                nm = safe_preset_name(name.value)
                if not nm:
                    ui.notify(tr("Bitte einen Namen eingeben (Buchstaben, Ziffern, Leerzeichen, - und _)"), type="warning")
                    return
                PRESETS.mkdir(exist_ok=True)
                (PRESETS / f"{nm}.yaml").write_text(yaml.safe_dump(holder["cfg"], allow_unicode=True), encoding="utf-8")
                ui.notify(tr("Vorlage „{0}“ gespeichert", nm), type="positive")
            ui.button(tr("Speichern"), on_click=save_preset).props("outline dense")
        ui.button(tr("Einzelspiel starten") if solo else tr("Spiel erstellen"),
                  on_click=lambda: thresholds_valid() and on_create(holder["cfg"])).props("color=primary size=lg").classes("mt-4")

    def thresholds_valid() -> bool:
        """Do not start a game (or save a preset) while a threshold field shows something other than 5 numbers."""
        if holder["bad"] or not core.thresholds_ok(holder["cfg"]):
            ui.notify(tr("Bitte die rot markierten Punkteschwellen korrigieren: Jede braucht genau 5 Werte."), type="warning")
            return False
        return True

    form()


def _parse_list(text) -> tuple[list[float] | None, str | None]:
    """Threshold field -> (exactly 5 numbers, None) or (None, error message)."""
    try:
        values = [float(x) for x in str(text).replace(";", ",").split(",") if x.strip()]
    except ValueError:
        return None, tr("Bitte nur Zahlen, durch Kommas getrennt")
    if not all(math.isfinite(v) for v in values):   # float() also accepts "nan" and "inf"
        return None, tr("Bitte nur Zahlen, durch Kommas getrennt")
    if len(values) != 5:
        return None, tr("Bitte genau 5 Werte angeben (für 5, 4, 3, 2, 1 Punkte).")
    return values, None


def _list_error(text) -> str | None:
    """Validation of a threshold field: the message is shown in red under the field while typing."""
    return _parse_list(text)[1]


def _set_list(target, key, text, bad: set):
    """Store the thresholds only when the field holds exactly 5 numbers; remember invalid fields (blocks game start)."""
    values, err = _parse_list(text)
    if err:
        bad.add((id(target), key))
        return
    bad.discard((id(target), key))
    target[key] = values


def system_check_row(teams_now=None, teams_max=12):
    """Button "Systemcheck": measures a stage calculation on this computer and estimates how long a stage takes."""
    async def run():
        btn.props("loading")
        out.set_text(tr("Testrechnung läuft … (ca. 10–30 Sekunden)"))
        try:
            info = await runtime.system_check()
        except Exception as e:  # noqa: BLE001
            out.set_text(tr("Systemcheck fehlgeschlagen: {0}", e))
            return
        finally:
            btn.props(remove="loading")
        now = teams_now() if teams_now else 0
        lines = [tr("Testrechnung (Stufe 4, extremer Winter): {0} gleichzeitig in {1} s.", info["workers"],
                    de(info["batch_s"], 0))]
        counts = sorted({c for c in (now, teams_max) if c})
        lines.append(tr("Geschätzte Rechenzeit pro Stufe: ") + ", ".join(
            tr("{0} Teams ≈ {1} s", c, de(runtime.stage_seconds(info, c), 0)) for c in counts))
        mem = tr(" | freier Arbeitsspeicher: {0} von {1} GB", de(info["free_gb"]), de(info["total_gb"], 0)) \
            if "free_gb" in info else ""
        lines.append(tr("Rechenprozesse: {0} | Prozessorkerne: {1}", info["workers"], info["cores"]) + mem)
        if runtime.stage_seconds(info, max(counts)) > 120:
            lines.append(tr("Das ist lang. Weniger Teams, oder – wenn genug Arbeitsspeicher frei ist (etwa 1,3 GB pro "
                            "Prozess) – beim Start mehr Rechenprozesse wählen: -Workers N (Windows) bzw. --workers N."))
        out.set_text("\n".join(lines))
    with ui.row().classes("items-start gap-3"):
        btn = ui.button(tr("Systemcheck"), icon="speed", on_click=run).props("outline").tooltip(
            tr("Misst auf diesem Rechner, wie lange die Berechnung einer Stufe dauert."))
        out = ui.label("").classes("ptz-muted whitespace-pre-line")


# ----------------------------------------------------------------------------- dashboard
def build_host(rt: runtime.Runtime, join_urls: list[str]):
    st = rt.state
    cfg = st["cfg"]
    ui.add_head_html(CSS)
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
                    with dialog_host, ui.dialog() as dlg, ui.card().classes("ptz-card max-w-lg"):
                        ui.label(tr("Bauphase wirklich beenden?")).classes("ptz-h2").style("margin-top:0")
                        ui.label(tr("{0} von {1} Teams haben noch nicht „Fertig“ gemeldet: {2}", len(waiting),
                                    len(st["teams"]), ", ".join(waiting))).classes("text-base")
                        ui.label(tr("Ihre Pläne werden so berechnet, wie sie gerade sind. Das lässt sich nicht rückgängig "
                                    "machen.")).classes("ptz-muted")

                        async def yes():
                            dlg.close()
                            await close_now()
                        with ui.row().classes("w-full justify-end gap-2 mt-2"):
                            ui.button(tr("Abbrechen"), on_click=dlg.close).props("flat")
                            ui.button(tr("Trotzdem beenden"), on_click=yes).props("color=positive unelevated")
                    dlg.open()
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
            with dialog_host, ui.dialog() as dlg, ui.card():   # not inside the table: it is rebuilt every second
                ui.label(tr("Team „{0}“ endgültig entfernen?", t['name']))
                with ui.row():
                    def yes():
                        core.remove_team(st, t["id"])
                        rt.touch()
                        dlg.close()
                        refresh()
                    ui.button(tr("Entfernen"), on_click=yes).props("color=negative")
                    ui.button(tr("Abbrechen"), on_click=dlg.close).props("flat")
            dlg.open()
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
        projector.results_content(st)
        if st["phase"] == "finished":
            projector.debrief(st)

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

    def refresh():
        seen["v"] = rt.version
        top.refresh()
        controls.refresh()
        lobby_box.refresh()
        teams_box.refresh()
        results_box.refresh()

    def tick():
        if st["phase"] == "build" and st.get("timer_end"):
            rest = int(st["timer_end"] - time.time())
            timer.text = f"⏱ {rest // 60}:{rest % 60:02d}" if rest > 0 else tr("⏱ Zeit um")
            timer.classes(add="ptz-blink" if 0 < rest <= 120 else "", remove="" if 0 < rest <= 120 else "ptz-blink")
        else:
            timer.text = ""
        if seen["v"] != rt.version:
            seen["v"] = rt.version
            controls.refresh()
            teams_box.refresh()
            if st["phase"] in ("results", "finished", "lobby"):
                top.refresh()
                lobby_box.refresh()
                results_box.refresh()

    with ui.column().classes("w-full max-w-7xl mx-auto p-3 gap-3 ptz-host"):
        top()
        timer = ui.label("").classes("text-4xl font-bold text-red-700")
        controls()
        lobby_box()
        sims_all()
        teams_limit()
        system_check_row(lambda: len(st["teams"]), cfg["max_teams"])
        teams_box()
        results_box()
    dialog_host = ui.element("div")   # stable parent for dialogs (the boxes above are rebuilt when something changes)
    seen["v"] = rt.version
    ui.timer(1.0, tick)
