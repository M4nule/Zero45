# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""How far can a found plan be from the best one? Classic Benders decomposition of an easier problem: fractions of tokens
are allowed, and the dispatch may keep the climate goals by itself instead of running the cheapest plants. No real plan
can be cheaper than the optimum of this easier problem - as long as learning is the same as in the found plan. Learning
is frozen here, so this is a bound for plans with a similar order of building, not for every plan."""
from __future__ import annotations

from collections.abc import Callable

import highspy
import numpy as np
import scipy.sparse as sp

from optimizer.adapter import CAP, CAPS, KEPT, LP, NEW, STAGES
from optimizer.dispatch import Dispatch, load
from optimizer.plan import AT, GW, N, Problem
from ptz.engine import model

GAP = 0.002            # stop when upper and lower bound are this close
LEVEL = 0.4            # next plan: the middle of all plans up to this part of the way from the lower to the upper bound


def lower_bound(problem: Problem, z: np.ndarray, log: Callable[[str], None] = print, rounds: int = 80) -> float:
    """Lower bound for the sum of the four EUR/MWh with the learning of plan z."""
    mw = problem.mw(z)
    S = np.zeros((STAGES, len(CAPS), N))                  # capacities = S @ plan, linear because learning is frozen
    for s in range(STAGES):
        for q in range(s + 1):
            for i, k in enumerate(NEW):
                S[s, CAP[k], AT[k, q]] = mw[i, q]
            S[s, CAP["gas_new"], AT["convert", q]] = -GW
            S[s, CAP["gas_new_h2"], AT["convert", q]] = GW
        for k in KEPT:
            S[s, CAP[k], AT[k, s]] = GW
    rules = list(problem.rules)
    per_base = model.assumptions()["technologies"]["biomass_flex"]["max_per_base"]
    for s in range(STAGES):
        rules.append((-S[s, CAP["gas_new"]] / GW, -np.inf, 0.0))
        rules.append(((S[s, CAP["biomass_flex"]] - per_base * S[s, CAP["biomass"]]) / GW, -np.inf, 0.0))
    cuts = [(s, x, f, g) for s in range(STAGES) for x, f, g in problem.cuts[s][-150:]]     # valid here as well

    def solve(level: float | None):
        rows, lo, hi = map(list, zip(*rules))
        for s, x, f, g in cuts:
            row = -(g @ S[s])
            row[AT["dispatch", s]] += 1.0
            rows.append(row)
            lo.append(f - g @ x)
            hi.append(np.inf)
        c, options = problem.c, {}
        if level is not None:                             # no objective: the interior point method returns the middle
            rows.append(problem.c)
            lo.append(-np.inf)
            hi.append(level - problem.constant)
            c, options = np.zeros(N), {"solver": "ipm", "run_crossover": "off"}
        h = load(LP(sp.csr_matrix(np.array(rows)), c, problem.lb, np.minimum(problem.ub, 1e4), np.array(lo), np.array(hi),
                    {}, np.zeros(0)), **options)
        with model._quiet_stdout():
            h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            return None, None
        y = np.array(h.getSolution().col_value)
        return y, float(problem.c @ y) + problem.constant

    limits = list(zip(problem.co2_limit, problem.share_limit))
    low, high, plan = -np.inf, np.inf, z
    with Dispatch(problem.game, limits=limits) as dispatch:
        for n in range(rounds):
            xs = np.maximum(np.einsum("skn,n->sk", S, plan), 0.0)
            results = dispatch(xs)
            if results is not None:
                high = min(high, problem.cost(plan, results))
                cuts += [(s, xs[s], r.cost, r.slope) for s, r in enumerate(results)]
            best, value = solve(None)
            if best is None:
                raise RuntimeError("bound: the build plan problem has no solution")
            low = max(low, value)
            if n % 10 == 0:
                log(f"  round {n}: between {low:.2f} and {high:.2f}")
            if high - low < GAP * high:
                break
            middle, _ = solve(low + LEVEL * (high - low))
            plan = best if middle is None else middle
    log(f"  after {n + 1} rounds: between {low:.2f} and {high:.2f}")
    return low
