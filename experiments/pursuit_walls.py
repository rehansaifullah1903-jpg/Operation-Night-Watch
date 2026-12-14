"""Adversarial Search extension: does minimax beat a direct chase once there are walls?

On the open grid the drone's best move is almost always "step towards the squad",
so minimax and a direct chase behave the same. Here the drone starts inside a
U-shaped wall that opens away from the squad, so it has to back out and go round.
Four drone policies, 100 chases each, 60 turns, against two squads:
  random  - the squad wanders (one random legal move per turn)
  evasive - the squad steps to the cell furthest (by path) from the drone
One drone at the squad's speed can never catch an evasive squad, so for those
chases we report how close the drone keeps it (mean path distance over the chase).
Run:  python experiments/pursuit_walls.py
"""
import csv
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _setup  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ai import adversarial  # noqa: E402

COLS, ROWS, DEPTH = 16, 12, 4
WALLS = {(8, r) for r in range(2, 10)} | {(c, 2) for c in range(4, 9)} | {(c, 9) for c in range(4, 9)}


class ManhattanEval(adversarial.PursuitGame):
    """Same walls, but the drone still judges positions by straight-line distance."""
    def distance(self, a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])


def direct(game):
    """Greedy one-step chase: no lookahead, take the move that is closest afterwards."""
    def policy(state):
        drone, squad, _ = state
        return min(game.actions(state), key=lambda a: game.distance((drone[0] + a[0], drone[1] + a[1]), squad))
    return policy


def alphabeta(game):
    return lambda state: adversarial.alphabeta_decision(game, state, DEPTH)[0]


def random_squad(game, state, rng):
    return rng.choice(game.actions(state))


def evasive_squad(game, state, rng):
    drone, squad, _ = state
    acts = game.actions(state)
    rng.shuffle(acts)
    return max(acts, key=lambda a: game.distance(drone, (squad[0] + a[0], squad[1] + a[1])))


def chase(game, policy, squad_policy, trials=100, turns=60):
    rng = random.Random(0)
    referee = adversarial.PursuitGame(COLS, ROWS, walls=WALLS)   # the squad always sees the true paths
    inside = [(c, r) for c in range(5, 8) for r in range(3, 9)]
    outside = [(c, r) for c in range(10, COLS) for r in range(ROWS)]
    caught, steps, gaps = 0, [], []
    for _ in range(trials):
        state = (rng.choice(inside), rng.choice(outside), 0)
        for t in range(1, turns + 1):
            gaps.append(referee.distance(state[0], state[1]))
            state = game.result(state, policy(state))
            if not game.is_terminal(state):
                state = game.result(state, squad_policy(referee, state, rng))
            if game.is_terminal(state):
                caught += 1
                steps.append(t)
                break
    return caught / trials, (sum(steps) / len(steps) if steps else None), sum(gaps) / len(gaps)


def main():
    walls, manhattan = adversarial.PursuitGame(COLS, ROWS, walls=WALLS), ManhattanEval(COLS, ROWS, walls=WALLS)
    policies = [("Direct chase (Manhattan)", direct(manhattan)),
                ("Direct chase (BFS path)", direct(walls)),
                ("Alpha-beta, Manhattan eval", alphabeta(manhattan)),
                ("Alpha-beta, BFS eval", alphabeta(walls))]
    rows = []
    for squad_name, squad in [("random", random_squad), ("evasive", evasive_squad)]:
        for name, policy in policies:
            rate, turns, gap = chase(walls, policy, squad)
            rows.append({"squad": squad_name, "drone": name, "caught": rate,
                         "mean_turns": "" if turns is None else round(turns, 1), "mean_gap": round(gap, 2)})
            print(f"{squad_name:8s} {name:28s} caught {rate:4.0%}  mean turns {turns if turns is None else round(turns, 1)}"
                  f"  mean gap {gap:.2f}")
    with open(os.path.join(_setup.RESULTS, "pursuit_walls.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), )
    labels = [name.replace(" (", "\n(").replace(", ", ",\n") for name, _ in policies]
    colors = [_setup.COLORS[5], _setup.COLORS[1], _setup.COLORS[5], _setup.COLORS[0]]
    panels = [("random", "caught", 100, "{:.0f}%", "Random squad: caught within 60 turns", "Caught (%)"),
              ("evasive", "mean_gap", 1, "{:.1f}", "Evasive squad: mean path distance (lower is better)",
               "Cells")]
    for ax, (squad_name, field, scale, fmt, title, ylabel) in zip(axes, panels):
        vals = [scale * r[field] for r in rows if r["squad"] == squad_name]
        ax.bar(labels, vals, color=colors)
        for i, v in enumerate(vals):
            ax.text(i, v, fmt.format(v), ha="center", va="bottom", fontsize=9)
        ax.tick_params(axis="x", labelsize=8)
        _setup.style(ax, title, "", ylabel)
    _setup.save(fig, "pursuit_walls.png")


if __name__ == "__main__":
    main()
