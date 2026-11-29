"""Operation Nightfall draft skin.

Importing this module replaces the draw() methods of the existing game
objects with Nightfall visuals. Game logic, collisions and learning are not
touched, so this is a quick way to see the theme before each member builds
the real version in their own file.
"""
import math

import pygame

from alert import FuzzyAlert
from Chain import Chain
from coin import Coin
from SlimeObstacle import SlimeObstacle
from smart_blue_tentacle import SmartBlueTentacle
from smart_verlet_rope import SmartVerletRope

NIGHT_BG = (14, 18, 24)
GRID = (24, 30, 38)
TEXT = (230, 235, 240)
OLIVE = (92, 112, 58)
OLIVE_DARK = (48, 62, 30)
LASER = (255, 40, 40)
STEEL = (110, 118, 128)
STEEL_DARK = (60, 66, 74)


def _ticks():
    return pygame.time.get_ticks() / 1000.0


def _v(p):
    return pygame.Vector2(p)


# ---------- Commando (Chain) ----------
def draw_commando(self, screen, camera, color=None):
    """The chain's joints become a squad moving in single file; the leader is joint 0."""
    self.smooth_joints()
    joints = [camera.apply(_v(j)) for j in self.joints]
    for i in range(len(joints) - 1, -1, -1):
        if i % 2:
            continue  # every other joint, so the squad members don't overlap
        pos = joints[i]
        ahead = joints[i - 1] if i > 0 else pos + (pos - joints[1])
        facing = ahead - pos
        facing = facing.normalize() if facing.length() > 0 else pygame.Vector2(0, -1)
        leader = i == 0
        r = 7 if leader else 6
        side = facing.rotate(90)
        # shoulders and backpack
        pygame.draw.circle(screen, OLIVE_DARK, pos - facing * 2 + side * 5, 3)
        pygame.draw.circle(screen, OLIVE_DARK, pos - facing * 2 - side * 5, 3)
        pygame.draw.rect(screen, (55, 45, 30), (pos.x - 3, pos.y - 3, 6, 6))
        # rifle
        tip = pos + side * 4 + facing * (r + 12)
        pygame.draw.line(screen, STEEL_DARK, pos + side * 4, tip, 3)
        # helmet
        pygame.draw.circle(screen, OLIVE_DARK, pos, r + 2)
        pygame.draw.circle(screen, (70, 90, 45) if leader else OLIVE, pos, r)
        if leader:
            # night-vision goggles mark the leader you steer
            pygame.draw.circle(screen, (90, 255, 120), pos + facing * (r * 0.6), 3)


# ---------- Intel briefcase (Coin) ----------
def draw_intel(self, screen, camera):
    pos = camera.apply(self.position)
    if not self.collected:
        glow = 14 + 4 * math.sin(_ticks() * 4)
        halo = pygame.Surface((60, 60), pygame.SRCALPHA)
        pygame.draw.circle(halo, (255, 210, 60, 70), (30, 30), int(glow))
        screen.blit(halo, (pos.x - 30, pos.y - 30))
    case = pygame.Rect(0, 0, 18, 13)
    case.center = (int(pos.x), int(pos.y))
    pygame.draw.rect(screen, (40, 28, 16), case.inflate(2, 2), border_radius=2)
    pygame.draw.rect(screen, (130, 88, 44), case, border_radius=2)
    pygame.draw.rect(screen, (40, 28, 16), (case.centerx - 4, case.top - 4, 8, 5), 2)
    pygame.draw.line(screen, (230, 200, 90), (case.left + 3, case.centery), (case.right - 3, case.centery), 1)


# ---------- Searchlight (SlimeObstacle) ----------
def draw_searchlight(self, screen, camera):
    if len(self.current_points) < 3:
        return
    pts = [camera.apply(p) for p in self.current_points]
    xs, ys = [p.x for p in pts], [p.y for p in pts]
    pad = 6
    left, top = min(xs) - pad, min(ys) - pad
    w, h = int(max(xs) - left + pad), int(max(ys) - top + pad)
    if w <= 0 or h <= 0 or left > screen.get_width() or top > screen.get_height() or left + w < 0 or top + h < 0:
        return
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    local = [(p.x - left, p.y - top) for p in pts]
    flicker = int(15 * math.sin(_ticks() * 6 + self.position.x))
    pygame.draw.polygon(surf, (255, 225, 110, 95 + flicker), local)
    pygame.draw.polygon(surf, (255, 245, 200, 180), local, 2)
    screen.blit(surf, (left, top))
    pygame.draw.circle(screen, (255, 250, 220), camera.apply(self.position), 3)


# ---------- Laser turret (SmartVerletRope) ----------
def _turret_base(screen, center, aim):
    pygame.draw.circle(screen, STEEL_DARK, center, 13)
    pygame.draw.circle(screen, STEEL, center, 10)
    if aim.length() > 0:
        aim = aim.normalize()
        pygame.draw.line(screen, (30, 30, 34), center, center + aim * 18, 5)
    pygame.draw.circle(screen, (200, 30, 30), center, 3)


def draw_turret(self, screen, camera):
    base = camera.apply(self.anchor_pos)
    if not self.is_active:
        sweep = pygame.Vector2(1, 0).rotate(_ticks() * 40 + self.rope_id * 37)
        _turret_base(screen, base, sweep)
        return
    pts = [camera.apply(p) for p in self.points]
    head = pts[0]
    # laser beam that follows the rope's physics (touching it is fatal)
    if len(pts) > 1:
        glow = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        pygame.draw.lines(glow, (255, 0, 0, 70), False, pts, 7)
        screen.blit(glow, (0, 0))
        pygame.draw.lines(screen, LASER, False, pts, 2)
    _turret_base(screen, base, head - base)
    color = (255, 255, 255) if self.state == "striking" else (255, 120, 120)
    pygame.draw.circle(screen, color, head, 4)


# ---------- Patrol drone (SmartBlueTentacle) ----------
def _drone(screen, center, heading, carrying):
    t = _ticks()
    for k in range(4):
        arm = pygame.Vector2(11, 0).rotate(45 + 90 * k + heading)
        pygame.draw.line(screen, STEEL, center, center + arm, 3)
        rotor = center + arm
        pygame.draw.circle(screen, (60, 70, 80), rotor, 6, 1)
        blade = pygame.Vector2(6, 0).rotate(t * 900 + k * 45)
        pygame.draw.line(screen, (150, 160, 170), rotor - blade, rotor + blade, 1)
    pygame.draw.circle(screen, (35, 40, 48), center, 7)
    blink = (255, 40, 40) if int(t * 3) % 2 else (90, 20, 20)
    pygame.draw.circle(screen, blink, center, 2)
    if carrying:
        pygame.draw.rect(screen, (130, 88, 44), (center.x - 6, center.y + 8, 12, 8))


def draw_drone(self, screen, camera):
    if not self.is_active:
        _drone(screen, camera.apply(self.anchor_pos), 0, False)
        return
    pts = [camera.apply(p) for p in self.points]
    # scanner cone pointing along the drone's movement
    head = pts[0]
    direction = head - pts[1] if len(pts) > 1 else pygame.Vector2(0, 1)
    if direction.length() > 0:
        direction = direction.normalize()
        cone = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        tip_l = head + direction.rotate(-25) * 70
        tip_r = head + direction.rotate(25) * 70
        pygame.draw.polygon(cone, (80, 200, 255, 45), [head, tip_l, tip_r])
        screen.blit(cone, (0, 0))
    heading = math.degrees(math.atan2(direction.y, direction.x)) if direction.length() > 0 else 0
    _drone(screen, head, heading, self.has_coin)


# ---------- Detection meter (FuzzyAlert) ----------
def draw_detection(self, screen):
    level = max(0.0, min(1.0, self.danger_level))
    if level > 0:
        # red vignette at the screen edges instead of a full red wash
        w, h = screen.get_size()
        edge = pygame.Surface((w, h), pygame.SRCALPHA)
        bands = 10
        for i in range(bands):
            alpha = int(150 * level * (1 - i / bands))
            pygame.draw.rect(edge, (255, 30, 30, alpha), (i * 8, i * 8, w - i * 16, h - i * 16), 8)
        screen.blit(edge, (0, 0))
    # the meter itself is drawn by hud.HUD.draw_detection


Chain.draw = draw_commando
Coin.draw = draw_intel
SlimeObstacle.draw = draw_searchlight
SmartVerletRope.draw = draw_turret
SmartBlueTentacle.draw = draw_drone
FuzzyAlert.draw = draw_detection
