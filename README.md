# ⚡ Zero45 – Energy transition planning game (Germany 2030–2045)

*Deutsche Version: [README.de.md](README.de.md)*

A planning game for groups: in four stages, teams build an electricity system for Germany that is
**reliable**, **climate-neutral** and **affordable**. Each stage is simulated with a real
electricity market model (PyPSA + HiGHS) for all 8,760 hours of a year. The game runs in German or English –
set per game, switchable per browser (see "Language" below). It runs on one laptop in the room, without internet.

The game idea is based on **“Path to Zero”** by Jesse D. Jenkins and the Princeton ZERO Lab. Zero45 is an
independent, unofficial adaptation with its own model and German data; it is not affiliated with or endorsed by
Princeton University (see [Credits](#credits)).

> **Please read:** Zero45 is a learning game, not a forecast – see [What the game is and isn't](#what-the-game-is-and-isnt)
> and the [Disclaimer](#disclaimer). Free software under the [GPL-2.0-or-later](#license).

**Documents** (in [`docs/`](docs/), German and English): rules, quick reference, background for the game master,
cheat sheet for the game master. They are generated from editable sources in `docs/src/` – see
[For developers](#for-developers).

---

## Quick start

### 1. Once: installation
Only needed on the game master's computer – the teams only need a browser.

Get the game: on GitHub click **Code → Download ZIP** and unpack it, or `git clone` the repository.

**Windows** (PowerShell in the game folder):
```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```
**Mac/Linux**:
```bash
bash setup.sh
```
This installs [uv](https://docs.astral.sh/uv/) (Python package manager), its own Python and all
packages into the folder `.venv`. Takes 1–3 minutes, internet required. **After every update** of the
game folder, run the setup once more (with internet) – it then only installs what has changed.
Supported: Windows 10/11 (also on ARM laptops), macOS 14 or newer on Apple Silicon (not yet tested on a real Mac), Linux x86_64. On Intel Macs and
macOS 13, a few packages are not available pre-built: delete the line `no-build = true` in `pyproject.toml` (the setup
then builds them, which needs the Xcode Command Line Tools).
If uv is missing, the setup installs uv 0.13.6 from its GitHub release into your user profile
(`%USERPROFILE%\.local\bin` or `~/.local/bin`), checked against a fixed SHA-256 checksum: on Windows the uv download
itself, on Mac/Linux the official installer of that release (which checks the uv download). An older uv is updated to
0.13.6 (`uv self update`). The Python version is fixed in `.python-version` (currently 3.13.18); uv downloads it during setup.
On Windows on ARM the game runs natively with the ARM64 Python. Two packages that PyPSA only needs for reading and
writing files (pyarrow, pyogrio) have no ARM64 builds and are left out there; the game does not use them. If something
does not work natively: `powershell -ExecutionPolicy Bypass -File .\setup.ps1 -X64` installs the x64 Python instead
(runs emulated, slower); a later setup without `-X64` switches back.

### 2. Play
| What | Windows | Mac/Linux |
|---|---|---|
| **Network mode**: group game (teams in the Wi-Fi) | `.\start_spiel.ps1` | `bash start_spiel.sh` |
| **Local mode**: this computer only, with single-player game | `.\start_spiel.ps1 -Local` | `bash start_spiel.sh --local` |
| Local mode, opens the single-player game directly | `.\start_spiel.ps1 -Solo` | `bash start_spiel.sh --solo` |

The single-player game is only available in local mode – so in network mode teams cannot start their own
games and use up computing power.

Options: `-Port 8000` / `--port 8000`, `-Workers 3` / `--workers 3`. Network mode: `-Bind <IP>` / `--bind <IP>`,
`-NoFirewall` / `--no-firewall`, `-MaxHours 8` / `--max-hours 8` – see
[Network and security](#network-and-security-on-the-game-day).

If Windows refuses to run the script ("running scripts is disabled on this system" or a security warning for downloaded
files), start it like the setup: `powershell -ExecutionPolicy Bypass -File .\start_spiel.ps1` (applies to this call
only), or allow the scripts in the game folder once with `Unblock-File .\*.ps1`.

**Computing processes:** the number of simultaneous calculations is determined at start-up from the cores and the free
memory (up to ~1.2 GB per process; the window shows e.g. "Simulation processes: 2 (3.4 of 16 GB free …)"). With 12 GB of
memory and 3 cores or more there are at least 2. To force more: `.\start_spiel.ps1 -Workers 3` – if memory then runs
short, Windows swaps to disk and it gets slower, but nothing is lost. The game server itself runs in addition to these
processes. The **System check** on the game master page measures how long a stage takes on this computer. If the port
is taken, the game automatically uses the next free one and shows it.

**Game master:** in network mode the game master page `/host` opens automatically in the browser of the game
master's computer (projector laptop) and only works there – phones in the Wi-Fi are refused. The default password is
`energiewende`. Your own: before the start `$env:PTZ_PASSWORD = "secret"` (PowerShell) or
`export PTZ_PASSWORD='secret'` (Mac/Linux); `-Password` / `--password` also works, but ends up in the command history.
To run the game master page from another device: `-HostRemote` / `--host-remote` – only with your own password (the
game does not start with the default password then). The password then travels unencrypted through the network, so
use it only for the game. A login is valid until the server stops; after a restart the game master logs in again.
Wrong passwords from other devices are slowed down: after 5 per device or 20 across all devices within 10 minutes,
further logins are refused until the oldest attempts are 10 minutes old (the game laptop itself is never locked out).

At start-up the window shows the network and the addresses, e.g.:
```
Firewall: please confirm the Windows prompt (administrator rights). It opens the game port only for this network, ...
Firewall: port 8000 open for 192.168.43.0/24 on 'WLAN' while the game runs.
──────────────────────────────────────────────────
Mode:             network – teams in 'AndroidAP' (192.168.43.0/24)
Teams:            http://192.168.43.12:8000/join   (QR code on the game master page)
Game master:      http://192.168.43.12:8000/host   (this computer only)
Password:         energiewende (default)
Stops at:         18:30 (--max-hours; 0 = never)
Teams cannot connect?  See "Network and security" in the README.
```
The teams scan the QR code on the game master page or open the `/join` address.

### Language: German or English
**Language of the game** (game settings, "Game flow"): the language that team pages, the join page, the projector
view and the game master page of this game start in. It is preset to the language the game master page is showing;
presets store it too. At the bottom left of every page, the **EN / DE** button switches the language – per browser,
without internet. That choice is remembered (also after reloading or in the next stage) and wins over the game's
language. German and English teams can play in the same game; numbers and scoring are identical. Pages without a game
(start page, game master login) start in German.

---

## How a game round works

1. The game master page `/host` opens on the projector computer; the **game master** logs in and sets timer, simulations
   per stage, budget, chance etc. in the **settings window** (can be saved as a preset) → "Create game".
   Two ready-made presets come with the game: **Workshop 90 min (round 1)** (build phases 20 / 9 / 6 / 6 minutes,
   max. 12 teams) and **Round 2 / experienced groups** (8 / 5 / 5 / 5 minutes, same rules and targets, as a new game);
   both give each team 5 simulator runs per stage (standard: 3).
   **System check** (on this page and during the game) runs a demanding stage-4 calculation in every solver process at
   once and estimates how long a stage takes for the current and the maximum number of teams.
   **Facilitation notes:** during the game the game master page shows a box "Facilitation: stage … · phase" with what
   to say in this phase, what to watch for (typical mistakes) and live hints from the teams' plans – e.g. which teams
   have not tested yet or still have many build tokens, whose firm capacity is below the peak load or whose hydrogen
   chain is incomplete; after the calculation the best stage, supply gaps, highest CO₂ and the cheapest team. It can be
   collapsed and is never shown in the projector view.
2. The lobby shows a **QR code and PIN**. Teams scan with their phone or open `/join`, enter
   the PIN and a team name.
3. **Start stage** → build phase with timer. Teams spend build tokens, decide on existing
   power plants, use influence tokens and test with the **dispatch simulator**
   (normal weather year, limited number of attempts; the table "Your tests" lists every test of the stage with points
   and key figures, the best one marked with ★, and "Restore" puts back the plan of an earlier test without using a
   simulation). On the right, "Your power plant fleet" shows the firm
   capacity: buffer with power plants only (grey), plus two traffic lights: with storage & flex (green from +10 %)
   and with storage, flex & interconnectors (green from +30 %). Details behind the info button. Gas turbines
   converted to hydrogen only count as firm as far as imports and a full storage can supply them for two
   weeks (length of the cold dark doldrums in the game). From the second test, the simulator shows
   what has changed since the last test. With 2 minutes left a notice appears and the timer flashes.
   At the start of each stage the game master shows in large print on the projector what is new (demand, coal, targets).
   **Projector view:** the button "Projector view" on the game master page opens a second tab for the projector (drag
   it to the projector screen; the game master keeps working in the first tab). It follows the game by itself and shows
   only what the whole room may see – no team links or codes, no controls, no addresses: in the lobby the QR code, PIN
   and team names; in the build phase the big timer, how many teams are ready, what is new and the stage's targets as
   tiles (5 points, and what 3 points need); after the calculation a **pop-up with what happened by chance** (weather
   year, demand, disaster from which week, which teams had protests or were protected by climate resilience), then the
   ranking, the next stage's targets and the charts; at the end the podium and the debrief.
   **Play the week (optional):** with the switch "Play the week" (game settings, or on the game master page during the
   game) the game master can replay one week of the last stage on the projector after each stage – the button "Play the
   week on the projector" on the game master page (or "Play the week" in the projector view). The week is the one with
   the disaster (inside it, the week with the largest supply gaps), otherwise the week with the largest gaps of the year,
   or the one with the least wind and sun. Up to four teams side by side (first and last place and the teams short of
   power; others can be picked); a red line moves through the week in about 35 seconds (2× and 4× faster), and a ticker
   shows which teams are short of power in that hour. Switched off (default): no buttons, nothing changes.
4. The game master ends the build phase (nothing happens automatically; if not all teams have marked themselves as
   ready, the game asks first). Then the **same**
   random events are drawn for **all teams** (weather year, demand, disaster) and every
   portfolio is simulated.
   If the calculation fails for a team (e.g. too little memory), the game master page shows
   **Recalculate failed teams** – with the same events as for everyone else. Without it, these teams get no points for
   the stage. A single calculation stops after 10 minutes at the latest.
5. **Results**: ranking, points per category, electricity mix and fleet comparison on the projector; every
   team sees its details with a chart and a 💡 tip: what costs the most points and the lever that helps most in its
   situation (e.g. "retire some of the old gas plants"), without amounts – the same tip as in the simulator. The levers
   were checked with the model on 24 situations from real games (`ptz/game/tips.py`). Below it: what changes in the
   next stage, and the "Why?" lines (tightest hour or largest gap, electricity mix, lost wind and solar power from 5 %, and
   one about hydrogen, e.g. H₂ turbines that hardly ran). The score boxes show the limits on both sides of the result with the distance.
   **"Cost breakdown"** splits the €/MWh into investment (new plants), upkeep (all plants), fuel, CO₂ price, imports
   minus exports, hydrogen imports, influence programmes and credit. The buttons under the chart (also in the simulator) jump to the important weeks –
   largest supply gap, disaster, dark doldrums, least wind, peak load, most fossil generation and others – each with
   its date and key figure; buttons that show the same week are merged. Clicking a "Why?" line under the points shows
   the matching week.
6. Next stage – 4 stages in total: NOW–2030, 2031–2035, 2036–2040, 2041–2045.
7. **Debrief** (end of the game): one line per team over the stages for the share of wind and sun, CO₂, cost and
   hours with supply gaps (dashed: the value for 5 points), what each team spent its build tokens on (incl. credit,
   bought influence tokens and expired tokens), the costs of the last stage split up per team, a table of key decisions
   (what each team built, influence cards and when, until when it kept coal, protests) and questions for the discussion.
   It appears on the projector, on the game master page and – once the game master clicks **"End game & award
   ceremony"** – on every team device (tab "Final standings"). Downloads there and on the game master page: **print /
   save as PDF** (page `/auswertung/<PIN>`, A4, for the game master and the game's teams) and **all results as Excel**
   (ranking, every stage of every team with key figures, cost split and decisions, power plant fleets, chance).

If a phone reloads the page, the team comes back automatically. Game states are saved continuously
in the folder `games/` and continued after a restart.

**Several devices per team:** the button with the devices icon at the top of the team page (on phones at the bottom)
shows a QR code, a link and a short team code (e.g. `K7M-4RP`, typed on the join page after the PIN) that let more
devices join the same team – e.g. one for building, one for the simulator. All devices see and change the same plan;
changes appear on the other devices after about a second. If a phone fails, the game master shows the link for that team
via the devices icon in the team list (not on the projector: whoever has the link or code plays for the team). This also
works when joining is closed. If a link or code got into the wrong hands, **Create new link and code** in the same
dialog signs out all of that team's devices; they get back in only with the new code (the team's plan is kept). The
team list shows how many devices each team has open right now (hover for their addresses) – more devices than team
members may mean a link was passed on. The maximum number of teams can be changed during the game.

### Points (0–5 per category and stage, max. 60)
- **Security of supply:** hours with a supply gap (5 points at ≤ 3 h/year – the usual
  reliability standard in Germany and neighbouring countries).
- **Climate protection:** two conditions, the **worse** value counts:
  1. **CO₂-free share** as in the official statistics (EEG target): CO₂-free generation in Germany
     incl. exported green power, measured against demand; imports do not count, waste counts half
     (= (demand + exports − imports − fossil generation) ÷ demand, at most 100 %).
  2. **CO₂ emissions in Germany** (Mt/year, territorial as in the Climate Protection Act; exports offset
     nothing). The thresholds fall every stage to almost zero: 5 points at ≤ 70 / 45 / 25 / 8 Mt
     (2030: Climate Protection Act energy sector 108 Mt, of which electricity roughly 70; 2035: G7 pledge "power
     sector predominantly decarbonised"; 2040: coal exit 2038 and end of allowances in the EU emissions trading
     system around 2039/40; 2045: net greenhouse-gas neutrality – waste incineration alone emits ~5 Mt).
  5 points only when the political targets are reached (share 2030: 80 %, 2045 close to 100 %).
- **Affordability:** generation and storage costs in €/MWh – **excluding grids, levies, taxes**,
  so not comparable with the electricity price (investments as annuity, upkeep, variable
  costs, fuel, CO₂ price, import costs minus export revenues, credit surcharge,
  costs of purchased influence tokens). Existing plants only enter with their upkeep.
  Unserved demand (10,000 €/MWh in the model) does not count for the cost points –
  a supply gap only costs the supply points, not twice.
- **Protests in the last stage** cost no points: they stop half of what was planned for that technology in that stage
  (not built, not paid; for an old power plant half of it goes offline). Before December 2026 they cost −2 points each –
  older saved games still show that deduction.
- Shown (not scored): cumulative CO₂ emissions in Gt, CO₂ per kWh (g/kWh, as published by the German
  Environment Agency UBA; additionally including the CO₂ of imports).

### Game mechanics
- **Build tokens**: 1 token = €10 bn investment (adjustable), 18 / 18 / 17 / 17 per stage – more
  at the beginning, like the real investment need (own estimate for the EEG expansion path of wind and PV: ≈ €204 / 157 / 120 / 74 bn).
  How many GW a token buys follows from the real costs (e.g. ~7 GW onshore wind, ~21 GW
  ground-mounted PV). Credit tokens possible (+20 % costs, only for those used).
- **Existing power plants** (coal, gas, biomass; run-of-river always runs): keep running with a slider
  or retire permanently. Coal follows the legal phase-out path (Coal Phase-out Act, KVBG) and, as long as it is
  kept, runs in every hour at at least 15 % output (district heating, open-pit mining logistics); it can
  change its output by only 40 % per hour. Whoever keeps e.g. 10 GW generates at least ~13 TWh
  of coal power per year.
- **Fixed plants** (neither expandable nor retirable, with a fixed schedule): pumped hydro 9.9 GW
  (energy for about 6 h at full power), existing large batteries 3.7 GW (about 1 h, age out by
  2045; home batteries not included),
  waste incineration 1.9 GW (always running, half renewable), oil & other conventional 4.8 GW
  (oil, mine gas etc.; until 2035, retired from 2040) and grid and capacity reserve (11.1 GW until 2035, then
  3.6 GW; only in scarcity, 500 €/MWh).
- **Old plants**: today's wind and solar plants go offline step by step (onshore wind
  ~25 years: ~30 % left in 2045; solar ~30 years: ~65 % left in 2045; offshore ~30 years). The tiles
  show the decline to the next stage. Old wind turbines have a weaker profile (Ø ~20 %
  onshore, ~34 % offshore); new ones ~26–29 % and ~45 % (offshore incl. wake losses in the wind farm cluster).
- **New gas turbines** (H₂-ready, ~41 % efficiency, ~640 €/kW): cheap reserve, emit CO₂.
- **Battery storage**: energy for 4 hours at full power (4 GWh per GW), ~92 % efficiency for charging and discharging combined.
- **Biomass flexibilisation**: more capacity for the same annual energy, at most up to
  three times the capacity of the biomass kept.
- **Hydrogen** – three building blocks, expandable separately: **electrolysis** (~1,900 €/kW, 62–68 %,
  25 years, ~5 GW per token; in each hour it may use what the team's own newly built wind and solar plants
  produce – like a supply contract, following the EU rules for green hydrogen (same hour, additional plants) – or
  the German green-power surplus, whichever is larger; never imported or fossil power directly), **hydrogen storage** in salt caverns (~2.7 €/kWh H₂, 100 years,
  ~3.7 TWh H₂ per token) and **gas turbines converted to H₂** (conversion of the newly built
  gas turbines, 120 €/kW without a token, ~41 %; afterwards hydrogen only, no natural gas). Round trip ≈ 25 %.
  Conversion is only possible when electrolysis and storage are built or planned in the stage (or imports
  come via the hydrogen grid). Each is unlocked from the following stage: "Hydrogen demonstration
  programme" → electrolysis, storage, conversion; "Hydrogen grid & imports" → storage, conversion,
  imports (no electrolysis). The game shows
  how many days the full storage supplies the H₂ turbines and warns when a building block is missing.
- **Imports & exports**: interconnectors to the neighbouring countries (25 / 28 / 32 / 35 GW, based on the
  TYNDP; +10 GW with "European grid expansion"). Availability, price and CO₂ of imports follow the
  scarcity in the neighbouring countries hour by hour (from their weather and demand, TYNDP): in a Europe-wide
  dark doldrums imports are scarce and expensive. The neighbours buy German power when they need it, and take
  up to 8 GW of surplus at any time (hydro storage, electrolysis, heat). A storage abroad
  (hydropower in Norway and the Alps) takes surplus and returns it later at a higher price.
  Import costs and export revenues enter the costs; the CO₂ of imports is shown separately
  (not in the German balance, as in the official statistics).
- **Flexible demand** (only with an influence token – a policy card, so from the stage in which it is played): electric cars and heat pumps
  shift demand within a day (5 / 10 / 15 / 20 GW, energy for 4 h at full load), industry cuts back in
  scarcity (4 / 6 / 8 / 10 GW, 300 €/MWh, at most 200 full-load hours per year). Without the token there is
  no demand flexibility.
- **Influence tokens**: climate resilience, accelerated innovation, hydrogen demonstration programme,
  hydrogen grid & imports (pipeline H₂ for converted gas turbines from 2035: 15 / 30 / 45 GW H₂
  ≈ 6 / 12 / 18 GW electricity, at 140 / 125 / 110 €/MWh H₂ ≈ 4.2 / 3.8 / 3.3 €/kg – assumption within the ranges of EWI 2025 and Fraunhofer HYPAT 2024, see DATA_SOURCES.md), acceptance & participation,
  European grid expansion, flexible demand – each once per game. 2 at the start; more cost 2 build tokens each, the money
  counts as programme costs in the generation and storage costs. Two groups: **policy & society** (acceptance,
  innovation, climate resilience, flexible demand) works from the stage in which the card is played; **infrastructure**
  (both hydrogen cards, European grid expansion) only from the next stage. Cards without any effect in the last stage
  (infrastructure, accelerated innovation) cannot be played there.
- **Rules & overview**: page `/regeln` (link on the start page, "Rules" tab for the teams,
  "Show rules" button for the game master for the projector). All numbers come from the current
  game settings.
- **Chance**: weather year (normal 2008: 60 %, difficult 1995: 30 %, extreme winter 2009: 10 % –
  adjustable), demand shock, disasters
  (storm/flood, cold dark doldrums, heat/drought) – the same for all teams. Protests
  and learning effects are team-specific.

---

## Data and assumptions

All numbers with sources are in `ptz/config/assumptions.yaml`; game parameters in
`ptz/config/game_default.yaml`.

| Area | Source |
|---|---|
| Wind and PV profiles (hourly) | ENTSO-E PECD 3.1 (TYNDP 2024), bidding zone DE00, weather years 1995/2008/2009 |
| Electricity demand (hourly) | TYNDP 2024 demand profiles (National Trends 2030/2040, Distributed Energy 2050), scaled to 560 / 760 / 875 / 925 TWh net electricity consumption excluding electrolysis (2030 according to the energy transition monitoring report 2025, afterwards middle path of the Grid Development Plan NEP 2037/2045), plus 6–7 % for grid losses and power plant own consumption (≈ 600 / 810 / 930 / 980 TWh); the CO₂-free share refers to this, as the official statistics refer to gross electricity consumption |
| Imports/exports | Synthetic neighbouring market from TYNDP demand and PECD weather of the 12 neighbouring bidding zones and the EU electricity mix (TYNDP 2024 NT+); interconnector capacity according to the TYNDP NT+ results, storage and offtake of the neighbours calibrated to the TYNDP trade volumes (see section 8 of the background document in `docs/`) |
| Gas turbines, electrolysis, cavern | PyPSA technology-data (OCGT, electrolysis, hydrogen storage underground), EUR 2025 |
| Run-of-river | TYNDP 2024 hydro inflows (PEMMDB DE00) |
| Fuel and CO₂ prices | TYNDP 2024 commodity prices (IEA WEO 2022 APS), from EUR 2021 to EUR 2025 with factor 1.18 (Destatis CPI). CO₂ price 134 / 154 / 173 / 186 €/t – well above the level of autumn 2026 (EU ETS ~80–90 €/t) |
| Emission factors | TYNDP 2024 CO₂ emission factors |
| Technology costs | PyPSA technology-data (mainly Danish Energy Agency technology data), EUR 2025 |
| Starting capacities | Federal Network Agency (BNetzA) power plant list (as of 26 June 2026); PV split 66 % rooftop / 34 % ground-mounted (Solarserver, Feb. 2026) |
| PV yields | One PECD profile; ground-mounted PV ×1.10 (~975 full-load hours), rooftop PV as PECD (~885 h) – assumption based on Fraunhofer ISE "Recent facts about photovoltaics in Germany" |
| Pumped hydro | Power plant list (9.9 GW incl. plants in AT/LU connected to the German grid); storage duration of 6 h is an assumption |

**Weather years:** the analysis `ptz/data/processed/weather_check.csv` shows: 2008 is the
mildest of the three years, 1995 more difficult (less wind, largest deficit over two weeks), 2009 extreme (very cold
winter, weakest wind week, highest peak and residual load – occurs roughly every 10–20 years). Hence: normal 2008 (60 %), difficult 1995 (30 %), extreme 2009 (10 %). The simulator in the
build phase always calculates with the normal year.

**Simplifications** (belong in the debriefing): Germany as one node without
grid bottlenecks; neighbouring countries only as a simplified market (no full European model);
perfect foresight of the model over the year; no unit commitment with
on/off states (coal as one block: min. 15 % output, ramp 40 % per hour); flexible demand only via the influence token and smaller than in the official studies; biomass can shift its
annual energy freely; existing gas power plants do not age; one PV profile for rooftop and
ground-mounted plants; reservoir hydropower (0.8 GW) not modelled; hydrogen only for electricity
(hydrogen imports only via the influence card with fixed capacity and price, no demand from industry or transport); home batteries not modelled;
coal as one block (lignite and hard coal together). Values marked "ASSUMPTION"
in `assumptions.yaml` are our own settings without a direct source.

**Supply gaps:** a linear model with storage can distribute a gap arbitrarily across hours.
So that the number of gap hours is unambiguous, unserved demand in
hours with higher demand is valued minimally (up to 1 %) cheaper – the gap then ends up in
the peak hours. The cost display always uses the full 10,000 €/MWh.

### Regenerating the data
Put the raw data (TYNDP/PECD/BNetzA, approx. 1.4 GB) in the folder `raw/`, then:
```bash
uv run --frozen python -m ptz.data.build_inputs               # everything (neighbouring market takes a few minutes)
uv run --frozen python -m ptz.data.build_inputs --neighbours  # only the import/export data
```
The processed data (`ptz/data/processed/`, approx. 1 MB) are already included – the raw data are not
needed for the game.

---

## Network and security on the game day
The game runs on your computer; the teams open it in the browser. While the game runs, every device in the same
network can reach your computer. So: a network with only the participants in it, and only the game port open.
**Do not switch the network to "Private" in Windows** – then everything ever allowed for private networks (e.g. file
sharing) is open to everyone in it. The game works in "Public" networks.

**1. Choose the network**

| Network | Suitability |
|---|---|
| Travel router with client isolation (e.g. OpenWrt "Isolate clients"), game computer connected by cable | best: teams reach only the game, not each other |
| Your own phone hotspot | good for small groups; the teams' devices can reach each other; mind the phone's device limit |
| Home network | fine for family and friends |
| Company or university network | only with your IT's approval; often devices cannot reach each other at all (guest Wi-Fi, eduroam) |

Own hotspot or router: a password just for the game; switch it off afterwards and change the password before the
next time.

**2. Start** – in network mode the start script
- asks which network the teams are in if the computer is in several (e.g. hotspot and company Wi-Fi). The game then
  listens only in that network and cannot be reached from the others; the QR code shows that address.
- warns about "Private" networks, very large networks and VPN adapters, and asks before starting in a company network.
- **Windows:** asks for administrator rights once (Windows prompt). Then it opens the game port in the firewall only for
  this network and only for the game's Python, and removes the rule again when the game ends (Ctrl+C or window
  closed). It also removes firewall blocks for the game's Python, which Windows creates when its firewall prompt is
  cancelled.
- **Linux** with ufw or firewalld: the same via `sudo` (asks for your password once). Without an active firewall nothing
  is changed.
- **macOS:** the macOS firewall only knows programs, not networks. If it asks whether Python may accept incoming
  connections, click "Allow" (after the game you can remove Python again: System Settings → Network → Firewall →
  Options).
- stops the server automatically after 8 hours (`-MaxHours` / `--max-hours`, `0` = never), so a forgotten server
  does not stay reachable.

**3. During the game:** when all teams have joined, click **Close joining** on the game master page – then nobody else
can join (teams already in keep playing; you can reopen it). Hovering over a team name shows the address of its
device; remove unknown teams with the bin icon. Wrong PINs and team codes are slowed down (together 10 per minute and
device).

**4. After the game:** Ctrl+C in the game window – the firewall rule disappears with it. Switch off the hotspot. The
folder `games/` keeps the game states with the team names (for the ranking after a restart): save or delete them after
the workshop – on the game master's "New game" page with **Delete finished games**, or the bin icon next to a running
game (test games, games stopped halfway). Game states unchanged for 30 days are deleted automatically when the game starts (other period: environment variable `PTZ_KEEP_DAYS`, `0` = never).

**Recommended once on Windows if people you do not know are in the network** (PowerShell as administrator; may stay
like this): turn off the old name lookups LLMNR and NetBIOS. Through them, other devices in the network can obtain
your Windows password hash. Applies to all network adapters; old file shares that are only found by their name may
then need their IP address.
```powershell
$k = "HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\DNSClient"
if (-not (Test-Path $k)) { New-Item $k -Force | Out-Null }   # -Force on an existing key would wipe its other values
Set-ItemProperty $k -Name EnableMulticast -Value 0 -Type DWord
Get-CimInstance Win32_NetworkAdapterConfiguration -Filter "IPEnabled=True" | Invoke-CimMethod -MethodName SetTcpipNetbios -Arguments @{ TcpipNetbiosOptions = [uint32]2 }
```
Also: Windows updates installed, the game started as a normal user (not "Run as administrator"), other programs that
accept connections (remote desktop, file sharing, other development servers) closed.

**Doing it by hand** (`-NoFirewall` / `--no-firewall`): the game changes nothing in the firewall and prints the commands
for the chosen network instead. Windows (PowerShell as administrator, in the game folder):
```powershell
.\firewall.ps1 -Port 8000 -Interface "WLAN" -RemoteAddress 192.168.43.0/24   # open (stays until -Off)
.\firewall.ps1 -Off                                                         # close after the game
```
Linux: `sudo ufw allow in on <interface> from <network> to <IP> port 8000 proto tcp`, afterwards
`sudo ufw delete allow …` (firewalld: `firewall-cmd --add-rich-rule=…`; the game prints the exact commands). Never run
`Remove-NetFirewallRule` without `-DisplayName` or `-Name`: without them it deletes **all** firewall rules.

**Teams cannot connect?**
1. The window shows a firewall warning or "not confirmed" → start again and confirm the Windows prompt, or open the
   port by hand (above).
2. Wrong network: the QR code shows an address from another network → start with `-Bind <IP>` / `--bind <IP>`.
3. VPN active (e.g. NordVPN, company VPN) → disconnect; some VPNs hide the computer in the local network.
4. The network keeps devices apart (guest Wi-Fi, eduroam, company Wi-Fi) → own hotspot or router.
5. Company laptop without administrator rights, or the IT manages the firewall (the window says so) → ask your IT or
   use another computer.
6. "Invalid HTTP request received" in the window is harmless – a browser tried HTTPS. Type the address with `http://`.
7. "Invalid host header": the game only answers to its IP address (and `localhost` on the game computer) – use the
   address from the window or the QR code, not a computer name.

**Note for the teams** (e.g. on a slide):
- Only a browser is needed, nothing to install. If Windows asks whether the computer should be discoverable in this
  network: **No**.
- A made-up team name – no real names, never a password.
- "No internet" in the game network is normal; briefly switch off other Wi-Fi networks that connect automatically.
- Use the device only for the game while connected, and never click through a security warning. Afterwards "forget"
  the network.

**Computing power:** one year takes approx. 10–20 s per team; several teams run in parallel on all processor cores (up
to ~1.2 GB of memory per calculation; the game limits the number of parallel calculations automatically by cores and
free memory). A laptop with 8 cores and 16 GB handles ~10 teams in a few minutes.

## Security (short version)
- **Installation:** all of the roughly 100 packages come from PyPI and are installed with `uv sync --frozen` exactly in the
  versions from `uv.lock`, each with a SHA-256 checksum. Only pre-built
  packages (wheels) are installed – enforced by `no-build = true` in `pyproject.toml` –, so nothing is compiled or
  executed during installation. If a wheel were ever missing, the setup stops with an error instead. New
  versions are only taken after one week (`exclude-newer` in `pyproject.toml`), because
  tampered releases are usually discovered within a few days. Everything ends up in the
  project folder (`.venv`) or with uv in the user folder – no administrator rights needed. uv
  uses its own Python (not the one from the Microsoft Store or an existing system Python).
- **Participants** only need a browser. The pages load nothing from the internet (all
  scripts come from the game master's computer); nothing is downloaded or installed and
  no account is created. Only a session cookie is stored (team membership and language).
  Team names are cleaned and shown as text everywhere.
- **Game master computer:** the server only provides the game pages (no file sharing,
  no uploads, no commands). In network mode it listens only in the chosen network. On Windows and Linux the start
  script opens only the game port, only for that network and only while the game runs; on macOS the firewall can only
  allow Python as a whole, and with `-NoFirewall` you manage the firewall yourself. Everyone in that network can reach
  the game – therefore use your own hotspot/router network and close joining once all teams are in (see
  [Network and security](#network-and-security-on-the-game-day)).
- **Administrator rights for the firewall (Windows):** `firewall.ps1` runs with administrator rights from the game
  folder. Anything that can change files in your user profile could change it beforehand – as with every script you
  run as administrator. If you do not want that: `-NoFirewall` and a firewall rule set up once by hand.
- The connection is unencrypted (HTTP in the local network); in your own Wi-Fi only its password (WPA2/WPA3) protects
  it from outside. So do not use real names or passwords as team names.

## For developers
```
ptz/config/      Assumptions with sources (assumptions.yaml), game parameters (game_default.yaml)
ptz/data/        Data pipeline (build_inputs.py) and processed data
ptz/engine/      PyPSA model (model.py): dispatch, imports/exports, key figures
ptz/game/        Game rules, chance, ageing, points (core.py); runner.py (simulation, hints)
ptz/server/      Web interface (NiceGUI): app.py (pages), cli.py (start), runtime.py (game states,
                 parallel simulation), player/ (team page, one module per tab), host.py (game master),
                 settings.py (new game, presets), facilitator.py (notes for the game master), projector.py,
                 standings.py, replay.py, rules.py (/regeln), widgets.py, charts.py, theme.py, security.py,
                 netsetup.py (network mode)
firewall.ps1     Windows firewall rule for the game port (run by the start script, or by hand)
ptz/i18n.py      Language switch: tr("German text {0}", value) translates at display time; English in i18n_en.py
                 (key = original German text). New text → add it to i18n_en.py; tests/test_i18n.py
                 reports missing translations.
ptz/calibration/ Bots for calibration
docs/            PDFs for the game day; sources in docs/src/ (see below)
optimizer/       Offline tool for the game master: cheapest plan that reaches all goals (optional, see its README)
tests/           uv run --frozen pytest   (test_pages.py: simulated users on the real pages;
                 test_network.py, test_resolution.py: network mode, recalculation)
```
How the parts work together (layers, how pages stay up to date, rules of thumb): [ARCHITECTURE.md](ARCHITECTURE.md).
Code comments, console output, setup and network scripts are in English; the web interface switches between German and English. The German texts in `tr("…")` and in the label tables are the translation keys and must not be translated.
The Python package is called `ptz` for historical reasons (working title of the project).

**Documents (PDFs):** do not edit the PDFs in `docs/` – edit the sources in `docs/src/` (Markdown, one file per
language: `kurzanleitung`, `spickzettel`, `hintergrund`; layout in `style.css`) and rebuild with
`uv run --frozen python docs/build_docs.py` (optionally a part of the name, e.g. `… build_docs.py spickzettel`). Numbers
such as thresholds, tokens and technology costs are filled in from the game's settings (`{{ … }}` placeholders), so
the documents follow changes to `game_default.yaml`. The rules PDF is the game's own rules page printed (`/regeln`).
Printing needs Microsoft Edge or Google Chrome (another browser: environment variable `PTZ_BROWSER`).

### Updating dependencies (security fixes)
`uv.lock` pins every package version, so a later installation gets exactly the same versions – also when newer
versions with security fixes exist. Updates therefore happen only when the repository is updated:

- **Get notified:** in the GitHub repository, enable *Dependabot alerts* (Settings → Advanced Security). GitHub reads
  `uv.lock` and sends an e-mail when a used version has a known vulnerability.
- **Update** (when there is an alert, or e.g. before a new workshop season):
  1. In `pyproject.toml`, set `exclude-newer` to a date about one week ago (cooldown against freshly published,
     possibly tampered releases) and remove or update exceptions in `exclude-newer-package`, if any.
  2. Run `uv lock --upgrade`, then `uv sync --frozen` and `uv run --frozen pytest`.
  3. Python: set the newest 3.13 patch release in `.python-version` (`uv python list 3.13` shows it; Python security
     fixes, e.g. for TLS certificates, only arrive this way). If uv does not know it yet, update uv and raise
     `UvVersion` / `UV_VERSION` in `setup.ps1` and `setup.sh` (also with a one-week cooldown).
  4. Play one stage as a test, then commit `pyproject.toml`, `uv.lock`, `.python-version` and the setup scripts.

  If a new version is only available as source code (no pre-built wheel), `uv sync` stops with an error because of
  `no-build = true`; keep the previous version in that case (e.g. `uv lock --upgrade-package <other packages>`).

---

## What the game is and isn't

Zero45 is a **learning game**. It makes the trade-offs of the energy transition tangible – security of supply,
climate protection and costs, under uncertainty – and is meant to start discussions. It is **not a forecast and not a
policy recommendation**. Please keep the following in mind when you discuss results:

- **Costs** cover only generation and storage. Grids, taxes, levies, grid fees and retail margins are missing, so the
  game's €/MWh cannot be compared with electricity prices, and total costs are far below whole-system studies.
- **Model:** Germany as one node ("copper plate", no grid bottlenecks), perfect foresight over the year, one weather
  year per stage, no power plant outages. Power plants (except coal) can start instantly and have no minimum output.
  Supply gaps are therefore rather a lower bound.
- **Simplified:** neighbouring countries as one synthetic market, hydrogen only for electricity, flexible demand only via
  an influence card, no nuclear power and no CCS (see "Simplifications" above).
- **Data and assumptions** reflect official sources as of 2026 (TYNDP 2024, BNetzA, NEP, PyPSA technology-data) and will
  age. Every value and its source is in `ptz/config/assumptions.yaml`; own settings are marked `ASSUMPTION`.
- **Chance** (weather year, demand, disasters, protests) decides a lot in a single game – as in reality.

A longer discussion (calibration, comparison with official scenarios, questions and answers) is in the background
document in `docs/`.

## Disclaimer

Zero45 is provided **"as is", without warranty of any kind**, express or implied (see sections 11 and 12 of the
[GPL](LICENSE)). **Use it at your own risk.** To the extent permitted by law, the authors are not liable for any
damage arising from its use, including damage to computers or other devices, loss of data, network or security
problems, or decisions based on the game's results.

Please note in particular:
- The setup installs software (uv, a Python version and about 100 packages from PyPI) into the game folder and into
  your user profile. It needs no administrator rights. In network mode the start script asks for them once to open the
  game port in the firewall and removes the rule when the game ends; with `-NoFirewall` it changes nothing.
- If you open the firewall by hand (`-NoFirewall`), close it again after the game (`.\firewall.ps1 -Off`).
- While the game runs, every device in the same network can reach the game pages, and the connection is unencrypted.
  Use your own router or hotspot and stop the server after the game.
- A simulation needs up to ~1.2 GB of memory per process; on weak laptops reduce the number of processes (`-Workers`).
- The game's results are no legal, financial, investment or policy advice.

## Credits

- **Original game:** “Path to Zero – The Electricity Decarbonization Game”, created and designed by
  [Jesse D. Jenkins](https://mae.princeton.edu/people/faculty/jenkins), developed by the
  [Princeton ZERO Lab](https://zero.lab.princeton.edu/) and the Princeton Research Software Engineering Group,
  <https://github.com/PrincetonZEROLab/Path-to-Zero>, licensed under GPL-2.0.
  Zero45 adopts the game concept (stages, build tokens, influence ("shaping") tokens, social backlash, shared chance,
  scoring on reliability, clean energy and cost, the stage board) and some mechanics and parameters (backlash risk
  levels, effects of the resilience and acceptance cards). The code (Python instead of Julia), the electricity market
  model, the German and European data, the neighbouring market, hydrogen, the web interface and the bilingual version
  are new. No code from the original was copied.
- **Data:** ENTSO-E and ENTSOG (TYNDP 2024, PECD 3.1, CC BY 4.0), Bundesnetzagentur (Kraftwerksliste, Datenlizenz
  Deutschland), PyPSA technology-data, Danish Energy Agency and others – details and attribution in
  [DATA_SOURCES.md](DATA_SOURCES.md).
- **Software:** [PyPSA](https://pypsa.org), [linopy](https://github.com/PyPSA/linopy), [HiGHS](https://highs.dev),
  [NiceGUI](https://nicegui.io), [Plotly](https://plotly.com/python/), pandas, NumPy, [uv](https://docs.astral.sh/uv/)
  and many more open-source packages (mainly MIT, BSD, Apache, MPL and PSF licences).
- **Development:** Manuel Lerschmacher. The code and documents were written with substantial help from the AI
  assistant Claude (Anthropic); design decisions, testing in workshops and responsibility lie with the author.

## How to cite

If you use Zero45 in teaching or research, please cite it – GitHub shows a "Cite this repository" button based on
[CITATION.cff](CITATION.cff). Please also cite the original game “Path to Zero” and the data sources.

## License

Copyright (C) 2026 Manuel Lerschmacher

This program is free software; you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation; either version 2 of the License, or (at your option) any later
version. This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the
implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE)
for more details.

In short: you may use, copy, change and pass on Zero45 freely, also commercially. If you pass on a changed version,
it must again be under the GPL with its source code, and the copyright and credit notices must be kept.

The data in `ptz/data/processed/` keep their own licences (CC BY 4.0 and Datenlizenz Deutschland – Namensnennung);
see [DATA_SOURCES.md](DATA_SOURCES.md).
