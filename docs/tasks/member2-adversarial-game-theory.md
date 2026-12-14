# Member 2 — Abdul Rahman Haider: Adversarial Search and Game Theory

**Branch:** `member2`
**You own:** `src/ai/adversarial.py`, `src/ai/game_theory.py`, `PatrolDrone` in `src/agents.py`
**Course topics:** Adversarial Search (Minimax, alpha-beta); Game Theory (payoff matrices, dominance, Nash equilibrium)
**Your experiments:** `alphabeta_pruning.py`, `game_theory_corridors.py`
**Your report section:** `docs/report/member2-adversarial-game-theory.md`

## What is already built
Drones chase with depth-4 minimax and alpha-beta pruning. The commander plays the corridor game's Nash mixed strategy. Read [docs/AI_DESIGN.md](../AI_DESIGN.md), sections 3 and 4.

## Your tasks
1. **Own the code.** Be able to trace alpha-beta on the Russell & Norvig Figure 5.2 tree (it's in `tests/test_ai_algorithms.py`). Explain why move ordering prunes more, and how `solve_zero_sum` turns the game into an LP and reads the row strategy from the duals.
2. **Demo script (2 minutes).** In game: **G** for the payoff matrix and Nash strategy. Get spotted by a drone, then **I** to show the minimax nodes and cut-offs.
3. **Report section.** Fill `docs/report/member2-adversarial-game-theory.md` with both graphs. Explain why no level had a saddle point, so the commander must randomise.
4. **Your own extension (pick one):**
   - Iterative deepening plus a transposition table for the chase, with a measurement of the node savings.
   - A Prisoner's-Dilemma-style non-zero-sum variant: two drones decide whether to share an alarm; find the dominant strategies and the Nash equilibrium.
   - A sequential version of the corridor game: the squad moves first and the commander observes it. Solve it by backward induction.
