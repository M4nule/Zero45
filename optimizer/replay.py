# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Play a finished plan through the real rules and the real model of the game. Only this result counts."""
from __future__ import annotations

from optimizer import adapter
from optimizer.adapter import KEPT, STAGES
from ptz.engine import model
from ptz.game import core, runner

WEATHER = {"normal": "normal_weather_year", "hard": "harder_weather_year", "extreme": "extreme_weather_year"}


class Refused(RuntimeError):
    """The game does not accept a step of the plan: a rule is missing in plan.py."""


def play(plan: list[dict], weather: str = "normal", cfg: dict | None = None) -> list[dict]:
    """plan: Problem.to_dict() with whole tokens. Returns the game's record of every stage."""
    cfg = cfg or adapter.config()
    cfg["weather_probabilities"] = {k: float(k == weather) for k in WEATHER}
    g = core.new_game(cfg, mode="solo")
    tid, _ = core.add_team(g, "optimizer")
    team = g["teams"][tid]

    def do(error: str | None, what: str):
        if error:
            raise Refused(f"{core.stage_years()[g['stage']]}, {what}: {error}")

    core.start_stage(g)
    for s in range(STAGES):
        d = plan[s]
        do(core.set_borrow(g, tid, int(d["credit"])), "credit")
        while team["influence_tokens"] < len(d["cards"]):
            do(core.buy_influence(g, tid, 1), "influence token")
        for card in d["cards"]:
            do(core.set_influence(g, tid, card, True), card)
        for k in KEPT:
            do(core.set_keep(g, tid, k, d["keep_gw"][k] * 1e3), f"keep {k}")
        for k, n in d["tokens"].items():
            if n != int(n):
                raise ValueError("replay needs whole tokens")
            for _ in range(int(n)):
                do(core.change_build(g, tid, k, 1), f"build {k}")
        if d["convert_gw"] > 0:
            wanted = d["convert_gw"] * 1e3
            do(core.set_convert(g, tid, wanted), "convert")
            if abs(core.effective_convert(g, tid) - wanted) > 2 * core.CONVERT_STEP:
                raise Refused(f"{core.stage_years()[s]}: only {core.effective_convert(g, tid):.0f} MW converted")
        d_keep = team["draft"]["keep"]
        for k in KEPT:
            if abs(d_keep[k] - d["keep_gw"][k] * 1e3) > 1.0:
                raise Refused(f"{core.stage_years()[s]}: keeps {d_keep[k]:.0f} MW {k} instead of the plan")
        runner.resolve_stage_sequential(g)
        core.next_stage(g)
    return team["history"]


def key_figures(history: list[dict]) -> list[dict]:
    voll = model.assumptions()["voll_eur_per_mwh"]
    return [{"year": h["year"], "points": dict(h["points"]), "co2_mt": h["summary"]["co2_mt"],
             "clean_share": h["summary"]["clean_share"], "gap_hours": h["summary"]["lole_hours"],
             "eur_per_mwh": h["cost"]["eur_per_mwh"], "total_bn": h["cost"]["total_bn"],
             "unserved_bn": round(h["summary"]["unserved_twh"] * voll / 1e3, 3),
             "capacity_gw": {k: round(v / 1e3, 2) for k, v in h["cap"].items()},
             "generation_twh": h["summary"]["generation_twh"]} for h in history]


def points(figures: list[dict]) -> int:
    return sum(sum(f["points"].values()) for f in figures)
