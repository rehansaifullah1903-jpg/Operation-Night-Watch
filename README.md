# Operation Nightfall — AI for Security Patrol Planning

**CS-272 Artificial Intelligence · Semester Project · NUST SEECS · Instructor: Dr. Sohail Iqbal**

**Team:** Muhammad Rehan, Abdul Rahman Haider, Abdullah Ijaz

**Links:** YouTube demo: *added after upload* · Slides: *added at submission*

An AI security commander defends a night-time base against an infiltration team. It plans the defences, randomises its patrols, tracks intruders through noisy motion sensors and chases them with drones. Every decision it makes comes from an algorithm in the course, and the whole system runs as a playable stealth game, so you can watch it think.

![Commander's briefing: LP budget, CSP placement and the Nash strategy](docs/img/briefing.png)

---

## 1. Problem

**What we solve.** A security team has limited resources (guards, cameras, sensors, patrol drones) and a site to protect. It must decide:

1. what to buy;
2. where to put it;
3. how to patrol unpredictably;
4. how to find an intruder it can't see directly, only through unreliable sensors;
5. how to catch them.

**For whom.** This is aimed at:

- **Security planners** for facilities such as depots, campuses and airports, who need defences and patrols that an intruder can't predict.
- **Game designers**, who need enemies that act believably from what they actually sense instead of cheating with perfect knowledge.

**Why it matters.** Predictable patrols get exploited. Game-theoretic randomised patrolling is used in real deployments, such as ARMOR at Los Angeles International Airport (Pita et al., 2008). Tracking a hidden target from noisy sensors is the same HMM filtering problem studied in robotics. Our game is a safe, measurable test bed for these ideas: we can play thousands of missions and count how often the intruder gets through.

## 2. AI techniques and why we chose them

The enemy commander is a pipeline. Each step uses the course technique that fits that sub-problem:

| Sub-problem | Technique (course topic) | Why this technique | Code |
|---|---|---|---|
| What defences to buy within a budget | **Linear programming**, our own tableau Simplex | A linear objective (threat) under linear limits (budget, stock); the dual values explain which limit binds | `src/ai/lp.py` |
| Where to place them on the 8 × 6 sector grid | **CSP**: backtracking + MRV + AC-3; alarm channels as **map colouring** | Hard rules (heavy defences may not touch, count limits, a path must exist) are constraints, not a score | `src/ai/csp.py`, `src/level_design.py` |
| Which corridor to reinforce | **Game theory**: payoff matrix, dominance, saddle point, **Nash** mixed strategy solved with the LP; a **Prisoner's Dilemma** for alarm sharing; a **sequential game** by backward induction | No level has a saddle point, so the only safe plan is to randomise, as in real patrol scheduling | `src/ai/game_theory.py` |
| Safest route and drone travel | **Search**: BFS, UCS, Greedy, **A\*** | UCS gives the least-danger route; A* with an admissible heuristic plans drone travel fast | `src/ai/search.py` |
| Where is the intruder? | **Bayes' rule, HMM filtering**; **Viterbi** after the mission; a particle filter for comparison | The commander never sees the squad, only sensors that fire with a probability that depends on distance and noise | `src/ai/hmm.py`, `src/ai/particle_filter.py` |
| Catching a spotted intruder | **Minimax with alpha-beta** pruning, now also with walls | A chase is a two-player zero-sum game; alpha-beta keeps it real-time | `src/ai/adversarial.py` |
| Who does what | **Intelligent agents**: reflex turrets, goal-based drones, a utility-based commander | Each unit gets the simplest agent design that does its job | `src/agents.py` |

Every algorithm is written from scratch in Python (numpy only, no AI libraries) and checked against a textbook example in `tests/test_ai_algorithms.py`.

## 3. Environment and data

We use a **self-developed simulator**, the game itself. There is no external dataset: every level is generated from a seed, so every result can be reproduced exactly.

| | |
|---|---|
| **World** | 3,000 × 2,400 px base; the 40 × 30 cell grid (1,200 cells) is used by search and the HMM; the 8 × 6 sector grid (48 sectors) is used by the CSP |
| **State** | Squad position, speed (still / walk / run) and stamina; every turret, searchlight, mine, sensor and drone; the commander's belief over the 1,200 cells |
| **Observations** | About 47 motion sensors. Each fires with a probability that depends on distance and on how loud the squad is: running is loud, standing still is nearly silent |
| **Actions** | Squad: move in any direction at any speed. Commander: dispatch drones. Drones: 4-way moves when chasing |
| **Difficulty** | Easy / Medium / Hard change the LP budget (36 / 70 / 92) and the drones' speed and sight |
| **Pre-processing** | The map is turned into a danger grid for UCS, sensor readings into likelihood grids for the HMM, and the board into a grid game for minimax |
| **Evaluation data** | A headless bot (`experiments/bot.py`) plays the same seeded levels without a window (about 0.1 s each), so we can run hundreds of missions per setting |

## 4. Install and run

You need Python 3.12; pygame does not yet have wheels for newer versions.

```sh
git clone https://github.com/rehansaifullah1903-jpg/Operation-Nightfall.git
cd Operation-Nightfall
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest tests -q            # 39 tests
cd src && python main.py             # play
```

**Flow:** menu (pick a difficulty) → **commander's briefing**, which replays the LP, CSP, map colouring and Nash draw that built your level → mission → after-action report with the Viterbi replay.

| Key | Action |
|---|---|
| Mouse (third person) | Steer: the further the cursor, the faster and louder you move |
| W A S D, Shift, mouse (first person) | Move, run, look |
| V | Switch between first and third person |
| P | Safest route (UCS) |
| B | The commander's belief map (HMM) |
| G | Game theory: payoff matrix, Nash mix, sequential game, Prisoner's Dilemma |
| T | Think mode: the drones' A* searches and a chasing drone's minimax tree |
| I | Live statistics from every algorithm |
| M | Full map |
| Esc | Back to the menu |

**Goal:** grab the intel briefcase and reach the helipad (H). Lasers, searchlights and mines end the mission on contact, and so does a drone that catches you.

## 5. Evaluation

**Main metric:** the **intruder success rate**, the share of missions the bot wins on the same 150 seeded Medium levels. Lower means a stronger defence. We report 95% Wilson confidence intervals.

**Baseline:** a **rule-based enemy with every AI component off**:

- drones go to the raw alarm, with no HMM;
- reinforcements are chosen uniformly at random, with no Nash strategy;
- drones fly straight at the squad, with no minimax;
- drones keep sightings to themselves.

| Enemy | Intruder success | 95% CI | Caught by drones |
|---|---|---|---|
| Rule-based baseline (all AI off) | 60.0% | 52–67% | 7% |
| **AI commander (full)** | **42.0%** | **34–50%** | **37%** |

The AI commander cuts the intruder's success by **18 points, a 30% relative drop**, and the confidence intervals don't overlap. The **ablation study** removes one component at a time to show what each one adds:

| Component removed | Intruder success | Reading |
|---|---|---|
| HMM tracker | 51% (+9) | Matters most |
| Nash strategy (uniform instead) | 47% (+5) | Helps; the intervals overlap |
| Alarm sharing (PD defection) | 46% (+4) | Helps a little |
| Minimax (direct chase instead) | 36% (−6) | No gain on an open map (see Analysis) |

Each algorithm is also compared with its own simple baseline:

| Algorithm | Baseline | Result |
|---|---|---|
| A* | UCS / BFS | Same optimal path with 54 nodes expanded instead of 804 (15× fewer) |
| Alpha-beta, move ordering | Plain minimax | 84 nodes instead of 696 at depth 4; 220 instead of 3,404 at depth 5 |
| CSP, MRV + AC-3 | Plain backtracking; the inherited GA generator | Levels solve in ≤ 3 backtracks and under 7 ms; the GA needs about 120 generations (about 1.7 s) |
| Nash mixed strategy | Best pure strategy | Guarantees 29.8% detection instead of 27.3% |
| Viterbi | Live filtering | Places a walking squad within one cell 55% of the time instead of 10% |
| Exact HMM | Particle filter | Mean error 4.3 cells; a 1,000-particle filter gets 4.9 cells and is 5× slower |

Each number is reproduced by one script: `python experiments/<name>.py` writes a CSV and a graph to `experiments/results/`. Full details are in [docs/AI_DESIGN.md](docs/AI_DESIGN.md).

## 6. Analysis

**What worked**
- Probabilistic tracking is the biggest single gain. The commander never sees the squad, yet it narrows its belief down quickly from unreliable sensors.
- The CSP makes every level valid by construction, in milliseconds.
- The LP's dual values explained the difficulty levels: on Hard the limit is drone stock, not money.
- The headless bot made testing statistical, and it found three real bugs.
- **Loudness learning** (Abdullah's extension) lets the commander infer still / walk / run with Bayes' rule. It cuts the tracking error on a still squad from 11.7 to 4.9 cells.
- Balance: sneaking wins 41%, walking 32% and running 10%, so the game rewards stealth as intended.

**What didn't**
- Minimax was no better than a straight chase on the open map, because the shortest path is already optimal there. Abdul Rahman's extension adds walls. There, a drone steering by straight-line distance catches a randomly moving squad only 2% of the time, against 100% for path-aware chasing.
- A fixed "always Centre" enemy beat Nash against our bot, only because the bot is predictable. Nash guarantees a worst case; it doesn't exploit one opponent.
- Live filtering locates a moving squad within one cell only 5–10% of the time, because sensors are sparse.

**Limitations**
- The bot is one fixed policy, so the results measure the enemy against that bot, not against humans.
- The HMM motion model ignores the squad's heading.
- Minimax runs on a coarse 4-way grid.
- 150 levels per variant leaves some intervals overlapping.

**Improvements**
- Add a heading-aware HMM.
- Test against several bot policies and with human players.
- Run more levels per variant.
- Make the drone chase use the real level walls.

## 7. Team contribution

Each member owns one part and can explain the whole pipeline. Task sheets are in [`docs/tasks/`](docs/tasks/) and report sections in [`docs/report/`](docs/report/).

| Member | Owns | Course topics |
|---|---|---|
| **Muhammad Rehan** (lead) | `ai/search.py`, `ai/csp.py`, `ai/lp.py`, `level_design.py`, `world.py`, `main.py`, experiments, CI | Search, CSPs, Linear programming |
| **Abdul Rahman Haider** | `ai/adversarial.py` (with walls), `ai/game_theory.py`, `PatrolDrone`, `experiments/pursuit_walls.py` | Adversarial search, Game theory |
| **Abdullah Ijaz** | `ai/hmm.py`, `ai/particle_filter.py`, `Commander` (with loudness learning), `Sensor`, `ReflexTurret`, `menu.py`, `audio.py` | Intelligent agents, Probability, HMMs, Viterbi |

## 8. Sources and acknowledgements

**Starting point.** The project began from [abdullah-naeem-gh/The_Annoying_Traps](https://github.com/abdullah-naeem-gh/The_Annoying_Traps), a pygame rope-physics game with a small genetic algorithm.

- **What we kept.** Its GA (`rope_optimizer.py`, 85 lines originally) grew into our GA level generator. The game no longer uses it; it is kept only as a **baseline** in `experiments/ga_baseline.py`.
- **What we removed.** Every other original file was replaced and deleted: the rope physics, the tentacles, the menu, the camera, the coins and the obstacles.
- **What is ours.** Everything else: every algorithm in `src/ai/`, the enemy commander and agents, the world, both views, the HUD, the experiments and the tests.

**Assets:** all CC0; see [`assets/CREDITS.md`](assets/CREDITS.md).

- Crosshairs: Kenney.
- Textures: ambientCG.
- Night sky: Poly Haven.
- All sound is synthesised in code (`src/audio.py`).

**Libraries:** pygame (game window), numpy (arrays), matplotlib (graphs), pytest (tests).

**References**

1. S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed., Pearson, 2020. Every algorithm and the textbook test cases.
2. J. Pita, M. Jain, J. Marecki, F. Ordóñez, C. Portway, M. Tambe, C. Western, P. Paruchuri and S. Kraus, "Deployed ARMOR protection: the application of a game-theoretic model for security at the Los Angeles International Airport," *AAMAS*, 2008.
3. J. Orkin, "Three States and a Plan: The A.I. of F.E.A.R.," *Game Developers Conference*, 2006.
4. L. R. Rabiner, "A tutorial on hidden Markov models and selected applications in speech recognition," *Proceedings of the IEEE*, 77(2), 1989.
5. S. Thrun, W. Burgard and D. Fox, *Probabilistic Robotics*, MIT Press, 2005.

## Project layout

```
src/ai/          the course algorithms, from scratch (search, csp, lp, game_theory, adversarial, hmm, particle_filter)
src/             the game: level_design, agents, world (headless rules), main, first_person, hud, menu, audio
tests/           39 pytest tests: a textbook case for every algorithm, plus game contracts
experiments/     one script per result, the headless bot, ablation and balance studies; results/ holds CSVs and graphs
scripts/         one-click app build (PyInstaller) and scripted demo recording
docs/            AI_DESIGN.md (full design and results), tasks/, report/, img/ (screenshots)
```

The tests and a headless smoke run run on every push (`.github/workflows/tests.yml`).

## License

MIT, see [LICENSE](LICENSE). The assets are CC0.
