# Operation Nightfall — CS-272 Artificial Intelligence Semester Project

A top-down stealth game. A commando slips into an enemy base at night, steals an intel briefcase and reaches the extraction helipad. Turrets, minefields and patrol drones stand in the way, and a detection meter warns you when you're about to be spotted. The game shows four AI techniques working together:

| Technique | Where | What it does |
|---|---|---|
| Genetic Algorithm + Constraint Satisfaction | `src/rope_optimizer.py` | Places turrets and minefields so the insertion point and helipad are never covered and a path always exists |
| Q-Learning (reinforcement learning) | `src/smart_verlet_rope.py`, `src/smart_blue_tentacle.py` | Turrets learn when to track and fire; drones learn to hunt the commando or snatch the intel. What they learn is kept across games |
| Fuzzy Logic | `src/alert.py` | Turns threat distance, speed and line of sight into a detection level shown on a radar meter |
| Difficulty tuning | `src/MainMenu.py` | Easy / Medium / Hard change how many enemies there are and how smart they are |

Workflow: Generate base layout (GA + CSP) > Commando moves > Enemies act (Q-learning) > Assess detection (fuzzy) > Learn and save Q-tables

## Current state
`main` holds the first working version of the game (eel, coin, ropes and tentacles). Each member turns their own part into its Nightfall version on their branch (see `docs/tasks/`). The table below shows what becomes what.

| Current version | Nightfall (target) | File | Owner |
|---|---|---|---|
| Eel / chain | Commando | `Chain.py` | Member 3 |
| Coin | Intel briefcase | `coin.py` | Member 3 |
| Slime obstacles | Walls, crates and searchlights (cover that blocks line of sight) | `SlimeObstacle.py` | Member 3 |
| Red screen tint | Detection meter (radar HUD) | `alert.py` | Member 3 |
| Rope traps | Sentry turrets | `smart_verlet_rope.py` | Member 2 |
| Blue tentacles | Patrol drones | `smart_blue_tentacle.py` | Member 2 |
| Rope placement (GA) | Turret and minefield placement (GA + CSP) | `rope_optimizer.py`, `minefield.py` | Member 1 |
| Start / End Area, map | Insertion point / extraction helipad, night-time base map | `main.py`, `camera.py` | Member 1 |

## Run it

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd src
python main.py
```

Pygame wheels are reliable on Python 3.12. Very new Python versions may not have one yet. The first load takes a few seconds while the genetic algorithm runs. Each run writes `*_learning.json` Q-tables into `src/`. They are git-ignored, so each member trains their own.

Controls: click the **INSERTION** pad to deploy, move the mouse to steer, grab the intel and reach the **H** helipad. Press **M** for the full map and **P** to show the safe route the level generator found.

## Folder layout
- `src/` — the game (one Python package, because every file imports the others)
- `shared/contracts.md` — the hand-offs between members' code (data formats, attribute names, difficulty keys). Change only by agreement
- `docs/tasks/` — each member's task sheet: what to build, which files, what done looks like
- `docs/report/` — one report section file per member, plus how they're merged
- `experiments/member1_ga/`, `member2_qlearning/`, `member3_fuzzy/` — each member's experiment script (starter code with TODOs)
- `experiments/results/` — CSVs and graphs, named `m1_…`, `m2_…`, `m3_…`
- `tests/` — contract checks; run `python -m pytest tests -q` before every PR
- `.github/pull_request_template.md` — the checklist every PR fills in

The game is a single program, so there are no per-member code folders. Ownership is **by file** (table above).

## Rules
1. Edit only the files you own. If you need a change in someone else's file, ask them or open an issue.
2. `main.py` is the integration point. Tell Member 1 before you change how your part is called from it.
3. Work on your own branch (`member1`, `member2`, `member3`) and open a pull request into `main`. Do not push to `main` directly.
4. Before you open a PR, run the game on all three difficulties and make sure it starts, plays and ends without errors.
5. Keep class names and function signatures the same unless you agree a change with the group. Rename what the player sees, not the API, so the other branches still merge.
6. Do not commit `.venv/`, `__pycache__/`, or your `*_learning.json` files (they are in `.gitignore`).
7. Small, clear commits: one change per commit, with a message that says what changed.

## Team
1. Muhammad Rehan
2. Abdul Rahman Haider
3. Abdullah Ijaz
