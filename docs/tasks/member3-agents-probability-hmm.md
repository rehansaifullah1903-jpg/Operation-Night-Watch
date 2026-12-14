# Member 3 — Abdullah Ijaz: Intelligent Agents, Probability, HMMs and Viterbi

**Branch:** `member3`
**You own:** `src/ai/hmm.py`, `Commander`, `Sensor` and `ReflexTurret` in `src/agents.py`, `src/MainMenu.py`
**Course topics:** Intelligent Agents; Probability and Bayesian Reasoning; Hidden Markov Models; the Viterbi algorithm
**Your experiment:** `hmm_tracking.py`
**Your report section:** `docs/report/member3-agents-probability-hmm.md`

## What is already built
The commander tracks the squad through noisy sensors with an HMM filter, dispatches drones by expected utility, and reconstructs the route with Viterbi. Read [docs/AI_DESIGN.md](../AI_DESIGN.md), sections 1 and 7.

## Your tasks
1. **Own the code.** Work the umbrella example by hand (0.818, then 0.883) and match it to `HMM.forward`. Explain how `GridHMM.predict` does the transition step with array shifts, and how Viterbi's back-pointers rebuild the path.
2. **Demo script (2 minutes).** In game: **B** for the belief heatmap. Walk, then stand still, and show the detection panel's STILL / WALK / RUN tag change how fast the belief follows you. Finish a mission and explain the Viterbi replay.
3. **Report section.** Fill `docs/report/member3-agents-probability-hmm.md`: the agent table (reflex / goal-based / utility-based, PEAS), the sensor model, and the filtering vs Viterbi graph.
4. **Your own extension (pick one):**
   - A particle filter for the same tracking problem, compared with the exact HMM on accuracy and speed.
   - Let the commander learn the squad's loudness: Bayesian inference over still / walk / run from the sensor rate.
   - Restyle the main menu in the Nightfall look (`MainMenu.py` is yours).
