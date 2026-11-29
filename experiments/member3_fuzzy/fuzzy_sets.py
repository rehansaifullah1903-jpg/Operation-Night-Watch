"""Member 3 (Abdullah Ijaz): plot the fuzzy membership functions.

Run from the repo root:  python experiments/member3_fuzzy/fuzzy_sets.py
Writes experiments/results/m3_membership_functions.png

TODO (Member 3):
  1. Plot every distance and velocity set from FuzzyAlert (and the new
     visibility and output sets once you add them) with matplotlib.
  2. Add a second figure comparing the old max method with centroid
     defuzzification over a sweep of distances: m3_defuzz_compare.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _setup  # noqa: E402

from alert import FuzzyAlert  # noqa: E402


def main():
    alert = FuzzyAlert()
    for distance in (0, 30, 60, 120, 180):
        print(distance, "px ->", alert.calculate_distance_memberships(distance))
    print("TODO: plot these curves to", os.path.join(_setup.RESULTS, "m3_membership_functions.png"))


if __name__ == "__main__":
    main()
