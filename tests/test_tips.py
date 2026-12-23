# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tips: the lever named in 24 situations from real games (tip_cases.json). For each of them every single decision was
calculated with the model; LEVERS holds what really helps there (see ptz/game/tips.py)."""
import json
import re
from pathlib import Path

import pytest

from ptz import i18n
from ptz.game import core, tips

CASES = json.loads((Path(__file__).parent / "tip_cases.json").read_text(encoding="utf-8"))
LEVERS = ["share/wind_sun", "co2/wind_sun", "co2/wind_sun", "co2/wind_sun", "cost/solar_wind", "cost/solar_wind",
          "cost/solar_wind", "cost/solar_wind", "cost/coal", "share/wind", "share/wind_sun", "share/wind_sun",
          "share/wind_sun", "share/wind_sun", "co2/wind_sun", "share/wind_sun", "cost/solar_wind", "co2/old_gas",
          "co2/old_gas", "cost/solar_wind",
          "cost/solar_wind", "cost/solar_wind", "cost/solar_wind", "reliability/h2_missing"]   # last: without hourly values
GERMAN = re.compile(r"[äöüÄÖÜß]|\b(und|der|die|das|euch|eure|mehr|Wind an Land)\b")


def _ev(c, **points):
    return {"points": {**c["points"], **points}, "clean_detail": c["clean_detail"], "cost": {}}


@pytest.mark.parametrize("i", range(len(CASES)))
def test_lever_that_really_helps(i):
    c = CASES[i]
    assert "/".join(tips.main_lever(c["summary"], _ev(c), c["cap"], c["ctx"])) == LEVERS[i]


def test_convert_only_with_much_wind_and_sun():
    """Converting turbines that run all the time leads to huge gaps: never the tip below 60 % wind and sun."""
    c = CASES[2]                                      # 42 % wind and sun, turbines on natural gas, hydrogen card
    assert "Umrüsten auf Wasserstoff hilft erst" in tips.main_tip(c["summary"], _ev(c), c["cap"], c["ctx"])
    s = {**CASES[18]["summary"], "generation_twh": {**CASES[18]["summary"]["generation_twh"], "gas": 0.0, "gas_new": 50.0}}
    ev = {"points": {"reliability": 5, "clean": 3, "cost": 5}, "clean_detail": {"share": 5, "co2": 3}, "cost": {}}
    lever = lambda **ctx: tips.main_lever(s, ev, {}, {"last": False, **ctx})[1]   # noqa: E731
    assert lever(h2_grid=True) == "convert" and lever() == "h2_card"
    assert lever(h2_pending=True) == "wind_sun" and lever(last=True) == "wind_sun"     # card chosen / too late


def test_supply_tip_by_length_of_the_gap():
    """Storage bridges a few hours; longer gaps need plants that run without wind and sun."""
    import numpy as np
    import pandas as pd
    c = CASES[4]
    for hours, lever, word in ((4, "storage", "Speicher"), (12, "plants", "12 Stunden")):
        ll = np.zeros(400)
        ll[100:100 + hours] = 5.0
        disp = pd.DataFrame({"lost_load": ll})
        s = {**c["summary"], "lole_hours": hours}
        assert tips.main_lever(s, _ev(c, reliability=2), {}, {}, disp) == ("reliability", lever)
        assert word in tips.main_tip(s, _ev(c, reliability=2), {}, {}, disp)


def test_no_tip_for_blocked_onshore_wind():
    """Onshore wind was blocked after protests: the tip names offshore wind, with both blocked batteries."""
    c = CASES[21]
    assert c["ctx"]["blocked"] == ["onwind"]
    t = tips.main_tip(c["summary"], _ev(c), c["cap"], c["ctx"])
    assert "in der nächsten Stufe gesperrt" in t and "An Land ist er am günstigsten" not in t
    for build in ({}, {"solar_utility": 3}):
        lever = lambda *b: tips.main_lever(c["summary"], _ev(c), c["cap"], {**c["ctx"], "build": build, "blocked": b})[1]   # noqa: B023,E731
        assert lever("onwind", "offwind") == "battery" and lever() == ("solar_wind" if build else "wind_battery")
    t = tips.main_tip(c["summary"], _ev(c), c["cap"], {**c["ctx"], "build": {}})
    assert "Wind auf See und Batterien" in t and "**Wind an Land" not in t


def test_tip_depends_on_the_mix_of_wind_and_sun():
    """Cheapest with about 25-35 % solar: above more wind, below more ground-mounted PV, in between both."""
    c = CASES[20]
    def lever(solar, **build):
        s = {**c["summary"], "generation_twh": {**c["summary"]["generation_twh"], "onwind": 200.0, "offwind": 100.0,
                                                "solar_utility": 300 * solar / (1 - solar), "solar_rooftop": 0.0}}
        return tips.main_lever(s, _ev(c), c["cap"], {**c["ctx"], "blocked": [], "build": build})[1]
    assert lever(.45, solar_utility=3) == "solar_wind" and lever(.45, onwind=3) in ("wind", "wind_battery")
    assert lever(.30, solar_utility=3) == "mix" and lever(.30, solar_rooftop=1) == "rooftop"
    assert lever(.20, onwind=3) == "solar"


def test_hydrogen_store_too_small_or_too_little_hydrogen():
    """The store was full before the gap: a bigger one helps; never full: more hydrogen."""
    import numpy as np
    import pandas as pd
    c = CASES[23]
    ll, soc = np.zeros(2000), np.linspace(c["cap"]["h2_storage"] / 1e3, 0, 2000)
    ll[1900:1905] = 50.0
    for f, lever in ((1.0, "h2_store"), (0.6, "h2_missing")):
        disp = pd.DataFrame({"lost_load": ll, "h2_soc": f * soc, "gas_new_h2": np.zeros(2000)})
        assert tips.main_lever(c["summary"], _ev(c), c["cap"], c["ctx"], disp) == ("reliability", lever)


def test_lost_power_is_shown_from_five_percent():
    """Lost wind and solar power has its own line from 5 %, whatever the hydrogen line says."""
    shown = 0
    for c in CASES:
        curt = c["summary"]["curtailment_twh"]
        share = curt / (core.wind_solar_twh(c["summary"]) + curt)
        lines = [x for x, _ in tips.why_lines(c["summary"], None, c["cap"])]
        assert any("verloren" in x for x in lines) == (share >= 0.05)
        shown += share >= 0.05 and any("H₂-Turbinen" in x and "verloren" not in x and "deckten" not in x for x in lines)
    assert shown        # both lines together happen


def test_tips_name_no_amount_and_exist_in_english():
    """The tip names the lever, not how much of it; every text has bold parts and an English version."""
    for lang in ("de", "en"):
        tok = i18n.force_lang(lang)
        try:
            for c in CASES:
                t = tips.main_tip(c["summary"], _ev(c), c["cap"], c["ctx"])
                assert "**" in t and not re.search(r"\d+ (GW|Token|token)", t), t
                if lang == "en":
                    assert not GERMAN.search(t), t
        finally:
            i18n.reset_lang(tok)


def test_idle_hydrogen_turbines_are_explained():
    c = CASES[17]                                     # old gas runs first, the converted turbines hardly run
    text = " ".join(x for x, _ in tips.why_lines(c["summary"], None, c["cap"]))
    assert "H₂-Turbinen liefen kaum" in text and "alte Gaskraftwerke" in text
    assert "H₂-Turbinen sind Reserve" in " ".join(x for x, _ in tips.why_lines(CASES[19]["summary"], None, CASES[19]["cap"]))


def test_cards_in_effect():
    """A card played in this stage helps from the next one: results may advise converting, the simulator not yet."""
    g = core.new_game()
    tid, _ = core.add_team(g, "A")
    core.start_stage(g)
    core.set_influence(g, tid, "h2_grid", True)
    ctx = core.tip_context(g, tid)
    assert not ctx["h2_grid"] and ctx["h2_pending"]
    g["teams"][tid]["influence_used"]["h2_grid"] = 0
    g["luck"][0] = {"weather_year": 2009, "weather_level": "extreme"}
    ctx = core.tip_context(g, tid, 0, real=True)
    assert ctx["h2_grid"] and not ctx["h2_pending"] and ctx["weather"] == "extreme"
