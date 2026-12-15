# Intelligent Agents, Probability, HMMs and Viterbi

**Author:** Abdullah Ijaz

## 1. The problem in the game

The squad is hidden, moving through a dynamic base, while the commander receives
only noisy motion-sensor firings.  This is a partially observable, stochastic
environment, so a belief distribution is more useful than a single guessed
position.  The commander uses that belief to decide whether dispatching a drone
has positive expected utility.

| Agent | Type | PEAS (performance, environment, actuators, sensors) |
|---|---|---|
| ReflexTurret | Simple reflex | **P:** stop/catch the squad; **E:** nearby squad and beam geometry; **A:** rotate and set beam length; **S:** current distance only. Fixed condition-action rules mean no memory. |
| PatrolDrone | Goal-based | **P:** reach patrol, investigate, or squad goal; **E:** grid/base and moving squad; **A:** choose A* route and chase move; **S:** camera range and commander orders. |
| Commander | Utility-based | **P:** maximise capture utility while limiting dispatch/travel cost; **E:** noisy sensors, drones, base; **A:** dispatch an idle drone or wait; **S:** sensor firing vector and its HMM belief. |

The commander is utility-based because it compares investigating with doing
nothing, rather than reacting to every alarm.

## 2. The algorithm

The hidden state is one of 1,200 grid cells.  `GridHMM.predict` keeps 0.35 of
each cell's probability in place and shifts the remaining mass to its valid
neighbours.  The forward update is Bayes' rule:

`posterior[cell] ∝ predicted[cell] × P(all sensor observations | cell)`.

For a sensor at distance `d`,

`P(fire) = 0.02 + 0.98 × loudness × exp(-(d/260)^2)`,

where loudness is 0.12 / 0.55 / 0.90 for still / walk / run.  The new extension
also maintains `P(still), P(walk), P(run)`.  It scores each class with the
Bernoulli likelihood of the fired/not-fired vector, normalises with Bayes, and
uses the posterior-mean loudness for the next position emission model.

The umbrella textbook check gives 0.818 after the first observation and 0.883
after the second.  Viterbi uses the same transitions and emissions but replaces
the forward sum with a maximum.  At each time it stores the best predecessor in
a back-pointer array; starting at the best final cell and following those
pointers backwards reconstructs the complete route.  Filtering is online,
whereas Viterbi is a whole-sequence explanation.

## 3. Implementation

`src/agents.py` contains `ReflexTurret`, `Sensor`, and `Commander`.
`src/ai/hmm.py` contains the general `HMM` plus the vectorised `GridHMM` and
Viterbi backtracking.  `src/ai/particle_filter.py` is the approximate tracker
used in the comparison experiment.  The textbook umbrella case and grid
reconstruction are tested in `tests/test_ai_algorithms.py`; the game contract
tests cover commander reconstruction.

## 4. Results
![hmm_tracking](../../experiments/results/hmm_tracking.png)
![particle_filter_vs_hmm](../../experiments/results/particle_filter_vs_hmm.png)

The tracking graph shows that Viterbi benefits from later observations: it
locates walking/running movement within one cell about 54%/60% of the time,
versus 9%/5% for the live filter.  The particle-filter graph shows why the exact
grid filter is preferable here: it averages 4.3 cells of error in 0.011 ms per
step, while 1,000 particles approach 4.9 cells at 0.053 ms.  An exact filter is
both faster and more accurate for this finite state space.

## 5. Limitations and what we would do next

Sensor coverage is sparse, so blind spots limit accuracy more than tuning the
stay probability.  Loudness learning also depends on enough firings; when no
sensor fires, its posterior should remain close to its prior.  A useful next
step would be a direction-aware hidden state (cell plus heading), so the motion
model prefers continuing straight rather than choosing each neighbour equally.
