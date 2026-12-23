# Zero45 – Background for the game master

Model, data, design decisions and answers to typical questions · as of {{ date }}

<p class="small">Game idea based on “Path to Zero” by Jesse D. Jenkins and the Princeton ZERO Lab · Zero45 is an independent adaptation · Free software (GPL-2.0-or-later) · Learning game, not a forecast</p>

<div class="box note" markdown="1">
**In one sentence:** Teams build a German electricity system in {{ n_stages }} stages ({% for s in stages %}{{ s.year }}{% if not loop.last %}, {% endif %}{% endfor %}); each stage is calculated with a real electricity market model (PyPSA, solver HiGHS) for all 8,760 hours of a year and scored on security of supply, climate protection (CO₂-free share and CO₂ emissions) and costs. **Guiding principle:** the numbers come from official sources (TYNDP 2024, Federal Network Agency BNetzA, Grid Development Plan NEP, PyPSA technology-data); wherever the game simplifies, this is documented. All game numbers in this document come from the game's default settings.
</div>

<div class="cols" markdown="1">

1. Game flow and points
2. Tokens, influence, chance
3. The model
4. Technologies and existing fleet
5. Neighbouring countries, flexibility, hydrogen
6. Costs and CO₂
7. Data sources
8. Calibration and comparison with studies
9. Simplifications and limits
10. Questions and answers
11. Technology, the game day and security

</div>

## 1. Game flow and points

Each stage: **Build** (spend build tokens, keep/retire old power plants, use influence tokens) → **Test** in the simulator ({{ sims }}× per stage, normal year, no chance; from the second test with a comparison to the previous one) → **Mark as ready** (can be changed until the game master closes the phase; notice at 2 minutes left) → **Simulate the year** with shared chance for all teams → **Points** with a 💡 tip (what cost the most points, what changes in the next stage). Afterwards learning effects and protests per team (in the last stage a protest stops {{ backlash_cut }} % of what was planned).

For the room there is a separate **projector view**: at the start of each stage what is new and which targets apply, in large print; after the calculation a pop-up with the random events, the ranking and charts; optionally the disaster week in fast motion; at the end the podium and a **debrief** (each team's path over the stages incl. the share of wind and sun, what build tokens and money were spent on, key decisions, questions for the discussion). After “End game & award ceremony” every team device shows this debrief too (tab “Final standings”) – with **print / save as PDF** and **all results as Excel**. The game master page also shows a **“Facilitation”** box with things to say, typical mistakes and live hints.

| Goal | Measure | Rationale |
|---|---|---|
| Security of supply | Hours with a supply gap (> 100 MW missing) | German reliability standard: 2.77 h/year (BNetzA). |
| Climate protection | The worse of two values: (1) CO₂-free share = (demand + exports − imports − fossil generation) ÷ demand, max. 100 %; (2) CO₂ emissions in Germany in Mt/year | (1) Official Renewable Energy Act (EEG) logic: exported green power counts, imports do not – legal target 80 % in 2030. (2) Net-zero logic of the Climate Protection Act: tonnes, territorial, exports offset nothing. Together they close both loopholes (export credit, shifting to imports). 5 points = political target reached. |
| Affordability | System costs per MWh of demand (excl. grids, taxes, levies) | Calibrated with bots; good teams can beat the official path (66–78 €/MWh). |

<div class="thr" markdown="1">

| Thresholds for 5 / 4 / 3 / 2 / 1 pts | Gap at most (h) | CO₂-free at least (%) | CO₂ at most (Mt) | Costs at most (€/MWh) |
|---|---|---|---|---|
{% for s in stages %}| Stage {{ s.no }} ({{ s.year }}) | {% if loop.first %}{{ lole | join(" / ") }}{% else %}same{% endif %} | {{ s.clean | join(" / ") }} | {{ s.co2 | join(" / ") }} | {{ s.cost | join(" / ") }} |
{% endfor %}

</div>

<p class="small"><b>Anchors of the CO₂ thresholds (5 points):</b> 2030 Climate Protection Act, annex 2a – energy sector 108 Mt (incl. district heating, refineries; electricity roughly 70 Mt, own estimate); 2035 G7 pledge Elmau 2022 “fully or predominantly decarbonized power sector” (not quantified – set in the game so that it is reachable with the game's means); 2040 coal exit 2038 and end of new allowances in the EU emissions trading system around 2039/40 (reform under way); 2045 net greenhouse-gas neutrality (waste incineration alone ~5 Mt). The share thresholds after 2030 rise to {{ stages[-1].clean_goal }} % in 2045: the legal target is then climate neutrality (tonnes), the EEG names a fully renewable power supply in the long run. The share rewards own green power over imports and prevents a team from “outsourcing” its CO₂ through imports. Deliberately not 100 %: otherwise a narrow export surplus would decide the points. The lower tiers are deliberately wide (half the way also earns points), and the cost thresholds are set so that simple strategies also get points – otherwise the teams hardly differ from 2040 on, which is frustrating.</p>

At most 15 points per stage, {{ max_points }} in the game. Tie: less CO₂ wins. Last stage: a protest stops {{ backlash_cut }} % of what was planned for that technology in this stage (otherwise everything would be built carelessly at the end). It costs no points directly, but the capacity is missing in the result.

## 2. Tokens, influence, chance

| Element | Value | Rationale |
|---|---|---|
| Build tokens | 1 token = €{{ token_bn }} bn; {{ tokens }} per stage; unused ones expire | More at the beginning, like the real need: EEG expansion path wind+PV ≈ €204 / 157 / 120 / 74 bn (own estimate from EEG expansion targets and technology costs). Early plants work in all stages – front-loading gave ~6 points more in bot tests than the same tokens late. |
| Credit tokens | up to {{ borrow }} per stage, +{{ borrow_pct }} % costs (only for those used) | Financing surcharge for “more now”. Unused credit tokens cost nothing. |
| Influence tokens | {{ influence_start }} at the start; more for {{ influence_price }} build tokens each (counts as programme costs, annuity over 20 years); each measure once | As in the original game (1 budget token = 2 build tokens). |

| Measure | Effect | from |
|---|---|---|
| Climate resilience | effect of disasters halved | this stage |
| Accelerated innovation | double learning rate of own construction projects | this stage |
| Acceptance & participation | protest risk halved | this stage |
| Hydrogen demonstration programme | own green hydrogen: unlocks electrolysis, H₂ storage and H₂ conversion (electrolysis only with this card) | next stage |
| Hydrogen grid & imports | pipeline hydrogen for converted gas turbines: {% for h in h2_import %}{{ h.year }}: {{ h.gw }} GW at {{ h.price }} €/MWh H₂{% if not loop.last %}, {% endif %}{% endfor %} (≈ {% for h in h2_import %}{{ h.el }}{% if not loop.last %} / {% endif %}{% endfor %} GW electricity); unlocks H₂ storage and conversion, no electrolysis | next stage |
| European grid expansion | +10 GW interconnectors | next stage |
| Flexible demand | load shifting {{ flex_shift }} GW (within a day) + demand response {{ flex_shed }} GW ({{ flex_price }} €/MWh, max. {{ flex_hours }} full-load hours) ; policy (tariffs, rules) instead of a building project | this stage |

Infrastructure cards (hydrogen, grid expansion) need building time and are therefore blocked in the last stage – as is “Accelerated innovation”, which only lowers later building costs. On the influence page the cards are in two columns: *Policy & society · takes effect from this stage* and *Infrastructure · takes effect from the next stage*.

**Chance (shared by all teams of a stage).** Weather year: normal 2008 ({{ weather.normal }} %), difficult 1995 ({{ weather.hard }} %, less wind, largest two-week deficit), extreme winter 2009 ({{ weather.extreme }} %, highest peak and residual load; roughly every 10–20 years). The simulator always calculates 2008. Demand: ±{{ demand_sd }} % standard deviation (limited to ±10 %). Disasters: probability {{ disaster }} % per stage; storm/flood {{ disaster_types.storm }} % (each technology hit separately with {{ storm_hit }} % → half output for 4 weeks), cold dark doldrums {{ disaster_types.dunkelflaute }} % (2 weeks Nov–Feb: wind 30 %, PV 50 %, demand +5 %), heat & drought {{ disaster_types.heat }} % (4 weeks Jun–Sep: gas/coal/biomass/oil 80 %, run-of-river 60 %, demand +3 %). Pumped hydro, waste and imports are not affected.

**Team-specific.** Protest: new technologies per token none/low/moderate/high = {{ backlash_new }} %; kept old power plants once per stage {{ backlash_old }} %. New technology: what is built keeps running, building blocked for one stage. Old power plant: completely and permanently retired in the next stage. Risks: onshore wind, ground-mounted PV, new gas turbines moderate; coal high; rooftop PV, batteries, run-of-river none. Learning effects: per token built on average −{{ learning }} % costs (random, spread ±{{ learning_sd }} %), double with innovation – on top of the cost trend of the data.

## 3. The model

- **Type:** linear optimisation model (PyPSA, solver HiGHS) for Germany as one network node, 8,760 hours, perfect foresight over the year, cyclic storage (end of year = start of year). The teams set the capacities; the model only decides the cost-minimal dispatch hour by hour.
- **Objective:** minimal operating costs (fuel, CO₂, variable costs, imports − exports) plus unserved power at 10,000 €/MWh (value of lost load).
- **Supply gaps:** the model minimises the missing energy. A tiebreak (a gap in high-demand hours is 1 % “cheaper”) puts remaining gaps into the peak hours so that the number of hours is unambiguous. An hour counts from 100 MW missing. Because of perfect foresight and no plant outages, the number is rather a lower bound.
- **Demand:** net consumption excluding electrolysis 560/760/875/925 TWh, plus grid losses and power plant own consumption (+7/6.5/6/6 %) → {% for s in stages %}{{ s.demand }}{% if not loop.last %} / {% endif %}{% endfor %} TWh; peak load in the normal year {% for s in stages %}{{ s.peak }}{% if not loop.last %} / {% endif %}{% endfor %} GW (about +20 % in the extreme winter 2009).
- **Computing time:** 10–20 s per team and year; up to ~1.2 GB of memory per calculation; in parallel by cores and free memory. The **System check** on the game master page measures it on your own computer.

## 4. Technologies and existing fleet

**Buildable** (costs {{ stages[0].year }}, falling until 2045)

| Technology | Invest | per token | Capacity factor | Assumptions |
|---|---:|---:|---:|---|
| {{ techs.onwind.name }} | {{ techs.onwind.invest }} €/kW | ~{{ techs.onwind.per_token }} GW | {{ techs.onwind.cf }} % | 30 years; PECD profile of the stage |
| {{ techs.offwind.name }} | {{ techs.offwind.invest }} €/kW | ~{{ techs.offwind.per_token }} GW | {{ techs.offwind.cf }} % | incl. ~30 % grid connection; ×0.85 for wake losses in wind farm clusters (IWES) |
| {{ techs.solar_utility.name }} | {{ techs.solar_utility.invest }} €/kW | ~{{ techs.solar_utility.per_token }} GW | {{ techs.solar_utility.cf }} % | PECD profile ×1.10 (orientation, Fraunhofer ISE), 40 years |
| {{ techs.solar_rooftop.name }} | {{ techs.solar_rooftop.invest }} €/kW | ~{{ techs.solar_rooftop.per_token }} GW | {{ techs.solar_rooftop.cf }} % | no protest risk |
| {{ techs.battery.name }} | {{ techs.battery.invest }} €/kW | ~{{ techs.battery.per_token }} GW | – | energy for 4 h at full power, 92 % efficiency (charge + discharge), 20 years |
| {{ techs.h2_package.name }} | {{ techs.h2_package.invest }} €/kW | ~{{ techs.h2_package.per_token }} GW | depends on wind & sun | 62–68 % efficiency, 25 years |
| {{ techs.h2_storage.name }} | {{ techs.h2_storage.invest }} €/kWh | ~{{ techs.h2_storage.per_token }} TWh H₂ | – | 100 years; charging/discharging power not limited |
| {{ techs.gas_new.name }} | {{ techs.gas_new.invest }} €/kW | ~{{ techs.gas_new.per_token }} GW | controllable | OCGT 41 %; conversion to H₂ +120 €/kW |
| {{ techs.biomass_flex.name }} | {{ techs.biomass_flex.invest }} €/kW | ~{{ techs.biomass_flex.per_token }} GW | controllable | more power for the same energy ({{ biomass_twh }} TWh), max. 3× the biomass kept |

**Existing fleet** (BNetzA power plant list, 26 June 2026). Keep or retire (permanently): coal {{ start.coal }} GW (legal maximum {% for s in stages %}{{ s.coal }}{% if not loop.last %} / {% endif %}{% endfor %} GW; fleet block: at least 15 % output, ramp 40 %/h), gas {{ start.gas }} GW (efficiency 50 %), biomass {{ start.biomass }} GW ({{ biomass_twh }} TWh/year). Run-of-river {{ start.ror }} GW always runs. Old wind and PV plants age away: onshore wind {{ start.onwind_old }} GW ({{ onwind_left }} % left in 2045; weaker profile, avg. ~20 %), offshore {{ start.offwind_old }} GW (avg. ~34 %), PV {{ pv_start }} GW (~65 % left in 2045). Fixed plants with a schedule: pumped hydro 9.9 GW (6 h, 77 % round trip), old large batteries 3.7 GW (1 h, gone by 2045), waste 1.9 GW (always running, half renewable), oil & other 4.8 GW (gone from 2040), reserve {{ stages[0].reserve }} → {{ stages[-1].reserve }} GW (500 €/MWh, emergencies only), interconnectors 25/28/32/35 GW.

## 5. Neighbouring countries, flexibility, hydrogen

**Neighbouring market (imports/exports).** The 12 neighbouring bidding zones (AT, BE, CH, CZ, DK-E/W, FR, LU, NL, NO-South, PL, SE4) form a synthetic market: TYNDP demand, own PECD weather (same weather year → correlated dark doldrums), wind/PV shares from the EU mix TYNDP NT+, nuclear/hydro/bio as a constant block. From this an hourly “fossil need” F(t). *Imports:* available is the neighbours' spare plant capacity (1.05 × max F − F(t)); price and CO₂ rise with scarcity: surplus 10 €/MWh CO₂-free → CCGT costs → gas turbine → 300 €/MWh; +12 €/MWh fee. *Exports:* the neighbours buy what replaces their fossil plants (market price − 5 €), plus up to 8 GW of surplus at any time at 2 €/MWh (saving hydro, electrolysis, heat). *Storage abroad:* 0.5 TWh, 85 % each way: takes German surplus and returns it later at the import price; shares the line. *Calibration:* the 2030 starting fleet imports ~75 TWh (2024: 67 TWh); the TYNDP fleet 2030 exports 49 TWh (TYNDP: 54).

**Flexible demand (only with an influence token, works from the stage in which the card is played).** Load shifting = a lossless storage with energy for 4 h that must balance within each day (e.g. evening → midday). Demand response = industry cuts back from {{ flex_price }} €/MWh, max. {{ flex_hours }} full-load hours. Values deliberately below NEP/TYNDP (there 14–28 GW explicitly plus flexible households).

**Hydrogen.** Three building blocks, expandable separately: electrolysis (GW; in each hour it may use the power of the team's own newly built wind and solar plants – like a supply contract under the EU rules for green hydrogen: same hour, additional plants – or the German green-power surplus, whichever is larger; the rest of the demand is then covered by other plants or imports) → salt cavern (TWh H₂) → converted gas turbines (41 %, afterwards hydrogen only, no natural gas). Round trip ~25–28 %. Conversion is only possible when electrolysis and storage are built or planned; the interface shows the reach (“lasts X days at full load”) and warns when a building block is missing. The storage is expanded separately because a fixed coupling to electrolysis would be far too small for a long-term reserve. In addition there is the influence card “Hydrogen grid & imports”. Climate neutrality can be reached with either of the two hydrogen cards, and with more lines to other countries even without them (section 8). The two hydrogen cards have separate roles: demonstration programme = electrolysis, storage, conversion; grid = storage, conversion, imports. Own electrolysis plus imports costs two tokens.

**Firm capacity (display).** “Firm” counts only controllable plants (gas, H₂ turbines, coal, biomass, oil, reserve; run-of-river half, waste partly). Storage & flexible demand and interconnectors are separate lines below. Three buffers: “power plants only” (grey, valid for multi-day lulls), “with storage & flex” (traffic light: green from +10 %, yellow from 0 %, covers the evening peak) and “with storage, flex & interconnectors” (stricter: green from +30 %, yellow from +15 %, because imports are missing in a Europe-wide lull). Checked with test runs for 2040 (portfolio with lots of storage, gas varied): “+ storage & flex” +5 % → difficult year 0 gap hours, extreme winter 6; +15 % → 0 and 1. Interconnectors add about 20 percentage points. Gas turbines converted to hydrogen only count as far as imports and a full storage can supply them for two weeks (convention: length of the cold dark doldrums in the game). Display only – scoring is hourly in the model.

## 6. Costs and CO₂

- **Explanations after every stage** (results and simulator): a 💡 tip names what costs the most points and the lever that helps most – without amounts. The levers were checked with the model (December 2026: 24 situations from real games, every single decision calculated again): retiring coal always lowers CO₂ and costs; if wind and sun cover less than about 60 % of demand, more of them helps most, above that retiring half of the old gas plants mostly saves 8 to 15 times as much CO₂ as one more token of wind; converting to hydrogen with little wind and sun leads to large gaps; onshore wind always lowers the costs, rooftop PV only without surplus; the cheapest mix has about 25–35 % solar in the electricity from wind and sun (real teams had 43–54 % so far, where more wind instead of solar helps). In addition the “Why?” lines (tightest hour or largest gap, electricity mix, lost wind and solar power from 5 % and, if there is something to say, one about hydrogen) and the chart “Cost breakdown” (investment for new plants only, upkeep for all plants, fuel, CO₂ price, imports minus exports, hydrogen imports, programmes, credit in €/MWh).
- **Costs per stage** = annuities of all investments so far (5 % real, over the lifetime; they count in all later stages) + upkeep + fuel, CO₂, variable costs + imports − exports + credit surcharge + influence programmes, divided by the actual demand of the year. Existing plants only with upkeep (capital is “sunk”).
- **Unserved power** (damage of 10,000 €/MWh in the model) does not count for the cost points and is not shown to the teams – otherwise a gap would cost twice (supply 0 and costs 0); in tests a single difficult stage fell from 10–12 to 3 points that way. It cannot be exploited: doing without firm capacity saves only 1–2 €/MWh but loses up to 5 supply points.
- **Prices** in euros of 2025 (no inflation). Fuel/CO₂ according to TYNDP 2024 (IEA WEO 2022 APS): CO₂ {% for s in stages %}{{ s.co2_price }}{% if not loop.last %} / {% endif %}{% endfor %} €/t; natural gas 26.7 → 22.7 €/MWh<sub>th</sub>.
- **CO₂ emissions** only in Germany (territorial, as in the Climate Protection Act); factors TYNDP (gas 0.205, hard coal 0.338, lignite 0.364 t/MWh<sub>th</sub>); waste 0.5 t/MWh<sub>el</sub>. CO₂ of imports is shown, but does not count.
- **CO₂ per kWh** (display): emissions ÷ demand as published by the German Environment Agency UBA (2024: 353 g/kWh, preliminary; 2025 estimated 344 g/kWh) – imports as zero; additionally a second value “with import CO₂”.
- **Two logics for imports:** for the share, imports count as non-renewable (EEG statistics); for emissions, as emission-free (territorial). Net zero (Climate Protection Act) counts tonnes in Germany; exports offset nothing.

## 7. Data sources

| Area | Source | Processing |
|---|---|---|
| Wind/PV hourly | ENTSO-E PECD 3.1 (TYNDP 2024), DE00, climate years 1995/2008/2009, target years 2030/2040 | Stages 2030/35 use 2030, 2040/45 use 2040; corrections see section 4 |
| Demand hourly | TYNDP 2024 demand profiles (NT 2030, NT 2040, Distributed Energy 2050) | Only the shape; scaled to the annual values (normal year), other weather years keep their ratio |
| Demand level | Energy transition monitoring report 2025 (2030), NEP 2037/2045 (2025) middle path | Net excl. electrolysis + grid losses/own consumption |
| Run-of-river | TYNDP 2024 hydro inflows (PEMMDB DE00) | Profile × capacity |
| Fuel, CO₂ | TYNDP 2024 commodity prices; CO₂ factors v2 | EUR 2021 → 2025 (×1.18 Destatis CPI) |
| Technology costs | PyPSA technology-data (mainly Danish Energy Agency), EUR 2025 | per stage year |
| Existing fleet | BNetzA power plant list 26 June 2026; PV split rooftop/ground 66/34 % | Ageing by commissioning year (assumption) |
| Neighbouring countries | TYNDP demand + PECD of the 12 neighbours, EU mix NT+ | synthetic market, calibrated to TYNDP trade volumes |
| Coal exit | Coal Phase-out Act (KVBG) | max. {% for s in stages %}{{ s.coal }}{% if not loop.last %} / {% endif %}{% endfor %} GW |
| Hydrogen import price | Own assumption within EWI 2025 (pipeline import 2030 ~150 €/MWh) and Fraunhofer HYPAT 2024 (2030: 3.5–6.5 €/kg, 2050: 2–4.5 €/kg) | {% for h in h2_import %}{{ h.price }}{% if not loop.last %} / {% endif %}{% endfor %} €/MWh H₂ |

All values with sources in `ptz/config/assumptions.yaml`, game parameters in `game_default.yaml`. Processed data (~1 MB) are included; raw data (1.4 GB) only for regenerating. Details and licences: `DATA_SOURCES.md`.

## 8. Calibration and comparison with studies

<p class="small">Results of the calibration in October 2026 (bots in <code>ptz/calibration/</code>). Check again after changing settings or data.</p>

**Game balance.** Adaptive bot (tries up to 10 plans per stage in the simulator, incl. partial conversion, hydrogen imports and retiring old gas plants), 7 runs with the card “Hydrogen grid & imports”: 48–55 of 60 points. In 6 of 7 runs net zero is reached by 2045 at the latest (5–7 Mt), once already in 2040; without hydrogen the bots stayed at ~40 Mt. Costs are then 67–71 €/MWh. Risk: in 3 runs the bot retired all old gas plants and had 23–43 gap hours in the difficult or extreme weather year (costs up to 107 €/MWh) – climate-neutral without a reserve is risky, just as in reality. Typical CO₂ path of good teams: ~45–50 Mt (2030) → 52–56 (2035, big demand jump) → 39–50 (2040) → 5–40 (2045). With own electrolysis alone the bots did not get below ~45–55 Mt. **Key finding (December 2026):** this was due to the few building plans of the bots, not to the game. An optimization (`optimizer/`; normal weather year, without protests, disasters and chance) reaches climate neutrality in 2045 with own electrolysis just as with imports (~54 €/MWh each on average over the stages), and with “European grid expansion” and “Flexible demand” even without hydrogen (~53 €/MWh; the CO₂ of imports counts abroad). The plans have no reserve: depending on the weather year they miss individual goals. Fixed, “naive” strategies score clearly lower (supply gaps or high emissions). Re-check in December 2026 after the supply-contract rule for electrolysis (8 bot games, each with and without the rule): 45–55 points, no noticeable difference; the differences came from chance (protests, weather).

**Comparison with official scenarios** (the study's fleet calculated in the game model):

- Yields: PV ±1 %, wind overall −2 % compared with NEP; onshore wind ~10 % lower, offshore between NEP (3,330 h) and TYNDP (4,300 h).
- 2030: the EEG target fleet (115/30/215 GW) reaches ~79 % CO₂-free at ~650 TWh demand – fits the 80 % logic. 0 gap hours like the BNetzA target scenario (0.01 h).
- Security of supply: with flexibility and interconnectors as in the TYNDP, the model matches the TYNDP values (10 instead of 5 h in 2030; 13 instead of 47 h in 2040). Without these levers the same fleet has 400–550 h – hence the flex card and the card for more interconnector capacity.
- Official path (NEP B) for CO₂-free: 97–100 % (2037) and 100 % (2045) if H₂ comes from outside (in the game: card “Hydrogen grid & imports”).
- Costs: game 55–70 €/MWh for good fleets; new wind/PV plants 41–92 €/MWh (Fraunhofer ISE 2024). Today's average generation costs roughly ~100 €/MWh (own estimate). Totals in the game (~€1 trillion 2026–2045) are far below whole-system studies, because grids (power grid expansion alone ~€651 bn until 2045, IMK/Hans-Böckler-Stiftung 2024), capital of old plants, taxes and heat and H₂ infrastructure are missing.

## 9. Simplifications and limits

- One network node: no grid bottlenecks in Germany, no grid costs, no redispatch.
- Perfect foresight, no plant outages, one weather year per stage → gaps rather a lower bound.
- No switching of individual units (coal as one block with 15 % minimum output and 40 %/h ramp – rough, rather a bit inflexible).
- Neighbouring countries as one synthetic market; trade volumes calibrated, but no European model.
- Hydrogen: own electrolysis and caverns or imports via an influence card (fixed capacity and price); no industrial H₂ demand; converted turbines burn hydrogen only (no blending).
- Flexible demand only via a token and smaller than in studies; home batteries not modelled.
- Biomass can shift its annual energy freely; existing gas plants do not age; one PV profile (ground-mounted ×1.10).
- No nuclear power (exit 2023), no CCS, no reservoir hydro (0.8 GW) in Germany.
- Costs in real prices, fixed interest rate 5 %; no inflation, no distribution questions (who pays).

## 10. Questions and answers

**Why does imported power not count as CO₂-free, even if it comes from wind?** That is how the official statistics calculate: renewable share = green power generated in Germany ÷ demand. Exported green power counts, imported power does not. We still show the CO₂ of imports.

**Why two conditions for climate protection – and why does the worse one count?** The share (EEG logic) can be improved on paper through exports: bots reached “100 % CO₂-free” and still emitted 40 Mt. Emissions in tonnes (Climate Protection Act) can be improved on paper through imports. With “the worse one counts”, neither exports nor imports help – as with net zero in reality.

**Is {{ stages[-1].co2_goal }} Mt in 2045 reachable at all?** Yes, in three ways at similar cost: own electrolysis with storage, imported hydrogen, or more lines to other countries with flexible demand. All need a lot of wind and sun from the first stage and hardly any old gas plants at the end. It is not easy: protests and the weather come on top.

**What does net zero mean?** Climate Protection Act: by 2045 a balance between emissions and removals by sinks (forests, peatlands, technology, ~40 Mt). The sinks are needed for agriculture and industry – practically nothing is left for electricity. Tonnes are counted, not shares.

**Is the security of supply realistic?** The threshold ({{ lole[0] }} h) corresponds to the German standard (2.77 h). The model is rather optimistic (perfect foresight, no outages). Without flexible demand and with few interconnectors, on the other hand, the system is harder to secure than in the studies – that is what the influence cards are for.

**Why is hydrogen so tedious?** Round-trip efficiency ~25 %: only a quarter of the electricity comes back – hence a long-term reserve. Three building blocks must fit together (electrolysis, storage, converted turbines); storage is cheap per TWh, electrolysis expensive. Imports via the core grid are more convenient, but expensive and only from {{ h2_import[0].year }}.

**Are the costs realistic? My electricity price is much higher.** The game counts only generation and storage (55–70 €/MWh). Grids, taxes, levies and old subsidy commitments are missing – together more than half of the retail price.

**Why do the cost thresholds rise?** Investments are spread over their lifetime and burden all later stages; in addition the CO₂ price rises and more storage and reserve are needed.

**Why more build tokens at the beginning?** The real investment need is largest at the beginning (own estimate for the EEG path: ≈ €204 bn until 2030, €74 bn in 2041–45), and what is built early helps in all stages.

**Why must coal always run?** The kept coal fleet runs at least at 15 % (district heating, open-pit logistics) and changes its output by at most 40 % per hour. Single units would be more flexible but could only restart with start-up times of hours – the rule represents this roughly.

**Why do my old wind turbines disappear?** Plants have a lifetime (onshore wind ~25 years). By 2045 only ~{{ onwind_left }} % of today's onshore fleet is still running – replacing it is part of the task.

**Where do the weather years come from?** From the European climate database PECD: 2008 is mild, 1995 low in wind, 2009 had an extreme winter (every 10–20 years). All teams get the same year.

**Why is there no nuclear power or CCS?** Nuclear power: legal exit in 2023. CCS: since the amendment of the Carbon Dioxide Storage Act (Bundestag, November 2025), CO₂ capture at gas power plants is legally possible, at coal plants it is banned. In the scenarios used here (NEP, TYNDP) CCS plays no role for the power sector; the game focuses on their options.

**How accurate is the model?** Very detailed for a learning game (real weather and demand data, hourly, a real optimisation model) and compared with official scenarios. But it is not a forecasting model: one network node, simplified neighbours, perfect foresight.

## 11. Technology, the game day and security

- **Set-up:** Python application (NiceGUI web server) on the game master's laptop; teams only need a browser (nothing to install, the pages load nothing from the internet, only a session cookie). Runs on Windows 10/11 (also natively on ARM laptops), macOS and Linux.
- **Pages:** game master (`/host`, only on the laptop itself; otherwise `-HostRemote` with your own password), projector view (second tab of the game master, without team links and controls), team page (`/join` with the PIN), rules (`/regeln`). Language: German or English, set when the game is created, switchable per browser (EN / DE button bottom left); teams in both languages can play in the same game.
- **Preparation:** presets “Workshop 90 min (round 1)” (build phases {{ preset1 }} min) and “Round 2 / experienced groups” ({{ preset2 }} min); the System check measures the computing time; at most {{ max_teams }} teams (can be changed during the game).
- **Several devices per team:** link, QR code or short team code (devices icon). All devices see the same plan; the game master sees how many devices each team has open and can create a new link and code (signs out all of the team's devices).
- **Network mode:** the start script asks for the teams' network, opens the game port only for that network and only while the game runs (Windows, Linux) and stops the server after 8 hours. Wrong PINs and team codes are slowed down (10 per minute and device), wrong game master passwords from other devices too (5 per device and 20 in total within 10 minutes). Close joining once everyone is in. Details: README “Network and security on the game day”.
- **Data protection:** team names are cleaned and shown as text; no uploads, no file sharing, no commands. Game states with team names are kept in `games/` and deleted at start after 30 days without change (at once: “Delete finished games”, or the bin icon next to a running game).
- **Installation:** with uv, exactly the versions from `uv.lock` with checksums, pre-built packages only, one week of waiting time for new versions; own Python, no administrator rights (except once for the firewall rule).
- **Computing resources:** per team calculation 10–20 s and up to ~1.2 GB RAM; parallel processes automatically by cores and free memory (16 GB with few programs open: 2–3 processes; 5 teams ≈ 1 minute per stage).
- **These documents** are generated from `docs/src/` (`uv run --frozen python docs/build_docs.py`); the numbers come from the game's settings, and the rules are the game's printed rules page.
