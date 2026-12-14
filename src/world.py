"""The game rules, with no drawing and no input: one World per mission.

main.py renders a World and turns the keyboard and mouse into a target point;
experiments/ablation_study.py runs Worlds headless with a bot. Both go through
World.step, so the game and the experiments use exactly the same logic.

Variants (for the ablation study):
    tracker        True: the commander tracks with the HMM; False: it chases raw alarms
    chase          "minimax" (alpha-beta pursuit) or "direct" (fly straight at the squad)
    strategy       "nash" (sample the Nash mixed strategy), "uniform", or an action index
    share_alarms   True: a drone that spots the squad tells the two nearest drones
                   (the commander enforces cooperation); False: selfish drones (the
                   Prisoner's Dilemma equilibrium, see ai/game_theory.py)
"""
import math
import random

import pygame

import level_design as LD
from agents import Commander, PatrolDrone, ReflexTurret, Sensor
from entities import Intel, Searchlight, Squad
from minefield import Minefield

START_AREA = pygame.Rect(1400, 2350, 200, 50)
END_AREA = pygame.Rect(1500, 0, 100, 50)
SQUAD_START = (1460, 2330)
WORLD = LD.WORLD

WALK_SPEED, RUN_SPEED = 3.2, 6.0
# difficulty changes how good the drones are, not only how many defences the LP buys:
# (speed x, sight x, reinforcement drones per corridor)
DRONE_TUNING = {"EASY": (0.8, 0.8, 1), "MEDIUM": (1.0, 1.0, 2), "HARD": (1.12, 1.15, 2)}
STAMINA_DRAIN = 0.25        # per second while running: about 4 seconds of sprint
STAMINA_REGEN = 0.12        # per second while not running


class World:
    def __init__(self, difficulty="MEDIUM", seed=None, tracker=True, chase="minimax",
                 strategy="nash", share_alarms=True):
        self.difficulty = difficulty
        self.rng = random.Random(seed)
        self.share_alarms = share_alarms
        self.tuning = DRONE_TUNING.get(difficulty, DRONE_TUNING["MEDIUM"])
        plan = LD.design_level(difficulty, START_AREA, END_AREA, seed=self.rng.randrange(1 << 30))
        self.plan = plan
        rng = random.Random(plan.rng_seed)

        self.turrets, self.minefields, self.searchlights, self.drones, self.sensors = [], [], [], [], []
        turret_specs, mine_specs, light_specs = [], [], []
        for sector, defence in sorted(plan.sectors.items()):
            cx, cy = LD.sector_center(sector)
            jx, jy = cx + rng.uniform(-110, 110), cy + rng.uniform(-110, 110)
            if defence == "turret":
                spec = (jx, jy, rng.randint(4, 6), rng.randint(30, 34))     # reach = length x points
                turret_specs.append(spec)
                self.turrets.append(ReflexTurret((jx, jy), spec[2] * spec[3], rng))
            elif defence == "mines":
                radius = rng.randint(55, 75)
                mine_specs.append((jx, jy, radius))
                self.minefields.append(Minefield(jx, jy, radius, rng))
            elif defence == "searchlight":
                for _ in range(2):
                    tower = (cx + rng.uniform(-120, 120), cy + rng.uniform(-120, 120))
                    light_specs.append(tower)
                    self.searchlights.append(Searchlight(tower, rng))
            elif defence == "drone_post":
                loop = [(cx + 150 * math.cos(a), cy + 150 * math.sin(a)) for a in (0, 1.57, 3.14, 4.71)]
                self.drones.append(PatrolDrone((cx, cy), loop, plan.channels[sector], chase=chase,
                                               speed_scale=self.tuning[0], sight_scale=self.tuning[1]))
            if sector != plan.start_sector:
                sx, sy = cx + rng.uniform(-150, 150), cy + rng.uniform(-150, 150)
                self.sensors.append(Sensor(sx, sy, plan.channels[sector]))

        LD.finish_plan(plan, START_AREA, END_AREA, turret_specs, mine_specs, light_specs, rng)
        actions = len(LD.COMMANDER_ACTIONS)
        if strategy == "uniform":
            plan.commander_choice = rng.randrange(actions)
        elif isinstance(strategy, int):
            plan.commander_choice = strategy
        self._reinforce(plan, chase)

        self.squad = Squad(SQUAD_START)
        route = plan.route or [LD.cell_of(*START_AREA.center)]
        self.intel = Intel(LD.cell_center(route[int(len(route) * 0.55)]))
        self.commander = Commander(self.sensors, self.drones, [LD.cell_of(*START_AREA.center)], rng,
                                   tracker=tracker)
        self.status = "ready"           # ready -> playing -> won / failed
        self.cause = ""
        self.time = 0.0
        self.noise = "still"
        self.stamina = 1.0
        self.replay = None
        self.spotted_count = 0

    def _reinforce(self, plan, chase):
        """Game theory: extra patrols on the corridor the commander's strategy picked."""
        names = list(LD.CORRIDORS)
        choice = plan.commander_choice
        chosen = names if choice == len(names) else [names[choice]]
        per_corridor = 1 if choice == len(names) else self.tuning[2]
        start = pygame.Vector2(START_AREA.center)
        for name in chosen:
            route = plan.corridor_routes[name]
            middle = [c for c in route[len(route) // 4: 3 * len(route) // 4]
                      if start.distance_to(LD.cell_center(c)) > 700] or route[-len(route) // 3:]
            for k in range(per_corridor):
                waypoints = [LD.cell_center(c) for c in middle[k::6]] or [LD.cell_center(middle[0])]
                self.drones.append(PatrolDrone(waypoints[0], waypoints + waypoints[-2:0:-1], "A", chase=chase,
                                               speed_scale=self.tuning[0], sight_scale=self.tuning[1]))

    # ------------------------------------------------------------------
    def start(self):
        if self.status == "ready":
            self.status = "playing"

    def max_speed(self, wants_run):
        return RUN_SPEED if wants_run and self.stamina > 0.05 else WALK_SPEED

    def step(self, target, dt):
        """Advance one frame. `target` is where the squad leader tries to go this frame
        (the caller limits it to max_speed). Returns the status."""
        if self.status != "playing":
            return self.status
        before = self.squad.leader
        self.squad.update(target)
        speed = self.squad.leader.distance_to(before)
        self.noise = "still" if speed < 0.5 else ("walk" if speed < 4.0 else "run")
        if self.noise == "run":
            self.stamina = max(0.0, self.stamina - STAMINA_DRAIN * dt)
        else:
            self.stamina = min(1.0, self.stamina + STAMINA_REGEN * dt)
        self.time += dt
        self.intel.update(self.squad)
        leader = self.squad.joints[0]

        for turret in self.turrets:
            turret.update(leader)
            if turret.check_collision_with_chain(self.squad):
                self._fail("Hit by a turret laser.")
        for light in self.searchlights:
            light.update(dt)
            if light.check_collision(self.squad):
                self._fail("Caught in a searchlight.")
        for field in self.minefields:
            if field.update(self.squad):
                self._fail("Stepped on a mine.")
        for drone in self.drones:
            if drone.update(leader, self.noise):
                self._fail("Caught by a patrol drone.")
            if drone.just_spotted:
                self.spotted_count += 1
                if self.share_alarms:
                    self._share(drone, leader)
        self.commander.update(dt, leader, self.noise)
        if END_AREA.collidepoint(leader) and self.intel.collected and self.status == "playing":
            self.status = "won"
        if self.status in ("won", "failed"):
            self.finish()
        return self.status

    def _share(self, spotter, position):
        """Cooperation the commander enforces: the spotter radios the two nearest drones."""
        others = sorted((d for d in self.drones if d is not spotter and d.mode == PatrolDrone.PATROL),
                        key=lambda d: d.points[0].distance_to(spotter.points[0]))
        for d in others[:2]:
            d.investigate(position, seconds=6)

    def _fail(self, cause):
        if self.status == "playing":
            self.status, self.cause = "failed", cause

    def finish(self):
        """Viterbi runs once, when the mission ends."""
        if self.replay is None:
            path, accuracy = self.commander.reconstruct()
            self.replay = (list(self.commander.true_cells), path, accuracy)
        return self.replay
