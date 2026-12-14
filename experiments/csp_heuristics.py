"""CSPs: how much MRV, LCV, forward checking and AC-3 help the level placement.

Solves the same sector-placement CSP (HARD settings, the tightest) for 20 seeds
with five solver configurations and records assignments and backtracks.
Runs that hit the 20,000-assignment limit count as failures.
Run:  python experiments/csp_heuristics.py
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _setup  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import level_design as LD  # noqa: E402

CONFIGS = [
    ("Plain backtracking", dict(mrv=False, lcv=False, inference=None)),
    ("+ MRV", dict(mrv=True, lcv=False, inference=None)),
    ("+ MRV + LCV", dict(mrv=True, lcv=True, inference=None)),
    ("+ forward checking", dict(mrv=True, lcv=True, inference="fc")),
    ("+ AC-3 (MAC)", dict(mrv=True, lcv=True, inference="mac")),
]
LIMIT = 20000


SUDOKU = {   # widely used public test puzzles
    "Sudoku (easy)": "003020600900305001001806400008102900700000008006708200002609500800203009005010300",
    "Sudoku (hard)": "400000805030000000000700000020000060000080400000010000000603070500200000104000000",
}

PROBLEMS = {
    "Game level (Hard)": None,                                                     # the LP's real budget
    "Stress test (16 heavy)": {"turret": 10, "mines": 6, "searchlight": 8, "drone_post": 5},
}


def main(seeds=20):
    start, end = (3, 5), (3, 0)
    _, hard = LD.plan_budget("HARD", LD.SECTOR_COLS * LD.SECTOR_ROWS - 2)
    rows = []
    for problem, counts in PROBLEMS.items():
        counts = counts or hard
        for name, options in CONFIGS:
            for seed in range(seeds):
                solution, stats = LD.plan_sectors(counts, start, end, seed, max_assignments=LIMIT, **options)
                rows.append({"problem": problem, "config": name, "seed": seed, "solved": solution is not None,
                             "assignments": stats.assignments, "backtracks": stats.backtracks,
                             "checks": stats.checks, "ms": round(stats.seconds * 1000, 2)})
        # the same solver configurations on Sudoku, where every cell constrains 20 others
    from ai import csp as csp_mod
    for problem, grid in SUDOKU.items():
        for name, options in CONFIGS:
            solution, stats = csp_mod.backtracking_search(csp_mod.sudoku_csp(grid), seed=0,
                                                          max_assignments=LIMIT, **options)
            rows.append({"problem": problem, "config": name, "seed": 0, "solved": solution is not None,
                         "assignments": stats.assignments, "backtracks": stats.backtracks,
                         "checks": stats.checks, "ms": round(stats.seconds * 1000, 2)})
    with open(os.path.join(_setup.RESULTS, "csp_heuristics.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    names = [n for n, _ in CONFIGS]

    def pick(problem, n):
        return [r for r in rows if r["problem"] == problem and r["config"] == n]

    def med(problem, field, n):
        vals = sorted(r[field] for r in pick(problem, n))
        return vals[len(vals) // 2]

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    y = range(len(names))
    for k, problem in enumerate(SUDOKU):
        bt = [max(1, pick(problem, n)[0]["backtracks"]) for n in names]
        solved = [pick(problem, n)[0]["solved"] for n in names]
        axes[2].barh([v + (0.2 if k else -0.2) for v in y][::-1], bt[::-1], 0.4,
                     color=_setup.COLORS[2 + k], label=problem)
        for n, b, ok in zip(names, bt, solved):
            print(f"{problem:24s} {n:22s} {'solved' if ok else 'HIT LIMIT'}  backtracks {b:7d}")
    axes[2].set_yticks(list(y), names[::-1])
    axes[2].set_xscale("log")
    axes[2].legend(frameon=False, fontsize=9)
    _setup.style(axes[2], "Sudoku: backtracks (log scale)", "Backtracks", "")
    for k, problem in enumerate(PROBLEMS):
        solved = [100 * sum(r["solved"] for r in pick(problem, n)) / seeds for n in names]
        mean_bt = [max(1, sum(r["backtracks"] for r in pick(problem, n)) / seeds) for n in names]
        axes[0].barh([v + (0.2 if k else -0.2) for v in y][::-1], mean_bt[::-1], 0.4,
                     color=_setup.COLORS[k], label=problem)
        axes[1].barh([v + (0.2 if k else -0.2) for v in y][::-1], solved[::-1], 0.4,
                     color=_setup.COLORS[k], label=problem)
        for n, s_, b in zip(names, solved, mean_bt):
            print(f"{problem:24s} {n:22s} solved {s_:5.1f}%  mean backtracks {b:9.1f}  "
                  f"median assignments {med(problem, 'assignments', n):6d}")
    for ax in axes[:2]:
        ax.set_yticks(list(y), names[::-1])
        ax.legend(frameon=False, fontsize=9)
    axes[0].set_xscale("log")
    _setup.style(axes[0], "Level placement: backtracks (mean of 20, log)", "Backtracks", "")
    axes[1].set_xlim(0, 110)
    _setup.style(axes[1], f"Level placement: solved within {LIMIT:,} tries", "% of seeds", "")
    _setup.save(fig, "csp_heuristics.png")


if __name__ == "__main__":
    main()
