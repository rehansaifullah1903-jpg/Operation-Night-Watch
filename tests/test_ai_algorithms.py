"""Each course algorithm checked against a known textbook answer.

Run:  python -m pytest tests -q
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from ai import adversarial, csp, game_theory, hmm, lp, search  # noqa: E402


# ---------------- Search ----------------
def _maze():
    blocked = {(3, r) for r in range(0, 8)} | {(6, r) for r in range(2, 10)}
    danger = {(c, 9): 5.0 for c in range(0, 10)}       # bottom row is expensive
    return search.GridProblem(10, 10, (0, 0), (9, 0), blocked, danger)


def test_ucs_and_astar_find_the_same_optimal_cost():
    p = _maze()
    ucs, astar = search.uniform_cost_search(p), search.a_star_search(p)
    assert ucs.found and astar.found
    assert ucs.cost == pytest.approx(astar.cost)
    assert astar.expanded <= ucs.expanded              # the heuristic saves work


def test_bfs_finds_fewest_steps_and_greedy_is_not_better_than_optimal():
    p = _maze()
    bfs, ucs, greedy = search.breadth_first_search(p), search.uniform_cost_search(p), search.greedy_best_first_search(p)
    assert len(bfs.path) <= len(ucs.path)
    assert greedy.cost >= ucs.cost
    for step_a, step_b in zip(ucs.path, ucs.path[1:]):
        assert abs(step_a[0] - step_b[0]) + abs(step_a[1] - step_b[1]) == 1


def test_search_reports_no_path_when_walled_off():
    p = search.GridProblem(5, 5, (0, 0), (4, 4), {(2, r) for r in range(5)})
    for algorithm in search.ALGORITHMS.values():
        assert not algorithm(p).found


# ---------------- CSP ----------------
AUSTRALIA = ["WA", "NT", "SA", "Q", "NSW", "V", "T"]
BORDERS = [("WA", "NT"), ("WA", "SA"), ("NT", "SA"), ("NT", "Q"), ("SA", "Q"),
           ("SA", "NSW"), ("SA", "V"), ("Q", "NSW"), ("NSW", "V")]


@pytest.mark.parametrize("mrv,lcv,inference", [(False, False, None), (True, False, "fc"),
                                               (True, True, "fc"), (True, True, "mac")])
def test_australia_map_colouring(mrv, lcv, inference):
    problem = csp.map_coloring_csp(AUSTRALIA, BORDERS, ["red", "green", "blue"])
    solution, stats = csp.backtracking_search(problem, mrv=mrv, lcv=lcv, inference=inference, seed=1)
    assert solution is not None
    for a, b in BORDERS:
        assert solution[a] != solution[b]


def test_two_colours_are_not_enough_for_australia():
    problem = csp.map_coloring_csp(AUSTRALIA, BORDERS, ["red", "green"])
    solution, _ = csp.backtracking_search(problem, inference="mac", seed=1)
    assert solution is None


def test_ac3_prunes_neighbours_of_a_fixed_region():
    problem = csp.map_coloring_csp(AUSTRALIA, BORDERS, ["red", "green", "blue"])
    domains = {v: list(d) for v, d in problem.domains.items()}
    domains["SA"] = ["blue"]
    assert csp.ac3(problem, domains)
    for region in ("WA", "NT", "Q", "NSW", "V"):
        assert "blue" not in domains[region]


def test_count_limits_are_respected():
    vars_ = list(range(6))
    problem = csp.CSP(vars_, {v: ["a", "b"] for v in vars_}, {v: [] for v in vars_},
                      lambda *_: True, count_limits={"a": (2, 2)})
    solution, _ = csp.backtracking_search(problem, seed=3)
    assert sum(1 for v in solution.values() if v == "a") == 2


def test_sudoku_solved_and_valid():
    grid = "003020600900305001001806400008102900700000008006708200002609500800203009005010300"
    solution, stats = csp.backtracking_search(csp.sudoku_csp(grid), inference="mac", seed=0)
    assert solution is not None
    for (r, c), v in solution.items():
        if grid[r * 9 + c] != "0":
            assert v == int(grid[r * 9 + c])
    for k in range(9):
        assert sorted(solution[(k, c)] for c in range(9)) == list(range(1, 10))
        assert sorted(solution[(r, k)] for r in range(9)) == list(range(1, 10))


# ---------------- Linear programming ----------------
def test_simplex_textbook_problem():
    # max 3x + 5y  s.t.  x <= 4,  2y <= 12,  3x + 2y <= 18   ->  x=2, y=6, z=36
    result = lp.simplex([3, 5], [[1, 0], [0, 2], [3, 2]], [4, 12, 18])
    assert result.status == "optimal"
    assert result.x == pytest.approx([2, 6])
    assert result.objective == pytest.approx(36)
    assert result.duals == pytest.approx([0, 1.5, 1])   # shadow prices
    assert result.slacks == pytest.approx([2, 0, 0])


def test_simplex_detects_unbounded():
    assert lp.simplex([1, 1], [[1, -1]], [1]).status == "unbounded"


# ---------------- Game theory ----------------
def test_rock_paper_scissors_equilibrium_is_uniform():
    rps = [[0, -1, 1], [1, 0, -1], [-1, 1, 0]]
    sol = game_theory.solve_zero_sum(rps)
    assert sol.row_strategy == pytest.approx([1 / 3] * 3, abs=1e-6)
    assert sol.col_strategy == pytest.approx([1 / 3] * 3, abs=1e-6)
    assert sol.value == pytest.approx(0, abs=1e-9)


def test_matching_pennies_variant_mixed_strategy():
    payoff = [[2, -1], [-1, 1]]                       # row mixes 2/5, 3/5; value 1/5
    sol = game_theory.solve_zero_sum(payoff)
    assert sol.row_strategy == pytest.approx([0.4, 0.6], abs=1e-6)
    assert sol.value == pytest.approx(0.2, abs=1e-6)
    assert game_theory.expected_payoff(payoff, sol.row_strategy, sol.col_strategy) == pytest.approx(0.2, abs=1e-6)


def test_saddle_point_and_dominance():
    payoff = [[4, 2, 3], [1, 0, 2], [5, 1, 6]]
    assert game_theory.pure_saddle_point(payoff) == (0, 1)
    assert game_theory.maximin(payoff) == game_theory.minimax_value(payoff) == 2
    rows, cols, log = game_theory.iterated_elimination(payoff)
    assert 1 not in rows and log


def test_prisoners_dilemma_drone_alarm():
    game = game_theory.drone_alarm_dilemma()
    keep = game.row_actions.index("Keep")
    assert game.dominant_strategy("row") == keep and game.dominant_strategy("col") == keep
    assert game.pure_nash_equilibria() == [(keep, keep)]
    assert game.pareto_dominated((keep, keep))               # both sharing would be better for both


def test_backward_induction_entry_game():
    # entrant (0) chooses Out (0, 2) or In; incumbent (1) then Fights (-1, -1) or Accommodates (1, 1)
    tree = {"player": 0, "moves": {"Out": {"payoff": (0, 2)},
                                   "In": {"player": 1, "moves": {"Fight": {"payoff": (-1, -1)},
                                                                 "Accommodate": {"payoff": (1, 1)}}}}}
    payoff, plan = game_theory.backward_induction(tree)
    assert payoff == (1, 1) and plan == ["In", "Accommodate"]


def test_moving_first_never_helps_the_squad():
    payoff = [[0.6, 0.3, 0.3], [0.2, 0.7, 0.2], [0.25, 0.25, 0.65], [0.4, 0.45, 0.42]]
    nash = game_theory.solve_zero_sum(payoff).value
    sequential, plan = game_theory.corridor_sequential(payoff, ["W", "C", "E", "S"], ["West", "Centre", "East"])
    assert sequential >= nash - 1e-9 and len(plan) == 2


# ---------------- Adversarial search ----------------
class TreeGame:
    """Russell & Norvig Figure 5.2: MAX picks a branch, MIN picks a leaf. Minimax value 3."""
    LEAVES = {"B": [3, 12, 8], "C": [2, 4, 6], "D": [14, 5, 2]}

    def to_move(self, s): return "MAX" if s == "A" else "MIN"
    def actions(self, s): return ["B", "C", "D"] if s == "A" else [0, 1, 2]
    ordered_actions = actions
    def result(self, s, a): return a if s == "A" else (s, a)
    def is_terminal(self, s): return isinstance(s, tuple)
    def utility(self, s): return self.LEAVES[s[0]][s[1]]
    def evaluate(self, s): return 0


def test_minimax_and_alphabeta_on_textbook_tree():
    game = TreeGame()
    m_move, m_stats = adversarial.minimax_decision(game, "A", 2)
    ab_move, ab_stats = adversarial.alphabeta_decision(game, "A", 2)
    assert m_move == ab_move == "B"
    assert ab_stats.nodes < m_stats.nodes and ab_stats.cutoffs > 0


def test_pursuit_alphabeta_matches_minimax():
    game = adversarial.PursuitGame(12, 12)
    state = ((2, 2), (6, 5), 0)
    m_move, m_stats = adversarial.minimax_decision(game, state, 4)
    ab_move, ab_stats = adversarial.alphabeta_decision(game, state, 4)
    after_m, after_ab = game.result(state, m_move)[0], game.result(state, ab_move)[0]
    dist = lambda d: abs(d[0] - 6) + abs(d[1] - 5)
    assert dist(after_m) == dist(after_ab) == dist((2, 2)) - 1   # both close in by one step
    assert ab_stats.nodes < m_stats.nodes


def _u_wall():
    # a U open to the left: right side at col 8, arms along rows 2 and 9
    return {(8, r) for r in range(2, 10)} | {(c, 2) for c in range(4, 9)} | {(c, 9) for c in range(4, 9)}


def test_pursuit_walls_block_both_sides():
    game = adversarial.PursuitGame(16, 12, walls=_u_wall())
    assert (1, 0) not in game.actions(((7, 5), (10, 5), 0))   # drone can't fly into the wall
    assert (-1, 0) not in game.actions(((2, 2), (9, 5), 1))   # nor can the squad walk into it


def test_pursuit_drone_goes_around_wall():
    # Inside the U the straight-line move is blocked; with the BFS evaluation the
    # drone backs out of the opening instead of waiting at the wall.
    game = adversarial.PursuitGame(16, 12, walls=_u_wall())
    state = ((7, 5), (10, 5), 0)
    move, _ = adversarial.alphabeta_decision(game, state, 4)
    assert move == (-1, 0)
    assert game.distance((6, 5), (10, 5)) == game.distance((7, 5), (10, 5)) - 1


# ---------------- Probability, HMM, Viterbi ----------------
def _umbrella():
    # states: rain, dry; observation 0 = umbrella, 1 = no umbrella
    return hmm.HMM(["rain", "dry"], [0.5, 0.5], [[0.7, 0.3], [0.3, 0.7]], [[0.9, 0.1], [0.2, 0.8]])


def test_umbrella_filtering_matches_textbook():
    beliefs = _umbrella().forward([0, 0])
    assert beliefs[0][0] == pytest.approx(0.818, abs=1e-3)
    assert beliefs[1][0] == pytest.approx(0.883, abs=1e-3)


def test_umbrella_viterbi_matches_textbook():
    path, _ = _umbrella().viterbi([0, 0, 1, 0, 0])
    assert path == ["rain", "rain", "dry", "rain", "rain"]


def test_particle_filter_approaches_the_exact_filter():
    from ai.particle_filter import ParticleFilter
    g = hmm.GridHMM(10, 8, start_cells=[(0, 0)])
    pf = ParticleFilter(10, 8, n=4000, start_cells=[(0, 0)], seed=1)
    for c, r in [(0, 0), (1, 0), (2, 0), (2, 1), (3, 1)]:
        lik = np.full((8, 10), 0.05)
        lik[r, c] = 0.9
        exact = g.update(lik)
        pf.update(lik)
    assert np.abs(pf.belief() - exact).sum() < 0.2           # total variation distance is small
    assert pf.estimate() == (3, 1)


def test_grid_hmm_tracks_and_reconstructs_a_walk():
    g = hmm.GridHMM(10, 8, start_cells=[(0, 0)])
    start = g.belief.copy()
    walk = [(0, 0), (1, 0), (2, 0), (2, 1), (3, 1), (4, 1), (4, 2)]
    likelihoods = []
    for c, r in walk:
        lik = np.full((8, 10), 0.05)
        lik[r, c] = 0.9                                  # a sensor that is right most of the time
        likelihoods.append(lik)
        belief = g.update(lik)
    assert np.unravel_index(belief.argmax(), belief.shape) == (2, 4)
    path = g.viterbi(likelihoods, start)
    assert path == walk
