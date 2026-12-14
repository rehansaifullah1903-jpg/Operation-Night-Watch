# Shared contracts

These are the points where one member's code calls another's. Change them only by agreement, and update this file in the same pull request. `tests/test_contracts.py` checks them. Run `python -m pytest tests -q` before every PR.

## 1. `src/ai/` modules → everyone

The algorithm modules import nothing from the game (no pygame), so they can be tested and used in experiments on their own. Keep it that way.

| Module | Public interface |
|---|---|
| `search.py` | `GridProblem(cols, rows, start, goal, blocked=(), extra_cost={})`; `breadth_first_search`, `uniform_cost_search`, `greedy_best_first_search`, `a_star_search` → `SearchResult(path, cost, expanded, generated)` |
| `csp.py` | `CSP(variables, domains, neighbors, constraint, count_limits, global_check, unary)`; `backtracking_search(csp, mrv, lcv, inference=None/"fc"/"mac")` → `(assignment or None, CSPStats)`; `ac3`, `map_coloring_csp`, `sudoku_csp` |
| `lp.py` | `simplex(c, A, b)` for max c·x, Ax ≤ b, x ≥ 0, b ≥ 0 → `LPResult(status, x, objective, duals, slacks, iterations)` |
| `game_theory.py` | `solve_zero_sum(payoff)` → `ZeroSumSolution(row_strategy, col_strategy, value)`; `pure_saddle_point`, `iterated_elimination`, `maximin`, `minimax_value` |
| `adversarial.py` | `minimax_decision(game, state, depth)`, `alphabeta_decision(game, state, depth)` → `(move, SearchStats(nodes, cutoffs))`; `PursuitGame(cols, rows)` |
| `hmm.py` | `HMM(states, prior, T, E).forward / .viterbi`; `GridHMM(cols, rows, stay, start_cells).update(likelihood)`, `.viterbi(likelihoods, start_belief)` |

Grid cells are always `(col, row)`. Belief arrays are `(rows, cols)`.

## 2. Level design (Member 1) → game and agents

`level_design.design_level(difficulty, start_area, end_area, seed)` then `finish_plan(...)` give a `LevelPlan` with:

| Field | Meaning |
|---|---|
| `sectors` | `(sc, sr) → "empty" / "turret" / "mines" / "searchlight" / "drone_post"` on the 8 × 6 sector grid (400 px sectors) |
| `channels` | `(sc, sr) → "A".."D"`; touching sectors (diagonals too) always differ |
| `counts`, `budget_lp` | what the LP bought, and the full `LPResult` |
| `route`, `route_search` | the UCS safest route on the 40 × 30 grid (80 px cells), and its stats |
| `payoff`, `equilibrium`, `commander_choice` | the corridor game (rows = `COMMANDER_ACTIONS`, columns = `CORRIDORS`), its Nash solution, and the sampled action |

Grid helpers: `cell_of(x, y)`, `cell_center(cell)`, `sector_center(sector)`.

## 3. Agents (Members 2 and 3) → game loop

| Object | Must provide |
|---|---|
| `ReflexTurret` | `update(squad_pos)`, `check_collision_with_chain(squad)`, `percept`, `choose_action`, `state`, `points` (the beam, tip first), `anchor_pos`, `reach`, `is_active`, `is_visible`, `is_in_view(camera, window)`, `draw` |
| `PatrolDrone` | `update(squad_head, noise) → True if caught`, `investigate(point)`, `mode` (`patrol` / `investigate` / `chase`), `points` (head first), `anchor_pos`, `is_active`, `has_coin`, `last_search`, `last_plan` |
| `Sensor` | `pos`, `channel`, `flash`, `fire_probability(squad_pos, noise)` |
| `Commander` | `update(dt, squad_pos, noise)`, `belief` (rows × cols), `awareness` (0–1), `dispatches`, `reconstruct() → (viterbi_path, accuracy)` |

`noise` is always one of `"still"`, `"walk"`, `"run"`; the game loop sets it from the squad's speed (below 0.5 px per frame is still, below 4 is walk).

## 4. Player side and the World → everyone

- `entities.Squad` keeps `joints` (a list of `(x, y)`; `joints[0]` is the leader), `leader`, `update(target)` and `heading()`. Drawing must never move the squad.
- `entities.Intel` keeps `position`, `collected` and `update(squad)`.
- `entities.Searchlight` keeps `tower`, `position` (the pool's centre), `current_points`, `update(dt)` and `check_collision(squad)`.
- `world.World(difficulty, seed, tracker, chase, strategy, share_alarms)` owns a whole mission:
  - `start()`, `step(target, dt)` → `"ready" / "playing" / "won" / "failed"`, and `max_speed(wants_run)`;
  - `squad`, `intel`, `turrets`, `drones`, `searchlights`, `minefields`, `sensors`, `commander`, `plan`;
  - `noise`, `stamina`, `cause`, `replay`.

  `main.py` only draws a World; `experiments/bot.py` plays one headless.

## 5. Experiment output

Each script in `experiments/` writes `experiments/results/<script name>.csv` and `.png` using the helpers in `experiments/_setup.py` (shared colours, `style`, `save`).
