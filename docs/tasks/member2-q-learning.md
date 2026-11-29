# Member 2 — Abdul Rahman Haider: Q-Learning Agents

**Branch:** `member2`
**You own:** `src/smart_verlet_rope.py`, `src/smart_blue_tentacle.py`
**AI topics for the report:** reinforcement learning, Q-learning update rule, states / actions / rewards, exploration vs exploitation (epsilon-greedy)

## What is there now
- **Ropes** (`SmartVerletRope`) have 4 states (`TooFar`, `Distant`, `Nearby`, `Close`) and 3 actions (`stalk`, `ambush`, `attack`). They get +100 for hitting the player, +1 or −1 for moving closer or further, and a growing penalty for missed strikes.
- **Tentacles** (`SmartBlueTentacle`) have 5 states (`Far` … `VeryClose`, `Danger`) and 3 actions (`stalk`, `strike`, `retreat`). They get +100 for grabbing the coin and −50 for getting too close to the player.
- Both use a learning rate of α = 0.1 and a discount factor of γ = 0.95, with epsilon-greedy exploration and decay. A singleton `QTableManager` saves the Q-tables to JSON, so they keep learning across games.
- Nothing measures whether the agents actually get better.

## Tasks
1. **Track learning.** Log each episode, meaning one game, to a CSV in `experiments/results/`: total reward, hits or catches, current epsilon, and the Q-table values.
2. **Q-table viewer.** Add a debug key (for example **Q**) that draws each agent type's Q-table on screen as a small grid of states × actions. It should highlight the best action in each state. This works well in the demo.
3. **Tune and compare.** Try at least two settings, such as α = 0.1 vs 0.3, or a faster vs slower epsilon decay. Plot reward per episode for each setting.
4. **Reset option.** Add a way to start from an empty Q-table, such as a `--reset-learning` flag or a menu option, so we can show untrained vs trained agents side by side.
5. **Small clean-up.** The two `QTableManager` classes are almost the same. Leave both working, but write down the differences for the report. Merging them into one class is optional.

## Done when
- You have a reward-per-episode graph showing the agents improve over about 20 or more games.
- The Q-table overlay works in-game.
- An untrained-vs-trained comparison is ready for the demo.
- You've written the Q-learning section of the report in `docs/report/`, with the states, actions, rewards and the update equation.
