# Zero45 – how the code fits together

A map for anyone who changes the game. The READMEs explain how to install and play.

## Layers

Calls only go downwards:

```
ptz/server/app.py          web pages (routes), language, page frame
ptz/server/player/ host.py projector.py ...   what each audience sees
ptz/server/runtime.py      running games in memory, saving, solver processes
ptz/game/core.py runner.py tips.py game rules, scoring / bridge to the model / tips
ptz/engine/model.py        power system model (PyPSA + HiGHS), one year hour by hour
```

- **Engine** (`ptz/engine/model.py`): takes a portfolio, a weather year, a demand change and a disaster, and solves
  8,760 hours. Knows nothing about the game. `simulate()` = `build_dispatch()` (model without solving) +
  `solve_dispatch()` (HiGHS) + key figures.
- **Game rules** (`ptz/game/core.py`): pure Python, no web code. A whole game is one dictionary, the *state*
  (settings, phase, stage, events, teams with plan, history, investments). Every change is a function on that
  dictionary (`add_team`, `change_build`, `set_influence`, `start_stage`, `book_stage` …). Most tests run here.
- **Runner** (`ptz/game/runner.py`): turns a team's plan into model input; hydrogen balance, week shortcuts, the week for
  the replay.
- **Tips** (`ptz/game/tips.py`): the 💡 tip (what costs the most points, the lever that helps most) and the "Why?"
  lines, for the simulator and the results. If you change a lever or its limits, check it with the model;
  `tests/tip_cases.json` holds 24 situations from real games.
- **Runtime** (`ptz/server/runtime.py`): one `Runtime` per running game (key: PIN). Holds the state plus what is
  not saved (hourly results, simulator results, connected devices). Closes a stage by sending all teams to a pool of
  solver processes, saves the state as JSON (bundled, 2 s delay; at once when phase or stage change) and the hourly
  results as `.npz` in `games/<PIN>/`.

## Pages

| File | What |
|---|---|
| `server/app.py` | All routes: `/` `/regeln` `/join` `/play/<PIN>` `/solo` `/host` `/beamer` `/auswertung/<PIN>`; `page_frame()` (CSS, language) |
| `server/player/` | Team page (also the single-player game), one module per tab – start with `page.py` |
| `server/host.py` | Game master page of a running game: controls, team list, results |
| `server/facilitator.py` | Facilitation notes on the game master page: what to say and watch per stage and phase, live hints from the teams' plans |
| `server/settings.py` | Settings for a new game, presets (built-in and own), system check |
| `server/projector.py` | Projector view: what the whole room may see |
| `server/standings.py` | Results of all teams (ranking, podium, charts, debrief) – game master and projector |
| `server/final.py` | End of the game for everyone: final view on team devices (tab "Endstand"), printable page `/auswertung/<PIN>`, download buttons |
| `server/export.py` | Excel workbook with all results (ranking, stages, fleets, chance) |
| `server/replay.py` | Optional week replay on the projector |
| `server/rules.py` | Rules page, stage banner, goal tiles, stage timeline |
| `server/widgets.py` | Small building blocks used on several pages (dialogs, event lines, timer, team link …) |
| `server/charts.py` | All Plotly charts |
| `server/theme.py` | Names, icons, colours, number format, CSS – no page elements |
| `server/security.py` | Who may open the game master page; brakes for PINs, team codes, passwords; headers |
| `server/options.py` | Server options from the command line (`ARGS`) |
| `server/cli.py` | Start: command line, network set-up, start-up and shutdown tasks |
| `server/netsetup.py` | Network mode: choice of network, warnings, firewall |

### How pages stay up to date

NiceGUI keeps one connection per browser tab; every element lives on the server. There are no messages between
pages: all pages of a game look at the same `Runtime` in memory. Every change calls `rt.touch()`, which raises
`rt.version`. Each page runs a 1-second timer, compares the version (or its own view of the game) with what it has
drawn and redraws only the parts that changed (`@ui.refreshable`).

The team page separates two kinds of change (see `TeamPage.tick`): the game moved on (phase, stage, results →
redraw the page) or only the team's plan changed on another device (`rev` → redraw the cards, keep scroll position,
wait while this device is in the middle of an input).

### Team page (`server/player/`)

`TeamPage` (in `page.py`) builds the page once and keeps what this device shows (open tab, what was drawn last).
Each tab is a class with a `show()` method (`BuildTab`, `InfluenceTab`, `SimulatorTab`, `ResultsTab`,
`HistoryTab`); `Tab` gives them short names for the page's state. Every change of the plan goes through
`TeamPage.act(fn, …)` (buttons: redraw the tab) or `act_quiet` (sliders: redraw only the side panel, so dragging
is not interrupted), with `fn` from `core.py`.

## Optimizer (`optimizer/`)

An offline tool for the game master, not part of the running game: searches the cheapest plan that reaches all climate and
gap goals. It uses `build_dispatch()` and the functions of `core.py`; nothing in `ptz` imports it, so the folder can be
deleted. Its results stay local (spoiler). Its tests show when a change of the model or the rules needs a change there.
See `optimizer/README.md`.

## Rules of thumb

- **Game logic belongs in `core.py`**, not in the pages; a page calls a core function and redraws.
- **Texts**: write German in `tr("…")`; add the English version to `ptz/i18n_en.py`. `tests/test_i18n.py` lists
  missing ones. Texts kept in tables (`TDict`, `TList`) are translated when read.
- **No user text in `ui.html()`** (team names!) – use `ui.label`, or `html.escape` it. `kv()` is HTML too.
- **Dialogs** go into a container that is not rebuilt (`dialog_host`), otherwise the next refresh closes them;
  `widgets.ask()` is the standard yes/no dialog.
- **Markers** (`.mark("add_onwind")`) name elements for the page tests.
- **New setting**: default in `ptz/config/game_default.yaml`, field in `settings.py`, use `cfg.get(key, default)`
  where old saved games may lack it.
- **Documents**: the PDFs in `docs/` are built by `docs/build_docs.py` from `docs/src/*.md` (Jinja placeholders filled
  from the game settings, see `context()`; Markdown → HTML → PDF with headless Edge/Chrome). The rules PDF prints the
  page `/regeln?lang=de&druck=1` (print mode: A4, no language button or contents line, details opened). When a rule
  or number changes, rebuild the PDFs.

## Tests

```
uv run --frozen pytest tests          # the game (~3 min)
uv run --frozen pytest optimizer      # does the optimizer still fit the game? (~7 min)
uv run --frozen pytest -m "not slow"  # without full solver runs (~1 min)
```

- `test_core.py` – rules, scoring, codes, presets; `test_resolution.py` – closing stages, saving, failures;
  `test_network.py` – network mode and security; `test_i18n.py` – translations; `test_tips.py` – tips; `test_full_game.py` (slow) – whole
  games with disasters.
- `test_pages.py` – simulated users click through the real pages (team, game master, second device, projector,
  single player). No browser; the solver is replaced by one stored result (`page_support.py`, `page_app.py`).
