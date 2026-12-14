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


# =====================================================================
# Non-zero-sum games: dominant strategies, pure Nash equilibria, Prisoner's Dilemma
# =====================================================================
class BimatrixGame:
    """Two players, each with its own payoff: row[i][j] for the row player, col[i][j] for the column player."""

    def __init__(self, row_actions, col_actions, row_payoff, col_payoff):
        self.row_actions, self.col_actions = list(row_actions), list(col_actions)
        self.row, self.col = row_payoff, col_payoff

    def dominant_strategy(self, player):
        """Index of a strictly dominant strategy for 'row' or 'col', else None."""
        if player == "row":
            n, m, pay = len(self.row_actions), len(self.col_actions), lambda i, j: self.row[i][j]
        else:
            n, m, pay = len(self.col_actions), len(self.row_actions), lambda i, j: self.col[j][i]
        for i in range(n):
            if all(all(pay(i, j) > pay(k, j) for j in range(m)) for k in range(n) if k != i):
                return i
        return None

    def pure_nash_equilibria(self):
        """Cells where neither player gains by changing only its own action."""
        eq = []
        for i in range(len(self.row_actions)):
            for j in range(len(self.col_actions)):
                row_best = all(self.row[i][j] >= self.row[k][j] for k in range(len(self.row_actions)))
                col_best = all(self.col[i][j] >= self.col[i][k] for k in range(len(self.col_actions)))
                if row_best and col_best:
                    eq.append((i, j))
        return eq

    def pareto_dominated(self, cell):
        i, j = cell
        return any(self.row[a][b] >= self.row[i][j] and self.col[a][b] >= self.col[i][j] and
                   (self.row[a][b], self.col[a][b]) != (self.row[i][j], self.col[i][j])
                   for a in range(len(self.row_actions)) for b in range(len(self.col_actions)))


def drone_alarm_dilemma(temptation=5, reward=3, punishment=1, sucker=0):
    """Two drones see the squad. Each may Share the sighting (the team is more likely to catch
    it) or Keep it (hoping to make the catch itself and get the credit). Sharing alone gives
    the other drone the credit. T > R > P > S makes it a Prisoner's Dilemma: Keep is dominant,
    yet both sharing is better for both. That is why the commander orders drones to share."""
    actions = ["Share", "Keep"]
    row = [[reward, sucker], [temptation, punishment]]
    col = [[reward, temptation], [sucker, punishment]]
    return BimatrixGame(actions, actions, row, col)


# =====================================================================
# Sequential games: backward induction
# =====================================================================
def backward_induction(node):
    """node = {"player": p, "moves": {action: child}} or a leaf {"payoff": (p0, p1, ...)}.
    Returns (payoff vector, plan) where plan lists the chosen action at every decision node
    on the equilibrium path (subgame-perfect equilibrium)."""
    if "payoff" in node:
        return node["payoff"], []
    best, best_plan, best_action = None, None, None
    for action, child in node["moves"].items():
        payoff, plan = backward_induction(child)
        if best is None or payoff[node["player"]] > best[node["player"]]:
            best, best_plan, best_action = payoff, plan, action
    return best, [best_action] + best_plan


def corridor_sequential(payoff, commander_actions, corridors):
    """The corridor game when the squad must commit first and the commander sees its choice.
    Player 0 = squad (wants low detection), player 1 = commander (wants high detection)."""
    tree = {"player": 0, "moves": {
        corridors[j]: {"player": 1, "moves": {
            commander_actions[i]: {"payoff": (-payoff[i][j], payoff[i][j])} for i in range(len(commander_actions))}}
        for j in range(len(corridors))}}
    (squad, commander), plan = backward_induction(tree)
    return commander, plan
