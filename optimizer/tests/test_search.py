# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""The search with a simple, smooth stand-in for the dispatch: fast, and says nothing about good plans in the game."""
import numpy as np
import pytest

from optimizer import report
from optimizer.adapter import CAP, CAPS, NEW, STAGES, Game
from optimizer.dispatch import Result
from optimizer.plan import AT, Problem
from optimizer.search import RECIPES, Search

HOURS = {"onwind": 2400, "offwind": 4000, "solar_utility": 1000, "solar_rooftop": 900}
NEED = [330.0, 450.0, 560.0, 620.0]      # TWh; what is missing costs 100 EUR/MWh and emits 0.4 t/MWh


def dispatch(xs, slopes=False):
    out = []
    for s in range(STAGES):
        per_mw = np.array([HOURS.get(k, 0) / 1e6 for k in CAPS])
        u = (NEED[s] - per_mw @ xs[s]) / 10.0
        missing, d = 10.0 * np.logaddexp(0.0, u), -per_mw / (1.0 + np.exp(-u))
        out.append(Result(0.1 * missing, 0.1 * d, 0.4 * missing, 100.0 - 100.0 * missing / NEED[s], 0, 0.0,
                          0.4 * d if slopes else None, -100.0 * d / NEED[s] if slopes else None))
    return out


@pytest.mark.slow
def test_search_finds_a_whole_token_plan_within_the_rules(tmp_path):
    problem = Problem(Game({"flex": 0, "h2_demo": 0}))
    search = Search(problem, dispatch, tmp_path / "state.pickle", log=lambda s: None)
    search.continuous(["onshore", "solar", "offshore"], mixtures=0)
    values = [f.merit for f in search.ranking()]
    assert max(values) - min(values) < 0.5                        # a problem without traps: every start ends the same
    search.integer(best=1)
    best = search.result()
    tokens = problem.tokens(best.z)
    credit = np.array([best.z[AT["credit", s]] for s in range(STAGES)])
    assert (tokens == np.round(tokens)).all() and (tokens.sum(axis=0) <= problem.budget + credit).all()
    assert problem.missed(best.results) == 0
    assert values[0] - 0.05 <= best.merit < values[0] + 5.0       # whole tokens cost a little, but not much
    assert problem.capacities(best.z)[:, CAP["gas"]].max() < 100  # nothing needs the old gas plants here
    again = Search(problem, dispatch, tmp_path / "state.pickle", log=lambda s: None)
    assert again.result().merit == best.merit                     # an interrupted run can be continued


def test_recipes_and_moves_keep_the_rules():
    problem = Problem(Game({"h2_demo": 0, "flex": 0, "grid_eu": 1}))
    assert problem.budget[1] == problem.game.cfg["build_tokens"][1] - problem.game.cfg["influence_token_price"]
    search = Search(problem, dispatch, log=lambda s: None)
    for shares in RECIPES.values():
        tokens, credit = search.round(search.recipe(shares))
        assert (tokens.sum(axis=0) <= problem.budget + credit).all()
        assert tokens[NEW.index("h2_package"), 0] == 0            # hydrogen only from the stage after the card
        for t, c in search._moves(tokens, credit):
            assert (t >= 0).all() and (t.sum(axis=0) <= problem.budget + c).all() and c.max() <= 4


def test_card_names():
    assert report.card_name({"flex": 0, "h2_grid": 2}) == "flex_h2_grid-2040"
