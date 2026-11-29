# Member 1 — Muhammad Rehan: Base Layout (Genetic Algorithm + CSP) and Integration

**Branch:** `member1`
**You own:** `src/rope_optimizer.py`, `src/minefield.py`, `src/main.py`, `src/camera.py`
**Starter files:** `experiments/member1_ga/ga_convergence.py`, `docs/report/member1-ga-csp.md`
**Contracts you provide:** section 1 (layout genes, minefields) in `shared/contracts.md`
**AI topics for the report:** genetic algorithms (selection, crossover, mutation, fitness), constraint satisfaction, search (BFS / A*)

## What is there now
`rope_optimizer.py` evolves 100 rope layouts for 1000 generations. It keeps the top 20, uses one-point crossover and mutates with probability 0.1. The fitness function puts −100 on any rope whose reach box touches the Start or End Area.
- `is_path_clear()` is a placeholder that always returns `True`, so the "level is always solvable" constraint is never checked.
- 1000 generations run on every new level, so the loading screen is slow.
- `mutate()` picks a new random `length` and `points` every time. It doesn't nudge them like it does `x` and `y`.

## Tasks
1. **Turret placement.** The GA now places sentry turrets instead of ropes. Keep the genome as it is (x, y, reach) so Member 2's turret class plugs in unchanged.
2. **Add minefields.** Extend the genome with mine clusters: static, invisible until close, and instant fail if stepped on. Constraints: no mine within the insertion point or helipad, and no mine on the only open path.
3. **Make the solvability constraint real.** Implement `is_path_clear()` with BFS or A* on a coarse grid (for example 40×40 px cells). Block cells covered by a turret's reach or a mine, then search from the insertion point to the helipad. Give a large reward in `fitness()` only when a path exists.
4. **Speed up the GA.** Add early stopping: stop when the best fitness hasn't improved for N generations, or when every constraint is met. Fix `mutate()` so `length` and `points` change by ±1 instead of being re-rolled.
5. **Night base map.** In `main.py`, turn the Start and End Areas into an insertion point and a helipad, give the map a dark ground colour, and change the loading text and win/lose messages to Nightfall ones ("Intel secured", "Mission failed").
6. **Experiment for the report.** Write `experiments/ga_convergence.py`, which runs the optimizer headless and plots best and average fitness per generation. Compare two settings, such as a mutation rate of 0.1 vs 0.3. Save the PNG in `experiments/results/`.
7. **Integration (repo lead).** Review and merge the members' PRs, and keep `main.py` working with everyone's changes. Before each merge, do a test run on Easy, Medium and Hard.

## Done when
- No generated level can be impossible, and a debug key draws the path the search found.
- Mines and turrets never cover the insertion point or helipad.
- Level load time is lower than before, with the numbers in your report section.
- The convergence graph is in `experiments/results/`, and the GA + CSP section of the report is written in `docs/report/`.
