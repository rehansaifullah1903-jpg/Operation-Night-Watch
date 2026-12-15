# Operation Night Watch: AI design and results

This document explains how each CS-272 topic is used in the game, why it was chosen, and what the experiments measured. Every number below comes from a script in `experiments/`, and you can reproduce it by running that script. All algorithms are written from scratch in `src/ai/` and checked against textbook examples in `tests/test_ai_algorithms.py`.

The game has one **enemy commander** who designs the base before the mission and hunts the squad during it. The pipeline:

```
 before the mission                                   during the mission (every 0.25 s)
 ───────────────────                                  ─────────────────────────────────
 LP (Simplex)       how many of each defence      ┌─> sensors fire (probabilistic, depends on your noise)
   │                                              │     │
 CSP (MRV + AC-3)   which sector gets which       │   HMM filter (Bayes)  belief over your position
   │                                              │     │
 CSP map colouring  alarm channel per sector      │   utility decision    dispatch a drone?
   │                                              │     │
 UCS                safest route (P key)          │   drones: A* to the belief peak, minimax when they see you
   │                                              │
 Game theory + LP   which corridor to reinforce ──┘   after the mission: Viterbi reconstructs your route
```

---

## 1. Intelligent agents

The game has one of each agent design from the course (`src/agents.py`):

| Agent | Type | Percepts | How it decides |
|---|---|---|---|
| **Turret** (`ReflexTurret`) | Simple reflex | Distance to the squad right now | Fixed condition–action rules for a laser turret: *Close (within 55% of reach) → attack: swing fast, full beam; Nearby → ambush: track slowly, 60% beam; otherwise → stalk: sweep a short beam in a circle*. No memory, no learning. The beam is deadly in every mode. |
| **Drone** (`PatrolDrone`) | Goal-based | Its own camera (range 200 px; a still squad is only seen within 120 px) and orders from the commander | Keeps a goal (patrol point, a suspected position, or the squad) and plans to reach it: A* to travel, minimax to chase. |
| **Commander** (`Commander`) | Utility-based | Noisy motion-sensor readings only: it never sees the squad | Keeps a belief state (HMM). It dispatches a drone only if *P(squad near the peak) × 10 − dispatch cost − travel cost − 2.5 × drones already hunting > 0*, otherwise it does nothing (utility 0). It acts only on sensor evidence, with a 3 s cooldown. |

**Environment** (PEAS terms): partially observable (the commander only has sensors), stochastic (sensors are noisy), dynamic, continuous space discretised into an 80 px grid (40 × 30 cells) for reasoning, multi-agent and adversarial.

**Design note:** the first version of the commander dispatched every drone at once, because its prior (100% certain the squad is on the insertion pad) made "investigate" look very valuable. A prior isn't evidence, so the commander now waits for a sensor to fire.

## 2. Search: BFS, UCS, Greedy, A*

`src/ai/search.py`: a grid problem where entering a cell costs 1 + its danger. Danger comes from turret reach, minefields, searchlights and drone posts (`level_design.danger_map`). All four algorithms share one best-first framework. Goal test on expansion keeps UCS and A* optimal; the A* heuristic is Manhattan distance, admissible because every step costs at least 1.

- **UCS** computes the squad's safest route (press **P**). The intel briefcase is placed 55% of the way along it, so it is always reachable.
- **A\*** plans drone travel (press **I** to see nodes expanded).

**Results** (`search_comparison.py`, 30 Medium levels, insertion point → helipad):

| Algorithm | Nodes expanded (mean) | Path cost vs optimal |
|---|---|---|
| BFS | 819 | +3.2% (fewest steps, ignores danger) |
| UCS | 804 | optimal |
| Greedy best-first | 31 | +3.2% |
| A* | **54** | **optimal** |

A* finds the same optimal route as UCS while expanding about **15× fewer nodes**. Greedy is fastest but walks through more danger.

## 3. Adversarial search: Minimax and alpha-beta

`src/ai/adversarial.py`. When a drone sees the squad, the chase becomes a two-player zero-sum game on the grid: the drone (MAX) and the squad (MIN) alternate moves (stay or step to a neighbouring cell). Capture is worth +100. At the depth cut-off (4 plies), the evaluation is minus the Manhattan distance. The drone assumes the squad always makes its best escape move, and still picks the move that closes in. Alpha-beta uses **move ordering**: the drone's closing moves first, the squad's escaping moves first.

**Results** (`alphabeta_pruning.py`, 200 random chase positions): mean nodes searched per decision. All three choose equally good moves (also checked in the tests).

| Depth | Minimax | Alpha-beta | Alpha-beta + ordering |
|---|---|---|---|
| 2 | 29 | 19 | 14 |
| 3 | 143 | 66 | 42 |
| **4 (used in game)** | **696** | 181 | **84** |
| 5 | 3,404 | 543 | 220 |
| 6 | (not run) | 1,392 | 421 |

At the game's depth, pruning plus ordering searches **8× fewer nodes**, and the gap grows with depth. That is what lets several drones re-plan every 8 frames without slowing the game.

**Balance note:** a chasing drone flies at 2.6 px/frame. A walking squad (3.2) can just outpace it, and a running one (6.0) easily, but running only lasts about 4 seconds of stamina. The real danger is being cornered between drones.

**Demo mode.** Press **T** during a chase to see the drone's last decision as a small tree: one branch per move, with its backed-up value and the nodes its subtree needed. The chosen move is highlighted.

**Ablation result** (section 9): against our bot, minimax chasing was no better than flying straight at the squad (bot win rate 42% vs 36%, intervals overlap). On an open grid, closing the Manhattan distance already is the optimal pursuit, so the result is expected. **With walls** (`PursuitGame` with blocked cells, `pursuit_walls.py`), the picture changes. Against a randomly moving squad, a drone steering by Manhattan distance catches it only 2% of the time, while path-aware chasing (BFS evaluation) catches it 100% of the time. Against an evasive squad, alpha-beta with the BFS evaluation stays closest (a mean gap of 6.7 cells, against 10.3 for a direct BFS chase).

## 4. Game theory

`src/ai/game_theory.py`. After the base is built, the commander has extra patrol drones and picks one of four actions: *Reinforce West*, *Reinforce Centre*, *Reinforce East* or *Spread out*. The squad picks a corridor (West, Centre or East). Each entry of the payoff matrix is the probability of detection:

- **Base risk** of each corridor comes from the danger along its UCS route: *1 − exp(−risk / 60)*.
- **Reinforcing a corridor** removes 55% of the remaining chance of getting through it undetected.
- **Spreading out** removes 20% of it in every corridor.

The module computes maximin / minimax values, looks for a pure saddle point, runs iterated elimination of strictly dominated strategies, and solves the **mixed-strategy Nash equilibrium** with our Simplex (section 5). At the start of each mission the commander **samples** its action from the Nash strategy. Press **G** to see the matrix, the probabilities and which action was drawn.

**Results** (`game_theory_corridors.py`, 20 levels): the detection probability each commander strategy can *guarantee*, assuming the squad knows the strategy and picks its best corridor:

| Commander plays | Guaranteed P(detection) |
|---|---|
| Reinforce West (pure) | 9.1% |
| Reinforce Centre (pure) | 13.1% |
| Reinforce East (pure) | 9.1% |
| Spread out (pure) | 27.3% |
| **Nash mixed strategy** | **29.8%** |

No level had a pure saddle point (0 of 20), so a predictable commander can always be exploited. The mixed strategy beats every pure one, which is why the commander randomises.

**Prisoner's Dilemma** (`BimatrixGame`, `drone_alarm_dilemma`). When a drone spots the squad it can **Share** the sighting (the team is more likely to catch the squad) or **Keep** it (hoping to make the catch itself). The payoffs are temptation 5 > reward 3 > punishment 1 > sucker 0. **Keep** is each drone's strictly dominant strategy, and (Keep, Keep) is the only pure Nash equilibrium. Yet it is Pareto-dominated by (Share, Share). That is why the commander, a central utility-based agent, orders drones to share. In the ablation study, selfish drones gave the bot 46% wins against 42% for sharing drones: the same direction, but the intervals overlap.

**Sequential game** (`backward_induction`, `corridor_sequential`). If the squad had to commit to a corridor first and the commander could see it, backward induction gives the subgame-perfect outcome. The commander best-responds, and the squad picks the corridor whose best response hurts least. The squad's detection probability can then only go up compared with the simultaneous Nash value, which is the **value of secrecy**. Press **G** in game to see both numbers.

**The ablation study's game-theory surprise** (section 9): against our bot, the commander playing a *fixed* "Reinforce Centre" beat the Nash mix (27% bot wins vs 42%). The bot always takes the UCS route, which mostly uses the centre, so a fixed strategy exploits a predictable opponent. Nash is a *guarantee* against an opponent who adapts, not the best response to a predictable one. That's exactly the course's point about mixed strategies.

## 5. Linear programming: the Simplex method

`src/ai/lp.py`: tableau Simplex for *maximise c·x subject to Ax ≤ b, x ≥ 0*, using Bland's rule to avoid cycling. It returns the solution, the objective, **dual values (shadow prices)** and the slack in each constraint. It is used twice:

1. **Defence budget** (`level_design.plan_budget`). The commander maximises total threat (turret 6, mines 4, searchlight 3.2, drone post 7.5 per unit), subject to:
   - a budget, with costs 4 / 2.5 / 2 / 5 (budget 36 / 70 / 92 by difficulty),
   - stock limits,
   - heavy defences (turrets + mines) ≤ 25% of sectors, because they may not touch,
   - all defences ≤ 70% of sectors.

   The LP solution is rounded down, and the leftover budget is spent greedily by threat per cost without breaking a constraint.
2. **Nash equilibrium**: the zero-sum game is turned into an LP, and the row player's strategy is read from the **dual values** in the final tableau.

**Results** (`lp_budget.py`):

| Difficulty | Optimal threat | Pivots | Placed (turret / mines / searchlight / drone post) | Binding constraints (shadow price) |
|---|---|---|---|---|
| Easy | 57.1 | 5 | 0 / 6 / 8 / 1 | Budget (1.5), mines stock (0.25), searchlight stock (0.2) |
| Medium | 108.1 | 6 | 5 / 6 / 8 / 3 | Budget (1.5), mines stock, searchlight stock |
| Hard | 127.1 | 4 | 10 / 1 / 8 / 5 | Drone stock (7.5), heavy cap (4.0), searchlight stock (3.2), turret stock (2.0) |

The shadow prices explain the design. On Easy and Medium, money is the limit: each extra unit of budget buys 1.5 threat. On Hard, the money isn't used up. What limits the commander is having no more drones in stock (7.5 threat each) and the rule that heavy defences may not touch. That rule is why Hard swaps mines for turrets.

## 6. CSPs: backtracking, MRV, LCV, forward checking, AC-3

`src/ai/csp.py`: a general CSP solver with binary constraints, count limits, unary filters and a global check on complete assignments. Each piece can be switched on or off:
- **MRV** counts the values still legal given the current assignment, with the degree heuristic breaking ties.
- **LCV** tries first the value that rules out the fewest choices for neighbours.
- **Forward checking** removes incompatible values from neighbours' domains.
- **AC-3** is run as preprocessing and after every assignment (maintaining arc consistency).

Removed values are undone on backtracking. The solver counts assignments, backtracks, constraint checks and pruned values.

**Level placement** (`level_design.plan_sectors`) has 48 sector variables with domain {empty, turret, mines, searchlight, drone post}:
- **Unary:** the insertion and helipad sectors, and the sectors next to the insertion point, must be empty (a fair start).
- **Binary:** heavy defences (turret, mines) may not be in neighbouring sectors, so there is always a way around.
- **Count limits:** exactly the numbers the LP bought.
- **Global:** BFS must find a sector path from the insertion point to the helipad.

**Alarm channels** (`level_design.plan_channels`) are the classic **map-colouring** CSP. Sectors that touch, including diagonally, need different radio channels so an alarm can be traced to one sector. This "king's graph" needs exactly 4 colours. The sensor lights show the channels in game.

**Results** (`csp_heuristics.py`): 20 seeds per configuration, 20,000-assignment limit.

| Configuration | Game level (Hard): solved / mean backtracks | Stress test, 16 heavy: solved | Sudoku hard: backtracks |
|---|---|---|---|
| Plain backtracking | 100% / 14.7 | 30% | gave up (20,000 limit) |
| + MRV | **100% / 1.0** | 50% | 2,435 |
| + MRV + LCV | 95% / 1,009 | 70% | 2,435 |
| + forward checking | 95% / 1,009 | 70% | 3,244 |
| + AC-3 (MAC) | 95% / 1,009 | 70% | **1,622** |

Three findings, all used in the design:
1. **MRV matters most.** It solves the real level placement in about one backtrack, and takes hard Sudoku from impossible to 2,435 backtracks.
2. **Forward checking and AC-3 only help when binary constraints are tight.** On Sudoku (20 peers per cell), AC-3 halves the backtracks. On the level CSP they change nothing, because "empty" is always allowed, so the binary constraint never empties a domain. The hard part there is the count limits and the global path check.
3. **LCV can hurt.** It prefers "empty" (the value that rules out the least), which fights the count constraints and causes late failures. So **the game uses MRV + AC-3 without LCV**: all 60 test levels solve with at most 3 backtracks in under 7 ms.

The original project generated levels with a **genetic algorithm** (`rope_optimizer.py`, kept in `ga_baseline.py`). It needs about 120 generations (about 1.7 s) to find a valid, hard layout. The CSP solves the placement in milliseconds and guarantees every constraint.

## 7. Probability, HMMs and Viterbi

**Sensor model** (Bayes' rule input, `agents.Sensor`). About one motion sensor per sector (47), each with an alarm channel. Each tick (0.25 s) a sensor fires with probability

*P(fire) = 0.02 + 0.98 × loudness × exp(−(d / 260 px)²)*

where loudness is 0.12 if the squad is still, 0.55 walking and 0.9 running. The commander does not know how fast you move; it assumes 0.55.

**HMM** (`ai/hmm.py`, `GridHMM`):
- **Hidden state:** the squad's cell (1,200 cells).
- **Transition:** stay with probability 0.35, otherwise move to one of the neighbouring cells.
- **Emission:** the product over all sensors of P(fired or not | cell).
- **Filtering** (the forward algorithm) is Bayes' rule each tick: predict through the transition model, multiply by the likelihood, normalise. It is vectorised with numpy array shifts.
- **The detection panel** shows the commander's *awareness*: the belief mass within one cell of your true position.

**Viterbi** runs once at the end of the mission over all logged likelihoods. It is the max-product version of the same recursion, with back-pointers. The end screen draws your real path next to the reconstruction.

**Results** (`hmm_tracking.py`): the squad follows the safe route on 10 levels at three noise levels.

| Squad movement | Filtering: within 1 cell | Filtering: mean error | Viterbi: within 1 cell |
|---|---|---|---|
| Still / creeping | 16% | 4.9 cells | 35% |
| Walking | 10% | 5.3 cells | **55%** |
| Running | 5% | 5.7 cells | **60%** |

**Loudness learning** (Abdullah). The commander no longer assumes a fixed loudness. Each tick it runs a Bayes update over still / walk / run from which sensors fired, and uses the posterior loudness in the emission model. For a still squad the tracking error drops from 11.7 to 4.9 cells, and Viterbi accuracy rises from 10% to 35%. Walking and running are unchanged.

- **Smoothing beats filtering.** Viterbi uses the whole sequence, including later evidence, and locates a walking squad within one cell about 6× more often than the live filter.
- **Stealth works because of probability.** A creeping squad rarely trips sensors. With a fixed loudness assumption, the belief spread out and the error kept growing. Learning the loudness reads that silence as evidence that the squad is still, and keeps the belief tight.
- **Sensor density is the limit, not tuning.** We tried stay probabilities 0.2–0.5 and assumed loudness 0.4–0.75. The best combination improves the filter by under 1 cell and costs Viterbi accuracy. With sensors about 400 px apart and a 260 px range, there are blind spots between them.

The textbook umbrella example gives P(rain) = 0.818 and then 0.883, and the Viterbi path rain, rain, dry, rain, rain, both as in Russell & Norvig. Both are in the tests.

**Particle filter vs the exact HMM** (`ai/particle_filter.py`, `particle_filter_vs_hmm.py`). The same sensor readings run through the exact grid filter and through particle filters of different sizes, with systematic resampling:

| Method | Mean tracking error | Time per step |
|---|---|---|
| Exact HMM (1,200 cells) | **4.3 cells** | **0.011 ms** |
| Particle filter, 50 particles | 10.3 cells | 0.020 ms |
| Particle filter, 200 | 8.2 cells | 0.024 ms |
| Particle filter, 1,000 | 4.9 cells | 0.053 ms |
| Particle filter, 5,000 | 5.0 cells | 0.203 ms |

On a state space this small, the exact filter (vectorised with numpy) is both faster and more accurate. Particle filters approach it from about 1,000 particles but cost more. They only pay off when the state space is too big to enumerate (continuous positions, several targets).

## 8. Playtesting and stealth balance

`experiments/bot.py` plays `World` headless (no window), so a mission takes about 0.1 s. The bot:
- follows the UCS route and detours for the intel;
- backs away from a chasing drone, sprinting if it has stamina;
- plays in one of three styles: **sneak** (walk, and freeze while a patrolling drone is close but hasn't seen it), **walk**, or **run** (sprint whenever it has stamina).

Early playtests found real bugs:
- the commander acted on its prior;
- drones spotted a squad that was standing still;
- drawing the squad moved it backwards;
- running beat sneaking (issue #20).

The fix for the last one:
- **Stamina:** about 4 seconds of sprint.
- **Spotting range:** drones see a running squad from 300 px, a walking one from 200 px and a still one from 120 px.
- **Alarm channels:** when two sensors on the same alarm channel fire together, idle drones on that channel within 650 px go to look.

**Results** (`balance_check.py`, 100 Medium levels per style, 95% Wilson intervals):

| Style | Bot wins | 95% CI |
|---|---|---|
| Sneak | 41% | 32–51% |
| Walk | 32% | 24–42% |
| Run | **10%** | 6–17% |

Running is now clearly the worst strategy. Sneaking edges out walking, but the intervals overlap.

**Difficulty** also changes drone quality, not only the LP's budget. Drones are 0.8× as fast and sharp-eyed on Easy and 1.12× / 1.15× on Hard, and Easy sends one reinforcement drone instead of two. Measured with the sneaking bot over 40 levels each: **Easy 75%, Medium 50%, Hard 23%** wins. A first version without this scaling made Easy (20%) harder than Medium, because the drones were identical.

## 9. Ablation study: what each AI component is worth

`ablation_study.py` plays the same 150 Medium levels with the sneaking bot against the full enemy and against versions with one component removed or replaced. If removing a component raises the bot's win rate, that component made the enemy stronger.

| Enemy variant | Bot wins | 95% CI | Reading |
|---|---|---|---|
| **Full enemy** | **42%** | 34–50% | the AI commander |
| No HMM tracker (drones sent to the raw alarm) | 51% | 43–59% | **the tracker matters most: +9 points for the bot without it** |
| Uniform random strategy instead of Nash | 47% | 39–55% | the Nash mix is somewhat stronger (overlapping) |
| Selfish drones (PD equilibrium, no sharing) | 46% | 38–54% | sharing helps a little (overlapping) |
| Direct chase instead of minimax | 36% | 29–44% | no difference on an open grid (see section 3) |
| Fixed strategy: always reinforce Centre | 27% | 21–35% | stronger, but only because this bot is predictable (see section 4) |
| **Rule-based baseline: all AI off** (raw alarms, uniform random, direct chase, no sharing) | **60%** | 52–67% | **the simple baseline: the full AI cuts the bot's success by 18 points (a 30% relative drop), and drones catch it 37% of the time instead of 7%** |

Against the simple rule-based baseline the intervals don't overlap, so the AI commander as a whole is clearly stronger. Of the parts, probabilistic tracking is the component that clearly makes the enemy stronger. Game-theoretic randomisation and drone cooperation point the same way, and more levels would be needed to separate them. Minimax doesn't help in open terrain. A fixed strategy shows why Nash is about guarantees, not about beating one particular opponent.

## 10. Demo mode

- **Commander's briefing** (before every mission): replays how this level was built, from the solver's own trace. It shows the LP's budget bars, the CSP filling the 8 × 6 sector grid step by step (backtracks flash red), the alarm-channel colouring, and the Nash strategy with the drawn action highlighted.
- **T, think mode:** each drone's A* explored cells and planned path, plus the minimax tree of a chasing drone.
- **B** belief map, **G** game theory, **I** live statistics, **P** UCS route.
