# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Does the optimizer still fit the game? These tests fail when the dispatch model or the rules change in a way that
the optimizer does not follow."""
from functools import lru_cache

import numpy as np
import pytest

from optimizer import replay
from optimizer.adapter import CAP, CAPS, STAGES, YEARS, Game
from optimizer.dispatch import Dispatch, StageYear
from optimizer.plan import AT, N, Problem, from_dict
from ptz.engine import model

ALL_CARDS = {"flex": 0, "h2_demo": 0, "h2_grid": 1, "grid_eu": 1}


def portfolio(s: int, scale: float = 1.0, **changes) -> np.ndarray:
    """An arbitrary, plausible portfolio of a stage (not an optimized one)."""
    x = {"onwind": [40e3, 80e3, 120e3, 150e3][s], "offwind": 8e3 * (s + 1), "solar_utility": 40e3 * s,
         "solar_rooftop": 5e3, "battery": 15e3 * s, "gas_new": 12e3, "biomass_flex": 3e3, "gas": [28e3, 20e3, 9e3, 4e3][s],
         "biomass": 6e3, "coal": [4e3, 2e3, 0, 0][s]}
    if s:
        x.update(h2_package=6e3 * s, h2_storage=2e6 * s, gas_new_h2=7e3 * s)
    x = {k: v * scale for k, v in x.items()} | changes
    return np.array([x.get(k, 0.0) for k in CAPS])


def compare(year: StageYear, x: np.ndarray):
    r = year(x)
    g = model.simulate(**year.game.engine_args(year.stage, x, year.weather_year))["summary"]
    voll = model.assumptions()["voll_eur_per_mwh"]
    unserved = g["unserved_twh"] * voll / 1e3
    # the optimizer also counts the tiny wear costs of storage, which the game leaves out of the cost
    assert r.cost == pytest.approx(g["opex_bn"] + unserved, abs=0.04 + 0.012 * unserved)
    assert r.co2 == pytest.approx(g["co2_mt"], abs=0.05)
    assert min(100.0, r.share) == pytest.approx(g["clean_share"], abs=0.05)
    assert abs(r.gap_hours - g["lole_hours"]) <= (0 if g["lole_hours"] < 20 else 3)


NORMAL, HARD = (model.assumptions()[k + "_weather_year"] for k in ("normal", "harder"))


@lru_cache(maxsize=None)
def stage_year(s: int, weather_year: int) -> StageYear:
    return StageYear(Game(ALL_CARDS), s, weather_year)          # takes most of the time: shared by the tests


@pytest.mark.slow
@pytest.mark.parametrize("s, weather_year", [(0, NORMAL), (2, HARD), (3, NORMAL)])
def test_same_result_as_the_game(s, weather_year):
    compare(stage_year(s, weather_year), portfolio(s))
    compare(stage_year(s, weather_year), portfolio(s, 1.3, solar_rooftop=0.0, biomass_flex=0.0))  # from the kept solution


@pytest.mark.slow
@pytest.mark.parametrize("s", [0, 3])                           # 0: with coal, 3: with hydrogen
def test_every_capacity_acts_linearly(s):
    assert stage_year(s, NORMAL).check_linear() < 1e-3


@pytest.mark.slow
def test_slopes_match_differences():
    year, x = stage_year(3, NORMAL), portfolio(3)
    slope = year(x).slope
    for k in year.game.usable(3):
        step = 1e4 if k == "h2_storage" else 30.0
        up, down = x.copy(), x.copy()
        up[CAP[k]] += step
        down[CAP[k]] -= step
        assert slope[CAP[k]] == pytest.approx((year(up).cost - year(down).cost) / 2 / step, rel=0.05, abs=2e-7), k


@pytest.mark.slow
def test_four_processes_in_parallel():
    game = Game({"h2_demo": 0, "flex": 0})
    xs = np.array([portfolio(s) for s in range(STAGES)])
    with Dispatch(game) as dispatch:
        results = dispatch(xs)
    assert len(results) == len(YEARS)
    g = model.simulate(**game.engine_args(1, xs[1], NORMAL))["summary"]
    assert results[1].co2 == pytest.approx(g["co2_mt"], abs=0.05) and results[1].gap_hours == g["lole_hours"]


# ----------------------------------------------------------------------------- build plan and replay
def example(cards: dict, tokens: list[dict], gas: list[float], convert: list[float], credit=(0, 0, 0, 0)) -> list[dict]:
    """Arbitrary plans to compare the rules, not good ones."""
    return [{"year": YEARS[s], "tokens": tokens[s], "credit": credit[s], "convert_gw": convert[s],
             "keep_gw": {"gas": gas[s], "biomass": [8.0, 8.0, 7.0, 7.0][s], "coal": [5.0, 1.0, 0.0, 0.0][s]},
             "cards": [k for k, q in cards.items() if q == s]} for s in range(STAGES)]


EXAMPLES = [
    ({"h2_demo": 0, "flex": 0}, [dict(onwind=8, solar_utility=4, battery=3, gas_new=3),
                                 dict(onwind=6, offwind=4, battery=4, h2_package=2, h2_storage=2),
                                 dict(onwind=6, offwind=3, solar_rooftop=3, biomass_flex=1, gas_new=4, battery=3),
                                 dict(onwind=9, solar_utility=5, battery=3)],
     [28.0, 20.0, 12.0, 5.0], [0, 3.0, 0, 10.0], (0, 0, 3, 0)),
    ({"h2_grid": 0, "innovation": 0, "grid_eu": 1}, [dict(offwind=7, solar_utility=7, gas_new=4),
                                                      dict(onwind=8, gas_new=6), dict(onwind=9, battery=8),
                                                      dict(solar_utility=9, h2_storage=1, battery=7)],
     [30.0, 30.0, 10.0, 0.0], [0, 5.0, 12.0, 5.0], (0, 0, 0, 0)),
]


@pytest.mark.slow
@pytest.mark.parametrize("cards, tokens, gas, convert, credit", EXAMPLES)
def test_plan_matches_the_rules_of_the_game(cards, tokens, gas, convert, credit):
    plan = example(cards, tokens, gas, convert, credit)
    problem = Problem(Game(cards))
    z = from_dict(plan)
    history = replay.play(plan)                      # raises Refused if the game does not accept the plan
    xs = problem.capacities(z)
    for s, h in enumerate(history):
        mine = problem.game.engine_args(s, xs[s], NORMAL)["cap"]
        for k, v in h["cap"].items():
            assert mine[k] == pytest.approx(v, abs=1.0 + 1e-6 * abs(v)), (YEARS[s], k)
    # costs: with the game's own dispatch cost the plan must cost the same
    for s in range(STAGES):
        z[AT["dispatch", s]] = history[s]["summary"]["opex_bn"]
    mine = float(problem.c @ z) + problem.constant
    game = sum(h["cost"]["total_bn"] * problem.per_mwh[s] for s, h in enumerate(history))
    assert mine == pytest.approx(game, abs=0.1)


@pytest.mark.slow
def test_replay_refuses_a_plan_against_the_rules():
    plan = example({"flex": 0}, [dict(onwind=19), {}, {}, {}], [30.0] * 4, [0] * 4)
    with pytest.raises(replay.Refused):
        replay.play(plan)


def test_learning_is_part_of_the_slopes():
    problem = Problem(Game({"innovation": 1}))
    z = from_dict(example({}, *EXAMPLES[0][1:4]))
    J = problem.jacobian(z)
    for i in range(N):
        up = z.copy()
        up[i] += 1e-4
        assert (problem.capacities(up) - problem.capacities(z)) / 1e-4 == pytest.approx(J[:, :, i], rel=1e-3, abs=0.5)
