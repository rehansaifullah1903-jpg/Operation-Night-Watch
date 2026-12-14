# Member 1 — Muhammad Rehan: Search, CSPs and Linear Programming (+ repo lead)

**Branch:** `member1`
**You own:** `src/ai/search.py`, `src/ai/csp.py`, `src/ai/lp.py`, `src/level_design.py`, `src/world.py`, `src/main.py`, `src/hud.py`, `src/first_person.py`
**Course topics:** Problem Solving by Search; Constraint Satisfaction Problems and backtracking; Linear Programming
**Your experiments:** `search_comparison.py`, `csp_heuristics.py`, `lp_budget.py` (+ `ga_baseline.py` for comparison)
**Your report section:** `docs/report/member1-search-csp-lp.md`

## What is already built
The whole pipeline works and is tested. Read [docs/AI_DESIGN.md](../AI_DESIGN.md), sections 2, 5 and 6.

## Your tasks
1. **Own the code.** Read every function in your three `ai/` modules and `level_design.py` until you can explain it on a whiteboard: the frontier of each search, how the Simplex chooses its pivot, how AC-3 revises an arc. The viva will ask.
2. **Demo script (2 minutes).** In game: **I** for the CSP and LP numbers, **P** for the UCS route, then explain why the intel always sits on that route.
3. **Report section.** Fill `docs/report/member1-search-csp-lp.md` with the three graphs and their tables (the numbers are in `experiments/results/*.csv`).
4. **Your own extension (pick one):**
   - Iterative-deepening A* (IDA*), added to `search.py` and the search experiment.
   - Show the GA vs CSP trade-off in one graph (time to a valid level, and level difficulty).
   - A second LP for the commander, e.g. how many sensors to buy against a sensor budget.
5. **Integration (repo lead).** Review and merge the members' pull requests. Run `python -m pytest tests -q` and one game on each difficulty before every merge.
