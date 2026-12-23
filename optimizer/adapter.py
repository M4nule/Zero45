# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""The connection to the game: the only module that knows how ptz builds a stage year. Everything else in this folder
works with plain numbers. The game's own functions are used wherever possible, so changes there arrive here."""
from __future__ import annotations

import copy
import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy.sparse as sp

from ptz.engine import model
from ptz.game import core

YEARS = core.stage_years()
STAGES = len(YEARS)
NEW = list(core.NEW_TECHS)                      # bought with tokens
KEPT = ["gas", "biomass", "coal"]               # old plants, kept or closed (run-of-river is always kept)
CAPS = NEW + ["gas_new_h2"] + KEPT              # capacities of a stage year that the plan decides (MW, storage MWh)
CAP = {k: i for i, k in enumerate(CAPS)}
START = core.start_capacities()
CARDS = list(core.INFLUENCE)
GAME_FILES = ["engine/model.py", "game/core.py", "config/assumptions.yaml", "config/game_default.yaml"]


def config() -> dict:
    """The game's default settings without luck: no protests, disasters, demand shock or random learning."""
    cfg = copy.deepcopy(core.default_config())
    cfg.update(backlash_enabled=False, disasters_enabled=False, demand_shock_sd=0.0, learning_sd_factor=0.0, seed=1)
    return cfg


@dataclass(frozen=True)
class Stage:
    """What the chosen influence cards mean for one stage."""
    index: int
    year: int
    hydrogen: bool           # hydrogen storage and conversion available
    electrolysis: bool
    h2_import: float         # MW of pipeline hydrogen


class Game:
    """A scratch game with one team, used to ask the game's rules what a portfolio looks like in a stage."""

    def __init__(self, cards: dict[str, int], cfg: dict | None = None):
        """cards: card -> stage index in which it is played."""
        self.cards = dict(cards)
        self.cfg = cfg or config()
        self.stages = [self._stage(s) for s in range(STAGES)]

    def _team(self, s: int) -> tuple[dict, str]:
        g = core.new_game(self.cfg, mode="solo")
        tid, _ = core.add_team(g, "optimizer")
        g["stage"], g["phase"] = s, "build"
        core.reset_draft(g, tid)
        t = g["teams"][tid]
        t["influence_used"] = {k: q for k, q in self.cards.items() if q < s}
        t["draft"]["influence_new"] = [k for k, q in self.cards.items() if q == s]
        h2 = [q + 1 for k, q in self.cards.items() if k in ("h2_demo", "h2_grid")]
        t["h2_unlocked_from"] = min(h2) if h2 else None
        t["electrolysis_from"] = self.cards["h2_demo"] + 1 if "h2_demo" in self.cards else None
        return g, tid

    def _stage(self, s: int) -> Stage:
        g, tid = self._team(s)
        return Stage(s, YEARS[s], core.h2_available(g, tid), core.h2_available(g, tid, "h2_package"),
                     core.h2_import_cap(g, tid))

    def usable(self, s: int) -> list[str]:
        """Capacities that can be above zero in this stage."""
        st = self.stages[s]
        no = set()
        if not st.electrolysis:
            no.add("h2_package")
        if not st.hydrogen:
            no |= {"h2_storage", "gas_new_h2"}
        if coal_max(s) <= 0:
            no.add("coal")
        return [k for k in CAPS if k not in no]

    def engine_args(self, s: int, x: np.ndarray, weather_year: int) -> dict:
        """Arguments of the game's dispatch model for the capacities x (order CAPS, new plants without the old fleet)."""
        g, tid = self._team(s)
        t = g["teams"][tid]
        for k in NEW + ["gas_new_h2"]:
            t["cap"][k] = float(x[CAP[k]]) + (START[k] if k.startswith("solar") else 0.0)
        for k in KEPT:
            t["draft"]["keep"][k] = float(x[CAP[k]])
        args = core.engine_args(g, tid)
        args["weather_year"] = weather_year
        return args

    def yearly_cost(self, s: int, kept: dict[str, float] | None = None) -> float:
        """bn EUR/yr that do not depend on new plants and dispatch: O&M of the old fleet, fixed blocks and kept plants."""
        g, tid = self._team(s)
        x = np.zeros(len(CAPS))
        for k, mw in (kept or {}).items():
            x[CAP[k]] = mw
        cap = self.engine_args(s, x, model.assumptions()["normal_weather_year"])["cap"]
        nothing = {"opex_bn": 0.0, "served_twh": 1.0, "unserved_twh": 0.0}
        return core.system_cost(g, tid, cap, nothing, [])["total_bn"]


def coal_max(s: int) -> float:
    return float(model.assumptions()["existing_params"]["coal_max_mw"][YEARS[s]])


# ----------------------------------------------------------------------------- the linear program of a stage year
@dataclass
class LP:
    """min c*y  with  lo <= A*y <= hi,  lb <= y <= ub (capacity limits of single variables are in lb/ub)."""
    A: sp.csr_matrix
    c: np.ndarray
    lb: np.ndarray
    ub: np.ndarray
    lo: np.ndarray
    hi: np.ndarray
    columns: dict      # (variable, component) -> column numbers, hour by hour
    demand: np.ndarray


def build_lp(args: dict) -> LP:
    """The game's dispatch model as plain arrays, not solved."""
    d = model.build_dispatch(**args)
    d.n.optimize.create_model(include_objective_constant=False)
    d.constraints(d.n, d.n.snapshots)
    m = d.n.model
    mat = m.matrices
    vlabels = np.array(mat.vlabels)
    position = np.full(vlabels.max() + 1, -1)
    position[vlabels] = np.arange(len(vlabels))
    columns = {}
    for var in ("Generator-p", "Link-p"):
        if var in m.variables:
            v = m.variables[var]
            for name in v.coords["name"].values:
                columns[var, str(name)] = position[np.asarray(v.labels.sel(name=name)).ravel()]
    A = sp.csr_matrix(mat.A)
    b, sense = np.array(mat.b, dtype=float), np.array(mat.sense).astype(str)
    lb, ub = np.array(mat.lb, dtype=float), np.array(mat.ub, dtype=float)
    # rows with a single variable are only limits of that variable: smaller and faster as bounds
    size = np.diff(A.indptr)
    one = np.where(size == 1)[0]
    col, coef = A.indices[A.indptr[one]], A.data[A.indptr[one]]
    value, sen = b[one] / coef, sense[one]
    less, more = np.char.startswith(sen, "<"), np.char.startswith(sen, ">")
    equal = ~less & ~more
    upper = (less & (coef > 0)) | (more & (coef < 0)) | equal
    lower = (more & (coef > 0)) | (less & (coef < 0)) | equal
    np.minimum.at(ub, col[upper], value[upper])
    np.maximum.at(lb, col[lower], value[lower])
    rest = np.where(size > 1)[0]
    sen = sense[rest]
    return LP(A=A[rest].tocsr(), c=np.array(mat.c, dtype=float), lb=lb, ub=ub,
              lo=np.where(np.char.startswith(sen, "<"), -np.inf, b[rest]),
              hi=np.where(np.char.startswith(sen, ">"), np.inf, b[rest]), columns=columns, demand=d.demand)


def demand_twh(s: int) -> float:
    return model.demand_total_twh(YEARS[s])


def mw_per_token(k: str, s: int, cfg: dict) -> float:
    """MW (storage: MWh) of one build token before learning."""
    return core.mw_per_token({"learn": {}}, k, YEARS[s], cfg)


def emission_weights(year: int) -> tuple[dict, dict]:
    """Per MWh of a generator: t CO2, and MWh that count as fossil (as in ptz.engine.model._results)."""
    co2 = model.co2_intensity(year)
    fossil = {k: 1.0 for k in model.FOSSIL}
    fossil["waste"] = 1.0 - model.assumptions()["fixed_blocks"]["waste"]["renewable_share"]
    return {k: co2[k] for k in fossil}, fossil


def _fingerprint(files: list[Path]) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update(f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def cache_key() -> str:
    """Stored searches are only continued with the same game and the same optimizer."""
    here = Path(__file__).resolve().parent
    return _fingerprint([model.PKG / f for f in GAME_FILES]
                        + [here / f for f in ("adapter.py", "dispatch.py", "plan.py", "search.py")])


def version() -> dict:
    """Commit and fingerprint of the game files a result depends on."""
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=model.PKG.parent, capture_output=True,
                                text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    return {"commit": commit, "game_files": _fingerprint([model.PKG / f for f in GAME_FILES])}
