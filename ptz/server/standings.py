# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Results of all teams, shown on the game master page and the projector: events of the stage, podium, ranking,
comparison charts, and the debrief at the end of the game."""
from __future__ import annotations

import html

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server import charts
from ptz.server.theme import COST_LABEL, COST_NOTE, SEP, de, points_color


def last_result_stage(st: dict) -> int | None:
    stages = [h["stage"] for t in st["teams"].values() for h in t["history"]]
    return max(stages) if stages else None


def podium(lb: list[dict]):
    with ui.row().classes("w-full justify-center items-end gap-6 my-4"):
        for place, idx, h in [(2, 1, "h-24"), (1, 0, "h-36"), (3, 2, "h-16")]:
            if idx < len(lb):
                with ui.column().classes("items-center"):
                    ui.label(lb[idx]["name"]).classes("text-xl font-bold")
                    ui.label(tr("{0} Punkte", lb[idx]['total'])).classes("ptz-muted")
                    ui.element("div").classes(f"w-28 {h} bg-amber-400 rounded-t-lg flex items-center "
                                              "justify-center text-3xl font-bold").props(f'innerHTML="{place}."')


def ranking_table(st: dict, lb: list[dict]):
    cfg = st["cfg"]
    head = "".join(tr("<th>Stufe {0}</th>", i + 1) for i in range(cfg["stages"]))
    body_rows = []
    for place, r in enumerate(lb, 1):
        t = st["teams"][r["id"]]
        hist = {h["stage"]: h for h in t["history"]}
        cells = "".join(
            f'<td><span class="ptz-chip" style="background:{points_color(round(hist[i]["stage_points"] / 3)) if i in hist else "#d1d5db"};font-size:1rem">'
            f'{hist[i]["stage_points"] if i in hist else "–"}</span></td>' for i in range(cfg["stages"]))
        body_rows.append(f"<tr><td><b>{place}.</b> {html.escape(r['name'])}</td>{cells}"
                         f"<td><b style='font-size:1.2rem'>{r['total']}</b></td><td>{de(r['co2_gt'], 2)}</td></tr>")
    ui.html(tr("<table class=\"ptz-table\" style=\"font-size:1.1rem\"><thead><tr><th>Team</th>{0}<th>Gesamt</th><th>CO₂ Gt</th></tr></thead><tbody>{1}</tbody></table>", head, "".join(body_rows))).classes("w-full")


def keep_together():
    """Block that is not split between two printed pages: a heading with its chart or table (CSS in final.py)."""
    return ui.element("div").classes("ptz-keep w-full")


def stage_charts(st: dict, s_res: int, table: bool = True, title: str = ""):
    """Points per category, the stage in detail (table), generation mix and plant fleet of all teams."""
    lb = core.leaderboard(st)
    if table:
        cols = [{"name": k, "label": l, "field": k, "align": "left" if k == "name" else "right"} for k, l in
                [("name", tr("Team")), ("total", tr("Gesamt")), ("reliability", tr("Versorgung")), ("clean", tr("Klimaschutz")),
                 ("cost", tr("Kosten")), ("penalty", tr("Abzug")), ("co2_gt", tr("CO₂ Gt"))]
                if k != "penalty" or any(r["penalty"] for r in lb)]   # point deductions only in games before Dec 2026
    with keep_together():
        if title:
            ui.label(title).classes("ptz-h2 mt-4")
        ui.label(tr("Punkte je Kategorie")).classes("ptz-h3 mt-2")
        if table:
            ui.table(rows=[{**r, "co2_gt": de(r["co2_gt"], 2)} for r in lb], columns=cols, row_key="id").props(f'no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")
        ui.plotly(charts.as_plot(charts.points_bar(lb))).classes("w-full")
    teams, fleets, stage_rows = [], [], []
    for t in st["teams"].values():
        h = next((x for x in t["history"] if x["stage"] == s_res), None)
        if h:
            teams.append((t["name"], h["summary"]["generation_twh"]))
            fleets.append((t["name"], h.get("cap", {})))
            stage_rows.append({"name": t["name"], "pts": h["stage_points"], "lole": h["summary"]["lole_hours"],
                               "clean": de(h["summary"]["clean_share"]), "eur": de(h["cost"]["eur_per_mwh"], 0),
                               "co2": de(h["summary"]["co2_mt"]), "gkwh": de(core.co2_intensity(h["summary"]), 0),
                               "gkwh_imp": de(core.co2_intensity_with_imports(h["summary"]), 0),
                               "bl": ", ".join(core.LABELS[b] for b in h["backlash"])})
    cols2 = [{"name": k, "label": l, "field": k} for k, l in
             [("name", tr("Team")), ("pts", tr("Punkte")), ("lole", tr("Lücken-h")), ("clean", tr("CO₂-frei %")),
              ("eur", tr("€/MWh")), ("co2", tr("CO₂ Mt")), ("gkwh", tr("g CO₂/kWh")), ("gkwh_imp", tr("… mit Import-CO₂")),
              ("bl", tr("Protest"))]]
    with keep_together():
        ui.label(tr("Stufe {0} im Detail", s_res + 1)).classes("text-lg font-bold mt-2")
        ui.table(rows=stage_rows, columns=cols2, row_key="name").props(f'no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")
    ui.label(tr("€/MWh = {0} ({1}).{2}g CO₂/kWh: heute ~{3} (UBA {4}, wie dort ohne Importe).", tr(COST_LABEL), tr(COST_NOTE), SEP, core.CO2_INTENSITY_TODAY[1], core.CO2_INTENSITY_TODAY[0])).classes("ptz-sub")
    with keep_together():
        ui.label(tr("Strommix der Teams (TWh)")).classes("text-lg font-bold mt-2")
        ui.plotly(charts.as_plot(charts.mix_bar(teams))).classes("w-full")
    with keep_together():
        ui.label(tr("Kraftwerkspark der Teams (GW)")).classes("text-lg font-bold mt-2")
        ui.plotly(charts.as_plot(charts.fleet_bar(fleets))).classes("w-full")
        ui.label(tr("Installierte Leistung in dieser Stufe, inkl. Bestand. Fahrt mit der Maus über die Balken für die Werte; ein Klick auf die Legende blendet eine Technologie aus.")).classes("ptz-sub")


def results_content(st: dict):
    """Results of the last calculated stage: events, (podium,) ranking and charts. Used by /host and /beamer."""
    s_res = last_result_stage(st)
    if s_res is None:
        return
    with ui.card().classes("w-full ptz-card bg-amber-50"):
        ui.label(tr("Ereignisse Stufe {0}: ", s_res + 1) + core.describe_luck(st["luck"][s_res])).classes("text-base")
    lb = core.leaderboard(st)
    if st["phase"] == "finished":
        podium(lb)
    ui.label(tr("Rangliste (alle bisherigen Stufen)")).classes("ptz-h2")
    ranking_table(st, lb)
    stage_charts(st, s_res)


# ----------------------------------------------------------------------------- debrief
def _built_gw(team: dict) -> str:
    """New plants of a team over the whole game, grouped like the fleet chart (GW), largest first."""
    mw = {}
    for inv in team["investments"]:
        if inv["tech"] == "influence" or inv["tech"] == "h2_storage":
            continue
        mw[inv["tech"]] = mw.get(inv["tech"], 0.0) + inv["mw"]
    rows = []
    for label, keys, _ in charts.CAP_BAR:
        if "gas_new_h2" in keys:   # conversions are listed separately
            continue
        v = sum(mw.get(k, 0.0) for k in keys) / 1e3
        if v >= 0.5:
            rows.append((v, tr(label)))
    conv = mw.get("gas_new_h2", 0.0) / 1e3
    out = [f"{name} {de(v, 0)}" for v, name in sorted(rows, reverse=True)]
    if conv >= 0.5:
        out.append(tr("auf H₂ umgerüstet {0}", de(conv, 0)))
    return ", ".join(out) or "–"


def _coal_until(team: dict) -> str:
    years = [h["year"] for h in team["history"] if h.get("cap", {}).get("coal", 0) > 1]
    return str(max(years)) if years else tr("kein Kohlestrom")


def decisions_table(st: dict):
    """Key decisions of every team: what they built, which influence cards they played when, coal, backlash."""
    rows = []
    for r in core.leaderboard(st):
        t = st["teams"][r["id"]]
        cards = sorted(t["influence_used"].items(), key=lambda kv: kv[1])
        hits = [f"{core.LABELS[b]} ({tr('Stufe {0}', h['stage'] + 1)}"
                + (tr(", halb gebaut") if b in (h.get("backlash_cut_mw") or {}) else "") + ")"
                for h in t["history"] for b in h["backlash"]]
        rows.append({"name": t["name"], "built": _built_gw(t),
                     "cards": ", ".join(f"{core.INFLUENCE[k][0]} ({s + 1})" for k, s in cards) or "–",
                     "coal": _coal_until(t), "hits": ", ".join(hits) or "–"})
    cols = [{"name": k, "label": l, "field": k, "align": "left", "style": "white-space:normal"} for k, l in
            [("name", tr("Team")), ("built", tr("Neu gebaut (GW)")), ("cards", tr("Einfluss-Karten (Stufe)")),
             ("coal", tr("Kohle bis")), ("hits", tr("Proteste"))]]
    ui.table(rows=rows, columns=cols, row_key="name").props(
        f'wrap-cells no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")


DEBRIEF_QUESTIONS = [
    "Eure Strategie in einem Satz?",
    "Was hat euch überrascht?",
    "Was würdet ihr beim nächsten Mal anders machen?",
    "Für alle: Welches Ziel war am schwersten – Versorgung, Klimaschutz oder Kosten? Warum?",
    "Was war im Spiel leichter als in der Wirklichkeit?",
]


def debrief(st: dict, printing: bool = False):
    """End of the game: each team's path over the stages, where the build tokens and the money went, key decisions and
    questions. printing: for the printable page (two charts per row, questions to think about)."""
    cfg = st["cfg"]
    lb = core.leaderboard(st)
    teams = [(st["teams"][r["id"]]["name"], st["teams"][r["id"]]["history"]) for r in lb]
    with keep_together():
        ui.label(tr("Auswertung: Wege der Teams")).classes("ptz-h2 mt-4 mb-2")
        with ui.grid().classes("w-full gap-3 grid-cols-1 " + ("grid-cols-2" if printing else "lg:grid-cols-2")):
            for m in ("wind_solar", "co2", "cost", "lole"):
                with ui.element("div").classes("ptz-card w-full"):
                    ui.plotly(charts.as_plot(charts.path_chart(teams, m, cfg))).classes("w-full")
    ui.label(tr("Gestrichelt: der Wert für 5 Punkte in jeder Stufe. Wind & Sonne: Strom aus Wind- und Solaranlagen in Deutschland (Bestand und neu) in % des Verbrauchs – meist der größte Hebel für Klima und Kosten.")).classes("ptz-sub")
    with ui.element("div").classes("ptz-card w-full mt-2"):
        ui.label(tr("Wofür die Bau-Token ausgegeben wurden")).classes("ptz-h3")
        ui.plotly(charts.as_plot(charts.token_bar([(st["teams"][r["id"]]["name"], core.token_use(st, st["teams"][r["id"]]))
                                                   for r in lb]))).classes("w-full")
        ui.label(tr("Über alle Stufen, mit Kredit-Token. Nicht ausgegebene Token verfallen am Ende einer Stufe.")).classes("ptz-sub")
    s_last = last_result_stage(st)
    if s_last is not None:
        rows = []
        for r in lb:
            h = next((x for x in st["teams"][r["id"]]["history"] if x["stage"] == s_last), None)
            if h:
                rows.append((st["teams"][r["id"]]["name"],
                             {k: core.per_mwh(v, h["summary"]) for k, v in core.cost_parts(h["summary"], h["cost"]).items()}))
        if rows:
            with ui.element("div").classes("ptz-card w-full mt-2"):
                ui.label(tr("Kosten nach Bereichen in Stufe {0} (€/MWh)", s_last + 1)).classes("ptz-h3")
                ui.plotly(charts.as_plot(charts.cost_compare(rows, cfg, s_last))).classes("w-full")
                ui.label(tr("Investitionen (nur neue Anlagen) sind auf die Lebensdauer verteilt. Brennstoff, CO₂-Preis und Importe kosten jedes Jahr neu. Unter null: mehr Einnahmen aus Exporten als Ausgaben für Importe.")).classes("ptz-sub")
    with keep_together():
        ui.label(tr("Wichtige Entscheidungen")).classes("ptz-h3 mt-2")
        decisions_table(st)
    with ui.card().classes("w-full ptz-card bg-blue-50 mt-2"):
        ui.label(tr("Fragen zum Nachdenken") if printing else tr("Zum Gespräch")).classes("ptz-h3")
        for q in DEBRIEF_QUESTIONS:
            ui.label("• " + tr(q)).classes("text-base" if printing else "text-xl")
