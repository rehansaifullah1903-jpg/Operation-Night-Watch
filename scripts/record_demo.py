"""Record a scripted demo of the game to builds/demo.mp4 (runs headless, no window).

A "director" plays the real game loop in main.py: it picks Medium, lets the
commander's briefing play, deploys, then steers the squad along the safe route
like experiments/bot.py while switching on each overlay in turn
(B belief map, T think mode, G game theory, I statistics, V first person).

    .venv/bin/pip install imageio imageio-ffmpeg
    python scripts/record_demo.py [seed]
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import imageio.v2 as imageio  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

pygame.init()
import first_person  # noqa: E402
import level_design as LD  # noqa: E402
import main as M  # noqa: E402
import world as W  # noqa: E402

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 0          # a level the scripted run wins
OUT = os.path.join(ROOT, "builds", "demo.mp4")
cap = {"world": None, "camera": None, "fp": None, "i": 0, "end": None}

_World, _Camera, _FP = W.World, M.Camera, M.FirstPersonView


class DemoWorld(_World):
    def __init__(self, difficulty, seed=None, **kw):
        super().__init__(difficulty, seed=SEED, **kw)
        cap["world"], cap["i"] = self, 0


class DemoCamera(_Camera):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        if cap["camera"] is None:
            cap["camera"] = self


class DemoFP(_FP):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        cap["fp"] = self


M.World, M.Camera, M.FirstPersonView = DemoWorld, DemoCamera, DemoFP

frame = {"n": 0}
K = pygame
SCRIPT = {30: K.K_2, 90: K.K_RETURN, 520: K.K_RETURN, 560: K.K_SPACE, 600: K.K_b, 1000: K.K_b, 1001: K.K_t, 1500: K.K_t,
          1501: K.K_g, 1760: K.K_g, 1800: K.K_i, 2060: K.K_i, 2100: K.K_v, 2580: K.K_v, 2600: K.K_t}
FP_FRAMES = range(2100, 2580)

real_get, real_flip = pygame.event.get, pygame.display.flip
writer = None


def goal_and_threat():
    world = cap["world"]
    leader = world.squad.leader
    route = world.plan.route
    while cap["i"] < len(route) and leader.distance_to(LD.cell_center(route[cap["i"]])) < 25:
        cap["i"] += 1
    goal = pygame.Vector2(LD.cell_center(route[cap["i"]])) if cap["i"] < len(route) else pygame.Vector2(W.END_AREA.center)
    if not world.intel.collected and leader.distance_to(world.intel.position) < 160:
        goal = pygame.Vector2(world.intel.position)
    direction = goal - leader
    direction = direction.normalize() if direction.length() > 0 else pygame.Vector2()
    chasers = [d for d in world.drones if d.mode == "chase" and d.points[0].distance_to(leader) < 260]
    if chasers:
        away = sum((leader - d.points[0] for d in chasers), pygame.Vector2())
        if away.length() > 0:
            direction = (away.normalize() * 3 + direction).normalize()
    return direction, bool(chasers)


def fake_get(*a, **k):
    events = list(real_get(*a, **k))
    key = SCRIPT.get(frame["n"])
    if key:
        events.append(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
    world = cap["world"]
    if world and world.status in ("won", "failed") and cap["end"] is None:
        cap["end"] = frame["n"]
    if cap["end"] is not None and frame["n"] > cap["end"] + 330 or frame["n"] > 9000:
        events.append(pygame.event.Event(pygame.QUIT))
    return events


def fake_pos():
    world, cam = cap["world"], cap["camera"]
    if not world or not cam or world.status != "playing":
        return (400, 300)
    direction, chased = goal_and_threat()
    pace = 6.0 if chased else 3.0
    return tuple(world.squad.leader + direction * pace * 25 - cam.offset)


def fake_rel():
    world, fp = cap["world"], cap["fp"]
    if frame["n"] not in FP_FRAMES or not world or not fp:
        return (0, 0)
    direction, _ = goal_and_threat()
    want = math.atan2(direction.y, direction.x)
    diff = (want - fp.heading + math.pi) % (2 * math.pi) - math.pi
    return (int(max(-60, min(60, diff / first_person.TURN_SENSITIVITY))), 0)


class Keys:
    def __getitem__(self, k):
        return k == pygame.K_w and frame["n"] in FP_FRAMES


def fake_flip():
    global writer
    if frame["n"] % 2 == 0:
        surface = pygame.display.get_surface()
        rgb = np.transpose(pygame.surfarray.array3d(surface), (1, 0, 2))
        if writer is None:
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
            writer = imageio.get_writer(OUT, fps=30, codec="libx264", quality=8, macro_block_size=1)
        writer.append_data(rgb)
    frame["n"] += 1
    real_flip()


pygame.event.get, pygame.display.flip = fake_get, fake_flip
pygame.mouse.get_pos, pygame.mouse.get_rel = fake_pos, fake_rel
pygame.key.get_pressed = lambda: Keys()
try:
    M.main()
finally:
    if writer:
        writer.close()
world = cap["world"]
print(f"seed {SEED}: {world.status} ({world.cause or 'extracted'}) after {world.time:.0f}s of play; "
      f"{frame['n'] / 60:.0f}s recorded -> {OUT}")
