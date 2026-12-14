"""Particle filter vs the exact HMM filter: accuracy against cost.

Replays the same sensor readings (squad walking the safe route on 10 levels) through
the exact grid HMM and through particle filters of different sizes, and compares
tracking error and time per update.
Run:  python experiments/particle_filter_vs_hmm.py
"""
import csv
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _setup  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

import level_design as LD  # noqa: E402
from agents import Commander, Sensor  # noqa: E402
from ai.particle_filter import ParticleFilter  # noqa: E402
from world import END_AREA, START_AREA  # noqa: E402

SIZES = [50, 200, 1000, 5000]


def record(seed):
    """Sensor likelihoods and true cells for one walk along the safe route."""
    rng = random.Random(seed)
    plan = LD.design_level("MEDIUM", START_AREA, END_AREA, seed=seed)
    LD.finish_plan(plan, START_AREA, END_AREA, [], [], [], rng)
    sensors = [Sensor(*LD.sector_center(s), ch) for s, ch in plan.channels.items() if s != plan.start_sector]
    commander = Commander(sensors, [], [LD.cell_of(*START_AREA.center)], random.Random(seed))
    pos, truth = pygame.Vector2(START_AREA.center), []
    for cell in plan.route:
        target = pygame.Vector2(LD.cell_center(cell))
        while pos.distance_to(target) > 3.2 * 15:
            pos += (target - pos).normalize() * 3.2 * 15                  # one sensor tick of walking
            commander.update(0.25, pos, "walk")
            truth.append(LD.cell_of(*pos))
    return commander.likelihoods, truth


def error(estimate, truth):
    return abs(estimate[0] - truth[0]) + abs(estimate[1] - truth[1])


def main(levels=10):
    from ai.hmm import GridHMM
    rows = []
    for seed in range(levels):
        liks, truth = record(seed)
        start = [LD.cell_of(*START_AREA.center)]
        exact = GridHMM(LD.COLS, LD.ROWS, start_cells=start)
        t0, errs = time.perf_counter(), []
        for lik, tc in zip(liks, truth):
            b = exact.update(lik)
            r, c = np.unravel_index(int(b.argmax()), b.shape)
            errs.append(error((int(c), int(r)), tc))
        rows.append({"level": seed, "method": "Exact HMM", "mean_error": np.mean(errs),
                     "ms_per_step": 1000 * (time.perf_counter() - t0) / len(liks)})
        for n in SIZES:
            pf = ParticleFilter(LD.COLS, LD.ROWS, n=n, start_cells=start, seed=seed)
            t0, errs = time.perf_counter(), []
            for lik, tc in zip(liks, truth):
                pf.update(lik)
                errs.append(error(pf.estimate(), tc))
            rows.append({"level": seed, "method": f"PF {n}", "mean_error": np.mean(errs),
                         "ms_per_step": 1000 * (time.perf_counter() - t0) / len(liks)})
    with open(os.path.join(_setup.RESULTS, "particle_filter_vs_hmm.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    methods = ["Exact HMM"] + [f"PF {n}" for n in SIZES]
    err = [np.mean([r["mean_error"] for r in rows if r["method"] == m]) for m in methods]
    ms = [np.mean([r["ms_per_step"] for r in rows if r["method"] == m]) for m in methods]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    a1.bar(methods, err, color=[_setup.COLORS[3]] + [_setup.COLORS[0]] * len(SIZES))
    _setup.style(a1, "Tracking error (mean of 10 levels)", "", "Distance from truth (cells)")
    a2.bar(methods, ms, color=[_setup.COLORS[3]] + [_setup.COLORS[0]] * len(SIZES))
    _setup.style(a2, "Cost per filtering step", "", "Milliseconds")
    _setup.save(fig, "particle_filter_vs_hmm.png")
    for m, e, t in zip(methods, err, ms):
        print(f"{m:10s} mean error {e:5.2f} cells   {t:6.3f} ms/step")


if __name__ == "__main__":
    main()
