"""Problem Solving by Search: BFS, Uniform-Cost Search, Greedy best-first search and A*.

The state space is a grid of cells (col, row). Moving into a cell costs
1 + extra_cost[cell], so UCS and A* can prefer safe cells over dangerous ones.
Every search returns the path plus how much work it did (nodes expanded and
generated), which is what the search experiment compares.
"""
import heapq
import itertools
from collections import deque
from dataclasses import dataclass, field


@dataclass
class SearchResult:
    path: list                      # cells from start to goal, [] if no path
    cost: float                     # total path cost (inf if no path)
    expanded: int = 0               # nodes taken off the frontier and expanded
    generated: int = 0              # nodes added to the frontier
    explored: set = field(default_factory=set)

    @property
    def found(self):
        return bool(self.path)


class GridProblem:
    """A grid search problem.

    blocked:    set of cells that cannot be entered
    extra_cost: dict cell -> extra cost for entering that cell (default 0)
    """

    MOVES = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def __init__(self, cols, rows, start, goal, blocked=(), extra_cost=None):
        self.cols, self.rows = cols, rows
        self.start, self.goal = start, goal
        self.blocked = set(blocked)
        self.extra_cost = extra_cost or {}

    def in_bounds(self, cell):
        return 0 <= cell[0] < self.cols and 0 <= cell[1] < self.rows

    def successors(self, cell):
        c, r = cell
        for dc, dr in self.MOVES:
            nxt = (c + dc, r + dr)
            if self.in_bounds(nxt) and nxt not in self.blocked:
                yield nxt, 1.0 + self.extra_cost.get(nxt, 0.0)

    def heuristic(self, cell):
        """Manhattan distance: admissible because every step costs at least 1."""
        return abs(cell[0] - self.goal[0]) + abs(cell[1] - self.goal[1])


def _reconstruct(parents, goal):
    path, cell = [], goal
    while cell is not None:
        path.append(cell)
        cell = parents[cell]
    return path[::-1]


def _path_cost(problem, path):
    return sum(1.0 + problem.extra_cost.get(cell, 0.0) for cell in path[1:])


def breadth_first_search(problem):
    """Uninformed; finds the path with the fewest steps (ignores extra cost)."""
    start, goal = problem.start, problem.goal
    parents = {start: None}
    frontier = deque([start])
    result = SearchResult([], float("inf"), generated=1)
    while frontier:
        cell = frontier.popleft()
        result.expanded += 1
        result.explored.add(cell)
        if cell == goal:
            result.path = _reconstruct(parents, goal)
            result.cost = _path_cost(problem, result.path)
            return result
        for nxt, _ in problem.successors(cell):
            if nxt not in parents:
                parents[nxt] = cell
                frontier.append(nxt)
                result.generated += 1
    return result


def _best_first(problem, priority):
    """Shared best-first search. priority(g, cell) gives the frontier ordering."""
    start, goal = problem.start, problem.goal
    tie = itertools.count()               # keeps heap ordering stable when priorities tie
    frontier = [(priority(0.0, start), next(tie), start)]
    parents, g = {start: None}, {start: 0.0}
    closed = set()
    result = SearchResult([], float("inf"), generated=1)
    while frontier:
        _, _, cell = heapq.heappop(frontier)
        if cell in closed:
            continue                      # a stale, more expensive copy of this node
        closed.add(cell)
        result.expanded += 1
        if cell == goal:                  # goal test on expansion keeps UCS and A* optimal
            result.path = _reconstruct(parents, goal)
            result.cost = g[goal]
            result.explored = closed
            return result
        for nxt, step in problem.successors(cell):
            new_g = g[cell] + step
            if nxt not in closed and new_g < g.get(nxt, float("inf")):
                g[nxt], parents[nxt] = new_g, cell
                heapq.heappush(frontier, (priority(new_g, nxt), next(tie), nxt))
                result.generated += 1
    result.explored = closed
    return result


def uniform_cost_search(problem):
    """Orders the frontier by path cost g(n). Optimal, but explores in all directions."""
    return _best_first(problem, lambda g, cell: g)


def greedy_best_first_search(problem):
    """Orders the frontier by h(n) only. Fast, but the path is not guaranteed optimal."""
    return _best_first(problem, lambda g, cell: problem.heuristic(cell))


def a_star_search(problem):
    """Orders the frontier by f(n) = g(n) + h(n). Optimal with an admissible h."""
    return _best_first(problem, lambda g, cell: g + problem.heuristic(cell))


ALGORITHMS = {
    "BFS": breadth_first_search,
    "UCS": uniform_cost_search,
    "Greedy": greedy_best_first_search,
    "A*": a_star_search,
}
