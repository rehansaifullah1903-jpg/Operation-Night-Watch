"""The three enemy agent designs (Intelligent Agents).

ReflexTurret   simple reflex agent: condition-action rules on what it senses right now.
PatrolDrone    goal-based agent: keeps a goal (patrol point, a suspected position, the
               squad) and plans to reach it: A* to travel, minimax with alpha-beta to chase.
Commander      utility-based agent: keeps a belief over where the squad is (Bayes / HMM
               filtering of noisy motion sensors) and dispatches drones when the expected
               utility of investigating beats doing nothing. At the end it runs Viterbi to
               reconstruct the squad's most likely path.

Switches used by the ablation study (experiments/ablation_study.py):
    PatrolDrone(chase="minimax" | "direct")
    Commander(tracker=True | False)
"""
import math
import random

import numpy as np
import pygame

from ai import adversarial, search
from ai.hmm import GridHMM
from level_design import CELL, COLS, ROWS, cell_center, cell_of

STEEL = (110, 118, 128)
STEEL_DARK = (60, 66, 74)


def _ticks():
    return pygame.time.get_ticks() / 1000.0


# =====================================================================
# Simple reflex agent
# =====================================================================
class ReflexTurret:
    """A laser turret. It senses only the distance to the squad leader and acts on fixed rules:

        Close   (within 55% of reach)  -> attack: swing towards the squad fast, full-length beam
        Nearby  (within reach)          -> ambush: track slowly, beam at 60%
        Distant / TooFar                -> stalk:  sweep in a circle, short beam
    The beam is deadly in every mode."""

    RULES = {"Close": "attack", "Nearby": "ambush", "Distant": "stalk", "TooFar": "stalk"}
    TURN = {"attack": 0.032, "ambush": 0.018, "stalk": 0.012}        # radians per frame
    LENGTH = {"attack": 1.0, "ambush": 0.6, "stalk": 0.45}            # share of the reach
    HIT_WIDTH = 6

    def __init__(self, anchor, reach, rng=None):
        rng = rng or random
        self.anchor_pos = pygame.Vector2(anchor)
        self.reach = reach
        self.angle = rng.uniform(0, 2 * math.pi)
        self.beam = reach * self.LENGTH["stalk"]
        self.state = "stalk"
        self.sweep = rng.choice((-1, 1))
        self.is_visible = True

    @property
    def is_active(self):
        return self.state != "stalk"

    def percept(self, squad_pos):
        d = self.anchor_pos.distance_to(squad_pos)
        if d <= self.reach * 0.55:
            return "Close"
        if d <= self.reach:
            return "Nearby"
        return "Distant" if d <= self.reach * 1.5 else "TooFar"

    def choose_action(self, state):
        return self.RULES.get(state, "stalk")

    def update(self, squad_pos, _unused=None):
        squad_pos = pygame.Vector2(squad_pos)
        self.state = self.choose_action(self.percept(squad_pos))
        if self.state == "stalk":
            self.angle += self.TURN["stalk"] * self.sweep
        else:
            want = math.atan2(squad_pos.y - self.anchor_pos.y, squad_pos.x - self.anchor_pos.x)
            diff = (want - self.angle + math.pi) % (2 * math.pi) - math.pi
            self.angle += max(-self.TURN[self.state], min(self.TURN[self.state], diff))
        target = self.reach * self.LENGTH[self.state]
        self.beam += max(-6.0, min(6.0, target - self.beam))

    @property
    def beam_end(self):
        return self.anchor_pos + pygame.Vector2(math.cos(self.angle), math.sin(self.angle)) * self.beam

    @property
    def points(self):
        """The beam sampled from its tip back to the turret (read by the first-person view)."""
        end = self.beam_end
        return [end + (self.anchor_pos - end) * (k / 5) for k in range(6)]

    def check_collision_with_chain(self, squad):
        a, b = self.anchor_pos, self.beam_end
        ab = b - a
        for joint in squad.joints:
            p = pygame.Vector2(joint)
            t = 0.0 if ab.length_squared() == 0 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared()))
            if p.distance_to(a + ab * t) < self.HIT_WIDTH:
                return True
        return False

    def is_in_view(self, camera, window_size):
        p = camera.apply(self.anchor_pos)
        r = self.reach
        return -r < p.x < window_size[0] + r and -r < p.y < window_size[1] + r

    def draw(self, screen, camera):
        base, end = camera.apply(self.anchor_pos), camera.apply(self.beam_end)
        glow = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        pygame.draw.line(glow, (255, 0, 0, 70 if self.state == "stalk" else 110), base, end, 7)
        screen.blit(glow, (0, 0))
        pygame.draw.line(screen, (255, 40, 40), base, end, 2)
        pygame.draw.circle(screen, (255, 255, 255) if self.state == "attack" else (255, 120, 120), end, 3)
        pygame.draw.circle(screen, STEEL_DARK, base, 13)
        pygame.draw.circle(screen, STEEL, base, 10)
        aim = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        pygame.draw.line(screen, (30, 30, 34), base, base + aim * 18, 5)
        pygame.draw.circle(screen, (200, 30, 30), base, 3)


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
    SPEED = {PATROL: 1.3, INVESTIGATE: 2.0, CHASE: 2.6}
    SPOT_RANGE = {"still": 120, "walk": 200, "run": 300}    # moving targets are easier to see
    CATCH_RANGE = 18
    MINIMAX_DEPTH = 4          # plies: drone, squad, drone, squad

    def __init__(self, home, waypoints, channel="A", chase="minimax", speed_scale=1.0, sight_scale=1.0):
        self.speed = {mode: v * speed_scale for mode, v in self.SPEED.items()}
        self.spot_range = {noise: v * sight_scale for noise, v in self.SPOT_RANGE.items()}
        self.anchor_pos = pygame.Vector2(home)
        self.points = [pygame.Vector2(home) for _ in range(5)]   # head first, then a short trail
        self.velocities = [pygame.Vector2(0, 0) for _ in range(5)]
        self.waypoints = [pygame.Vector2(w) for w in waypoints] or [pygame.Vector2(home)]
        self.channel = channel
        self.chase_mode = chase
        self.mode = self.PATROL
        self.goal = None
        self.path = []
        self.waypoint_i = 0
        self.investigate_frames = 0
        self.replan_timer = 0
        self.is_active = True
        self.is_visible = True
        self.has_coin = False
        self.state = "stalking"
        self.last_search = None     # stats from the last minimax decision (demo mode, I key)
        self.last_plan = None       # the last A* SearchResult (demo mode draws its explored cells)
        self.just_spotted = False

    # ----- percept -> goal -----
    def investigate(self, world_point, seconds=8):
        if self.mode != self.CHASE:
            self.mode = self.INVESTIGATE
            self._set_goal(world_point)
            self.investigate_frames = int(60 * seconds)

    def _set_goal(self, point):
        point = pygame.Vector2(point)
        if self.goal is None or self.goal.distance_to(point) > CELL:
            self.goal = point
            self._plan()

    def _plan(self):
        """A*: drones fly, so the grid is open; Manhattan distance is the heuristic."""
        start, goal = cell_of(*self.points[0]), cell_of(*self.goal)
        result = search.a_star_search(search.GridProblem(COLS, ROWS, start, goal))
        self.last_plan = result
        self.path = [pygame.Vector2(cell_center(c)) for c in result.path[1:]]

    # ----- the agent program -----
    def update(self, squad_head, noise="walk"):
        """One frame. Returns True if the drone caught the squad."""
        head = self.points[0]
        squad = pygame.Vector2(squad_head)
        dist = head.distance_to(squad)
        was_chasing = self.mode == self.CHASE

        spotted = dist < self.spot_range[noise]
        if spotted or (was_chasing and dist < self.spot_range["run"]):
            self.mode = self.CHASE
        elif was_chasing:
            self.mode = self.INVESTIGATE                 # lost sight: search where it was last seen
            self._set_goal(squad)
            self.investigate_frames = 60 * 5
        self.just_spotted = self.mode == self.CHASE and not was_chasing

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
        always makes its best escape move, and picks the move that closes in anyway.
        chase="direct" is the ablation baseline: fly straight at the squad."""
        me, them = cell_of(*self.points[0]), cell_of(*squad)
        if me == them or self.chase_mode == "direct":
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
            speed = self.speed[self.mode]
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

    def draw(self, screen, camera):
        pts = [camera.apply(p) for p in self.points]
        head = pts[0]
        direction = head - pts[1]
        if direction.length() > 0.1:
            direction = direction.normalize()
            cone = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            color = (255, 80, 60, 55) if self.mode == self.CHASE else (80, 200, 255, 45)
            pygame.draw.polygon(cone, color, [head, head + direction.rotate(-25) * 70, head + direction.rotate(25) * 70])
            screen.blit(cone, (0, 0))
            heading = math.degrees(math.atan2(direction.y, direction.x))
        else:
            heading = 0
        t = _ticks()
        for k in range(4):
            arm = pygame.Vector2(11, 0).rotate(45 + 90 * k + heading)
            pygame.draw.line(screen, STEEL, head, head + arm, 3)
            rotor = head + arm
            pygame.draw.circle(screen, (60, 70, 80), rotor, 6, 1)
            blade = pygame.Vector2(6, 0).rotate(t * 900 + k * 45)
            pygame.draw.line(screen, (150, 160, 170), rotor - blade, rotor + blade, 1)
        pygame.draw.circle(screen, (35, 40, 48), head, 7)
        blink = (255, 40, 40) if int(t * 3) % 2 else (90, 20, 20)
        pygame.draw.circle(screen, blink, head, 2)


# =====================================================================
# Utility-based agent
# =====================================================================
class Commander:
    TICK = 0.25                 # seconds between sensor sweeps (one HMM time step)
    CATCH_VALUE = 10.0          # utility of finding the squad
    DISPATCH_COST = 1.0         # utility lost by pulling a drone off patrol
    HUNTING_COST = 2.5          # each drone already hunting leaves the base thinner
    COOLDOWN = 3.0              # seconds between dispatch decisions
    ALARM_RADIUS = 650          # drones this close to a firing sensor on its channel respond

    NOISE_STATES = ("still", "walk", "run")
    NOISE_PRIOR = np.array((0.30, 0.50, 0.20), dtype=float)

    def __init__(self, sensors, drones, start_cells, rng=None, tracker=True,
                 learn_loudness=True):
        """tracker=False is the ablation baseline: no HMM, drones are sent to whichever
        sensor fired most recently."""
        self.sensors = sensors
        self.drones = drones
        self.rng = rng or random.Random()
        self.tracker = tracker
        self.learn_loudness = learn_loudness
        self.noise_posterior = self.NOISE_PRIOR.copy()
        self.inferred_noise = "walk"
        self.hmm = GridHMM(COLS, ROWS, stay=0.35, start_cells=start_cells)
        self.start_belief = self.hmm.belief.copy()
        centers = np.array([cell_center((c, r)) for r in range(ROWS) for c in range(COLS)])
        pos = np.array([[s.pos.x, s.pos.y] for s in sensors]) if sensors else np.zeros((0, 2))
        d = np.linalg.norm(pos[:, None, :] - centers[None, :, :], axis=2) if sensors else np.zeros((0, len(centers)))
        self.sensor_exposure = np.exp(-(d / SENSOR_RANGE) ** 2)
        self._set_emission_model(MODEL_DETECT)
        self.clock = 0.0
        self.likelihoods = []
        self.true_cells = []
        self.last_fired = []
        self.dispatches = 0
        self.alarm_responses = 0
        self.awareness = 0.0
        self.cooldown = self.COOLDOWN

    def _set_emission_model(self, loudness):
        """Set P(fire | cell) for the current loudness estimate."""
        p = FALSE_ALARM + (1 - FALSE_ALARM) * loudness * self.sensor_exposure
        self.log_p = np.log(np.clip(p, 1e-12, 1 - 1e-12))
        self.log_not_p = np.log(np.clip(1 - p, 1e-12, 1.0))

    def _infer_loudness(self, fired):
        """Bayes update for the hidden movement class from the firing pattern.

        The current predicted belief supplies each sensor's exposure.  For each
        candidate movement class we multiply Bernoulli probabilities for the
        observed fired/not-fired sensors, then normalise with the prior.
        """
        if not self.learn_loudness or not self.sensors:
            return MODEL_DETECT
        predicted = self.hmm.predict(self.hmm.belief).ravel()
        exposure = self.sensor_exposure @ predicted
        obs = np.asarray(fired, dtype=float)
        log_scores = np.log(self.noise_posterior)
        for i, state in enumerate(self.NOISE_STATES):
            p = FALSE_ALARM + (1 - FALSE_ALARM) * NOISE[state] * exposure
            p = np.clip(p, 1e-6, 1 - 1e-6)
            log_scores[i] += (obs * np.log(p) + (1 - obs) * np.log(1 - p)).sum()
        log_scores -= log_scores.max()
        posterior = np.exp(log_scores)
        self.noise_posterior = posterior / posterior.sum()
        self.inferred_noise = self.NOISE_STATES[int(self.noise_posterior.argmax())]
        return float(self.noise_posterior @ np.array([NOISE[s] for s in self.NOISE_STATES]))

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
        loudness = self._infer_loudness(fired)
        self._set_emission_model(loudness)
        lik = self.likelihood(fired)
        self.likelihoods.append(lik)
        self.true_cells.append(cell_of(*squad))
        belief = self.hmm.update(lik)
        c, r = cell_of(*squad)
        self.awareness = float(belief[max(0, r - 1):r + 2, max(0, c - 1):c + 2].sum())
        if any(fired):
            self._alarm_response(fired)
            if self.cooldown == 0.0:                 # act on evidence, not on the prior alone
                self._decide(belief, fired)

    def _alarm_response(self, fired):
        """Alarm channels: two or more sensors on one channel firing together is a real alarm;
        idle drones on that channel within ALARM_RADIUS of the sensor go and look."""
        by_channel = {}
        for s, f in zip(self.sensors, fired):
            if f:
                by_channel.setdefault(s.channel, []).append(s)
        for channel, sensors in by_channel.items():
            if len(sensors) < 2:
                continue
            for s in sensors:
                for d in self.drones:
                    if d.mode == PatrolDrone.PATROL and d.channel == channel and \
                            d.points[0].distance_to(s.pos) < self.ALARM_RADIUS:
                        d.investigate(s.pos, seconds=5)
                        self.alarm_responses += 1

    def _decide(self, belief, fired):
        """Utility-based choice: send the nearest idle drone to the most likely cell when
        P(squad near that cell) x value of catching it is worth more than the cost."""
        if self.tracker:
            r, c = np.unravel_index(int(belief.argmax()), belief.shape)
            p_near = float(belief[max(0, r - 1):r + 2, max(0, c - 1):c + 2].sum())
            target = pygame.Vector2(cell_center((int(c), int(r))))
        else:   # baseline: no model, react to the raw alarm
            sensors = [s for s, f in zip(self.sensors, fired) if f]
            target, p_near = pygame.Vector2(self.rng.choice(sensors).pos), 1.0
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
