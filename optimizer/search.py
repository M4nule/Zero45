# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""The search: improve a plan in small, checked steps (sequential linear programming with a trust region), from several
starting points, then the same with whole tokens. See README.md for the method."""
from __future__ import annotations

import pickle
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from optimizer.adapter import KEPT, NEW, STAGES
from optimizer.dispatch import SCALE, Dispatch, Result
from optimizer.plan import AT, N, Problem

# Starting points: rough recipes (share of the budget per technology, the same in every stage), deliberately different.
# Hydrogen shares count only where the cards allow them. The most different ones come first.
RECIPES = {
    "onshore": {"onwind": .75, "battery": .10, "gas_new": .15},
    "solar": {"onwind": .35, "solar_utility": .40, "battery": .20, "gas_new": .05},
    "offshore": {"offwind": .40, "onwind": .20, "solar_utility": .25, "battery": .10, "gas_new": .05},
    "balanced": {"onwind": .45, "offwind": .05, "solar_utility": .20, "battery": .15, "gas_new": .15},
    "hydrogen": {"onwind": .50, "solar_utility": .15, "battery": .05, "gas_new": .10, "h2_package": .12, "h2_storage": .08},
    "mixed": {"onwind": .40, "offwind": .15, "solar_utility": .15, "solar_rooftop": .05, "battery": .15, "gas_new": .10},
}
MIN_STEP, MAX_STEP = 0.02, 2.0
SOFT = (1 / 6, 1.0)          # price of missed goals in the two parts of a search, relative to Settings
FIRM = 10.0                  # the same with whole tokens
SMALL_GAIN = 0.03          # EUR/MWh (sum of the stages): three smaller gains in a row end a search
PAIRS = 25                   # this many of the best single exchanges are combined to double exchanges
NEAR = 0.5                 # EUR/MWh: exchanges that are this much worse at first still get their sliders tuned
SAME = 0.15                # EUR/MWh (sum of the stages): two searches count as the same result


@dataclass
class Found:
    """A plan with its calculated stage years (including slopes)."""
    z: np.ndarray
    results: list[Result]
    merit: float
    start: str = ""


class Search:
    def __init__(self, problem: Problem, dispatch: Dispatch, checkpoint: Path | None = None,
                 log: Callable[[str], None] = print, agree: int = 2):
        """agree: end when this many searches (of at least three) ended with the same best value."""
        self.agree = agree
        self.p, self.dispatch, self.checkpoint, self.log = problem, dispatch, checkpoint, log
        self.done: dict[str, Found] = {}           # finished searches with continuous tokens
        self.whole: dict[str, Found] = {}          # finished searches with whole tokens
        self.t0 = time.time()
        if checkpoint and checkpoint.exists():
            saved = pickle.loads(checkpoint.read_bytes())      # written by this program into its own cache folder
            self.done, self.whole, self.p.cuts = saved["done"], saved["whole"], saved["cuts"]
            self.log(f"continuing: {len(self.done)} searches and {len(self.whole)} plans with whole tokens are done")

    def save(self):
        if self.checkpoint:
            self.checkpoint.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.checkpoint.with_suffix(".tmp")
            tmp.write_bytes(pickle.dumps({"done": self.done, "whole": self.whole, "cuts": self.p.cuts}))
            tmp.replace(self.checkpoint)

    def evaluate(self, z: np.ndarray, slopes: bool = False) -> Found | None:
        """Calculate a plan with the game's dispatch. Its cuts are kept whether the plan is good or not."""
        xs = np.maximum(self.p.capacities(z), 0.0)
        results = self.dispatch(xs, slopes)
        if results is None:
            return None
        self.p.add_cuts(xs, results)
        return Found(z, results, self.p.merit(z, results))

    # ------------------------------------------------------------------------- starting points
    def recipe(self, shares: dict[str, float]) -> np.ndarray:
        z = np.zeros(N)
        for s in range(STAGES):
            usable = {k: v for k, v in shares.items() if k in self.p.game.usable(s)}
            for k, v in usable.items():
                z[AT[k, s]] = self.p.budget[s] * v / sum(usable.values())
            left = 1.0 - 0.9 * s / (STAGES - 1)            # close the old gas plants step by step
            for k in KEPT:
                z[AT[k, s]] = self.p.ub[AT[k, s]] * (left if k == "gas" else 0.0 if k == "coal" else 1.0)
        last = self.p.game.stages[-1]
        supply = last.h2_import > 0 or shares.get("h2_package", 0.0) > 0 and last.electrolysis
        if last.hydrogen and supply:                       # convert the new turbines at the end
            z[AT["convert", STAGES - 1]] = 0.9 * self.p.capacities(z)[-1, NEW.index("gas_new")] / 1e3
        return z

    # ------------------------------------------------------------------------- continuous search
    def descend(self, start: Found, tokens: np.ndarray | None = None, credit: np.ndarray | None = None,
                rounds: int = 60, step: float = 1.0) -> Found:
        """Improve a plan until even small steps bring nothing. With tokens: only conversion and kept plants."""
        now, small, retries = start, 0, 0
        for _ in range(3 * rounds):
            proposal = self.p.propose(now.z, now.results, step, tokens, credit)
            if proposal is None:                           # no plan within this step: allow larger ones
                step *= 1.7
                if step > 5 * MAX_STEP:
                    break
                continue
            new = self.evaluate(proposal[0])
            if new is not None and new.merit < now.merit - 1e-3:
                small = small + 1 if now.merit - new.merit < SMALL_GAIN else 0
                new = self.evaluate(new.z, slopes=True) or new
                if new.results[0].co2_slope is None:
                    break
                new.start, now = start.start, new
                step = min(1.6 * step, MAX_STEP)
            elif new is not None and retries < 2 and self._correct_slopes(now, new):
                retries += 1                               # the forecast was wrong, not the direction: same step again
                continue
            else:
                step /= 2.5
            retries = 0
            if step < MIN_STEP or small >= 3:
                break
        return now

    def with_soft_goals(self, start: Found) -> Found:
        """First with a low price for missed goals, so that the search can cross plans that miss them on its way to a
        better region, then with the full price. With the full price from the start it gets stuck at the limits."""
        found = start
        for part in SOFT:
            with self._goal_price(part):
                found.merit = self.p.merit(found.z, found.results)
                found = self.descend(found)
        found.merit = self.p.merit(found.z, found.results)
        return found

    @contextmanager
    def _goal_price(self, factor: float):
        """Temporarily another price for missed goals."""
        t = self.p.settings
        before = t.per_mt, t.per_point, t.per_gap_hour
        t.per_mt, t.per_point = before[0] * factor, before[1] * factor
        t.per_gap_hour = before[2] * max(1.0, factor)
        try:
            yield
        finally:
            t.per_mt, t.per_point, t.per_gap_hour = before

    def _correct_slopes(self, now: Found, tried: Found) -> bool:
        """Learn from a rejected step (Broyden update): change the slopes of CO2 and share as little as possible so that
        they explain what really happened. Needed at kinks, where the reaction differs between up and down - and the
        best plans lie at kinks. Returns False if the forecast was right anyway."""
        dx = (self.p.capacities(tried.z) - self.p.capacities(now.z)) / SCALE
        wrong = False
        for s, (r, t) in enumerate(zip(now.results, tried.results)):
            length = float(dx[s] @ dx[s])
            if length < 1e-12:
                continue
            for value, slope, enough in (("co2", "co2_slope", 0.02), ("share", "share_slope", 0.02)):
                error = getattr(t, value) - getattr(r, value) - float(getattr(r, slope) * SCALE @ dx[s])
                setattr(r, slope, getattr(r, slope) + error / length * dx[s] / SCALE)
                wrong |= abs(error) > enough
        return wrong

    def _describe(self, f: Found) -> str:
        return (f"{self.p.cost(f.z, f.results):7.2f} EUR/MWh (sum of the stages), missed goals {self.p.missed(f.results):.2f}, "
                f"CO2 {' / '.join(f'{r.co2:.1f}' for r in f.results)} Mt, gaps {' / '.join(str(r.gap_hours) for r in f.results)} h")

    def _run(self, name: str, z: np.ndarray):
        if name in self.done:
            return
        start = self.evaluate(z, slopes=True)
        if start is None:
            self.log(f"  {name}: start not solvable")
            return
        start.start = name
        found = self.done[name] = self.with_soft_goals(start)
        self.save()
        self.log(f"  {name:28s} {self._describe(found)}   [{(time.time() - self.t0) / 60:.0f} min]")

    def ranking(self) -> list[Found]:
        return sorted(self.done.values(), key=lambda f: f.merit)

    def agreed(self) -> bool:
        """Three searches done, and the best two or more of them ended with the same value."""
        r = self.ranking()
        return len(r) >= max(3, self.agree) and r[self.agree - 1].merit - r[0].merit < SAME

    def continuous(self, starts: list[str], mixtures: int = 4):
        """Search from the recipes, then from mixtures of good results (a way out of poor local optima). Ends early when
        the best plan was found from several starting points: then more searches bring nothing new."""
        self.log("Search with continuous tokens")
        for name in starts:
            if self.agreed():
                break
            self._run(name, self.recipe(RECIPES[name]))
        for _ in range(mixtures):
            r = self.ranking()
            if len(r) < 2 or self.agreed():
                return
            pairs = [(a, b) for b in range(1, len(r)) for a in range(b)]
            pick = next(((r[a], r[b]) for a, b in pairs if f"{r[a].start}+{r[b].start}" not in self.done
                         and len(f"{r[a].start}+{r[b].start}") < 90), None)
            if pick:
                a, b = pick
                self._run(f"{a.start}+{b.start}", 0.7 * a.z + 0.3 * b.z)

    # ------------------------------------------------------------------------- whole tokens
    def round(self, z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Whole tokens close to a continuous plan: totals up to each stage are kept as well as possible."""
        t = self.p.tokens(z)
        whole, credit = np.zeros_like(t), np.array([round(float(z[AT["credit", s]])) for s in range(STAGES)], dtype=float)
        for s in range(STAGES):
            usable = np.array([self.p.ub[AT[k, s]] > 0 for k in NEW])
            total = int(round(min(max(t[:, s].sum(), self.p.budget[s]), self.p.budget[s] + credit[s])))
            wish = np.maximum(np.cumsum(t, axis=1)[:, s] - whole.sum(axis=1), 0.0) * usable
            wish *= total / max(wish.sum(), 1e-9)
            low = np.floor(wish)
            for i in np.argsort(low - wish)[:total - int(low.sum())]:
                low[i] += 1
            whole[:, s] = low
        return whole, credit

    def _moves(self, tokens: np.ndarray, credit: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
        """All plans that differ by one step: exchange a token, use or save one, or swap two between stages."""
        out = {}

        def add(changes: list[tuple[int, int, int]]):
            t = tokens.copy()
            for i, s, d in changes:
                t[i, s] += d
            if (t < 0).any():
                return
            c = np.maximum(0.0, t.sum(axis=0) - self.p.budget)
            if (c <= self.p.ub[AT["credit", 0]]).all():
                out[t.tobytes()] = (t, c)
        can = [[i for i, k in enumerate(NEW) if self.p.ub[AT[k, s]] > 0] for s in range(STAGES)]
        has = [[i for i in can[s] if tokens[i, s] > 0] for s in range(STAGES)]
        for s in range(STAGES):
            for a in has[s]:
                add([(a, s, -1)])
            for b in can[s]:
                add([(b, s, 1)])
                for a in has[s]:
                    if a != b:
                        add([(a, s, -1), (b, s, 1)])
            for later in range(s + 1, STAGES):
                for a in has[s]:
                    for b in has[later]:
                        if a != b and b in can[s] and a in can[later]:
                            add([(a, s, -1), (b, s, 1), (b, later, -1), (a, later, 1)])
        return list(out.values())

    def _sliders(self, z: np.ndarray) -> np.ndarray:
        """Kept plants and conversion in steps of 0.1 GW, as on the sliders of the game."""
        z = z.copy()
        for s in range(STAGES):
            for k in KEPT:
                top = self.p.ub[AT[k, s]]
                v = z[AT[k, s]]
                z[AT[k, s]] = top if v > top - 0.05 else round(v, 1)
            z[AT["convert", s]] = round(z[AT["convert", s]], 1) if z[AT["convert", s]] >= 0.05 else 0.0
        over = -self.p.capacities(z)[:, NEW.index("gas_new")] / 1e3          # never convert more than there is
        for s in range(STAGES):
            if over[s] > 0:
                q = max(q for q in range(s + 1) if z[AT["convert", q]] > 0)
                z[AT["convert", q]] = max(0.0, z[AT["convert", q]] - over[s] - 1e-6)
                over = -self.p.capacities(z)[:, NEW.index("gas_new")] / 1e3
        return z

    def _pairs(self, tokens: np.ndarray, moves: list) -> list[tuple[np.ndarray, np.ndarray]]:
        """Two promising moves at the same time."""
        out = {}
        for i, (_, a, _, _) in enumerate(moves):
            for _, b, _, _ in moves[:i]:
                t = a + b - tokens
                c = np.maximum(0.0, t.sum(axis=0) - self.p.budget)
                if (t >= 0).all() and (c <= self.p.ub[AT["credit", 0]]).all():
                    out[t.tobytes()] = (t, c)
        return list(out.values())

    def _rank(self, now: Found, moves: list) -> list[tuple[float, np.ndarray, np.ndarray, np.ndarray]]:
        """Moves with their expected merit from cuts and slopes (no dispatch needed), best first."""
        ranked = []
        for t, c in moves:
            expected = self.p.propose(now.z, now.results, 1.0, t, c)
            if expected:
                ranked.append((expected[1], t, c, expected[0]))
        return sorted(ranked, key=lambda m: m[0])

    def _first_better(self, now: Found, ranked: list, seen: set, tries: int) -> tuple | None:
        """Calculate the most promising moves; the first one that is really better."""
        for expected, t, c, z in ranked:
            if t.tobytes() in seen:
                continue
            if tries <= 0 or expected > now.merit + 2 * NEAR:
                return None
            tries -= 1
            seen.add(t.tobytes())
            trial = self.evaluate(z)
            if trial is None or trial.merit > now.merit + NEAR:
                continue                                       # not close enough to tune its sliders
            trial = self.evaluate(z, slopes=True)
            if trial is not None:
                trial = self.descend(trial, t, c, rounds=8, step=0.5)
                if trial.merit < now.merit - 0.01:
                    return trial, t, c
        return None

    def _with_tokens(self, near: Found, tokens: np.ndarray, credit: np.ndarray, step: float) -> Found | None:
        """Calculate the plan with these tokens and suitable sliders."""
        proposal = self.p.propose(near.z, near.results, step, tokens, credit)
        return self.evaluate(proposal[0], slopes=True) if proposal else None

    def integer(self, best: int = 2, tries: int = 25):
        """Whole tokens: round the best plans, then exchange single tokens until no exchange helps. Missed goals are so
        expensive here that a plan never stays slightly beyond a limit because that would be cheaper."""
        self.log("Whole tokens")
        with self._goal_price(FIRM):
            self._integer(best, tries)

    def _integer(self, best: int, tries: int):
        if len(self.whole) >= best:                            # finished in an earlier run
            return
        for name, now, tokens, credit in self._roundings(best):
            if name in self.whole:
                continue
            self.log(f"  {name:28s} {self._describe(now)}   rounded")
            seen = {tokens.tobytes()}
            while True:
                single = self._rank(now, self._moves(tokens, credit))
                better = self._first_better(now, single, seen, tries)
                if better is None:                             # then two exchanges at once
                    better = self._first_better(now, self._rank(now, self._pairs(tokens, single[:PAIRS])), seen, tries)
                if better is None:
                    break
                now, tokens, credit = better
                self.log(f"  {name:28s} {self._describe(now)}   [{(time.time() - self.t0) / 60:.0f} min]")
            tuned = self.evaluate(self._sliders(now.z), slopes=True)
            if tuned is not None:
                self.whole[name] = tuned
                self.save()

    def _roundings(self, best: int) -> list[tuple[str, Found, np.ndarray, np.ndarray]]:
        """The best whole-token versions of the best continuous plan. One token is a lot (15 GW of gas turbines), so
        besides the normal rounding every technology is also tried with its total rounded down and up."""
        found = self.ranking()[0]
        found = Found(found.z, found.results, self.p.merit(found.z, found.results))
        versions = {"normal rounding": found.z}
        totals = self.p.tokens(found.z).sum(axis=1)
        for i, k in enumerate(NEW):
            for way, total in (("down", np.floor(totals[i])), ("up", np.ceil(totals[i]))):
                if totals[i] > 0.05 and abs(total - totals[i]) > 0.05:
                    z = found.z.copy()
                    for s in range(STAGES):
                        z[AT[k, s]] *= total / totals[i]
                    versions[f"{k} {way}"] = z
        out, seen = [], set()
        for name, z in versions.items():
            tokens, credit = self.round(z)
            if tokens.tobytes() in seen:
                continue
            seen.add(tokens.tobytes())
            now = self._with_tokens(found, tokens, credit, 3.0)
            if now is not None:
                out.append((name, self.descend(now, tokens, credit, rounds=4), tokens, credit))
        out.sort(key=lambda v: v[1].merit)
        # one token of gas turbines emits 2-3 Mt: with another number of them the search ends somewhere else, and single
        # exchanges do not lead there. So first the best version for each number, then the others.
        turbines, first, rest = set(), [], []
        for v in out:
            n = int(v[2][NEW.index("gas_new")].sum())
            (rest if n in turbines else first).append(v)
            turbines.add(n)
        return (first + rest)[:best]

    def result(self) -> Found | None:
        """The cheapest plan with whole tokens that reaches the goals (or, without one, the plan closest to them)."""
        good = [f for f in self.whole.values() if self.p.reached(f.results)]
        if good:
            return min(good, key=lambda f: self.p.cost(f.z, f.results))
        return min(self.whole.values(), key=lambda f: f.merit) if self.whole else None
