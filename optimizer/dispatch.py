# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""One stage year as a fast function of its capacities, and four processes that solve the four years in parallel.

The capacities only move the limits of the game's linear program, exactly linearly. So the program is built once, the
effect of every capacity is measured once, and afterwards only the limits are changed. The solver keeps its last
solution: a changed plan takes about a second instead of ten."""
from __future__ import annotations

import multiprocessing as mp
import time
import traceback
from dataclasses import dataclass, field

import highspy
import numpy as np
import psutil
import scipy.sparse as sp

from optimizer import adapter
from optimizer.adapter import CAP, CAPS, LP, STAGES, YEARS
from ptz.engine import model

# typical size of a change, used as step for slopes (one tenth) and as unit of the step limit in the search
SCALE = np.array([{"onwind": 10e3, "offwind": 5e3, "solar_utility": 20e3, "solar_rooftop": 10e3, "battery": 10e3,
                   "h2_package": 5e3, "h2_storage": 3e6, "gas_new": 5e3, "biomass_flex": 5e3, "gas_new_h2": 10e3,
                   "gas": 10e3, "biomass": 3e3, "coal": 5e3}.get(k, 5e3) for k in CAPS])
UNLIMITED = 1e9        # MW of electrolysis with which only the green-power rule limits it
MEASURE = 1000.0       # MW (MWh) used to measure the effect of a capacity
GB_PER_YEAR = 1.0      # memory needed per process while building


class NotLinear(RuntimeError):
    """The dispatch model no longer reacts linearly to a capacity: the method of this optimizer is not valid."""


@dataclass
class Result:
    """A solved stage year. cost: bn EUR/yr including unserved energy at the value of lost load."""
    cost: float
    slope: np.ndarray            # d cost / d capacity (bn EUR per MW)
    co2: float                   # Mt
    share: float                 # CO2-free share in % (not capped at 100)
    gap_hours: int
    seconds: float
    co2_slope: np.ndarray | None = None
    share_slope: np.ndarray | None = None


def load(lp: LP, **options) -> highspy.Highs:
    h = highspy.Highs()
    for k, v in {"output_flag": False, "log_to_console": False, "threads": 1, **options}.items():
        h.setOptionValue(k, v)
    p = highspy.HighsLp()
    p.num_row_, p.num_col_ = lp.A.shape
    p.col_cost_, p.col_lower_, p.col_upper_, p.row_lower_, p.row_upper_ = lp.c, lp.lb, lp.ub, lp.lo, lp.hi
    p.a_matrix_.format_ = highspy.MatrixFormat.kRowwise
    p.a_matrix_.start_, p.a_matrix_.index_, p.a_matrix_.value_ = lp.A.indptr, lp.A.indices, lp.A.data
    h.passModel(p)
    return h


def _delta(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return np.nan_to_num(a - b, nan=0.0, posinf=0.0, neginf=0.0)


@dataclass
class StageYear:
    """The dispatch of one stage year for changing capacities. Callable: capacities (order CAPS) -> Result."""
    game: adapter.Game
    stage: int
    weather_year: int
    limits: tuple[float, float] | None = None     # (Mt CO2, % share) as conditions INSIDE the dispatch: bound.py only
    penalty: float = 5.0                          # bn EUR per Mt or percentage point beyond these limits
    base: np.ndarray = field(init=False)

    def __post_init__(self):
        usable = self.game.usable(self.stage)
        # start with a little of everything: the game leaves components with 0 MW out of its model
        self.base = np.array([MEASURE if k in usable else 0.0 for k in CAPS])
        self.base[CAP["biomass"]] = adapter.START["biomass"]       # its flexibility is limited to twice this value
        self.has_electrolysis = "h2_package" in usable
        if self.has_electrolysis:
            self.base[CAP["h2_package"]] = UNLIMITED
        lp = self.lp = self._build(self.base)
        effect = {k: [] for k in ("lb", "ub", "lo", "hi")}
        for i, k in enumerate(CAPS):
            fixed = k not in usable or k == "h2_package"
            raised = None if fixed else self._build(self._raised(i, 1.0))
            if raised is not None:
                self._check_same(lp, raised, k)
            for part, columns in effect.items():
                a = getattr(lp, part)
                v = np.zeros(len(a)) if fixed else _delta(getattr(raised, part), a) / MEASURE
                columns.append(sp.csc_matrix(v[:, None]))
        self.effect = {part: sp.hstack(v).tocsc() for part, v in effect.items()}
        self.electrolyser = lp.columns.get(("Link-p", "electrolyser"))
        self._prepare_figures()
        self._add_limits()
        self.solver = None

    def _build(self, x: np.ndarray) -> LP:
        return adapter.build_lp(self.game.engine_args(self.stage, x, self.weather_year))

    def _raised(self, i: int, factor: float) -> np.ndarray:
        x = self.base.copy()
        x[i] += factor * MEASURE
        return x

    @staticmethod
    def _check_same(a: LP, b: LP, name: str):
        if a.A.shape != b.A.shape or abs(a.A - b.A).max() > 1e-12 or not np.allclose(a.c, b.c):
            raise NotLinear(f"'{name}' changes more than the limits of the dispatch model")

    def check_linear(self) -> float:
        """Contract test: every capacity must act linearly. Returns the largest deviation in MW."""
        worst = 0.0
        for i, k in enumerate(CAPS):
            if k in self.game.usable(self.stage) and k != "h2_package":
                b = self._build(self._raised(i, 7.0))
                self._check_same(self.lp0, b, k)
                for part in self.effect:
                    expected = self.effect[part][:, i].toarray().ravel()[:len(getattr(b, part))] * 7.0 * MEASURE
                    worst = max(worst, float(np.abs(_delta(getattr(b, part), getattr(self.lp0, part)) - expected).max()))
        if worst > 1e-3:
            raise NotLinear(f"a capacity does not act linearly (deviation {worst:.3g} MW)")
        return worst

    def _prepare_figures(self):
        """Weights that turn the hourly solution into CO2, fossil and imported electricity."""
        lp, col = self.lp, self.lp.columns
        self.n = len(lp.c)
        co2, fossil = adapter.emission_weights(YEARS[self.stage])
        self.w_co2, self.w_share = np.zeros(self.n), np.zeros(self.n)     # w_share: fossil + imports - exports
        for k in co2:
            if ("Generator-p", k) in col:
                self.w_co2[col["Generator-p", k]] = co2[k]
                self.w_share[col["Generator-p", k]] = fossil[k]
        for k in ("import", "export"):                                     # export is negative generation
            if ("Generator-p", k) in col:
                self.w_share[col["Generator-p", k]] = 1.0
        if ("Link-p", "nb_charge") in col:                                 # storage of the neighbours
            eff = model.assumptions()["trade"]["neighbour_storage"]["efficiency_one_way"]
            self.w_share[col["Link-p", "nb_discharge"]] = eff
            self.w_share[col["Link-p", "nb_charge"]] = -1.0
        none = np.array([], dtype=int)
        self.lost = col.get(("Generator-p", "lost_load"), none)
        self.shed = col.get(("Generator-p", "flex_shed"), none)
        self.demand = float(lp.demand.sum())

    def _add_limits(self):
        self.lp0 = self.lp
        if self.limits is None:
            return
        co2, share = self.limits
        lp, fossil_part = self.lp, 1.0 - share / 100.0
        w = self.w_share.copy()
        w[self.lost] += fossil_part
        w[self.shed] += fossil_part
        slack = sp.csr_matrix((lp.A.shape[0], 2))
        rows = [sp.hstack([lp.A, slack]), sp.csr_matrix(np.r_[self.w_co2 / 1e6, -1.0, 0.0]),
                sp.csr_matrix(np.r_[w * 100.0 / self.demand, 0.0, -1.0])]
        self.lp = LP(sp.vstack(rows).tocsr(), np.r_[lp.c, self.penalty * 1e9, self.penalty * 1e9],
                     np.r_[lp.lb, 0.0, 0.0], np.r_[lp.ub, np.inf, np.inf], np.r_[lp.lo, -np.inf, -np.inf],
                     np.r_[lp.hi, co2, fossil_part * 100.0], lp.columns, lp.demand)
        for part in self.effect:
            self.effect[part] = sp.vstack([self.effect[part], sp.csc_matrix((2, len(CAPS)))]).tocsc()

    def __call__(self, x: np.ndarray) -> Result:
        t0 = time.perf_counter()
        x = np.asarray(x, dtype=float)
        d = x - self.base
        d[CAP["h2_package"]] = 0.0
        lb, ub, lo, hi = (getattr(self.lp, k) + self.effect[k] @ d for k in ("lb", "ub", "lo", "hi"))
        if self.has_electrolysis:          # the smaller of the electrolysers and the green power they may use
            green, size = ub[self.electrolyser], x[CAP["h2_package"]]
            by_size = green >= size
            ub[self.electrolyser] = np.minimum(green, size)
        ub = np.maximum(ub, lb)
        if self.solver is None:
            self.solver = load(LP(self.lp.A, self.lp.c, lb, ub, lo, hi, {}, self.lp.demand))
        else:
            m, n = self.lp.A.shape
            self.solver.changeColsBounds(n, np.arange(n, dtype=np.int32), lb, ub)
            self.solver.changeRowsBounds(m, np.arange(m, dtype=np.int32), lo, hi)
        self.solver.run()
        if self.solver.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            self.solver = None             # start fresh next time
            raise RuntimeError(f"{YEARS[self.stage]}: dispatch not solved")
        s = self.solver.getSolution()
        y, reduced, dual = np.array(s.col_value), np.array(s.col_dual), np.array(s.row_dual)
        at_ub, at_lb = np.minimum(reduced, 0.0), np.maximum(reduced, 0.0)
        slope = np.zeros(len(CAPS))
        if self.has_electrolysis:
            e = self.electrolyser[by_size]
            slope[CAP["h2_package"]] = at_ub[e].sum()
            at_ub[e] = 0.0
        slope += (self.effect["ub"].T @ at_ub + self.effect["lb"].T @ at_lb
                  + self.effect["hi"].T @ np.minimum(dual, 0.0) + self.effect["lo"].T @ np.maximum(dual, 0.0))
        lost = y[self.lost]
        served = self.demand - lost.sum() - y[self.shed].sum()
        return Result(cost=self.solver.getInfo().objective_function_value / 1e9, slope=slope / 1e9,
                      co2=float(self.w_co2 @ y[:self.n]) / 1e6,
                      share=100.0 * (1.0 - float(self.w_share @ y[:self.n]) / served),
                      gap_hours=int((lost > model.NSE_TOLERANCE_MW).sum()), seconds=time.perf_counter() - t0)

    def with_slopes(self, x: np.ndarray) -> Result:
        """Also measure how CO2 and share react to each capacity (one extra solve per capacity)."""
        x = np.asarray(x, dtype=float)
        r = self(x)
        r.co2_slope, r.share_slope = np.zeros(len(CAPS)), np.zeros(len(CAPS))
        for k in self.game.usable(self.stage):
            i = CAP[k]
            step = 0.1 * SCALE[i]
            if k in adapter.KEPT and x[i] >= step:
                step = -step                    # old plants can only be reduced
            q = x.copy()
            q[i] += step
            e = self(q)
            r.co2_slope[i], r.share_slope[i] = (e.co2 - r.co2) / step, (e.share - r.share) / step
        return r


# ----------------------------------------------------------------------------- four processes
def _worker(pipe, cards: dict, cfg: dict, stage: int, weather_year: int, limits):
    try:
        with model._quiet_stdout():        # HiGHS prints its banner to the console
            year = StageYear(adapter.Game(cards, cfg), stage, weather_year, limits)
            model.release_memory()
            pipe.send("ready")
            while True:
                job = pipe.recv()
                if job is None:
                    return
                x, slopes = job
                try:
                    pipe.send(year.with_slopes(x) if slopes else year(x))
                except RuntimeError as e:
                    pipe.send(str(e))
    except (EOFError, KeyboardInterrupt):
        return
    except Exception:
        pipe.send("Error: " + traceback.format_exc())


class Dispatch:
    """The four stage years, one process each, solved in parallel. Use as a context manager."""

    def __init__(self, game: adapter.Game, weather_year: int | None = None, limits: list | None = None):
        wy = weather_year or model.assumptions()["normal_weather_year"]
        ctx = mp.get_context("spawn")          # the only start method on Windows: use it everywhere
        self.pipes, self.processes, self.solves = [], [], 0
        at_once = max(1, min(STAGES, int(psutil.virtual_memory().available / 1e9 / GB_PER_YEAR / 2)))
        try:
            for first in range(0, STAGES, at_once):
                new = range(first, min(first + at_once, STAGES))
                for s in new:
                    here, there = ctx.Pipe()
                    p = ctx.Process(target=_worker, daemon=True,
                                    args=(there, game.cards, game.cfg, s, wy, limits[s] if limits else None))
                    p.start()
                    there.close()
                    self.pipes.append(here)
                    self.processes.append(p)
                for s in new:
                    self._receive(s, "ready")
        except BaseException:
            self.close()
            raise

    def _receive(self, s: int, expect: str | None = None):
        try:
            answer = self.pipes[s].recv()
        except EOFError:
            raise RuntimeError(f"The process for {YEARS[s]} ended unexpectedly (out of memory?)") from None
        if isinstance(answer, str) and answer != expect and answer.startswith("Error: "):
            raise RuntimeError(f"Process for {YEARS[s]}:\n{answer}")
        return answer

    def __call__(self, xs: np.ndarray, slopes: bool = False) -> list[Result] | None:
        """All four years for the capacities xs (stages x CAPS). None if one year could not be solved."""
        for pipe, x in zip(self.pipes, xs):
            pipe.send((np.maximum(x, 0.0), slopes))
        out = [self._receive(s) for s in range(STAGES)]
        self.solves += 1
        return None if any(isinstance(r, str) for r in out) else out

    def close(self):
        for pipe in self.pipes:
            try:
                pipe.send(None)
                pipe.close()
            except OSError:
                pass
        for p in self.processes:
            p.join(timeout=5)
            if p.is_alive():
                p.terminate()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
