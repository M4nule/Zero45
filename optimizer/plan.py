# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""The build plan of all four stages as a small linear problem: rules, costs, capacities including learning.

A plan is one vector: for every stage the tokens per technology, conversion to hydrogen (GW), old plants kept (GW) and
credit tokens, plus the dispatch cost expected for the stage."""
from __future__ import annotations

from dataclasses import dataclass, field

import highspy
import numpy as np
import scipy.sparse as sp

from optimizer import adapter
from optimizer.adapter import CAP, CAPS, KEPT, LP, NEW, STAGES, YEARS
from optimizer.dispatch import SCALE, Result, load
from ptz.engine import model
from ptz.game import core

GW = 1e3
NAMES = [*NEW, "convert", *KEPT, "credit", "dispatch"]
AT = {(k, s): s * len(NAMES) + i for s in range(STAGES) for i, k in enumerate(NAMES)}
N = len(AT)
CONVERT_PER_TOKEN = 100.0     # GW: with this much conversion per token of electrolysis or storage "one token is enough"
MAX_CUTS = 120                # cuts per stage in the small problem (all stay valid, the least useful are left out)


@dataclass
class Settings:
    co2_margin: float = 0.2       # Mt below the limit
    share_margin: float = 0.1     # percentage points above the limit
    # price of a missed goal in EUR/MWh (sum of the stages), high enough that missing it never pays off
    per_mt: float = 3.0
    per_point: float = 3.0
    per_gap_hour: float = 1.0


@dataclass
class Problem:
    game: adapter.Game
    settings: Settings = field(default_factory=Settings)

    def __post_init__(self):
        cfg, a = self.game.cfg, model.assumptions()
        tech = a["technologies"]
        self.co2_limit = [cfg["co2_mt_thresholds"][s][0] for s in range(STAGES)]
        self.share_limit = [cfg["clean_thresholds"][s][0] for s in range(STAGES)]
        self.gap_limit = cfg["lole_thresholds"][0]
        self.first_mw = np.array([[adapter.mw_per_token(k, s, cfg) for s in range(STAGES)] for k in NEW])
        # learning: factor on the costs of later stages per token built in a stage
        cards = self.game.cards
        faster = [cards.get("innovation", STAGES) <= s for s in range(STAGES)]
        rate = [cfg["learning_rate_per_token"] * (cfg["innovation_multiplier"] if f else 1.0) for f in faster]
        self.log_learn = np.array([-np.log(1.0 - r) for r in rate])
        # influence cards beyond the free ones are bought with build tokens in the stage in which they are played
        self.bought = [0] * STAGES
        for s in range(STAGES):
            used = sum(q <= s for q in cards.values())
            self.bought[s] = max(0, used - cfg["influence_tokens_start"] - sum(self.bought))
        self.budget = [cfg["build_tokens"][s] - self.bought[s] * cfg["influence_token_price"] for s in range(STAGES)]
        self._costs(cfg, tech)
        self._bounds(cfg)
        self._rules()
        self.cuts: list[list[tuple[np.ndarray, float, np.ndarray]]] = [[] for _ in range(STAGES)]

    def _costs(self, cfg: dict, tech: dict):
        """Objective: sum of the four EUR/MWh = bn EUR per year of each stage / TWh of its demand."""
        token = cfg["token_value_bn"]
        self.per_mwh = [1e3 / adapter.demand_twh(s) for s in range(STAGES)]
        c, self.constant = np.zeros(N), 0.0
        yearly = {k: token * (core.annuity(tech[k]["lifetime"]) + tech[k]["fom"] / 100) for k in NEW}
        convert = tech["gas_new"]["conversion_invest"] * core.annuity(tech["gas_new"]["lifetime"]) / 1e3     # per GW
        card = cfg["influence_token_price"] * token * core.annuity(cfg["influence_lifetime"])
        for s in range(STAGES):
            w = self.per_mwh[s]
            for q in range(s + 1):
                for k in NEW:
                    c[AT[k, q]] += w * yearly[k]
                c[AT["convert", q]] += w * convert
                self.constant += w * card * self.bought[q]
            base = self.game.yearly_cost(s)
            self.constant += w * base
            for k in KEPT:
                c[AT[k, s]] = w * (self.game.yearly_cost(s, {k: GW}) - base)
            c[AT["credit", s]] = w * token * cfg["borrow_premium"] / 5
            c[AT["dispatch", s]] = w
        self.c = c

    def _bounds(self, cfg: dict):
        self.lb, self.ub = np.zeros(N), np.full(N, np.inf)
        for s in range(STAGES):
            usable = self.game.usable(s)
            for k in NEW:
                self.ub[AT[k, s]] = self.budget[s] + cfg["max_borrow_tokens"] if k in usable else 0.0
            self.ub[AT["convert", s]] = 200.0 if "gas_new_h2" in usable else 0.0
            for k in KEPT:
                self.ub[AT[k, s]] = adapter.START[k] / GW
            self.ub[AT["coal", s]] = min(self.ub[AT["coal", s]], adapter.coal_max(s) / GW)
            self.ub[AT["credit", s]] = cfg["max_borrow_tokens"]
            self.lb[AT["dispatch", s]], self.ub[AT["dispatch", s]] = -200.0, 1e5

    def _rules(self):
        """Rules that are the same for every plan: budget, closing is final, conversion needs hydrogen."""
        self.rules = []
        for s in range(STAGES):
            self._rule({**{(k, s): 1.0 for k in NEW}, ("credit", s): -1.0}, self.budget[s])
            if s:
                for k in KEPT:
                    self._rule({(k, s): 1.0, (k, s - 1): -1.0}, 0.0)
            if self.game.stages[s].hydrogen and self.game.stages[s].h2_import <= 0:
                for k in ("h2_package", "h2_storage"):
                    self._rule({("convert", s): 1.0, **{(k, q): -CONVERT_PER_TOKEN for q in range(s + 1)}}, 0.0)

    def _rule(self, terms: dict, limit: float):
        row = np.zeros(N)
        for key, v in terms.items():
            row[AT[key]] = v
        self.rules.append((row, -np.inf, limit))

    # ------------------------------------------------------------------------- capacities
    def tokens(self, z: np.ndarray) -> np.ndarray:
        return np.array([[z[AT[k, s]] for s in range(STAGES)] for k in NEW])

    def mw(self, z: np.ndarray) -> np.ndarray:
        """MW per token of each technology and stage: tokens of earlier stages made the technology cheaper."""
        weighted = self.tokens(z) * self.log_learn
        earlier = np.cumsum(weighted, axis=1) - weighted
        return self.first_mw * np.exp(earlier)

    def capacities(self, z: np.ndarray) -> np.ndarray:
        """MW per stage (rows) and capacity (columns, order CAPS)."""
        built = np.cumsum(self.tokens(z) * self.mw(z), axis=1)
        xs = np.zeros((STAGES, len(CAPS)))
        for i, k in enumerate(NEW):
            xs[:, CAP[k]] = built[i]
        converted = GW * np.cumsum([z[AT["convert", s]] for s in range(STAGES)])
        xs[:, CAP["gas_new"]] -= converted
        xs[:, CAP["gas_new_h2"]] = converted
        for k in KEPT:
            xs[:, CAP[k]] = [GW * z[AT[k, s]] for s in range(STAGES)]
        return xs

    def jacobian(self, z: np.ndarray) -> np.ndarray:
        """d capacities / d plan (stages x CAPS x N). A token also counts through cheaper tokens in later stages."""
        J = np.zeros((STAGES, len(CAPS), N))
        n, mw = self.tokens(z), self.mw(z)
        for s in range(STAGES):
            for q in range(s + 1):
                for i, k in enumerate(NEW):
                    J[s, CAP[k], AT[k, q]] += mw[i, q]
                    for p in range(q):
                        J[s, CAP[k], AT[k, p]] += n[i, q] * mw[i, q] * self.log_learn[p]
                J[s, CAP["gas_new"], AT["convert", q]] -= GW
                J[s, CAP["gas_new_h2"], AT["convert", q]] += GW
            for k in KEPT:
                J[s, CAP[k], AT[k, s]] = GW
        return J

    # ------------------------------------------------------------------------- value of a plan
    def cost(self, z: np.ndarray, results: list[Result]) -> float:
        """Sum of the four EUR/MWh, including unserved energy at the value of lost load."""
        y = z.copy()
        for s, r in enumerate(results):
            y[AT["dispatch", s]] = r.cost
        return float(self.c @ y) + self.constant

    def missed(self, results: list[Result]) -> float:
        """Price of all missed goals (0 = all reached, including the margins)."""
        t, out = self.settings, 0.0
        for s, r in enumerate(results):
            out += (t.per_mt * max(0.0, r.co2 - self.co2_limit[s] + t.co2_margin)
                    + t.per_point * max(0.0, self.share_limit[s] + t.share_margin - r.share)
                    + t.per_gap_hour * max(0, r.gap_hours - self.gap_limit))
        return out

    def reached(self, results: list[Result]) -> bool:
        """Are all goals of the game reached (without the safety margins)?"""
        return all(r.co2 <= self.co2_limit[s] and r.share >= self.share_limit[s] and r.gap_hours <= self.gap_limit
                   for s, r in enumerate(results))

    def merit(self, z: np.ndarray, results: list[Result]) -> float:
        return self.cost(z, results) + self.missed(results)

    def add_cuts(self, xs: np.ndarray, results: list[Result]):
        """Benders cuts: the dispatch cost never lies below its tangent, for no plan."""
        for s, r in enumerate(results):
            self.cuts[s].append((np.array(xs[s]), r.cost, r.slope))

    def _useful_cuts(self, s: int, x: np.ndarray) -> list:
        cuts = self.cuts[s]
        if len(cuts) <= MAX_CUTS:
            return cuts
        value = [f + g @ (x - x0) for x0, f, g in cuts[:-20]]
        best = np.argsort(value)[-(MAX_CUTS - 20):]
        return [cuts[i] for i in best] + cuts[-20:]

    # ------------------------------------------------------------------------- the small problem
    def propose(self, z: np.ndarray, results: list[Result], step: float,
                tokens: np.ndarray | None = None, credit: np.ndarray | None = None) -> tuple[np.ndarray, float] | None:
        """The best plan near z according to cuts (cost) and slopes (CO2, share), and its expected merit.

        step: largest change per capacity in units of dispatch.SCALE. tokens/credit: fix them to these values (then
        only conversion and the kept plants are chosen, and `step` counts from the plan with the new tokens)."""
        t = self.settings
        lb, ub, at = self.lb.copy(), self.ub.copy(), z.copy()
        if tokens is not None:
            for s in range(STAGES):
                for i, k in enumerate(NEW):
                    at[AT[k, s]] = lb[AT[k, s]] = ub[AT[k, s]] = tokens[i, s]
                at[AT["credit", s]] = lb[AT["credit", s]] = ub[AT["credit", s]] = credit[s]
        here = self.capacities(z)                  # where the slopes were measured
        centre = self.capacities(at)
        J = self.jacobian(at)
        offset = centre - J @ at
        slack = 2 * STAGES
        rows, lo, hi = [], [], []

        def add(row, low, high, extra=None):
            e = np.zeros(slack)
            if extra is not None:
                e[extra] = -1.0
            rows.append(np.r_[row, e])
            lo.append(low)
            hi.append(high)

        for row, low, high in self.rules:
            add(row, low, high)
        for s in range(STAGES):
            r, Js, o = results[s], J[s], offset[s]
            add(-Js[CAP["gas_new"]] / GW, -np.inf, o[CAP["gas_new"]] / GW)
            per_base = model.assumptions()["technologies"]["biomass_flex"]["max_per_base"]
            add((Js[CAP["biomass_flex"]] - per_base * Js[CAP["biomass"]]) / GW, -np.inf,
                (per_base * o[CAP["biomass"]] - o[CAP["biomass_flex"]]) / GW)
            add(r.co2_slope @ Js, -np.inf, self.co2_limit[s] - t.co2_margin - r.co2 - r.co2_slope @ (o - here[s]), s)
            add(-r.share_slope @ Js, -np.inf, r.share - self.share_limit[s] - t.share_margin
                + r.share_slope @ (o - here[s]), STAGES + s)
            for i in range(len(CAPS)):
                if tokens is None or CAPS[i] in KEPT or CAPS[i] == "gas_new_h2":
                    mid = (centre[s, i] - o[i]) / SCALE[i]
                    add(Js[i] / SCALE[i], mid - step, mid + step)
            for x0, f, g in self._useful_cuts(s, centre[s]):
                row = -(g @ Js)
                row[AT["dispatch", s]] += 1.0
                add(row, f + g @ (o - x0), np.inf)
        c = np.r_[self.c, np.full(STAGES, t.per_mt), np.full(STAGES, t.per_point)]
        h = load(LP(sp.csr_matrix(np.array(rows)), c, np.r_[lb, np.zeros(slack)], np.r_[ub, np.full(slack, np.inf)],
                    np.array(lo), np.array(hi), {}, np.zeros(0)))
        with model._quiet_stdout():        # HiGHS prints its banner to the console
            h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            return None
        y = np.array(h.getSolution().col_value)
        return np.clip(y[:N], lb, ub), float(c @ y) + self.constant

    # ------------------------------------------------------------------------- readable form
    def to_dict(self, z: np.ndarray) -> list[dict]:
        out = []
        for s in range(STAGES):
            v = {k: round(float(z[AT[k, s]]), 3) for k in NAMES if k != "dispatch"}
            out.append({"year": YEARS[s], "tokens": {k: v[k] for k in NEW if v[k] > 0}, "credit": v["credit"],
                        "keep_gw": {k: v[k] for k in KEPT}, "convert_gw": v["convert"],
                        "cards": [k for k, q in self.game.cards.items() if q == s]})
        return out


def from_dict(stages: list[dict]) -> np.ndarray:
    z = np.zeros(N)
    for s, d in enumerate(stages):
        for k, v in {**d["tokens"], **d["keep_gw"], "convert": d["convert_gw"], "credit": d["credit"]}.items():
            z[AT[k, s]] = v
    return z
