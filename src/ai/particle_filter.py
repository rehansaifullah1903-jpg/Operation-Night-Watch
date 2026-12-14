"""Particle filtering: an approximate alternative to the exact grid HMM filter.

Instead of a probability for every cell, keep N sampled hypotheses (particles).
Each step: move every particle with the same motion model as the HMM (stay, or
step to a random neighbour), weight it by the observation likelihood of its cell,
then resample in proportion to the weights (systematic resampling). With enough
particles it approaches the exact filter; with few it is cheaper but noisier.
"""
import numpy as np


class ParticleFilter:
    def __init__(self, cols, rows, n=500, stay=0.35, start_cells=None, seed=0):
        self.cols, self.rows, self.n, self.stay = cols, rows, n, stay
        self.rng = np.random.default_rng(seed)
        if start_cells:
            cells = np.array(start_cells)[self.rng.integers(len(start_cells), size=n)]
            self.c, self.r = cells[:, 0].copy(), cells[:, 1].copy()
        else:
            self.c = self.rng.integers(cols, size=n)
            self.r = self.rng.integers(rows, size=n)

    def predict(self):
        move = self.rng.random(self.n) >= self.stay
        direction = self.rng.integers(4, size=self.n)
        dc = np.where(direction == 0, 1, np.where(direction == 1, -1, 0))
        dr = np.where(direction == 2, 1, np.where(direction == 3, -1, 0))
        nc, nr = self.c + dc * move, self.r + dr * move
        inside = (nc >= 0) & (nc < self.cols) & (nr >= 0) & (nr < self.rows)
        self.c, self.r = np.where(inside, nc, self.c), np.where(inside, nr, self.r)

    def update(self, likelihood):
        """One filtering step with a (rows, cols) likelihood array."""
        self.predict()
        w = likelihood[self.r, self.c].astype(float)
        if w.sum() <= 0:
            return
        w /= w.sum()
        positions = (self.rng.random() + np.arange(self.n)) / self.n          # systematic resampling
        idx = np.minimum(np.searchsorted(np.cumsum(w), positions), self.n - 1)
        self.c, self.r = self.c[idx], self.r[idx]

    def belief(self):
        b = np.zeros((self.rows, self.cols))
        np.add.at(b, (self.r, self.c), 1.0)
        return b / self.n

    def estimate(self):
        b = self.belief()
        r, c = np.unravel_index(int(b.argmax()), b.shape)
        return int(c), int(r)
