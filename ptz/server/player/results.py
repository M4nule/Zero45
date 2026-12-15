# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Results and history tabs of the team page, and the pop-up when a stage has been calculated."""
from __future__ import annotations

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server import charts
from ptz.server.player.blocks import dispatch_panel, results_block
from ptz.server.player.tab import Tab
from ptz.server.theme import CAT, SEP, de
from ptz.server.widgets import event_lines, icon_line, points_chips


class ResultsTab(Tab):
    def show(self):
        """Results of the stages played so far (last stage first; a switch for the earlier ones)."""
        t = self.team()
        if not t["history"]:
            ui.label(tr("Noch keine Ergebnisse.")).classes("ptz-sub")
            return
        stages = [h["stage"] for h in t["history"]]
        sel = {"s": stages[-1]}

        @ui.refreshable
        def stage_view():
            h = next(x for x in t["history"] if x["stage"] == sel["s"])
            luck = self.st["luck"][h["stage"]]
            disp = self.rt.get_dispatch(self.tid, h["stage"])
            with ui.card().classes("w-full ptz-card bg-amber-50"):
                ui.label(tr("Stufe {0} ({1}): ", h['stage'] + 1, h['year']) + core.describe_luck(luck)).classes("text-base")
            chart = {}   # the chart below is drawn later: "Warum?" lines jump through this
            results_block(h["summary"], {"points": h["points"], "cost": h["cost"], "cap": h.get("cap"),
                                         "clean_detail": h.get("clean_detail", {})}, h["stage"], self.cfg, disp,
                          compare=self.stage_compare(h["stage"]), on_jump=lambda s: chart["jump"](s))
            if h["penalty"]:
                ui.label(tr("Abzug für Gegenreaktionen in der letzten Stufe: −{0} Punkte", h['penalty'])).classes(
                    "text-red-700 font-bold")
            if h["backlash"]:
                ui.label(tr("⚠️ Gesellschaftliche Gegenreaktion bei: ") + ", ".join(core.LABELS[b] for b in h["backlash"])
                         + tr(" – in der nächsten Stufe gesperrt bzw. Stilllegung.")).classes("text-red-700")
            if h["learning"]:
                ui.label(tr("📉 Lerneffekte: ") + ", ".join(
                    f"{core.LABELS[k]} −{de(v * 100)} %" for k, v in h["learning"].items())).classes("text-green-800")
            if disp is not None:
                ev = luck.get("event") if luck else None
                chart["jump"] = dispatch_panel(disp, ev, tr("Stromversorgung {0}", h['year']))
                ui.label(tr("Füllstand der Speicher")).classes("ptz-h3")
                ui.plotly(charts.as_plot(charts.storage_figure(disp))).classes("w-full")

        if len(stages) > 1:
            ui.toggle({s: tr("Stufe {0}", s + 1) for s in stages}, value=sel["s"],
                      on_change=lambda e: (sel.update(s=e.value), stage_view.refresh()))
        stage_view()

    def stage_compare(self, stage: int) -> str | None:
        """'All teams in this stage' line: average points per category and own rank (only with several teams)."""
        rows = [(x["id"], h) for x in self.st["teams"].values() for h in x["history"] if h["stage"] == stage]
        if len(rows) < 2:
            return None
        avg = {k: sum(h["points"][k] for _, h in rows) / len(rows) for k in ("reliability", "clean", "cost")}
        mine = next((h for i, h in rows if i == self.tid), None)
        if mine is None:
            return None
        rank = 1 + sum(1 for _, h in rows if h["stage_points"] > mine["stage_points"])
        parts = [f'{CAT[k][0]} {de(avg[k], 1)}' for k in avg]
        return (tr("<div class=\"ptz-card\" style=\"padding:8px 14px;background:#f5f3ff\"><b>Alle {0} Teams in dieser Stufe (Durchschnitt):</b> {1}{2}<b>Euer Platz in dieser Stufe: {3} von {4}</b> ({5} Punkte)</div>", len(rows), SEP.join(parts), SEP, rank, len(rows), mine["stage_points"]))

    # ---------------------------------------------------------------- results tab


class HistoryTab(Tab):
    def show(self):
        """Points per stage (chart) and the key figures of every stage."""
        t = self.team()
        ui.plotly(charts.as_plot(charts.score_chart(t["history"], self.cfg["stages"]))).classes("w-full")
        rows = []
        for h in t["history"]:
            rows.append({"stufe": f"{h['stage'] + 1} ({h['year']})", "rel": h["points"]["reliability"],
                         "clean": h["points"]["clean"], "cost": h["points"]["cost"],
                         "lole": h["summary"]["lole_hours"], "share": de(h["summary"]["clean_share"]),
                         "eur": de(h["cost"]["eur_per_mwh"], 0), "co2": de(h["summary"]["co2_mt"]),
                         "gkwh": de(core.co2_intensity(h["summary"]), 0),
                         "cum": de(sum(x["co2_cum_gt"] for x in t["history"] if x["stage"] <= h["stage"]), 2)})
        cols = [{"name": "stufe", "label": tr("Stufe"), "field": "stufe", "align": "left"},
                {"name": "rel", "label": tr("Pkt Versorgung"), "field": "rel"},
                {"name": "clean", "label": tr("Pkt Klimaschutz"), "field": "clean"},
                {"name": "cost", "label": tr("Pkt Kosten"), "field": "cost"},
                {"name": "lole", "label": tr("Lücken-h"), "field": "lole"},
                {"name": "share", "label": tr("CO₂-frei %"), "field": "share"},
                {"name": "eur", "label": tr("€/MWh"), "field": "eur"},
                {"name": "co2", "label": tr("CO₂ Mt/Jahr"), "field": "co2"},
                {"name": "gkwh", "label": tr("g CO₂/kWh"), "field": "gkwh"},
                {"name": "cum", "label": tr("CO₂ kumuliert Gt"), "field": "cum"}]
        ui.table(rows=rows, columns=cols, row_key="stufe").props(f'no-data-label="{tr("Keine Daten vorhanden.")}"').classes("w-full")
        if t["penalty"]:
            ui.label(tr("Abzug Gegenreaktionen: −{0}", t['penalty'])).classes("text-red-700")
        ui.label(tr("Gesamtpunkte: {0}{1}CO₂ gesamt: {2} Gt", core.total_points(t), SEP, de(core.cumulative_co2_gt(t), 2))).classes(
            "ptz-h3")


def result_dialog(container, st: dict, h: dict):
    """Pop-up on the team page when a stage has been calculated: what chance brought, the team's own events, points."""
    with container, ui.dialog() as dlg, ui.card().classes("ptz-card min-w-[320px] max-w-xl"):
        ui.label(tr("Stufe {0} ({1}): Das Jahr ist gelaufen", h['stage'] + 1, h['year'])).classes("ptz-h2").style(
            "margin-top:0")
        event_lines(st["luck"][h["stage"]])
        if h["backlash"]:
            icon_line("campaign", tr("Gesellschaftliche Gegenreaktion: ") + ", ".join(core.LABELS[b] for b in h["backlash"]),
                      "font-bold text-red-700")
        if h["learning"]:
            icon_line("trending_down", tr("Lerneffekte: ") + ", ".join(
                f"{core.LABELS[k]} −{de(v * 100)} %" for k, v in h["learning"].items()), "text-green-800")
        points_chips(h["points"])
        ui.label(tr("Diese Stufe: {0} Punkte", h['stage_points']) + (tr(" (−{0} Abzug)", h['penalty']) if h["penalty"] else "")
                 ).classes("ptz-h3")
        with ui.row().classes("w-full justify-end"):
            ui.button(tr("Details ansehen"), on_click=dlg.close).props("color=primary unelevated")
    dlg.open()
