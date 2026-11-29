"""Member 2 (Abdul Rahman Haider): Q-learning reward curve.

Run from the repo root:  python experiments/member2_qlearning/plot_rewards.py
Reads  experiments/results/m2_episodes.csv  (columns in shared/contracts.md)
Writes experiments/results/m2_rewards.png

TODO (Member 2):
  1. In the turret and drone classes, append one row to m2_episodes.csv at the
     end of each game (episode, agent_type, total_reward, hits, epsilon,
     difficulty, timestamp).
  2. Here, plot total_reward per episode, one line per agent_type, and a
     moving average so the learning trend is visible.
  3. Run it once per tuning setting (for example alpha 0.1 vs 0.3) for the report.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _setup  # noqa: E402

CSV_PATH = os.path.join(_setup.RESULTS, "m2_episodes.csv")


def main():
    if not os.path.exists(CSV_PATH):
        print("No episode log yet at", CSV_PATH)
        print("TODO: log episodes from the game first (see the docstring).")
        return
    with open(CSV_PATH) as f:
        rows = list(csv.DictReader(f))
    print(f"{len(rows)} episodes logged. TODO: plot them to m2_rewards.png")


if __name__ == "__main__":
    main()
