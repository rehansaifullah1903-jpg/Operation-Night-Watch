"""Constraint Satisfaction Problems: backtracking search with MRV, degree,
LCV, forward checking and AC-3 (maintaining arc consistency).

A CSP has variables, a domain of values for each, binary constraints between
neighbouring variables, optional count limits (how many variables may take a
value), and an optional global check run on complete assignments.
Every heuristic and inference can be switched off, so the CSP experiment can
measure how much each one helps.
"""
import random
import time
from collections import deque
from dataclasses import dataclass


@dataclass
class CSPStats:
    assignments: int = 0      # values tried
    backtracks: int = 0       # dead ends undone
    checks: int = 0           # binary constraint checks
    pruned: int = 0           # values removed by inference
    global_rejects: int = 0   # complete assignments the global check refused
    seconds: float = 0.0


class CSP:
    def __init__(self, variables, domains, neighbors, constraint,
                 count_limits=None, global_check=None, unary=None):
        """
        variables:    list of variable names
        domains:      dict var -> list of values
        neighbors:    dict var -> list of vars it shares a binary constraint with
        constraint:   f(A, a, B, b) -> True if A=a and B=b are compatible
        count_limits: dict value -> (min, max) occurrences over all variables
        global_check: f(assignment) -> True if a complete assignment is acceptable
        unary:        f(var, value) -> True if the value is allowed for var
        """
        self.variables = list(variables)
        self.domains = {v: list(domains[v]) for v in self.variables}
        if unary:
            self.domains = {v: [x for x in d if unary(v, x)] for v, d in self.domains.items()}
        self.neighbors = neighbors
        self.constraint = constraint
        self.count_limits = count_limits or {}
        self.global_check = global_check
        self.stats = CSPStats()

    # ---------- constraint helpers ----------
    def compatible(self, A, a, B, b):
        self.stats.checks += 1
        return self.constraint(A, a, B, b)

    def consistent(self, var, value, assignment):
        for other in self.neighbors.get(var, ()):
            if other in assignment and not self.compatible(var, value, other, assignment[other]):
                return False
        if value in self.count_limits:
            used = sum(1 for x in assignment.values() if x == value)
            if used + 1 > self.count_limits[value][1]:
                return False
        return True

    def counts_still_reachable(self, assignment, domains):
        """Each value with a minimum can still reach it with the unassigned variables left."""
        for value, (low, _) in self.count_limits.items():
            used = sum(1 for x in assignment.values() if x == value)
            could = sum(1 for v in self.variables if v not in assignment and value in domains[v])
            if used + could < low:
                return False
        return True


# ---------- AC-3 ----------
def ac3(csp, domains, queue=None, removals=None):
    """Make every arc (X, Y) consistent. Returns False if some domain becomes empty."""
    if queue is None:
        queue = deque((X, Y) for X in csp.variables for Y in csp.neighbors.get(X, ()))
    else:
        queue = deque(queue)
    while queue:
        X, Y = queue.popleft()
        if revise(csp, domains, X, Y, removals):
            if not domains[X]:
                return False
            for Z in csp.neighbors.get(X, ()):
                if Z != Y:
                    queue.append((Z, X))
    return True


def revise(csp, domains, X, Y, removals):
    revised = False
    for x in list(domains[X]):
        if not any(csp.compatible(X, x, Y, y) for y in domains[Y]):
            domains[X].remove(x)
            csp.stats.pruned += 1
            if removals is not None:
                removals.append((X, x))
            revised = True
    return revised


# ---------- variable and value ordering ----------
def select_variable(csp, assignment, domains, mrv, rng):
    unassigned = [v for v in csp.variables if v not in assignment]
    if not mrv:
        return unassigned[0]
    # MRV: fewest values still legal given the current assignment (not just the stored domain,
    # which only shrinks when inference is on); ties broken by degree (most unassigned neighbours)
    def legal(v):
        return sum(1 for x in domains[v]
                   if all(n not in assignment or csp.constraint(v, x, n, assignment[n])
                          for n in csp.neighbors.get(v, ())))

    def key(v):
        degree = sum(1 for n in csp.neighbors.get(v, ()) if n not in assignment)
        return (legal(v), -degree, rng.random())
    return min(unassigned, key=key)


def order_values(csp, var, assignment, domains, lcv, rng):
    values = list(domains[var])
    rng.shuffle(values)  # variety between levels; LCV below is a stable sort on top of this
    if not lcv:
        return values

    # LCV: try first the value that rules out the fewest choices for neighbours
    def ruled_out(value):
        return sum(1 for n in csp.neighbors.get(var, ()) if n not in assignment
                   for y in domains[n] if not csp.compatible(var, value, n, y))
    return sorted(values, key=ruled_out)


# ---------- inference ----------
def forward_check(csp, var, value, assignment, domains, removals):
    for n in csp.neighbors.get(var, ()):
        if n in assignment:
            continue
        for y in list(domains[n]):
            if not csp.compatible(var, value, n, y):
                domains[n].remove(y)
                removals.append((n, y))
                csp.stats.pruned += 1
        if not domains[n]:
            return False
    return True


def enforce_count_max(csp, assignment, domains, removals):
    """When a value has reached its maximum, remove it from every unassigned domain."""
    for value, (_, high) in csp.count_limits.items():
        if sum(1 for x in assignment.values() if x == value) >= high:
            for v in csp.variables:
                if v not in assignment and value in domains[v]:
                    domains[v].remove(value)
                    removals.append((v, value))
                    csp.stats.pruned += 1
                    if not domains[v]:
                        return False
    return True


# ---------- backtracking ----------
def backtracking_search(csp, mrv=True, lcv=True, inference="mac", seed=None, max_assignments=200000, trace=None):
    """inference: None, "fc" (forward checking) or "mac" (AC-3 after every assignment).
    trace: optional list that receives ("assign", var, value) and ("undo", var) events,
    so the search can be replayed (the game's briefing screen animates it).
    Returns (assignment or None, stats)."""
    rng = random.Random(seed)
    csp.stats = CSPStats()
    started = time.perf_counter()
    domains = {v: list(d) for v, d in csp.domains.items()}
    if inference == "mac" and not ac3(csp, domains):   # AC-3 as preprocessing
        csp.stats.seconds = time.perf_counter() - started
        return None, csp.stats

    def restore(removals):
        for v, x in removals:
            domains[v].append(x)

    def backtrack(assignment):
        if len(assignment) == len(csp.variables):
            if csp.global_check and not csp.global_check(assignment):
                csp.stats.global_rejects += 1
                return None
            return dict(assignment)
        if csp.stats.assignments >= max_assignments:
            return None
        var = select_variable(csp, assignment, domains, mrv, rng)
        for value in order_values(csp, var, assignment, domains, lcv, rng):
            if not csp.consistent(var, value, assignment):
                continue
            csp.stats.assignments += 1
            assignment[var] = value
            if trace is not None:
                trace.append(("assign", var, value))
            removals = [(var, x) for x in domains[var] if x != value]
            domains[var] = [value]
            ok = True
            if inference == "fc":
                ok = forward_check(csp, var, value, assignment, domains, removals)
            elif inference == "mac":
                ok = ac3(csp, domains, [(n, var) for n in csp.neighbors.get(var, ()) if n not in assignment], removals)
            if ok:
                ok = enforce_count_max(csp, assignment, domains, removals) and \
                    csp.counts_still_reachable(assignment, domains)
            if ok:
                result = backtrack(assignment)
                if result is not None:
                    return result
            restore(removals)
            del assignment[var]
            csp.stats.backtracks += 1
            if trace is not None:
                trace.append(("undo", var))
        return None

    solution = backtrack({})
    csp.stats.seconds = time.perf_counter() - started
    return solution, csp.stats


def map_coloring_csp(regions, adjacency, colors):
    """The classic map-colouring CSP: adjacent regions must get different colours."""
    neighbors = {r: [] for r in regions}
    for a, b in adjacency:
        neighbors[a].append(b)
        neighbors[b].append(a)
    return CSP(regions, {r: list(colors) for r in regions}, neighbors,
               lambda A, a, B, b: a != b)


def sudoku_csp(grid):
    """Sudoku as a CSP: 81 cells, values 1-9, every cell differs from its 20 peers
    (same row, column and 3x3 box). grid is an 81-character string, '0' or '.' for blanks."""
    cells = [(r, c) for r in range(9) for c in range(9)]
    peers = {}
    for r, c in cells:
        same = {(r, k) for k in range(9)} | {(k, c) for k in range(9)}
        br, bc = 3 * (r // 3), 3 * (c // 3)
        same |= {(br + i, bc + j) for i in range(3) for j in range(3)}
        peers[(r, c)] = sorted(same - {(r, c)})
    domains = {}
    for i, cell in enumerate(cells):
        ch = grid[i]
        domains[cell] = [int(ch)] if ch.isdigit() and ch != "0" else list(range(1, 10))
    return CSP(cells, domains, peers, lambda A, a, B, b: a != b)
