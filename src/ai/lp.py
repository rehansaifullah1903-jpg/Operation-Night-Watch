"""Linear Programming: the Simplex method, tableau form.

Solves   maximise   c . x
         subject to A x <= b,   x >= 0,   with b >= 0

One slack variable per constraint turns each inequality into an equation,
and the slack variables form the starting basis (the origin is feasible
because b >= 0). Each iteration picks an entering variable (most negative
reduced cost, Bland's rule on ties to avoid cycling), runs the ratio test for
the leaving variable, and pivots. At the optimum, the objective-row entries
under the slack columns are the dual values (shadow prices), which
game_theory.py uses to read off the other player's strategy.
"""
from dataclasses import dataclass, field

EPS = 1e-9


@dataclass
class LPResult:
    status: str                 # "optimal" or "unbounded"
    x: list                     # values of the decision variables
    objective: float
    duals: list                 # shadow price of each constraint
    slacks: list                # slack left in each constraint
    iterations: int
    pivots: list = field(default_factory=list)   # (entering, leaving row) per iteration


def simplex(c, A, b, max_iterations=500):
    m, n = len(A), len(c)
    if any(v < -EPS for v in b):
        raise ValueError("this Simplex needs b >= 0 so the origin is a feasible start")

    # Tableau rows: [A | I | b]; objective row: [-c | 0 | 0]
    tableau = [list(map(float, A[i])) + [1.0 if j == i else 0.0 for j in range(m)] + [float(b[i])]
               for i in range(m)]
    objective = [-float(v) for v in c] + [0.0] * m + [0.0]
    basis = [n + i for i in range(m)]
    pivots = []

    for iteration in range(max_iterations):
        # entering variable: most negative reduced cost (lowest index on ties = Bland)
        entering, best = None, -EPS
        for j in range(n + m):
            if objective[j] < best:
                entering, best = j, objective[j]
        if entering is None:
            break  # no negative reduced cost: optimal

        # ratio test for the leaving row (lowest basis index on ties = Bland)
        leaving, best_ratio = None, None
        for i in range(m):
            a = tableau[i][entering]
            if a > EPS:
                ratio = tableau[i][-1] / a
                if best_ratio is None or ratio < best_ratio - EPS or \
                        (abs(ratio - best_ratio) <= EPS and basis[i] < basis[leaving]):
                    leaving, best_ratio = i, ratio
        if leaving is None:
            return LPResult("unbounded", [], float("inf"), [], [], iteration, pivots)

        # pivot
        pivot = tableau[leaving][entering]
        tableau[leaving] = [v / pivot for v in tableau[leaving]]
        for i in range(m):
            if i != leaving and abs(tableau[i][entering]) > EPS:
                factor = tableau[i][entering]
                tableau[i] = [v - factor * p for v, p in zip(tableau[i], tableau[leaving])]
        factor = objective[entering]
        objective = [v - factor * p for v, p in zip(objective, tableau[leaving])]
        basis[leaving] = entering
        pivots.append((entering, leaving))
    else:
        iteration = max_iterations

    x = [0.0] * (n + m)
    for i, var in enumerate(basis):
        x[var] = tableau[i][-1]
    return LPResult("optimal", x[:n], objective[-1], objective[n:n + m], x[n:], len(pivots), pivots)
