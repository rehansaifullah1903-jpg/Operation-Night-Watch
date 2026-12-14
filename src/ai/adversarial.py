"""Adversarial Search: depth-limited Minimax and Minimax with alpha-beta pruning.

Works on any game object with:
    actions(state)          legal moves
    result(state, action)   next state
    is_terminal(state)
    utility(state)          value for MAX at terminal states
    evaluate(state)         heuristic value for MAX at the depth cut-off
    to_move(state)          "MAX" or "MIN"

PursuitGame below is the drone chase: the drone (MAX) tries to reach the
squad, the squad (MIN) tries to stay away, moving one grid cell per turn.
"""
from collections import deque
from dataclasses import dataclass

INF = float("inf")


@dataclass
class SearchStats:
    nodes: int = 0
    cutoffs: int = 0
    root: list = None       # alpha-beta: (move, value, nodes in its subtree) for each root move


def minimax_decision(game, state, depth):
    stats = SearchStats()

    def value(s, d):
        stats.nodes += 1
        if game.is_terminal(s):
            return game.utility(s)
        if d == 0:
            return game.evaluate(s)
        children = [value(game.result(s, a), d - 1) for a in game.actions(s)]
        return max(children) if game.to_move(s) == "MAX" else min(children)

    stats.nodes += 1
    best = max(game.actions(state), key=lambda a: value(game.result(state, a), depth - 1))
    return best, stats


def alphabeta_decision(game, state, depth):
    stats = SearchStats()

    def max_value(s, d, alpha, beta):
        stats.nodes += 1
        if game.is_terminal(s):
            return game.utility(s)
        if d == 0:
            return game.evaluate(s)
        v = -INF
        for a in game.ordered_actions(s):
            v = max(v, min_value(game.result(s, a), d - 1, alpha, beta))
            if v >= beta:
                stats.cutoffs += 1
                return v          # MIN above will never allow this branch
            alpha = max(alpha, v)
        return v

    def min_value(s, d, alpha, beta):
        stats.nodes += 1
        if game.is_terminal(s):
            return game.utility(s)
        if d == 0:
            return game.evaluate(s)
        v = INF
        for a in game.ordered_actions(s):
            v = min(v, max_value(game.result(s, a), d - 1, alpha, beta))
            if v <= alpha:
                stats.cutoffs += 1
                return v          # MAX above will never allow this branch
            beta = min(beta, v)
        return v

    stats.nodes += 1
    stats.root = []
    best, alpha = None, -INF
    for a in game.ordered_actions(state):
        before = stats.nodes
        v = min_value(game.result(state, a), depth - 1, alpha, INF)
        stats.root.append((a, v, stats.nodes - before))
        if best is None or v > alpha:
            best, alpha = a, v
    return best, stats


class PursuitGame:
    """State: (drone cell, squad cell, whose turn). Cells are (col, row) on the grid.

    The drone wins (+100, earlier is better) by reaching the squad's cell.
    Cut-off evaluation: minus the distance between them (Manhattan on an open
    grid, BFS path length when there are walls).
    """
    MOVES = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))

    def __init__(self, cols, rows, blocked_for_squad=(), max_turns=None, walls=()):
        self.cols, self.rows = cols, rows
        self.blocked = set(blocked_for_squad)
        self.walls = set(walls)          # cells neither side can enter
        self._dist_from = {}             # target cell -> BFS distances to it

    def to_move(self, state):
        return "MAX" if state[2] == 0 else "MIN"

    def _inside(self, cell):
        return 0 <= cell[0] < self.cols and 0 <= cell[1] < self.rows

    def actions(self, state):
        drone, squad, turn = state
        here = drone if turn == 0 else squad
        moves = []
        for dc, dr in self.MOVES:
            nxt = (here[0] + dc, here[1] + dr)
            if (self._inside(nxt) and nxt not in self.walls
                    and (turn == 0 or nxt not in self.blocked)):
                moves.append((dc, dr))
        return moves

    def ordered_actions(self, state):
        """Good moves first so alpha-beta prunes more: drone closes in, squad runs away."""
        drone, squad, turn = state
        def dist_after(a):
            d, s = (self.result(state, a)[0], squad) if turn == 0 else (drone, self.result(state, a)[1])
            return self.distance(d, s)
        return sorted(self.actions(state), key=dist_after, reverse=(turn == 1))

    def distance(self, a, b):
        """Steps from a to b. Without walls that is the Manhattan distance; with walls
        it is the BFS path length around them, so a drone behind a wall does not
        think it is close. One BFS per target cell, cached."""
        if not self.walls:
            return abs(a[0] - b[0]) + abs(a[1] - b[1])
        if b not in self._dist_from:
            dist, frontier = {b: 0}, deque([b])
            while frontier:
                cell = frontier.popleft()
                for dc, dr in self.MOVES[1:]:
                    nxt = (cell[0] + dc, cell[1] + dr)
                    if self._inside(nxt) and nxt not in self.walls and nxt not in dist:
                        dist[nxt] = dist[cell] + 1
                        frontier.append(nxt)
            self._dist_from[b] = dist
        return self._dist_from[b].get(a, self.cols * self.rows)   # unreachable: worst case

    def result(self, state, action):
        drone, squad, turn = state
        if turn == 0:
            return ((drone[0] + action[0], drone[1] + action[1]), squad, 1)
        return (drone, (squad[0] + action[0], squad[1] + action[1]), 0)

    def is_terminal(self, state):
        return state[0] == state[1]

    def utility(self, state):
        return 100.0

    def evaluate(self, state):
        drone, squad, _ = state
        return -self.distance(drone, squad)
