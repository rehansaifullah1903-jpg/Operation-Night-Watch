# Member 1 — Muhammad Rehan: Level Generation (Genetic Algorithm + CSP) and Integration

**Branch:** `member1`
**You own:** `src/rope_optimizer.py`, `src/main.py`, `src/camera.py`
**AI topics for the report:** genetic algorithms (selection, crossover, mutation, fitness), constraint satisfaction, search (BFS / A*)

## What is there now
`rope_optimizer.py` evolves 100 rope layouts for 1000 generations. It keeps the top 20, uses one-point crossover and mutates with probability 0.1. The fitness function puts −100 on any rope whose reach box touches the Start or End Area.
- `is_path_clear()` is a placeholder that always returns `True`, so the "level is always solvable" constraint is never checked.
- 1000 generations run on every new level, so the loading screen is slow.
- `mutate()` picks a new random `length` and `points` every time. It doesn't nudge them like it does `x` and `y`.

## Tasks
1. **Make the solvability constraint real.** Implement `is_path_clear()` with BFS or A* on a coarse grid (for example 40×40 px cells). Mark cells inside any rope's reach as blocked and search from the Start Area to the End Area. Give a large reward in `fitness()` only when a path exists.
2. **Speed up the GA.** Add early stopping: stop when the best fitness hasn't improved for N generations, or when every constraint is met. Print the generation it stopped at and how long it took.
3. **Fix mutation** so `length` and `points` change by ±1 instead of being re-rolled.
4. **Experiment for the report.** Write `experiments/ga_convergence.py`, which runs the optimizer headless and plots best and average fitness per generation. Compare two settings, such as a mutation rate of 0.1 vs 0.3. Save the PNG in `experiments/results/`.
5. **Integration (repo lead).** Review and merge the members' PRs, and keep `main.py` working with everyone's changes. Before each merge, do a test run on Easy, Medium and Hard.

## Done when
- A level with no path from start to end can no longer be generated (show it by drawing the grid path once with a debug key).
- Level load time is lower than before, with the numbers in your report section.
- The convergence graph is in `experiments/results/`.
- You've written the GA + CSP section of the report in `docs/report/`.
