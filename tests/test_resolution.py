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


def test_saving_is_delayed_but_phase_changes_save_at_once(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "GAMES_DIR", tmp_path)
    monkeypatch.setattr(runtime, "SAVE_DELAY_S", 0.2)
    rt = runtime.create({**core.default_config(), "seed": 7})
    tid, _ = core.add_team(rt.state, "A")
    f = tmp_path / f"{rt.pin}.json"

    def saved():
        import json
        return json.loads(f.read_text(encoding="utf-8"))

    async def run():
        core.start_stage(rt.state)
        rt.touch()                                         # phase change: written at once
        assert saved()["phase"] == "build"
        core.change_build(rt.state, tid, "onwind", 2)
        rt.touch()
        core.change_build(rt.state, tid, "onwind", 1)
        rt.touch()                                         # two clicks: one delayed save
        assert saved()["teams"][tid]["draft"]["build"]["onwind"] == 0
        await asyncio.sleep(0.4)
        assert saved()["teams"][tid]["draft"]["build"]["onwind"] == 3
        core.change_build(rt.state, tid, "battery", 1)
        rt.touch()
        runtime.REGISTRY[rt.pin] = rt
        runtime.flush_all()                                # server shutdown: nothing waits any more
        assert saved()["teams"][tid]["draft"]["build"]["battery"] == 1
    asyncio.run(run())


def test_delete_finished_and_old_games(monkeypatch, tmp_path):
    import os
    import time
    monkeypatch.setattr(runtime, "GAMES_DIR", tmp_path)
    monkeypatch.setattr(runtime, "REGISTRY", {})
    done = runtime.create({**core.default_config()})
    done.state["phase"] = "finished"
    done.touch()
    (tmp_path / done.pin).mkdir()
    (tmp_path / done.pin / "x_0.npz").write_bytes(b"")
    running = runtime.create({**core.default_config()})
    assert runtime.finished_games() == [done.pin]
    runtime.delete_game(done.pin)
    assert not (tmp_path / f"{done.pin}.json").exists() and not (tmp_path / done.pin).exists()
    assert done.pin not in runtime.REGISTRY and running.pin in runtime.REGISTRY
    runtime.delete_game("../games")                       # only game PINs, never other paths
    old = tmp_path / f"{running.pin}.json"
    os.utime(old, (time.time() - 40 * 86400,) * 2)
    other = tmp_path / "notes.json"
    other.write_text("{}")
    os.utime(other, (time.time() - 40 * 86400,) * 2)
    assert runtime.delete_old_games(30) == 1
    assert not old.exists() and other.exists()            # files not made by the game stay
    assert runtime.delete_old_games(0) == 0


def test_simulator_remembers_the_plan_it_tested(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "GAMES_DIR", tmp_path)
    fake = {"year": 2030, "demand_twh": 620, "served_twh": 620.0, "unserved_twh": 0.0, "lole_hours": 0,
            "max_unserved_gw": 0.0, "peak_demand_gw": 110, "clean_share": 76.0, "fossil_twh": 148, "co2_mt": 60.0,
            "opex_bn": 15.0, "opex_detail_bn": {}, "generation_twh": {}, "curtailment_twh": 5, "electrolyser_twh": 0,
            "battery_charge_twh": 2, "solve_seconds": 1}

    async def fake_run_job(fn, args):
        await asyncio.sleep(0.05)
        return fake, None
    monkeypatch.setattr(runtime, "run_job", fake_run_job)
    rt = runtime.create({**core.default_config(), "seed": 7})
    tid, _ = core.add_team(rt.state, "A")
    core.start_stage(rt.state)

    async def run():
        task = asyncio.create_task(rt.simulate(tid))
        await asyncio.sleep(0.01)
        core.change_build(rt.state, tid, "onwind", 1)     # changed while the solver runs
        await task
    asyncio.run(run())
    assert rt.sim[tid]["plan"] != core.plan_signature(rt.state, tid)
    core.change_build(rt.state, tid, "onwind", -1)
    assert rt.sim[tid]["plan"] == core.plan_signature(rt.state, tid)


@pytest.mark.slow
def test_system_check_measures_a_stage():
    info = asyncio.run(runtime.system_check())
    assert info["workers"] >= 1 and info["batch_s"] > 0 and info["slowest_s"] <= info["batch_s"] + 0.5
    one = runtime.stage_seconds(info, 1)
    assert one == pytest.approx(info["batch_s"])
    assert runtime.stage_seconds(info, info["workers"] + 1) == pytest.approx(2 * info["batch_s"])
