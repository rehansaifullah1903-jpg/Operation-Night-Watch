# Shared contracts

These are the points where one member's code calls another's. Change them only by agreement in the group chat, then update this file in the same PR. `tests/test_contracts.py` checks the parts that exist today. Run it before every PR.

## 1. Base layout → turrets (Member 1 → Member 2)

`generate_optimized_ropes(world_size, num_of_ropes, start_area, end_area)` in `rope_optimizer.py` returns a **list of tuples**:

```python
(x, y, length, points)   # one per turret
```

| Field | Type | Meaning today | Meaning in Nightfall |
|---|---|---|---|
| `x`, `y` | int | rope anchor in world pixels | turret position |
| `length` | int | segment length (3–7) | keep: used for reach |
| `points` | int | number of segments (30–35) | keep: used for reach |

Reach = `length * points` pixels. `main.py` builds each turret with `SmartVerletRope((x, y), points, length)`. **Keep that constructor signature.**

**Minefields (done by Member 1):** `generate_base_layout(world_size, num_ropes, num_minefields, start_area, end_area)` returns `(turret_genes, minefield_genes, optimizer)`. A minefield gene is `(x, y, radius)`; `main.py` turns each one into a `Minefield` (`src/minefield.py`, Member 1), which hides its mines until the commando is close and ends the mission if one is stepped on. `optimizer.best_path` is the safe route the BFS found (press **P** in-game to see it). `generate_optimized_ropes(...)` still works and returns turret genes only.

## 2. Enemies → detection meter (Member 2 → Member 3)

`main.py` collects threats each frame and calls `FuzzyAlert.update_danger_level(threats)`, where `threats` is a list of:

```python
(distance, velocity, threat_type)   # today
(distance, velocity, threat_type, visibility)   # Nightfall: Member 3 adds visibility
```

| Field | Type | Range |
|---|---|---|
| `distance` | float | pixels from the commando's head to the enemy's `points[0]`; only threats under 180 px are sent |
| `velocity` | float | from `calculate_velocity(enemy)`: length of `enemy.velocities[0]`; **must never be `None`** |
| `threat_type` | str | `'rope'` (turret) or `'tentacle'` (drone). Keep these strings even after the reskin |
| `visibility` | float | 0.0 = fully hidden … 1.0 = fully exposed (line of sight + searchlight) |

So Member 2's turrets and drones must keep these attributes: `points` (list of `pygame.Vector2`, `points[0]` = head/barrel), `velocities` (same length as `points`) and `is_visible`.

## 3. Difficulty → enemies (Member 3 → Member 2)

`DifficultySettings.get_settings()` returns a dict. Keys today:

```python
{'num_slimes': int, 'num_tentacles': int, 'num_ropes': int}
```

Keys to add (Member 3 adds them to the dict; Member 2 reads them; Member 1 passes them through in `main.py`). Defaults keep today's behaviour:

| Key | Default | Used by |
|---|---|---|
| `enemy_exploration_rate` | `0.15` (today's value in both classes) | Member 2: starting epsilon |
| `enemy_strike_speed` | `1.2` (today's `base_strike_speed` in the drone class) | Member 2: drone dive and turret fire speed |
| `alert_sensitivity` | `1.0` | Member 3: multiplies the fuzzy output |
| `num_minefields` | `max(4, num_ropes // 6)` (used by `main.py` until the key exists) | Member 1: minefield count |

## 4. Commando and intel (Member 3 → everyone)

`Chain` keeps `joints` (list of `(x, y)` tuples; `joints[0]` = commando's head) and `get_body_points()`. `Coin` keeps `position` (`pygame.Vector2`), `collected` and `follow_distance`. Everyone reads these.

## 5. Experiment output (everyone)

Each script writes into `experiments/results/` with the member prefix, so files never clash:

- Member 1: `m1_ga_convergence.csv`, `m1_ga_convergence.png`
- Member 2: `m2_episodes.csv` (columns below), `m2_rewards.png`
- Member 3: `m3_membership_functions.png`, `m3_defuzz_compare.png`

`m2_episodes.csv` columns: `episode, agent_type, total_reward, hits, epsilon, difficulty, timestamp`.
