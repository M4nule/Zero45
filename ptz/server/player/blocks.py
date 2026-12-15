# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Result displays of the team page, used by the simulator and the results tab: the three score boxes with the "Warum?"
lines and details, and the hourly chart with week buttons."""
from __future__ import annotations

from nicegui import ui

from ptz.game import core, runner
from ptz.i18n import tr
from ptz.server import charts
from ptz.server.theme import COST_LABEL, COST_NOTE, SEP, de
from ptz.server.widgets import kv, points_box


def h2_rows(summary: dict, disp) -> list[tuple[str, str]]:
    """Key figures: the year's hydrogen balance (only if the plan has hydrogen)."""
    h2 = runner.h2_balance(summary, disp)
    if not h2:
        return []
    return [(tr("Wasserstoff erzeugt / verbraucht"), tr("{0} / {1} TWh H₂", de(h2['made']), de(h2['used']))),
            (tr("H₂-Speicher höchstens gefüllt"), f"{de(h2['store_max'])} TWh H₂")]


def results_block(summary: dict, ev: dict, stage: int, cfg: dict, disp=None, sim: bool = False,
                  compare: str | None = None, on_jump=None):
    """Three big category boxes, "Warum?" lines and details. on_jump(start hour): a click on a "Warum?" line that
    names a moment shows that week in the chart below."""
    pts, c = ev["points"], ev["cost"]
    def target(p: int, parts: list[tuple[list, str]]) -> str:
        """Next better level instead of only the 5-point limit. parts: (thresholds for 5..1 points, format)."""
        if p >= 5:
            return tr("✔ Ziel erreicht")
        nxt = tr(" und ").join(f.format(de(th[4 - p], 0 if float(th[4 - p]).is_integer() else 1)) for th, f in parts)
        if p == 4:
            return tr("Für 5 P.: {0}", nxt)
        top = tr(" und ").join(f.format(de(th[0], 0 if float(th[0]).is_integer() else 1)) for th, f in parts)
        return tr("Für {0} P.: {1} (5 P.: {2})", p + 1, nxt, top)

    with ui.row().classes("w-full gap-3"):
        points_box("reliability", pts["reliability"], tr("{0} h mit Lücke", summary['lole_hours']),
                   tr("{0}{1}nicht gedeckt: {2} TWh", target(pts['reliability'], [(cfg['lole_thresholds'], '≤ {} h')]), SEP, de(summary['unserved_twh'], 2)))
        det = ev.get("clean_detail") or {}
        mt = cfg.get("co2_mt_thresholds")
        share_part = (cfg["clean_thresholds"][stage], "≥ {} %")
        mt_part = (mt[stage], "≤ {} Mt") if mt else None
        if "co2" in det and mt_part:
            limiting = [x for x, k in ((share_part, "share"), (mt_part, "co2")) if det[k] == pts["clean"]]
            cond = target(pts["clean"], limiting or [share_part, mt_part])
            worse = (tr("Anteil") if det["share"] < det["co2"] else tr("Ausstoß")) if det["share"] != det["co2"] else ""
            cond += (tr("{0}Anteil {1} P., Ausstoß {2} P.", SEP, det['share'], det['co2'])
                     + (tr(" → es zählt der {0}", worse) if worse else ""))
        else:
            cond = target(pts["clean"], [share_part])
        points_box("clean", pts["clean"], tr("{0} % | {1} Mt", de(summary['clean_share']), de(summary['co2_mt'])), cond)
        points_box("cost", pts["cost"], tr("{0} €/MWh", de(c['eur_per_mwh'], 0)),
                   f"{target(pts['cost'], [(cfg['cost_thresholds'][stage], '≤ {} €/MWh')])}{SEP}{tr(COST_LABEL)} ({tr(COST_NOTE)})")
    if compare:
        ui.html(compare).classes("w-full")
    lines = runner.insights(summary, disp, c, jumps=True)
    tips = core.stage_tip(cfg, stage, summary, ev, ev.get("cap"), sim=sim)
    if lines or tips:
        ui.label(tr("Warum?")).classes("ptz-h3 mt-2")
        with ui.column().classes("w-full gap-1"):
            for line in tips:
                ui.label("💡 " + line).classes("ptz-insight w-full").style(
                    "border-left-color:#ca8a04;background:#fefce8;font-weight:600")
            for line, start in lines:
                lab = ui.label(line).classes("ptz-insight w-full")
                if start is not None and on_jump is not None:
                    lab.classes("cursor-pointer").tooltip(tr("Klicken: diese Woche im Diagramm zeigen"))
                    lab.on("click", lambda s=start: on_jump(s))
                    with lab:
                        ui.icon("open_in_new", size="xs").classes("ml-1 text-blue-700")
    with ui.row().classes("w-full gap-2"):
        with ui.expansion(tr("Kennzahlen"), icon="list").classes("flex-1 min-w-[260px] ptz-card"):
            kv([(tr("Größte Lücke"), f"{de(summary['max_unserved_gw'])} GW"),
                (tr("Spitzenlast"), f"{de(summary['peak_demand_gw'])} GW"),
                (tr("Verbrauch"), f"{de(summary['demand_twh'], 0)} TWh"),
                (tr("CO₂ je kWh Strom"), tr("{0} g (heute ~{1} g, UBA {2})", de(core.co2_intensity(summary), 0), core.CO2_INTENSITY_TODAY[1], core.CO2_INTENSITY_TODAY[0])),
                (tr("Abregelung"), f"{de(summary['curtailment_twh'])} TWh"),
                (tr("Elektrolyse"), f"{de(summary['electrolyser_twh'])} TWh"),
                (tr("Wasserstoff-Import"), f"{de(summary.get('h2_import_twh', 0))} TWh H₂"),
                *h2_rows(summary, disp),
                (tr("Import"), f"{de(summary.get('import_twh', 0))} TWh"),
                (tr("Export"), f"{de(summary.get('export_twh', 0))} TWh")])
        with ui.expansion(tr("{0} im Detail", tr(COST_LABEL)), icon="euro").classes("flex-1 min-w-[260px] ptz-card"):
            kv([(tr("Investitionen (Rate)"), tr("{0} Mrd. €", de(c['capex_bn']))),
                (tr("Fixe Betriebskosten"), tr("{0} Mrd. €", de(c['fom_bn']))),
                (tr("Brennstoff, CO₂, variabel"), tr("{0} Mrd. €", de(c['opex_bn']))),
                (tr("Kreditaufschlag"), tr("{0} Mrd. €", de(c['borrow_bn']))),
                (tr("Summe pro Jahr"), tr("{0} Mrd. €", de(c['total_bn'])))]
               + ([(tr("Dazu: Schaden durch Versorgungslücken"), tr("{0} Mrd. €", de(c.get('blackout_bn', 0))))]
                  if c.get("blackout_bn", 0) > 0.005 else []))
            ui.label(tr("Nicht mit dem Strompreis vergleichbar ({0}). Der Schaden durch Versorgungslücken (10.000 €/MWh) zählt nur bei der Versorgung, nicht bei den Kosten-Punkten.", tr(COST_NOTE))).classes(
                "ptz-muted")
        with ui.expansion(tr("Stromerzeugung (TWh)"), icon="bolt").classes("flex-1 min-w-[260px] ptz-card"):
            g = summary["generation_twh"]
            rows = []
            for k, v in g.items():
                if v <= 0.05 or k.endswith("_old"):
                    continue
                rows.append((runner.SERIES_LABELS.get(k, k), de(v)))
                if g.get(f"{k}_old", 0) > 0.05:      # existing fleet directly below its technology, indented
                    rows.append((tr("&nbsp;&nbsp;&nbsp;↳ davon Bestand"), f'<span class="ptz-muted">{de(g[k + "_old"])}</span>'))
            kv(rows)


def dispatch_panel(disp, event: dict | None, title: str):
    """Dispatch chart with full-year view, week slider and buttons for the interesting weeks. Returns show(start):
    shows the week from that hour (None = whole year) and scrolls to the chart."""
    shortcuts = runner.week_shortcuts(disp, event)
    state = {"start": None}
    plot = ui.plotly(charts.as_plot(charts.dispatch_figure(disp, None, title))).classes("w-full")
    ui.label(tr("Tipp: Doppelklick auf einen Eintrag in der Legende zeigt nur diese Gruppe; Einfachklick blendet sie aus.")).classes("ptz-muted")

    def show(start):
        state["start"] = start
        plot.update_figure(charts.as_plot(charts.dispatch_figure(disp, start, title)))
        if start is not None:
            slider.value = start // 168 + 1

    with ui.row().classes("items-stretch gap-2 w-full flex-wrap"):
        ui.button(tr("Ganzes Jahr"), on_click=lambda: show(None)).props("dense outline no-caps")
        for sc in shortcuts:
            with ui.button(on_click=lambda s=sc["start"]: show(s)).props("dense outline no-caps color=primary"):
                with ui.column().classes("gap-0 items-start text-left"):
                    ui.label(sc["label"]).classes("font-bold")
                    ui.label(sc["note"]).classes("text-xs text-gray-600")
    with ui.row().classes("items-center w-full no-wrap"):
        ui.label(tr("Woche wählen")).classes("ptz-muted")
        slider = ui.slider(min=1, max=52, step=1, value=1).props("label").classes("flex-1 max-w-md")

        def on_week(e):
            try:
                wk = int(min(max(float(e.args), 1), 52))
            except (TypeError, ValueError, OverflowError):
                return
            start = (wk - 1) * 168
            if state["start"] is None or state["start"] // 168 != wk - 1:
                state["start"] = start
                plot.update_figure(charts.as_plot(charts.dispatch_figure(disp, start, title)))
        slider.on("update:model-value", on_week, throttle=0.3)

    def jump(start):
        show(start)
        ui.run_javascript(f"getHtmlElement({plot.id})?.scrollIntoView({{behavior: 'smooth', block: 'center'}})")
    return jump
