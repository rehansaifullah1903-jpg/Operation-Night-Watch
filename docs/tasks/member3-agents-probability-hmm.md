# Member 3 — Abdullah Ijaz: Intelligent Agents, Probability, HMMs and Viterbi

**Branch:** `member3`
**You own:** `src/ai/hmm.py`, `src/ai/particle_filter.py`, `Commander`, `Sensor` and `ReflexTurret` in `src/agents.py`, `src/entities.py`, `src/menu.py`, `src/audio.py`
**Course topics:** Intelligent Agents; Probability and Bayesian Reasoning; Hidden Markov Models; the Viterbi algorithm
**Your experiments:** `hmm_tracking.py`, `particle_filter_vs_hmm.py`, `balance_check.py`; the HMM row of `ablation_study.py`
**Your report section:** `docs/report/member3-agents-probability-hmm.md`

## What is already built
The commander tracks the squad through noisy sensors with an HMM filter, dispatches drones by expected utility, and reconstructs the route with Viterbi. Read [docs/AI_DESIGN.md](../AI_DESIGN.md), sections 1 and 7.

## Your tasks
1. **Own the code.** Work the umbrella example by hand (0.818, then 0.883) and match it to `HMM.forward`. Explain how `GridHMM.predict` does the transition step with array shifts, and how Viterbi's back-pointers rebuild the path.
2. **Demo script (2 minutes).** In game: **B** for the belief heatmap. Walk, then stand still, and show the detection panel's STILL / WALK / RUN tag change how fast the belief follows you. Finish a mission and explain the Viterbi replay.
3. **Report section.** Fill `docs/report/member3-agents-probability-hmm.md`: the agent table (reflex / goal-based / utility-based, PEAS), the sensor model, and the filtering vs Viterbi graph.
4. **Your own extension (pick one):**
   - Let the commander learn the squad's loudness: Bayesian inference over still / walk / run from the sensor firing rate, replacing the fixed 0.55.
   - **Sensor density.** The tracking experiment suggests sparse sensors, not the model, limit accuracy. Vary the number of sensors and plot tracking error and bot win rate against it.
   - A direction-aware HMM: put the squad's heading in the hidden state, so the motion model prefers carrying on straight, and compare it with the current model.

Already built for you to explain: the **particle filter** and its comparison with the exact HMM. See [AI_DESIGN.md](../AI_DESIGN.md) section 7.
