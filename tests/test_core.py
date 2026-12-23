# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Rule tests (fast, no solver) and one engine smoke test."""
import copy

import pytest

from ptz.engine import model
from ptz.game import core

FAKE_SUMMARY = {"year": 2030, "demand_twh": 620, "served_twh": 619.0, "unserved_twh": 1.0, "lole_hours": 5,
                "max_unserved_gw": 3.0, "peak_demand_gw": 110, "clean_share": 76.0, "fossil_twh": 148, "co2_mt": 60.0,
                "opex_bn": 15.0, "opex_detail_bn": {}, "generation_twh": {}, "curtailment_twh": 5, "electrolyser_twh": 0,
                "battery_charge_twh": 2, "solve_seconds": 1}


@pytest.fixture
def game():
    cfg = copy.deepcopy(core.default_config())
    cfg["seed"] = 7
    g = core.new_game(cfg)
    tid, _ = core.add_team(g, "Test")
    core.start_stage(g)
    return g, tid


def test_tokens_and_limits(game):
    g, tid = game
    n = g["cfg"]["build_tokens"][0]
    assert core.tokens_left(g, tid) == n
    assert core.change_build(g, tid, "onwind", 3) is None
    assert core.tokens_left(g, tid) == n - 3
    assert core.change_build(g, tid, "onwind", n) is not None  # not enough tokens
    assert core.set_borrow(g, tid, 2) is None and core.tokens_left(g, tid) == n - 1
    assert core.set_borrow(g, tid, 99) is None and g["teams"][tid]["draft"]["borrow"] == g["cfg"]["max_borrow_tokens"]


def test_h2_lock_next_stage(game):
    g, tid = game
    assert core.change_build(g, tid, "h2_package", 1) is not None       # locked in stage 1
    assert core.toggle_influence(g, tid, "h2_demo") is None
    assert core.change_build(g, tid, "h2_package", 1) is not None       # still locked in the same stage
    core.close_stage(g)
    core.apply_stage_result(g, tid, FAKE_SUMMARY)
    core.finish_resolution(g)
    core.next_stage(g)
    assert core.change_build(g, tid, "h2_package", 1) is None           # unlocked from stage 2
    assert core.change_build(g, tid, "h2_storage", 1) is None


def test_coal_phaseout_cap(game):
    g, tid = game
    t = g["teams"][tid]
    assert t["draft"]["keep"]["coal"] <= 17000 + 1e-6
    core.set_keep(g, tid, "coal", 1e9)
    assert t["draft"]["keep"]["coal"] <= 17000 + 1e-6


def test_stage_result_updates_state(game):
    g, tid = game
    g["cfg"]["learning_sd_factor"] = 0.0   # learning draw uses the random team id: no spread, so the test is stable
    core.change_build(g, tid, "onwind", 4)
    core.set_keep(g, tid, "coal", 0)
    before = g["teams"][tid]["cap"]["onwind"]
    core.close_stage(g)
    rec = core.apply_stage_result(g, tid, FAKE_SUMMARY)
    t = g["teams"][tid]
    assert t["cap"]["onwind"] > before and t["cap"]["coal"] == 0
    assert rec["points"]["reliability"] == 4 and rec["points"]["clean"] == 4
    assert t["learn"]["onwind"] < 1.0
    assert len(t["investments"]) == 1


def test_luck_is_reproducible(game):
    g, _ = game
    a = core.draw_luck(g)
    b = core.draw_luck(g)
    assert a == b
    assert a["weather_year"] in (2008, 1995, 2009)
    # three weather levels with the configured frequencies
    from collections import Counter
    c = Counter()
    for seed in range(400):
        g["seed"] = seed
        c[core.draw_luck(g)["weather_level"]] += 1
    assert 0.5 < c["normal"] / 400 < 0.7 and 0.2 < c["hard"] / 400 < 0.4 and 0.04 < c["extreme"] / 400 < 0.17


def test_influence_once(game):
    g, tid = game
    assert core.toggle_influence(g, tid, "resilience") is None
    assert core.toggle_influence(g, tid, "social") is None
    assert core.toggle_influence(g, tid, "innovation") is not None     # only 2 tokens
    assert core.buy_influence(g, tid, 1) is None
    assert core.toggle_influence(g, tid, "innovation") is None
    assert core.tokens_left(g, tid) == g["cfg"]["build_tokens"][0] - g["cfg"]["influence_token_price"]
    inv = [i for i in core.stage_investments(g, tid) if i["tech"] == "influence"]
    assert inv and inv[0]["eur"] == g["cfg"]["influence_token_price"] * g["cfg"]["token_value_bn"] * 1e9
    cost = core.system_cost(g, tid, core.portfolio(g, tid), FAKE_SUMMARY, core.stage_investments(g, tid))
    cost0 = core.system_cost(g, tid, core.portfolio(g, tid), FAKE_SUMMARY, [])
    assert cost["capex_bn"] > cost0["capex_bn"]          # influence programme counts as cost


def test_h2_firm_two_weeks():
    e = core.assumptions()["technologies"]["gas_new"]["efficiency"]
    cap = {"gas_new_h2": 20000.0}
    assert core.h2_firm(cap) == 0                                    # no hydrogen: not secured
    cap["h2_import"] = 15000.0
    assert core.h2_firm(cap) == pytest.approx(15000 * e)             # import only
    cap["h2_storage"] = 3.7e6                                        # + one cavern token (MWh H2)
    assert core.h2_firm(cap) == pytest.approx(min(20000, (15000 + 3.7e6 / 336) * e))
    cap["h2_storage"] = 50e6
    assert core.h2_firm(cap) == 20000                                # capped by the turbines


def test_insights_and_firm_capacity(game):
    import numpy as np, pandas as pd
    from ptz.game import tips
    g, tid = game
    cap = core.portfolio(g, tid)
    assert core.firm_capacity(cap) > 50e3
    disp = pd.DataFrame({k: np.zeros(8760) for k in ["onwind", "offwind", "solar_utility", "solar_rooftop",
                                                     "lost_load", "demand"]})
    disp["demand"] = 60.0
    disp.loc[100, "lost_load"] = 5.0
    s = dict(FAKE_SUMMARY, generation_twh={"gas": 100, "coal": 50, "onwind": 200})
    lines = tips.why_lines(s, disp)
    assert "Größte Lücke" in lines[0][0] and "5. Januar" in lines[0][0] and 0 <= lines[0][1] <= 100
    assert "Kohlekraftwerke (50 TWh)" in lines[1][0] and len(lines) <= 3


def test_points():
    assert core.points_lower_better(3, [3, 10, 25, 50, 100]) == 5
    assert core.points_lower_better(101, [3, 10, 25, 50, 100]) == 0
    assert core.points_higher_better(79.9, [80, 75, 70, 65, 60]) == 4


@pytest.mark.slow
def test_engine_smoke():
    from ptz.engine.model import simulate
    cap = {"onwind": 120e3, "offwind": 30e3, "solar_utility": 120e3, "solar_rooftop": 80e3, "battery": 30e3,
           "h2_package": 10e3, "h2_storage": 5e6, "gas": 30e3, "gas_new_h2": 5e3, "coal": 6e3, "biomass": 8e3,
           "biomass_flex": 4e3,
           "ror": 3.9e3, "waste": 1.9e3, "trade": 18e3}
    r = simulate(cap, 2035, 2009, event={"kind": "dunkelflaute", "start": 400, "hours": 336,
                                          "factors": {"onwind": 0.3, "offwind": 0.3, "solar": 0.5}, "demand_factor": 1.05})
    s = r["summary"]
    assert 0 < s["clean_share"] <= 100
    assert s["generation_twh"]["biomass"] <= 41.0 * 1.0001
    assert s["generation_twh"]["coal"] >= 6e3 * 0.3 * 8760 / 1e6 * 0.99   # coal must-run 30 %
    assert len(r["dispatch"]) == 8760
    assert s["electrolyser_twh"] >= 0
    assert s["import_twh"] >= 0 and s["export_twh"] >= 0 and 0 <= s["clean_share"] <= 100
    assert s["generation_twh"]["gas_new_h2"] > 0                      # H2 only via converted turbines


def test_start_fleet_split_and_fixed_blocks(game):
    g, tid = game
    t = g["teams"][tid]
    assert t["cap"]["onwind"] == 0 and t["cap"]["onwind_old"] > 60e3
    assert t["cap"]["battery"] == 0 and t["cap"]["battery_old"] > 3e3
    assert abs(t["cap"]["solar_rooftop"] / (t["cap"]["solar_rooftop"] + t["cap"]["solar_utility"]) - 0.66) < 1e-6
    cap = core.portfolio(g, tid)
    assert cap["phs"] == 9900 and cap["reserve"] > 10e3
    g["stage"] = 2
    assert core.portfolio(g, tid)["reserve"] < 4e3      # coal reserve gone from 2040


def test_ready_reset_and_rev(game):
    g, tid = game
    t = g["teams"][tid]
    t["ready"] = True
    rev = t["rev"]
    core.close_stage(g)
    assert t["ready"] is False and t["rev"] > rev
    t["ready"] = True
    g["phase"] = "results"
    core.next_stage(g)
    assert t["ready"] is False


def test_conversion_needs_h2_and_is_clamped(game):
    g, tid = game
    t = g["teams"][tid]
    t["h2_unlocked_from"] = t["electrolysis_from"] = 0
    core.change_build(g, tid, "gas_new", 2)
    core.change_build(g, tid, "h2_package", 1)
    assert core.set_convert(g, tid, 1e9) is not None                    # storage still missing
    core.change_build(g, tid, "h2_storage", 1)
    assert core.set_convert(g, tid, 1e9) is None
    full = core.max_convert(g, tid)
    assert core.effective_convert(g, tid) == pytest.approx(full)
    core.change_build(g, tid, "gas_new", -1)          # fewer new gas plants -> conversion clamped
    assert core.effective_convert(g, tid) < full
    inv = [i for i in core.stage_investments(g, tid) if i["tech"] == "gas_new_h2"][0]
    assert inv["mw"] == pytest.approx(core.effective_convert(g, tid))
    core.change_build(g, tid, "h2_package", -1)       # no electrolysis -> no conversion
    assert core.effective_convert(g, tid) == 0
    core.change_build(g, tid, "h2_package", 1)
    core.change_build(g, tid, "h2_storage", -1)       # no storage -> no conversion
    assert core.effective_convert(g, tid) == 0
    assert not [i for i in core.stage_investments(g, tid) if i["tech"] == "gas_new_h2"]


def test_biomass_flex_limited_to_kept_biomass(game):
    g, tid = game
    core.change_build(g, tid, "biomass_flex", 1)
    flex = core.portfolio(g, tid)["biomass_flex"]
    assert flex > 0
    assert core.can_build(g, tid, "biomass_flex")[0]          # a 2nd token fits (cap 2x kept base)
    core.change_build(g, tid, "biomass_flex", 1)
    assert not core.can_build(g, tid, "biomass_flex")[0]      # a 3rd does not
    flex = core.portfolio(g, tid)["biomass_flex"]
    core.set_keep(g, tid, "biomass", 2000)
    assert core.portfolio(g, tid)["biomass_flex"] == pytest.approx(min(flex, 4000))
    core.apply_stage_result(g, tid, FAKE_SUMMARY)
    assert g["teams"][tid]["cap"]["biomass_flex"] == pytest.approx(flex)   # owned MW are kept


def test_join_rules(game):
    g, tid = game
    assert core.can_join(g) is None
    g["phase"] = "resolving"
    assert core.can_join(g)
    g["phase"] = "finished"
    assert core.can_join(g)
    core.remove_team(g, tid)
    assert tid not in g["teams"]


def test_server_helpers():
    from ptz.server.settings import safe_preset_name
    assert "/" not in safe_preset_name("../../evil") and "." not in safe_preset_name("../../evil")


def test_excel_names_stay_text(game):
    """Team names cannot become formulas in the Excel export, and no apostrophe shows; no deduction column in new
    games."""
    import io
    from openpyxl import load_workbook
    from ptz.server import export
    g, _ = game
    core.add_team(g, "=HYPERLINK(1)")
    core.add_team(g, "-5 Grad")
    ws = load_workbook(io.BytesIO(export.results_xlsx(g))).worksheets[0]
    cells = {c.value: c for row in ws.iter_rows(min_row=2) for c in row if isinstance(c.value, str)}
    for name in ("=HYPERLINK(1)", "-5 Grad"):
        assert cells[name].data_type == "s" and cells[name].quotePrefix
    assert "Test" in cells and not cells["Test"].quotePrefix
    assert "Abzug" not in [c.value for c in ws[1]]


def test_host_only_on_this_computer():
    from types import SimpleNamespace as NS
    from ptz.server import security
    from ptz.server.options import ARGS
    req = lambda ip: NS(client=NS(host=ip))
    ARGS.update(local=False, host_remote=False)
    assert security.host_allowed(req("127.0.0.1")) and not security.host_allowed(req("192.168.1.50"))
    ARGS["host_remote"] = True
    assert security.host_allowed(req("192.168.1.50"))
    ARGS["host_remote"] = False


def test_team_names_cleaned():
    assert core.clean_name("<img src=x onerror=alert(1)>") == "img src=x onerror=alert(1)"
    assert core.clean_name("  Team\n\tSonne  ") == "Team Sonne"
    assert len(core.clean_name("x" * 100)) == 30


def test_ageing_trade_and_h2_split(game):
    g, tid = game
    t = g["teams"][tid]
    cap = core.portfolio(g, tid)
    assert cap["onwind_old"] < t["start_cap"]["onwind_old"]          # old onshore fleet already shrinking in 2030
    assert cap["trade"] == 25000 and cap["waste"] > 1800
    assert cap["flex_shift"] == 0 and cap["flex_shed"] == 0
    g["stage"] = 3
    core.reset_draft(g, tid)
    cap45 = core.portfolio(g, tid)
    assert cap45["onwind_old"] < 0.35 * t["start_cap"]["onwind_old"] and cap45["other_fossil"] == 0
    assert cap45["solar_utility"] < t["start_cap"]["solar_utility"]
    # Netzausbau Europa (infrastructure): +10 GW from the following stage; flexible consumers (policy): at once
    t["influence_used"]["grid_eu"] = 3
    assert core.portfolio(g, tid)["trade"] == 35000
    t["influence_used"]["grid_eu"] = 2
    cap45 = core.portfolio(g, tid)
    assert cap45["trade"] == 35000 + 10000 and cap45["flex_shift"] == 0
    t["draft"]["influence_new"] = ["flex"]                 # chosen in this stage: already active
    cap45 = core.portfolio(g, tid)
    assert cap45["flex_shift"] == 20000 and cap45["flex_shed"] == 10000
    assert core.stage_start_cap(g, tid)["flex_shift"] == 0   # not yet at the start of the stage
    t["draft"]["influence_new"] = []
    t["influence_used"]["flex"] = 2
    assert core.portfolio(g, tid)["flex_shift"] == 20000
    # stored team capacities stay un-aged
    core.apply_stage_result(g, tid, FAKE_SUMMARY)
    assert t["cap"]["onwind_old"] == t["start_cap"]["onwind_old"]


def test_h2_split_investments_and_units(game):
    g, tid = game
    t = g["teams"][tid]
    t["h2_unlocked_from"] = t["electrolysis_from"] = 0
    core.change_build(g, tid, "h2_package", 1)
    core.change_build(g, tid, "h2_storage", 1)
    inv = {i["tech"]: i for i in core.stage_investments(g, tid)}
    assert inv["h2_package"]["lifetime"] == 25 and inv["h2_storage"]["lifetime"] == 100
    for k in ("h2_package", "h2_storage"):                          # one token = 10 bn EUR each
        assert inv[k]["mw"] * 1e3 * inv[k]["eur_kw"] == pytest.approx(10e9)
    cap = core.portfolio(g, tid)
    assert 3e6 < cap["h2_storage"] < 5e6                          # MWh: ~3.7 TWh H2 per token in 2030
    assert 4e3 < cap["h2_package"] < 7e3                          # MW: ~5.3 GW electrolysis per token


def test_h2_reach_and_warnings():
    assert core.h2_warnings({}) == []
    assert any("Speicher" in w for w in core.h2_warnings({"gas_new_h2": 5000}))
    assert any("Elektrolyse" in w for w in core.h2_warnings({"gas_new_h2": 5000, "h2_storage": 1e6}))
    assert any("umgerüstete Gasturbinen" in w for w in core.h2_warnings({"h2_package": 5000, "h2_storage": 1e6}))
    assert core.h2_warnings({"h2_package": 5000, "h2_storage": 1e6, "gas_new_h2": 5000}) == []
    r = core.h2_reach({"h2_storage": 2e6, "gas_new_h2": 10000})
    assert r["store_twh"] == pytest.approx(2.0) and r["twh_el"] == pytest.approx(0.82, abs=0.01)
    assert r["hours"] == pytest.approx(82, abs=1)


def test_net_zero_scoring_takes_worse_of_share_and_mt(game):
    g, tid = game
    cfg = g["cfg"]
    good_share_high_co2 = dict(FAKE_SUMMARY, clean_share=100.0, co2_mt=95.0)
    d = core.clean_points_detail(cfg, 0, good_share_high_co2)
    assert d == {"share": 5, "co2": 2}
    assert core.score(g, good_share_high_co2, {"eur_per_mwh": 60})["clean"] == 2
    low_share_low_co2 = dict(FAKE_SUMMARY, clean_share=70.0, co2_mt=20.0)
    assert core.score(g, low_share_low_co2, {"eur_per_mwh": 60})["clean"] == 3
    old_cfg = {k: v for k, v in cfg.items() if k != "co2_mt_thresholds"}   # presets without the new rule
    assert core.clean_points_detail(old_cfg, 0, good_share_high_co2) == {"share": 5}


@pytest.mark.slow
def test_h2_storage_limits_hydrogen_power():
    """Without storage the converted turbines produce nothing; with storage they do."""
    cap = core.start_capacities()
    cap.update(trade=25000, onwind=150e3, solar_utility=150e3, h2_package=10e3, gas_new_h2=10e3)
    none = model.simulate(cap, 2040, 2008)["summary"]["generation_twh"].get("gas_new_h2", 0)
    cap["h2_storage"] = 3e6
    some = model.simulate(cap, 2040, 2008)["summary"]["generation_twh"].get("gas_new_h2", 0)
    assert none < 0.05 and some > 0.5
    assert some <= 3e6 * 0.41 / 1e6 * 20                          # bounded by refills of the 3 TWh store


def test_flex_and_neighbour_storage_in_engine():
    """Flexible consumers and the neighbour storage are used and booked consistently."""
    cap = core.start_capacities()
    cap["trade"] = 25000
    cap.update(flex_shift=5000, flex_shed=4000)
    s = model.simulate(cap, 2030, 2008)["summary"]
    g = s["generation_twh"]
    assert g["flex_shift_discharge"] > 1                       # load shifting is used
    assert g["flex_shed"] <= 4000 * 200 / 1e6 + 1e-6          # shedding limited to 200 full-load hours
    assert 0 < s["nb_storage_out_twh"] < s["nb_storage_in_twh"]   # storage abroad returns less than it took
    d = model.simulate(cap, 2030, 2008)["dispatch"]
    shift = (d["flex_shift_discharge"] + d["flex_shift_charge"]).to_numpy().reshape(365, 24).sum(axis=1)
    assert abs(shift).max() < 1e-3                             # load shifting balances within each day
    assert s["import_twh"] >= s["nb_storage_out_twh"] and s["export_twh"] >= s["nb_storage_in_twh"]


def test_h2_grid_card_timing_and_conversion(game):
    g, tid = game
    assert core.h2_import_cap(g, tid) == 0
    assert core.toggle_influence(g, tid, "h2_grid") is None
    core.close_stage(g)
    core.apply_stage_result(g, tid, FAKE_SUMMARY)
    core.finish_resolution(g)
    core.next_stage(g)                                              # stage 2 (2035): import active, H2 unlocked
    assert core.h2_import_cap(g, tid) == 15000 and core.h2_available(g, tid)
    assert core.can_build(g, tid, "h2_storage")[0]                  # grid unlocks storage ...
    assert not core.can_build(g, tid, "h2_package")[0]               # ... but not electrolysis (h2_demo only)
    core.change_build(g, tid, "gas_new", 1)
    assert core.set_convert(g, tid, 5000) is None                  # import alone is enough to convert
    assert core.portfolio(g, tid)["h2_import"] == 15000


@pytest.mark.slow
def test_h2_import_feeds_turbines_and_is_paid():
    cap = core.start_capacities()
    cap.update(trade=25000, onwind=100e3, solar_utility=100e3, gas_new_h2=20000, h2_import=30000, gas=0)
    s = model.simulate(cap, 2040, 2008)["summary"]
    assert s["generation_twh"]["gas_new_h2"] > 1 and s["h2_import_twh"] > 2
    assert s["opex_detail_bn"]["h2_import"] > 0
    assert s["generation_twh"]["gas_new_h2"] <= s["h2_import_twh"] * 0.41 + 0.05     # no storage: all from import


@pytest.mark.slow
def test_electrolysis_only_from_domestic_surplus():
    """Green hydrogen rule: without renewable surplus the electrolyser stays off, even with cheap imports."""
    cap = core.start_capacities()
    cap.update(trade=25000, h2_package=20000, h2_storage=2e6, gas_new_h2=5000, gas_new=10000)
    lean = model.simulate(cap, 2035, 2008)["summary"]["electrolyser_twh"]
    cap.update(onwind=200e3, solar_utility=200e3)
    rich = model.simulate(cap, 2035, 2008)["summary"]["electrolyser_twh"]
    assert lean < 0.5 and rich > 5


def test_blackout_not_in_cost_score(game):
    """A supply gap costs reliability points only: the damage is reported but not in EUR/MWh."""
    g, tid = game
    cap = core.portfolio(g, tid)
    gap = dict(FAKE_SUMMARY)
    none = dict(FAKE_SUMMARY, unserved_twh=0.0)
    c1, c0 = core.system_cost(g, tid, cap, gap, []), core.system_cost(g, tid, cap, none, [])
    assert c1["blackout_bn"] == pytest.approx(10.0)            # 1 TWh x 10,000 EUR/MWh
    assert c1["eur_per_mwh"] == pytest.approx(c0["eur_per_mwh"])
    ev = {"points": {"reliability": 0, "clean": 3, "cost": 3}, "clean_detail": {"share": 3, "co2": 3},
          "cost": c1}
    cap.update(gas_new_h2=20000.0, h2_storage=0.0, h2_import=0.0)
    from ptz.game import tips
    tip = tips.main_tip(gap, ev, cap, {"weather": "hard"})
    assert "H₂-Turbinen" in tip and "schwieriger als im Simulator" in tip
    assert "schwieriger" not in tips.main_tip(gap, ev, cap, {"weather": None})


def test_extra_simulations_only_for_one_stage():
    g = core.new_game()
    tid, _ = core.add_team(g, "A")
    core.start_stage(g)
    g["teams"][tid]["sims_extra"] = 2          # host gave +2 in stage 1
    g["stage"] = 1
    core.start_stage(g)
    assert g["teams"][tid]["sims_extra"] == 0 and g["teams"][tid]["sims_used"] == 0


def test_team_names_stay_unique_and_short():
    g = core.new_game(copy.deepcopy(core.default_config()))
    for n in ["Alpha (3)", "Alpha", "Alpha", "alpha", "X" * 30, "X" * 30]:
        core.add_team(g, n)
    names = [t["name"] for t in g["teams"].values()]
    assert len({n.lower() for n in names}) == len(names), names
    assert all(len(n) <= 30 for n in names), names
    a = next(t for t, v in g["teams"].items() if v["name"] == "Alpha")
    core.remove_team(g, a)                                 # count drops: the next suffix must still be free
    core.add_team(g, "Alpha (3)")
    names = [t["name"] for t in g["teams"].values()]
    assert len({n.lower() for n in names}) == len(names), names


def test_thresholds_need_exactly_five_values():
    cfg = copy.deepcopy(core.default_config())
    assert core.thresholds_ok(cfg)
    for key, bad in (("lole_thresholds", [3, 10]), ("cost_thresholds", [[10, 20]] + cfg["cost_thresholds"][1:]),
                     ("clean_thresholds", cfg["clean_thresholds"][:2]),
                     ("lole_thresholds", [3, 10, 25, 50, float("nan")]), ("lole_thresholds", [3, 10, 25, 50, float("inf")])):
        assert not core.thresholds_ok({**cfg, key: bad}), key
    from ptz.server import settings
    assert settings._parse_list("3, 10, 25, 50, 100")[0] == [3, 10, 25, 50, 100]
    for text in ("3, 10", "3, 10, 25, 50, nan", "inf, 1, 2, 3, 4", "a, b, c, d, e", "1, 2, 3, 4, 5, 6"):
        assert settings._parse_list(text)[0] is None, text


def test_simulator_snapshot_keeps_the_plan_of_the_click(game):
    g, tid = game
    snap = core.team_snapshot(g, tid)
    core.set_borrow(g, tid, 4)
    for _ in range(5):
        core.change_build(g, tid, "offwind", 1)            # the team keeps building while the solver runs
    assert core.evaluate(snap, tid, FAKE_SUMMARY)["cost"]["capex_bn"] == 0
    assert core.evaluate(g, tid, FAKE_SUMMARY)["cost"]["capex_bn"] > 0
    assert snap["teams"][tid]["draft"]["build"]["offwind"] == 0 and len(snap["teams"]) == 1


def test_random_actions_keep_the_rules():
    """Fuzzing: many random (also nonsensical) actions in whole games never break token, influence or capacity
    rules (stage results come from a fixed summary, no solver)."""
    import math
    import random
    for seed in range(8):
        rnd = random.Random(seed)
        cfg = copy.deepcopy(core.default_config())
        cfg["seed"] = seed
        g = core.new_game(cfg)
        tids = [core.add_team(g, f"T{i}")[0] for i in range(3)]
        core.start_stage(g)
        for s in range(cfg["stages"]):
            for _ in range(200):
                tid = rnd.choice(tids)
                act = rnd.randrange(6)
                if act == 0:
                    core.change_build(g, tid, rnd.choice(core.NEW_TECHS), rnd.choice([1, 1, 2, -1, -3]))
                elif act == 1:
                    core.set_keep(g, tid, rnd.choice(core.EXISTING), rnd.choice([0, 1e3, 5e3, 1e9, -5, math.nan, math.inf]))
                elif act == 2:
                    core.set_convert(g, tid, rnd.choice([0, 1e3, 1e9, -1]))
                elif act == 3:
                    core.set_borrow(g, tid, rnd.randint(-2, 8))
                elif act == 4:
                    core.buy_influence(g, tid, rnd.choice([1, -1]))
                else:
                    core.set_influence(g, tid, rnd.choice(list(core.INFLUENCE)), rnd.random() < 0.6)
                t, d = g["teams"][tid], g["teams"][tid]["draft"]
                assert core.tokens_left(g, tid) >= 0
                assert t["influence_tokens"] - len(d["influence_new"]) >= 0
                assert all(v >= 0 for v in d["build"].values())
                assert all(0 <= d["keep"][k] <= t["cap"][k] + 1e-6 for k in core.EXISTING)
                assert 0 <= core.effective_convert(g, tid) <= core.max_convert(g, tid) + 1e-6
                assert 0 <= d["borrow"] <= cfg["max_borrow_tokens"]
                assert all(math.isfinite(v) and v >= -1e-6 for v in core.portfolio(g, tid).values())
            core.close_stage(g)
            for tid in tids:
                core.apply_stage_result(g, tid, {**FAKE_SUMMARY, "year": core.stage_years()[s]})
                assert all(v >= -1e-6 for v in g["teams"][tid]["cap"].values())
            core.finish_resolution(g)
            core.next_stage(g)
        assert g["phase"] == "finished"


def test_influence_on_off_is_explicit(game):
    """Two devices of a team pressing "Einsetzen" at the same time: chosen once, not switched back off."""
    g, tid = game
    assert core.set_influence(g, tid, "social", True) is None
    assert core.set_influence(g, tid, "social", True) is None
    assert g["teams"][tid]["draft"]["influence_new"] == ["social"]
    assert core.set_influence(g, tid, "social", False) is None
    assert core.set_influence(g, tid, "social", False) is None
    assert g["teams"][tid]["draft"]["influence_new"] == []
    assert core.set_influence(g, tid, "no_such_card", True) is None and g["teams"][tid]["draft"]["influence_new"] == []
    core.toggle_influence(g, tid, "flex")
    assert g["teams"][tid]["draft"]["influence_new"] == ["flex"]


def test_team_link_code(game):
    g, tid = game
    secret = g["teams"][tid]["secret"]
    assert core.team_code_ok(g, tid, secret)
    for tid_, code in ((tid, secret[:-1]), (tid, ""), ("nope", secret), (tid, "ä" + secret), ("", "")):
        assert not core.team_code_ok(g, tid_, code)


def test_plan_signature_follows_the_plan(game):
    g, tid = game
    sig = core.plan_signature(g, tid)
    core.change_build(g, tid, "onwind", 1)
    assert core.plan_signature(g, tid) != sig
    core.change_build(g, tid, "onwind", -1)
    assert core.plan_signature(g, tid) == sig      # changed back: the simulation is current again


def test_short_team_code(game):
    g, tid = game
    code = core.team_short_code(g, tid)
    assert len(code) == core.CODE_LEN and set(code) <= set(core.CODE_CHARS)
    assert not set(code) & set("0O1I")                       # nothing that is easily mixed up
    pretty = core.format_short_code(code)
    for typed in (code, pretty, pretty.lower(), " " + code[:3] + " " + code[3:] + " "):
        assert core.team_by_short_code(g, typed) == tid, typed
    for typed in ("", "ABC", code[:-1], code + "X", "ÄBC-123", None):
        assert core.team_by_short_code(g, typed) is None, typed
    others = [core.add_team(g, f"T{i}")[0] for i in range(30)]
    codes = [g["teams"][t]["code"] for t in [tid, *others]]
    assert len(set(codes)) == len(codes)                     # unique within the game
    old = others[0]
    del g["teams"][old]["code"]                              # team of a game saved before codes existed
    assert core.team_short_code(g, old) == g["teams"][old]["code"] and core.team_by_short_code(g, g["teams"][old]["code"]) == old


def test_reset_team_access():
    g = core.new_game()
    tid, _ = core.add_team(g, "Team A")
    old_secret, old_code = g["teams"][tid]["secret"], core.team_short_code(g, tid)
    core.reset_team_access(g, tid)
    t = g["teams"][tid]
    assert t["secret"] != old_secret and core.team_short_code(g, tid) != old_code
    assert core.team_by_short_code(g, old_code) is None
    assert core.team_by_short_code(g, core.team_short_code(g, tid)) == tid
    assert not core.team_code_ok(g, tid, old_secret) and core.team_code_ok(g, tid, t["secret"])


def test_builtin_presets_are_valid():
    import yaml
    from ptz.server import settings
    found = settings.builtin_presets()
    assert {k.split(":", 1)[1] for k in found} == set(settings.BUILTIN_LABELS)
    for p in found.values():
        part = yaml.safe_load(p.read_text(encoding="utf-8"))
        cfg = {**core.default_config(), **part}
        assert set(part) <= set(core.default_config()), part
        assert core.thresholds_ok(cfg) and len(cfg["timer_minutes"]) == cfg["stages"]
    assert settings.preset_options()["builtin:1_workshop_90"] == "Workshop 90 Min. (1. Runde)"


def _disp(hours=8760, gaps=()):
    import numpy as np
    import pandas as pd
    d = pd.DataFrame({c: np.full(hours, 10.0) for c in ["onwind", "offwind", "solar_utility", "solar_rooftop"]})
    d["demand"] = 60.0
    d["lost_load"] = 0.0
    for h, v in gaps:
        d.loc[h, "lost_load"] = v
    return d


def test_replay_week_choice():
    from ptz.game import runner
    # gaps decide; starts are whole days
    start, why = runner.replay_week([_disp(gaps=[(5000, 3.0)]), _disp(gaps=[(5010, 2.0)])], None)
    assert why == "gaps" and start % 24 == 0 and start <= 5000 and 5010 < start + 168
    # with a disaster only weeks inside it count, even if there are larger gaps elsewhere
    ev = {"kind": "storm", "start": 2000, "hours": 4 * 168}
    start, why = runner.replay_week([_disp(gaps=[(6000, 9.0), (2300, 1.0)])], ev)
    assert why == "event" and 2000 <= start <= 2000 + 3 * 168 and start <= 2300 < start + 168
    # no gaps at all: the week with the least wind and sun
    d = _disp()
    d.loc[3000:3100, "onwind"] = 0.0
    start, why = runner.replay_week([d], None)
    assert why == "residual" and start <= 3000 and 3100 < start + 168
    # event at the very end of the year: the week still fits
    start, _ = runner.replay_week([_disp()], {"kind": "heat", "start": 8700, "hours": 4 * 168})
    assert start == 8760 - 168


def test_replay_default_teams():
    from ptz.server import replay
    rows = [(f"t{i}", f"T{i}", _disp(gaps=[(100, 5.0)] if i in (2, 4) else [])) for i in range(6)]
    data = {"start": 0, "rows": rows}
    # first and last place, then the teams short of power in that week, in ranking order
    assert replay.default_replay_teams(data) == ["t0", "t2", "t4", "t5"]
    assert replay.default_replay_teams({"start": 0, "rows": rows[:3]}) == ["t0", "t1", "t2"]
    ticker, clock = replay.replay_ticker(data, ["t0", "t2"])
    assert len(ticker) == len(clock) == 169 and "T2" in ticker[100] and "T2 1 h" in ticker[168]


def test_week_buttons_merge_and_order():
    from ptz.game import runner
    d = _disp(gaps=[(8400, 5.0)])
    d["demand"] = 60.0
    d.loc[8380:8420, "demand"] = 90.0            # peak in the same week as the gap
    d.loc[8350:8450, "onwind"] = 0.0             # and the dark doldrums
    for c in ("ror", "curtailment", "battery_discharge", "reserve", "coal", "gas", "gas_new", "other_fossil",
              "h2_turbine", "gas_new_h2"):
        d[c] = 0.0
    d.loc[100:200, "curtailment"] = 3.0
    weeks = runner.week_shortcuts(d, None)
    labels = [w["label"] for w in weeks]
    assert labels[0].startswith("Größte Versorgungslücke")           # problems first
    assert all(w["label"].count(" / ") <= 1 for w in weeks)          # at most two names per button
    starts = [w["start"] for w in weeks]
    assert all(abs(a - b) >= runner.MERGE_HOURS for i, a in enumerate(starts) for b in starts[i + 1:])
    assert not any("Sonne" in w["label"] and "Meiste" in w["label"] for w in weeks)   # "Most sun" is gone
    assert any(w["label"] == "Meiste Abregelung" for w in weeks)
    assert all(w["note"].startswith("ab ") for w in weeks)


def test_facilitator_notes_and_hints():
    from ptz.server import facilitator
    g = core.new_game()
    say, watch = facilitator.notes(g["cfg"], "lobby", 0)
    assert say and not watch
    for s in range(4):
        say, watch = facilitator.notes(g["cfg"], "build", s)
        assert say and watch
    a, _ = core.add_team(g, "A")
    core.add_team(g, "B")
    core.start_stage(g)
    hints = facilitator.live_hints(g)
    assert any(h.startswith("Noch nicht simuliert: A, B") for h in hints)
    assert any(h.startswith("Noch viele Bau-Token übrig") for h in hints)
    g["teams"][a]["ready"] = True                                  # ready teams are left out
    assert any(h == "Noch nicht simuliert: B" for h in facilitator.live_hints(g))


def test_simulation_log_and_restore():
    g = core.new_game()
    tid, _ = core.add_team(g, "A")
    core.start_stage(g)
    team = g["teams"][tid]
    summary = {"lole_hours": 2.0, "co2_mt": 60.0, "clean_share": 75.0}

    def ev(points, eur=60.0):
        return {"points": {"supply": points, "climate": 0, "cost": 0}, "cost": {"eur_per_mwh": eur}}
    core.change_build(g, tid, "onwind", 2)
    core.log_simulation(g, tid, team["draft"], summary, ev(9), 1.0)
    first = core.plan_signature(g, tid)
    tokens_before = team["influence_tokens"]
    core.change_build(g, tid, "onwind", -2)
    core.buy_influence(g, tid, +1)                      # costs build tokens, adds an influence token
    core.log_simulation(g, tid, team["draft"], {**summary, "co2_mt": 50.0}, ev(9), 2.0)
    assert team["influence_tokens"] == tokens_before + 1
    assert core.best_simulation(g, tid) == 2            # same points, less CO2
    assert core.simulation_for_plan(g, tid) == 2

    assert core.restore_simulation(g, tid, 1) is None
    assert core.plan_signature(g, tid) == first and core.simulation_for_plan(g, tid) == 1
    assert team["influence_tokens"] == tokens_before    # the bought token belongs to plan 2
    assert core.restore_simulation(g, tid, 7)           # unknown test: error text

    core.close_stage(g)                                 # closed: no restoring
    assert core.restore_simulation(g, tid, 2)
    core.finish_resolution(g)
    core.start_stage(g)
    assert team["sim_log"] == []                        # a new stage starts without tests


def test_hydrogen_shortage_insight():
    """"Warum?" names missing hydrogen when the converted turbines idle during supply gaps - not when they run flat out."""
    import numpy as np
    import pandas as pd
    from ptz.game import runner, tips
    n = 400
    cols = ["onwind", "offwind", "solar_utility", "solar_rooftop", "demand", "lost_load", "gas_new_h2", "electrolyser",
            "h2_soc", "curtailment"]
    disp = pd.DataFrame({c: np.zeros(n) for c in cols})
    disp["demand"] = 100.0
    disp.loc[200:220, "lost_load"] = 30.0
    disp.loc[100:150, "gas_new_h2"] = 40.0          # hydrogen burnt elsewhere, turbines idle during the gap
    disp.loc[0:99, "electrolyser"] = -20.0
    disp["h2_soc"] = 500.0
    summary = {"year": 2040, "lole_hours": 21, "generation_twh": {}, "served_twh": 900, "h2_import_twh": 0.0}
    lines = tips.why_lines(summary, disp, {"gas_new_h2": 40000.0})
    assert any("Es fehlte Wasserstoff" in x for x, _ in lines)
    assert runner.h2_balance(summary, disp)["made"] > 0

    disp.loc[200:220, "gas_new_h2"] = 40.0          # turbines at full power during the gap: not a fuel problem
    assert not any("Es fehlte Wasserstoff" in x for x, _ in tips.why_lines(summary, disp, {"gas_new_h2": 40000.0}))
    no_h2 = disp.drop(columns=["gas_new_h2", "h2_soc"])
    assert runner.h2_balance(summary, no_h2) is None


def test_electrolysis_can_use_own_new_plants():
    """Electrolysers may use what the team's new wind and solar plants produce (supply contract), not only surplus."""
    g = core.new_game()
    tid, _ = core.add_team(g, "A")
    core.start_stage(g)
    core.change_build(g, tid, "onwind", 2)
    new = core.new_renewables(g, tid)
    assert new["onwind"] > 0 and new["offwind"] == 0 and new["solar_utility"] == 0   # the start fleet does not count
    assert core.engine_args(g, tid)["ppa_mw"] == new

    cap = {**model.fixed_capacities(2030), "onwind": 20000, "gas": 60000, "h2_package": 5000,
           "h2_storage": 5e6, "gas_new_h2": 5000, "trade": 0}
    plain = model.simulate(cap, 2030, 2008)["summary"]["electrolyser_twh"]
    ppa = model.simulate(cap, 2030, 2008, ppa_mw={"onwind": 20000})["summary"]["electrolyser_twh"]
    assert ppa > plain + 1


def test_last_stage_cards_blocked(game):
    """Cards without any effect in the last stage cannot be played there; policy cards still can."""
    g, tid = game
    t = g["teams"][tid]
    assert core.set_influence(g, tid, "h2_grid", True) is None          # stage 1: fine
    core.set_influence(g, tid, "h2_grid", False)
    g["stage"] = 3
    core.reset_draft(g, tid)
    t["influence_tokens"] = 4
    for key in ("h2_demo", "h2_grid", "grid_eu", "innovation"):
        assert core.set_influence(g, tid, key, True)                    # refused with a reason
        assert key not in t["draft"]["influence_new"]
    for key in ("social", "resilience", "flex"):
        assert core.set_influence(g, tid, key, True) is None
    assert [k for _, _, keys in core.INFLUENCE_GROUPS for k in keys if k == "flex"] == ["flex"]
    assert "flex" in core.INFLUENCE_GROUPS[0][2]                          # flexible demand is a policy card now


def test_backlash_last_stage_halves_plan(game):
    """Protests are drawn when the stage closes; in the last stage they stop half of what was planned (not built,
    not paid), earlier they block the technology for the next stage. No point deductions any more."""
    g, tid = game
    t = g["teams"][tid]
    g["cfg"]["backlash_rates_new"] = {k: (1.0 if k == "moderate" else 0.0) for k in g["cfg"]["backlash_rates_new"]}
    g["cfg"]["backlash_rates_existing"] = {k: 0.0 for k in g["cfg"]["backlash_rates_existing"]}
    g["stage"] = 3
    core.reset_draft(g, tid)
    core.change_build(g, tid, "onwind", 4)          # moderate risk -> certain protest with these rates
    core.change_build(g, tid, "battery", 2)         # no risk
    assert core.backlash_probability(g, tid, "onwind") == 1.0 and core.backlash_probability(g, tid, "battery") == 0
    planned = core.portfolio(g, tid)["onwind"]      # the simulator (build phase) knows nothing about protests
    per = core.mw_per_token(t, "onwind", 2045, g["cfg"])
    core.close_stage(g)
    assert t["draft"]["backlash"] == ["onwind"]
    cap = core.portfolio(g, tid)
    assert abs((planned - cap["onwind"]) - 2 * per) < 1
    inv = next(i for i in core.stage_investments(g, tid) if i["tech"] == "onwind")
    assert abs(inv["mw"] - 2 * per) < 1             # only the built half is paid
    rec = core.apply_stage_result(g, tid, FAKE_SUMMARY)
    assert rec["penalty"] == 0 and t["penalty"] == 0 and abs(rec["backlash_cut_mw"]["onwind"] - 2 * per) < 1
    assert core.draw_backlash(g, tid) == ["onwind"]   # reproducible


def test_plan_not_counted_twice_after_booking(game):
    """After a stage is booked (results, and for good after the last stage) the draft is still there: the plan view
    must show the booked result, not the result plus the plan again, and the start of the stage stays the start."""
    g, tid = game
    t = g["teams"][tid]
    g["cfg"]["backlash_rates_new"] = {k: (1.0 if k == "moderate" else 0.0) for k in g["cfg"]["backlash_rates_new"]}
    g["cfg"]["backlash_rates_existing"] = {k: 0.0 for k in g["cfg"]["backlash_rates_existing"]}
    for stage in (0, 3):
        g["stage"] = stage
        core.start_stage(g)
        t["blocked"] = []                                # the protest of stage 1 would block onshore wind
        core.change_build(g, tid, "onwind", 4)          # certain protest; in the last stage half is not built
        core.change_build(g, tid, "battery", 2)
        if stage == 0:
            assert core.set_influence(g, tid, "flex", True) is None   # works from this stage, not before
        assert t["draft"]["build"]["onwind"] == 4
        start = core.stage_start_cap(g, tid)
        core.close_stage(g)
        planned = core.portfolio(g, tid)                 # with the cut of the last stage
        rec = core.apply_stage_result(g, tid, FAKE_SUMMARY)
        core.finish_resolution(g)
        for phase in ("results", "finished"):
            g["phase"] = phase
            after = core.portfolio(g, tid)
            for k in ("onwind", "battery", "flex_shift"):
                assert after[k] == pytest.approx(planned[k]) and after[k] == pytest.approx(rec["cap"][k], abs=0.1)
                assert core.stage_start_cap(g, tid)[k] == pytest.approx(start[k])
            assert core.plan_view(g, tid)["cap"]["onwind"] < t["cap"]["onwind"]   # the view starts from before
        g["phase"] = "results"
    core.next_stage(g)                                     # last stage: game over, the view stays
    assert g["phase"] == "finished" and core.portfolio(g, tid)["onwind"] == pytest.approx(planned["onwind"])
    g["stage"] = 1
    core.start_stage(g)                                    # a new stage starts from the booked capacities
    assert "stage_start" not in t and core.stage_start_cap(g, tid)["onwind"] > start["onwind"]


def test_cost_parts_add_up(game):
    g, tid = game
    ev = core.evaluate(g, tid, FAKE_SUMMARY)
    parts = core.cost_parts(FAKE_SUMMARY, ev["cost"])
    assert abs(sum(parts.values()) - ev["cost"]["total_bn"]) < 1e-6


def test_only_used_credit_costs_money(game):
    """Credit tokens that were taken but not used cost nothing and are given back when the stage is closed."""
    g, tid = game
    d = g["teams"][tid]["draft"]
    base = g["cfg"]["build_tokens"][0]
    assert core.set_borrow(g, tid, 3) is None
    core.change_build(g, tid, "onwind", base)
    assert core.credit_used(g, tid) == 0 and core.tokens_left(g, tid) == 3
    assert core.evaluate(g, tid, FAKE_SUMMARY)["cost"]["borrow_bn"] == 0
    assert core.draft_summary(g, tid)["tokens_left"] == 0       # unused credit is no leftover build token
    core.change_build(g, tid, "onwind", 2)
    assert core.credit_used(g, tid) == 2 and core.evaluate(g, tid, FAKE_SUMMARY)["cost"]["borrow_bn"] > 0
    core.close_stage(g)
    assert d["borrow"] == 2 and core.tokens_left(g, tid) == 0


def test_conversion_stays_at_full(game):
    """Converting all new gas turbines still means all after turbines are added or taken back; a part stays a part."""
    g, tid = game
    t = g["teams"][tid]
    t["influence_used"], t["h2_unlocked_from"], g["stage"] = {"h2_grid": 0}, 1, 1
    core.start_stage(g)
    core.change_build(g, tid, "gas_new", 1)
    assert core.unconverted_mw(g, tid) == pytest.approx(core.max_convert(g, tid))
    core.set_convert(g, tid, core.max_convert(g, tid) - 40)     # the slider only has steps of 0.1 GW
    assert core.converts_all(g, tid) and core.unconverted_mw(g, tid) == 0
    core.change_build(g, tid, "gas_new", 2)
    assert t["draft"]["convert_mw"] == pytest.approx(core.max_convert(g, tid)) and core.unconverted_mw(g, tid) == 0
    core.change_build(g, tid, "gas_new", -1)
    assert t["draft"]["convert_mw"] == pytest.approx(core.max_convert(g, tid))
    core.set_convert(g, tid, 5000)
    core.change_build(g, tid, "gas_new", 1)
    assert t["draft"]["convert_mw"] == 5000 and core.unconverted_mw(g, tid) > 1000


def test_pv_existing_share(game):
    g, tid = game
    cap = core.portfolio(g, tid)
    assert core.old_pv_share(g, tid, 0, cap)["solar_utility"] == pytest.approx(1.0)
    core.change_build(g, tid, "solar_utility", 5)
    share = core.old_pv_share(g, tid, 0, core.portfolio(g, tid))
    assert 0 < share["solar_utility"] < 1 and share["solar_rooftop"] == pytest.approx(1.0)
