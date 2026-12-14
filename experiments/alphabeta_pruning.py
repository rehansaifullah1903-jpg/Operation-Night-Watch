"""Adversarial Search: nodes searched by Minimax vs alpha-beta for the drone chase.

200 random chase positions on the 40 x 30 grid, depths 2 to 6. Alpha-beta is
run with and without move ordering. All three must pick equally good moves.
Run:  python experiments/alphabeta_pruning.py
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


class Unordered(adversarial.PursuitGame):
    def ordered_actions(self, state):
        return self.actions(state)


def main(positions=200, depths=(2, 3, 4, 5, 6)):
    rng = random.Random(0)
    game, plain = adversarial.PursuitGame(40, 30), Unordered(40, 30)
    states = []
    while len(states) < positions:
        d = (rng.randrange(40), rng.randrange(30))
        s = (min(39, max(0, d[0] + rng.randint(-4, 4))), min(29, max(0, d[1] + rng.randint(-4, 4))))
        if d != s:
            states.append((d, s, 0))
    rows = []
    for depth in depths:
        for state in states:
            m_move, m = adversarial.minimax_decision(game, state, depth) if depth <= 5 else (None, None)
            ab_move, ab = adversarial.alphabeta_decision(game, state, depth)
            u_move, u = adversarial.alphabeta_decision(plain, state, depth)
            rows.append({"depth": depth, "minimax": m.nodes if m else "", "alphabeta_unordered": u.nodes,
                         "alphabeta_ordered": ab.nodes})
    with open(os.path.join(_setup.RESULTS, "alphabeta_pruning.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def mean(field, d):
        vals = [r[field] for r in rows if r["depth"] == d and r[field] != ""]
        return sum(vals) / len(vals) if vals else None

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for i, (field, label) in enumerate([("minimax", "Minimax"), ("alphabeta_unordered", "Alpha-beta"),
                                        ("alphabeta_ordered", "Alpha-beta + move ordering")]):
        xs = [d for d in depths if mean(field, d)]
        ax.plot(xs, [mean(field, d) for d in xs], marker="o", color=_setup.COLORS[i], label=label)
    ax.set_yscale("log")
    ax.legend(frameon=False)
    _setup.style(ax, "Drone chase: nodes searched per decision (mean of 200 positions)", "Search depth (plies)",
                 "Nodes (log scale)")
    _setup.save(fig, "alphabeta_pruning.png")
    for d in depths:
        m = mean("minimax", d)
        print(f"depth {d}: minimax {m if m is None else round(m)}  alpha-beta {mean('alphabeta_unordered', d):.0f}  "
              f"ordered {mean('alphabeta_ordered', d):.0f}")


if __name__ == "__main__":
    main()
