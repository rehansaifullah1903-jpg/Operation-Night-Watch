"""Linear Programming: the commander's defence budget, solved with our Simplex.

Shows the optimal mix per difficulty and the shadow price of each constraint
(how much more threat one more unit of that resource would buy).
Run:  python experiments/lp_budget.py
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

CONSTRAINTS = ["Budget"] + [f"Stock: {k}" for k in LD.THREAT] + ["Heavy cap", "Total cap"]


def main():
    free = LD.SECTOR_COLS * LD.SECTOR_ROWS - 2
    rows, kinds = [], list(LD.THREAT)
    results = {}
    for difficulty in ("EASY", "MEDIUM", "HARD"):
        result, counts = LD.plan_budget(difficulty, free)
        results[difficulty] = (result, counts)
        row = {"difficulty": difficulty, "threat": round(result.objective, 2), "pivots": result.iterations}
        row.update({f"lp_{k}": round(result.x[i], 3) for i, k in enumerate(kinds)})
        row.update({f"placed_{k}": counts[k] for k in kinds})
        row.update({f"shadow_{c}": round(d, 3) for c, d in zip(CONSTRAINTS, result.duals)})
        rows.append(row)
    with open(os.path.join(_setup.RESULTS, "lp_budget.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    x = range(3)
    bottom = [0, 0, 0]
    for i, k in enumerate(kinds):
        vals = [results[d][1][k] for d in ("EASY", "MEDIUM", "HARD")]
        a1.bar(x, vals, bottom=bottom, label=k.replace("_", " "), color=_setup.COLORS[i])
        bottom = [b + v for b, v in zip(bottom, vals)]
    a1.set_xticks(list(x), ["Easy", "Medium", "Hard"])
    a1.legend(frameon=False, fontsize=9)
    _setup.style(a1, "Optimal defence mix (Simplex, then rounded down)", "", "Sectors")
    medium = results["MEDIUM"][0]
    a2.barh(CONSTRAINTS[::-1], medium.duals[::-1], color=_setup.COLORS[1])
    _setup.style(a2, "Shadow prices, Medium (threat per extra unit)", "Dual value", "")
    _setup.save(fig, "lp_budget.png")
    for d, (r, c) in results.items():
        print(f"{d:6s} threat {r.objective:6.1f} in {r.iterations} pivots | LP x = "
              f"{[round(v, 2) for v in r.x]} | placed {c}")


if __name__ == "__main__":
    main()
