"""Problem Solving by Search: BFS vs UCS vs Greedy vs A* on real Night Watch levels.

For 30 generated levels, search from the insertion point to the helipad on the
danger-weighted grid and record nodes expanded and path cost.
Run:  python experiments/search_comparison.py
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

import level_design as LD  # noqa: E402
from ai import search  # noqa: E402


class Rect:  # stand-in for pygame.Rect: only .center is used
    def __init__(self, x, y, w, h):
        self.center = (x + w / 2, y + h / 2)


START, END = Rect(1400, 2350, 200, 50), Rect(1500, 0, 100, 50)


def main(levels=30):
    rows = []
    for seed in range(levels):
        rng = random.Random(seed)
        plan = LD.design_level("MEDIUM", START, END, seed=seed)
        turrets = [(*LD.sector_center(s), 5, 32) for s, v in plan.sectors.items() if v == "turret"]
        mines = [(*LD.sector_center(s), 65) for s, v in plan.sectors.items() if v == "mines"]
        lights = [LD.sector_center(s) for s, v in plan.sectors.items() if v == "searchlight"]
        posts = [LD.sector_center(s) for s, v in plan.sectors.items() if v == "drone_post"]
        danger = LD.danger_map(plan.sectors, turrets, mines, lights, posts)
        problem = search.GridProblem(LD.COLS, LD.ROWS, LD.cell_of(*START.center), LD.cell_of(*END.center),
                                     extra_cost=danger)
        for name, algorithm in search.ALGORITHMS.items():
            r = algorithm(problem)
            rows.append({"level": seed, "algorithm": name, "expanded": r.expanded, "generated": r.generated,
                         "steps": len(r.path), "cost": round(r.cost, 2)})

    with open(os.path.join(_setup.RESULTS, "search_comparison.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    names = list(search.ALGORITHMS)
    mean = lambda field, n: sum(r[field] for r in rows if r["algorithm"] == n) / levels
    optimal = {r["level"]: r["cost"] for r in rows if r["algorithm"] == "UCS"}
    excess = {n: 100 * sum(r["cost"] / optimal[r["level"]] - 1 for r in rows if r["algorithm"] == n) / levels
              for n in names}

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4))
    a1.bar(names, [mean("expanded", n) for n in names], color=_setup.COLORS[:4])
    _setup.style(a1, "Work done: nodes expanded (mean of 30 levels)", "", "Nodes expanded")
    a2.bar(names, [excess[n] for n in names], color=_setup.COLORS[:4])
    _setup.style(a2, "Path quality: extra danger cost vs optimal", "", "% above the optimal (UCS) cost")
    for ax, values in ((a1, [mean("expanded", n) for n in names]), (a2, [excess[n] for n in names])):
        for i, v in enumerate(values):
            ax.text(i, v, f"{v:.0f}", ha="center", va="bottom", fontsize=9)
    _setup.save(fig, "search_comparison.png")
    for n in names:
        print(f"{n:7s} expanded {mean('expanded', n):7.1f}   cost +{excess[n]:5.1f}% vs optimal")


if __name__ == "__main__":
    main()
