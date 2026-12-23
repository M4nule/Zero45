# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Game rules: state, decisions, shared luck, scoring, learning and backlash.

The state is a plain dict (JSON-serialisable) so it can be saved after every action.
Dispatch is computed by ptz.engine.model.simulate (called by the server / runner, possibly in another process).
"""
from __future__ import annotations

import copy
import json
import math
import secrets
import time
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

from ptz.engine.model import CAP_KEYS, FIXED_KEYS, assumptions, fixed_capacities, trade_capacity
from ptz.i18n import TDict, num, tr

PKG = Path(__file__).resolve().parents[1]
GAME_DEFAULT = PKG / "config" / "game_default.yaml"

NEW_TECHS = ["onwind", "offwind", "solar_utility", "solar_rooftop", "battery", "h2_package", "h2_storage", "gas_new",
             "biomass_flex"]
EXISTING = ["coal", "gas", "biomass", "ror"]
LABELS = TDict({
    "onwind": "Onshore-Wind", "offwind": "Offshore-Wind", "solar_utility": "Freiflächen-PV",
    "solar_rooftop": "Dach-PV", "battery": "Batteriespeicher (4-h-Speicher)", "h2_package": "Wasserstoff: Elektrolyse",
    "h2_storage": "Wasserstoff-Speicher (Kaverne)",
    "gas_new": "Neue Gasturbinen (H₂-ready)", "biomass_flex": "Biomasse-Flexibilisierung",
    "coal": "Kohle (Braun- & Steinkohle)", "gas": "Bestehende Gaskraftwerke", "biomass": "Biomasse/Biogas",
    "ror": "Laufwasser", "gas_new_h2": "Gasturbinen auf H₂ umgerüstet", "waste": "Abfallverbrennung",
    "trade": "Import/Export (Leitungen ins Ausland)",
    "onwind_old": "Onshore-Wind (Bestand)", "offwind_old": "Offshore-Wind (Bestand)",
    "battery_old": "Großbatterien (Bestand, 1-h-Speicher)", "phs": "Pumpspeicher", "other_fossil": "Öl & Sonstige",
    "reserve": "Netz- & Kapazitätsreserve",
})
_hi = assumptions()["technologies"]["h2_import"]
_eff = assumptions()["technologies"]["gas_new"]["efficiency"]
INFLUENCE = TDict({   # one sentence each (cards and rules); details in INFLUENCE_DETAIL. Order = display order.
    # policy & society
    "social": ("Akzeptanz & Teilhabe", "Halbiert das Risiko von Protesten – ab dieser Stufe."),
    "innovation": ("Beschleunigte Innovation", "Eure Bauprojekte machen neue Anlagen doppelt so schnell billiger – ab dieser Stufe."),
    "resilience": ("Klimaresilienz", "Halbiert die Folgen von Katastrophen (auch Dunkelflaute, Hitze) – ab dieser Stufe."),
    # technology & infrastructure
    "h2_demo": ("Demonstrationsprogramm Wasserstoff",
                "Eigener grüner Wasserstoff: Elektrolyse, Speicher und Umrüstung von Gasturbinen – ab der nächsten Stufe."),
    "h2_grid": ("Wasserstoff-Netz & Import", "Importierter Wasserstoff für umgerüstete Gasturbinen, dazu Speicher und "
                "Umrüstung (keine Elektrolyse) – ab der nächsten Stufe."),
    "grid_eu": ("Netzausbau Europa", f"+{assumptions()['trade']['grid_eu_bonus_mw'] / 1e3:.0f} GW Leitungen ins Ausland "
                "für Import und Export – ab der nächsten Stufe."),
    "flex": ("Flexible Verbraucher", "E-Autos, Wärmepumpen und Industrie passen ihren Verbrauch an – ab dieser Stufe."),
})
# (heading, when the cards take effect, cards). Policy works at once; infrastructure needs building time.
INFLUENCE_GROUPS = [("Politik & Gesellschaft", "wirkt ab dieser Stufe", ["social", "innovation", "resilience", "flex"]),
                    ("Infrastruktur", "wirkt ab der nächsten Stufe (Bauzeit)", ["h2_demo", "h2_grid", "grid_eu"])]
# cards that cannot do anything in the last stage: infrastructure comes too late, and learning only lowers the cost of
# later builds
NO_EFFECT_LAST = TDict({
    "h2_demo": "Wirkt erst ab der nächsten Stufe – in der letzten Stufe ohne Wirkung.",
    "h2_grid": "Wirkt erst ab der nächsten Stufe – in der letzten Stufe ohne Wirkung.",
    "grid_eu": "Wirkt erst ab der nächsten Stufe – in der letzten Stufe ohne Wirkung.",
    "innovation": "Senkt nur die Kosten späterer Bauprojekte – in der letzten Stufe ohne Wirkung.",
})
INFLUENCE_DETAIL = TDict({
    "h2_demo": "Elektrolyse gibt es nur mit dieser Karte. Sie läuft mit dem Strom eurer neuen Wind- und Solaranlagen oder mit Ökostrom-Überschuss.",
    "h2_grid": "Teuer, aber CO₂-frei: H₂-Turbinen laufen erst, wenn günstigere Kraftwerke nicht reichen. Import: " + "; ".join(
        f"{y}: {_hi['capacity_mw'][y] / 1e3:.0f} GW H₂ (≈ {_hi['capacity_mw'][y] * _eff / 1e3:.0f} GW Strom) "
        f"zu {_hi['price'][y]:.0f} €/MWh H₂" for y in sorted(_hi["capacity_mw"]) if _hi["capacity_mw"][y] > 0) + ".",
    "flex": "Verbrauch wird innerhalb eines Tages verschoben; die Industrie verzichtet bei Knappheit (ab 300 €/MWh). "
            "Regeln und Tarife statt Bauprojekte – deshalb sofort wirksam; wächst mit jeder Stufe.",
})
PHASES = ["lobby", "build", "resolving", "results", "finished"]
STATE_VERSION = 5   # bump when the saved state format changes (older saved games are not loaded)


@lru_cache(maxsize=1)
def default_config() -> dict:
    return yaml.safe_load(GAME_DEFAULT.read_text(encoding="utf-8"))


def stage_years() -> list[int]:
    return list(assumptions()["stages"])


# ----------------------------------------------------------------------------- economics
def annuity(lifetime: float, r: float | None = None) -> float:
    r = assumptions()["discount_rate"] if r is None else r
    return r / (1 - (1 + r) ** -lifetime)


def invest_eur_kw(tech: str, year: int) -> float:
    return float(assumptions()["technologies"][tech]["invest"][year])


def mw_per_token(team: dict, tech: str, year: int, cfg: dict) -> float:
    """MW bought by one build token for this team (DEA cost of the stage year x team learning)."""
    eur_kw = invest_eur_kw(tech, year) * team["learn"].get(tech, 1.0)
    return cfg["token_value_bn"] * 1e9 / (eur_kw * 1e3)


def start_capacities() -> dict:
    ex = assumptions()["existing"]
    cap = {k: 0.0 for k in CAP_KEYS}
    cap.update(onwind_old=ex["onwind"], offwind_old=ex["offwind"],
               solar_utility=ex["solar_total"] * (1 - ex["solar_rooftop_share"]),
               solar_rooftop=ex["solar_total"] * ex["solar_rooftop_share"],
               biomass=ex["biomass"], gas=ex["gas"], coal=ex["lignite"] + ex["hard_coal"], ror=ex["ror"])
    cap.update(fixed_capacities(stage_years()[0]))
    return cap


# ----------------------------------------------------------------------------- creation
def new_game(cfg: dict | None = None, mode: str = "server") -> dict:
    cfg = copy.deepcopy(cfg or default_config())
    seed = cfg.get("seed")
    return {
        "version": STATE_VERSION,
        "pin": f"{secrets.randbelow(900000) + 100000}",
        "mode": mode,
        "cfg": cfg,
        "created": time.time(),
        "seed": int(seed) if seed not in (None, "") else secrets.randbelow(2**31),
        "stage": 0,                     # index 0..3
        "phase": "lobby",
        "timer_end": None,
        "luck": [None] * cfg["stages"],
        "teams": {},
        "log": [],
    }


def can_join(game: dict) -> str | None:
    if game["phase"] in ("resolving", "finished"):
        return tr("Beitritt gerade nicht möglich (Spiel wird berechnet oder ist beendet).")
    if game.get("join_closed"):
        return tr("Die Spielleitung hat den Beitritt geschlossen.")
    if len(game["teams"]) >= game["cfg"].get("max_teams", 99):
        return tr("Das Spiel ist voll.")
    return None


def remove_team(game: dict, tid: str):
    game["teams"].pop(tid, None)


def clean_name(name: str) -> str:
    """Team names are shown on the projector and in charts: no markup characters, no control characters."""
    name = "".join(" " if ch.isspace() else ch for ch in (name or ""))
    name = "".join(ch for ch in name if ch.isprintable() and ch not in "<>{}`\\")
    return " ".join(name.split())[:30]


def add_team(game: dict, name: str) -> tuple[str, str]:
    name = clean_name(name) or tr("Team {0}", len(game['teams']) + 1)
    taken = {t["name"].lower() for t in game["teams"].values()}
    n = len(game["teams"]) + 1
    base = name
    while name.lower() in taken:        # "Rot" -> "Rot (3)"; count on until the name is free, stay within 30 characters
        suffix = f" ({n})"
        name = base[:30 - len(suffix)].rstrip() + suffix
        n += 1
    tid = secrets.token_hex(4)
    while tid in game["teams"]:
        tid = secrets.token_hex(4)
    cap = start_capacities()
    game["teams"][tid] = {
        "id": tid, "name": name, "secret": secrets.token_urlsafe(16), "joined": time.time(),
        "cap": cap,
        "start_cap": copy.deepcopy(cap),
        "learn": {t: 1.0 for t in NEW_TECHS},
        "investments": [],             # {tech, mw, eur_kw, stage, lifetime, fom}
        "blocked": [],                 # techs blocked this stage by backlash
        "influence_tokens": game["cfg"]["influence_tokens_start"],
        "influence_used": {},          # key -> stage index
        "h2_unlocked_from": None,      # H2 storage and conversion (h2_demo or h2_grid)
        "electrolysis_from": None,     # electrolysis (h2_demo only)
        "draft": None,
        "sims_used": 0,
        "submitted": False,
        "status": "bearbeitet",
        "history": [],
        "penalty": 0,
        "ready": False,
        "rev": 0,                      # bumped on every change (refreshes other devices of the team)
    }
    team_short_code(game, tid)
    reset_draft(game, tid)
    return tid, game["teams"][tid]["secret"]


def reset_draft(game: dict, tid: str):
    team = game["teams"][tid]
    s = game["stage"]
    year = stage_years()[s]
    coal_max = assumptions()["existing_params"]["coal_max_mw"][year]
    keep = {k: team["cap"][k] for k in EXISTING}
    keep["coal"] = min(keep["coal"], coal_max)
    for k in EXISTING:
        if k in team["blocked"]:
            keep[k] = 0.0
    team["draft"] = {"build": {t: 0 for t in NEW_TECHS}, "keep": keep, "convert_mw": 0.0, "borrow": 0,
                     "influence_bought": 0, "influence_new": []}
    team["sims_used"] = 0
    team["sim_log"] = []          # the simulator tests of this stage: plan + key figures (restore an earlier plan)
    team["submitted"] = False
    team["ready"] = False
    team["status"] = "bearbeitet"
    team["rev"] = team.get("rev", 0) + 1


# ----------------------------------------------------------------------------- decisions
def tokens_total(game: dict, tid: str) -> int:
    d = game["teams"][tid]["draft"]
    cfg = game["cfg"]
    return cfg["build_tokens"][game["stage"]] + d["borrow"] - d["influence_bought"] * cfg["influence_token_price"]


def tokens_left(game: dict, tid: str) -> int:
    return tokens_total(game, tid) - sum(game["teams"][tid]["draft"]["build"].values())


def credit_used(game: dict, tid: str) -> int:
    """Credit tokens the plan really needs (beyond the normal build tokens). Only these cost money; credit that was
    taken but not used is given back when the stage is closed."""
    d = game["teams"][tid]["draft"]
    return min(d["borrow"], max(0, d["borrow"] - tokens_left(game, tid)))


H2_TECHS = ("h2_package", "h2_storage")


def h2_available(game: dict, tid: str, tech: str | None = None) -> bool:
    """Storage and conversion: after either H2 card. Electrolysis ("h2_package"): only after h2_demo."""
    team = game["teams"][tid]
    if tech == "h2_package":   # fallback for saved games without electrolysis_from
        u = team["electrolysis_from"] if "electrolysis_from" in team else team["h2_unlocked_from"]
    else:
        u = team["h2_unlocked_from"]
    return u is not None and game["stage"] >= u


def can_build(game: dict, tid: str, tech: str) -> tuple[bool, str]:
    team = game["teams"][tid]
    if tech in team["blocked"]:
        return False, tr("Nach Protesten in dieser Stufe gesperrt")
    if tech in H2_TECHS and not h2_available(game, tid, tech):
        if tech == "h2_package":
            return False, tr("Erst nach der Karte „Demonstrationsprogramm Wasserstoff“ (ab der nächsten Stufe)")
        return False, tr("Erst nach einer der beiden Wasserstoff-Karten (ab der nächsten Stufe)")
    if tech == "biomass_flex":
        year = stage_years()[game["stage"]]
        add = (team["draft"]["build"]["biomass_flex"] + 1) * mw_per_token(team, tech, year, game["cfg"])
        if team["cap"]["biomass_flex"] + add > flex_max(game, tid) + 1:
            return False, tr("Höchstens das Dreifache der Biomasse-Leistung, die ihr weiterbetreibt")
    return True, ""


def editable(game: dict, tid: str) -> bool:
    return game["phase"] == "build" and not game["teams"][tid]["submitted"]


def change_build(game: dict, tid: str, tech: str, delta: int) -> str | None:
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    d = game["teams"][tid]["draft"]
    if delta > 0:
        ok, why = can_build(game, tid, tech)
        if not ok:
            return why
        if tokens_left(game, tid) < delta:
            return tr("Keine Bau-Token mehr übrig.")
    full = tech == "gas_new" and converts_all(game, tid)
    d["build"][tech] = max(0, d["build"][tech] + delta)
    if tech == "gas_new":   # a conversion slider at full stays at full when turbines are added or taken back
        mx = max_convert(game, tid)
        d["convert_mw"] = mx if full else min(d["convert_mw"], mx)
    return None


def set_keep(game: dict, tid: str, tech: str, mw: float) -> str | None:
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    team = game["teams"][tid]
    year = stage_years()[game["stage"]]
    mx = team["cap"][tech]
    if tech == "coal":
        mx = min(mx, assumptions()["existing_params"]["coal_max_mw"][year])
    if tech in team["blocked"]:
        mx = 0.0
    team["draft"]["keep"][tech] = float(min(max(0.0, mw), mx))
    return None


def plan_view(game: dict, tid: str) -> dict:
    """The team as the plan of the current stage sees it. After the stage was booked, team["cap"], ["learn"] and
    ["blocked"] already hold the result, but the draft stays (until the next stage starts; for good after the last
    stage): use the values from the start of the stage so the plan is not added a second time."""
    team = game["teams"][tid]
    start = team.get("stage_start")
    if start and team["history"] and team["history"][-1]["stage"] == game["stage"]:
        return {**team, **start}
    return team


def max_convert(game: dict, tid: str) -> float:
    team = plan_view(game, tid)
    if not h2_available(game, tid):
        return 0.0
    year = stage_years()[game["stage"]]
    new_gas = team["cap"]["gas_new"] + team["draft"]["build"]["gas_new"] * mw_per_token(team, "gas_new", year, game["cfg"])
    return float(new_gas)


CONVERT_STEP = 60.0   # MW: closer to the maximum than this counts as "all" (the slider has steps of 0.1 GW)


def converts_all(game: dict, tid: str) -> bool:
    """Does the plan convert all new gas turbines to hydrogen (and is there anything to convert)?"""
    mx = max_convert(game, tid)
    return mx > 0 and game["teams"][tid]["draft"]["convert_mw"] >= mx - CONVERT_STEP


def unconverted_mw(game: dict, tid: str) -> float:
    """New gas turbines that would still burn natural gas although the team could convert them."""
    if not h2_ready(game, tid):
        return 0.0
    return max(0.0, max_convert(game, tid) - effective_convert(game, tid))


def h2_capacity_planned(game: dict, tid: str, tech: str = "h2_package") -> float:
    """Existing capacity plus tokens drafted this stage (tokens > 0 is enough to count as planned)."""
    team = plan_view(game, tid)
    return team["cap"].get(tech, 0.0) + team["draft"]["build"].get(tech, 0)


def h2_ready(game: dict, tid: str) -> bool:
    """Conversion needs a hydrogen supply: own electrolysis and storage (existing or drafted), or pipeline import."""
    return all(h2_capacity_planned(game, tid, t) > 0 for t in H2_TECHS) or h2_import_cap(game, tid) > 0


def effective_convert(game: dict, tid: str) -> float:
    """Conversion that actually happens: limited by new gas available, needs electrolysis and storage."""
    team = plan_view(game, tid)
    if not h2_ready(game, tid):
        return 0.0
    year = stage_years()[game["stage"]]
    new_gas = team["cap"]["gas_new"] + team["draft"]["build"]["gas_new"] * mw_per_token(team, "gas_new", year, game["cfg"])
    new_gas -= backlash_cut(game, tid).get("gas_new", 0.0)
    return float(max(0.0, min(team["draft"]["convert_mw"], new_gas)))


def set_convert(game: dict, tid: str, mw: float) -> str | None:
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    team = game["teams"][tid]
    if mw > 0 and not h2_ready(game, tid):
        return (tr("Umrüsten geht erst mit Wasserstoff: aus Elektrolyse und Speicher (gebaut oder in dieser Stufe geplant) oder über das Wasserstoff-Netz."))
    mx = max_convert(game, tid)
    team["draft"]["convert_mw"] = float(mx if mw >= mx - CONVERT_STEP and mw > 0 else max(0.0, mw))
    return None


def set_borrow(game: dict, tid: str, n: int) -> str | None:
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    d = game["teams"][tid]["draft"]
    n = int(min(max(0, n), game["cfg"]["max_borrow_tokens"]))
    used = sum(d["build"].values())
    if game["cfg"]["build_tokens"][game["stage"]] + n - d["influence_bought"] * game["cfg"]["influence_token_price"] < used:
        return tr("Nehmt erst Bau-Token zurück.")
    d["borrow"] = n
    return None


def buy_influence(game: dict, tid: str, delta: int = 1) -> str | None:
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    team = game["teams"][tid]
    d = team["draft"]
    if delta > 0:
        if tokens_left(game, tid) < game["cfg"]["influence_token_price"]:
            return tr("Nicht genug Bau-Token.")
        d["influence_bought"] += 1
        team["influence_tokens"] += 1
    else:
        if d["influence_bought"] == 0 or team["influence_tokens"] - len(d["influence_new"]) <= 0:
            return tr("Nichts zurückzunehmen.")
        d["influence_bought"] -= 1
        team["influence_tokens"] -= 1
    return None


def set_influence(game: dict, tid: str, key: str, on: bool) -> str | None:
    """Choose (on=True) or take back (on=False) an influence measure. Setting the state it already has changes nothing,
    so two devices of a team pressing the same button at once do not cancel each other out."""
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    team = game["teams"][tid]
    d = team["draft"]
    if key not in INFLUENCE:
        return None
    if key in team["influence_used"]:
        return tr("Bereits eingesetzt.")
    if not on:
        if key in d["influence_new"]:
            d["influence_new"].remove(key)
        return None
    if key in d["influence_new"]:
        return None
    blocked = card_blocked(game, key)
    if blocked:
        return blocked
    if team["influence_tokens"] - len(d["influence_new"]) <= 0:
        return tr("Kein Einfluss-Token frei.")
    d["influence_new"].append(key)
    return None


def is_last_stage(game: dict) -> bool:
    return game["stage"] >= game["cfg"]["stages"] - 1


def card_blocked(game: dict, key: str) -> str | None:
    """Why this card cannot be played now (None = it can): in the last stage, cards without any effect are blocked."""
    if is_last_stage(game) and key in NO_EFFECT_LAST:
        return NO_EFFECT_LAST[key]
    return None


def toggle_influence(game: dict, tid: str, key: str) -> str | None:
    """Switch an influence measure on or off (calibration bot; the team page uses set_influence)."""
    return set_influence(game, tid, key, key not in game["teams"][tid]["draft"]["influence_new"])


def influence_active(game: dict, tid: str, key: str) -> bool:
    team = game["teams"][tid]
    return key in team["influence_used"] or key in team["draft"]["influence_new"]


# ----------------------------------------------------------------------------- public backlash (protests)
def backlash_probability(game: dict, tid: str, tech: str) -> float:
    """Chance of protests against this technology with the current plan: new plants per token built this stage,
    existing plants if they are kept at all. The card "Akzeptanz & Teilhabe" halves it."""
    cfg = game["cfg"]
    if not cfg.get("backlash_enabled", True):
        return 0.0
    d = game["teams"][tid]["draft"]
    f = 0.5 if influence_active(game, tid, "social") else 1.0
    risk = cfg["backlash_risk"].get(tech, "none")
    if tech in NEW_TECHS:
        n = d["build"].get(tech, 0)
        p = cfg["backlash_rates_new"][risk] * f
        return 1 - (1 - p) ** n if n > 0 else 0.0
    if tech in EXISTING:
        return cfg["backlash_rates_existing"][risk] * f if d["keep"].get(tech, 0) > 0 else 0.0
    return 0.0


def draw_backlash(game: dict, tid: str) -> list[str]:
    """Technologies hit by protests this stage (team-specific chance, reproducible from the game seed)."""
    rng = _rng(game, "backlash", tid, game["stage"])
    out = []
    for t in NEW_TECHS + EXISTING:
        x = rng.random()               # one number per technology: the draw does not depend on the other plans
        if x < backlash_probability(game, tid, t):
            out.append(t)
    return out


def backlash_cut(game: dict, tid: str) -> dict[str, float]:
    """Last stage: MW that protests stopped (half of what was planned this stage for a new technology, half of what
    was kept for an existing plant). Only after the stage was closed - the simulator never knows about protests."""
    if game["phase"] == "build" or not is_last_stage(game):
        return {}
    team = plan_view(game, tid)
    d = team["draft"] or {}
    frac = float(game["cfg"].get("final_backlash_cut", 0.5))
    year = stage_years()[game["stage"]]
    out = {}
    for t in d.get("backlash") or []:
        if t in NEW_TECHS and d["build"].get(t, 0) > 0:
            out[t] = frac * d["build"][t] * mw_per_token(team, t, year, game["cfg"])
        elif t in EXISTING and d["keep"].get(t, 0) > 0:
            out[t] = frac * d["keep"][t]
    return out


def apply_ageing(cap: dict, start_cap: dict, year: int) -> dict:
    """Existing wind/PV fleet shrinks over time (fleet_remaining); team caps store the un-aged values."""
    rem = assumptions()["fleet_remaining"]
    out = dict(cap)
    out["onwind_old"] = start_cap.get("onwind_old", 0.0) * rem["onwind_old"][year]
    out["offwind_old"] = start_cap.get("offwind_old", 0.0) * rem["offwind_old"][year]
    for t in ("solar_utility", "solar_rooftop"):
        out[t] = max(0.0, cap[t] - start_cap.get(t, 0.0) * (1 - rem["solar"][year]))
    return out


def old_fleet(team: dict, key: str, year: int) -> float:
    """Remaining MW of the start fleet (key: onwind_old, offwind_old, solar_utility, solar_rooftop)."""
    rem = assumptions()["fleet_remaining"]
    r = rem["solar"][year] if key.startswith("solar") else rem[key][year]
    return team["start_cap"].get(key, 0.0) * r


def trade_cap(game: dict, tid: str, year: int | None = None) -> float:
    team = game["teams"][tid]
    s = game["stage"]
    year = year or stage_years()[s]
    used = team["influence_used"].get("grid_eu")
    bonus = assumptions()["trade"]["grid_eu_bonus_mw"] if used is not None and used < stage_years().index(year) else 0
    return trade_capacity(year) + bonus


def h2_import_cap(game: dict, tid: str, year: int | None = None) -> float:
    """Pipeline hydrogen (influence "h2_grid"): from the stage after the card was played."""
    team = game["teams"][tid]
    year = year or stage_years()[game["stage"]]
    used = team["influence_used"].get("h2_grid")
    if used is None or used >= stage_years().index(year):
        return 0.0
    return float(assumptions()["technologies"]["h2_import"]["capacity_mw"][year])


def flex_caps(game: dict, tid: str, year: int | None = None, draft: bool = True) -> dict[str, float]:
    """Flexible consumers (influence "flex", a policy card): active from the stage in which the card is played.
    draft=False: only cards played in earlier stages (capacities at the start of the stage, also after booking)."""
    team = game["teams"][tid]
    year = year or stage_years()[game["stage"]]
    idx = stage_years().index(year)
    used = team["influence_used"].get("flex")
    chosen_now = draft and idx == game["stage"] and "flex" in ((team.get("draft") or {}).get("influence_new") or [])
    if not chosen_now and (used is None or used > idx or (not draft and used == idx)):
        return {"flex_shift": 0.0, "flex_shed": 0.0}
    fl = assumptions()["flexibility"]
    return {"flex_shift": float(fl["shift_mw"][year]), "flex_shed": float(fl["shed_mw"][year])}


def portfolio(game: dict, tid: str, aged: bool = True) -> dict:
    """Capacities (MW) that would be in operation this stage with the current draft (after booking: the result)."""
    team = plan_view(game, tid)
    d = team["draft"]
    year = stage_years()[game["stage"]]
    cap = dict(team["cap"])
    for t in NEW_TECHS:
        cap[t] = team["cap"][t] + d["build"][t] * mw_per_token(team, t, year, game["cfg"])
    for k in EXISTING:
        cap[k] = d["keep"][k]
    for t, mw in backlash_cut(game, tid).items():   # last stage: protests stop half of what was planned
        cap[t] = max(0.0, cap[t] - mw)
    # flexibilisation only works at biomass plants that are kept
    cap["biomass_flex"] = min(cap["biomass_flex"], flex_max(game, tid))
    conv = effective_convert(game, tid)
    cap["gas_new"] -= conv
    cap["gas_new_h2"] = team["cap"]["gas_new_h2"] + conv
    cap.update(fixed_capacities(year))
    cap["trade"] = trade_cap(game, tid, year)
    cap.update(flex_caps(game, tid, year))
    cap["h2_import"] = h2_import_cap(game, tid, year)
    if aged:
        cap = apply_ageing(cap, team["start_cap"], year)
    return cap


def new_renewables(game: dict, tid: str) -> dict:
    """MW of wind and solar the team has built itself (with this stage's draft), without the start fleet: these plants
    may supply the team's electrolysers like a supply contract (see ptz.engine.model.simulate)."""
    cap = portfolio(game, tid, aged=False)
    start = game["teams"][tid]["start_cap"]
    return {k: max(0.0, cap[k] - (start.get(k, 0.0) if k.startswith("solar") else 0.0))
            for k in ("onwind", "offwind", "solar_utility", "solar_rooftop")}


def flex_max(game: dict, tid: str) -> float:
    """Max. effective flexibilisation MW: max_per_base x kept biomass base capacity."""
    k = assumptions()["technologies"]["biomass_flex"].get("max_per_base", 1.0)
    return k * game["teams"][tid]["draft"]["keep"]["biomass"]


def flex_built(game: dict, tid: str) -> float:
    """Biomass flexibilisation MW owned after this stage's draft (independent of how much biomass is kept)."""
    team = plan_view(game, tid)
    year = stage_years()[game["stage"]]
    return (team["cap"]["biomass_flex"] + team["draft"]["build"]["biomass_flex"] * mw_per_token(team, "biomass_flex", year, game["cfg"])
            - backlash_cut(game, tid).get("biomass_flex", 0.0))


# capacity that can be dispatched on demand (storage at full power; wind and sun count zero, run-of-river half)
FIRM_KEYS = ["gas", "gas_new", "coal", "other_fossil", "reserve", "biomass", "biomass_flex"]   # + h2_firm()
H2_FIRM_HOURS = 336   # converted turbines count as secured only as far as hydrogen lasts through a 2-week Dunkelflaute
# storage and flexible demand help for hours, not through a multi-day Dunkelflaute: shown separately
SHORT_KEYS = ["battery", "battery_old", "phs", "flex_shift", "flex_shed"]


def h2_firm(cap: dict) -> float:
    """Converted H2 turbines that count as secured: limited by the hydrogen available for two weeks
    (pipeline import + full store / 336 h, converted to electricity). A convention for the display only -
    scoring uses the hourly model, where electrolysis can also refill the store."""
    e = assumptions()["technologies"]["gas_new"]["efficiency"]
    supply = (cap.get("h2_import", 0.0) + cap.get("h2_storage", 0.0) / H2_FIRM_HOURS) * e
    return min(cap.get("gas_new_h2", 0.0), supply)


def firm_capacity(cap: dict) -> float:
    """Secured capacity: dispatchable plants only (no storage, no flexible demand, no imports)."""
    return (sum(cap.get(k, 0.0) for k in FIRM_KEYS) + h2_firm(cap)
            + 0.5 * cap.get("ror", 0.0) + 0.65 * cap.get("waste", 0.0))


def short_term_capacity(cap: dict) -> float:
    """Storage and flexible demand: full power, but only for a few hours."""
    return sum(cap.get(k, 0.0) for k in SHORT_KEYS)


def h2_reach(cap: dict) -> dict:
    """What a full hydrogen store gives back: electricity (TWh) and full-load hours of the H2 turbines."""
    e = assumptions()["technologies"]["gas_new"]["efficiency"]
    twh_el = cap.get("h2_storage", 0.0) * e / 1e6
    turb = cap.get("gas_new_h2", 0.0)
    return {"store_twh": cap.get("h2_storage", 0.0) / 1e6, "twh_el": twh_el,
            "hours": (twh_el * 1e6 / turb) if turb > 0 else 0.0}


def h2_warnings(cap: dict) -> list[str]:
    """Missing building blocks of the hydrogen chain (electrolysis or import -> storage -> converted turbines)."""
    el, st, tu = cap.get("h2_package", 0.0) > 1, cap.get("h2_storage", 0.0) > 1, cap.get("gas_new_h2", 0.0) > 1
    imp = cap.get("h2_import", 0.0) > 1
    if not (el or st or tu):
        return []
    out = []
    e = assumptions()["technologies"]["gas_new"]["efficiency"]
    if tu and not st and not imp:
        out.append(tr("Umgerüstete Gasturbinen ohne Wasserstoff-Speicher liefern keinen Strom."))
    if tu and st and not el and not imp:
        out.append(tr("Ohne Elektrolyse bleibt der Wasserstoff-Speicher leer, und die H₂-Turbinen liefern nichts."))
    if tu and imp and not st and cap["gas_new_h2"] > cap["h2_import"] * e * 1.05:
        out.append(tr("Das Wasserstoff-Netz versorgt höchstens {0:.0f} GW eurer H₂-Turbinen gleichzeitig. Für Spitzen braucht ihr zusätzlich einen Speicher.", cap['h2_import'] * e / 1e3))
    if el and not st:
        out.append(tr("Elektrolyse ohne Speicher: Ihr könnt den Wasserstoff nicht aufheben."))
    if st and not el and not tu and not imp:
        out.append(tr("Ein Speicher allein nützt nichts. Es fehlen Elektrolyse und umgerüstete Gasturbinen."))
    if (el or imp) and st and not tu:
        out.append(tr("Ihr erzeugt und speichert Wasserstoff, macht aber keinen Strom daraus. Es fehlen umgerüstete Gasturbinen."))
    return out


CAP_GROUPS = {
    "Wind": ["onwind_old", "onwind", "offwind_old", "offwind"],
    "Sonne": ["solar_utility", "solar_rooftop"],
    "Speicher": ["battery_old", "battery", "phs"],
    "Steuerbar CO₂-frei": ["biomass", "biomass_flex", "ror", "gas_new_h2"],
    "Steuerbar fossil": ["coal", "gas", "gas_new", "other_fossil", "reserve", "waste"],
    "Wasserstoff-Elektrolyse": ["h2_package"],
    "Flexible Verbraucher": ["flex_shift", "flex_shed"],
}


def cap_groups(cap: dict) -> dict[str, float]:
    return {g: sum(cap.get(k, 0.0) for k in ks) for g, ks in CAP_GROUPS.items()}


def old_pv_share(game: dict, tid: str, stage: int, cap: dict | None) -> dict[str, float]:
    """Share of the start fleet in a stage's PV capacity (the model has one block per PV type for old and new)."""
    team, year = game["teams"][tid], stage_years()[stage]
    return {k: min(1.0, old_fleet(team, k, year) / cap[k]) for k in ("solar_utility", "solar_rooftop")
            if (cap or {}).get(k, 0.0) > 1}


def stage_start_cap(game: dict, tid: str) -> dict:
    """Capacities at the start of the current stage (before this stage's decisions)."""
    team = plan_view(game, tid)
    year = stage_years()[game["stage"]]
    cap = dict(team["cap"])
    cap.update(fixed_capacities(year))
    cap["trade"] = trade_cap(game, tid, year)
    cap.update(flex_caps(game, tid, year, draft=False))
    cap["h2_import"] = h2_import_cap(game, tid, year)
    return apply_ageing(cap, team["start_cap"], year)


def draft_summary(game: dict, tid: str) -> dict:
    """What the team is about to do this stage (for the confirmation dialog)."""
    team = game["teams"][tid]
    d = team["draft"]
    year = stage_years()[game["stage"]]
    builds = {t: (n, n * mw_per_token(team, t, year, game["cfg"])) for t, n in d["build"].items() if n > 0}
    coal_max = assumptions()["existing_params"]["coal_max_mw"][year]
    allowed = {k: (min(team["cap"][k], coal_max) if k == "coal" else team["cap"][k]) for k in EXISTING}
    retire = {k: allowed[k] - d["keep"][k] for k in EXISTING if allowed[k] - d["keep"][k] > 1}
    forced = {"coal": team["cap"]["coal"] - allowed["coal"]} if team["cap"]["coal"] - allowed["coal"] > 1 else {}
    return {"builds": builds, "retire": retire, "forced": forced, "convert": effective_convert(game, tid),
            "influence": list(d["influence_new"]),
            "tokens_left": tokens_left(game, tid) - (d["borrow"] - credit_used(game, tid)),   # normal tokens only
            "influence_free": team["influence_tokens"] - len(d["influence_new"]), "borrow": d["borrow"]}


def biomass_share(game: dict, tid: str) -> float:
    team = game["teams"][tid]
    base = team["start_cap"]["biomass"]
    return (team["draft"]["keep"]["biomass"] / base) if base > 0 else 0.0


# ----------------------------------------------------------------------------- shared luck
def _rng(game: dict, *salt) -> np.random.Generator:
    return np.random.default_rng([game["seed"], *[zlib.crc32(str(x).encode()) for x in salt]])


def draw_luck(game: dict) -> dict:
    """Shared luck of the current stage: weather year, demand shock and (maybe) a disaster."""
    cfg, a = game["cfg"], assumptions()
    s = game["stage"]
    rng = np.random.default_rng([game["seed"], 1000 + s])
    probs = cfg.get("weather_probabilities") or {"normal": 1 - cfg.get("harder_year_probability", 0.3),
                                                 "hard": cfg.get("harder_year_probability", 0.3), "extreme": 0.0}
    x = rng.random()
    level = "extreme" if x < probs.get("extreme", 0) else ("hard" if x < probs.get("extreme", 0) + probs.get("hard", 0)
                                                           else "normal")
    wy = {"normal": a["normal_weather_year"], "hard": a["harder_weather_year"], "extreme": a["extreme_weather_year"]}
    luck = {"weather_year": wy[level], "weather_level": level, "harder_year": level != "normal",
            "demand_shock": float(np.clip(rng.normal(0, cfg["demand_shock_sd"]), -0.1, 0.1)),
            "event": None}
    if cfg["disasters_enabled"] and rng.random() < cfg["disaster_probability"][s]:
        kinds = list(cfg["disaster_type_weights"])
        w = np.array([cfg["disaster_type_weights"][k] for k in kinds], dtype=float)
        kind = kinds[rng.choice(len(kinds), p=w / w.sum())]
        if kind == "storm":
            start = int(rng.integers(0, 49)) * 168
            hit = [t for t in ["onwind", "offwind", "solar", "gas", "gas_new", "coal", "biomass", "battery",
                               "h2_package", "ror"] if rng.random() < cfg["storm_hit_probability"]]
            ev = {"kind": "storm", "start": start, "hours": 4 * 168, "factors": {t: 0.5 for t in hit},
                  "demand_factor": 1.0}
        elif kind == "dunkelflaute":
            # two weeks between November and February
            windows = list(range(0, 59 * 24 - 336, 24)) + list(range(305 * 24, 8760 - 336, 24))
            start = int(rng.choice(windows))
            ev = {"kind": "dunkelflaute", "start": start, "hours": 336,
                  "factors": {"onwind": 0.3, "offwind": 0.3, "solar": 0.5}, "demand_factor": 1.05}
        else:
            start = int(rng.integers(152, 244 - 28)) * 24  # June - September
            ev = {"kind": "heat", "start": start, "hours": 4 * 168,
                  "factors": {"gas": 0.8, "gas_new": 0.8, "coal": 0.8, "biomass": 0.8, "ror": 0.6},
                  "demand_factor": 1.03}
        luck["event"] = ev
    return luck


def team_event(game: dict, tid: str, event: dict | None) -> dict | None:
    if not event:
        return None
    ev = copy.deepcopy(event)
    if influence_active(game, tid, "resilience"):
        k = game["cfg"]["resilience_factor"]
        ev["factors"] = {t: 1 - (1 - f) * k for t, f in ev["factors"].items()}
        ev["demand_factor"] = 1 + (ev["demand_factor"] - 1) * k
    return ev


EVENT_TEXT = TDict({
    "storm": "Sturm/Hochwasser: Anlagen beschädigt – betroffene Technologien liefern 4 Wochen nur halbe Leistung.",
    "dunkelflaute": "Kalte Dunkelflaute: 2 Wochen kaum Wind und wenig Sonne, dazu höherer Verbrauch.",
    "heat": "Hitze & Dürre: 4 Wochen Kühlwassermangel und niedrige Flusspegel – Kraftwerke gedrosselt.",
})


WEATHER_TEXT = TDict({"normal": "normales Jahr", "hard": "schwieriges Jahr: kälter, weniger Wind",
                     "extreme": "extremer Winter: lange Kälte, kaum Wind"})


def weather_level(luck: dict) -> str:
    return luck.get("weather_level") or ("hard" if luck.get("harder_year") else "normal")


def describe_luck(luck: dict | None) -> str:
    if not luck:
        return ""
    parts = [tr("Wetterjahr {0} ({1})", luck['weather_year'], WEATHER_TEXT[weather_level(luck)]),
             tr("Verbrauch {0} %", ("+" if luck['demand_shock'] >= 0 else "−") + num(abs(luck['demand_shock']) * 100, 1))]
    ev = luck.get("event")
    if ev:
        week = ev["start"] // 168 + 1
        parts.append(tr("{0} (ab Woche {1})", EVENT_TEXT[ev['kind']], week))
        if ev["kind"] == "storm" and ev["factors"]:
            parts.append(tr("Betroffen: ") + ", ".join(LABELS.get(t, tr("PV") if t == "solar" else t) for t in ev["factors"]))
    else:
        parts.append(tr("Keine Katastrophe"))
    return " | ".join(parts)


# ----------------------------------------------------------------------------- costs & scoring
def system_cost(game: dict, tid: str, cap: dict, summary: dict, pending_investments: list) -> dict:
    """Annual system cost (EUR bn/yr) and EUR/MWh for the stage."""
    a = assumptions()
    team = game["teams"][tid]
    year = stage_years()[game["stage"]]
    tech = a["technologies"]
    capex = fom_new = programme = 0.0
    for inv in team["investments"] + pending_investments:
        base = inv["eur"] if "eur" in inv else inv["mw"] * 1e3 * inv["eur_kw"]
        capex += base * annuity(inv["lifetime"])
        fom_new += base * inv["fom"] / 100
        if inv["tech"] == "influence":
            programme += base * annuity(inv["lifetime"])
    exp = a["existing_params"]
    fb = a["fixed_blocks"]
    fom_exist = (cap["coal"] * exp["coal"]["fom_eur_kw"] + cap["gas"] * exp["gas"]["fom_eur_kw"]
                 + cap["biomass"] * exp["biomass"]["fom_eur_kw"] + cap["ror"] * exp["ror"]["fom_eur_kw"]) * 1e3
    for k in FIXED_KEYS:
        fom_exist += cap.get(k, 0.0) * 1e3 * fb[k]["fom_eur_kw"]
    # existing wind and PV that is still in operation: fixed O&M at today's cost level
    for key, t in [("onwind_old", "onwind"), ("offwind_old", "offwind"), ("solar_utility", "solar_utility"),
                   ("solar_rooftop", "solar_rooftop")]:
        fom_exist += old_fleet(team, key, year) * 1e3 * tech[t]["invest"][year] * tech[t]["fom"] / 100
    premium = credit_used(game, tid) * game["cfg"]["token_value_bn"] * 1e9 * game["cfg"]["borrow_premium"] / 5
    # Damage from unserved energy (value of lost load) is reported, but it is NOT part of the
    # cost score: a supply gap already costs the reliability points, it should not cost the cost points as well.
    nse = summary["unserved_twh"] * 1e6 * a["voll_eur_per_mwh"]
    total = capex + fom_new + fom_exist + premium + summary["opex_bn"] * 1e9
    served = max(summary["served_twh"], 1e-6) * 1e6
    return {"capex_bn": capex / 1e9, "fom_bn": (fom_new + fom_exist) / 1e9, "opex_bn": summary["opex_bn"],
            "borrow_bn": premium / 1e9, "blackout_bn": nse / 1e9, "total_bn": total / 1e9,
            "programme_bn": programme / 1e9,   # part of capex_bn: bought influence tokens
            "eur_per_mwh": total / served}


COST_PARTS = TDict({   # key -> label of the cost breakdown (order = display order)
    "invest": "Investitionen (nur neue Anlagen)", "fom": "Wartung & Personal (alle Anlagen)", "fuel": "Brennstoff & variable Kosten",
    "co2": "CO₂-Preis", "trade": "Importe minus Exporte", "h2_import": "Wasserstoff-Import",
    "programme": "Einfluss-Programme", "borrow": "Kreditaufschlag"})


def cost_parts(summary: dict, cost: dict) -> dict[str, float]:
    """The generation and storage costs split up (EUR bn/yr; they add up to cost["total_bn"]): investments, fixed O&M,
    fuel, CO₂ price, imports minus exports, hydrogen imports, influence programmes, credit surcharge."""
    from ptz.engine.model import FOSSIL, co2_intensity as tech_co2
    year = summary.get("year") or stage_years()[0]
    det = summary.get("opex_detail_bn") or {}
    g = summary.get("generation_twh", {})
    ci = tech_co2(year)
    co2 = sum(g.get(k, 0.0) * ci[k] for k in FOSSIL) * assumptions()["prices"]["co2"][year] / 1e3   # Mt x €/t -> bn
    trade = det.get("import", 0.0) + det.get("export", 0.0)
    h2 = det.get("h2_import", 0.0)
    fuel = cost.get("opex_bn", 0.0) - trade - h2 - co2
    programme = cost.get("programme_bn", 0.0)
    return {"invest": cost.get("capex_bn", 0.0) - programme, "fom": cost.get("fom_bn", 0.0), "fuel": fuel, "co2": co2,
            "trade": trade, "h2_import": h2, "programme": programme, "borrow": cost.get("borrow_bn", 0.0)}


def per_mwh(bn: float, summary: dict) -> float:
    """EUR bn per year -> EUR per MWh of served demand (like eur_per_mwh)."""
    served = max(summary.get("served_twh", 0.0), 1e-6)
    return bn * 1e3 / served


def points_higher_better(value: float, thresholds: list) -> int:
    for i, th in enumerate(thresholds[:5]):   # values for 5, 4, 3, 2, 1 points
        if value >= th:
            return 5 - i
    return 0


def points_lower_better(value: float, thresholds: list) -> int:
    for i, th in enumerate(thresholds[:5]):
        if value <= th:
            return 5 - i
    return 0


def clean_points_detail(cfg: dict, s: int, summary: dict) -> dict:
    """CO2 category: share of CO2-free electricity (EEG logic) AND emissions in Mt (net-zero path, territorial).
    The worse of the two counts. Old configs without co2_mt_thresholds score the share only."""
    out = {"share": points_higher_better(summary["clean_share"], cfg["clean_thresholds"][s])}
    if cfg.get("co2_mt_thresholds"):
        out["co2"] = points_lower_better(summary["co2_mt"], cfg["co2_mt_thresholds"][s])
    return out


def score(game: dict, summary: dict, cost: dict) -> dict:
    cfg, s = game["cfg"], game["stage"]
    return {
        "reliability": points_lower_better(summary["lole_hours"], cfg["lole_thresholds"]),
        "clean": min(clean_points_detail(cfg, s, summary).values()),
        "cost": points_lower_better(cost["eur_per_mwh"], cfg["cost_thresholds"][s]),
    }


def stage_investments(game: dict, tid: str) -> list:
    team = game["teams"][tid]
    d = team["draft"]
    year = stage_years()[game["stage"]]
    tech = assumptions()["technologies"]
    out = []
    cut = backlash_cut(game, tid)          # what protests stopped is not built and not paid
    for t in NEW_TECHS:
        if d["build"][t] > 0:
            mw = d["build"][t] * mw_per_token(team, t, year, game["cfg"]) - cut.get(t, 0.0)
            out.append({"tech": t, "mw": mw, "eur_kw": invest_eur_kw(t, year) * team["learn"][t],
                        "stage": game["stage"], "lifetime": tech[t]["lifetime"], "fom": tech[t]["fom"]})
    if d.get("influence_bought"):
        cfg = game["cfg"]
        eur = d["influence_bought"] * cfg["influence_token_price"] * cfg["token_value_bn"] * 1e9
        out.append({"tech": "influence", "mw": 0.0, "eur_kw": 0.0, "eur": eur, "stage": game["stage"],
                    "lifetime": cfg.get("influence_lifetime", 20), "fom": 0.0})
    conv = effective_convert(game, tid)
    if conv > 0:
        out.append({"tech": "gas_new_h2", "mw": conv, "eur_kw": tech["gas_new"]["conversion_invest"],
                    "stage": game["stage"], "lifetime": tech["gas_new"]["lifetime"], "fom": 0.0})
    return out


def engine_args(game: dict, tid: str, luck: dict | None = None) -> dict:
    """Arguments for ptz.engine.model.simulate. luck=None -> Dispatch-Simulator (normal year, no shocks)."""
    a = assumptions()
    year = stage_years()[game["stage"]]
    args = {"cap": portfolio(game, tid), "year": year, "biomass_energy_share": biomass_share(game, tid),
            "ppa_mw": new_renewables(game, tid)}
    if luck is None:
        args.update(weather_year=a["normal_weather_year"], demand_shock=0.0, event=None)
    else:
        args.update(weather_year=luck["weather_year"], demand_shock=luck["demand_shock"],
                    event=team_event(game, tid, luck["event"]))
    return args


def plan_signature(game: dict, tid: str) -> str:
    """The team's plan for this stage as text: equal signatures = same plan (simulator: is the result still current?)."""
    return draft_signature(game["teams"][tid]["draft"])


def draft_signature(draft: dict) -> str:
    return json.dumps(draft, sort_keys=True)


def log_simulation(game: dict, tid: str, draft: dict, summary: dict, ev: dict, at: float) -> dict:
    """Remember a simulator test of this stage: the plan that was tested and its key figures."""
    team = game["teams"][tid]
    log = team.setdefault("sim_log", [])
    entry = {"no": len(log) + 1, "time": at, "plan": copy.deepcopy(draft),
             "points": int(sum(ev["points"].values())), "lole": summary["lole_hours"], "co2": summary["co2_mt"],
             "share": summary["clean_share"], "eur": ev["cost"]["eur_per_mwh"]}
    log.append(entry)
    return entry


def best_simulation(game: dict, tid: str) -> int | None:
    """Number of the best test of this stage: most points, then least CO₂, then lowest costs."""
    log = game["teams"][tid].get("sim_log") or []
    if not log:
        return None
    return min(log, key=lambda e: (-e["points"], e["co2"], e["eur"]))["no"]


def simulation_for_plan(game: dict, tid: str) -> int | None:
    """Number of the test whose plan is the current plan (the latest one if several), or None."""
    sig = plan_signature(game, tid)
    hits = [e["no"] for e in game["teams"][tid].get("sim_log") or [] if draft_signature(e["plan"]) == sig]
    return hits[-1] if hits else None


def restore_simulation(game: dict, tid: str, no: int) -> str | None:
    """Put back the plan of simulator test `no` of this stage. Influence tokens bought with build tokens belong to the
    plan: the team's token count follows the restored plan."""
    if not editable(game, tid):
        return tr("Die Bauphase ist geschlossen.")
    team = game["teams"][tid]
    entry = next((e for e in team.get("sim_log") or [] if e["no"] == no), None)
    if entry is None:
        return tr("Diesen Test gibt es nicht mehr.")
    plan = copy.deepcopy(entry["plan"])
    if any(k in team["influence_used"] for k in plan["influence_new"]):   # cannot happen within a stage; be safe
        return tr("Dieser Plan passt nicht mehr zum Spielstand.")
    team["influence_tokens"] += plan["influence_bought"] - team["draft"]["influence_bought"]
    team["draft"] = plan
    return None


# short team code for another device, typed on the join page: no characters that are easily mixed up (0/O, 1/I)
CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LEN = 6   # 32^6 ≈ 1 billion codes; wrong codes count as wrong PINs (10 per minute and device)


def team_short_code(game: dict, tid: str) -> str:
    """The team's short code (created on first use, also for teams of games saved before it existed)."""
    team = game["teams"][tid]
    if not team.get("code"):
        taken = {t.get("code") for t in game["teams"].values()}
        code = None
        while code is None or code in taken:
            code = "".join(secrets.choice(CODE_CHARS) for _ in range(CODE_LEN))
        team["code"] = code
    return team["code"]


def reset_team_access(game: dict, tid: str):
    """New link and team code for a team (game master): every device of the team is logged out and has to come back
    with the new code - for when a link was passed on to people outside the team."""
    team = game["teams"][tid]
    old = team.get("code")
    team["secret"] = secrets.token_urlsafe(16)
    team["code"] = None
    while team_short_code(game, tid) == old:
        team["code"] = None


def format_short_code(code: str) -> str:
    return f"{code[:3]}-{code[3:]}"


def team_by_short_code(game: dict, text: str) -> str | None:
    """Team id for a typed code ("k7m-4rp", "K7M 4RP" …), or None."""
    code = "".join(ch for ch in str(text or "").upper() if ch.isascii() and ch.isalnum())
    if len(code) != CODE_LEN:
        return None
    found = None
    for tid, team in game["teams"].items():   # compare with every team: the time does not depend on the match
        if team.get("code") and secrets.compare_digest(code.encode(), team["code"].encode()):
            found = tid
    return found


def team_code_ok(game: dict, tid: str, code: str) -> bool:
    """Team link for another device: the code must be the team's secret."""
    team = game["teams"].get(str(tid))
    return bool(team and code) and secrets.compare_digest(str(code).encode("utf-8"), team["secret"].encode("utf-8"))


def team_snapshot(game: dict, tid: str) -> dict:
    """The game as seen by one team, with that team's plan frozen (the simulator scores the plan it simulated,
    even if the team keeps building while the solver runs)."""
    return {**game, "teams": {tid: copy.deepcopy(game["teams"][tid])}}


def thresholds_ok(cfg: dict) -> bool:
    """Every score threshold list has exactly 5 values (for 5, 4, 3, 2, 1 points)."""
    lists = [cfg.get("lole_thresholds")]
    for key in ("clean_thresholds", "cost_thresholds") + (("co2_mt_thresholds",) if cfg.get("co2_mt_thresholds") else ()):
        stages = cfg.get(key)
        if not isinstance(stages, list) or len(stages) < cfg.get("stages", 4):
            return False
        lists += stages[:cfg.get("stages", 4)]
    return all(isinstance(x, list) and len(x) == 5
               and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in x) for x in lists)


def evaluate(game: dict, tid: str, summary: dict) -> dict:
    """Cost + points for a dispatch summary of the current draft (used by simulator and resolution)."""
    cap = portfolio(game, tid)
    cost = system_cost(game, tid, cap, summary, stage_investments(game, tid))
    pts = score(game, summary, cost)
    return {"cost": {k: round(v, 2) for k, v in cost.items()}, "points": pts,
            "clean_detail": clean_points_detail(game["cfg"], game["stage"], summary)}


# ----------------------------------------------------------------------------- stage resolution
def apply_stage_result(game: dict, tid: str, summary: dict) -> dict:
    """Book the resolved stage for a team: score, capacity update, learning, backlash."""
    cfg = game["cfg"]
    team = game["teams"][tid]
    d = team["draft"]
    s = game["stage"]
    ev = evaluate(game, tid, summary)
    cap = portfolio(game, tid)
    cap_store = portfolio(game, tid, aged=False)   # teams keep un-aged values; ageing is applied per stage year
    invs = stage_investments(game, tid)
    flex = flex_built(game, tid)          # before learning changes MW per token
    cut = backlash_cut(game, tid)         # (also before learning)
    start = {"cap": dict(team["cap"]), "learn": dict(team["learn"]), "blocked": list(team["blocked"])}
    rng = _rng(game, "team", tid, s)

    # learning (team-specific)
    innov = influence_active(game, tid, "innovation")
    rate = cfg["learning_rate_per_token"] * (cfg["innovation_multiplier"] if innov else 1.0)
    learn_change = {}
    for t in NEW_TECHS:
        n = d["build"][t]
        if n > 0:
            r = max(0.0, rng.normal(rate, rate * cfg["learning_sd_factor"]))
            team["learn"][t] *= (1 - r) ** n
            learn_change[t] = round(1 - (1 - r) ** n, 4)

    # backlash (team-specific): drawn when the stage was closed (see close_stage)
    backlash = list(d["backlash"]) if "backlash" in d else draw_backlash(game, tid)

    # influence bookkeeping
    for key in d["influence_new"]:
        team["influence_used"][key] = s        # grid_eu takes effect from the next stage (see trade_cap)
        team["influence_tokens"] -= 1
        if key in ("h2_demo", "h2_grid") and team["h2_unlocked_from"] is None:
            team["h2_unlocked_from"] = s + 1
        if key == "h2_demo" and team.get("electrolysis_from") is None:
            team["electrolysis_from"] = s + 1

    penalty = 0   # since Dec 2026 protests in the last stage stop half of the plan instead of costing points
    co2 = summary["co2_mt"]
    rec = {
        "stage": s, "year": stage_years()[s], "summary": summary, "cost": ev["cost"], "points": ev["points"],
        "clean_detail": ev.get("clean_detail", {}),
        "stage_points": sum(ev["points"].values()), "penalty": penalty,
        "cap": {k: round(v, 1) for k, v in cap.items()}, "build": dict(d["build"]), "keep": dict(d["keep"]),
        "convert_mw": effective_convert(game, tid), "borrow": d["borrow"], "backlash": backlash,
        "backlash_cut_mw": {t: round(mw, 1) for t, mw in cut.items()}, "learning": learn_change,
        "influence_new": list(d["influence_new"]), "co2_mt": co2, "co2_cum_gt": co2 * 5 / 1000,
    }
    team["history"].append(rec)
    team["investments"].extend(invs)
    cap["biomass_flex"] = flex   # keep owned flex MW even if biomass was reduced this stage
    cap_store["biomass_flex"] = cap["biomass_flex"]
    team["cap"] = cap_store
    team["blocked"] = backlash
    team["stage_start"] = start   # the plan view until the next stage starts (see plan_view)
    return rec


def total_points(team: dict) -> int:
    return sum(h["stage_points"] for h in team["history"]) - team["penalty"]


# Reference: Umweltbundesamt, CO2 per kWh of electricity consumed in Germany (domestic generation emissions /
# domestic consumption, imports without emissions - same definition as co2_intensity below). 2025: estimate.
CO2_INTENSITY_TODAY = (2025, 344)


def co2_intensity(summary: dict) -> float:
    """g CO2 per kWh consumed (= kg/MWh): emissions in Germany / served demand."""
    served = summary.get("served_twh") or 0.0
    return 1000.0 * summary.get("co2_mt", 0.0) / served if served > 0 else 0.0


def co2_intensity_with_imports(summary: dict) -> float:
    """Like co2_intensity, but including the CO2 emitted abroad for the imported electricity."""
    served = summary.get("served_twh") or 0.0
    co2 = summary.get("co2_mt", 0.0) + summary.get("import_co2_mt", 0.0)
    return 1000.0 * co2 / served if served > 0 else 0.0


def cumulative_co2_gt(team: dict) -> float:
    return sum(h["co2_cum_gt"] for h in team["history"])


def stage_tokens(game: dict, team: dict, h: dict) -> dict[str, int]:
    """How a team used its build tokens in a booked stage: tokens per technology, "influence" (tokens paid for bought
    influence tokens), "borrow" (credit tokens) and "unused" (expired)."""
    cfg = game["cfg"]
    s = h["stage"]
    out = {t: int(n) for t, n in h["build"].items() if n}
    price = cfg["influence_token_price"]
    bought = sum(inv["eur"] for inv in team["investments"] if inv["tech"] == "influence" and inv["stage"] == s)
    n_bought = int(round(bought / (price * cfg["token_value_bn"] * 1e9))) if bought else 0
    out["influence"] = n_bought * price
    out["borrow"] = int(h.get("borrow", 0))
    out["unused"] = max(0, cfg["build_tokens"][s] + out["borrow"] - sum(h["build"].values()) - out["influence"])
    return out


def token_use(game: dict, team: dict) -> dict[str, int]:
    """stage_tokens added up over the whole game."""
    tot: dict[str, int] = {}
    for h in team["history"]:
        for k, v in stage_tokens(game, team, h).items():
            tot[k] = tot.get(k, 0) + v
    return tot


def leaderboard(game: dict) -> list[dict]:
    rows = []
    for t in game["teams"].values():
        pts = {"reliability": 0, "clean": 0, "cost": 0}
        for h in t["history"]:
            for k in pts:
                pts[k] += h["points"][k]
        rows.append({"id": t["id"], "name": t["name"], "total": total_points(t), **pts, "penalty": t["penalty"],
                     "co2_gt": round(cumulative_co2_gt(t), 2)})
    return sorted(rows, key=lambda r: (-r["total"], r["co2_gt"]))


# ----------------------------------------------------------------------------- phase control
def start_stage(game: dict):
    game["phase"] = "build"
    mins = game["cfg"]["timer_minutes"][game["stage"]]
    game["timer_end"] = time.time() + mins * 60 if mins and mins > 0 else None
    for tid in game["teams"]:
        game["teams"][tid]["sims_extra"] = 0      # extra simulations from the host only count for one stage
        game["teams"][tid].pop("stage_start", None)
        reset_draft(game, tid)


def close_stage(game: dict) -> dict:
    """Host closes the build phase: drafts count as submitted, shared luck is drawn."""
    game["phase"] = "resolving"
    game["timer_end"] = None
    for tid, t in game["teams"].items():
        t["submitted"] = True
        t["ready"] = False
        t["status"] = "wird berechnet"
        t["draft"]["convert_mw"] = effective_convert(game, tid)   # validate edge cases at close
        t["draft"]["borrow"] = credit_used(game, tid)             # unused credit is given back
        # protests are drawn now (before the calculation): in the last stage they stop half of what was planned
        t["draft"]["backlash"] = draw_backlash(game, tid)
        t["rev"] = t.get("rev", 0) + 1
    luck = draw_luck(game)
    game["luck"][game["stage"]] = luck
    return luck


def finish_resolution(game: dict):
    game["phase"] = "results"


def next_stage(game: dict):
    for t in game["teams"].values():
        if t["status"] == "Fehler":   # stage not booked: influence tokens bought in it were never paid
            t["influence_tokens"] -= t["draft"]["influence_bought"]
            t["draft"]["influence_bought"] = 0
    if game["stage"] >= game["cfg"]["stages"] - 1:
        game["phase"] = "finished"
        return
    game["stage"] += 1
    start_stage(game)


# ----------------------------------------------------------------------------- persistence
def save(game: dict, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f"{game['pin']}.json.tmp"
    tmp.write_text(json.dumps(game, ensure_ascii=False), encoding="utf-8")
    tmp.replace(folder / f"{game['pin']}.json")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- facts for the tips (ptz.game.tips)
def wind_solar_twh(summary: dict) -> float:
    """Electricity from wind and sun in Germany (existing and new plants, after curtailment)."""
    g = summary.get("generation_twh", {})
    return sum(g.get(k, 0.0) for k in ("onwind", "offwind", "solar_utility", "solar_rooftop"))


def wind_solar_share(summary: dict) -> float:
    """Wind and sun as % of demand - the main lever for climate and cost points."""
    d = summary.get("demand_twh") or 0.0
    return 100.0 * wind_solar_twh(summary) / d if d > 0 else 0.0


def has_surplus(summary: dict) -> bool:
    """Was there green surplus to speak of (curtailment >= 3 % of possible wind and solar)? Electrolysis needs it."""
    curt = summary.get("curtailment_twh", 0.0)
    return curt > 5 and curt >= 0.03 * (wind_solar_twh(summary) + curt)


def tip_context(game: dict, tid: str, stage: int | None = None, build: dict | None = None, real: bool = False) -> dict:
    """What a team had in a stage, for tips that fit its situation (ptz.game.tips): hydrogen cards in effect
    (grid = pipeline imports, demo = own electrolysis; h2_pending = chosen, but not in effect yet), whether it is the
    last stage, the build tokens of the stage, technologies blocked after protests; real=True (results, not the
    simulator): the weather level of the year."""
    team = game["teams"][tid]
    s = game["stage"] if stage is None else stage
    used = team.get("influence_used", {})
    now = (team.get("draft") or {}).get("influence_new", []) if s == game["stage"] else []
    cards = ("h2_grid", "h2_demo")
    # results: the next stage counts, where a card played in this stage works; simulator: what works right now
    played = {k: k in used and used[k] < s + (1 if real else 0) for k in cards}
    pending = any(k in now or k in used and used[k] <= s for k in cards) and not any(played.values())
    luck = game["luck"][s] if real else None
    last = s >= game["cfg"]["stages"] - 1
    if real:      # protests of this stage block the technology in the next one (last stage: nothing comes after it)
        rec = next((h for h in team["history"] if h["stage"] == s), {})
        blocked = [] if last else list(rec.get("backlash") or [])
    else:
        blocked = list(plan_view(game, tid).get("blocked") or [])
    return {**played, "h2_pending": pending, "last": last, "build": build or {}, "blocked": blocked, "real": real,
            "weather": weather_level(luck) if luck else None}


def h2_power_price(year: int) -> float:
    """€ per MWh of electricity from imported hydrogen in a converted turbine (fuel only)."""
    a = assumptions()["technologies"]
    return a["h2_import"]["price"][year] / a["gas_new"]["efficiency"]
