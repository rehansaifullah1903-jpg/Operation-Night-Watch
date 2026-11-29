"""Checks the hand-offs in shared/contracts.md. Run before every PR:

    python -m pytest tests -q

If a test fails after your change, you broke a contract another member relies on.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

pygame.init()

from alert import FuzzyAlert, calculate_velocity  # noqa: E402
from Chain import Chain  # noqa: E402
from coin import Coin  # noqa: E402
from MainMenu import DifficultySettings  # noqa: E402
from rope_optimizer import RopeOptimizer  # noqa: E402
from smart_blue_tentacle import SmartBlueTentacle  # noqa: E402
from smart_verlet_rope import SmartVerletRope  # noqa: E402

WORLD = (3200, 2400)
START = pygame.Rect(1400, 2350, 200, 50)
END = pygame.Rect(1500, 0, 100, 50)


# 1. Base layout -> turrets (Member 1 -> Member 2)
def test_layout_genes_are_x_y_length_points():
    layout = RopeOptimizer(WORLD, 5, START, END).init_population()[0]
    assert len(layout) == 5
    for gene in layout:
        x, y, length, points = gene
        assert all(isinstance(v, int) for v in gene)


def test_turret_builds_from_a_layout_gene():
    x, y, length, points = RopeOptimizer(WORLD, 1, START, END).init_population()[0][0]
    turret = SmartVerletRope((x, y), points, length)
    assert hasattr(turret, "points") and hasattr(turret, "is_visible")


# 2. Enemies -> detection meter (Member 2 -> Member 3)
def test_enemies_expose_what_the_alert_reads():
    for enemy in (SmartVerletRope((100, 100), 30, 5), SmartBlueTentacle((100, 100), points=5, segment_length=40)):
        assert len(enemy.points) == len(enemy.velocities)
        assert isinstance(calculate_velocity(enemy), float)


def test_alert_accepts_both_threat_types():
    alert = FuzzyAlert()
    alert.update_danger_level([(40.0, 5.0, "rope"), (40.0, 5.0, "tentacle")])
    assert 0.0 <= alert.danger_level <= 1.0


# 3. Difficulty -> everyone (Member 3)
def test_difficulty_has_the_keys_main_reads():
    settings = DifficultySettings()
    for level in ("EASY", "MEDIUM", "HARD"):
        settings.set_difficulty(level)
        s = settings.get_settings()
        for key in ("num_slimes", "num_tentacles", "num_ropes"):
            assert isinstance(s[key], int)


# 4. Commando and intel (Member 3 -> everyone)
def test_commando_and_intel_attributes():
    chain = Chain((1600, 2300), 5, 20, 3.14159 / 4)
    assert len(chain.joints[0]) == 2
    coin = Coin((1650, 2300), follow_distance=20)
    assert hasattr(coin, "position") and coin.collected is False


# Member 1: base layout guarantees (GA + CSP)
def test_base_layout_is_valid_and_solvable():
    from rope_optimizer import generate_base_layout
    ropes, mines, opt = generate_base_layout(WORLD, 20, 4, START, END, seed=7, max_generations=15)
    assert len(ropes) == 20 and len(mines) == 4
    assert all(len(g) == 4 for g in ropes) and all(len(g) == 3 for g in mines)
    for gene in ropes + mines:
        assert not opt.touches_safe_zone(gene)          # C1, C2
    path = opt.best_path                                 # C3
    assert path and path[0] in opt.start_cells and path[-1] in opt.end_cells


def test_minefield_triggers_only_on_a_mine():
    from minefield import Minefield
    field = Minefield(500, 500, 60)
    chain = Chain((0, 0), 5, 20, 3.14159 / 4)
    assert field.update(chain) is False
    chain.joints[0] = (field.mines[0].x, field.mines[0].y)
    assert field.update(chain) is True
