# Member 3 — Abdullah Ijaz: Detection Meter (Fuzzy Logic), Commando, Cover and Difficulty

**Branch:** `member3`
**You own:** `src/alert.py`, `src/MainMenu.py`, `src/Chain.py`, `src/coin.py`, `src/SlimeObstacle.py`
**Starter files:** `experiments/member3_fuzzy/fuzzy_sets.py`, `docs/report/member3-fuzzy.md`
**Contracts you provide / use:** sections 3 (difficulty keys) and 4 (commando, intel) you provide; section 2 you use
**AI topics for the report:** fuzzy logic (membership functions, fuzzy rules, inference, defuzzification), difficulty as a design parameter

## What is there now
- `FuzzyAlert` has triangular membership functions for **distance** (very_close / close / medium / far) and **velocity** (slow / medium / fast). It has 12 rules that combine them with `min` (AND), takes the `max` over the rules, and turns the danger level into a red tint.
- **Bug:** `threat_intensities['tentacle']` is `0.0`, so tentacles (drones) never raise the alert, only ropes do.
- **Bug:** `calculate_velocity()` returns `None` when an entity has no velocities, and that value then goes into the fuzzy sets.
- There's no defuzzification step: the output is just the strongest rule. Difficulty only changes how many enemies appear.

## Tasks
1. **Reskin the player side.** The chain becomes a commando seen from above (`Chain.py`), the coin becomes an intel briefcase (`coin.py`), and the slime obstacles become walls, crates and sweeping searchlights (`SlimeObstacle.py`). Keep class names and method signatures the same.
2. **Fix the two bugs.** Give drones a real intensity, such as 0.7, and make `calculate_velocity()` return `0.0` when there's no data.
3. **Line of sight: the new fuzzy input.** Add a third input, *visibility* (hidden / partly visible / exposed). Compute it by casting a ray from each enemy to the commando and checking whether a wall or crate blocks it, and by whether the commando is inside a searchlight. Add rules such as "close AND exposed → high" and "close AND hidden → low".
4. **Detection meter and defuzzification.** Replace the red tint with a radar-style meter in a corner (calm / suspicious / alarm). Add an output fuzzy set and compute the level with the centroid method. Keep the old `max` method behind a flag so you can compare the two in the report.
5. **Better difficulty.** Let difficulty change behaviour as well as counts. For example, on Hard: faster turret tracking, a more sensitive detection meter and a lower epsilon (smarter enemies). Agree the parameter names with Member 2 first, then pass them through `DifficultySettings`. Retitle the menu "Operation Nightfall".
6. **Plot the membership functions** with `experiments/fuzzy_sets.py`, for the report (matplotlib, saved to `experiments/results/`).

## Done when
- Hiding behind a wall visibly lowers the detection meter, and drones trigger it too.
- The game never crashes when there's no velocity data, and both defuzzification methods work.
- Easy, Medium and Hard feel clearly different (describe what changes in the report).
- The fuzzy logic section of the report is written in `docs/report/`, with the membership-function plots and the rule table.
