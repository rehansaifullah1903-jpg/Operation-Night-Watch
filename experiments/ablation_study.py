"""Ablation study: how much does each AI component make the enemy stronger?

The same 150 Medium levels are played by the sneaking bot (experiments/bot.py)
against the full enemy and against versions with one component removed or replaced.
A component helps if removing it raises the bot's win rate. 95% Wilson intervals.
Run:  python experiments/ablation_study.py
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _setup  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import bot  # noqa: E402

VARIANTS = [
    ("Full enemy", {}),
    ("No HMM tracker\n(chase raw alarms)", {"tracker": False}),
    ("Direct chase\n(no minimax)", {"chase": "direct"}),
    ("Uniform strategy\n(not Nash)", {"strategy": "uniform"}),
    ("Fixed strategy\n(always Centre)", {"strategy": 1}),
    ("Selfish drones\n(PD equilibrium)", {"share_alarms": False}),
    ("Rule-based baseline\n(all AI off)", {"tracker": False, "chase": "direct",
                                            "strategy": "uniform", "share_alarms": False}),
]


def main(levels=150, style="sneak"):
    rows = []
    for name, variant in VARIANTS:
        for seed in range(levels):
            r = bot.run(seed, style, **variant)
            rows.append({"variant": name.replace("\n", " "), "seed": seed, **r})
    with open(os.path.join(_setup.RESULTS, "ablation_study.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    names = [n for n, _ in VARIANTS]
    rates, lows, highs, caught = [], [], [], []
    for name in names:
        res = [r for r in rows if r["variant"] == name.replace("\n", " ")]
        wins = sum(r["won"] for r in res)
        lo, hi = _setup.wilson(wins, len(res))
        rates.append(100 * wins / len(res))
        lows.append(100 * lo)
        highs.append(100 * hi)
        caught.append(100 * sum(r["cause"].startswith("Caught by a patrol drone") for r in res) / len(res))
        print(f"{name.replace(chr(10), ' '):38s} bot wins {wins:3d}/{len(res)} = {wins / len(res):5.1%} "
              f"(95% CI {lo:.0%}-{hi:.0%})   caught by drones {caught[-1]:5.1f}%")

    fig, ax = plt.subplots(figsize=(11, 4.6))
    colors = [_setup.COLORS[0]] + [_setup.COLORS[5]] * (len(names) - 2) + [_setup.COLORS[1]]
    ax.bar(range(len(names)), rates, color=colors,
           yerr=[[r - l for r, l in zip(rates, lows)], [h - r for r, h in zip(rates, highs)]], capsize=6)
    ax.axhline(rates[0], color=_setup.COLORS[0], linestyle="--", linewidth=1)
    ax.set_xticks(range(len(names)), names, fontsize=9)
    for i, v in enumerate(rates):
        ax.text(i, highs[i] + 1, f"{v:.0f}%", ha="center", fontsize=9)
    _setup.style(ax, f"Ablation: bot win rate against each enemy variant ({levels} Medium levels, 95% CI)\n"
                     "higher than the dashed line = removing that component made the enemy weaker",
                 "", "Bot missions won (%)")
    _setup.save(fig, "ablation_study.png")


if __name__ == "__main__":
    main()
