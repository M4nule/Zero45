# ⚡ Zero45 – Cheat sheet for the game master
<style>body { font-size: 8.3pt; line-height: 1.27; } h1 { font-size: 15pt; } .box { padding: 3pt 8pt; margin: 3pt 0 5pt 0; } h2 { margin: 6pt 0 3pt 0; } .card { padding: 3pt 7pt; margin-bottom: 4pt; } .card h3 { margin-bottom: 1pt; } .cols { column-gap: 10pt; }
.card ul { margin-bottom: 1pt; } @page { margin: 10mm 11mm; }</style>

Page 1: preparation and explanation script (about 9 min) · Page 2: during the game, debrief, questions, problems. Black = explain, <span class="tip">💡 green = add this tip</span>.

<div class="box" markdown="1">
**Before the start**

1. Start the game (`start_spiel.ps1`, network mode) and **test the `/join` address with a phone**.
2. Create the game with the preset **“Workshop 90 min (round 1)”** (build phases {{ preset1 }} min, at most {{ max_teams }} teams), choose the **language of the game**. The **System check** shows how long a stage takes.
3. Open the **“Projector view”** and drag it to the projector – the game master page (team links, controls) stays with you.
4. Teams scan the QR code on the projector (or open `/join` and enter the PIN), **stop at the team name**. Other language: EN / DE button bottom left.
5. Second tab: join as demo team “Game master”. **Start stage 1** (otherwise there is no Build tab), then explain in the demo team. **The explanation runs inside stage 1's build time** – that is planned.
</div>

## Explanation script

<div class="cols" markdown="1">

<div class="card" markdown="1">
### 1 · Goal of the game <em>1 min</em>
<span class="where">👉 Overview at the very top</span>

- **{{ n_stages }} stages** up to 2045. **You build, the computer operates:** hour by hour the cheapest plants run first
- **3 goals**, 0–5 points each: ⚡ supply (hours without power) · 🌿 climate (CO₂-free share *and* Mt CO₂ – **the worse one counts**) · 💶 costs (€/MWh)
- At most {{ max_points }} points – **around 40 is very good**; tie: less CO₂ wins
</div>

<div class="card" markdown="1">
### 2 · The stage <em>½ min</em>
<span class="where">👉 Projector: “What's new” and the target tiles</span>

- Stage 1: {{ stages[0].demand }} TWh, peak load {{ stages[0].peak }} GW, coal ≤ {{ stages[0].coal }} GW, CO₂ ≤ {{ stages[0].co2_goal }} Mt

<span class="tip">💡 **Stage 2 is the big jump** (+{{ jump_pct }} % demand) – **what you build stays**: building ahead early pays off</span>
</div>

<div class="card" markdown="1">
### 3 · Influence cards <em>1½ min</em>
<span class="where">👉 “Influence” tab</span>

- **{{ influence_start }} tokens**, 1 per card, each card once; more tokens for {{ influence_price }} build tokens each
- Left, policy: **works immediately** (flexible demand too) · right, infrastructure: **only from the next stage** – blocked in the last stage
- **Hydrogen only with a card**: demonstration programme = own electrolysis, grid = imports
- <span class="tip">💡 **Electrolysis only runs on surplus** from the team's own new wind and solar plants – without plenty of wind and sun it stands idle</span>
- **Flexible demand** and **European grid expansion** often secure supply more cheaply than new plants; **climate resilience** halves disasters

<span class="tip">💡 Hydrogen for 2040 → take the card **in stage 2 at the latest**</span><br>
<span class="tip">💡 Planning lots of onshore wind / ground-mounted PV → **acceptance early** (half the protest risk)</span>
</div>

<div class="card" markdown="1">
### 4 · Build <em>3½ min</em>
<span class="where">👉 “Build” tab: cards on the left, traffic lights on the right</span>

- **{{ stages[0].tokens }} tokens** at €{{ token_bn }} bn; the card shows GW per token, ⓘ details; **leftovers expire**; credit up to +{{ borrow }} (+{{ borrow_pct }} % costs, only for those used)
- You pay off investments **in all later stages** – that is why the cost thresholds rise
- Keep or retire old power plants – **retiring is final**
- Protest: new technology blocked for one stage (last stage: {{ backlash_cut }} % of the plan is not built); old plant retired in the next stage
- Traffic lights = firm capacity vs. peak load: **green from +10 %** with storage & flex, **from +30 %** with interconnectors. **At the start both are red** ({{ firm_start }} vs. {{ peak_start }} GW)
- From the slides – four answers: **storage, firm capacity** (Build) · **grids, flexibility** (influence cards)

<span class="tip">💡 **Build broadly** – spreads the protest risk</span><br>
<span class="tip">💡 **Gas turbines**: {{ gas_per_token }} GW per token, run only in scarce hours → fastest way to green traffic lights, can later be converted to hydrogen</span><br>
<span class="tip">💡 **Batteries for hours, not for weeks.** For the dark doldrums: gas or hydrogen = 3 building blocks (electrolysis, cavern, converted turbines); the game shows how many days it lasts</span><br>
<span class="tip">💡 **Coal** always runs at ≥ 15 % – costs CO₂ even when you hardly need it</span><br>
<span class="tip">💡 **Old wind turbines** go offline (onshore only {{ onwind_left }} % left in 2045) – replace them!</span>
</div>

<div class="card" markdown="1">
### 5 · Simulator <em>1 min</em>
<span class="where">👉 “Simulator” tab, run it once</span>

- **{{ preset_sims }} test runs per stage**, normal weather, no chance
- Points with **distance to the point limits**, 💡 tip – like the real evaluation
- Buttons below the chart: **important weeks**; click a “Why?” line = matching week
- **“Your tests”**: best one with ★, **“Restore”** brings its plan back (uses no test)

<span class="tip">💡 **Test early** (around half time), not only at the end</span>
</div>

<div class="card" markdown="1">
### 6 · Chance <em>1 min</em>
<span class="where">👉 just tell them</span>

- The same for everyone: weather (normal {{ weather.normal }} / difficult {{ weather.hard }} / extreme {{ weather.extreme }} %), demand ±{{ demand_sd }} %, disaster ({{ disaster_first }} → {{ disaster_last }} %)
- Protests: for each team individually, depending on what it builds

<span class="tip">💡 **Plan a buffer**: keep the traffic lights green, just green in the simulator is often not enough</span><br>
<span class="tip">💡 **Imports are no safe cushion**: in a Europe-wide lull they are missing, and they do not count as CO₂-free</span>
</div>


</div>

<div class="pagebreak"></div>

<div class="card" markdown="1">
### 7 · Submitting and teamwork <em>½ min</em>
<span class="where">👉 “Mark as ready” button, timer at the top</span>

- “Mark as ready” – can be changed until the end; notice 2 min before; without it the current state counts
- **Several devices per team**: devices icon at the top → QR code or team code

<span class="tip">💡 **Split the tasks**: one person builds, one tests, one keeps an eye on cards and time</span><br>
<span class="tip">💡 After each stage read the **💡 tip** in the “Results” tab</span><br>
<span class="tip">💡 Rules any time in the “Rules” tab (also on a phone: `/regeln`)</span>
</div>

<div class="box" markdown="1">
**Let's go**

1. Teams enter their name → “Join” → straight into stage 1. Once everyone is in: **“Close joining”**.
2. Check the remaining time, “−5 / −2 / +2 / +5 min” if needed; simulations with −/+ (per team or for all).
3. **Remove the demo team from the team list before stage 1 is evaluated** – otherwise it appears in the ranking.
</div>

<div class="cols" markdown="1">

## During the game

- **New stage:** the projector shows “What's new” and the targets. Read out the warning line:
{% for s in stages %}    - **Stage {{ s.no }}:** {{ s.note }}
{% endfor %}
- **“Facilitation” box** (only on the game master page): things to say, typical mistakes and **“Right now”** – who has not simulated yet, has many tokens left, has too little firm capacity.
- **Results (2–3 min per stage):** read out the pop-up with the events (weather, demand, disaster, protests), show the ranking, pick **one** tip. Optional “Play the week”: the disaster week in fast motion.
- **At the end:** “End game & award ceremony” → podium and **debrief** (how the teams got there, wind & sun, what tokens and money were spent on, key decisions, questions for the discussion) – on the projector **and on every team device** (tab “Final standings”). There: **print / save as PDF** and **all results as Excel**.

## Debrief (about 9 min)

- 3 teams, 90 seconds each: **strategy in one sentence – what surprised you – what would you do differently?**
- For everyone: which goal was hardest?
- **What was easier in the game than in reality?** Collect first, then add what is missing: grids, permits & acceptance, heating & transport, perfect foresight, politics. Put it in context: a learning game, not a forecast.
- Second round: new game with the preset **“Round 2 / experienced groups”** ({{ preset2 }} min). Challenge: at most {{ stages[-1].co2_goal }} Mt in 2045 without gaps.

## Typical questions

- **“The simulator looked fine – why gaps anyway?”** Different weather or a disaster; the simulator only calculates a normal year.
- **“Where are my leftover tokens?”** Build tokens expire, influence tokens stay.
- **“Why does the hydrogen turbine hardly count for the traffic light?”** Only as far as the hydrogen lasts for 2 weeks.
- **“We built less – why did our costs go up?”** You keep paying off earlier investments, and the CO₂ price rises.
- **“We are almost 100 % CO₂-free – why so few points?”** The worse value counts: exports help the share, not the tonnes.

</div>

<div class="box warn" markdown="1">
**If something goes wrong**

- **Page hangs:** reload (F5) – the team is stored in the browser. **Do not switch browsers**, no private window.
- **Phone broken or flat:** devices icon in the game master's team list → link or team code for another device (also works when joining is closed).
- **Link or code in the wrong hands:** “Create new link and code” in the same dialog – all of the team's devices are signed out, the plan is kept.
- **Devices cannot reach the game:** usually the Wi-Fi keeps devices apart or the firewall blocks → README “Network and security on the game day”; fallback: phone hotspot.
- **Game crashed:** restart → “Continue running games”, teams reload. If an evaluation was running: recalculate the stage or everyone marks as ready again.
- **Evaluation fails for a team:** “Recalculate failed teams” (same events as for everyone).
</div>

<p class="footer">As of {{ date }} · Numbers from the game's default settings · Game idea based on “Path to Zero” (Jesse D. Jenkins, Princeton ZERO Lab) · Free software (GPL-2.0-or-later)</p>
