# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Optional week replay on the projector: one week of the last stage (the disaster week or the hardest week), up to
four teams side by side, played in the browser with a moving time line and a ticker. Switched on in the game settings
("Woche abspielen"); started by the game master or on the projector."""
from __future__ import annotations

import html
import json

from nicegui import ui

from ptz.game import core, runner
from ptz.i18n import tr
from ptz.server import charts, runtime
from ptz.server.theme import SEP, de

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
