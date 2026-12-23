# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Influence tab of the team page: policy and infrastructure cards, buying influence tokens."""
from __future__ import annotations

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server.player.tab import Tab
from ptz.server.theme import INFLUENCE_ICONS, SEP, de


class InfluenceTab(Tab):
    @ui.refreshable_method
    def show(self):
        """Influence cards in two columns (policy, technology) and buying more influence tokens."""
        t = self.team()
        d = t["draft"]
        ed = core.editable(self.st, self.tid)
        free = t["influence_tokens"] - len(d["influence_new"])
        with ui.row().classes("items-center gap-2"):
            ui.label(tr("Einfluss-Token frei: {0}", free)).classes("ptz-h2").style("margin-top:0")
            ui.html("".join('<span class="ptz-tok infl"></span>' for _ in range(max(free, 0))))
        ui.label(tr("Jede Karte könnt ihr einmal im Spiel einsetzen. Bis zum Ende der Bauphase könnt ihr euch noch umentscheiden.")).classes(
            "ptz-sub")
        with ui.row().classes("w-full gap-4 items-start max-md:flex-wrap"):
            for group, when, keys in core.INFLUENCE_GROUPS:     # policy left (works now), infrastructure right (later)
                with ui.column().classes("flex-1 min-w-[280px] gap-3"):
                    with ui.column().classes("gap-0"):
                        ui.label(tr(group)).classes("ptz-h3 text-purple-900")
                        ui.label(tr(when)).classes("text-sm font-bold text-purple-700")
                    for key in keys:
                        name, desc = core.INFLUENCE[key]
                        used = key in t["influence_used"]
                        chosen = key in d["influence_new"]
                        with ui.card().classes("ptz-card ptz-tech w-full" + (" ptz-chosen" if chosen else "")
                                               + (" ptz-used" if used else "")).style("--tc:#7c3aed"):
                            with ui.row().classes("w-full items-center justify-between no-wrap gap-2"):
                                with ui.row().classes("items-center gap-2 no-wrap"):
                                    ui.icon(INFLUENCE_ICONS[key], size="sm").classes("text-purple-700")
                                    ui.label(name).classes("ptz-h3")
                                if chosen:
                                    ui.badge(tr("✔ Gewählt"), color="green-7").classes("text-sm shrink-0")
                                elif used:
                                    ui.badge(tr("✔ Aktiv"), color="grey-6").classes("text-sm shrink-0")
                            ui.label(desc).classes("text-base")
                            if key in core.INFLUENCE_DETAIL:
                                ui.label(core.INFLUENCE_DETAIL[key]).classes("ptz-muted")
                            fy = [y for y in core.stage_years() if y >= self.year()]   # policy: from this stage
                            if key == "flex" and fy:
                                fl = self.a["flexibility"]
                                ui.label(tr("Verschieben + Verzicht: ") + SEP.join(
                                    f"{y}: {de((fl['shift_mw'][y] + fl['shed_mw'][y]) / 1e3, 0)} GW"
                                    for y in fy)).classes("ptz-muted")
                            blocked = None if (used or chosen) else core.card_blocked(self.st, key)
                            if used:
                                ui.label(tr("✔ eingesetzt in Stufe {0}", t['influence_used'][key] + 1)).classes("text-green-700 font-bold")
                            elif blocked:
                                ui.label("🔒 " + blocked).classes("text-sm text-gray-700 font-medium")
                            else:
                                # explicit "on"/"off" (not a toggle): two devices pressing at once agree
                                ui.button(tr("Gewählt – zurücknehmen") if chosen else tr("Einsetzen"),
                                          on_click=lambda k=key, on=not chosen: self.page.act(core.set_influence, k, on)).props(
                                    ("outline" if chosen else "color=purple-8 unelevated") + ("" if ed else " disable"))
        price = self.cfg["influence_token_price"]
        with ui.row().classes("items-center gap-2 mt-3"):
            ui.button(tr("Einfluss-Token kaufen ({0} Bau-Token = {1} Mrd. €)", price, de(price * self.cfg['token_value_bn'], 0)),
                      on_click=lambda: self.page.act(core.buy_influence, 1)).props(
                "outline color=purple-8" + ("" if ed else " disable"))
            if d["influence_bought"]:
                ui.button(tr("Kauf zurücknehmen"), on_click=lambda: self.page.act(core.buy_influence, -1)).props("flat")
        ui.label(tr("Gekaufte Einfluss-Token erhöhen eure Kosten („Einfluss-Programme“).")).classes(
            "ptz-muted")
