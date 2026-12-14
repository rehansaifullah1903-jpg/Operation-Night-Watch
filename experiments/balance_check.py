"""Stealth balance: does sneaking beat walking and running? (issue #20)

The playtesting bot (experiments/bot.py) plays the same 100 Medium levels in each
style. Reports win rate with 95% Wilson confidence intervals and how missions end.
Run:  python experiments/balance_check.py
"""
import csv
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _setup  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import bot  # noqa: E402

STYLES = ["sneak", "walk", "run"]


def main(levels=100):
    rows = []
    for style in STYLES:
        for seed in range(levels):
            r = bot.run(seed, style)
            rows.append({"style": style, "seed": seed, **r})
    with open(os.path.join(_setup.RESULTS, "balance_check.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    rates, errs = [], [[], []]
    for style in STYLES:
        res = [r for r in rows if r["style"] == style]
        wins = sum(r["won"] for r in res)
        lo, hi = _setup.wilson(wins, len(res))
        rate = wins / len(res)
        rates.append(100 * rate)
        errs[0].append(100 * (rate - lo))
        errs[1].append(100 * (hi - rate))
        causes = Counter(r["cause"] for r in res if not r["won"])
        print(f"{style:5s}: won {wins}/{len(res)} = {rate:.0%} (95% CI {lo:.0%}-{hi:.0%})  "
              f"spotted {sum(r['spotted'] for r in res) / len(res):.1f}/mission  losses {dict(causes)}")
    a1.bar(STYLES, rates, yerr=errs, capsize=6, color=_setup.COLORS[:3])
    _setup.style(a1, f"Win rate by play style ({levels} Medium levels, 95% CI)", "", "Missions won (%)")
    causes = sorted({r["cause"] for r in rows if not r["won"]})
    bottom = [0] * len(STYLES)
    for k, cause in enumerate(causes):
        vals = [100 * sum(1 for r in rows if r["style"] == s and r["cause"] == cause) / levels for s in STYLES]
        a2.bar(STYLES, vals, bottom=bottom, label=cause.rstrip("."), color=_setup.COLORS[(k + 1) % 6])
        bottom = [b + v for b, v in zip(bottom, vals)]
    a2.legend(frameon=False, fontsize=8)
    _setup.style(a2, "How missions were lost", "", "% of missions")
    _setup.save(fig, "balance_check.png")


if __name__ == "__main__":
    main()
