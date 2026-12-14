"""Probability, Bayesian reasoning, Hidden Markov Models and the Viterbi algorithm.

HMM:       a small, general HMM with explicit matrices (used for the textbook
           umbrella example and the tests).
GridHMM:   the enemy commander's tracker. The hidden state is which grid cell
           the squad is in; the observations are which motion sensors fired.

Filtering (the forward algorithm) is Bayes' rule applied once per time step:
    predict:  P(X_t | e_1:t-1) = sum over x_t-1 of P(X_t | x_t-1) P(x_t-1 | e_1:t-1)
    update:   P(X_t | e_1:t)  ∝ P(e_t | X_t) P(X_t | e_1:t-1)
Viterbi replaces the sum with a max and keeps back-pointers, giving the single
most likely sequence of hidden states.
"""
import numpy as np


class HMM:
    def __init__(self, states, prior, transition, emission):
        """transition[i][j] = P(X_t = j | X_t-1 = i); emission[i][o] = P(e = o | X = i)."""
        self.states = list(states)
        self.prior = np.asarray(prior, float)
        self.T = np.asarray(transition, float)
        self.E = np.asarray(emission, float)

    def forward(self, observations):
        """Filtered beliefs P(X_t | e_1:t) for every t."""
        belief, beliefs = self.prior, []
        for o in observations:
            predicted = belief @ self.T
            belief = predicted * self.E[:, o]
            belief = belief / belief.sum()
            beliefs.append(belief)
        return beliefs

    def viterbi(self, observations):
        """Most likely state sequence and its probability."""
        delta = np.log(self.prior @ self.T) + np.log(self.E[:, observations[0]])
        back = []
        logT = np.log(self.T)
        for o in observations[1:]:
            scores = delta[:, None] + logT                  # from i (rows) to j (cols)
            back.append(scores.argmax(axis=0))
            delta = scores.max(axis=0) + np.log(self.E[:, o])
        state = int(delta.argmax())
        path = [state]
        for bp in reversed(back):
            state = int(bp[state])
            path.append(state)
        path.reverse()
        return [self.states[s] for s in path], float(np.exp(delta.max()))


class GridHMM:
    """HMM over a cols x rows grid. The squad stays put with probability `stay`
    or moves to one of its neighbouring cells, equally likely."""

    # neighbour offsets (dc, dr) and how to shift a (rows, cols) array for each
    _DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def __init__(self, cols, rows, stay=0.35, start_cells=None):
        self.cols, self.rows = cols, rows
        self.stay = stay
        self.degree = np.zeros((rows, cols))
        for dc, dr in self._DIRS:
            self.degree += self._shift(np.ones((rows, cols)), dc, dr, fill=0.0)
        prior = np.zeros((rows, cols))
        if start_cells:
            for c, r in start_cells:
                prior[r, c] = 1.0
        else:
            prior[:] = 1.0
        self.belief = prior / prior.sum()

    @staticmethod
    def _shift(a, dc, dr, fill):
        """out[r, c] = a[r - dr, c - dc]: mass flows from a cell to its neighbour (dc, dr)."""
        out = np.full_like(a, fill)
        rows, cols = a.shape
        r0, r1 = max(dr, 0), rows + min(dr, 0)
        c0, c1 = max(dc, 0), cols + min(dc, 0)
        out[r0:r1, c0:c1] = a[r0 - dr:r1 - dr, c0 - dc:c1 - dc]
        return out

    def predict(self, belief):
        moving = belief * (1 - self.stay) / self.degree
        out = belief * self.stay
        for dc, dr in self._DIRS:
            out = out + self._shift(moving, dc, dr, fill=0.0)
        return out

    def update(self, likelihood):
        """One filtering step (predict, then Bayes update). Returns the new belief."""
        posterior = self.predict(self.belief) * likelihood
        total = posterior.sum()
        if total <= 0:                      # every cell ruled out: fall back to the prediction
            posterior = self.predict(self.belief)
            total = posterior.sum()
        self.belief = posterior / total
        return self.belief

    def viterbi(self, likelihoods, start_belief):
        """Most likely cell sequence for a list of (rows, cols) likelihood arrays."""
        with np.errstate(divide="ignore"):
            log_stay = np.log(self.stay)
            log_move = np.log((1 - self.stay) / self.degree)        # per source cell
            delta = np.log(self.predict(start_belief)) + np.log(likelihoods[0])
            backs = []
            for lik in likelihoods[1:]:
                best = delta + log_stay                             # option 0: stayed
                arg = np.zeros(delta.shape, dtype=np.int8)
                for k, (dc, dr) in enumerate(self._DIRS, start=1):
                    cand = self._shift(delta + log_move, dc, dr, fill=-np.inf)
                    better = cand > best
                    best = np.where(better, cand, best)
                    arg = np.where(better, k, arg)
                backs.append(arg)
                delta = best + np.log(lik)
        r, c = np.unravel_index(int(np.argmax(delta)), delta.shape)
        path = [(int(c), int(r))]
        for arg in reversed(backs):
            k = int(arg[r, c])
            if k:
                dc, dr = self._DIRS[k - 1]
                c, r = c - dc, r - dr               # step back to where the squad came from
            path.append((int(c), int(r)))
        path.reverse()
        return path
