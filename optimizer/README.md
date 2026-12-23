# Optimizer: the cheapest plan that reaches all goals

An offline tool for the game master. It searches the build plan (2030–2045) with the lowest costs that reaches 5 points
for climate protection and for security of supply in every stage. It is not part of the running game: nothing in `ptz`
imports this folder, so you can delete it or ship the game without it.

**Spoiler:** the result is a very good solution of the game. `results/` and `cache/` are therefore not in the repository.

## Start

From the main folder of the game (after `setup`):

```
uv run python -m optimizer                                  # cards h2_demo + flex, both played in 2030
uv run python -m optimizer --cards h2_grid flex             # other cards
uv run python -m optimizer --cards h2_demo flex h2_grid:2040   # third card, played in 2040 (costs 2 build tokens)
uv run python -m optimizer --all-cards                      # all sensible combinations, over night
uv run python -m optimizer --check                          # do the stored results still hold for the current game?
uv run python -m optimizer --bound                          # how much better could the best plan be at most?
```

- **Duration:** about half an hour per card combination, up to one and a half hours if the starting points disagree. Close other heavy programs; four
  processes need about 3 GB of memory together.
- **Interrupted?** Start the same command again, finished searches are kept in `cache/`.
- **Result:** `results/<cards>.md` (to read), `.json` (to replay) and `results/overview.md` (all combinations).
- **More options:** `--help`, for example `--margin 1` for a plan 1 Mt below the CO₂ limits.

## What the result means

- It is optimized for the normal weather year (2008) and then played through the real game rules for all three weather
  years.
- Protests, disasters, the random change of demand and random learning are left out. In a real game a plan with many tokens
  for one technology is likely to trigger protests. The result is a benchmark, not a strategy.
- It is a good plan found by a search from several starting points, **not a proven optimum**.
- The plan sits close to the limits, because every reserve costs money.

## How it works

**1. The game's own model.** `build_dispatch()` in `ptz/engine/model.py` gives the hourly model of a stage year without
solving it. Capacities only move its limits, exactly linearly. So each model is built once and then solved again and
again with other limits. The solver starts from its last solution: about one second instead of ten.

**2. Slopes and cuts (Benders decomposition).** With each solution the solver returns what one more MW of every
technology is worth. Costs and slopes give a straight line that never lies above the true dispatch cost, for any plan.
The highest of all collected lines is the estimate of the dispatch cost. A small linear problem with about 60 decisions
then chooses the build plan.

**3. Small, checked steps.** The game runs the cheapest plants, not the cleanest. CO₂ is therefore only a consequence of
the plan and has no such lines. Its slopes are measured (one extra solve per capacity) and used only for small steps.
Each step is calculated with the real dispatch: better plans are kept and the next step may be larger, otherwise it gets
smaller. Learning is part of the slopes: a token also makes later tokens of the same technology cheaper.

**4. Several starting points.** CO₂ and learning can create several local optima. The search starts from very different
recipes, if necessary also from mixtures of good results, and ends when the best value was found more than once. At first
it may miss the goals a little: otherwise it gets stuck at the limits.

**5. Whole tokens.** One token is a lot, for example 15 GW of gas turbines. The best plan is therefore rounded in several
ways. Then tokens are exchanged between technologies and stages, first one, then two at a time, until no exchange helps.
The sliders (kept old plants, conversion) are adjusted each time.

**6. Replay.** `replay.py` plays the plan through `ptz.game.core` with the real model. Only this result is reported.

## Files

| File | What |
|---|---|
| `adapter.py` | The only connection to the game: rules, numbers, the hourly model as plain arrays |
| `dispatch.py` | One stage year as a fast function of its capacities; four processes in parallel |
| `plan.py` | Build plan: rules, costs, capacities with learning, the small linear problem |
| `search.py` | Starting points, checked steps, whole tokens |
| `bound.py` | Lower bound for a found plan (with its learning) |
| `replay.py`, `report.py` | Play the plan in the game; reports and check of stored results |
| `tests/` | Does the optimizer still fit the game? |

## When the game changes

- **Taken over automatically:** prices, costs, demand, weather, tokens, goals, cards, new linear rules in the dispatch.
- **Needs a change in `plan.py`:** new rules for building. The tests show it, or the replay stops with "Refused".
- **Ends the method:** on/off decisions in the dispatch (integer variables), or a capacity that does not act linearly.
  The program then stops with `NotLinear`.

Tests: `uv run --frozen pytest optimizer` (6–8 minutes).
