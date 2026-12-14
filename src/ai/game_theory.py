"""Game Theory: payoff matrices, dominant strategies, saddle points and the
Nash equilibrium of two-player zero-sum games (solved with our Simplex).

Convention: payoff[i][j] is what the ROW player wins (and the column player
loses) when row plays i and column plays j. The row player maximises.
"""
from dataclasses import dataclass

from .lp import simplex


@dataclass
class ZeroSumSolution:
    row_strategy: list      # probability of each row action
    col_strategy: list      # probability of each column action
    value: float            # expected payoff to the row player at equilibrium
    iterations: int         # Simplex pivots


def maximin(payoff):
    """Row player's security level: best worst case over pure strategies."""
    return max(min(row) for row in payoff)


def minimax_value(payoff):
    """Column player's security level: smallest best-case loss over pure strategies."""
    cols = len(payoff[0])
    return min(max(payoff[i][j] for i in range(len(payoff))) for j in range(cols))


def pure_saddle_point(payoff):
    """(row, col) of a pure-strategy equilibrium if maximin == minimax, else None."""
    for i, row in enumerate(payoff):
        for j, v in enumerate(row):
            if v == min(row) and v == max(payoff[k][j] for k in range(len(payoff))):
                return i, j
    return None


def strictly_dominated(payoff, rows, cols):
    """One strictly dominated row or column among the remaining ones, or None."""
    for i in rows:
        for k in rows:
            if k != i and all(payoff[k][j] > payoff[i][j] for j in cols):
                return "row", i, k
    for j in cols:
        for k in cols:
            if k != j and all(payoff[i][k] < payoff[i][j] for i in rows):
                return "col", j, k   # the column player prefers smaller payoffs
    return None


def iterated_elimination(payoff):
    """Iterated elimination of strictly dominated strategies.
    Returns (remaining rows, remaining cols, log of eliminations)."""
    rows, cols, log = list(range(len(payoff))), list(range(len(payoff[0]))), []
    while True:
        found = strictly_dominated(payoff, rows, cols)
        if not found:
            return rows, cols, log
        side, loser, winner = found
        (rows if side == "row" else cols).remove(loser)
        log.append(f"{side} {loser} is strictly dominated by {side} {winner}")


def solve_zero_sum(payoff):
    """Mixed-strategy Nash equilibrium of a zero-sum game via linear programming.

    Shift the matrix so every entry is positive (value > 0), then solve the
    column player's LP:  maximise sum(y)  s.t.  A y <= 1, y >= 0.
    Then value = 1 / sum(y), the column strategy is y * value, and the row
    strategy comes from the LP's dual values (shadow prices) times value.
    """
    shift = 1.0 - min(min(row) for row in payoff)
    A = [[v + shift for v in row] for row in payoff]
    m, n = len(A), len(A[0])
    result = simplex([1.0] * n, A, [1.0] * m)
    total = sum(result.x)
    value = 1.0 / total
    col = [y * value for y in result.x]
    row = [d * value for d in result.duals]
    return ZeroSumSolution(_normalise(row), _normalise(col), value - shift, result.iterations)


def expected_payoff(payoff, row_strategy, col_strategy):
    return sum(row_strategy[i] * col_strategy[j] * payoff[i][j]
               for i in range(len(payoff)) for j in range(len(payoff[0])))


def _normalise(p):
    p = [max(0.0, v) for v in p]
    s = sum(p) or 1.0
    return [v / s for v in p]
