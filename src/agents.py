"""The three enemy agent designs (Intelligent Agents).

ReflexTurret   simple reflex agent: condition-action rules on what it senses right now.
PatrolDrone    goal-based agent: keeps a goal (patrol point, a suspected position, the
               squad) and plans to reach it: A* to travel, minimax with alpha-beta to chase.
Commander      utility-based agent: keeps a belief over where the squad is (Bayes / HMM
               filtering of noisy motion sensors) and dispatches drones when the expected
               utility of investigating beats doing nothing. At the end it runs Viterbi to
               reconstruct the squad's most likely path.
"""
import math
import random

import numpy as np
import pygame

from ai import adversarial, search
from ai.hmm import GridHMM
from level_design import CELL, COLS, ROWS, cell_center, cell_of
from smart_verlet_rope import SmartVerletRope


# =====================================================================
# Simple reflex agent
# =====================================================================
class ReflexTurret(SmartVerletRope):
    """Keeps the laser-rope physics, but decides with fixed rules instead of learning.

        if target Close     -> attack
        if target Nearby    -> ambush (line up the shot)
        otherwise           -> stalk (track at a distance)
    """
    RULES = {"Close": "attack", "Nearby": "ambush", "Distant": "stalk", "TooFar": "stalk"}

    def choose_action(self, state):
        return self.RULES.get(state, "stalk")

    def _calculate_reward(self, hit_success, distance):
        return 0.0

    def _update_q_values(self, action, reward, new_state):
        pass  # a reflex agent has no memory and does not learn


# =====================================================================
# Motion sensors (the commander's percepts)
# =====================================================================
SENSOR_RANGE = 260.0
FALSE_ALARM = 0.02
NOISE = {"still": 0.12, "walk": 0.55, "run": 0.9}     # true chance a sensor fires up close
MODEL_DETECT = 0.55                                   # what the commander assumes (it can't see your speed)


class Sensor:
    def __init__(self, x, y, channel):
        self.pos = pygame.Vector2(x, y)
        self.channel = channel
        self.flash = 0          # frames the light stays on after firing

    def fire_probability(self, squad_pos, noise):
        d = self.pos.distance_to(squad_pos)
        return FALSE_ALARM + (1 - FALSE_ALARM) * NOISE[noise] * math.exp(-(d / SENSOR_RANGE) ** 2)


# =====================================================================
# Goal-based agent
# =====================================================================
class PatrolDrone:
    PATROL, INVESTIGATE, CHASE = "patrol", "investigate", "chase"
    SPEED = {PATROL: 1.3, INVESTIGATE: 2.0, CHASE: 2.5}   # a walking squad (3.2) can just outpace a chase
    CHASE_RANGE = 200          # the drone's own camera
    SPOT_STILL_RANGE = 120     # a squad that stays still is only spotted this close
    CATCH_RANGE = 18
    MINIMAX_DEPTH = 4          # plies: drone, squad, drone, squad

    def __init__(self, home, waypoints, channel="A"):
        self.anchor_pos = pygame.Vector2(home)
        self.points = [pygame.Vector2(home) for _ in range(5)]   # head first, then a short trail
        self.velocities = [pygame.Vector2(0, 0) for _ in range(5)]
        self.waypoints = [pygame.Vector2(w) for w in waypoints] or [pygame.Vector2(home)]
        self.channel = channel
        self.mode = self.PATROL
        self.goal = None
        self.path = []
        self.waypoint_i = 0
        self.investigate_frames = 0
        self.replan_timer = 0
        self.is_active = True
        self.is_visible = True
        self.has_coin = False
        self.state = "stalking"     # read by the drawing code
        self.last_search = None     # stats from the last minimax decision (for the overlay)
        self.last_plan = None       # stats from the last A* plan

    # ----- percept -> goal -----
    def investigate(self, world_point):
        if self.mode != self.CHASE:
            self.mode = self.INVESTIGATE
            self._set_goal(world_point)
            self.investigate_frames = 60 * 8

    def _set_goal(self, point):
        point = pygame.Vector2(point)
        if self.goal is None or self.goal.distance_to(point) > CELL:
            self.goal = point
            self._plan()

    def _plan(self):
        """A*: drones fly, so the grid is open; the plan still avoids the map edge."""
        start, goal = cell_of(*self.points[0]), cell_of(*self.goal)
        problem = search.GridProblem(COLS, ROWS, start, goal)
        result = search.a_star_search(problem)
        self.last_plan = result
        self.path = [pygame.Vector2(cell_center(c)) for c in result.path[1:]]

    # ----- the agent program -----
    def update(self, squad_head, noise="walk"):
        """One frame. Returns True if the drone caught the squad."""
        head = self.points[0]
        squad = pygame.Vector2(squad_head)
        dist = head.distance_to(squad)

        spotted = dist < self.CHASE_RANGE and (noise != "still" or dist < self.SPOT_STILL_RANGE)
        if spotted or (self.mode == self.CHASE and dist < self.CHASE_RANGE):
            self.mode = self.CHASE
        elif self.mode == self.CHASE:
            self.mode = self.INVESTIGATE                 # lost sight: search where it was last seen
            self._set_goal(squad)
            self.investigate_frames = 60 * 5

        if self.mode == self.CHASE:
            self.state = "striking"
            self.replan_timer -= 1
            if self.replan_timer <= 0 or not self.path:
                self._chase_decision(squad)
                self.replan_timer = 8
        elif self.mode == self.INVESTIGATE:
            self.state = "stalking"
            self.investigate_frames -= 1
            if self.investigate_frames <= 0 or (not self.path and self.goal and head.distance_to(self.goal) < CELL):
                self.mode, self.goal, self.path = self.PATROL, None, []
        if self.mode == self.PATROL:
            self.state = "recovering"
            if not self.path:
                self.waypoint_i = (self.waypoint_i + 1) % len(self.waypoints)
                self.goal = None
                self._set_goal(self.waypoints[self.waypoint_i])

        self._move()
        return self.points[0].distance_to(squad) < self.CATCH_RANGE

    def _chase_decision(self, squad):
        """Minimax with alpha-beta on the grid: the drone (MAX) assumes the squad (MIN)
        always makes its best escape move, and picks the move that closes in anyway."""
        me, them = cell_of(*self.points[0]), cell_of(*squad)
        if me == them:
            self.path = [pygame.Vector2(squad)]
            return
        game = adversarial.PursuitGame(COLS, ROWS)
        move, stats = adversarial.alphabeta_decision(game, (me, them, 0), self.MINIMAX_DEPTH)
        self.last_search = stats
        nxt = (me[0] + move[0], me[1] + move[1])
        self.path = [pygame.Vector2(cell_center(nxt))] if nxt != them else [pygame.Vector2(squad)]

    def _move(self):
        head = self.points[0]
        if self.path:
            target = self.path[0]
            step = target - head
            speed = self.SPEED[self.mode]
            if step.length() <= speed:
                head.update(target)
                self.path.pop(0)
            else:
                head += step.normalize() * speed
            self.velocities[0] = step.normalize() * speed if step.length() > 0 else pygame.Vector2()
        for i in range(1, len(self.points)):             # the trail follows the head
            self.points[i] += (self.points[i - 1] - self.points[i]) * 0.25

    def is_in_view(self, camera, window_size):
        p = camera.apply(self.points[0])
        return -60 <= p.x <= window_size[0] + 60 and -60 <= p.y <= window_size[1] + 60


# =====================================================================
# Utility-based agent
# =====================================================================
class Commander:
    TICK = 0.25                 # seconds between sensor sweeps (one HMM time step)
    CATCH_VALUE = 10.0          # utility of finding the squad
    DISPATCH_COST = 1.0         # utility lost by pulling a drone off patrol
    HUNTING_COST = 2.5          # each drone already hunting leaves the base thinner
    COOLDOWN = 3.0              # seconds between dispatch decisions

    def __init__(self, sensors, drones, start_cells, rng=None):
        self.sensors = sensors
        self.drones = drones
        self.rng = rng or random.Random()
        self.hmm = GridHMM(COLS, ROWS, stay=0.35, start_cells=start_cells)
        self.start_belief = self.hmm.belief.copy()
        # the commander's sensor model, per sensor and per cell (for the Bayes update)
        centers = np.array([cell_center((c, r)) for r in range(ROWS) for c in range(COLS)])
        pos = np.array([[s.pos.x, s.pos.y] for s in sensors]) if sensors else np.zeros((0, 2))
        d = np.linalg.norm(pos[:, None, :] - centers[None, :, :], axis=2) if sensors else np.zeros((0, len(centers)))
        p = FALSE_ALARM + (1 - FALSE_ALARM) * MODEL_DETECT * np.exp(-(d / SENSOR_RANGE) ** 2)
        self.log_p = np.log(p)
        self.log_not_p = np.log(1 - p)
        self.clock = 0.0
        self.likelihoods = []       # kept for Viterbi at the end
        self.true_cells = []        # where the squad really was (for scoring the reconstruction)
        self.last_fired = []
        self.dispatches = 0
        self.awareness = 0.0        # P(the commander knows roughly where you are), for the HUD
        self.cooldown = self.COOLDOWN

    def likelihood(self, fired):
        o = np.asarray(fired, float)
        log_lik = o @ self.log_p + (1 - o) @ self.log_not_p
        lik = np.exp(log_lik - log_lik.max())
        return lik.reshape(ROWS, COLS)

    def update(self, dt, squad_pos, noise):
        """Advance time; at each tick: sense, filter, decide."""
        self.clock += dt
        self.cooldown = max(0.0, self.cooldown - dt)
        for s in self.sensors:
            s.flash = max(0, s.flash - 1)
        if self.clock < self.TICK:
            return
        self.clock -= self.TICK
        squad = pygame.Vector2(squad_pos)
        fired = [self.rng.random() < s.fire_probability(squad, noise) for s in self.sensors]
        for s, f in zip(self.sensors, fired):
            if f:
                s.flash = 12
        self.last_fired = fired
        lik = self.likelihood(fired)
        self.likelihoods.append(lik)
        self.true_cells.append(cell_of(*squad))
        belief = self.hmm.update(lik)

        c, r = cell_of(*squad)
        self.awareness = float(belief[max(0, r - 1):r + 2, max(0, c - 1):c + 2].sum())
        if any(fired) and self.cooldown == 0.0:      # act on evidence, not on the prior alone
            self._decide(belief)

    def _decide(self, belief):
        """Utility-based choice: send the nearest idle drone to the most likely cell when
        P(squad near that cell) x value of catching it is worth more than the dispatch cost."""
        r, c = np.unravel_index(int(belief.argmax()), belief.shape)
        p_near = float(belief[max(0, r - 1):r + 2, max(0, c - 1):c + 2].sum())
        target = pygame.Vector2(cell_center((int(c), int(r))))
        idle = [d for d in self.drones if d.mode == PatrolDrone.PATROL]
        if not idle:
            return
        hunting = len(self.drones) - len(idle)
        drone = min(idle, key=lambda d: d.points[0].distance_to(target))
        travel_cost = drone.points[0].distance_to(target) / 1500.0
        utility = p_near * self.CATCH_VALUE - self.DISPATCH_COST - travel_cost - hunting * self.HUNTING_COST
        if utility > 0:                               # better than doing nothing (utility 0)
            drone.investigate(target)
            self.dispatches += 1
            self.cooldown = self.COOLDOWN

    @property
    def belief(self):
        return self.hmm.belief

    def reconstruct(self):
        """Viterbi: the commander's best guess of the whole route the squad took."""
        if not self.likelihoods:
            return [], 0.0
        path = self.hmm.viterbi(self.likelihoods, self.start_belief)
        close = sum(1 for (a, b) in zip(path, self.true_cells) if abs(a[0] - b[0]) + abs(a[1] - b[1]) <= 1)
        return path, close / len(path)
