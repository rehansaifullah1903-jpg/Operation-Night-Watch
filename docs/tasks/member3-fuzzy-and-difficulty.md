# Member 3 — Abdullah Ijaz: Fuzzy Alert System, Difficulty and UI

**Branch:** `member3`
**You own:** `src/alert.py`, `src/MainMenu.py`, `src/coin.py`, `src/Chain.py`, `src/SlimeObstacle.py`
**AI topics for the report:** fuzzy logic (membership functions, fuzzy rules, inference, defuzzification), difficulty as a design parameter

## What is there now
- `FuzzyAlert` has triangular membership functions for **distance** (very_close / close / medium / far) and **velocity** (slow / medium / fast). It has 12 rules that combine them with `min` (AND), takes the `max` over the rules, and turns the danger level into a red tint.
- **Bug:** `threat_intensities['tentacle']` is `0.0`, so tentacles never raise the alert, only ropes do.
- **Bug:** `calculate_velocity()` returns `None` when an entity has no velocities, and that value then goes into the fuzzy sets.
- There's no defuzzification step: the output is just the strongest rule. There's also no on-screen number for the danger level.
- Difficulty only changes how many slimes, tentacles and ropes appear.

## Tasks
1. **Fix the two bugs.** Give tentacles a real intensity, such as 0.7, and make `calculate_velocity()` return `0.0` when there's no data.
2. **Proper defuzzification.** Add an output fuzzy set (low / medium / high danger) and compute the danger level with the centroid method. Keep the old `max` method behind a flag so you can compare the two in the report.
3. **Danger meter HUD.** Draw a small bar in a corner that shows the danger level as a number between 0 and 1, alongside the red tint. Add a debug view of which rules are firing.
4. **Better difficulty.** Let difficulty change behaviour as well as counts. For example, on Hard: faster rope strikes, a more sensitive alert and a lower epsilon (smarter agents). Agree the parameter names with Member 2 first, then pass them through `DifficultySettings`.
5. **Plot the membership functions** with `experiments/fuzzy_sets.py`, for the report (matplotlib, saved to `experiments/results/`).

## Done when
- Tentacles trigger the alert, and the game never crashes when there's no velocity data.
- The HUD meter is visible, and both defuzzification methods work.
- Easy, Medium and Hard feel clearly different (describe what changes in the report).
- You've written the fuzzy logic section of the report in `docs/report/`, with the membership-function plots and the rule table.
