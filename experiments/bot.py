"""A playtesting bot that runs World headless (no window, no drawing).

It follows the UCS safest route, detours to the intel, and backs away from a
chasing drone. Three play styles:
    sneak  walk, and freeze while a patrolling drone is close but has not seen you
    walk   always walk
    run    sprint whenever there is stamina
Used by experiments/balance_check.py and experiments/ablation_study.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _setup  # noqa: E402,F401

import pygame  # noqa: E402

import level_design as LD  # noqa: E402
from world import END_AREA, World  # noqa: E402

FPS = 60
TIME_LIMIT = 120          # seconds


def play(world, style="sneak"):
    """Play one mission. Returns a dict with the outcome."""
    world.start()
    route = [pygame.Vector2(LD.cell_center(c)) for c in world.plan.route]
    i, frames, frozen = 0, 0, 0
    while world.status == "playing" and frames < TIME_LIMIT * FPS:
        leader = world.squad.leader
        while i < len(route) and leader.distance_to(route[i]) < 25:
            i += 1
        goal = route[i] if i < len(route) else pygame.Vector2(END_AREA.center)
        if not world.intel.collected and leader.distance_to(world.intel.position) < 160:
            goal = pygame.Vector2(world.intel.position)
        direction = goal - leader
        direction = direction.normalize() if direction.length() > 0 else pygame.Vector2()

        chasers = [d for d in world.drones if d.mode == "chase" and d.points[0].distance_to(leader) < 260]
        watchers = [d for d in world.drones if d.mode != "chase" and d.points[0].distance_to(leader) < 230]
        if chasers:                                   # evade: away from chasers, keep drifting to the goal
            away = pygame.Vector2()
            for d in chasers:
                v = leader - d.points[0]
                away += v.normalize() * (260 - v.length()) if v.length() > 0 else pygame.Vector2(1, 0)
            direction = (away.normalize() * 3 + direction) if away.length() > 0 else direction
            direction = direction.normalize() if direction.length() > 0 else direction
            speed = world.max_speed(True)             # anyone sprints when chased
        elif style == "sneak" and watchers and frozen < 4 * FPS:
            speed, frozen = 0.0, frozen + 1           # hold still and let the drone pass
        else:
            frozen = 0 if not watchers else frozen
            speed = world.max_speed(style == "run")
        world.step(leader + direction * speed, 1 / FPS)
        frames += 1
    return {"won": world.status == "won", "status": world.status, "cause": world.cause or
            ("time limit" if world.status == "playing" else ""), "seconds": round(world.time, 1),
            "intel": world.intel.collected, "spotted": world.spotted_count,
            "viterbi": world.replay[2] if world.replay else None}


def run(seed, style="sneak", difficulty="MEDIUM", **variant):
    return play(World(difficulty, seed=seed, **variant), style)
