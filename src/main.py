"""Operation Night Watch: window, input and drawing. The game rules live in world.py.

Flow: menu -> commander's briefing (watch the LP, CSP, map colouring and game theory
build your level) -> deploy -> mission -> after-action report with the Viterbi replay.

Keys: V first/third person, M full map, P safest route (UCS), B enemy belief (HMM),
      G corridor game (Nash), T think mode (A* frontiers, minimax tree), I live AI stats.
"""
import math
import os

import pygame

import paths

import level_design as LD
from agents import PatrolDrone
from audio import Audio
from entities import Camera
from first_person import FirstPersonView
from hud import HUD
from menu import Menu
from world import END_AREA, START_AREA, WORLD, World

WINDOW = (800, 600)
NIGHT_BG = (14, 18, 24)
GRID = (24, 30, 38)
CHANNEL_COLORS = {"A": (255, 90, 90), "B": (90, 200, 255), "C": (255, 210, 70), "D": (170, 120, 255)}
GROUND_TILE = 160
_ground_layer = None
ROOT = paths.ROOT


# ---------------------------------------------------------------------------
# Third-person drawing helpers
# ---------------------------------------------------------------------------
def draw_night_ground(screen, camera):
    global _ground_layer
    if _ground_layer is None:
        path = os.path.join(ROOT, "assets", "textures", "ground_rocky.png")
        _ground_layer = False
        if os.path.exists(path):
            tile = pygame.transform.smoothscale(pygame.image.load(path).convert(), (GROUND_TILE, GROUND_TILE))
            tile.fill((190, 190, 200), special_flags=pygame.BLEND_RGB_MULT)
            _ground_layer = pygame.Surface((WINDOW[0] + GROUND_TILE, WINDOW[1] + GROUND_TILE))
            for x in range(0, _ground_layer.get_width(), GROUND_TILE):
                for y in range(0, _ground_layer.get_height(), GROUND_TILE):
                    _ground_layer.blit(tile, (x, y))
    ox, oy = int(camera.offset.x) % GROUND_TILE, int(camera.offset.y) % GROUND_TILE
    if _ground_layer:
        screen.blit(_ground_layer, (-ox, -oy))
        return
    for x in range(-ox, WINDOW[0], 100):
        pygame.draw.line(screen, GRID, (x, 0), (x, WINDOW[1]))
    for y in range(-oy, WINDOW[1], 100):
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
        pygame.draw.lines(screen, color, False, [camera.apply(LD.cell_center(c)) for c in cells], width)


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


def draw_cells(screen, camera, cells, color):
    """Fill grid cells (belief map, A* frontier)."""
    overlay = pygame.Surface(WINDOW, pygame.SRCALPHA)
    for (c, r), alpha in cells:
        p = camera.apply((c * LD.CELL, r * LD.CELL))
        if -LD.CELL < p.x < WINDOW[0] and -LD.CELL < p.y < WINDOW[1]:
            overlay.fill((*color, alpha), (p.x, p.y, LD.CELL, LD.CELL))
    screen.blit(overlay, (0, 0))


def draw_belief(screen, camera, belief):
    peak = float(belief.max()) or 1.0
    cells = [((c, r), int(150 * belief[r, c] / peak)) for r in range(LD.ROWS) for c in range(LD.COLS)
             if belief[r, c] / peak > 0.04]
    draw_cells(screen, camera, cells, (255, 60, 40))


def draw_thinking(screen, camera, world):
    """T key: what the drones are thinking. A* explored cells and planned paths; the chasing
    drone's minimax choice is drawn by the HUD."""
    for drone in world.drones:
        if not drone.is_in_view(camera, WINDOW) or drone.last_plan is None:
            continue
        explored = getattr(drone.last_plan, "explored", ())
        draw_cells(screen, camera, [(c, 28) for c in explored], (80, 160, 255))
        if drone.path:
            pts = [camera.apply(drone.points[0])] + [camera.apply(p) for p in drone.path]
            if len(pts) > 1:
                pygame.draw.lines(screen, (120, 200, 255), False, pts, 2)


# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode(WINDOW)
    pygame.display.set_caption("Operation Night Watch")
    clock = pygame.time.Clock()
    camera = Camera(WINDOW, WORLD)
    menu = Menu(WINDOW)
    fp_view = FirstPersonView(WINDOW, WORLD)
    hud = HUD(WINDOW, WORLD)
    audio = Audio()

    restart_button = pygame.Rect(WINDOW[0] // 4, WINDOW[1] // 2 + 50, 150, 50)
    menu_button = pygame.Rect(WINDOW[0] * 3 // 4 - 150, WINDOW[1] // 2 + 50, 150, 50)

    def new_world():
        fp_view.heading = -math.pi / 2
        w = World(menu.difficulty)
        camera.snap(w.squad.leader)
        print(f"[{w.difficulty}] LP budget {w.plan.counts} | CSP {w.plan.csp_stats.assignments} assignments, "
              f"{w.plan.csp_stats.backtracks} backtracks | UCS route {len(w.plan.route)} cells | commander plays "
              f"'{LD.COMMANDER_ACTIONS[w.plan.commander_choice]}' "
              f"(Nash p={w.plan.equilibrium.row_strategy[w.plan.commander_choice]:.2f})")
        return w

    world = new_world()
    scene = "menu"                  # menu -> briefing -> game
    briefing_t = 0.0
    show = {"map": False, "route": False, "belief": False, "game": False, "ai": False, "think": False}
    first_person, mouse_grabbed, running = False, False, True
    was_status, prev_intel = "ready", False

    while running:
        dt = clock.get_time() / 1000.0
        screen.fill(NIGHT_BG)
        squad = world.squad

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if scene == "menu":
                if menu.handle_event(event) == "PLAY":
                    audio.play("click")
                    world, scene, briefing_t = new_world(), "briefing", 0.0
                continue
            if scene == "briefing":
                if event.type == pygame.KEYDOWN or event.type == pygame.MOUSEBUTTONDOWN:
                    scene = "game"
                continue
            if event.type == pygame.KEYDOWN:
                keys = {pygame.K_m: "map", pygame.K_p: "route", pygame.K_b: "belief", pygame.K_g: "game",
                        pygame.K_i: "ai", pygame.K_t: "think"}
                if event.key in keys:
                    show[keys[event.key]] = not show[keys[event.key]]
                if event.key == pygame.K_v:
                    first_person = not first_person
                    if first_person and world.status == "playing":
                        fp_view.face_along(squad)
                    elif first_person:
                        fp_view.heading = -math.pi / 2
                    else:
                        pygame.mouse.set_pos(camera.apply(squad.leader))
                    pygame.mouse.get_rel()
                if event.key == pygame.K_SPACE and world.status == "ready":
                    world.start()
                    pygame.mouse.get_rel()
                if event.key == pygame.K_ESCAPE:
                    scene = "menu"
            if event.type == pygame.MOUSEBUTTONDOWN:
                if world.status in ("won", "failed"):
                    if restart_button.collidepoint(event.pos):
                        audio.play("click")
                        world, briefing_t, scene = new_world(), 0.0, "briefing"
                    elif menu_button.collidepoint(event.pos):
                        audio.play("click")
                        scene = "menu"
                elif world.status == "ready":
                    world.start()
                    pygame.mouse.get_rel()
        squad = world.squad

        in_play = scene == "game" and world.status in ("ready", "playing") and not show["map"]
        want_grab = in_play and first_person
        if want_grab != mouse_grabbed:
            pygame.event.set_grab(want_grab)
            mouse_grabbed = want_grab
        pygame.mouse.set_visible(not in_play)

        if scene == "menu":
            menu.draw(screen)
            audio.ambience(False)
        elif scene == "briefing":
            briefing_t += dt
            hud.draw_briefing(screen, world.plan, briefing_t, LD)
        else:
            # ---------------- update ----------------
            camera.update(squad.leader)
            if world.status == "playing" and not show["map"]:
                if first_person:
                    target = fp_view.move_target(squad, pygame.mouse.get_rel()[0], can_run=world.stamina > 0.05)
                else:
                    # the further the cursor, the faster (75 px away = walking, 150 px = running)
                    aim = pygame.Vector2(pygame.mouse.get_pos()) + camera.offset
                    step = aim - squad.leader
                    speed = min(world.max_speed(True), step.length() / 25.0)
                    target = squad.leader + (step.normalize() * speed if step.length() > 0 else step)
                world.step(target, dt)
            audio.update(world, was_status, prev_intel)
            was_status, prev_intel = world.status, world.intel.collected

            # ---------------- draw ----------------
            if show["map"]:
                surface = pygame.Surface(WORLD)
                surface.fill(NIGHT_BG)
                origin = Camera(WORLD, WORLD)
                for obj in world.searchlights + world.turrets + world.drones:
                    obj.draw(surface, origin)
                for field in world.minefields:
                    field.draw(surface, origin, show_all=True)
                if show["route"]:
                    draw_route(surface, origin, world.plan.route, width=12)
                draw_sensors(surface, origin, world.sensors)
                squad.draw(surface, origin)
                world.intel.draw(surface, origin)
                draw_insertion(surface, START_AREA)
                draw_helipad(surface, END_AREA)
                screen.blit(pygame.transform.smoothscale(surface, WINDOW), (0, 0))
                hud.draw_banner(screen, "FULL MAP  (M to close)")
            else:
                if first_person:
                    fp_view.draw(screen, squad, world.turrets, world.drones, world.searchlights, world.minefields,
                                 world.intel, START_AREA, END_AREA, sensors=world.sensors)
                else:
                    draw_night_ground(screen, camera)
                    draw_insertion(screen, pygame.Rect(camera.apply(START_AREA.topleft), START_AREA.size))
                    draw_helipad(screen, pygame.Rect(camera.apply(END_AREA.topleft), END_AREA.size))
                    if show["belief"]:
                        draw_belief(screen, camera, world.commander.belief)
                    if show["think"]:
                        draw_thinking(screen, camera, world)
                    if show["route"]:
                        draw_route(screen, camera, world.plan.route)
                    for field in world.minefields:
                        field.draw(screen, camera)
                    draw_sensors(screen, camera, world.sensors)
                    for obj in world.searchlights + world.turrets + world.drones:
                        obj.draw(screen, camera)
                    squad.draw(screen, camera)
                    world.intel.draw(screen, camera)

                if world.status == "ready":
                    hud.draw_start(screen, first_person)
                    hud.draw_controls(screen, first_person)
                elif world.status == "playing":
                    awareness = world.commander.awareness
                    hud.draw_vignette(screen, awareness)
                    hud.draw_objective(screen, world.intel.collected, world.time)
                    heading = fp_view.heading if first_person else squad.heading()
                    hud.draw_minimap(screen, squad, heading, world.turrets, world.drones, world.minefields,
                                     world.intel, START_AREA, END_AREA, belief=world.commander.belief,
                                     sensors=world.sensors)
                    hud.draw_detection(screen, awareness, world.noise, world.stamina)
                    hud.draw_controls(screen, first_person)
                    if show["game"]:
                        hud.draw_game_theory(screen, world.plan, LD.COMMANDER_ACTIONS, list(LD.CORRIDORS))
                    if show["ai"]:
                        hud.draw_ai_panel(screen, ai_stats(world))
                    if show["think"]:
                        chasing = [d for d in world.drones if d.mode == PatrolDrone.CHASE and d.last_search]
                        if chasing:
                            hud.draw_minimax_tree(screen, chasing[0].last_search)
                    if first_person:
                        hud.draw_compass(screen, heading)
                        hud.draw_crosshair(screen, fp_view.on_target(world.turrets, world.drones), awareness)
                if world.status in ("won", "failed"):
                    hud.draw_end(screen, world.status == "won", restart_button, menu_button, world.time,
                                 replay=world.replay, route=world.plan.route, cause=world.cause)
                elif in_play and not first_person:
                    hud.draw_cursor(screen)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


def ai_stats(world):
    plan, commander = world.plan, world.commander
    chasing = [d for d in world.drones if d.mode == PatrolDrone.CHASE and d.last_search]
    planning = [d for d in world.drones if d.last_plan]
    lines = [
        ("LP budget (Simplex)", f"{plan.budget_lp.iterations} pivots, threat {plan.budget_lp.objective:.1f}"),
        ("CSP placement", f"{plan.csp_stats.assignments} assignments, {plan.csp_stats.backtracks} backtracks"),
        ("Alarm map colouring", f"4 channels, {plan.channel_stats.backtracks} backtracks"),
        ("UCS safest route", f"{len(plan.route)} cells, {plan.route_search.expanded} expanded"),
        ("Nash (commander)", " ".join(f"{p:.2f}" for p in plan.equilibrium.row_strategy)),
        ("HMM tracking", f"{len(commander.likelihoods)} steps, awareness {commander.awareness:.0%}"),
        ("Drones", f"{sum(d.mode != 'patrol' for d in world.drones)}/{len(world.drones)} hunting, "
                   f"{commander.dispatches} dispatched, {commander.alarm_responses} alarm calls"),
    ]
    if planning:
        lines.append(("A* (last plan)", f"{planning[-1].last_plan.expanded} expanded"))
    if chasing:
        s = chasing[0].last_search
        lines.append(("Minimax a-b (chase)", f"{s.nodes} nodes, {s.cutoffs} cut-offs"))
    return lines


if __name__ == "__main__":
    main()
