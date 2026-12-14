"""Operation Nightfall: main loop.

The enemy commander designs the base (LP + CSP + map colouring, see level_design.py),
picks which corridor to reinforce (game theory), tracks the squad through noisy
motion sensors (Bayes / HMM), sends goal-based drones that travel with A* and chase
with minimax + alpha-beta, and replays its Viterbi reconstruction at the end.

Keys: V first/third person, M full map, P safest route (UCS), B enemy belief map,
      G corridor game (payoff matrix + Nash strategy), I live AI statistics.
"""
import math
import os
import random

import pygame

import level_design as LD
import nightfall_skin
from agents import Commander, PatrolDrone, ReflexTurret, Sensor
from camera import Camera
from Chain import Chain
from coin import Coin
from first_person import RUN_SPEED, FirstPersonView
from hud import HUD
from MainMenu import MainMenu
from minefield import Minefield
from SlimeObstacle import SlimeObstacle
from smart_verlet_rope import SmartVerletRope

WINDOW = (800, 600)
WORLD = LD.WORLD
START_AREA = pygame.Rect(1400, 2350, 200, 50)
END_AREA = pygame.Rect(1500, 0, 100, 50)
SQUAD_START = (1460, 2330)

NIGHT_BG = (14, 18, 24)
GRID = (24, 30, 38)
TEXT = (230, 235, 240)
CHANNEL_COLORS = {"A": (255, 90, 90), "B": (90, 200, 255), "C": (255, 210, 70), "D": (170, 120, 255)}

GROUND_TILE = 160
_ground_layer = None
nightfall_skin.install_drone_skin(PatrolDrone)   # Nightfall visuals for every game object


# ---------------------------------------------------------------------------
# Level: everything the commander built, as game objects
# ---------------------------------------------------------------------------
class Level:
    def __init__(self, difficulty, seed=None):
        self.difficulty = difficulty
        self.rng = random.Random(seed)
        plan = LD.design_level(difficulty, START_AREA, END_AREA, seed=self.rng.randrange(1 << 30))
        self.plan = plan
        rng = random.Random(plan.rng_seed)

        self.turrets, self.minefields, self.searchlights, self.drones, self.sensors = [], [], [], [], []
        turret_specs, mine_specs, light_specs = [], [], []
        for sector, defence in sorted(plan.sectors.items()):
            cx, cy = LD.sector_center(sector)
            jx, jy = cx + rng.uniform(-110, 110), cy + rng.uniform(-110, 110)
            if defence == "turret":
                spec = (jx, jy, rng.randint(4, 6), rng.randint(30, 34))
                turret_specs.append(spec)
                self.turrets.append(ReflexTurret((spec[0], spec[1]), spec[3], spec[2]))
            elif defence == "mines":
                radius = rng.randint(55, 75)
                mine_specs.append((jx, jy, radius))
                self.minefields.append(Minefield(jx, jy, radius, rng))
            elif defence == "searchlight":
                for k in range(2):
                    lx, ly = cx + rng.uniform(-140, 140), cy + rng.uniform(-140, 140)
                    light_specs.append((lx, ly))
                    self.searchlights.append(SlimeObstacle((lx, ly), 30, 20))
            elif defence == "drone_post":
                loop = [(cx + 150 * math.cos(a), cy + 150 * math.sin(a)) for a in (0, 1.57, 3.14, 4.71)]
                self.drones.append(PatrolDrone((cx, cy), loop, plan.channels[sector]))
            if sector not in (plan.start_sector,):
                sx, sy = cx + rng.uniform(-150, 150), cy + rng.uniform(-150, 150)
                self.sensors.append(Sensor(sx, sy, plan.channels[sector]))

        LD.finish_plan(plan, START_AREA, END_AREA, turret_specs, mine_specs, light_specs, rng)

        # game theory: reinforce the corridor the commander's mixed strategy picked
        names = list(LD.CORRIDORS)
        choice = plan.commander_choice
        chosen = names if choice == len(names) else [names[choice]]
        per_corridor = 1 if choice == len(names) else 2
        for name in chosen:
            route = plan.corridor_routes[name]
            start = pygame.Vector2(START_AREA.center)
            middle = [c for c in route[len(route) // 4: 3 * len(route) // 4]
                      if start.distance_to(LD.cell_center(c)) > 700] or route[-len(route) // 3:]
            for k in range(per_corridor):
                waypoints = [LD.cell_center(c) for c in middle[k::6]] or [LD.cell_center(middle[0])]
                self.drones.append(PatrolDrone(waypoints[0], waypoints + waypoints[-2:0:-1], "A"))

        self.chain = Chain(SQUAD_START, 5, 20, math.pi / 4)
        route = plan.route or [LD.cell_of(*START_AREA.center)]
        self.coin = Coin(LD.cell_center(route[int(len(route) * 0.55)]), follow_distance=20)
        self.commander = Commander(self.sensors, self.drones, [LD.cell_of(*START_AREA.center)], rng)
        self.replay = None
        self.cause = ""
        print(f"[{difficulty}] LP budget {plan.counts} | CSP {plan.csp_stats.assignments} assignments, "
              f"{plan.csp_stats.backtracks} backtracks | UCS route {len(plan.route)} cells, "
              f"{plan.route_search.expanded} expanded | commander plays "
              f"'{LD.COMMANDER_ACTIONS[choice]}' (Nash p={plan.equilibrium.row_strategy[choice]:.2f})")

    def finish(self):
        """Run Viterbi once when the mission ends."""
        if self.replay is None:
            path, accuracy = self.commander.reconstruct()
            self.replay = (list(self.commander.true_cells), path, accuracy)
        return self.replay


# ---------------------------------------------------------------------------
# Drawing helpers (third person)
# ---------------------------------------------------------------------------
def _build_ground_layer():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures", "ground_rocky.png")
    if not os.path.exists(path):
        return False
    tile = pygame.transform.smoothscale(pygame.image.load(path).convert(), (GROUND_TILE, GROUND_TILE))
    tile.fill((190, 190, 200), special_flags=pygame.BLEND_RGB_MULT)
    layer = pygame.Surface((WINDOW[0] + GROUND_TILE, WINDOW[1] + GROUND_TILE))
    for x in range(0, layer.get_width(), GROUND_TILE):
        for y in range(0, layer.get_height(), GROUND_TILE):
            layer.blit(tile, (x, y))
    return layer


def draw_night_ground(screen, camera):
    global _ground_layer
    if _ground_layer is None:
        _ground_layer = _build_ground_layer()
    if _ground_layer:
        ox, oy = int(camera.offset.x) % GROUND_TILE, int(camera.offset.y) % GROUND_TILE
        screen.blit(_ground_layer, (-ox, -oy))
        return
    step = 100
    ox, oy = int(camera.offset.x) % step, int(camera.offset.y) % step
    for x in range(-ox, WINDOW[0], step):
        pygame.draw.line(screen, GRID, (x, 0), (x, WINDOW[1]))
    for y in range(-oy, WINDOW[1], step):
        pygame.draw.line(screen, GRID, (0, y), (WINDOW[0], y))


def draw_insertion(screen, rect):
    pygame.draw.rect(screen, (30, 70, 40), rect, border_radius=6)
    pygame.draw.rect(screen, (90, 220, 120), rect, 2, border_radius=6)
    label = pygame.font.SysFont(None, 22).render("INSERTION", True, (150, 255, 170))
    screen.blit(label, label.get_rect(center=rect.center))


def draw_helipad(screen, rect):
    radius = max(rect.width, rect.height) // 2 + 10
    pygame.draw.circle(screen, (40, 44, 52), rect.center, radius)
    pygame.draw.circle(screen, (240, 200, 60), rect.center, radius, 3)
    label = pygame.font.SysFont(None, 48).render("H", True, (240, 240, 240))
    screen.blit(label, label.get_rect(center=rect.center))


def draw_route(screen, camera, cells, color=(80, 200, 255), width=3):
    if len(cells) > 1:
        pygame.draw.lines(screen, color, False, [camera.apply(pygame.Vector2(LD.cell_center(c))) for c in cells], width)


def draw_sensors(screen, camera, sensors):
    for s in sensors:
        p = camera.apply(s.pos)
        if -20 < p.x < WINDOW[0] + 20 and -20 < p.y < WINDOW[1] + 20:
            color = CHANNEL_COLORS.get(s.channel, (200, 200, 200))
            pygame.draw.line(screen, (90, 96, 104), p, p + pygame.Vector2(0, -12), 2)
            light = color if s.flash else tuple(c // 3 for c in color)
            pygame.draw.circle(screen, light, p + pygame.Vector2(0, -14), 4 if s.flash else 3)
            if s.flash:
                pygame.draw.circle(screen, color, p + pygame.Vector2(0, -14), 10, 1)


def draw_belief(screen, camera, belief):
    """B key: the commander's belief P(squad in cell | sensor readings so far)."""
    peak = float(belief.max()) or 1.0
    overlay = pygame.Surface(WINDOW, pygame.SRCALPHA)
    c0, r0 = LD.cell_of(camera.offset.x, camera.offset.y)
    c1, r1 = LD.cell_of(camera.offset.x + WINDOW[0], camera.offset.y + WINDOW[1])
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            v = belief[r, c] / peak
            if v > 0.04:
                p = camera.apply(pygame.Vector2(c * LD.CELL, r * LD.CELL))
                overlay.fill((255, 60, 40, int(150 * v)), (p.x, p.y, LD.CELL, LD.CELL))
    screen.blit(overlay, (0, 0))


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode(WINDOW)
    pygame.display.set_caption("Operation Nightfall")
    clock = pygame.time.Clock()
    camera = Camera(WINDOW, WORLD)
    main_menu = MainMenu(WINDOW)
    fp_view = FirstPersonView(WINDOW, WORLD)
    hud = HUD(WINDOW, WORLD)

    restart_button = pygame.Rect(WINDOW[0] // 4, WINDOW[1] // 2 + 50, 150, 50)
    menu_button = pygame.Rect(WINDOW[0] * 3 // 4 - 150, WINDOW[1] // 2 + 50, 150, 50)

    def new_level():
        SmartVerletRope.clear_cache()
        fp_view.heading = -math.pi / 2
        return Level(main_menu.difficulty_settings.current_difficulty)

    level = new_level()
    state = {"menu": True, "started": False, "over": False, "won": False, "time": 0.0, "cause": ""}
    show = {"map": False, "route": False, "belief": False, "game": False, "ai": False}
    first_person, mouse_grabbed, noise = False, False, "still"
    running = True

    while running:
        dt = clock.get_time() / 1000.0
        screen.fill(NIGHT_BG)
        chain = level.chain

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if state["menu"]:
                action, _ = main_menu.handle_event(event)
                if action == "PLAY":
                    level = new_level()
                    state.update(menu=False, started=False, over=False, won=False, time=0.0, cause="")
                continue
            if event.type == pygame.KEYDOWN:
                keymap = {pygame.K_m: "map", pygame.K_p: "route", pygame.K_b: "belief",
                          pygame.K_g: "game", pygame.K_i: "ai"}
                if event.key in keymap:
                    show[keymap[event.key]] = not show[keymap[event.key]]
                if event.key == pygame.K_v:
                    first_person = not first_person
                    if first_person and state["started"]:
                        fp_view.face_along(chain)
                    elif first_person:
                        fp_view.heading = -math.pi / 2        # not deployed yet: face into the base
                    else:
                        pygame.mouse.set_pos(camera.apply(pygame.Vector2(chain.joints[0])))
                    pygame.mouse.get_rel()
            if event.type == pygame.MOUSEBUTTONDOWN:
                if state["over"] or state["won"]:
                    if restart_button.collidepoint(event.pos):
                        level = new_level()
                        state.update(started=False, over=False, won=False, time=0.0, cause="")
                    elif menu_button.collidepoint(event.pos):
                        state["menu"] = True
                elif not state["started"]:
                    state["started"] = True            # the squad is already on the insertion pad
                    pygame.mouse.get_rel()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and not state["started"]:
                state["started"] = True
                pygame.mouse.get_rel()
        chain = level.chain

        in_play = not state["menu"] and not state["over"] and not state["won"] and not show["map"]
        want_grab = in_play and first_person
        if want_grab != mouse_grabbed:
            pygame.event.set_grab(want_grab)
            mouse_grabbed = want_grab
        pygame.mouse.set_visible(not in_play)

        if state["menu"]:
            main_menu.draw(screen)
            pygame.display.flip()
            clock.tick(60)
            continue

        # ---------------- update ----------------
        camera.update(pygame.Vector2(chain.joints[0]))
        for obj in level.turrets + level.drones:
            obj.is_visible = obj.is_in_view(camera, WINDOW)

        if state["started"] and not state["over"] and not state["won"] and not show["map"]:
            head_before = pygame.Vector2(chain.joints[0])
            if first_person:
                target = fp_view.move_target(chain, pygame.mouse.get_rel()[0])
            else:
                # third person: the squad heads for the cursor; the further the cursor, the faster
                # (about 75 px away = walking pace, 150 px = running) so creeping quietly is possible
                aim = pygame.Vector2(pygame.mouse.get_pos()) + camera.offset
                step = aim - head_before
                speed = min(RUN_SPEED, step.length() / 25.0)
                target = head_before + (step.normalize() * speed if step.length() > 0 else step)
            state["time"] += dt
            chain.update(target)
            speed = pygame.Vector2(chain.joints[0]).distance_to(head_before)
            noise = "still" if speed < 0.5 else ("walk" if speed < 4.0 else "run")
            level.coin.update(chain)

            def fail(cause):
                if not state["over"]:
                    state["over"], state["cause"] = True, cause
                    level.cause = cause
            for turret in level.turrets:
                turret.update(target, chain.joints[-1])
                if turret.check_collision_with_chain(chain):
                    fail("Hit by a turret laser.")
            for light in level.searchlights:
                light.update(dt)
                if light.check_collision(chain):
                    fail("Caught in a searchlight.")
            for field in level.minefields:
                if field.update(chain):
                    fail("Stepped on a mine.")
            for drone in level.drones:
                if drone.update(chain.joints[0], noise):
                    fail("Caught by a patrol drone.")
            level.commander.update(dt, chain.joints[0], noise)
            if END_AREA.collidepoint(chain.joints[0]) and level.coin.collected:
                state["won"] = True
            if state["over"] or state["won"]:
                level.finish()

        # ---------------- draw ----------------
        if show["map"]:
            surface = pygame.Surface(WORLD)
            surface.fill(NIGHT_BG)
            origin = Camera(WORLD, WORLD)
            for obj in level.turrets + level.searchlights + level.drones:
                obj.draw(surface, origin)
            for field in level.minefields:
                field.draw(surface, origin, show_all=True)
            if show["route"]:
                draw_route(surface, origin, level.plan.route, width=12)
            draw_sensors(surface, origin, level.sensors)
            chain.draw(surface, origin)
            level.coin.draw(surface, origin)
            draw_insertion(surface, START_AREA)
            draw_helipad(surface, END_AREA)
            screen.blit(pygame.transform.smoothscale(surface, WINDOW), (0, 0))
            hud.draw_banner(screen, "FULL MAP  (M to close)")
        else:
            if first_person:
                fp_view.draw(screen, chain, level.turrets, level.drones, level.searchlights,
                             level.minefields, level.coin, START_AREA, END_AREA, sensors=level.sensors)
            else:
                draw_night_ground(screen, camera)
                draw_insertion(screen, pygame.Rect(camera.apply(pygame.Vector2(START_AREA.topleft)), START_AREA.size))
                draw_helipad(screen, pygame.Rect(camera.apply(pygame.Vector2(END_AREA.topleft)), END_AREA.size))
                if show["belief"]:
                    draw_belief(screen, camera, level.commander.belief)
                if show["route"]:
                    draw_route(screen, camera, level.plan.route)
                for field in level.minefields:
                    field.draw(screen, camera)
                draw_sensors(screen, camera, level.sensors)
                for obj in level.searchlights + level.turrets + level.drones:
                    obj.draw(screen, camera)
                chain.draw(screen, camera)
                level.coin.draw(screen, camera)

            if not state["started"]:
                hud.draw_start(screen, first_person)
                hud.draw_controls(screen, first_person)
            elif not state["over"] and not state["won"]:
                awareness = level.commander.awareness
                hud.draw_vignette(screen, awareness)
                hud.draw_objective(screen, level.coin.collected, state["time"])
                heading = fp_view.heading if first_person else _chain_heading(chain)
                hud.draw_minimap(screen, chain, heading, level.turrets, level.drones, level.minefields,
                                 level.coin, START_AREA, END_AREA, belief=level.commander.belief,
                                 sensors=level.sensors)
                hud.draw_detection(screen, awareness, noise)
                hud.draw_controls(screen, first_person)
                if show["game"]:
                    hud.draw_game_theory(screen, level.plan, LD.COMMANDER_ACTIONS, list(LD.CORRIDORS))
                if show["ai"]:
                    hud.draw_ai_panel(screen, ai_stats(level))
                if first_person:
                    hud.draw_compass(screen, heading)
                    hud.draw_crosshair(screen, fp_view.on_target(level.turrets, level.drones), awareness)
            if state["over"] or state["won"]:
                hud.draw_end(screen, state["won"], restart_button, menu_button, state["time"],
                             replay=level.replay, route=level.plan.route, cause=state["cause"])
            elif in_play and not first_person:
                hud.draw_cursor(screen)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


def _chain_heading(chain):
    d = pygame.Vector2(chain.joints[0]) - pygame.Vector2(chain.joints[1])
    return math.atan2(d.y, d.x) if d.length() > 0 else -math.pi / 2


def ai_stats(level):
    plan, commander = level.plan, level.commander
    chasing = [d for d in level.drones if d.mode == PatrolDrone.CHASE and d.last_search]
    planning = [d for d in level.drones if d.last_plan]
    lines = [
        ("LP budget (Simplex)", f"{plan.budget_lp.iterations} pivots, threat {plan.budget_lp.objective:.1f}"),
        ("CSP placement", f"{plan.csp_stats.assignments} assignments, {plan.csp_stats.backtracks} backtracks, "
                          f"{plan.csp_stats.pruned} pruned"),
        ("Alarm map colouring", f"4 channels, {plan.channel_stats.backtracks} backtracks"),
        ("UCS safest route", f"{len(plan.route)} cells, {plan.route_search.expanded} expanded"),
        ("Nash (commander)", " ".join(f"{p:.2f}" for p in plan.equilibrium.row_strategy)),
        ("HMM tracking", f"{len(commander.likelihoods)} steps, awareness {commander.awareness:.0%}"),
        ("Drones", f"{sum(d.mode != 'patrol' for d in level.drones)}/{len(level.drones)} hunting, "
                   f"{commander.dispatches} dispatches"),
    ]
    if planning:
        lines.append(("A* (last plan)", f"{planning[-1].last_plan.expanded} expanded"))
    if chasing:
        s = chasing[0].last_search
        lines.append(("Minimax a-b (chase)", f"{s.nodes} nodes, {s.cutoffs} cut-offs"))
    return lines


if __name__ == "__main__":
    main()
