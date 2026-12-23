# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Simulator tab of the team page: test the current plan in a normal weather year."""
from __future__ import annotations

import time

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server.player.blocks import dispatch_panel, results_block
from ptz.server.player.tab import Tab
from ptz.server.theme import SEP, de
from ptz.server.widgets import ask


class SimulatorTab(Tab):
    def show(self):
        """Simulate button, the last result of this stage and its comparison with the test before."""
        t = self.team()
        limit = self.cfg["simulations_per_stage"] + t.get("sims_extra", 0)
        left = max(0, limit - t["sims_used"])
        ui.label(tr("Der Simulator testet euren aktuellen Plan in einem normalen Wetterjahr, ohne Überraschung beim Verbrauch und ohne Katastrophe. Das echte Jahr kann schwieriger werden.")).classes("text-base")

        async def do_sim():
            btn.props("loading")
            err = await self.rt.simulate(self.tid)
            self.page.notify_err(err)
            self.page.body.refresh()
        btn = ui.button(tr("Simulieren ({0} von {1} übrig)", left, limit), icon="play_arrow", on_click=do_sim).props(
            "color=primary size=lg unelevated" + ("" if self.st["phase"] == "build" and left > 0 and self.tid not in self.rt.sim_running
                                                  else " disable"))
        if self.tid in self.rt.sim_running:
            ui.label(tr("Berechnung läuft … (ca. 5–15 Sekunden)")).classes("text-blue-700 font-bold")
        self.sim_log()
        res = self.rt.sim.get(self.tid)
        if res and res["stage"] == self.st["stage"]:
            ui.label(tr("Ergebnis der Simulation von {0} Uhr", time.strftime('%H:%M', time.localtime(res['time'])))).classes(
                "ptz-h2")
            self.outdated()
            if res.get("prev"):
                sim_compare(res)
            chart = {}   # the chart below is drawn later: "Warum?" lines jump through this
            results_block(res["summary"], {**res["eval"], "cap": res.get("cap"), "ctx": core.tip_context(self.st, self.tid, build=res.get("build")),
                                           "old_pv": core.old_pv_share(self.st, self.tid, res["stage"], res.get("cap"))},
                          self.st["stage"], self.cfg,
                          res["dispatch"], sim=True, on_jump=lambda s: chart["jump"](s))
            chart["jump"] = dispatch_panel(res["dispatch"], None, tr("Simulierte Stromversorgung"))

    @ui.refreshable_method
    def outdated(self):
        """Note when the plan changed after the simulation (on this or another device of the team)."""
        res = self.rt.sim.get(self.tid)
        if res and res["stage"] == self.st["stage"] and self.st["phase"] == "build" and res.get("plan") \
                and res["plan"] != core.plan_signature(self.st, self.tid):
            same = core.simulation_for_plan(self.st, self.tid)
            with ui.row().classes("items-center gap-2 w-full").style(
                    "background:#fff7ed;border:1px solid #fdba74;border-radius:8px;padding:8px 12px"):
                ui.icon("update", size="sm").classes("text-orange-700")
                if same is not None:   # an earlier plan was put back: its figures are in the table above
                    ui.label(tr("Euer Plan entspricht Test {0} (Zahlen in der Tabelle oben). Das Ergebnis unten gilt für "
                                "den Plan von {1} Uhr.", same, time.strftime('%H:%M', time.localtime(res['time'])))
                             ).classes("text-orange-900")
                else:
                    ui.label(tr("Ihr habt euren Plan seit diesem Test geändert – das Ergebnis gilt für den Plan von {0} "
                                "Uhr. Zum Prüfen erneut simulieren.", time.strftime('%H:%M', time.localtime(res['time'])))
                             ).classes("text-orange-900")


    def sim_log(self):
        """Table of this stage's tests with their key figures; each plan can be put back (best one starred)."""
        t = self.team()
        log = t.get("sim_log") or []
        if not log:
            return
        best = core.best_simulation(self.st, self.tid)
        sig = core.plan_signature(self.st, self.tid)   # several tests can have the same plan
        can = core.editable(self.st, self.tid) and not t.get("ready")
        ui.label(tr("Eure Testläufe in dieser Stufe")).classes("ptz-h2")
        heads = [tr("Test"), tr("Punkte"), tr("Lücke"), tr("CO₂-frei"), tr("CO₂"), tr("Kosten"), ""]
        with ui.element("div").classes("w-full").style("overflow-x:auto"):
            with ui.element("table").classes("ptz-table"):
                with ui.element("thead"), ui.element("tr"):
                    for h in heads:
                        with ui.element("th"):
                            ui.label(h)
                with ui.element("tbody"):
                    for e in reversed(log):   # newest first
                        star = e["no"] == best
                        with ui.element("tr").style("background:#fefce8" if star else ""):
                            with ui.element("td").style("text-align:left;white-space:nowrap"):
                                ui.label(("★ " if star else "") + tr("{0} · {1} Uhr", e["no"], time.strftime(
                                    "%H:%M", time.localtime(e["time"])))).classes("font-bold" if star else "")
                            for txt in (str(e["points"]), f"{de(e['lole'], 0)} h", f"{de(e['share'], 1)} %",
                                        f"{de(e['co2'], 1)} Mt", f"{de(e['eur'], 0)} €/MWh"):
                                with ui.element("td"):
                                    ui.label(txt)
                            with ui.element("td").style("text-align:left"):
                                if core.draft_signature(e["plan"]) == sig:
                                    ui.label(tr("aktueller Plan")).classes("text-green-700 font-bold whitespace-nowrap")
                                else:
                                    b = ui.button(tr("Wiederherstellen"), icon="restore",
                                                  on_click=lambda e=e: self.restore(e["no"])).props(
                                        "flat dense no-caps color=primary" + ("" if can else " disable")).mark(
                                        f"restore-{e['no']}")
                                    if not can and t.get("ready"):
                                        b.tooltip(tr("Erst „Doch noch ändern“"))
        ui.label(tr("★ = bester Test (meiste Punkte, dann wenigster CO₂-Ausstoß). Wiederherstellen setzt den Plan dieses "
                    "Tests zurück – Bau-Token, alte Kraftwerke, Umrüstung, Kredit und Einflusskarten – und kostet keine "
                    "Simulation.")).classes("ptz-muted")

    def restore(self, no: int):
        """Put back the plan of test `no`; ask first if the current plan was never tested (it would be lost)."""
        def go():
            if not self.page.notify_err(core.restore_simulation(self.st, self.tid, no)):
                ui.notify(tr("Plan von Test {0} wiederhergestellt.", no), type="positive")
                self.page.bump()
                self.page.header.refresh()
                self.page.body.refresh()
        if core.simulation_for_plan(self.st, self.tid) is None:
            ask(tr("Plan von Test {0} wiederherstellen?", no), go, tr("Ja, wiederherstellen"),
                text=tr("Euer aktueller Plan wurde noch nicht getestet und geht dabei verloren."),
                container=self.page.dialog_host)
        else:
            go()


def sim_compare(res: dict):
    """One line: what changed against the previous simulator test of this stage."""
    p, sm, ev = res["prev"], res["summary"], res["eval"]
    now_pts, old_pts = sum(ev["points"].values()), sum(p["points"].values())

    def arrow(old, new, unit, d=0, lower_better=True):
        if abs(new - old) < 0.5 * 10 ** -d:
            return tr("{0} {1} (gleich)", de(new, d), unit)
        good = (new < old) == lower_better
        col = "#15803d" if good else "#b91c1c"
        return f'{de(old, d)} → <b style="color:{col}">{de(new, d)}</b> {unit}'
    parts = [tr("Punkte {0}", arrow(old_pts, now_pts, '', 0, lower_better=False)),
             tr("Lücke {0}", arrow(p['lole'], sm['lole_hours'], 'h')),
             tr("CO₂-frei {0}", arrow(p['share'], sm['clean_share'], '%', 1, lower_better=False)),
             tr("CO₂ {0}", arrow(p['co2'], sm['co2_mt'], 'Mt', 1)),
             tr("Kosten {0}", arrow(p['eur'], ev['cost']['eur_per_mwh'], '€/MWh'))]
    ui.html(tr("<div class=\"ptz-card w-full\" style=\"padding:10px 14px;background:#eff6ff\"><b>Im Vergleich zum Test von {0} Uhr:</b> {1}</div>", time.strftime("%H:%M", time.localtime(p["time"])), SEP.join(parts))).classes("w-full")
