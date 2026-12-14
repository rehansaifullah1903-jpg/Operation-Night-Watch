"""Game Theory: why the commander plays a mixed strategy.

For 20 levels: build the corridor payoff matrix, solve the Nash equilibrium with
our Simplex, then compare how often a squad playing its best reply is detected
when the commander plays (a) each pure strategy, (b) the Nash mixed strategy.
Run:  python experiments/game_theory_corridors.py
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
from ai import game_theory  # noqa: E402


class Rect:
    def __init__(self, x, y, w, h):
        self.center = (x + w / 2, y + h / 2)


START, END = Rect(1400, 2350, 200, 50), Rect(1500, 0, 100, 50)


def guaranteed(payoff, row_strategy):
    """Detection chance when the squad knows the commander's strategy and best-replies."""
    cols = len(payoff[0])
    return min(sum(row_strategy[i] * payoff[i][j] for i in range(len(payoff))) for j in range(cols))


def main(levels=20):
    rows = []
    for seed in range(levels):
        plan = LD.design_level("MEDIUM", START, END, seed=seed)
        turrets = [(*LD.sector_center(s), 5, 32) for s, v in plan.sectors.items() if v == "turret"]
        mines = [(*LD.sector_center(s), 65) for s, v in plan.sectors.items() if v == "mines"]
        lights = [LD.sector_center(s) for s, v in plan.sectors.items() if v == "searchlight"]
        LD.finish_plan(plan, START, END, turrets, mines, lights, random.Random(seed))
        payoff, eq = plan.payoff, plan.equilibrium
        row = {"level": seed, "nash_value": round(eq.value, 4),
               "saddle_point": game_theory.pure_saddle_point(payoff) is not None,
               "nash": " ".join(f"{p:.2f}" for p in eq.row_strategy)}
        for i, action in enumerate(LD.COMMANDER_ACTIONS):
            pure = [1.0 if k == i else 0.0 for k in range(len(payoff))]
            row[action] = round(guaranteed(payoff, pure), 4)
        row["Nash mix"] = round(guaranteed(payoff, eq.row_strategy), 4)
        rows.append(row)
    with open(os.path.join(_setup.RESULTS, "game_theory_corridors.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    labels = LD.COMMANDER_ACTIONS + ["Nash mix"]
    means = [100 * sum(r[l] for r in rows) / levels for l in labels]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.3, 1]})
    colors = [_setup.COLORS[5]] * 4 + [_setup.COLORS[0]]
    a1.bar([l.replace("Reinforce ", "Reinforce\n") for l in labels], means, color=colors)
    for i, v in enumerate(means):
        a1.text(i, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=9)
    _setup.style(a1, "Detection the commander can guarantee\n(squad knows the strategy and best-replies)", "",
                 "P(detection) %")
    example = rows[0]
    probs = [float(p) for p in example["nash"].split()]
    a2.bar([l.replace("Reinforce ", "") for l in LD.COMMANDER_ACTIONS], probs, color=_setup.COLORS[0])
    _setup.style(a2, "Nash mixed strategy, level 0", "", "Probability")
    _setup.save(fig, "game_theory_corridors.png")
    print("mean guaranteed detection:", {l: f"{m:.1f}%" for l, m in zip(labels, means)})
    print("levels with a pure saddle point:", sum(r["saddle_point"] for r in rows), "of", levels)


if __name__ == "__main__":
    main()
