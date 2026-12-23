# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""uv run python -m optimizer --cards h2_demo flex          (see README.md)"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

from optimizer import adapter, report
from optimizer.adapter import CARDS, YEARS
from optimizer.dispatch import Dispatch
from optimizer.plan import Problem, Settings
from optimizer.search import RECIPES, Search

HERE = Path(__file__).resolve().parent
# Card combinations worth a comparison. Two cards are free, a third one costs build tokens. "social" and "resilience"
# have no effect without protests and disasters.
COMBINATIONS = ["h2_demo flex", "h2_grid flex", "h2_demo h2_grid", "flex grid_eu", "flex innovation", "h2_demo flex h2_grid:2040",
                "h2_demo flex grid_eu:2035", "h2_grid flex grid_eu:2035", "h2_demo flex innovation:2030"]


def parse_cards(words: list[str]) -> dict[str, int]:
    cards = {}
    for w in words:
        name, _, year = w.partition(":")
        if name not in CARDS or year and (not year.isdigit() or int(year) not in YEARS):
            raise SystemExit(f"Unknown card or year: {w}. Cards: {', '.join(CARDS)}; years: {', '.join(map(str, YEARS))}")
        cards[name] = YEARS.index(int(year)) if year else 0
    return cards


def optimize(cards: dict[str, int], a: argparse.Namespace) -> dict | None:
    name, t0 = report.card_name(cards), time.time()
    print(f"\n=== {name} ===", flush=True)
    problem = Problem(adapter.Game(cards), Settings(co2_margin=a.margin))
    checkpoint = _checkpoint(name, a.margin)
    with Dispatch(problem.game) as dispatch:
        print(f"Four stage years ready ({time.time() - t0:.0f} s)", flush=True)
        search = Search(problem, dispatch, checkpoint, log=lambda s: print(s, flush=True), agree=a.agree)
        search.continuous(a.starts, a.mixtures)
        search.integer(a.whole)
    best = search.result()
    if best is None:
        print("No plan found")
        return None
    r = report.make(problem, best, (time.time() - t0) / 60, {k: f.merit for k, f in search.done.items()})
    path = report.save(r, HERE / "results")
    print(report.markdown(r).split("## Searches")[0])
    print(f"Saved: {path}", flush=True)
    return r


def bound(cards: dict[str, int], a: argparse.Namespace):
    """Distance of the stored result to a lower bound."""
    from optimizer.bound import lower_bound
    from optimizer.plan import from_dict
    name = report.card_name(cards)
    path = HERE / "results" / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"No result for these cards yet: {path}")
    r = json.loads(path.read_text(encoding="utf-8"))
    problem = Problem(adapter.Game(cards))
    checkpoint = _checkpoint(name, a.margin)
    if checkpoint.exists():
        problem.cuts = pickle.loads(checkpoint.read_bytes())["cuts"]
    print(f"\n=== {name}: lower bound with the learning of the found plan ===", flush=True)
    low = lower_bound(problem, from_dict(r["plan"]), log=lambda s: print(s, flush=True))
    found = r["sum_eur_per_mwh"]
    print(f"Found plan {found:.2f}, no plan with this learning below {low:.2f} EUR/MWh (sum of the stages): "
          f"at most {100 * (found - low) / found:.1f} % better is possible")


def _checkpoint(name: str, margin: float) -> Path:
    return HERE / "cache" / f"{name}_{margin:g}_{adapter.cache_key()}.pickle"


def main():
    for stream in (sys.stdout, sys.stderr):        # Windows consoles: no crash on characters such as the subscript 2
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="optimizer", description="Cheapest plan that reaches all climate and gap goals")
    ap.add_argument("--cards", nargs="*", default=["h2_demo", "flex"], metavar="CARD[:YEAR]",
                    help="influence cards, played in 2030 unless a year is given (default: h2_demo flex)")
    ap.add_argument("--all-cards", action="store_true", help="compare all sensible card combinations (hours)")
    ap.add_argument("--starts", nargs="+", default=list(RECIPES), choices=list(RECIPES), help="starting points")
    ap.add_argument("--agree", type=int, default=2,
                    help="stop when this many searches found the same best value (default 2; 99 = use every start)")
    ap.add_argument("--mixtures", type=int, default=4, help="extra searches from mixtures of good results")
    ap.add_argument("--whole", type=int, default=2, help="how many whole-token versions of the best plan are improved")
    ap.add_argument("--margin", type=float, default=0.2, help="Mt CO2 below the limit")
    ap.add_argument("--check", action="store_true", help="only replay the stored results with the current game")
    ap.add_argument("--bound", action="store_true", help="distance of the stored result for --cards to a lower bound")
    a = ap.parse_args()
    if a.check:
        sys.exit(0 if report.check(HERE / "results") else 1)
    if a.bound:
        bound(parse_cards(a.cards), a)
        return
    for words in ([c.split() for c in COMBINATIONS] if a.all_cards else [a.cards]):
        optimize(parse_cards(words), a)


if __name__ == "__main__":
    main()
