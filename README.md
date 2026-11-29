# Operation Nightfall — CS-272 Artificial Intelligence Semester Project

A 2D Pygame game where the player guides an eel through a level full of AI-driven traps and carries a coin from the Start Area to the End Area. The project shows four AI techniques working together in one game:

| Technique | Where | What it does |
|---|---|---|
| Genetic Algorithm + Constraint Satisfaction | `src/rope_optimizer.py` | Places the rope traps so neither safe zone can be reached and the level stays solvable |
| Q-Learning (reinforcement learning) | `src/smart_verlet_rope.py`, `src/smart_blue_tentacle.py` | Ropes learn to catch the player and tentacles learn to steal the coin, across games |
| Fuzzy Logic | `src/alert.py` | Turns threat distance and speed into a danger level, shown as a red screen tint |
| Difficulty tuning | `src/MainMenu.py` | Easy / Medium / Hard change how many traps the level has |

Workflow: Generate level (GA + CSP) > Player moves > Agents act (Q-learning) > Assess danger (fuzzy) > Learn and save Q-tables

## Run it

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd src
python main.py
```

Pygame wheels are reliable on Python 3.12. Very new Python versions may not have one yet. The first load takes a few seconds while the genetic algorithm runs. Each run writes `*_learning.json` Q-tables into `src/`. They are git-ignored, so each member trains their own.

Controls: click inside the Start Area to take control of the eel. Pick up the coin and bring it to the End Area. Press **M** to see the map.

## Folder layout
- `src/` — the game (one Python package, because every file imports the others)
- `docs/tasks/` — each member's task sheet: what to build, which files, what done looks like
- `docs/report/` — report and presentation material (everyone adds their own section)
- `experiments/` — scripts and results for the evaluation (graphs, tables)

The game is a single program, so there are no per-member code folders like in the IS project. Ownership is **by file** instead (see below).

## Who owns what

| Member | Area | Files they own |
|---|---|---|
| 1. Muhammad Rehan (repo lead) | Level generation: GA + CSP, integration | `rope_optimizer.py`, `main.py`, `camera.py` |
| 2. Abdul Rahman Haider | Q-learning agents | `smart_verlet_rope.py`, `smart_blue_tentacle.py` |
| 3. Abdullah Ijaz | Fuzzy alert, difficulty, UI | `alert.py`, `MainMenu.py`, `coin.py`, `Chain.py`, `SlimeObstacle.py` |

Full task lists are in [`docs/tasks/`](docs/tasks/).

## Rules
1. Edit only the files you own. If you need a change in someone else's file, ask them or open an issue.
2. `main.py` is the integration point. Tell Member 1 before you change how your part is called from it.
3. Work on your own branch (`member1`, `member2`, `member3`) and open a pull request into `main`. Do not push to `main` directly.
4. Before you open a PR, run the game on all three difficulties and make sure it starts, plays and ends without errors.
5. Do not commit `.venv/`, `__pycache__/`, or your `*_learning.json` files (they are in `.gitignore`).
6. Small, clear commits: one change per commit, with a message that says what changed.

## Team
1. Muhammad Rehan
2. Abdul Rahman Haider
3. Abdullah Ijaz
