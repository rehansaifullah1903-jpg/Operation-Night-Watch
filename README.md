# Operation Nightfall — CS-272 Artificial Intelligence Semester Project

A stealth game in which every enemy decision comes from an algorithm on the CS-272 syllabus. A three-person squad slips into an enemy base at night, steals an intel briefcase and reaches the extraction helipad. You can play from above (third person) or through the squad leader's eyes (first person).

The enemy is an AI **commander** that:
- designs the base with **linear programming** and a **CSP**,
- decides where to send extra patrols using **game theory**,
- tracks you through noisy motion sensors with **Bayesian filtering (an HMM)**,
- hunts you with drones that path-find with **A\*** and chase with **minimax + alpha-beta**,
- and, when the mission ends, replays its **Viterbi** reconstruction of the route you took.

Every algorithm is written from scratch in `src/ai/` (no AI libraries). Each one has a textbook test and an experiment with a graph, and an **ablation study** measures what each component adds to the enemy. Every line of the game is our own. Graphics use CC0 assets; the sound is synthesised in code.

## Course topics → where they are in the game

| Course topic | In the game | Code | See it live | Evidence |
|---|---|---|---|---|
| Intelligent agents | Turrets are **simple reflex** agents, drones are **goal-based**, the commander is **utility-based** | `src/agents.py` | Watch the drones switch patrol → investigate → chase | [AI design](docs/AI_DESIGN.md#1-intelligent-agents) |
| Search: BFS, UCS, Greedy, A* | UCS finds the squad's safest route through the danger map; drones travel with A* | `src/ai/search.py` | **P** shows the UCS route, **I** shows A* nodes expanded | `experiments/results/search_comparison.png` |
| Adversarial search: Minimax, alpha-beta | A drone that spots you chases you with depth-4 minimax and alpha-beta pruning | `src/ai/adversarial.py` | **T** draws the drone's minimax tree during a chase | `experiments/results/alphabeta_pruning.png` |
| Game theory | Commander vs squad corridor game (payoff matrix, dominance, saddle point, Nash); the drone alarm **Prisoner's Dilemma**; the **sequential** version solved by backward induction | `src/ai/game_theory.py` | **G** shows all three | `game_theory_corridors.png`, `ablation_study.png` |
| Linear programming: Simplex | Buys the defence mix within a budget; also solves the Nash equilibrium (with dual values) | `src/ai/lp.py` | **I** shows the pivots and threat score | `experiments/results/lp_budget.png` |
| CSPs: backtracking, MRV, LCV, forward checking, AC-3 | Places defences in the 8 × 6 sectors; alarm channels are a **map-colouring** CSP | `src/ai/csp.py`, `src/level_design.py` | **I** shows assignments and backtracks; sensor lights show the channels | `experiments/results/csp_heuristics.png` |
| Probability and Bayes' rule | Sensor model: P(fire \| squad nearby, noise); your speed changes how loud you are | `src/agents.py` (`Sensor`) | The **STILL / WALK / RUN** tag on the detection panel | [AI design](docs/AI_DESIGN.md#6-probability-hmms-and-viterbi) |
| Hidden Markov Models | The commander's belief over the squad's position, updated every 0.25 s; a **particle filter** for comparison | `src/ai/hmm.py`, `src/ai/particle_filter.py` | **B** shows the belief heatmap; the minimap shows it too | `hmm_tracking.png`, `particle_filter_vs_hmm.png` |
| Viterbi | After the mission: the most likely route the squad took | `src/ai/hmm.py` | End screen: your path vs the Viterbi guess | `experiments/results/hmm_tracking.png` |

Full explanations, design decisions and measured results are in **[docs/AI_DESIGN.md](docs/AI_DESIGN.md)**.

## Run it

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd src
python main.py
```

Pygame wheels are reliable on Python 3.12; very new Python versions may not have one yet.

**Flow:** menu → **commander's briefing** (watch the LP, CSP, map colouring and game theory build your level) → deploy → mission → after-action report with the Viterbi replay. Or double-click the packaged app (see *Demo kit*).

| Key | Action |
|---|---|
| Mouse (third person) | Steer the squad. The further the cursor, the faster it moves: slow is quiet. Sprinting uses stamina (about 4 s). |
| W A S D, Shift, mouse (first person) | Move, run, look |
| V | Switch first / third person |
| M | Full map |
| P | Safest route (UCS) |
| B | The commander's belief map (HMM) |
| G | Corridor game: payoff matrix and Nash strategy |
| T | Think mode: drones' A* explored cells and paths, and a chasing drone's minimax tree |
| I | Live statistics from every algorithm |
| Esc | Back to the menu |

**Goal:** grab the glowing briefcase (about halfway along the safe route), then reach the **H** helipad. Sweeping laser turrets, moving searchlights and hidden mines are deadly on contact, and a drone that catches you ends the mission. Standing still makes sensors far less likely to fire and drones only spot a still squad up close, so sneaking is the strongest way to play (see the balance results).

## Tests and experiments

```sh
python -m pytest tests -q                       # 30 tests: textbook cases for every algorithm + game contracts
python experiments/search_comparison.py         # BFS vs UCS vs Greedy vs A*
python experiments/csp_heuristics.py            # plain backtracking vs MRV, LCV, forward checking, AC-3 (+ Sudoku)
python experiments/lp_budget.py                 # optimal defence mix and shadow prices
python experiments/game_theory_corridors.py     # Nash mixed strategy vs pure strategies
python experiments/alphabeta_pruning.py         # minimax vs alpha-beta node counts by depth
python experiments/hmm_tracking.py              # filtering vs Viterbi accuracy by squad noise
python experiments/particle_filter_vs_hmm.py    # particle filter vs the exact HMM
python experiments/balance_check.py             # sneak vs walk vs run, 100 levels each, with 95% CIs
python experiments/ablation_study.py            # what each AI component adds (900 headless missions)
python experiments/ga_baseline.py               # a genetic-algorithm level generator, kept as a baseline
```

The tests and a headless smoke test run on every push and pull request (`.github/workflows/tests.yml`).

## Demo kit

- **One-click app:** `sh scripts/build_app.sh` builds `builds/Operation Nightfall.app` (on Windows, an `.exe` folder). Nothing else needs installing on the presentation machine.
- **Demo video:** `python scripts/record_demo.py` records a scripted mission showing every overlay into `builds/demo.mp4`.
- **Headless bot:** `experiments/bot.py` plays the game without a window, for experiments and CI.

Each script writes a CSV and a PNG to `experiments/results/`.

## Project layout

```
src/
  ai/                 the course algorithms, pure Python + numpy, no pygame
    search.py  csp.py  lp.py  game_theory.py  adversarial.py  hmm.py
    particle_filter.py
  level_design.py     the commander's base design: LP -> CSP -> map colouring -> UCS -> game theory
  agents.py           ReflexTurret, PatrolDrone, Sensor, Commander
  world.py            the game rules, headless (World.step); used by the game, the bot and CI
  entities.py         Squad, Intel, Camera, Searchlight
  minefield.py        hidden minefields
  main.py             window, input, drawing; menu -> briefing -> mission
  first_person.py     first-person (raycast-style) view
  hud.py              HUD, overlays, briefing, minimax tree, mission screens, Viterbi replay
  menu.py audio.py paths.py
  rope_optimizer.py   a genetic-algorithm level generator (baseline only, not used by the game)
tests/                pytest suite (37 tests)
experiments/          one script per topic, the bot, balance and ablation studies + results/
scripts/              app build and demo-video recording
docs/AI_DESIGN.md     how and why each algorithm is used, with results
docs/tasks/           who owns what
docs/report/          report sections
assets/               crosshairs, textures (all CC0, see assets/CREDITS.md)
```

## Team

| Member | Owns | Course topics |
|---|---|---|
| 1. Muhammad Rehan (repo lead) | `ai/search.py`, `ai/csp.py`, `ai/lp.py`, `level_design.py`, `main.py` | Search, CSPs, Linear programming |
| 2. Abdul Rahman Haider | `ai/adversarial.py`, `ai/game_theory.py`, `PatrolDrone` | Adversarial search, Game theory (incl. Prisoner's Dilemma, sequential games) |
| 3. Abdullah Ijaz | `ai/hmm.py`, `ai/particle_filter.py`, `Commander`, `Sensor`, `ReflexTurret`, `menu.py`, `audio.py` | Intelligent agents, Probability, HMMs, Viterbi |

Task sheets: [`docs/tasks/`](docs/tasks/). Rules: work on your own branch (`member1/2/3`), open a pull request into `main`, run the tests before every PR, never commit `.venv/` or `__pycache__/`.
