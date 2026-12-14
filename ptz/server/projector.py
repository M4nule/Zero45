# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Projector view (/beamer) and the result and debrief blocks it shares with the game master page.

The projector page shows only what the whole room may see: no buttons that change the game, no team links or codes,
no IP addresses. It follows the game by itself (the game master keeps working on /host)."""
from __future__ import annotations

import html
import json
import time

from nicegui import ui

from ptz.game import core, runner
from ptz.server import charts, rules, runtime
from ptz.server.player import COST_LABEL, COST_NOTE, EVENT_ICONS, PHASE_DE, STAGE_LABELS
from ptz.server.theme import CSS, SEP, de, points_color, qr_svg
from ptz.i18n import tr

PROJ_CSS = """<style>
.ptz-proj { font-size: 20px; }
.ptz-proj .q-table td, .ptz-proj .q-table th { font-size: 1.1rem; }
.ptz-proj-timer { font-size: 5rem; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
.ptz-team-chip { display:inline-block; border-radius: 999px; padding: 4px 14px; margin: 3px; font-size: 1.2rem;
                 font-weight: 600; }
</style>"""


def last_result_stage(st: dict) -> int | None:
    stages = [h["stage"] for t in st["teams"].values() for h in t["history"]]
    return max(stages) if stages else None


# ----------------------------------------------------------------------------- results (host and projector)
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


def stage_charts(st: dict, s_res: int, table: bool = True):
    """Points per category, the stage in detail (table), generation mix and plant fleet of all teams."""
    lb = core.leaderboard(st)
    ui.label(tr("Punkte je Kategorie")).classes("ptz-h3 mt-2")
    if table:
        cols = [{"name": k, "label": l, "field": k, "align": "left" if k == "name" else "right"} for k, l in
                [("name", tr("Team")), ("total", tr("Gesamt")), ("reliability", tr("Versorgung")), ("clean", tr("Klimaschutz")),
                 ("cost", tr("Kosten")), ("penalty", tr("Abzug")), ("co2_gt", tr("CO₂ Gt"))]]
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
    ui.label(tr("Stufe {0} im Detail", s_res + 1)).classes("text-lg font-bold mt-2")
    cols2 = [{"name": k, "label": l, "field": k} for k, l in
             [("name", tr("Team")), ("pts", tr("Punkte")), ("lole", tr("Lücken-h")), ("clean", tr("CO₂-frei %")),
              ("eur", tr("€/MWh")), ("co2", tr("CO₂ Mt")), ("gkwh", tr("g CO₂/kWh")), ("gkwh_imp", tr("… mit Import-CO₂")),
              ("bl", tr("Gegenreaktion"))]]
    ui.table(rows=stage_rows, columns=cols2, row_key="name").props(f'no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")
    ui.label(tr("€/MWh = {0} ({1}).{2}g CO₂/kWh: heute ~{3} (UBA {4}, wie dort ohne Importe).", tr(COST_LABEL), tr(COST_NOTE), SEP, core.CO2_INTENSITY_TODAY[1], core.CO2_INTENSITY_TODAY[0])).classes("ptz-sub")
    ui.label(tr("Strommix der Teams (TWh)")).classes("text-lg font-bold mt-2")
    ui.plotly(charts.as_plot(charts.mix_bar(teams))).classes("w-full")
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
        hits = [f"{core.LABELS[b]} ({tr('Stufe {0}', h['stage'] + 1)})" for h in t["history"] for b in h["backlash"]]
        rows.append({"name": t["name"], "built": _built_gw(t),
                     "cards": ", ".join(f"{core.INFLUENCE[k][0]} ({s + 1})" for k, s in cards) or "–",
                     "coal": _coal_until(t), "hits": ", ".join(hits) or "–"})
    cols = [{"name": k, "label": l, "field": k, "align": "left", "style": "white-space:normal"} for k, l in
            [("name", tr("Team")), ("built", tr("Neu gebaut (GW)")), ("cards", tr("Einfluss-Karten (Stufe)")),
             ("coal", tr("Kohle bis")), ("hits", tr("Gegenreaktionen"))]]
    ui.table(rows=rows, columns=cols, row_key="name").props(
        f'wrap-cells no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")


DEBRIEF_QUESTIONS = [
    "Eure Strategie in einem Satz?",
    "Was hat euch überrascht?",
    "Was würdet ihr beim nächsten Mal anders machen?",
    "Für alle: Welches Ziel war am schwersten – Versorgung, Klimaschutz oder Kosten? Warum?",
    "Was fehlt dem Spiel gegenüber der Wirklichkeit (Netze, Wärme, Verkehr, Politik …)?",
]


def debrief(st: dict):
    """End of the game: each team's path over the stages, key decisions and questions for the discussion."""
    cfg = st["cfg"]
    teams = [(st["teams"][r["id"]]["name"], st["teams"][r["id"]]["history"]) for r in core.leaderboard(st)]
    ui.label(tr("Auswertung: Wege der Teams")).classes("ptz-h2 mt-4")
    with ui.grid().classes("w-full gap-3 grid-cols-1 lg:grid-cols-3"):
        for m in ("co2", "cost", "lole"):
            ui.plotly(charts.as_plot(charts.path_chart(teams, m, cfg))).classes("w-full")
    ui.label(tr("Gestrichelt: der Wert für 5 Punkte in jeder Stufe.")).classes("ptz-sub")
    ui.label(tr("Wichtige Entscheidungen")).classes("ptz-h3 mt-2")
    decisions_table(st)
    with ui.card().classes("w-full ptz-card bg-blue-50 mt-2"):
        ui.label(tr("Zum Gespräch")).classes("ptz-h3")
        for q in DEBRIEF_QUESTIONS:
            ui.label("• " + tr(q)).classes("text-xl")


# ----------------------------------------------------------------------------- events pop-up
def events_dialog(container, st: dict, s: int, on_replay=None):
    """What happened by chance in stage s: weather year, demand, disaster, backlash - for the whole room."""
    luck = st["luck"][s] or {}
    with container, ui.dialog() as dlg, ui.card().classes("ptz-card").style("min-width:min(900px,95vw)"):
        ui.label(tr("Stufe {0} ({1}): Was ist passiert?", s + 1, core.stage_years()[s])).classes(
            "text-3xl font-extrabold")

        def line(icon, text, cls=""):
            with ui.row().classes("items-start no-wrap gap-3 my-1"):
                ui.icon(icon, size="lg").classes("text-blue-800")
                ui.label(text).classes("text-2xl " + cls)
        if luck:
            lvl = core.weather_level(luck)
            line({"normal": "wb_sunny", "hard": "cloud", "extreme": "ac_unit"}[lvl],
                 tr("Wetterjahr {0}: {1}", luck['weather_year'], core.WEATHER_TEXT[lvl]),
                 "font-bold text-red-700" if lvl == "extreme" else "")
            line("trending_up" if luck["demand_shock"] >= 0 else "trending_down",
                 tr("Stromverbrauch {0}{1} % gegenüber der Prognose", '+' if luck['demand_shock'] >= 0 else '−',
                    de(abs(luck['demand_shock']) * 100, 1)))
            ev = luck.get("event")
            if ev:
                line(EVENT_ICONS.get(ev["kind"], "warning"), tr("Ab Woche {0}: ", ev["start"] // 168 + 1)
                     + core.EVENT_TEXT[ev["kind"]], "font-bold text-red-700")
                if ev["kind"] == "storm" and ev.get("factors"):
                    line("build", tr("Betroffen: ") + ", ".join(
                        core.LABELS.get(t, tr("PV") if t == "solar" else t) for t in ev["factors"]))
                shielded = [t["name"] for t in st["teams"].values() if t["influence_used"].get("resilience", 99) <= s]
                if shielded:
                    line("shield", tr("Halb so schlimm dank Klimaresilienz: ") + ", ".join(shielded))
            else:
                line("check_circle", tr("Keine Katastrophe"))
        hits = [(t["name"], h["backlash"]) for t in st["teams"].values() for h in t["history"]
                if h["stage"] == s and h["backlash"]]
        for name, bl in hits:
            line("campaign", tr("Gegenreaktion bei {0}: ", name) + ", ".join(core.LABELS[b] for b in bl),
                 "font-bold text-red-700")
        with ui.row().classes("w-full justify-end mt-2 gap-2"):
            if on_replay:
                ui.button(tr("Woche abspielen"), icon="play_circle",
                          on_click=lambda: (dlg.close(), on_replay(s))).props("outline size=lg")
            ui.button(tr("Zu den Ergebnissen"), on_click=dlg.close).props("color=primary unelevated size=lg")
    dlg.open()
    return dlg


# ----------------------------------------------------------------------------- week replay
REPLAY_MS_PER_HOUR = 200   # one week (168 h) in about 35 s at normal speed
REPLAY_TEAMS = 4

# Plays the week in the browser: a red time line moves across the charts and hides what has not happened yet; the
# ticker shows which teams are short of power in that hour. All data is sent once, the server is not involved.
REPLAY_JS = """<script>
window.ptzReplay = (() => {
  let st = null;
  const W = 168;
  function shapes(h) {
    const x = 1 + h / 24;
    return [{type: 'rect', xref: 'x', yref: 'paper', x0: x, x1: 1 + W / 24, y0: 0, y1: 1, layer: 'above',
             fillcolor: 'rgba(245,247,251,0.96)', line: {width: 0}},
            {type: 'line', xref: 'x', yref: 'paper', x0: x, x1: x, y0: 0, y1: 1, line: {color: '#dc2626', width: 3}}];
  }
  function ready() {
    return st.ids.every(id => { const c = getElement(id); return c && c.Plotly && c.$el && c.$el._fullLayout; });
  }
  function draw() {
    if (!st) return;
    const h = Math.min(st.h, W);
    for (const id of st.ids) {
      const c = getElement(id);
      if (c && c.Plotly && c.$el && c.$el._fullLayout) c.Plotly.relayout(c.$el, {shapes: shapes(h)});
    }
    const t = getHtmlElement(st.ticker_id); if (t) t.innerHTML = st.ticker[h];
    const k = getHtmlElement(st.clock_id); if (k) k.textContent = st.clock[h];
    const b = getHtmlElement(st.button_id); const i = b && b.querySelector('i');
    if (i) i.textContent = st.playing ? 'pause' : 'play_arrow';
  }
  function step() {
    if (!st || !st.playing) return;
    st.h += 1; draw();
    if (st.h >= W) { st.playing = false; draw(); return; }
    st.timer = setTimeout(step, st.ms / st.speed);
  }
  return {
    init(cfg) {
      if (st) clearTimeout(st.timer);
      st = {...cfg, h: 0, playing: false, speed: 1};
      const s0 = st, t0 = Date.now();
      (function wait() {   // the charts mount asynchronously when the dialog opens
        if (st !== s0) return;
        if (ready() || Date.now() - t0 > 8000) { draw(); if (s0.autoplay) window.ptzReplay.play(); }
        else setTimeout(wait, 100);
      })();
    },
    play() { if (!st) return; if (st.h >= W) st.h = 0; if (!st.playing) { st.playing = true; draw(); step(); } },
    pause() { if (st) { st.playing = false; clearTimeout(st.timer); draw(); } },
    toggle() { if (st && st.playing) this.pause(); else this.play(); },
    restart() { if (!st) return; this.pause(); st.h = 0; draw(); },
    speed(x) { if (st) st.speed = x; },
    stop() { this.pause(); st = null; },
  };
})();
</script>"""


def replay_reason_text(reason: str, event: dict | None) -> str:
    if reason == "event" and event:
        return core.EVENT_TEXT[event["kind"]].split(":")[0]
    return tr("die Woche mit den größten Versorgungslücken") if reason == "gaps" else \
        tr("die Woche mit dem wenigsten Wind und Sonne")


def replay_data(st: dict, rt: runtime.Runtime, s: int) -> dict | None:
    """Everything the replay of stage s needs: the week, the teams (ranking order) and their dispatch."""
    lb = core.leaderboard(st)
    rows = []
    for r in lb:
        d = rt.get_dispatch(r["id"], s)
        if d is not None and len(d) >= runner.WEEK:
            rows.append((r["id"], st["teams"][r["id"]]["name"], d))
    if not rows:
        return None
    event = (st["luck"][s] or {}).get("event")
    start, reason = runner.replay_week([d for _, _, d in rows], event)
    return {"start": start, "reason": reason, "event": event, "rows": rows}


def default_replay_teams(data: dict, n: int = REPLAY_TEAMS) -> list[str]:
    """All teams if they fit; else first and last place and the teams with the largest gaps in that week."""
    rows, start = data["rows"], data["start"]
    if len(rows) <= n:
        return [tid for tid, _, _ in rows]
    gap = {tid: float(d["lost_load"].iloc[start:start + runner.WEEK].sum()) for tid, _, d in rows}
    pick = [rows[0][0], rows[-1][0]]
    for tid in sorted(gap, key=lambda t: -gap[t]):
        if len(pick) >= n:
            break
        if tid not in pick and gap[tid] > 0.1:
            pick.append(tid)
    for tid, _, _ in rows:
        if len(pick) >= n:
            break
        if tid not in pick:
            pick.append(tid)
    order = [tid for tid, _, _ in rows]
    return sorted(pick, key=order.index)


def replay_ticker(data: dict, tids: list[str]) -> tuple[list[str], list[str]]:
    """Per hour (and once more for the end of the week): ticker HTML and clock text."""
    start = data["start"]
    rows = [(name, d["lost_load"].to_numpy()[start:start + runner.WEEK]) for tid, name, d in data["rows"] if tid in tids]
    ticker, clock, hours = [], [], {name: 0 for name, _ in rows}
    for h in range(runner.WEEK + 1):
        if h < runner.WEEK:
            short = [(name, ll[h]) for name, ll in rows if ll[h] > 0.05]
            for name, _ in short:
                hours[name] += 1
            now = " · ".join(f'<span style="color:#b91c1c"><b>{html.escape(n)}</b>: '
                             + tr("{0} GW fehlen", de(v, 1)) + "</span>" for n, v in short)                 or f'<span style="color:#15803d">{tr("Alle Teams versorgt")}</span>'
            clock.append(tr("Tag {0}", h // 24 + 1) + SEP + runner.hour_label(start + h))
        else:
            now = ""
            clock.append(tr("Woche vorbei."))
        tally = " · ".join(f'{html.escape(n)} {v} h' for n, v in hours.items())
        label = tr("Stunden ohne genug Strom bisher: ") if h < runner.WEEK else \
            tr("Stunden ohne genug Strom in dieser Woche: ")
        ticker.append(f'<div style="font-size:1.6rem;min-height:2.2rem">{now}</div>'
                      f'<div style="font-size:1.1rem;color:#4b5563">{label}{tally}</div>')
    return ticker, clock


def replay_dialog(container, st: dict, rt: runtime.Runtime, s: int, autoplay: bool = False):
    """Full-screen replay of one week of stage s on the projector."""
    data = replay_data(st, rt, s)
    if data is None:
        ui.notify(tr("Für diese Stufe gibt es keine Stundenwerte zum Abspielen."), type="warning")
        return None
    names = {tid: name for tid, name, _ in data["rows"]}
    chosen = {"tids": default_replay_teams(data), "autoplay": autoplay}
    week = data["start"] // runner.WEEK + 1
    with container, ui.dialog().props("maximized") as dlg, ui.card().classes("w-full ptz-proj").style(
            "background:#f5f7fb"):
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
            ui.label(tr("Stufe {0} ({1}), Woche {2}: {3}", s + 1, core.stage_years()[s], week,
                        replay_reason_text(data["reason"], data["event"]))).classes("text-3xl font-extrabold")
            with ui.row().classes("items-center gap-2"):
                play_btn = ui.button(icon="play_arrow", on_click=lambda: ui.run_javascript("ptzReplay.toggle()")).props(
                    "round color=primary size=lg").tooltip(tr("Abspielen / Pause"))
                ui.button(icon="replay", on_click=lambda: ui.run_javascript("ptzReplay.restart()")).props(
                    "round outline").tooltip(tr("Von vorn"))
                ui.toggle({1: "1×", 2: "2×", 4: "4×"}, value=1,
                          on_change=lambda e: ui.run_javascript(f"ptzReplay.speed({int(e.value)})")).props("dense")
                ui.button(icon="close", on_click=lambda: (ui.run_javascript("ptzReplay.stop()"), dlg.close())).props(
                    "round flat").tooltip(tr("Schließen"))
        if len(names) > REPLAY_TEAMS:
            def pick(e):
                tids = [t for t in (e.value or []) if t in names]
                if len(tids) > REPLAY_TEAMS:      # a fifth team replaces the one chosen first
                    tids = tids[-REPLAY_TEAMS:]
                    sel.set_value(tids)
                    return                        # set_value calls pick again
                if tids:
                    chosen["tids"], chosen["autoplay"] = tids, False
                    week_view.refresh()
            sel = ui.select(names, value=chosen["tids"], multiple=True, label=tr("Teams (höchstens {0})", REPLAY_TEAMS),
                      on_change=pick).props("use-chips dense").classes("min-w-[420px]")

        @ui.refreshable
        def week_view():
            clock_label = ui.label("").classes("text-2xl font-bold")
            ticker_box = ui.html("").classes("w-full")
            shown = [r for r in data["rows"] if r[0] in chosen["tids"]]
            groups = {}   # one legend for all charts (a legend inside one chart would make that chart smaller)
            for _, _, d in shown:
                w = d.iloc[data["start"]:data["start"] + runner.WEEK]
                for g, y in runner.grouped(w, {**charts.GROUPS_POS, **charts.GROUPS_NEG}).items():
                    if abs(y).max() >= 0.05:
                        groups[g] = {**charts.GROUPS_POS, **charts.GROUPS_NEG}[g][0]
            ui.html('<div style="display:flex;flex-wrap:wrap;gap:4px 16px;font-size:1rem">' + "".join(
                f'<span><span style="display:inline-block;width:14px;height:14px;background:{c};margin-right:5px;'
                f'vertical-align:-2px"></span>{tr(g)}</span>' for g, c in groups.items())
                + f'<span><span style="display:inline-block;width:22px;border-top:3px dotted #111;margin-right:5px;'
                  f'vertical-align:4px"></span>{tr("Verbrauch")}</span></div>')
            plots = []
            with ui.grid().classes("w-full gap-2 " + ("grid-cols-2" if len(chosen["tids"]) > 1 else "grid-cols-1")):
                for tid, name, d in shown:
                    fig = charts.dispatch_figure(d, data["start"], title=name)
                    fig.update_layout(height=330 if len(shown) > 2 else 520, showlegend=False,
                                      margin=dict(l=50, r=10, t=36, b=36))
                    plots.append(ui.plotly(charts.as_plot(fig)).classes("w-full"))
            ticker, clock = replay_ticker(data, chosen["tids"])
            cfg_js = {"ids": [p.id for p in plots], "ticker": ticker, "clock": clock, "ms": REPLAY_MS_PER_HOUR,
                      "ticker_id": ticker_box.id, "clock_id": clock_label.id,
                      "button_id": play_btn.id, "autoplay": chosen["autoplay"]}
            ui.timer(0.3, lambda: ui.run_javascript(f"ptzReplay.init({json.dumps(cfg_js)})"), once=True)
        week_view()
        ui.label(tr("Schwarz: Versorgungslücke. Rote Linie: die aktuelle Stunde.")).classes(
            "ptz-sub")
    dlg.on("hide", lambda: ui.run_javascript("ptzReplay.stop()"))
    dlg.open()
    return dlg


# ----------------------------------------------------------------------------- page
def build_projector(rt: runtime.Runtime, join_urls: list[str]):
    st = rt.state
    cfg = st["cfg"]
    ui.add_head_html(CSS)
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
        if st["phase"] == "build" and st.get("timer_end"):
            rest = int(st["timer_end"] - time.time())
            clock["text"] = f"⏱ {rest // 60}:{rest % 60:02d}" if rest > 0 else tr("⏱ Zeit um")
        else:
            clock["text"] = ""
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
