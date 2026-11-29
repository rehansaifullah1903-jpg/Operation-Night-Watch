"""Member 1 (Muhammad Rehan): GA convergence experiment.

Run from the repo root:  python experiments/member1_ga/ga_convergence.py
Writes experiments/results/m1_ga_convergence.csv and .png (see shared/contracts.md).

TODO (Member 1):
  1. Make RopeOptimizer record best and average fitness per generation
     (for example, return a history list alongside the best layout).
  2. Run it for each setting in SETTINGS and save one CSV row per generation.
  3. Plot best and average fitness against generation, one line per setting.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _setup  # noqa: E402  (sets up paths and headless pygame)

import pygame  # noqa: E402
from rope_optimizer import RopeOptimizer  # noqa: E402

WORLD_SIZE = (3200, 2400)
START_AREA = pygame.Rect(1400, 2350, 200, 50)  # same as main.py
END_AREA = pygame.Rect(1500, 0, 100, 50)
SETTINGS = [{"mutation_rate": 0.1}, {"mutation_rate": 0.3}]


def main():
    pygame.init()
    optimizer = RopeOptimizer(WORLD_SIZE, 40, START_AREA, END_AREA)
    sample = optimizer.init_population()[0]
    print("Fitness of one random layout:", optimizer.fitness(sample))
    print("TODO: record fitness per generation and write", os.path.join(_setup.RESULTS, "m1_ga_convergence.csv"))


if __name__ == "__main__":
    main()
