# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Result displays of the team page, used by the simulator and the results tab: the three score boxes with the "Warum?"
lines and details, and the hourly chart with week buttons."""
from __future__ import annotations

from nicegui import ui

from ptz.game import core, runner, tips
from ptz.i18n import tr
from ptz.server import charts
from ptz.server.theme import COST_LABEL, COST_NOTE, de
from ptz.server.widgets import kv, limits, points_box, rich


def h2_rows(summary: dict, disp, cap: dict | None = None) -> list[tuple[str, str]]:
    """Key figures: the year's hydrogen balance (only if the plan has hydrogen)."""
    h2 = runner.h2_balance(summary, disp)
    if not h2:
        return []
    size = (cap or {}).get("h2_storage", 0.0) / 1e6   # TWh H₂
    full = f" ({de(min(100.0, 100 * h2['store_max'] / size), 0)} %)" if size > 0 else ""
    return [(tr("Wasserstoff erzeugt / verbraucht"), tr("{0} / {1} TWh H₂", de(h2['made']), de(h2['used']))),
            (tr("H₂-Speicher: höchster Füllstand"), f"{de(h2['store_max'])} TWh H₂" + full)]


def results_block(summary: dict, ev: dict, stage: int, cfg: dict, disp=None, sim: bool = False,
                  compare: str | None = None, on_jump=None):
    """Three big category boxes, the tip, "Warum?" lines and details. on_jump(start hour): a click on a "Warum?" line that
    names a moment shows that week in the chart below."""
    pts, c = ev["points"], ev["cost"]
    det = ev.get("clean_detail") or {}
    mt = cfg.get("co2_mt_thresholds")

    def part(title: str, p: int | None, table: str) -> str:
        head = f'<b>{title}</b>' + (f' – {tr("{0} P.", p)}' if p is not None else "")
        return f'<div class="mt-1">{head}</div>{table}'

    with ui.row().classes("w-full gap-3"):
        points_box("reliability", pts["reliability"], tr("{0} h mit Lücke", summary['lole_hours']),
                   limits(summary["lole_hours"], cfg["lole_thresholds"], "h", d=0)
                   + (f'<div>{tr("nicht gedeckt: {0} TWh", de(summary["unserved_twh"], 2))}</div>' if summary["unserved_twh"] >= 0.005 else ""))
        share = limits(summary["clean_share"], cfg["clean_thresholds"][stage], "%", higher_better=True)
        if "co2" in det and mt:
            clean = (part(tr("CO₂-freier Anteil"), det["share"], share)   # same order as in the headline: %, then Mt
                     + part(tr("Ausstoß"), det["co2"], limits(summary["co2_mt"], mt[stage], "Mt"))
                     + f'<div class="mt-1">{tr("Es zählt der schlechtere der beiden Werte.")}</div>')
        else:
            clean = share
        points_box("clean", pts["clean"], tr("{0} % | {1} Mt", de(summary['clean_share']), de(summary['co2_mt'])), clean)
        points_box("cost", pts["cost"], tr("{0} €/MWh", de(c['eur_per_mwh'], 1)),
                   limits(c["eur_per_mwh"], cfg["cost_thresholds"][stage], "€/MWh")
                   + f'<div class="mt-1">{tr(COST_LABEL)} ({tr(COST_NOTE)})</div>')
    if compare:
        ui.html(compare).classes("w-full")
    ctx, cap = ev.get("ctx"), ev.get("cap")
    rich(tips.main_tip(summary, ev, cap, ctx, disp), icon="lightbulb").classes("ptz-tip")
    nxt = None if sim else tips.outlook(cfg, stage)
    if nxt:
        rich(nxt, icon="arrow_forward").classes("ptz-next")
    ui.label(tr("Warum?")).classes("ptz-h3 mt-2")
    with ui.column().classes("w-full gap-1"):
        for text, start in tips.why_lines(summary, disp, cap):
            line = rich(text).classes("ptz-insight")
            if start is not None and on_jump is not None:
                line.classes("cursor-pointer").tooltip(tr("Klicken: diese Woche im Diagramm zeigen"))
                line.on("click", lambda s=start: on_jump(s))
                with line:
                    ui.icon("open_in_new", size="xs").classes("mt-1 text-blue-700")
    parts = {k: core.per_mwh(v, summary) for k, v in core.cost_parts(summary, c).items()}
    with ui.card().classes("w-full ptz-card"):
        with ui.row().classes("items-center gap-1"):
            ui.label(tr("Kosten nach Bereichen")).classes("ptz-h3")
            ui.label(tr("in € je MWh Verbrauch. Investitionen sind auf ihre Lebensdauer verteilt. Ein Minus bei Importen und Exporten heißt: Ihr habt mehr eingenommen als ausgegeben.")).classes("ptz-muted")
        ui.plotly(charts.as_plot(charts.cost_figure(parts, cfg, stage))).classes("w-full")
    hours = runner.electrolysis_hours(summary, ev.get("cap"))
    with ui.row().classes("w-full gap-2"):
        with ui.expansion(tr("Kennzahlen"), icon="list").classes("flex-1 min-w-[260px] ptz-card"):
            kv([(tr("Größte Lücke"), f"{de(summary['max_unserved_gw'])} GW"),
                (tr("Spitzenlast"), f"{de(summary['peak_demand_gw'])} GW"),
                (tr("Verbrauch"), f"{de(summary['demand_twh'], 0)} TWh"),
                (tr("CO₂ je kWh Strom"), tr("{0} g (heute ~{1} g, UBA {2})", de(core.co2_intensity(summary), 0), core.CO2_INTENSITY_TODAY[1], core.CO2_INTENSITY_TODAY[0])),
                (tr("Abregelung"), f"{de(summary['curtailment_twh'])} TWh"),
                (tr("Wind & Sonne"), tr("{0} TWh = {1} % des Verbrauchs", de(core.wind_solar_twh(summary), 0), de(core.wind_solar_share(summary), 0))),
                (tr("Elektrolyse"), f"{de(summary['electrolyser_twh'])} TWh"),
                *([(tr("Elektrolyse (Volllaststunden)"), f"{de(hours, 0)} h")] if hours is not None else []),
                (tr("Wasserstoff-Import"), f"{de(summary.get('h2_import_twh', 0))} TWh H₂"),
                *h2_rows(summary, disp, cap),
                (tr("Import"), f"{de(summary.get('import_twh', 0))} TWh"),
                (tr("Export"), f"{de(summary.get('export_twh', 0))} TWh")])
        with ui.expansion(tr("{0} im Detail", tr(COST_LABEL)), icon="euro").classes("flex-1 min-w-[260px] ptz-card"):
            kv([(core.COST_PARTS[k], tr("{0} Mrd. €", de(v))) for k, v in core.cost_parts(summary, c).items()
                if abs(v) >= 0.005 or k in ("invest", "fom", "fuel")]
               + [(tr("Summe pro Jahr"), tr("{0} Mrd. €", de(c['total_bn'])))])
            ui.label(tr("Nicht mit dem Strompreis vergleichbar ({0}).", tr(COST_NOTE))).classes(
                "ptz-muted")
        with ui.expansion(tr("Stromerzeugung (TWh)"), icon="bolt").classes("flex-1 min-w-[260px] ptz-card"):
            g = summary["generation_twh"]
            rows = []
            for k, v in sorted(g.items(), key=lambda x: -x[1]):   # largest source first
                if v <= 0.05 or k.endswith("_old"):
                    continue
                rows.append((runner.SERIES_LABELS.get(k, k), de(v)))
                # existing fleet directly below its technology, indented (PV: old and new panels have the same profile,
                # so the share of the capacity is the share of the electricity)
                old = g.get(f"{k}_old", 0) or v * (ev.get("old_pv") or {}).get(k, 0.0)
                if old > 0.05:
                    rows.append((tr("&nbsp;&nbsp;&nbsp;↳ davon Bestand"), f'<span class="ptz-muted">{de(old)}</span>'))
            kv(rows)


def dispatch_panel(disp, event: dict | None, title: str):
    """Dispatch chart with full-year view, week slider and buttons for the interesting weeks, and the state of charge
    of the storage. Returns show(start): shows the week from that hour (None = whole year) and scrolls to the chart."""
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

    ui.label(tr("Füllstand der Speicher")).classes("ptz-h3 mt-2")
    ui.plotly(charts.as_plot(charts.storage_figure(disp))).classes("w-full")

    def jump(start):
        show(start)
        ui.run_javascript(f"getHtmlElement({plot.id})?.scrollIntoView({{behavior: 'smooth', block: 'center'}})")
    return jump
