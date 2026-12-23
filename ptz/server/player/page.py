# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""The team page: header, tabs, actions and the 1-second sync with the game.

How it fits together: TeamPage builds the page once and keeps what this device shows (open tab, last state drawn).
Every change goes through act()/act_quiet(): a function of ptz.game.core changes the game state, then only the parts
that show it are redrawn. Other devices of the team and the game master see the change through the runtime's version
counter; tick() compares every second what this page has drawn with the game and redraws what is out of date.
The tabs are in their own modules (build, influence, simulator, results)."""
from __future__ import annotations

import time

from nicegui import app, ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server import final, rules
from ptz.server.player.build import BuildTab
from ptz.server.player.influence import InfluenceTab
from ptz.server.player.results import HistoryTab, ResultsTab, result_dialog
from ptz.server.player.simulator import SimulatorTab
from ptz.server.runtime import Runtime
from ptz.server.theme import PHASE_DE, SCROLL_JS, SEP, STAGE_LABELS, gw
from ptz.server.widgets import amount, ask, kv, show_timer, team_link_dialog, team_link_url

# tab name (German, also the key) -> icon
TABS = {"Bauen": "construction", "Einfluss": "how_to_vote", "Simulator": "insights", "Ergebnisse": "emoji_events",
        "Verlauf": "timeline", "Regeln": "menu_book"}
FINAL_TAB = "Endstand"   # shown first once the game is over (podium and debrief, like the projector)


def build_player(rt: Runtime, tid: str, solo: bool = False):
    """Team page of team `tid` (solo: the single-player game, the team controls the stages itself)."""
    TeamPage(rt, tid, solo)


class TeamPage:
    def __init__(self, rt: Runtime, tid: str, solo: bool = False):
        self.rt, self.tid, self.solo = rt, tid, solo
        self.st = rt.state
        self.cfg = self.st["cfg"]
        # what this device shows (not saved, not shared with the team's other devices)
        self.tab = FINAL_TAB if self.st["phase"] == "finished" else "Bauen"
        self.drawn = None                  # (view_key(), plan revision) the page shows right now
        self.results_seen = len(self.team()["history"])   # result pop-up for stages calculated after this
        self.overview_open, self.overview_stage = self.st["stage"] == 0, None
        self.input_at = 0.0                # last own input (other devices' changes wait a moment, see tick)
        self.noted_at = 0.0                # last "another device changed something" note
        self.warned = None                 # 2-minute warning shown for (stage, timer end)

        client = ui.context.client
        request = client.request
        self.secret = self.team()["secret"]   # this page was opened with it; a new link and code log it out
        self.base_url = f"{request.url.scheme}://{request.url.netloc}" if request is not None else ""
        if not solo:   # count the open pages of the team for the game master (several tabs of one browser count once)
            browser = str(app.storage.browser.get("id") or client.id)
            ip = request.client.host if request is not None and request.client else ""
            client.on_connect(lambda: rt.device_seen(tid, client.id, browser, ip))
            client.on_disconnect(lambda: rt.device_gone(tid, client.id))
            client.on_delete(lambda: rt.device_gone(tid, client.id))

        self.build_tab = BuildTab(self)
        self.influence_tab = InfluenceTab(self)
        self.simulator_tab = SimulatorTab(self)
        self.results_tab = ResultsTab(self)
        self.history_tab = HistoryTab(self)

        ui.add_head_html(SCROLL_JS)   # the page's CSS comes with app.page_frame
        with ui.header().classes("bg-white text-gray-900 shadow-sm px-3 py-2"):
            with ui.row().classes("w-full max-w-7xl mx-auto items-center no-wrap gap-3"):
                with ui.element("div").classes("flex-1 min-w-0"):
                    self.header()
                self.timer_label = ui.label("").classes("text-xl font-extrabold text-red-700")
        with ui.column().classes("w-full max-w-7xl mx-auto p-2 gap-2"):
            self.body()
        if not solo:
            with ui.row().classes("w-full justify-center sm:hidden mb-10"):
                ui.button(tr("Weiteres Gerät verbinden"), icon="devices", on_click=self.show_team_link).props(
                    "flat no-caps color=grey-8")
        self.dialog_host = ui.element("div")   # stable parent for dialogs (body and tabs get rebuilt)
        self.drawn = (self.view_key(), self.plan_rev())
        self.timer = ui.timer(1.0, self.tick)

    # ------------------------------------------------------------------ short names
    def team(self) -> dict:
        return self.st["teams"][self.tid]

    def year(self) -> int:
        return core.stage_years()[self.st["stage"]]

    # ------------------------------------------------------------------ actions
    def notify_err(self, err):
        if err:
            ui.notify(err, type="warning")
        return err

    def bump(self):
        """The plan changed: raise its revision (the team's other devices follow) and note this page as up to date."""
        t = self.team()
        t["rev"] = t.get("rev", 0) + 1
        self.rt.touch()
        self.drawn = (self.view_key(), self.plan_rev())

    def act(self, fn, *args):
        """Change the plan with fn(state, team id, *args) from ptz.game.core (returns an error text or None)."""
        self.input_at = time.monotonic()
        if self.notify_err(fn(self.st, self.tid, *args)):
            return
        self.bump()
        self.header.refresh()
        if self.tab == "Bauen" and self.st["phase"] == "build":
            self.build_tab.show.refresh()     # only the cards, not tabs/overview: keeps the page still
        else:
            self.body.refresh()
        ui.run_javascript("window.ptzKeepScroll && window.ptzKeepScroll()")   # back to where the click was

    def act_quiet(self, fn, *args, after=None):
        """For sliders: apply without rebuilding the tab (a rebuild would interrupt dragging)."""
        self.input_at = time.monotonic()
        if self.notify_err(fn(self.st, self.tid, *args)):
            self.body.refresh()
            return
        self.bump()
        self.header.refresh()
        self.build_tab.portfolio.refresh()
        if after:
            after()

    def set_ready(self, ready: bool):
        if self.st["phase"] != "build":   # stale button after the host closed the build phase
            self.body.refresh()
            return
        t = self.team()
        t["ready"] = ready
        t["status"] = "fertig gemeldet" if ready else "bearbeitet"
        self.bump()
        self.body.refresh()

    def confirm_draft(self, on_yes, title: str, yes_label: str):
        """Summary of the plan before "Fertig melden" (or, single player, before calculating the stage)."""
        s = core.draft_summary(self.st, self.tid)

        def summary():
            if s["builds"]:
                ui.label(tr("Neubau")).classes("ptz-h3")
                kv([(core.LABELS[t_], tr("{0} Token = +{1}", n, amount(t_, mw))) for t_, (n, mw) in s["builds"].items()])
            else:
                ui.label(tr("Kein Neubau in dieser Stufe.")).classes("ptz-sub")
            if s["convert"] > 0:
                kv([(tr("Umrüstung auf H₂"), gw(s["convert"]))])
            if s["retire"]:
                ui.label(tr("Endgültige Stilllegung (eure Entscheidung)")).classes("ptz-h3 text-red-700")
                kv([(core.LABELS[k], gw(v)) for k, v in s["retire"].items()])
            if s["forced"]:
                ui.label(tr("Kohleausstieg (Gesetz): {0} gehen vom Netz.", gw(s['forced']['coal']))).classes("ptz-sub")
            if s["influence"]:
                ui.label(tr("Einfluss-Maßnahmen: ") + ", ".join(core.INFLUENCE[k][0] for k in s["influence"])).classes(
                    "ptz-sub")
            if s["tokens_left"] > 0:
                ui.label(tr("⚠️ Noch {0} Bau-Token übrig – sie verfallen am Ende der Stufe.", s['tokens_left'])).classes(
                    "text-orange-700 font-bold")
            if s["influence_free"] > 0:
                ui.label(tr("ℹ️ {0} Einfluss-Token noch frei (bleiben für spätere Stufen).", s['influence_free'])).classes(
                    "ptz-sub")
        ask(title, on_yes, yes_label, body=summary, container=self.dialog_host, cancel_label=tr("Zurück"),
            width="max-w-xl")

    def show_team_link(self):
        t = self.team()
        url = team_link_url(self.base_url, self.st["pin"], self.tid, t["secret"])
        team_link_dialog(self.dialog_host, url, t["name"], core.team_short_code(self.st, self.tid),
                         f"{self.base_url}/join", self.st["pin"])
        self.rt.touch()   # a code made just now for a team of an older saved game is kept

    # ------------------------------------------------------------------ page parts
    @ui.refreshable_method
    def header(self):
        """Sticky header: team, stage, build tokens, points."""
        t = self.team()
        s = self.st["stage"]
        with ui.row().classes("w-full items-center justify-between no-wrap gap-3"):
            with ui.column().classes("gap-0 flex-1 overflow-hidden").style("min-width:6.5rem"):
                ui.label(f"⚡ {t['name']}").classes("text-lg font-extrabold truncate w-full")
                ui.label(tr("Stufe {0}/{1}{2}{3}{4}{5}", s + 1, self.cfg['stages'], SEP, STAGE_LABELS[s], SEP,
                            PHASE_DE[self.st['phase']])).classes("ptz-sub text-sm")
            if self.st["phase"] == "build":
                self.token_squares(t, s)
            if not self.solo:   # wide screens: in the header; phones: below the page (the header is full there)
                ui.button(icon="devices", on_click=self.show_team_link).props("flat round dense color=grey-8").classes(
                    "max-sm:hidden").tooltip(tr("Weiteres Gerät verbinden"))
            with ui.column().classes("items-end gap-0 shrink-0"):
                ui.label(tr("Punkte")).classes("ptz-muted")
                ui.label(str(core.total_points(t))).classes("ptz-big")

    def token_squares(self, t: dict, s: int):
        """Build tokens as squares: used ones filled, credit tokens outlined."""
        total, left = core.tokens_total(self.st, self.tid), core.tokens_left(self.st, self.tid)
        used = total - left
        base = self.cfg["build_tokens"][s] - t["draft"]["influence_bought"] * self.cfg["influence_token_price"]
        squares = "".join(f'<span class="ptz-tok{" used" if i < used else ""}{" credit" if i >= base else ""}"></span>'
                          for i in range(total))
        with ui.column().classes("items-center gap-0 min-w-0").style("max-width:46vw"):
            ui.label(tr("Bau-Token: {0} von {1} übrig", left, total)).classes("text-sm font-bold text-center")
            ui.html(tr("<div style=\"max-width:min(340px,100%);line-height:0\">{0}</div>", squares))

    @ui.refreshable_method
    def overview(self):
        """Stage timeline with the team's points (open in stage 1, later collapsed)."""
        if self.overview_stage != self.st["stage"]:
            self.overview_stage, self.overview_open = self.st["stage"], self.st["stage"] == 0
        with ui.expansion(tr("Übersicht: Stufen & eure Punkte"), icon="timeline", value=self.overview_open,
                          on_value_change=lambda e: setattr(self, "overview_open", e.value)).classes("w-full ptz-card"):
            rules.stage_timeline(self.cfg, self.st["stage"], self.team())

    @ui.refreshable_method
    def body(self):
        st = self.st
        if self.solo:
            self.solo_controls()
        if st["phase"] == "lobby":
            ui.label(tr("Ihr seid im Spiel. Die Spielleitung startet gleich Stufe 1. Schaut euch solange die Regeln an:")).classes(
                "text-lg mt-2")
            rules.build_rules(self.cfg, st["stage"], self.team())
            return
        if st["phase"] == "resolving":
            done, tot = self.rt.resolve_progress
            with ui.row().classes("items-center gap-3 mt-4"):
                ui.spinner(size="lg")
                ui.label(tr("Das Jahr wird simuliert … ({0}/{1} Teams)", done, tot)).classes("text-lg")
            return
        tab_list = ({FINAL_TAB: "military_tech", **TABS} if st["phase"] == "finished" else TABS)
        if st["phase"] != "finished":
            self.overview()
        if self.tab not in tab_list:
            self.tab = "Bauen"
        with ui.tabs().classes("w-full").props("dense inline-label outside-arrows mobile-arrows") as tabs:
            for name, icon in tab_list.items():
                ui.tab(name, label=tr(name), icon=icon)

        def switch(e):
            if e.value != self.tab:
                self.tab = e.value
                self.body.refresh()
        tabs.on_value_change(switch)
        draw = {"Bauen": self.build_tab.show, "Einfluss": self.influence_tab.show, "Simulator": self.simulator_tab.show,
                "Ergebnisse": self.results_tab.show, "Verlauf": self.history_tab.show,
                "Regeln": lambda: rules.build_rules(self.cfg, st["stage"], self.team()),
                FINAL_TAB: self.final_tab}
        with ui.tab_panels(tabs, value=self.tab, animated=False).classes("w-full bg-transparent"):
            for name in tab_list:
                with ui.tab_panel(name).classes("px-0"):
                    if name == self.tab:  # render only the visible tab (fast on phones, no hidden plots)
                        draw[name]()

    def final_tab(self):
        """End of the game: the projector's final view with downloads."""
        with ui.card().classes("w-full ptz-card bg-amber-50"):
            ui.label(tr("🏆 Spiel beendet – {0} Punkte für {1}", core.total_points(self.team()), self.team()["name"])).classes("ptz-h2").style("margin-top:0")
            ui.label(tr("Die Auswertung aller Teams – zum Nachlesen, Drucken oder Speichern.")).classes("ptz-sub")
            final.downloads_row(self.st)
        final.final_view(self.st)

    def solo_controls(self):
        """Single player: the buttons the game master has in a group game."""
        st, rt = self.st, self.rt
        with ui.row().classes("gap-2 my-2 items-center"):
            if st["phase"] == "lobby":
                ui.button(tr("Spiel starten"), on_click=lambda: (core.start_stage(st), rt.touch(), self.refresh_all())
                          ).props("color=primary unelevated")
            elif st["phase"] == "build":
                async def close():
                    await rt.close_and_resolve()
                    self.tab = "Ergebnisse"
                    self.refresh_all()
                    self.check_new_results()
                ui.button(tr("Stufe abschließen & berechnen"), icon="play_arrow", on_click=lambda: self.confirm_draft(
                    close, tr("Stufe abschließen?"), tr("Ja, berechnen"))).props("color=positive size=lg unelevated")
            elif st["phase"] == "resolving":
                ui.spinner(size="lg")
                ui.label(tr("Das Jahr wird simuliert …")).classes("text-lg")
            elif st["phase"] == "results":
                def nxt():
                    if st["phase"] != "results":
                        return self.refresh_all()
                    core.next_stage(st)
                    rt.touch()
                    self.tab = "Bauen" if st["phase"] == "build" else FINAL_TAB
                    self.refresh_all()
                ui.button(tr("Weiter zur nächsten Stufe") if st["stage"] < self.cfg["stages"] - 1 else tr("Spiel beenden"),
                          icon="arrow_forward", on_click=nxt).props("color=primary size=lg unelevated")
            elif st["phase"] == "finished":
                ui.label(tr("Spiel beendet – {0} Punkte", core.total_points(self.team()))).classes("ptz-h2")
                ui.button(tr("Neues Einzelspiel"), on_click=lambda: ui.navigate.to("/solo?neu=1")).props("outline")

    # ------------------------------------------------------------------ keeping up with the game
    def view_key(self) -> tuple:
        """Everything apart from the plan itself that decides what the page shows."""
        t, rt = self.team(), self.rt
        return (self.st["phase"], self.st["stage"], len(t["history"]), t.get("sims_extra", 0), t["sims_used"],
                self.tid in rt.sim_running, rt.resolve_progress if self.st["phase"] == "resolving" else None,
                rt.sim.get(self.tid, {}).get("time"), self.cfg["simulations_per_stage"])

    def plan_rev(self) -> int:
        """Revision of the team's plan: goes up with every change on any device of the team."""
        return self.team().get("rev", 0)

    def refresh_all(self):
        self.drawn = (self.view_key(), self.plan_rev())
        self.header.refresh()
        self.body.refresh()

    def refresh_after_team_change(self):
        """Another device of the team changed the plan: redraw only what shows the plan, not the whole page (keeps the
        scroll position, open sections and charts), and say so now and then."""
        self.header.refresh()
        if self.st["phase"] == "build":
            if self.tab == "Bauen":
                self.build_tab.show.refresh()
            elif self.tab == "Einfluss":
                self.influence_tab.show.refresh()
            elif self.tab == "Simulator":
                self.simulator_tab.outdated.refresh()
        if time.monotonic() - self.noted_at > 20:
            self.noted_at = time.monotonic()
            ui.notify(tr("Ein anderes Gerät eures Teams hat etwas geändert."), type="info", position="bottom",
                      timeout=2500)

    def check_new_results(self):
        hist = self.team()["history"]
        if len(hist) > self.results_seen:
            self.results_seen = len(hist)
            result_dialog(self.dialog_host, self.st, hist[-1])

    def leave(self, target: str):
        self.timer.cancel()
        ui.navigate.to(target)

    def tick(self):
        st = self.st
        if self.tid not in st["teams"]:                     # removed by the game master
            return self.leave(f"/join?pin={st['pin']}" if not self.solo else "/")
        if self.team()["secret"] != self.secret:            # the game master made a new link and code
            return self.leave(f"/join?pin={st['pin']}")
        show_timer(self.timer_label, st)
        if st["phase"] == "build" and st.get("timer_end"):
            rest = st["timer_end"] - time.time()
            key = (st["stage"], round(st["timer_end"]))     # again after the game master adds time
            if 0 < rest <= 120 and self.warned != key:
                self.warned = key
                if not self.team().get("ready"):
                    ui.notify(tr("Noch 2 Minuten: Testet jetzt und drückt dann „Fertig melden“!"), type="warning",
                              position="top", timeout=10000, progress=True)
        view, rev = self.view_key(), self.plan_rev()
        old_view, old_rev = self.drawn or (None, None)
        if view == old_view:
            if rev != old_rev:                               # only the plan: another device of the team changed it
                if time.monotonic() - self.input_at < 2.0:
                    return   # this device is in the middle of an input (e.g. dragging a slider): try again next second
                self.drawn = (view, rev)
                self.refresh_after_team_change()
            return
        if old_view is None or view[:2] != old_view[:2]:     # new phase or stage: open the fitting tab
            if st["phase"] == "finished":
                self.tab = FINAL_TAB                          # the game master started the award ceremony
            elif st["phase"] == "results":
                self.tab = "Ergebnisse"
            elif st["phase"] == "build":
                self.tab = "Bauen"
        self.refresh_all()
        self.check_new_results()
