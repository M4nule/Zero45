# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Stage resolution: a failed team can be calculated again; failures never leave the game in "resolving"."""
import asyncio

import pytest

from ptz.game import core, runner
from ptz.server import runtime


def _game(monkeypatch, tmp_path, fail: set):
    monkeypatch.setattr(runtime, "GAMES_DIR", tmp_path)
    calls = []

    async def fake_run_job(fn, args):   # in this process instead of the solver pool; some teams fail
        calls.append(args)
        if fail and len(calls) in fail:
            raise RuntimeError("solver crashed (test)")
        return fn(args)
    monkeypatch.setattr(runtime, "run_job", fake_run_job)
    rt = runtime.create({**core.default_config(), "seed": 7})
    a, _ = core.add_team(rt.state, "A")
    b, _ = core.add_team(rt.state, "B")
    core.start_stage(rt.state)
    return rt, a, b


@pytest.mark.slow
def test_failed_team_can_be_recalculated(monkeypatch, tmp_path):
    rt, a, b = _game(monkeypatch, tmp_path, fail={2})
    st = rt.state
    assert core.buy_influence(st, b, 1) is None          # B buys an influence token in the stage that will fail
    tokens_b = st["teams"][b]["influence_tokens"]
    asyncio.run(rt.close_and_resolve())
    assert st["phase"] == "results"
    assert rt.failed_teams() == [b]
    assert len(st["teams"][a]["history"]) == 1 and not st["teams"][b]["history"]
    asyncio.run(rt.retry_failed())
    assert rt.failed_teams() == []
    assert st["teams"][b]["status"] == "fertig" and len(st["teams"][b]["history"]) == 1
    assert len(st["teams"][a]["history"]) == 1          # A is not booked twice
    assert st["teams"][b]["influence_tokens"] == tokens_b   # paid via the booked stage, nothing refunded


def test_unbooked_stage_refunds_bought_influence_tokens(monkeypatch, tmp_path):
    rt, a, b = _game(monkeypatch, tmp_path, fail=set())
    st = rt.state
    before = st["teams"][b]["influence_tokens"]
    assert core.buy_influence(st, b, 1) is None
    assert st["teams"][b]["influence_tokens"] == before + 1
    st["phase"] = "results"
    st["teams"][b]["status"] = "Fehler"                 # the stage of B was never booked
    core.next_stage(st)
    assert st["teams"][b]["influence_tokens"] == before


def test_booking_error_does_not_leave_resolving(monkeypatch, tmp_path):
    rt, a, b = _game(monkeypatch, tmp_path, fail=set())

    def broken(game, tid, summary):
        raise ValueError("booking failed (test)")
    monkeypatch.setattr(runner, "run_engine", lambda args: ({}, None))   # no solve needed
    monkeypatch.setattr(core, "apply_stage_result", broken)
    asyncio.run(rt.close_and_resolve())
    assert rt.state["phase"] == "results"
    assert sorted(rt.failed_teams()) == sorted([a, b])


def test_points_ignore_extra_thresholds():
    assert core.points_lower_better(200, [3, 10, 25, 50, 100, 150, 300]) == 0
    assert core.points_higher_better(10, [80, 75, 70, 65, 60, 50, 5]) == 0


@pytest.mark.slow
def test_solver_time_limit_raises(monkeypatch):
    from ptz.engine import model
    monkeypatch.setattr(model, "SOLVER_TIME_LIMIT", 0.001)   # linopy would report this as status "ok"
    with pytest.raises(RuntimeError, match="time_limit"):
        model.simulate({"gas": 30e3, "onwind": 120e3, "battery": 20e3}, 2040, 2008)
