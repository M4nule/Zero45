# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build tab of the team page: cards for new plants, hydrogen, existing plants, fixed plants, financing, "Fertig
melden" - and the panel "Euer Kraftwerkspark" next to them."""
from __future__ import annotations

from nicegui import ui

from ptz.engine.model import capacity_factors, demand_total_twh, fixed_capacities, peak_demand_mw
from ptz.game import core
from ptz.i18n import tr
from ptz.server.player.tab import Tab, slider_value
from ptz.server.theme import SEP, de, gw, tcolor, tdesc, ticon
from ptz.server.widgets import amount, info_button, kv, risk_badge, section_title

# sections of new plants: title, intro, technologies
SECTIONS = [
    ("Wind & Sonne", "Günstige Energie – aber nur, wenn Wind weht oder die Sonne scheint.",
     ["onwind", "offwind", "solar_utility", "solar_rooftop"]),
    ("Speicher & Flexibilität", "Verschieben Strom von Überschuss- in Knappheitsstunden.", ["battery", "biomass_flex"]),
    ("Steuerbare Kraftwerke", "Liefern auch bei Dunkelflaute – mit Erdgas oder, umgerüstet, mit Wasserstoff.",
     ["gas_new"]),
    ("Wasserstoff", "Drei Bausteine, die zusammenpassen müssen: Elektrolyse macht aus Ökostrom Wasserstoff, "
                    "der Speicher bewahrt ihn für Wochen auf, umgerüstete Gasturbinen machen wieder Strom daraus.",
     ["h2_package", "h2_storage"]),
]
FIXED_KEYS_UI = ("battery_old", "phs", "waste", "other_fossil", "reserve")
PANEL_COLORS = {"Wind": "#3b82c4", "Sonne": "#e9b10e", "Speicher": "#c2549d", "Steuerbar CO₂-frei": "#3f8f3f",
                "Steuerbar fossil": "#d64545", "Wasserstoff-Elektrolyse": "#8e5bd6", "Flexible Verbraucher": "#0891b2"}


class BuildTab(Tab):
    def team(self) -> dict:
        """After the stage was booked: the team as at the start of the stage, so the plan is not counted twice."""
        return core.plan_view(self.st, self.tid)

    @ui.refreshable_method
    def show(self):
        """The whole tab (redrawn after each change; the panel alone for slider moves, see TeamPage.act_quiet)."""
        t = self.team()
        y = self.year()
        ed = core.editable(self.st, self.tid)
        d = t["draft"]
        if self.st["phase"] != "build":
            ui.label(tr("Das Spiel ist beendet. Hier seht ihr euren Plan der letzten Stufe.") if self.st["phase"] == "finished"
                     else tr("Die Bauphase ist geschlossen. Wartet auf die Spielleitung.")).classes("text-orange-700 font-bold")
        pr = self.a["prices"]
        ui.label(tr("Annahmen {0}: Verbrauch {1} TWh (inkl. Netzverluste, ohne Elektrolyse){2}CO₂-Preis {3} €/t{4}1 Bau-Token = {5} Mrd. €", y, de(demand_total_twh(y), 0), SEP, de(pr['co2'][y], 0), SEP, de(self.cfg['token_value_bn'], 0))).classes("ptz-sub")
        with ui.row().classes("w-full items-start gap-4 no-wrap max-lg:flex-wrap"):
            with ui.column().classes("flex-1 min-w-0 gap-2"):
                no = self.new_plants(t, d, ed)
                self.existing_plants(no + 1, ed)
                self.fixed_plants(no + 2, t, y)
                self.financing(no + 3, d, ed)
                if self.st["phase"] == "build" and not self.page.solo:
                    self.ready_button(t)
            with ui.column().classes("w-full lg:w-80 shrink-0 lg:sticky").style("top: 110px"):
                self.portfolio()

    def new_plants(self, t: dict, d: dict, ed: bool) -> int:
        """Sections 1-4: cards for new plants (hydrogen locked until an influence card unlocks it). Returns the last
        section number."""
        no = 0
        for title, intro, techs in SECTIONS:
            no += 1
            if techs[0] == "h2_package" and not core.h2_available(self.st, self.tid):
                self.h2_locked_note(no, t, d)      # one line instead of three greyed-out cards
                continue
            section_title(no, tr(title), tr(intro))
            if techs[0] == "h2_package" and not core.h2_available(self.st, self.tid, "h2_package") \
                    and not d["build"]["h2_package"]:
                techs = [x for x in techs if x != "h2_package"]
                if core.is_last_stage(self.st):
                    txt = tr("Ihr bekommt Wasserstoff über das Netz. Eigene Elektrolyse ist in der letzten Stufe nicht mehr möglich.")
                else:
                    txt = tr("Ihr bekommt Wasserstoff über das Netz. Für eigene Elektrolyse braucht ihr zusätzlich die Karte „Demonstrationsprogramm Wasserstoff“ (wirkt ab der nächsten Stufe) und Überschuss aus Wind und Sonne, sonst steht sie still.")
                ui.label(txt).classes("ptz-muted")
            with ui.grid().classes("w-full gap-3 grid-cols-1 md:grid-cols-2"):
                for tech in techs:
                    self.tech_card(tech, ed)
            if techs[-1] == "h2_storage":
                self.h2_section(t, d, ed)
        return no

    def existing_plants(self, no: int, ed: bool):
        section_title(no, tr("Bestehende Kraftwerke"), tr("Weiterbetreiben kostet jedes Jahr Wartung und Personal. Stilllegen ist endgültig."))
        with ui.grid().classes("w-full gap-3 grid-cols-1 md:grid-cols-2"):
            for k in core.EXISTING:
                if k != "ror":        # run-of-river: nobody retires it, shown with the fixed plants
                    self.existing_card(k, ed)

    def fixed_plants(self, no: int, t: dict, y: int):
        """Plants every portfolio has (collapsed list) and the interconnectors."""
        section_title(no, tr("Feste Anlagen"), tr("Hat jedes Team. Ihr könnt sie nicht ausbauen oder stilllegen."))
        fixed = fixed_capacities(y)
        fb = self.a["fixed_blocks"]
        with ui.expansion(tr("Anzeigen"), icon="lock", caption=self.fixed_changes()).classes("w-full ptz-card"):
            kv([(tr("Laufwasser"), tr("{0}{1}klein, gleichmäßig, CO₂-frei", gw(t['cap']['ror']), SEP)),
                (tr("Pumpspeicher"), tr("{0}{1}ca. {2} h", gw(fixed['phs']), SEP, fb['phs']['hours'])),
                (tr("Großbatterien (Bestand)"), tr("{0}{1}{2}1-h-Speicher, gehen bis 2045 vom Netz", gw(fixed['battery_old']), self.fleet_next(t, 'battery_old'), SEP)),
                (tr("Abfallverbrennung"), tr("{0}{1}läuft immer, halb erneuerbar", gw(fixed['waste']), SEP)),
                (tr("Öl & Sonstige"), tr("{0}{1}{2}fossil, ab Stufe 3 stillgelegt", gw(fixed['other_fossil']), self.fleet_next(t, 'other_fossil'), SEP)),
                (tr("Netz- & Kapazitätsreserve"), tr("{0}{1}{2}nur bei Knappheit, fossil", gw(fixed['reserve']), self.fleet_next(t, 'reserve'), SEP))])
        with ui.card().classes("ptz-card ptz-tech w-full").style(f"--tc:{tcolor('trade')}"):
            with ui.row().classes("items-center gap-1"):
                ui.icon(ticon("trade"), size="sm").style(f"color:{tcolor('trade')}")
                ui.label(tr("Import & Export")).classes("ptz-h3")
                info_button(tr("Strom kommt aus den Nachbarländern, wenn er dort übrig und günstig ist. Bei Flaute in ganz Europa ist er knapp und teuer. Importe zählen nicht als CO₂-frei, euer exportierter Ökostrom zählt mit."))
            nxt = core.stage_years()[min(self.st["stage"] + 1, len(core.stage_years()) - 1)]
            kv([(tr("Leitungen ins Ausland"), gw(core.trade_cap(self.st, self.tid, y))),
                (tr("Nächste Stufe"), gw(core.trade_cap(self.st, self.tid, nxt)))])
            if not core.is_last_stage(self.st):
                ui.label(tr("Mehr Leitungen: Einfluss-Karte „Netzausbau Europa“ (ab der nächsten Stufe).")).classes("ptz-muted")

    def financing(self, no: int, d: dict, ed: bool):
        section_title(no, tr("Finanzierung"), tr("Bis zu {0} zusätzliche Bau-Token auf Kredit. Sie kosten {1} % Aufschlag – aber nur, wenn ihr sie nutzt.", self.cfg['max_borrow_tokens'], int(self.cfg['borrow_premium'] * 100)))
        with ui.card().classes("ptz-card w-full"):
            with ui.row().classes("items-center gap-3 ptz-ctl"):
                ui.label(tr("Kredit-Token")).classes("ptz-h3")
                ui.button(icon="remove", on_click=lambda: self.page.act(core.set_borrow, self.team()["draft"]["borrow"] - 1)).props(
                    "round unelevated color=grey-4 text-color=black" + ("" if ed and d["borrow"] > 0 else " disable"))
                ui.label(str(d["borrow"])).classes("text-2xl font-extrabold w-8 text-center")
                ui.button(icon="add", on_click=lambda: self.page.act(core.set_borrow, self.team()["draft"]["borrow"] + 1)).props(
                    "round unelevated color=orange-9" + ("" if ed else " disable"))
                if d["borrow"]:
                    ui.label(tr("davon genutzt: {0}", core.credit_used(self.st, self.tid))).classes("text-base")

    def ready_button(self, t: dict):
        with ui.row().classes("mt-4 items-center gap-3"):
            if t.get("ready"):
                ui.label(tr("✔ Fertig gemeldet")).classes("text-green-700 font-bold text-lg")
                ui.button(tr("Doch noch ändern"), on_click=lambda: self.page.set_ready(False)).props("outline")
            else:
                ui.button(tr("Fertig melden"), icon="check", on_click=lambda: self.page.confirm_draft(
                    lambda: self.page.set_ready(True), tr("Fertig melden?"), tr("Ja, fertig"))).props(
                    "color=positive size=lg unelevated")

    @ui.refreshable_method
    def portfolio(self):
        """Panel "Euer Kraftwerkspark": capacity at the start of the stage → with this plan, firm capacity."""
        before = core.cap_groups(core.stage_start_cap(self.st, self.tid))
        cap = core.portfolio(self.st, self.tid)
        after = core.cap_groups(cap)
        mx = max(max(after.values()), max(before.values()), 1)
        with ui.card().classes("ptz-card w-full"):
            ui.label(tr("Euer Kraftwerkspark")).classes("ptz-h3")
            ui.label(tr("Leistung zu Beginn der Stufe → mit eurem Plan")).classes("ptz-muted")
            for g, v in after.items():
                b = before[g]
                diff = v - b
                dtxt = "" if abs(diff) < 50 else (f' <span style="color:{"#15803d" if diff > 0 else "#b91c1c"}">'
                                                   f'({"+" if diff > 0 else "−"}{de(abs(diff) / 1e3)})</span>')
                ui.html(f'<div class="w-full"><div class="flex justify-between text-sm"><span>{tr(g)}</span>'
                        f'<span class="ptz-num"><b>{de(v / 1e3)} GW</b>{dtxt}</span></div>'
                        f'<div class="ptz-bar"><div style="width:{100 * v / mx:.1f}%;background:{PANEL_COLORS[g]}"></div>'
                        f'</div></div>').classes("w-full")
            if cap.get("h2_storage", 0) > 1 or cap.get("h2_import", 0) > 1 or core.h2_warnings(cap):
                ui.html(tr("<div class=\"text-sm\">Wasserstoff-Speicher: <b>{0}</b><br>{1}</div>", amount("h2_storage", cap.get("h2_storage", 0)), self.h2_status_html())).classes("w-full")
            firm = core.firm_capacity(cap)
            peak = peak_demand_mw(self.year())
            short = core.short_term_capacity(cap)
            trade = cap.get("trade", 0.0)
            margin = 100 * (firm / peak - 1)                     # power plants only (long Dunkelflaute): neutral
            margin2 = 100 * ((firm + short) / peak - 1)          # + storage & flexibility (evening peak)
            margin3 = 100 * ((firm + short + trade) / peak - 1)  # + interconnectors (imports, if available)

            def light(m, green, yellow):
                col = "#15803d" if m >= green else ("#ca8a04" if m >= yellow else "#b91c1c")
                return (f'<span style="color:{col};font-weight:700">●&nbsp;{"+" if m >= 0 else ""}{de(m, 0)}&nbsp;%'
                        '</span>')

            ui.separator()
            with ui.row().classes("items-center gap-1"):
                ui.label(tr("Gesicherte Leistung")).classes("font-bold")
                info_button(
                    tr("<b>Kraftwerke</b> ({0}): alles, was auch in einer tagelangen Dunkelflaute Strom liefert. Wind und Sonne zählen nicht, Laufwasser zur Hälfte. H₂-Turbinen zählen nur so weit, wie ihr Wasserstoff 2 Wochen reicht (so lange dauert die kalte Dunkelflaute im Spiel).<br><br><b>Speicher & Flex</b> (bis {1}): Batterien, Pumpspeicher und flexible Verbraucher helfen am Abend, sind aber nach einigen Stunden erschöpft. Ampel: grün ab +10 %, gelb ab 0 %.<br><br><b>Leitungen</b> (bis {2}): Import hilft nur, wenn die Nachbarn Strom übrig haben. Bei Flaute in ganz Europa fehlt er. Deshalb ist diese Ampel strenger: grün ab +30 %, gelb ab +15 %.<br><br>Sind beide Ampeln grün, habt ihr meist auch in schwierigen Wintern kaum Lücken. <b>Ausnahme: H₂-Turbinen.</b> Geht euer Wasserstoff in einem schwierigen Winter aus, fehlt trotz grüner Ampeln Strom. Verglichen wird mit der Spitzenlast im normalen Jahr; in schwierigen Jahren liegt sie höher.", gw(firm, 0), gw(short, 0), gw(trade, 0)))
            turb = cap.get("gas_new_h2", 0.0)
            if turb > 1 and core.h2_firm(cap) < turb - 50:
                ui.html(tr("<div class=\"text-sm\" style=\"color:#b45309\">H₂-Turbinen: {0}, davon gesichert {1}. Der Wasserstoff reicht nicht für 2 Wochen Volllast.</div>", gw(turb), gw(core.h2_firm(cap))))
            kv([(tr("Gesichert / Spitzenlast"), f"{de(firm / 1e3, 0)}&nbsp;/&nbsp;{de(peak / 1e3, 0)}&nbsp;GW"),
                (tr("Nur Kraftwerke"), f'<span style="color:#4b5563">{"+" if margin >= 0 else ""}{de(margin, 0)}&nbsp;%</span>'),
                (tr("+ Speicher & Flex"), light(margin2, 10, 0)),
                (tr("+ Leitungen"), light(margin3, 30, 15))])
            if self.st["phase"] == "build":
                used = core.tokens_total(self.st, self.tid) - core.tokens_left(self.st, self.tid)
                ui.separator()
                kv([(tr("Investition diese Stufe"), tr("{0} Mrd. €", de(used * self.cfg['token_value_bn'], 0))),
                    (tr("Genutzte Kredit-Token"), str(core.credit_used(self.st, self.tid)))])

    # ---------------------------------------------------------------- cards
    def tech_card(self, tech: str, ed: bool):
        t = self.team()
        d = t["draft"]
        y = self.year()
        ok, why = core.can_build(self.st, self.tid, tech)
        locked = not ok and d["build"][tech] == 0
        per = core.mw_per_token(t, tech, y, self.cfg)
        add = d["build"][tech] * per            # this stage's draft
        cf = capacity_factors(y)
        inv = core.invest_eur_kw(tech, y) * t["learn"][tech]
        learn = 1 - t["learn"][tech]

        def built_txt(before: float) -> str:
            """'Bisher gebaut' with the effect of this stage's tokens: 14,4 GW → 28,8 GW."""
            if add <= 0:
                return amount(tech, before)
            return f'{amount(tech, before)} → <b style="color:{tcolor(tech)}">{amount(tech, before + add)}</b>'

        unit = "€/kWh H₂" if tech == "h2_storage" else "€/kW"
        info = [tdesc(tech), tr("Kosten: {0} {1}", de(inv, 2 if tech == 'h2_storage' else 0), unit)
                + (tr(" (−{0} % durch eigenen Lerneffekt)", de(100 * learn, 0)) if learn > 0.001 else "")]
        if tech in ("onwind", "offwind", "solar_utility", "solar_rooftop"):
            old_key = tech + "_old" if tech in ("onwind", "offwind") else tech
            built = t["cap"][tech] if tech in ("onwind", "offwind") else t["cap"][tech] - t["start_cap"].get(tech, 0.0)
            rows = [(tr("Bisher gebaut"), built_txt(built)),
                    (tr("Altanlagen"), f"{gw(core.old_fleet(t, old_key, y))}{self.fleet_next(t, old_key)}"),
                    (tr("Auslastung"), f"Ø {de(cf[tech], 0)} %")]
            if tech in ("onwind", "offwind"):
                info.append(tr("Auslastung der Altanlagen: Ø {0} % (kleinere, ältere Anlagen).", de(cf[tech + '_old'], 0)))
        elif tech == "battery":
            rows = [(tr("Bisher gebaut"), built_txt(t["cap"][tech])),
                    (tr("Altanlagen (1 h)"), f"{gw(fixed_capacities(y)['battery_old'])}{self.fleet_next(t, 'battery_old')}")]
        elif tech == "biomass_flex":
            room = max(0.0, core.flex_max(self.st, self.tid) - core.flex_built(self.st, self.tid))
            rows = [(tr("Bisher gebaut"), built_txt(t["cap"][tech])), (tr("Noch möglich"), gw(room))]
        elif tech == "h2_package":
            eff = self.a["technologies"]["h2_package"]["electrolyser_efficiency"][y]
            rows = [(tr("Bisher gebaut"), built_txt(t["cap"][tech])), (tr("Läuft mit"), tr("Strom eurer neuen Wind- und Solaranlagen oder Überschuss")),
                    (tr("Braucht"), tr("Speicher + umgerüstete Gasturbinen"))]
            info.append(tr("Wirkungsgrad {0} % (Strom → Wasserstoff). Elektrolyse nutzt nur Ökostrom: den Strom eurer selbst gebauten Wind- und Solaranlagen oder Überschuss in Deutschland. Import und Strom aus Kohle oder Gas nutzt sie nie (EU-Regeln für grünen Wasserstoff). Was sie verbraucht, fehlt woanders: Dort springen andere Kraftwerke oder Importe ein.", de(eff * 100, 0)))
        elif tech == "h2_storage":
            e_t = self.a["technologies"]["gas_new"]["efficiency"]
            rows = [(tr("Bisher gebaut"), built_txt(t["cap"][tech])),
                    (tr("Braucht"), tr("Elektrolyse oder Wasserstoff-Netz + umgerüstete Gasturbinen"))]
            info.append(tr("Aus 1 TWh Wasserstoff machen die Gasturbinen ≈ {0} TWh Strom.", de(e_t, 2)))
        else:
            eff = self.a["technologies"]["gas_new"]["efficiency"]
            h2 = t["cap"]["gas_new_h2"]
            rows = [(tr("Bisher gebaut"), built_txt(t["cap"][tech] + h2))]
            if h2 > 1:
                rows.append((tr("davon auf H₂"), gw(h2)))
            rest = core.unconverted_mw(self.st, self.tid)
            if rest > core.CONVERT_STEP:   # reminder: turbines added after the conversion (or never converted)
                rows.append((tr("Noch mit Erdgas"), f'<span style="color:#b45309">{gw(rest)}</span>'))
            info.append(tr("Gasturbine mit {0} % Wirkungsgrad; jederzeit startbereit.", de(eff * 100, 0)))
        rows.append((tr("pro Token"), f'<span style="color:{tcolor(tech)};font-size:1.05rem">+{amount(tech, per)}</span>'))
        with ui.card().classes("ptz-card ptz-tech w-full" + (" opacity-60" if locked else "")).style(
                f"--tc:{tcolor(tech)}"):
            with ui.row().classes("w-full items-center justify-between no-wrap"):
                with ui.row().classes("items-center gap-1 no-wrap min-w-0"):
                    ui.icon(ticon(tech), size="sm").style(f"color:{tcolor(tech)}")
                    ui.label(core.LABELS[tech]).classes("ptz-h3 truncate")
                    info_button("<br><br>".join(info))
                risk_badge(self.cfg["backlash_risk"][tech])
            kv(rows)
            self.risk_note(tech)
            if tech == "h2_package":
                self.electrolysis_note()
            if locked:
                ui.label("🔒 " + why).classes("text-sm text-red-700 font-medium")
            with ui.row().classes("items-center gap-3 ptz-ctl mt-auto"):
                ui.button(icon="remove", on_click=lambda x=tech: self.page.act(core.change_build, x, -1)).props(
                    "round unelevated color=grey-4 text-color=black" + ("" if ed and d["build"][tech] > 0 else " disable")
                ).mark(f"remove_{tech}")   # markers: names for the page tests
                ui.label(str(d["build"][tech])).classes("text-2xl font-extrabold w-8 text-center ptz-num")
                ui.button(icon="add", on_click=lambda x=tech: self.page.act(core.change_build, x, 1)).props(
                    "round unelevated color=primary" + ("" if ed and ok else " disable")).mark(f"add_{tech}")
                if d["build"][tech]:
                    ui.label(f"= +{amount(tech, add)}").classes("text-lg font-bold").style(f"color:{tcolor(tech)}")

    def risk_note(self, tech: str):
        """Chance of protests with the current plan, and what they would do (last stage: half of the plan stopped)."""
        p = core.backlash_probability(self.st, self.tid, tech)
        if p < 0.005:
            return
        last = core.is_last_stage(self.st)
        if tech in core.NEW_TECHS:
            what = (tr("Kommt es dazu, wird die Hälfte davon nicht gebaut.") if last
                    else tr("Kommt es dazu, könnt ihr in der nächsten Stufe nichts davon dazubauen."))
        else:
            what = (tr("Kommt es dazu, geht die Hälfte vom Netz.") if last else tr("Kommt es dazu, muss in der nächsten Stufe alles davon vom Netz."))
        ui.label(tr("Protest-Risiko: {0} %. {1}", de(100 * p, 0), what)).classes(
            "text-sm " + ("text-red-700 font-medium" if p >= 0.15 else "text-orange-800"))

    def electrolysis_note(self):
        """After a simulator test: how many full-load hours the electrolysers ran (they need surplus power)."""
        from ptz.game import runner
        res = self.rt.sim.get(self.tid)
        if not res or res.get("stage") != self.st["stage"]:
            return
        hours = runner.electrolysis_hours(res["summary"], res.get("cap"))
        if hours is None:
            return
        low = hours < 1500
        ui.label(tr("Letzter Test: {0} Volllaststunden", de(hours, 0))
                 + (tr(" – zu wenig Überschuss aus Wind und Sonne") if low else "")).classes(
            "text-sm " + ("text-red-700 font-medium" if low else "text-green-800"))

    def fleet_next(self, t: dict, key: str) -> str:
        """' → nächste Stufe X GW' for the ageing start fleet (empty in the last stage or without change)."""
        years = core.stage_years()
        s = self.st["stage"]
        if s + 1 >= len(years):
            return ""
        y0, y1 = years[s], years[s + 1]
        if key in FIXED_KEYS_UI:
            now, nxt = fixed_capacities(y0)[key], fixed_capacities(y1)[key]
        else:
            now, nxt = core.old_fleet(t, key, y0), core.old_fleet(t, key, y1)
        if now - nxt < 50:
            return ""
        return tr(" <span style=\"color:#b45309\">→ {0} GW ab {1}</span>", de(nxt / 1e3), y1 - 4)

    def fixed_changes(self) -> str:
        """Short note for the collapsed 'Feste Anlagen' header: what shrinks in the next stage."""
        years = core.stage_years()
        s = self.st["stage"]
        if s + 1 >= len(years):
            return ""
        f0, f1 = fixed_capacities(years[s]), fixed_capacities(years[s + 1])
        names = {"battery_old": tr("Großbatterien"), "other_fossil": tr("Öl & Sonstige"), "reserve": tr("Reserve")}
        parts = [tr("{0} {1} → {2} GW", n, de(f0[k] / 1e3), de(f1[k] / 1e3)) for k, n in names.items() if f0[k] - f1[k] >= 50]
        return (tr("Nächste Stufe: ") + ", ".join(parts)) if parts else tr("Keine Änderung in der nächsten Stufe")

    def existing_card(self, k: str, ed: bool):
        t = self.team()
        d = t["draft"]
        coal_max = self.a["existing_params"]["coal_max_mw"][self.year()]
        mx = t["cap"][k] if k != "coal" else min(t["cap"][k], coal_max)
        if k in t["blocked"]:
            mx = 0
        with ui.card().classes("ptz-card ptz-tech w-full").style(f"--tc:{tcolor(k)}"):
            with ui.row().classes("w-full items-center justify-between no-wrap"):
                with ui.row().classes("items-center gap-1 no-wrap"):
                    ui.icon(ticon(k), size="sm").style(f"color:{tcolor(k)}")
                    ui.label(core.LABELS[k]).classes("ptz-h3")
                    if k == "coal":
                        info_button(tr("Kohle läuft immer mit mindestens 15 % Leistung (Fernwärme, Tagebau), auch wenn Wind und Sonne genug liefern. Sie lässt sich nur langsam regeln und stößt am meisten CO₂ aus."))
                risk_badge(self.cfg["backlash_risk"][k])

            def status_html() -> str:
                keep, have = self.team()["draft"]["keep"][k], self.team()["cap"][k]
                allowed = min(have, coal_max) if k == "coal" else have
                txt = tr("<b>{0}</b> von {1} weiterbetreiben", gw(keep), gw(allowed))
                if have - allowed > 50:
                    txt += tr("<br><span class=\"ptz-sub\">{0} gehen durch den Kohleausstieg vom Netz</span>", gw(have - allowed))
                if allowed - keep > 50:
                    txt += (tr("<br><span style=\"color:#b91c1c;font-weight:700\">{0} werden endgültig stillgelegt</span>", gw(allowed - keep)))
                return f'<div class="text-base">{txt}</div>'
            status = ui.html(status_html())
            if k == "coal":
                ui.label(tr("Kohleausstieg: in dieser Stufe höchstens {0}.", gw(coal_max))).classes("ptz-muted")
            if k == "biomass":
                ui.label(tr("Energie begrenzt (~{0} TWh/Jahr). Flexibilisieren geht bis zur dreifachen Leistung.", de(self.a['existing_params']['biomass']['energy_twh'], 0))).classes("ptz-muted")
            if k in t["blocked"]:
                ui.label(tr("⚠️ Nach Protesten: muss in dieser Stufe vom Netz")).classes("text-sm text-red-700")
            self.risk_note(k)
            if mx > 0:
                sl = ui.slider(min=0, max=round(mx / 1e3, 1), step=0.1, value=round(d["keep"][k] / 1e3, 1)).props(
                    "" if ed else "disable")

                def on_keep(e, x=k, lab=status):
                    v = slider_value(e)
                    if v is None:
                        return
                    self.page.act_quiet(core.set_keep, x, v * 1e3, after=lambda: lab.set_content(status_html()))
                sl.on("update:model-value", on_keep, throttle=0.3)

    # ---------------------------------------------------------------- hydrogen: conversion + status
    def h2_status_html(self) -> str:
        cap = core.portfolio(self.st, self.tid)
        r = core.h2_reach(cap)
        lines = []
        rest = core.unconverted_mw(self.st, self.tid)
        if rest > core.CONVERT_STEP:
            lines.append(f'<span style="color:#b45309">ℹ️ {tr("{0} eurer neuen Gasturbinen laufen noch mit Erdgas.", gw(rest))}</span>')
        if cap.get("h2_storage", 0) > 1 and cap.get("gas_new_h2", 0) > 1:
            lines.append(tr("Voller Speicher: {0} TWh H₂ ≈ {1} TWh Strom. Das reicht für <b>{2} Tage</b> Volllast eurer H₂-Turbinen ({3}).", de(r['store_twh']), de(r['twh_el']), de(r['hours'] / 24), gw(cap['gas_new_h2'])))
        elif cap.get("h2_storage", 0) > 1:
            lines.append(tr("Voller Speicher: {0} TWh H₂ ≈ {1} TWh Strom.", de(r['store_twh']), de(r['twh_el'])))
        if cap.get("h2_import", 0) > 1:
            price = self.a["technologies"]["h2_import"]["price"][self.year()]
            lines.append(tr("Wasserstoff-Netz: bis {0} H₂ zu {1} €/MWh (≈ {2} Strom).", gw(cap['h2_import']), de(price, 0), gw(cap['h2_import'] * self.a['technologies']['gas_new']['efficiency'])))
        lines += [f'<span style="color:#b45309">⚠️ {w}</span>' for w in core.h2_warnings(cap)]
        return "<br>".join(lines)

    def h2_section(self, t: dict, d: dict, ed: bool):
        unlocked = core.h2_available(self.st, self.tid)
        mxc = core.max_convert(self.st, self.tid)
        with ui.card().classes("ptz-card ptz-tech w-full" + ("" if unlocked else " opacity-60")).style(
                f"--tc:{tcolor('gas_new_h2')}"):
            with ui.row().classes("items-center gap-1"):
                ui.icon(ticon("gas_new_h2"), size="sm").style(f"color:{tcolor('gas_new_h2')}")
                ui.label(tr("Gasturbinen auf Wasserstoff umrüsten")).classes("ptz-h3")
                info_button(tr("Umgerüstete Gasturbinen verbrennen nur noch Wasserstoff, kein Erdgas mehr: CO₂-frei, aber teuer. Der Wasserstoff kommt aus eurem Speicher oder dem Wasserstoff-Netz. Umrüsten kostet {0} €/kW, aber keine Bau-Token. Es geht, sobald ihr Elektrolyse und Speicher gebaut oder eingeplant habt oder Wasserstoff über das Netz bekommt.", de(self.a['technologies']['gas_new']['conversion_invest'], 0)))
            conv_label = ui.label(tr("Bereits umgerüstet: {0}{1}in dieser Stufe: {2}", gw(t['cap']['gas_new_h2']), SEP, gw(core.effective_convert(self.st, self.tid)))).classes("text-base")
            ui.label(tr("Kostet keine Bau-Token. Danach laufen sie nur noch mit Wasserstoff.")).classes("ptz-muted")
            if not unlocked:
                ui.label(tr("🔒 Erst nach einer der beiden Wasserstoff-Karten (ab der nächsten Stufe)")
                         ).classes("text-sm text-red-700 font-medium")
            elif not core.h2_ready(self.st, self.tid):
                ui.label(tr("Plant erst Elektrolyse und Speicher ein (oder nutzt das Wasserstoff-Netz), dann könnt ihr umrüsten.")).classes(
                    "ptz-muted")
            elif mxc > 0:
                sl = ui.slider(min=0, max=round(mxc / 1e3, 1), step=0.1,
                               value=round(d["convert_mw"] / 1e3, 1)).props("" if ed else "disable")

                def on_conv(e):
                    v = slider_value(e)
                    if v is None:
                        return

                    def after():
                        conv_label.set_text(tr("Bereits umgerüstet: {0}{1}in dieser Stufe: {2}", gw(self.team()['cap']['gas_new_h2']), SEP, gw(core.effective_convert(self.st, self.tid))))
                        status.set_content(self.h2_status_html())
                    self.page.act_quiet(core.set_convert, v * 1e3, after=after)
                sl.on("update:model-value", on_conv, throttle=0.3)
            else:
                ui.label(tr("Baut erst neue Gasturbinen, dann könnt ihr sie umrüsten.")).classes("ptz-muted")
            status = ui.html(self.h2_status_html()).classes("text-sm")

    def h2_locked_note(self, no: int, t: dict, d: dict):
        """Hydrogen section before an H2 card takes effect: one line instead of the locked cards."""
        section_title(no, tr("Wasserstoff"))
        pending = [core.INFLUENCE[k][0] for k in ("h2_demo", "h2_grid")
                   if k in d["influence_new"] or k in t["influence_used"]]
        if pending:
            txt = tr("🔓 Freigeschaltet ab der nächsten Stufe (Einfluss-Karte „{0}“).", pending[0])
        elif core.is_last_stage(self.st):
            txt = tr("🔒 Ihr habt keine Wasserstoff-Karte. In der letzten Stufe kommt sie zu spät: Infrastruktur-Karten wirken erst ab der nächsten Stufe.")
        else:
            txt = (tr("🔒 Gesperrt. Zwei Einfluss-Karten schalten Wasserstoff ab der nächsten Stufe frei: „Demonstrationsprogramm Wasserstoff“ (eigene Elektrolyse) und „Wasserstoff-Netz & Import“ (Wasserstoff von außen)."))
        ui.label(txt).classes("text-base")
