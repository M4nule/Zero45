# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Whole games: several teams with different strategies play all four stages through the real stage resolution
(solver processes), with a disaster in every stage. After every stage: scores, numbers and the hourly energy balance
are checked, and the saved game must reload unchanged."""
import asyncio
import copy
import json
import math

import numpy as np
import pytest

from ptz.calibration.strategies import STRATEGIES, apply
from ptz.game import core
from ptz.server import runtime

# every hour: generation + imports + storage discharge + gaps = demand + exports + charging + electrolysis
BALANCE = ["onwind", "offwind", "solar_utility", "solar_rooftop", "ror", "biomass", "gas", "gas_new", "coal",
           "other_fossil", "reserve", "waste", "import", "export", "gas_new_h2", "phs_discharge", "battery_discharge",
           "battery_charge", "phs_charge", "flex_shed", "flex_shift_discharge", "flex_shift_charge", "electrolyser",
           "lost_load"]


def scripted(name):
    return lambda s, g, tid: apply(g, tid, STRATEGIES[name][s], core)


def nothing(s, g, tid):
    pass


def hydrogen_grid(s, g, tid):
    """Hydrogen imports and converted turbines; old gas retired from stage 3."""
    if s == 0:
        core.set_influence(g, tid, "h2_grid", True)
        core.set_influence(g, tid, "grid_eu", True)
        core.buy_influence(g, tid, 1)
        core.set_influence(g, tid, "flex", True)
        for t, n in dict(onwind=6, solar_utility=4, battery=2, gas_new=4).items():
            core.change_build(g, tid, t, n)
        core.set_keep(g, tid, "coal", 0)
    else:
        for t, n in dict(onwind=6, solar_utility=3, offwind=2, battery=2, h2_storage=2, gas_new=2).items():
            core.change_build(g, tid, t, n)
        core.set_convert(g, tid, core.max_convert(g, tid))
        if s >= 2:
            core.set_keep(g, tid, "gas", 0)


def max_credit(s, g, tid):
    """Every credit token, bought influence tokens, everything spent."""
    core.set_borrow(g, tid, g["cfg"]["max_borrow_tokens"])
    if s == 0:
        core.set_influence(g, tid, "innovation", True)
        core.set_influence(g, tid, "social", True)
    if s == 1:
        core.buy_influence(g, tid, 1)
        core.buy_influence(g, tid, 1)
        core.set_influence(g, tid, "h2_demo", True)
        core.set_influence(g, tid, "resilience", True)
    for _ in range(60):
        if core.tokens_left(g, tid) <= 0:
            break
        for t in ("onwind", "solar_utility", "battery", "offwind", "gas_new", "h2_package", "h2_storage"):
            if core.tokens_left(g, tid) > 0:
                core.change_build(g, tid, t, 1)
    if s >= 2:
        core.set_convert(g, tid, core.max_convert(g, tid))


TEAMS = {"klug": scripted("klug"), "nur_erneuerbar": scripted("nur_erneuerbar"), "nichts": nothing,
         "h2_netz": hydrogen_grid, "kredit_max": max_credit}


def finite(x) -> bool:
    if isinstance(x, dict):
        return all(finite(v) for v in x.values())
    return not isinstance(x, float) or math.isfinite(x)


@pytest.mark.slow
def test_full_game_with_disasters(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "GAMES_DIR", tmp_path)
    monkeypatch.setattr(runtime, "REGISTRY", {})
    monkeypatch.setitem(runtime.WORKERS, "n", 2)
    cfg = copy.deepcopy(core.default_config())
    cfg.update(seed=5, disaster_probability=[1, 1, 1, 1])

    async def play():
        rt = runtime.create(cfg)
        st = rt.state
        tids = {name: core.add_team(st, name)[0] for name in TEAMS}
        core.start_stage(st)
        for s in range(cfg["stages"]):
            for name, strategy in TEAMS.items():
                strategy(s, st, tids[name])
                assert core.tokens_left(st, tids[name]) >= 0, name
            await rt.close_and_resolve()
            assert st["phase"] == "results"
            assert st["luck"][s]["event"]["kind"] in ("storm", "dunkelflaute", "heat")
            for name, tid in tids.items():
                t = st["teams"][tid]
                assert t["status"] == "fertig", (s, name, t["status"])
                h = t["history"][-1]
                assert h["stage"] == s and len(t["history"]) == s + 1
                assert all(isinstance(v, int) and 0 <= v <= 5 for v in h["points"].values()), (name, h["points"])
                sm = h["summary"]
                assert finite(sm) and finite(h["cost"]), name
                assert 0 <= sm["clean_share"] <= 100 and sm["co2_mt"] >= 0 and h["cost"]["eur_per_mwh"] > 0, name
                assert sm["served_twh"] <= sm["demand_twh"] + 0.01, name
                assert all(v >= -1e-6 for v in t["cap"].values()), name
                disp = rt.get_dispatch(tid, s)
                gap = np.abs(sum(disp[c].astype(float) for c in BALANCE) - disp["demand"].astype(float)).max()
                assert gap < 0.05, (s, name, gap)          # GW
            rt.save_now()
            assert json.loads((tmp_path / f"{st['pin']}.json").read_text(encoding="utf-8")) == st
            core.next_stage(st)
            rt.touch()
        assert st["phase"] == "finished"
        board = core.leaderboard(st)
        assert len(board) == len(TEAMS) and board == sorted(board, key=lambda r: (-r["total"], r["co2_gt"]))
        return st

    try:
        st = asyncio.run(play())
    finally:
        if runtime._POOL is not None:
            runtime._POOL.shutdown()
            runtime._POOL = None
    runtime.REGISTRY.clear()
    runtime.load_all()                                       # restart: the finished game comes back unchanged
    assert runtime.get(st["pin"]).state == st
