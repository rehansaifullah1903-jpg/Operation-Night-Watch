# Member 2 — Abdul Rahman Haider: Sentry Turrets and Patrol Drones (Q-Learning)

**Branch:** `member2`
**You own:** `src/smart_verlet_rope.py`, `src/smart_blue_tentacle.py`
**Starter files:** `experiments/member2_qlearning/plot_rewards.py`, `docs/report/member2-q-learning.md`
**Contracts you provide / use:** section 2 (enemy attributes) you provide; sections 1 and 3 you use
**AI topics for the report:** reinforcement learning, Q-learning update rule, states / actions / rewards, exploration vs exploitation (epsilon-greedy)

## What is there now
- **Ropes** (`SmartVerletRope`) have 4 states (`TooFar`, `Distant`, `Nearby`, `Close`) and 3 actions (`stalk`, `ambush`, `attack`). They get +100 for hitting the player, +1 or −1 for moving closer or further, and a growing penalty for missed strikes.
- **Tentacles** (`SmartBlueTentacle`) have 5 states (`Far` … `VeryClose`, `Danger`) and 3 actions (`stalk`, `strike`, `retreat`). They get +100 for grabbing the coin and −50 for getting too close to the player.
- Both use a learning rate of α = 0.1 and a discount factor of γ = 0.95, with epsilon-greedy exploration and decay. A singleton `QTableManager` saves the Q-tables to JSON, so they keep learning across games.
- Nothing measures whether the agents actually get better.

## Tasks
1. **Ropes become sentry turrets.** Redraw them as a fixed base with a rotating barrel and a visible firing arc. Map the actions: `stalk` = track the target, `ambush` = hold fire and wait, `attack` = fire a burst. Keep the class name and `update()` signature so `main.py` and Member 1's GA still work.
2. **Tentacles become patrol drones.** Redraw them as a small drone with a scanner cone. Map the actions: `stalk` = follow, `strike` = dive at the intel, `retreat` = back to the patrol route. They still try to snatch the intel, as the tentacles snatched the coin.
3. **Track learning.** Log each episode, meaning one game, to a CSV in `experiments/results/`: total reward, hits or catches, current epsilon and the Q-table values.
4. **Q-table viewer.** Add a debug key (for example **Q**) that draws each enemy type's Q-table on screen as a small grid of states × actions. It should highlight the best action in each state. This works well in the demo.
5. **Tune and compare.** Try at least two settings, such as α = 0.1 vs 0.3, or a faster vs slower epsilon decay. Plot reward per episode for each setting. Add a way to start from an empty Q-table (a `--reset-learning` flag or a menu option) to show untrained vs trained enemies side by side.

## Done when
- Turrets and drones look and act like their Nightfall versions, with the same learning code underneath.
- You have a reward-per-episode graph showing the enemies improve over about 20 or more games.
- The Q-table overlay works in-game, and an untrained-vs-trained comparison is ready for the demo.
- The Q-learning section of the report is written in `docs/report/`, with the states, actions, rewards and the update equation.
