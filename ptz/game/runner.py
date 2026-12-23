# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers to run dispatch for teams (sequentially or in a process pool) and to analyse dispatch results."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ptz.engine.model import assumptions, simulate
from ptz.game import core
from ptz.i18n import TDict, TList, num, tr


# system check: a demanding stage-4 portfolio (lots of wind and sun, storage, hydrogen with imports, flexibility,
# neighbours' storage), solved in the extreme winter - about as heavy as a real team in the last stage
CHECK_ARGS = {"cap": {"onwind": 110e3, "offwind": 30e3, "solar_utility": 150e3, "solar_rooftop": 60e3, "battery": 40e3,
                      "gas_new": 15e3, "gas_new_h2": 25e3, "h2_package": 15e3, "h2_storage": 20e6, "h2_import": 45e3,
                      "biomass": 4e3, "biomass_flex": 4e3, "ror": 4e3, "trade": 45e3, "flex_shift": 12e3,
                      "flex_shed": 5e3, "phs": 9.9e3, "reserve": 3.6e3, "waste": 1.9e3},
              "year": 2045, "weather_year": 2009, "demand_shock": 0.0, "event": None, "biomass_energy_share": 1.0}


def check_job() -> float:
    """System check: seconds for one demanding stage calculation in a solver process."""
    import time
    t = time.perf_counter()
    simulate(**CHECK_ARGS)
    return time.perf_counter() - t


def run_engine(args: dict) -> tuple[dict, pd.DataFrame]:
    """Process-pool friendly wrapper: returns (summary, dispatch GW)."""
    r = simulate(**args)
    return r["summary"], r["dispatch"]


def warmup() -> int:
    """Import the model and solve once so the first real simulation in this worker is fast."""
    import os
    simulate({"gas": 1000.0}, 2030, 2008)
    return os.getpid()


def resolve_stage_sequential(game: dict) -> dict[str, tuple[dict, pd.DataFrame]]:
    """Close the stage and resolve all teams in this process (used by single-player mode and calibration)."""
    luck = core.close_stage(game)
    out = {}
    for tid in game["teams"]:
        summary, disp = run_engine(core.engine_args(game, tid, luck))
        core.apply_stage_result(game, tid, summary)
        out[tid] = (summary, disp)
    core.finish_resolution(game)
    return out


# ----------------------------------------------------------------------------- chart shortcuts
SERIES_ORDER = ["ror", "biomass", "coal", "gas", "gas_new", "other_fossil", "reserve", "gas_new_h2", "h2_turbine",
                "offwind", "onwind", "solar_utility", "solar_rooftop", "phs_discharge", "battery_discharge", "lost_load"]
NEG_SERIES = ["battery_charge", "phs_charge", "electrolyser"]
SERIES_LABELS = TDict({
    "ror": "Laufwasser", "biomass": "Biomasse", "coal": "Kohle", "gas": "Gas (Bestand)", "gas_new": "Gas (neu)",
    "gas_new_h2": "H₂ in umgerüsteten Gasturbinen", "h2_turbine": "Wasserstoff-Turbine", "offwind": "Offshore-Wind",
    "onwind": "Onshore-Wind", "solar_utility": "Freiflächen-PV", "solar_rooftop": "Dach-PV",
    "battery_discharge": "Batterie (Entladen)", "lost_load": "Nicht gedeckter Bedarf",
    "battery_charge": "Batterie (Laden)", "electrolyser": "Elektrolyse", "demand": "Verbrauch",
    "other_fossil": "Öl & Sonstige", "reserve": "Reservekraftwerke",
    "phs_discharge": "Pumpspeicher (Turbine)", "phs_charge": "Pumpspeicher (Pumpen)",
    "waste": "Abfallverbrennung", "import": "Import", "export": "Export",
    "onwind_old": "davon Onshore-Bestand", "offwind_old": "davon Offshore-Bestand",
    "flex_shed": "Lastverzicht (Industrie)", "flex_shift_discharge": "Lastverschiebung (verlagerter Verbrauch)",
})
SERIES_COLORS = {
    "ror": "#4e79a7", "biomass": "#59a14f", "coal": "#6b5b45", "gas": "#e15759", "gas_new": "#f28e8c",
    "gas_new_h2": "#b07aa1", "h2_turbine": "#9c6ade", "offwind": "#2f6fb0", "onwind": "#76b7e5",
    "solar_utility": "#f1ce63", "solar_rooftop": "#f5a623", "battery_discharge": "#d37295",
    "lost_load": "#111111", "battery_charge": "#e8a6c0", "electrolyser": "#c9b3e8", "demand": "#222222",
    "other_fossil": "#8c8c8c", "reserve": "#4d4d4d", "phs_discharge": "#17becf", "phs_charge": "#9edae5",
}


WEEK = 168
VRE = ["onwind", "offwind", "solar_utility", "solar_rooftop"]
FOSSIL = ["coal", "gas", "gas_new", "other_fossil", "reserve"]
MERGE_HOURS = 96   # shortcuts whose weeks start less than 4 days apart show (nearly) the same week: one button


def week_start(h: int, n: int = 8760) -> int:
    """Start of the week shown around hour h (h in the middle)."""
    return int(max(0, min(h - WEEK // 2, n - WEEK)))


def short_date(h: int) -> str:
    """'ab 7. Dez' for the start hour of a week."""
    import datetime as dt
    t = dt.datetime(2001, 1, 1) + dt.timedelta(hours=int(h))
    return tr("ab {0}. {1}", t.day, MONTHS_SHORT[t.month - 1])


def week_shortcuts(disp: pd.DataFrame, event: dict | None = None) -> list[dict]:
    """Interesting weeks of a simulated year, problems first: [{"label", "start", "note"}]. Weeks that (nearly)
    coincide are merged into one entry ("Dunkelflaute / Wenigster Wind")."""
    n = len(disp)

    def week_sum(x: np.ndarray) -> np.ndarray:
        return pd.Series(x).rolling(WEEK).sum().to_numpy()[WEEK - 1:]   # index = start hour

    def best(x: np.ndarray, mode="max") -> int:
        s = week_sum(x)
        return int(np.nanargmax(s) if mode == "max" else np.nanargmin(s))

    def col(*names) -> np.ndarray:
        return sum((disp[c].to_numpy() for c in names if c in disp), np.zeros(n))

    wind, sun = col("onwind", "offwind"), col("solar_utility", "solar_rooftop")
    ll, fossil, h2 = col("lost_load"), col(*FOSSIL), col("h2_turbine", "gas_new_h2")
    cand = []   # (label, start, note), in order of importance
    if ll.sum() > 0.1:
        s = best(ll)
        cand.append((tr("Größte Versorgungslücke"), s, tr("bis {0} GW fehlen", _de(ll[s:s + WEEK].max()))))
    if event:
        cand.append((tr("Katastrophenzeitraum"), int(min(event["start"], n - WEEK)),
                     EVENT_SHORT.get(event["kind"], "")))
    resid = disp["demand"].to_numpy() - wind - sun - col("ror")
    s = best(resid)
    cand.append((tr("Dunkelflaute"), s, tr("Wind + Sonne Ø {0} GW", _de((wind + sun)[s:s + WEEK].mean(), 0))))
    s = best(wind, "min")
    cand.append((tr("Wenigster Wind"), s, tr("Wind Ø {0} GW", _de(wind[s:s + WEEK].mean(), 0))))
    h = int(np.argmax(disp["demand"].to_numpy()))
    cand.append((tr("Spitzenlast"), week_start(h, n), tr("Spitze {0} GW", _de(disp["demand"].iloc[h], 0))))
    if fossil.sum() > 0.1:
        s = best(fossil)
        cand.append((tr("Meiste fossile Erzeugung"), s, tr("{0} TWh fossil", _de(fossil[s:s + WEEK].sum() / 1e3))))
    if h2.sum() > 0.1:
        s = best(h2)
        cand.append((tr("Meiste Wasserstoff-Verstromung"), s, tr("{0} TWh aus Wasserstoff",
                                                                 _de(h2[s:s + WEEK].sum() / 1e3))))
    for key, label, note in (("reserve", "Meiste Reserve-Einsätze", "{0} TWh Reserve"),
                             ("battery_discharge", "Meiste Batterienutzung", "{0} TWh aus Batterien"),
                             ("curtailment", "Meiste Abregelung", "{0} TWh abgeregelt")):
        x = col(key)
        if x.sum() > 0.1:
            s = best(x)
            cand.append((tr(label), s, tr(note, _de(x[s:s + WEEK].sum() / 1e3))))
    out: list[dict] = []
    for label, start, note in cand:
        same = next((o for o in out if abs(o["start"] - start) < MERGE_HOURS), None)
        if same:
            if same["label"].count(" / ") == 0:   # at most two names on a button
                same["label"] += " / " + label
        else:
            out.append({"label": label, "start": start, "note": f"{short_date(start)} · {note}" if note
                        else short_date(start)})
    return out


def daily(disp: pd.DataFrame) -> pd.DataFrame:
    return disp.groupby(np.arange(len(disp)) // 24).mean()


MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]
MONTHS_SHORT = TList(["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"])
EVENT_SHORT = TDict({"storm": "Sturm/Hochwasser", "dunkelflaute": "Kalte Dunkelflaute", "heat": "Hitze & Dürre"})


def hour_label(h: int) -> str:
    import datetime as dt
    t = dt.datetime(2001, 1, 1) + dt.timedelta(hours=int(h))
    return tr("{0}. {1}, {2}:00 Uhr", t.day, tr(MONTHS[t.month - 1]), t.hour)


def replay_week(disps: list[pd.DataFrame], event: dict | None) -> tuple[int, str]:
    """Week to replay on the projector (start hour, reason) for the dispatch of several teams.
    With a disaster: the week inside it with the largest supply gaps of all teams together ("event"), or, without
    gaps, the one with the least wind and sun compared with demand. Without a disaster: the week of the year with the
    largest gaps ("gaps"), else the one with the least wind and sun ("residual"). Starts are whole days."""
    n = min(len(d) for d in disps)
    if n < WEEK:
        return 0, "residual"
    lo, hi = 0, n - WEEK
    if event:
        lo = int(max(0, min(event["start"], hi)))
        hi = int(max(lo, min(event["start"] + event.get("hours", WEEK) - WEEK, hi)))
    starts = np.arange(lo, hi + 1, 24) if event else np.arange(0, hi + 1, 24)

    def best(arr):
        c = np.concatenate([[0.0], np.cumsum(arr)])
        sums = c[starts + WEEK] - c[starts]
        return int(starts[int(np.argmax(sums))]), float(sums.max())
    gaps = sum(d["lost_load"].to_numpy()[:n] for d in disps)
    start, total = best(gaps)
    if total > 0.1:
        return start, "event" if event else "gaps"
    resid = sum((d["demand"] - d[[c for c in VRE if c in d]].sum(axis=1)).to_numpy()[:n] for d in disps)
    return best(resid)[0], "event" if event else "residual"


def _de(x: float, d: int = 1) -> str:
    return num(x, d)


def h2_balance(summary: dict, disp: pd.DataFrame | None) -> dict | None:
    """Hydrogen over the year (TWh H₂): made by electrolysis, imported, burnt in the converted turbines, and how full
    the store got. None if the plan has no hydrogen. disp is in GW; h2_soc in GWh H₂."""
    if disp is None or "h2_soc" not in disp or "gas_new_h2" not in disp:
        return None
    turb = np.clip(disp["gas_new_h2"].to_numpy(), 0, None)
    el_in = np.clip(-disp["electrolyser"].to_numpy(), 0, None) if "electrolyser" in disp else np.zeros(len(disp))
    soc = np.clip(disp["h2_soc"].to_numpy(), 0, None)
    imp = summary.get("h2_import_twh", 0.0)
    if turb.sum() < 1 and el_in.sum() < 1 and soc.max() < 1 and imp < 0.01:
        return None
    tech = assumptions()["technologies"]
    year = summary.get("year")
    eff_el = tech["h2_package"]["electrolyser_efficiency"].get(year, 0.65)
    return {"made": float(el_in.sum()) * eff_el / 1e3, "imported": imp,
            "used": float(turb.sum()) / tech["gas_new"]["efficiency"] / 1e3,
            "store_max": float(soc.max()) / 1e3, "soc": soc}


def electrolysis_hours(summary: dict, cap: dict | None) -> float | None:
    """Full-load hours of the electrolysers in a simulated year (None without electrolysis)."""
    mw = (cap or {}).get("h2_package", 0.0)
    if mw < 100:
        return None
    return summary.get("electrolyser_twh", 0.0) * 1e6 / mw


def h2_cost_per_mwh(year: int, hours: float) -> float:
    """Rough cost of own hydrogen (€/MWh H₂) from the electrolyser alone (annuity + fixed O&M), surplus power free."""
    t = assumptions()["technologies"]["h2_package"]
    year = year if year in t["invest"] else min(t["invest"])
    per_kw = t["invest"][year] * (core.annuity(t["lifetime"]) + t["fom"] / 100)
    return per_kw * 1e3 / max(hours, 1.0) / t["electrolyser_efficiency"][year]


def winter_store_empty_weeks(disp: pd.DataFrame, cap: dict | None) -> int:
    """Weeks in November-February in which the hydrogen store was on average below 15 % of its size."""
    size = (cap or {}).get("h2_storage", 0.0) / 1e3        # MWh -> GWh (h2_soc is in GWh H₂)
    if size < 100 or "h2_soc" not in disp:
        return 0
    soc = np.clip(disp["h2_soc"].to_numpy(), 0, None)
    weeks = [(i, soc[i:i + WEEK].mean()) for i in range(0, len(soc) - WEEK + 1, WEEK)]
    winter = [m for i, m in weeks if i < 59 * 24 or i >= 305 * 24]
    return sum(1 for m in winter if m < 0.15 * size)


def grouped(d: pd.DataFrame, groups: dict) -> dict[str, np.ndarray]:
    out = {}
    for name, (_, members) in groups.items():
        cols = [c for c in members if c in d]
        if cols:
            out[name] = d[cols].sum(axis=1).to_numpy()
    return out
