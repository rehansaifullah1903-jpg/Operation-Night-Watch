"""Probability, HMMs and Viterbi: how well the commander tracks the squad.

Simulates the squad walking the safest route on 10 levels at three noise levels
(standing still between moves, walking, running) and measures, every sensor
tick, how far the filtered belief's best guess is from the truth. At the end,
Viterbi reconstructs the whole route; we compare it with the filter.
Run:  python experiments/hmm_tracking.py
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
import numpy as np  # noqa: E402
import pygame  # noqa: E402

import level_design as LD  # noqa: E402
from agents import Commander, Sensor  # noqa: E402

pygame.init()


class Rect:
    def __init__(self, x, y, w, h):
        self.center = (x + w / 2, y + h / 2)


START, END = Rect(1400, 2350, 200, 50), Rect(1500, 0, 100, 50)
SPEEDS = {"still": 0.6, "walk": 3.2, "run": 6.0}     # pixels per frame; 15 frames per sensor tick


def run(seed, noise):
    rng = random.Random(seed)
    plan = LD.design_level("MEDIUM", START, END, seed=seed)
    LD.finish_plan(plan, START, END, [], [], [], rng)
    sensors = []
    for sector, channel in plan.channels.items():
        if sector != plan.start_sector:
            cx, cy = LD.sector_center(sector)
            sensors.append(Sensor(cx + rng.uniform(-150, 150), cy + rng.uniform(-150, 150), channel))
    commander = Commander(sensors, [], [LD.cell_of(*START.center)], random.Random(seed))
    waypoints = [pygame.Vector2(LD.cell_center(c)) for c in plan.route]
    pos, i, errors = pygame.Vector2(START.center), 0, []
    while i < len(waypoints):
        for _ in range(15):                                   # one sensor tick = 15 frames
            if i >= len(waypoints):
                break
            d = waypoints[i] - pos
            step = SPEEDS[noise]
            if d.length() <= step:
                pos, i = pygame.Vector2(waypoints[i]), i + 1
            else:
                pos += d.normalize() * step
        commander.update(0.25, pos, noise)
        r, c = np.unravel_index(int(commander.belief.argmax()), commander.belief.shape)
        tc, tr = LD.cell_of(*pos)
        errors.append(abs(int(c) - tc) + abs(int(r) - tr))
    path, viterbi_acc = commander.reconstruct()
    filter_acc = sum(e <= 1 for e in errors) / len(errors)
    return errors, filter_acc, viterbi_acc


def main(levels=10):
    rows, curves = [], {}
    for noise in SPEEDS:
        curves[noise] = []
        for seed in range(levels):
            errors, f_acc, v_acc = run(seed, noise)
            curves[noise].append(errors)
            rows.append({"noise": noise, "level": seed, "ticks": len(errors),
                         "mean_error_cells": round(sum(errors) / len(errors), 2),
                         "filter_within_1": round(f_acc, 3), "viterbi_within_1": round(v_acc, 3)})
    with open(os.path.join(_setup.RESULTS, "hmm_tracking.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    for k, noise in enumerate(SPEEDS):
        # resample every run to 50 points of progress so different lengths can be averaged
        resampled = [np.interp(np.linspace(0, 1, 50), np.linspace(0, 1, len(e)), e) for e in curves[noise]]
        a1.plot(np.linspace(0, 100, 50), np.mean(resampled, axis=0), color=_setup.COLORS[k], label=noise)
    a1.legend(frameon=False, title="Squad movement")
    _setup.style(a1, "Filtering error along the route (mean of 10 levels)", "Route progress (%)",
                 "Distance from truth (cells)")
    names = list(SPEEDS)
    f_means = [100 * np.mean([r["filter_within_1"] for r in rows if r["noise"] == n]) for n in names]
    v_means = [100 * np.mean([r["viterbi_within_1"] for r in rows if r["noise"] == n]) for n in names]
    x = np.arange(len(names))
    a2.bar(x - 0.2, f_means, 0.4, label="Filtering (online)", color=_setup.COLORS[0])
    a2.bar(x + 0.2, v_means, 0.4, label="Viterbi (after the mission)", color=_setup.COLORS[3])
    a2.set_xticks(x, names)
    a2.legend(frameon=False)
    _setup.style(a2, "Ticks located within 1 cell", "Squad movement", "%")
    _setup.save(fig, "hmm_tracking.png")
    for n, f_, v in zip(names, f_means, v_means):
        print(f"{n:5s}: filter within 1 cell {f_:5.1f}%   Viterbi within 1 cell {v:5.1f}%")


if __name__ == "__main__":
    main()
