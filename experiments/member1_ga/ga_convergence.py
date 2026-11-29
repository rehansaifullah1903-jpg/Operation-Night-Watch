"""Member 1 (Muhammad Rehan): GA convergence experiment.

Run from the repo root:  python experiments/member1_ga/ga_convergence.py
Writes experiments/results/m1_ga_convergence.csv and m1_ga_convergence.png.

For each mutation rate it runs the base-layout GA on the Medium settings with
several seeds and records best and average fitness per generation. Early
stopping is switched off here so every run has the same length to average.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _setup  # noqa: E402  (sets up paths and headless pygame)

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pygame  # noqa: E402

from rope_optimizer import RopeOptimizer  # noqa: E402

WORLD_SIZE = (3200, 2400)
START_AREA = pygame.Rect(1400, 2350, 200, 50)  # same as main.py
END_AREA = pygame.Rect(1500, 0, 100, 50)
NUM_ROPES, NUM_MINEFIELDS = 50, 8               # Medium
GENERATIONS = 120
SEEDS = [1, 2, 3, 4, 5]
SETTINGS = [{"mutation_rate": 0.1}, {"mutation_rate": 0.3}]


def run(setting, seed):
    optimizer = RopeOptimizer(WORLD_SIZE, NUM_ROPES, START_AREA, END_AREA, num_minefields=NUM_MINEFIELDS,
                              max_generations=GENERATIONS, patience=GENERATIONS, seed=seed, **setting)
    optimizer.evolve()
    return optimizer


def main():
    pygame.init()
    rows, summary = [], []
    for setting in SETTINGS:
        rate = setting["mutation_rate"]
        for seed in SEEDS:
            opt = run(setting, seed)
            for gen, best, avg, valid in opt.history:
                rows.append({"mutation_rate": rate, "seed": seed, "generation": gen,
                             "best_fitness": round(best, 2), "avg_fitness": round(avg, 2),
                             "valid_share": round(valid, 3)})
            d = opt.best_details
            summary.append((rate, seed, opt.history[0][1], opt.best_score, d["coverage"], d["path_len"], opt.elapsed))
            print(f"mutation {rate}  seed {seed}: best {opt.history[0][1]:.1f} -> {opt.best_score:.1f}  "
                  f"coverage {d['coverage']:.0%}  safe route {d['path_len']} cells  {opt.elapsed:.2f}s")

    csv_path = os.path.join(_setup.RESULTS, "m1_ga_convergence.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    colors = {0.1: "#2a6fdb", 0.3: "#e07b39"}
    gens = range(1, GENERATIONS + 1)

    def mean(rate, field, g):
        vals = [r[field] for r in rows if r["mutation_rate"] == rate and r["generation"] == g]
        return sum(vals) / len(vals)

    for setting in SETTINGS:
        rate = setting["mutation_rate"]
        ax1.plot(gens, [mean(rate, "best_fitness", g) for g in gens], color=colors[rate], linewidth=2,
                 label=f"mutation {rate}")
        ax2.plot(gens, [100 * mean(rate, "valid_share", g) for g in gens], color=colors[rate], linewidth=2,
                 label=f"mutation {rate}")
    ax1.set_title("Best layout per generation")
    ax1.set_xlabel("Generation")
    ax1.set_ylabel("Fitness (higher = harder valid level)")
    ax2.set_title("Population that meets every constraint")
    ax2.set_xlabel("Generation")
    ax2.set_ylabel("Valid layouts (%)")
    ax2.set_ylim(0, 100)
    for ax in (ax1, ax2):
        ax.grid(alpha=0.3)
        ax.legend(frameon=False, fontsize=9)
    fig.suptitle(f"Base-layout GA, Medium settings, mean of {len(SEEDS)} seeds")
    fig.tight_layout()
    png_path = os.path.join(_setup.RESULTS, "m1_ga_convergence.png")
    fig.savefig(png_path, dpi=150)
    print("Saved", csv_path, "and", png_path)


if __name__ == "__main__":
    main()
