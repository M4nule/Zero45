# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tips after a simulator test or a stage: one main tip (what cost the most points and the lever that helps most),
an outlook on the next stage, and the "Warum?" lines with facts about the year: always tightest hour or largest gap
and electricity mix, plus lost wind and solar power (from 5 %) and one about hydrogen if there is something to say.

The levers were checked with the model (Dec 2026): for 24 situations from real games every single decision (one token
more or less, half of the old gas, no coal, convert ...) was calculated again. What came out:
- Coal: retiring it lowers CO₂ and costs in every case.
- Old gas: from about 60 % wind and sun, retiring half of it mostly saves 8-15 times as much CO₂ as one more token of wind;
  below that it has to run anyway, and wind and sun lower both CO₂ and costs.
- Converting turbines to hydrogen with little wind and sun leads to huge supply gaps.
- Onshore wind lowers the costs in every case, rooftop PV only without surplus (and then less than onshore wind),
  batteries only with surplus.
- Mix of wind and sun (full games with seven splits): cheapest with about 25-35 % solar in the electricity from wind and
  sun. With more, moving a token from solar to wind lowers the costs (all real games so far: 43-54 % solar); with less,
  the other way round. In between one more token of either lowers the costs, batteries do not.
- Converted turbines without fuel: if the store was full before the winter, a bigger store helps, more electrolysis
  hardly does.
The tip names the lever, never an amount. The same tip appears in the simulator and in the results.
Texts use **bold** for the important part (widgets.rich)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ptz.engine.model import FOSSIL, assumptions, co2_intensity, demand_total_twh
from ptz.game import core
from ptz.game.runner import (WEEK, electrolysis_hours, h2_balance, h2_cost_per_mwh, hour_label, week_start,
                             winter_store_empty_weeks)
from ptz.i18n import TDict, num, tr

LOW_WIND_SUN = 60.0     # % of demand from wind and sun: below, more of them is the best lever for everything
IDLE_ELECTROLYSIS = 1000.0   # full-load hours per year
IDLE_H2_TURBINES = 500.0     # full-load hours per year
LOST_SHARE = 0.05       # share of the possible wind and solar power that is lost: from here on worth a "Warum?" line
MUCH_SOLAR, LITTLE_SOLAR = 34.0, 25.0   # % solar in the electricity from wind and sun: more / less is a costly mix
SHORT_GAP = 5           # hours: storage can bridge gaps up to this length

SOURCES = TDict({   # generation series -> name in the "Warum?" line "the rest came from ..."
    "coal": "Kohlekraftwerke", "gas": "alte Gaskraftwerke", "gas_new": "neue Gasturbinen mit Erdgas",
    "gas_new_h2": "H₂-Turbinen", "biomass": "Biomasse-Kraftwerke", "import": "Importe"})


def _de(x: float, d: int = 0) -> str:
    return num(x, d)


# ----------------------------------------------------------------------------- the lever
def h2_turbine_hours(summary: dict, cap: dict | None) -> float | None:
    """Full-load hours of the converted turbines (None without any)."""
    mw = (cap or {}).get("gas_new_h2", 0.0)
    return summary.get("generation_twh", {}).get("gas_new_h2", 0.0) * 1e6 / mw if mw > 1000 else None


def solar_share(summary: dict) -> float:
    """% solar in the electricity from wind and sun."""
    g = summary.get("generation_twh", {})
    sun = g.get("solar_utility", 0.0) + g.get("solar_rooftop", 0.0)
    return 100 * sun / max(sun + g.get("onwind", 0.0) + g.get("offwind", 0.0), 1e-6)


def longest_gap(disp: pd.DataFrame | None) -> int:
    """Longest supply gap in hours (0 = none or unknown)."""
    if disp is None:
        return 0
    best = run = 0
    for x in disp["lost_load"].to_numpy() > 0.1:
        run = run + 1 if x else 0
        best = max(best, run)
    return best


def top_co2_source(summary: dict, year: int) -> str:
    """Plant type with the highest emissions in Germany."""
    ci, g = co2_intensity(year), summary.get("generation_twh", {})
    src = {k: g.get(k, 0.0) * ci[k] for k in (*FOSSIL, "waste") if k in ci}
    return max(src, key=src.get)


def main_lever(summary: dict, ev: dict, cap: dict | None = None, ctx: dict | None = None,
               disp: pd.DataFrame | None = None) -> tuple[str, str]:
    """(what cost the most points, lever that helps most). Categories: "", "reliability", "co2", "share", "cost"."""
    ctx, cap = ctx or {}, cap or {}
    pts, det = ev["points"], ev.get("clean_detail") or {}
    g = summary.get("generation_twh", {})
    year = summary.get("year") or 2030
    little = core.wind_solar_share(summary) < LOW_WIND_SUN
    coal = g.get("coal", 0.0) > 1.0
    worst = min(("reliability", "clean", "cost"), key=lambda k: pts[k])   # ties: reliability first
    if pts[worst] >= 5:
        return "", "done"
    if worst == "reliability":
        turb = cap.get("gas_new_h2", 0.0)
        if turb > 1000 and _turbines_without_fuel(summary, disp, cap):
            return worst, "h2_store" if _store_was_full(disp, cap) else "h2_missing"
        gap = longest_gap(disp)
        return worst, "storage" if 0 < gap <= SHORT_GAP else "plants"
    if worst == "clean" and "co2" in det and det["co2"] <= det["share"]:
        top = top_co2_source(summary, year)
        if coal:
            return "co2", "coal"
        if little:
            return "co2", "wind_sun"
        if top == "gas":
            return "co2", "old_gas"
        if top == "gas_new":
            if ctx.get("h2_grid") or (ctx.get("h2_demo") and core.has_surplus(summary)):
                return "co2", "convert"
            if ctx and not (ctx.get("h2_demo") or ctx.get("h2_pending") or ctx.get("last")):
                return "co2", "h2_card"
        return "co2", "wind_sun"
    if worst == "clean":
        return "share", "wind" if core.has_surplus(summary) else "wind_sun"
    if coal:
        return "cost", "coal"
    hours = electrolysis_hours(summary, cap)
    if hours is not None and hours < IDLE_ELECTROLYSIS:
        return "cost", "electrolysis"
    if little:
        return "cost", "wind_sun"
    build, solar = ctx.get("build") or {}, solar_share(summary)
    if {"onwind", "offwind"} <= set(ctx.get("blocked") or ()):
        if solar < MUCH_SOLAR:
            return "cost", "solar"
        return "cost", "battery" if core.has_surplus(summary) else "wind_sun"
    if solar >= MUCH_SOLAR and (build.get("solar_rooftop") or build.get("solar_utility")):
        return "cost", "solar_wind"
    if build.get("solar_rooftop"):
        return "cost", "rooftop"
    if solar <= LITTLE_SOLAR and "solar_utility" not in (ctx.get("blocked") or ()):
        return "cost", "solar"
    if solar < MUCH_SOLAR:
        return "cost", "mix"
    return "cost", "wind_battery" if core.has_surplus(summary) else "wind"


def _turbines_without_fuel(summary: dict, disp: pd.DataFrame | None, cap: dict) -> bool:
    """Were converted turbines idle while power was missing? The only reason is missing hydrogen (the model would run
    them otherwise). Without hourly values: does the hydrogen supply only a part of the turbines for two weeks?"""
    if disp is None or "gas_new_h2" not in disp:
        return core.h2_firm(cap) < cap.get("gas_new_h2", 0.0) - 1000
    ll, tu = disp["lost_load"].to_numpy(), np.clip(disp["gas_new_h2"].to_numpy(), 0, None)
    gap = ll > 0.1
    return bool(gap.any() and (gap & (tu < 0.5 * cap["gas_new_h2"] / 1e3)).sum() >= 0.3 * gap.sum())


def _store_was_full(disp: pd.DataFrame | None, cap: dict) -> bool:
    """Was the hydrogen store full at some time in the 90 days before the largest gap? Then it is too small; otherwise
    too little hydrogen was made or imported."""
    size = cap.get("h2_storage", 0.0) / 1e3   # GWh, like h2_soc
    if disp is None or "h2_soc" not in disp or size < 1:
        return False
    h = int(np.argmax(disp["lost_load"].to_numpy()))
    return bool(disp["h2_soc"].to_numpy()[max(0, h - 90 * 24):h + 1].max() >= 0.95 * size)


# ----------------------------------------------------------------------------- texts
def _wind_blocked(ctx: dict) -> str:
    """Note if protests rule out onshore wind (results: in the next stage, simulator: in this one); "" otherwise."""
    if "onwind" not in (ctx.get("blocked") or ()):
        return ""
    return " " + (tr("Wind an Land ist nach den Protesten in der nächsten Stufe gesperrt, Wind auf See nicht.") if ctx.get("real")
                  else tr("Wind an Land ist nach den Protesten in dieser Stufe gesperrt, Wind auf See nicht."))


def _problem(cat: str, summary: dict) -> str:
    if cat == "reliability":
        return tr("Am meisten Punkte kostet euch die **Versorgung**: In {0} Stunden fehlt Strom.", _de(summary["lole_hours"]))
    if cat == "co2":
        return tr("Am meisten Punkte kostet euch der **Klimaschutz**: Eure Kraftwerke stoßen zu viel CO₂ aus.")
    if cat == "share":
        return tr("Am meisten Punkte kostet euch der **Klimaschutz**: Zu wenig von eurem Strom ist CO₂-frei, und Importe zählen nicht mit.")
    return tr("Am meisten Punkte kostet euch die **Bezahlbarkeit**.")


def _advice(cat: str, lever: str, summary: dict, cap: dict, ctx: dict, disp) -> str:
    ws = _de(core.wind_solar_share(summary))
    if lever == "h2_missing":
        return tr("Eure H₂-Turbinen stehen dann still, weil der Wasserstoff leer ist. **Sorgt für mehr Wasserstoff – oder für mehr Wind und Sonne,** damit die Turbinen seltener laufen müssen.")
    if lever == "h2_store":
        return tr("Eure H₂-Turbinen stehen dann still, weil der Wasserstoff leer ist. Vorher war der Speicher voll, er ist also zu klein. **Baut einen größeren Wasserstoff-Speicher.**")
    if lever == "storage":
        return tr("Die Lücken dauern höchstens {0} Stunden. **Gegen so kurze Lücken helfen Speicher.**", longest_gap(disp))
    if lever == "plants":
        n = longest_gap(disp)
        out = (tr("Die längste Lücke dauert {0} Stunden, so lange reichen Batterien nicht.", n) + " ") if n else ""
        return out + tr("**Ihr braucht mehr Kraftwerke, die auch ohne Wind und Sonne laufen.**")
    if lever == "coal":
        return (tr("Kohle stößt je MWh am meisten CO₂ aus und ist durch den CO₂-Preis auch noch teuer. **Legt Kohle still.**") if cat == "co2"
                else tr("Kohle ist durch den CO₂-Preis teuer. **Legt Kohle still** – das senkt auch euren CO₂-Ausstoß."))
    if lever == "old_gas":
        hours = h2_turbine_hours(summary, cap)
        why = (tr("Die größte Quelle sind eure alten Gaskraftwerke. Sie sind billiger als Wasserstoff und laufen deshalb vor euren H₂-Turbinen.")
               if hours is not None and hours < IDLE_H2_TURBINES else tr("Die größte Quelle sind eure alten Gaskraftwerke."))
        return why + " " + tr("**Legt einen Teil davon still** und behaltet dabei die Ampeln im Blick.")
    if lever == "convert":
        return tr("Die größte Quelle sind eure neuen Gasturbinen mit Erdgas. **Rüstet sie auf Wasserstoff um.**")
    if lever == "h2_card":
        return tr("Die größte Quelle sind eure neuen Gasturbinen mit Erdgas. **Mit einer Wasserstoff-Karte** könnt ihr sie ab der nächsten Stufe umrüsten.")
    if lever == "wind_sun":
        if cat == "share":
            return tr("**Baut mehr Wind und Sonne in Deutschland.**")
        if cat == "cost":
            return tr("Wind und Sonne decken erst {0} % eures Verbrauchs. Der Rest kostet Brennstoff, CO₂ und Importe. **Baut mehr Wind und Sonne.**", ws)
        out = tr("Wind und Sonne decken erst {0} % eures Verbrauchs, deshalb müssen Gaskraftwerke viel laufen. **Baut mehr Wind und Sonne.**", ws)
        if cap.get("gas_new", 0.0) > 1000 and (ctx.get("h2_grid") or ctx.get("h2_demo")):
            out += " " + tr("Umrüsten auf Wasserstoff hilft erst, wenn die Turbinen nur noch selten laufen.")
        return out
    sea = "onwind" in (ctx.get("blocked") or ())   # no onshore wind after protests
    if lever == "wind":
        if cat == "share":
            return tr("**Baut mehr Wind:** Er liefert auch im Winter, wenn die Sonne fehlt.") + ("" if "offwind" in (ctx.get("blocked") or ()) else _wind_blocked(ctx))
        return (tr("**Wind auf See senkt die Kosten weiter:** Er ersetzt auch im Winter Gas und Importe.") + _wind_blocked(ctx) if sea
                else tr("**Wind an Land senkt die Kosten weiter:** Er ersetzt auch im Winter Gas und Importe."))
    if lever == "wind_battery":
        return (tr("**Wind auf See und Batterien senken die Kosten weiter:** Wind ersetzt auch im Winter Gas und Importe, Batterien nutzen euren Überschuss.") + _wind_blocked(ctx) if sea
                else tr("**Wind an Land und Batterien senken die Kosten weiter:** Wind ersetzt auch im Winter Gas und Importe, Batterien nutzen euren Überschuss."))
    if lever == "battery":
        return tr("**Batterien senken die Kosten weiter:** Sie nutzen euren Überschuss und ersetzen am Abend Gas und Importe.")
    if lever == "rooftop":
        return tr("Dach-PV ist teuer. **Freiflächen-PV liefert für dasselbe Geld etwa doppelt so viel Strom.**")
    if lever == "solar":
        return tr("**Baut auch Freiflächen-PV:** Wind und Sonne ergänzen sich, denn im Sommer weht weniger Wind. Eine Mischung ist günstiger als fast nur Wind.")
    if lever == "mix":
        return tr("Eure Mischung aus Wind und Sonne passt. **Mehr von beidem senkt die Kosten weiter.**") + _wind_blocked(ctx)
    if lever == "solar_wind":
        out = tr("**Baut mehr Wind und dafür weniger Solar:** Wind liefert auch abends und im Winter und spart deshalb für dasselbe Geld mehr Gas und Importe.")
        out += _wind_blocked(ctx) if sea else " " + tr("An Land ist er am günstigsten, auf See nur etwas teurer.")
        return out + (" " + tr("Am wenigsten für euer Geld bringt Dach-PV.") if (ctx.get("build") or {}).get("solar_rooftop") else "")
    return tr("Eure Elektrolyse steht fast still, weil der Überschuss fehlt. **Baut erst mehr Wind und Sonne,** bevor ihr die Elektrolyse ausbaut.")


def main_tip(summary: dict, ev: dict, cap: dict | None = None, ctx: dict | None = None,
             disp: pd.DataFrame | None = None) -> str:
    """The tip: what costs the most points and the lever that helps most. ctx: core.tip_context (situation of the
    team; "weather" only for real years)."""
    ctx, cap = ctx or {}, cap or {}
    cat, lever = main_lever(summary, ev, cap, ctx, disp)
    if lever == "done":
        return tr("**Alle drei Ziele erreicht – stark!**")
    out = _problem(cat, summary) + " " + _advice(cat, lever, summary, cap, ctx, disp)
    if ctx.get("weather") in ("hard", "extreme"):
        if cat == "reliability":
            out += " " + tr("Das Wetter war schwieriger als im Simulator. Plant dafür Reserve ein.")
        elif cat == "cost":
            out += " " + tr("Dazu kam ein schwieriges Wetterjahr: Bei wenig Wind kosten Gas und Importe mehr als im Simulator.")
    return out


def outlook(cfg: dict, s: int) -> str | None:
    """What changes in the next stage (None after the last one)."""
    if s + 1 >= cfg["stages"]:
        return None
    y0, y1 = core.stage_years()[s], core.stage_years()[s + 1]
    grow = 100 * (demand_total_twh(y1) / demand_total_twh(y0) - 1)
    coal = assumptions()["existing_params"]["coal_max_mw"][y1] / 1e3
    out = (tr("**Nächste Stufe ({0}–{1}):** Der Verbrauch steigt um {2} %.", y1 - 4, y1, _de(grow)) if grow >= 0
           else tr("**Nächste Stufe ({0}–{1}):** Der Verbrauch sinkt um {2} %.", y1 - 4, y1, _de(-grow)))
    if cfg.get("co2_mt_thresholds"):
        out += " " + tr("Für 5 Klimaschutz-Punkte sind höchstens {0} Mt CO₂ erlaubt.", _de(cfg["co2_mt_thresholds"][s + 1][0]))
    return out + " " + (tr("Kohle darf höchstens noch mit {0} GW laufen.", _de(coal)) if coal >= 0.5 else tr("Kohle ist dann verboten."))


# ----------------------------------------------------------------------------- "Warum?" lines
def why_lines(summary: dict, disp: pd.DataFrame | None, cap: dict | None = None) -> list[tuple[str, int | None]]:
    """Two to four facts about the year as (text, week start or None) - the week that shows what the line is about.
    Every line has its own rule, none replaces another."""
    out = (_supply_line(summary, disp), _mix_line(summary, disp), _lost_line(summary, disp),
           _special_line(summary, disp, cap or {}))
    return [x for x in out if x]


def _supply_line(summary: dict, disp) -> tuple[str, int | None] | None:
    if disp is None:
        return None
    ll, demand = disp["lost_load"].to_numpy(), disp["demand"].to_numpy()
    vre = (disp["onwind"] + disp["offwind"] + disp["solar_utility"] + disp["solar_rooftop"]).to_numpy()
    if summary["lole_hours"] > 0 and ll.max() > 0.05:
        h = int(np.argmax(ll))
        return tr("**Größte Lücke:** Am {0} fehlten {1} GW. Wind und Sonne lieferten nur {2} von {3} GW Verbrauch.",
                  hour_label(h), _de(ll[h]), _de(vre[h]), _de(demand[h])), week_start(h, len(disp))
    h = int(np.argmax(demand - vre))
    return tr("**Keine Lücke.** Am knappsten war es am {0}: Kraftwerke, Speicher und Importe mussten {1} GW liefern.",
              hour_label(h), _de(demand[h] - vre[h])), week_start(h, len(disp))


def _mix_line(summary: dict, disp) -> tuple[str, int | None]:
    g = summary.get("generation_twh", {})
    rest = {k: summary.get("import_twh", 0.0) if k == "import" else g.get(k, 0.0) for k in SOURCES}
    top = [k for k in sorted(rest, key=rest.get, reverse=True) if rest[k] >= 1.0][:3]
    week = None
    cols = [c for c in FOSSIL if disp is not None and c in disp]
    if cols and len(disp) >= WEEK:
        f = sum(disp[c].to_numpy() for c in cols)
        if f.max() > 0.5:
            week = int(np.nanargmax(pd.Series(f).rolling(WEEK).sum().to_numpy()[WEEK - 1:]))
    text = tr("**Wind und Sonne deckten {0} % des Verbrauchs.**", _de(core.wind_solar_share(summary)))
    if top:
        text += " " + tr("Sonst lieferten vor allem: {0}.", ", ".join(f"{SOURCES[k]} ({_de(rest[k])} TWh)" for k in top))
    return text, week


def _lost_line(summary: dict, disp) -> tuple[str, int | None] | None:
    """Wind and solar power nobody could use (curtailment), with the week in which most was lost. Only from 5 %: less
    gives a team nothing to act on (the figure is always in the key figures)."""
    curt, vre = summary.get("curtailment_twh", 0.0), core.wind_solar_twh(summary)
    if curt < 1 or curt < LOST_SHARE * (vre + curt):
        return None
    week = None
    if disp is not None and "curtailment" in disp and len(disp) >= WEEK:
        week = int(np.nanargmax(disp["curtailment"].rolling(WEEK).sum().to_numpy()[WEEK - 1:]))
    return tr("**{0} TWh Wind- und Sonnenstrom gingen verloren** (Abregelung, {1} %), weil sie in dem Moment niemand brauchte. Speicher können einen Teil davon retten.",
              _de(curt), _de(100 * curt / (vre + curt))), week


def _special_line(summary: dict, disp, cap: dict) -> tuple[str, int | None] | None:
    """The most instructive thing about hydrogen this year, if there is one."""
    g = summary.get("generation_twh", {})
    h2 = h2_balance(summary, disp)
    if h2 and summary["lole_hours"] > 0 and _turbines_without_fuel(summary, disp, {**cap, "gas_new_h2": cap.get("gas_new_h2") or 1e3 * float(disp["gas_new_h2"].max())}):
        ll, tu = disp["lost_load"].to_numpy(), np.clip(disp["gas_new_h2"].to_numpy(), 0, None)
        gap = ll > 0.1
        eff = assumptions()["technologies"]["gas_new"]["efficiency"]
        missing = float(np.minimum(ll, tu.max() - tu)[gap].sum()) / eff / 1e3
        return (tr("**Es fehlte Wasserstoff, nicht Turbinen.** Für die Lücken hättet ihr etwa {0} TWh H₂ mehr gebraucht. Übers Jahr hattet ihr {1} TWh.",
                   _de(missing), _de(h2["made"] + h2["imported"])), week_start(int(np.argmax(ll)), len(disp)))
    hours = electrolysis_hours(summary, cap)
    if hours is not None and hours < 1500:
        year = summary.get("year") or 2030
        return tr("**Eure Elektrolyse lief nur {0} von 8.760 Stunden** (auf Volllast gerechnet), weil Überschuss aus Wind und Sonne fehlte. So kostet der Wasserstoff allein für die Elektrolyse etwa {1} €/MWh.",
                  _de(hours), _de(h2_cost_per_mwh(year, max(hours, 50.0)), 0)), None
    turb = h2_turbine_hours(summary, cap)
    if turb is not None and turb < IDLE_H2_TURBINES:
        week = _h2_week(disp)
        cheaper = [SOURCES[k] for k in ("gas", "gas_new") if g.get(k, 0.0) >= 1.0]
        if cheaper:
            return tr("**Eure H₂-Turbinen liefen kaum** (umgerechnet {0} Stunden Volllast). Wasserstoff ist teuer, deshalb laufen zuerst: {1}.",
                      _de(turb), ", ".join(cheaper)), week
        return tr("**Eure H₂-Turbinen sind Reserve:** Sie liefen nur, wenn sonst nichts reichte (umgerechnet {0} Stunden Volllast).", _de(turb)), week
    if h2:
        empty, size = winter_store_empty_weeks(disp, cap), cap.get("h2_storage", 0.0) / 1e6   # TWh H₂
        share = g.get("gas_new_h2", 0.0) / max(summary.get("demand_twh", 0.0), 1e-6)
        if empty >= 2 and h2["used"] > 2 * size and share > 0.08:   # emptied again and again: hydrogen as everyday fuel
            soc = pd.Series(np.clip(disp["h2_soc"].to_numpy(), 0, None))
            return tr("**Euer Wasserstoff-Speicher war im Winter etwa {0} Wochen fast leer,** weil die H₂-Turbinen so viel liefen ({1} TWh Strom). In einer Dunkelflaute fehlt er dann.",
                      empty, _de(g.get("gas_new_h2", 0.0))), int(np.argmin(soc.rolling(WEEK).mean().to_numpy()[WEEK - 1:]))
    return None


def _h2_week(disp) -> int | None:
    """Week with the most electricity from hydrogen."""
    if disp is None or "gas_new_h2" not in disp or len(disp) < WEEK or disp["gas_new_h2"].max() < 0.1:
        return None
    return int(np.nanargmax(disp["gas_new_h2"].rolling(WEEK).sum().to_numpy()[WEEK - 1:]))
