# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Results as JSON (to replay) and Markdown (to read), and the check whether stored results still hold."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from optimizer import adapter, replay
from optimizer.adapter import YEARS

NAMES = {"onwind": "Onshore wind", "offwind": "Offshore wind", "solar_utility": "Ground-mounted PV",
         "solar_rooftop": "Rooftop PV", "battery": "Batteries (4 h)", "h2_package": "Electrolysis",
         "h2_storage": "Hydrogen storage", "gas_new": "New gas turbines", "biomass_flex": "Biomass flexibility"}
KEPT = {"gas": "Old gas kept (GW)", "biomass": "Biomass kept (GW)", "coal": "Coal kept (GW)"}
WEATHER = {"normal": "normal year (2008)", "hard": "difficult year (1995)", "extreme": "extreme winter (2009)"}


def card_name(cards: dict[str, int]) -> str:
    return "_".join(k if q == 0 else f"{k}-{YEARS[q]}" for k, q in sorted(cards.items())) or "no_cards"


def goals_reached(figures: list[dict]) -> bool:
    return all(f["points"]["reliability"] == 5 and f["points"]["clean"] == 5 for f in figures)


def make(problem, found, minutes: float, starts: dict[str, float]) -> dict:
    plan = problem.to_dict(found.z)
    return {"created": dt.datetime.now().isoformat(timespec="minutes"), "game": adapter.version(),
            "cards": {k: YEARS[q] for k, q in problem.game.cards.items()}, "plan": plan,
            "margins": {"co2_mt": problem.settings.co2_margin, "share": problem.settings.share_margin},
            "sum_eur_per_mwh": round(problem.cost(found.z, found.results), 2), "minutes": round(minutes),
            "searches": {k: round(v, 2) for k, v in starts.items()},
            "weather": {w: replay.key_figures(replay.play(plan, w)) for w in replay.WEATHER}}


def markdown(r: dict) -> str:
    head = "| | " + " | ".join(str(y) for y in YEARS) + " |\n|---|" + "---|" * len(YEARS) + "\n"

    def row(name, values):
        return f"| {name} | " + " | ".join(str(v) for v in values) + " |\n"
    n = r["weather"]["normal"]
    cards = ", ".join(f"{k} ({y})" for k, y in r["cards"].items()) or "none"
    out = [f"# Cheapest plan that reaches all climate and gap goals\n\nCards: {cards}. Calculated {r['created']}, "
           f"game version {r['game']['commit']} ({r['game']['game_files']}).\n\n"
           f"**{'All climate and gap goals reached' if goals_reached(n) else 'NOT all climate and gap goals reached'} "
           f"in the normal year, {replay.points(n)} of 60 points.** Good plan found by a search, not a proven optimum. "
           "Without protests, disasters, demand shock and random learning.\n\n## Plan (tokens)\n\n", head]
    for k, name in NAMES.items():
        v = [int(d["tokens"].get(k, 0)) for d in r["plan"]]
        if any(v):
            out.append(row(name, [x or "–" for x in v]))
    if any(d["credit"] for d in r["plan"]):
        out.append(row("of these on credit", [int(d["credit"]) or "–" for d in r["plan"]]))
    for k, name in KEPT.items():
        if any(d["keep_gw"][k] for d in r["plan"]):
            out.append(row(name, [round(d["keep_gw"][k], 1) for d in r["plan"]]))
    if any(d["convert_gw"] for d in r["plan"]):
        out.append(row("Converted to hydrogen (GW)", [round(d["convert_gw"], 1) or "–" for d in r["plan"]]))
    out.append("\n## Results in the game\n")
    for w, name in WEATHER.items():
        f = r["weather"][w]
        out += [f"\n**{name[0].upper() + name[1:]}: {replay.points(f)} points**\n\n", head,
                row("Points gaps / climate / cost", [f"{x['points']['reliability']} / {x['points']['clean']} / "
                                                     f"{x['points']['cost']}" for x in f]),
                row("CO₂ (Mt)", [x["co2_mt"] for x in f]), row("CO₂-free share (%)", [x["clean_share"] for x in f]),
                row("Gap hours", [x["gap_hours"] for x in f]), row("€/MWh", [x["eur_per_mwh"] for x in f])]
    out.append("\n## Searches (sum of the four €/MWh, continuous tokens)\n\n| Start | €/MWh |\n|---|---|\n")
    out += [f"| {k} | {v} |\n" for k, v in sorted(r["searches"].items(), key=lambda x: x[1])]
    return "".join(out)


def save(r: dict, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    name = card_name({k: YEARS.index(y) for k, y in r["cards"].items()})
    (folder / f"{name}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    (folder / f"{name}.md").write_text(markdown(r), encoding="utf-8")
    overview(folder)
    return folder / f"{name}.md"


def load_all(folder: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def overview(folder: Path):
    """One table over all card combinations, cheapest first."""
    rows = []
    for r in load_all(folder):
        w = r["weather"]
        cost = sum(f["eur_per_mwh"] for f in w["normal"]) / len(YEARS)
        rows.append((not goals_reached(w["normal"]), cost, ", ".join(f"{k} ({y})" for k, y in r["cards"].items()) or "none",
                     w, r["game"]["game_files"]))
    text = ("# All card combinations\n\nAverage €/MWh of the four stages in the normal year; points of 60 in the three "
            "weather years.\n\n| Cards | All goals | €/MWh | 2008 | 1995 | 2009 | CO₂ 2045 (Mt) |\n|---|---|---|---|---|---|---|\n")
    for missed, cost, cards, w, _ in sorted(rows, key=lambda x: x[:2]):
        text += (f"| {cards} | {'no' if missed else 'yes'} | {cost:.1f} | {replay.points(w['normal'])} | "
                 f"{replay.points(w['hard'])} | {replay.points(w['extreme'])} | {w['normal'][-1]['co2_mt']} |\n")
    (folder / "overview.md").write_text(text, encoding="utf-8")


def check(folder: Path, log=print) -> bool:
    """Replay every stored plan with the current game: do the results still hold?"""
    now, fine = adapter.version()["game_files"], True
    for r in load_all(folder):
        name = card_name({k: YEARS.index(y) for k, y in r["cards"].items()})
        try:
            new = replay.key_figures(replay.play(r["plan"], "normal"))
        except replay.Refused as e:
            log(f"{name}: the game refuses the plan now ({e})")
            fine = False
            continue
        old = r["weather"]["normal"]
        same = all(abs(a["co2_mt"] - b["co2_mt"]) < 0.05 and abs(a["eur_per_mwh"] - b["eur_per_mwh"]) < 0.05
                   and a["points"] == b["points"] for a, b in zip(old, new))
        fine &= same
        log(f"{name}: " + ("unchanged" if same else f"CHANGED, points {replay.points(old)} -> {replay.points(new)}")
            + ("" if r["game"]["game_files"] == now else " (game files changed since: the optimum may be another one)"))
    return fine
