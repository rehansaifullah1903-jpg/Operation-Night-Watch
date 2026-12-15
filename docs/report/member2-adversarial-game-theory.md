# Adversarial Search and Game Theory

**Author:** Abdul Rehman Haider

## 1. The problem in the game

The enemy makes two adversarial decisions, where what is best depends on what the squad does.

**The drone chase.** When a patrol drone sees the squad, it has to choose a move each step, while the squad is trying to get away. A drone that only flies straight at the squad's current position ignores that the squad will move. This is a two-player, zero-sum, turn-taking game with perfect information: both sides see the board, and what the drone gains the squad loses. That is the setting for **minimax with alpha-beta pruning**.

**The commander's reinforcement.** At the start of a mission the commander has spare drones and chooses *Reinforce West*, *Reinforce Centre*, *Reinforce East* or *Spread out*. The squad chooses a corridor (West, Centre or East). The two choices are made without seeing each other's, so this is a **simultaneous zero-sum game**. If the commander always reinforced the most dangerous corridor, the squad would learn that and take another one. The right tool is a **payoff matrix** solved for its **Nash equilibrium**, which may be a mixed (random) strategy.

## 2. The algorithm

### 2.1 Minimax and alpha-beta (the chase)

**Model.** A state is *(drone cell, squad cell, whose turn)* on the 40 × 30 grid. On its turn a player stays or steps to one of four neighbouring cells, so the branching factor is at most 5. The drone is MAX and the squad is MIN. If the drone reaches the squad's cell the game ends with utility +100. The search stops at depth 4 plies (drone, squad, drone, squad), and a non-terminal state there gets the evaluation *−distance(drone, squad)*.

**Minimax** assumes both players play perfectly: at a MAX node take the largest child value, at a MIN node the smallest. The drone therefore picks the move whose *worst case* (the squad's best escape) is best. Time is O(b^d) with b ≈ 5 and d = 4.

**Alpha-beta** returns the same move but skips branches that cannot change the answer. α is the best value MAX is already guaranteed on the path to the root, and β the best value MIN is guaranteed. At a MIN node, as soon as its value drops to α or below, MAX above will never choose it, so its remaining children are cut off. At a MAX node the same happens when the value reaches β. With perfect ordering the cost falls to about O(b^(d/2)), so the same time searches roughly twice as deep.

**Hand trace: Russell & Norvig Figure 5.2.** MAX at A chooses B, C or D; MIN then picks a leaf: B = (3, 12, 8), C = (2, 4, 6), D = (14, 5, 2).

| Step | α at A | What happens |
|---|---|---|
| Explore B | −∞ | MIN sees 3 (β = 3), then 12 and 8, neither below 3. B = 3. |
| Back at A | 3 | MAX now has a guaranteed 3. |
| Explore C | 3 | First leaf 2 ≤ α = 3: C is worth at most 2, so MAX won't pick it. **Cut-off**: 4 and 6 are never looked at. |
| Explore D | 3 | 14 (β = 14), 5 (β = 5), 2 ≤ α: **cut-off**. D = 2, but it was the last leaf, so nothing is saved. |
| Answer | | A = max(3, ≤2, 2) = 3, move **B**. |

In the code this is 11 nodes and 2 cut-offs for alpha-beta against 13 nodes for plain minimax (`test_minimax_and_alphabeta_on_textbook_tree`). Only the C cut-off saves work. If D's leaves were in the order (2, 5, 14), it would be cut after its first leaf as well. That is the reason for move ordering.

**Why move ordering prunes more.** A cut-off happens when a good enough move has already been seen. If the best move is searched first, α or β becomes tight immediately and the remaining moves are cut. If it is searched last, nothing is cut until the end. `ordered_actions` sorts the drone's moves by how much they close in, and the squad's moves by how much they escape, so each side's most likely best move comes first. Ordering never changes the result, only how early the cut-offs come.

### 2.2 Game theory (the corridors)

**Payoff matrix.** Rows are the commander's four actions and columns are the squad's three corridors. Each entry is the probability that the squad is detected:

- the base risk of a corridor comes from the danger along its UCS route, *1 − exp(−risk / 60)*;
- reinforcing a corridor removes 55% of the remaining chance of getting through undetected;
- spreading out removes 20% of it in every corridor.

The commander (rows) maximises and the squad (columns) minimises.

**Pure strategies first.** The commander's security level is the **maximin**: for each row take its worst column, then the best of those. The squad's is the **minimax**: for each column take its worst row, then the smallest. If they are equal there is a **saddle point**, a pure strategy neither side wants to leave (`pure_saddle_point`). The code also removes **strictly dominated** strategies, rows or columns that are worse than another in every case, repeatedly (`iterated_elimination`).

**Mixed strategy via LP.** With no saddle point, the commander should randomise. Von Neumann's minimax theorem says every finite zero-sum game has a mixed equilibrium, and it can be found with linear programming:

1. Add a constant so every entry is positive. The equilibrium strategies don't change, and the game value v becomes positive.
2. Solve the **column player's LP**: maximise Σy subject to Ay ≤ 1, y ≥ 0. Here y is the squad's strategy divided by v.
3. Then v = 1 / Σy, and the squad's strategy is y · v.
4. The **row player's LP** is the **dual** of this one: minimise Σx subject to Aᵀx ≥ 1, x ≥ 0. Simplex solves both at once. The dual values (shadow prices) of the column LP's constraints are this x, so the commander's strategy is x · v.

A shadow price says how much the objective improves if one constraint is loosened. Each constraint belongs to one commander action. By complementary slackness, a constraint with slack left has a shadow price of 0, so the commander only ever mixes over actions whose constraints are tight.

**Worked example** (`test_matching_pennies_variant_mixed_strategy`): A = [[2, −1], [−1, 1]]. Add 2 to get [[4, 1], [1, 3]]. The LP gives y = (2/11, 3/11), so Σy = 5/11, v = 11/5 = 2.2, and the duals are x = (2/11, 3/11). The commander plays (0.4, 0.6), the squad plays (0.4, 0.6), and the game value is 2.2 − 2 = **0.2**.

## 3. Implementation

| What | Where |
|---|---|
| Minimax, alpha-beta, node and cut-off counters | `minimax_decision`, `alphabeta_decision` in `src/ai/adversarial.py` |
| The chase game, move ordering, evaluation | `PursuitGame` in `src/ai/adversarial.py` |
| Drone uses it while chasing (depth 4) | `PatrolDrone._chase_decision` in `src/agents.py` |
| Maximin, saddle point, dominance, Nash via LP | `src/ai/game_theory.py` (the Simplex is in `src/ai/lp.py`) |
| Commander samples its action from the Nash mix | `level_design.py` (`rng.choices` with the Nash weights); press **G** in game |

The search is generic: it only calls `actions`, `result`, `is_terminal`, `utility`, `evaluate` and `to_move`, so the same functions solve the textbook tree and the chase.

**Tests** (`tests/test_ai_algorithms.py`):
- `test_minimax_and_alphabeta_on_textbook_tree`: Figure 5.2; both choose B, and alpha-beta visits fewer nodes with at least one cut-off.
- `test_pursuit_alphabeta_matches_minimax`: on the chase, both close in by one step, and alpha-beta searches fewer nodes.
- `test_matching_pennies_variant_mixed_strategy`: the LP gives (0.4, 0.6) with value 0.2.
- `test_saddle_point_and_dominance`: finds the saddle point and eliminates a dominated row.
- `test_pursuit_walls_block_both_sides`, `test_pursuit_drone_goes_around_wall`: the extension (section 4.3).

## 4. Results

### 4.1 Alpha-beta pruning

![Nodes searched per decision](../../experiments/results/alphabeta_pruning.png)

`experiments/alphabeta_pruning.py`, 200 random chase positions, mean nodes searched per decision. All three return equally good moves.

| Depth | Minimax | Alpha-beta | Alpha-beta + ordering |
|---|---|---|---|
| 2 | 29 | 19 | 14 |
| 3 | 143 | 66 | 42 |
| **4 (used in game)** | **696** | 181 | **84** |
| 5 | 3,404 | 543 | 220 |
| 6 | (not run) | 1,392 | 421 |

At depth 4, pruning plus ordering searches **8× fewer nodes** than minimax. The y-axis is logarithmic, and the lines grow at different rates, so the saving grows with depth: at depth 5 it is 15×. From depth 4 up, ordering alone more than halves the nodes of unordered alpha-beta. This is what lets several drones re-plan every 8 frames without slowing the game.

### 4.2 Why the commander randomises

![Detection the commander can guarantee](../../experiments/results/game_theory_corridors.png)

`experiments/game_theory_corridors.py`, 20 levels. This is the detection probability each commander strategy can *guarantee* if the squad knows the strategy and picks its best corridor:

| Commander plays | Guaranteed P(detection) |
|---|---|
| Reinforce West (pure) | 9.1% |
| Reinforce Centre (pure) | 13.1% |
| Reinforce East (pure) | 9.1% |
| Spread out (pure) | 27.3% |
| **Nash mixed strategy** | **29.8%** |

**None of the 20 levels had a pure saddle point.** In every level the maximin (what the commander can guarantee with one fixed action) is below the minimax (what the squad can hold the commander to). Whatever pure action the commander picks, the squad has a corridor that makes it worse: if it reinforces one corridor, the squad takes another. Only a mixed strategy closes the gap, because the squad can no longer predict where the drones will be. The Nash mix guarantees 29.8%, more than any pure strategy. In practice the Nash mix is mostly *Spread out* (about 0.9 in level 0) with a small chance of reinforcing the Centre. That small chance still matters: it is what keeps the squad from treating the Centre as safe.

### 4.3 Extension: walls in the chase

On the open grid, minimax is no better than flying straight at the squad, because the straight move is almost always the best one. To see whether lookahead matters when going *around* something matters, I added walls to `PursuitGame`:

- `walls=` gives cells that neither the drone nor the squad can enter.
- `distance()` returns the BFS path length around the walls (cached per target cell) instead of the Manhattan distance. The evaluation and the move ordering both use it. With no walls it is still Manhattan, so the game and the results above are unchanged.

`experiments/pursuit_walls.py` starts the drone inside a U-shaped wall that opens away from the squad, so it has to back out and go round. 100 chases of 60 turns, depth 4:

![Pursuit with walls](../../experiments/results/pursuit_walls.png)

| Drone policy | Random squad: caught | Evasive squad: mean path distance |
|---|---|---|
| Direct chase, Manhattan | 2% | 23.2 cells |
| Direct chase, BFS path | 100% | 10.2 cells |
| Alpha-beta, Manhattan eval | 2% | 23.2 cells |
| **Alpha-beta, BFS eval** | **100%** | **6.7 cells** |

The results show two separate things:

1. **Adding walls alone did not help minimax.** With the Manhattan evaluation, alpha-beta got stuck at the wall exactly like the direct chase (2%). A depth-4 search sees only 2 drone moves ahead, but backing out of the U takes more than 2 moves. Each step back looks worse to the Manhattan evaluation, so the drone stays put. The fix was the **evaluation function**: with the BFS distance, a cell behind the wall correctly looks far away.
2. **Lookahead pays off against a squad that runs.** Against a randomly moving squad, the BFS direct chase and alpha-beta behave the same, because there is nothing to predict. Against an evasive squad, alpha-beta keeps it about **35% closer** (6.7 vs 10.2 cells). Minimax plans for where the squad will run and cuts it off, instead of following where it is now.

Neither drone ever catches the evasive squad. One chaser at the same speed can't corner a player who always steps away, so in the game the real danger is being caught between two drones.

## 5. Limitations and what we would do next

- **A fixed-depth search with a hand-written evaluation.** As the walls experiment shows, the evaluation function matters more than the depth. A poor evaluation (Manhattan behind a wall) gives poor play at any depth we can afford.
- **Every capture scores the same.** A capture is worth +100 whatever the depth, so the drone does not prefer a quicker capture over a slower one. Subtracting the depth from the utility would fix this.
- **One drone against one squad.** The chase ignores the other drones, but the real danger is being cornered between two. A game with several drones as MAX would show this, but the branching factor would grow to 5^k for k drones.
- **The drones fly, so the game map has no walls for them.** The wall extension is used in the experiment, not in the live game yet. It would apply as soon as levels add obstacles drones can't cross.
- **The payoff model is a simplification.** The 55% and 20% reductions are design choices, not measured, and the squad is assumed to pick its corridor once. A sequential version, where the commander sees the squad's choice first and responds (backward induction), would be a natural next step.
- **Reruns vary slightly.** Regenerating the corridor experiment on another machine gave 30.3% for the Nash mix instead of 29.8%. The conclusions (no saddle points, Nash mix best) do not change.
- **Next:** iterative deepening with a transposition table, so a drone can search as deep as its time allows and reuse positions it has already evaluated.
