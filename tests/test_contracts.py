"""Checks the hand-offs between the game's parts (see shared/contracts.md).

    python -m pytest tests -q
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np  # noqa: E402
import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((1, 1))

import level_design as LD  # noqa: E402
from agents import Commander, PatrolDrone, ReflexTurret, Sensor  # noqa: E402
from Chain import Chain  # noqa: E402
from coin import Coin  # noqa: E402
from minefield import Minefield  # noqa: E402

START = pygame.Rect(1400, 2350, 200, 50)
END = pygame.Rect(1500, 0, 100, 50)


# ---------- level design (LP + CSP + map colouring + UCS + game theory) ----------
def _plan(difficulty="MEDIUM", seed=11):
    plan = LD.design_level(difficulty, START, END, seed=seed)
    import random
    return LD.finish_plan(plan, START, END, [], [], [], random.Random(seed))


def test_lp_budget_respects_every_constraint():
    for difficulty in ("EASY", "MEDIUM", "HARD"):
        result, counts = LD.plan_budget(difficulty, 46)
        assert sum(LD.COST[k] * n for k, n in counts.items()) <= LD.BUDGET[difficulty] + 1e-9
        assert all(counts[k] <= LD.STOCK[k] for k in counts)
        assert counts["turret"] + counts["mines"] <= int(0.25 * 46)


def test_csp_placement_meets_all_constraints():
    plan = _plan()
    assert plan.sectors[plan.start_sector] == "empty" and plan.sectors[plan.end_sector] == "empty"
    for sector, value in plan.sectors.items():
        if value in LD.HEAVY:
            assert all(plan.sectors[n] not in LD.HEAVY for n in LD.sector_neighbors(sector))
    for kind, n in plan.counts.items():
        assert sum(1 for v in plan.sectors.values() if v == kind) == n


def test_alarm_channels_are_a_valid_map_colouring():
    plan = _plan()
    for sector, channel in plan.channels.items():
        for n in LD.sector_neighbors(sector, diagonal=True):
            assert plan.channels[n] != channel


def test_safest_route_and_nash_strategy():
    plan = _plan()
    assert plan.route[0] == LD.cell_of(*START.center) and plan.route[-1] == LD.cell_of(*END.center)
    assert abs(sum(plan.equilibrium.row_strategy) - 1) < 1e-6
    assert 0 <= plan.commander_choice < len(LD.COMMANDER_ACTIONS)


# ---------- agents ----------
def test_reflex_turret_rules_and_rope_interface():
    t = ReflexTurret((500, 500), 30, 5)
    assert t.choose_action("Close") == "attack" and t.choose_action("Nearby") == "ambush"
    assert len(t.points) == len(t.velocities) and hasattr(t, "is_visible")


def test_drone_chases_and_catches_a_still_squad():
    drone = PatrolDrone((400, 400), [(400, 400)])
    caught = any(drone.update((560, 440)) for _ in range(400))
    assert caught and drone.last_search is not None and drone.last_search.nodes > 0


def test_commander_belief_follows_the_squad():
    sensors = [Sensor(x, y, "A") for x in range(200, 3200, 400) for y in range(200, 2400, 400)]
    commander = Commander(sensors, [], [LD.cell_of(*START.center)])
    squad = pygame.Vector2(START.center)
    for step in range(120):                      # walk straight up the map
        squad.y -= 6
        commander.update(0.25, squad, "run")
    r, c = np.unravel_index(int(commander.belief.argmax()), commander.belief.shape)
    true_c, true_r = LD.cell_of(*squad)
    assert abs(c - true_c) + abs(r - true_r) <= 4
    path, accuracy = commander.reconstruct()
    assert len(path) == len(commander.true_cells) and accuracy > 0.3


# ---------- player side ----------
def test_squad_and_intel_attributes():
    chain = Chain((1600, 2300), 5, 20, 3.14159 / 4)
    assert len(chain.joints[0]) == 2
    coin = Coin((1650, 2300), follow_distance=20)
    assert hasattr(coin, "position") and coin.collected is False


def test_minefield_triggers_only_on_a_mine():
    field = Minefield(500, 500, 60)
    chain = Chain((0, 0), 5, 20, 3.14159 / 4)
    assert field.update(chain) is False
    chain.joints[0] = (field.mines[0].x, field.mines[0].y)
    assert field.update(chain) is True
