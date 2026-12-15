"""Game objects: the squad, the intel briefcase, the camera and the searchlights.

Written for Operation Night Watch. Each class draws itself and exposes the few
attributes the rest of the game reads (see shared/contracts.md).
"""
import math
import random

import pygame

WORLD = (3200, 2400)
OLIVE = (92, 112, 58)
OLIVE_DARK = (48, 62, 30)
STEEL = (110, 118, 128)
STEEL_DARK = (60, 66, 74)


def _ticks():
    return pygame.time.get_ticks() / 1000.0


# ---------------------------------------------------------------------------
class Squad:
    """Three soldiers in single file. The leader goes where it is told; every other
    joint keeps a fixed distance behind the one in front (follow-the-leader).
    joints[0] is the leader; joints 0, 2 and 4 are the soldiers, 1 and 3 the gaps
    between them (all five count for collisions)."""

    SPACING = 11

    def __init__(self, start, facing=-math.pi / 2):
        back = pygame.Vector2(math.cos(facing), math.sin(facing)) * -self.SPACING
        self.joints = [tuple(pygame.Vector2(start) + back * i) for i in range(5)]

    @property
    def leader(self):
        return pygame.Vector2(self.joints[0])

    def update(self, target):
        x = min(max(target[0], 10), WORLD[0] - 10)
        y = min(max(target[1], 10), WORLD[1] - 10)
        self.joints[0] = (x, y)
        for i in range(1, len(self.joints)):
            ahead, here = pygame.Vector2(self.joints[i - 1]), pygame.Vector2(self.joints[i])
            gap = here - ahead
            if gap.length() > 0:
                here = ahead + gap.normalize() * self.SPACING
            self.joints[i] = (here.x, here.y)

    def heading(self):
        d = pygame.Vector2(self.joints[0]) - pygame.Vector2(self.joints[1])
        return math.atan2(d.y, d.x) if d.length() > 0 else -math.pi / 2

    def draw(self, screen, camera):
        points = [camera.apply(pygame.Vector2(j)) for j in self.joints]
        for i in (4, 2, 0):
            pos = points[i]
            ahead = points[i - 1] if i > 0 else pos + (pos - points[1])
            facing = ahead - pos
            facing = facing.normalize() if facing.length() > 0 else pygame.Vector2(0, -1)
            side = facing.rotate(90)
            leader = i == 0
            r = 7 if leader else 6
            pygame.draw.circle(screen, OLIVE_DARK, pos - facing * 2 + side * 5, 3)
            pygame.draw.circle(screen, OLIVE_DARK, pos - facing * 2 - side * 5, 3)
            pygame.draw.line(screen, STEEL_DARK, pos + side * 4, pos + side * 4 + facing * (r + 12), 3)
            pygame.draw.circle(screen, OLIVE_DARK, pos, r + 2)
            pygame.draw.circle(screen, (70, 90, 45) if leader else OLIVE, pos, r)
            if leader:
                pygame.draw.circle(screen, (90, 255, 120), pos + facing * (r * 0.6), 3)


# ---------------------------------------------------------------------------
class Intel:
    """The briefcase. Picked up when the leader reaches it, then carried behind him."""

    PICKUP = 18

    def __init__(self, position):
        self.position = pygame.Vector2(position)
        self.collected = False

    def update(self, squad):
        leader = pygame.Vector2(squad.joints[0])
        if not self.collected:
            self.collected = leader.distance_to(self.position) < self.PICKUP
        else:
            behind = pygame.Vector2(squad.joints[1]) - leader
            self.position = leader + (behind.normalize() * 16 if behind.length() > 0 else pygame.Vector2(0, 16))

    def draw(self, screen, camera):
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


# ---------------------------------------------------------------------------
class Camera:
    """Follows a target smoothly and never shows outside the world."""

    def __init__(self, window_size, world_size=WORLD, smoothing=0.12):
        self.window = pygame.Vector2(window_size)
        self.world = pygame.Vector2(world_size)
        self.offset = pygame.Vector2(0, 0)
        self.smoothing = smoothing

    def update(self, target):
        goal = pygame.Vector2(target) - self.window / 2
        goal.x = min(max(goal.x, 0), max(0, self.world.x - self.window.x))
        goal.y = min(max(goal.y, 0), max(0, self.world.y - self.window.y))
        self.offset += (goal - self.offset) * self.smoothing

    def snap(self, target):
        self.smoothing, old = 1.0, self.smoothing
        self.update(target)
        self.smoothing = old

    def apply(self, point):
        return pygame.Vector2(point) - self.offset


# ---------------------------------------------------------------------------
class Searchlight:
    """A tower whose pool of light sweeps around it on an ellipse. Being inside the
    pool means being seen. `position` is the pool's centre; `current_points` its outline."""

    POOL = 42

    def __init__(self, tower, rng=None):
        rng = rng or random
        self.tower = pygame.Vector2(tower)
        self.rx, self.ry = rng.uniform(60, 120), rng.uniform(40, 90)
        self.phase = rng.uniform(0, 2 * math.pi)
        self.speed = rng.uniform(0.5, 0.9) * rng.choice((-1, 1))   # radians per second
        self.position = pygame.Vector2(tower)
        self.current_points = []
        self.update(0.0)

    @property
    def reach(self):
        return max(self.rx, self.ry) + self.POOL

    def update(self, dt):
        self.phase += self.speed * dt
        self.position = self.tower + pygame.Vector2(self.rx * math.cos(self.phase), self.ry * math.sin(self.phase))
        self.current_points = [self.position + pygame.Vector2(self.POOL, 0).rotate(a) for a in range(0, 360, 24)]

    def check_collision(self, squad):
        return pygame.Vector2(squad.joints[0]).distance_to(self.position) < self.POOL

    def draw(self, screen, camera):
        tower, pool = camera.apply(self.tower), camera.apply(self.position)
        w, h = screen.get_size()
        if not (-200 < pool.x < w + 200 and -200 < pool.y < h + 200):
            return
        light = pygame.Surface((w, h), pygame.SRCALPHA)
        direction = pool - tower
        side = direction.rotate(90).normalize() * self.POOL if direction.length() > 0 else pygame.Vector2(self.POOL, 0)
        pygame.draw.polygon(light, (255, 235, 150, 35), [tower, pool + side, pool - side])
        flicker = int(15 * math.sin(_ticks() * 6 + self.tower.x))
        pygame.draw.circle(light, (255, 225, 110, 95 + flicker), pool, self.POOL)
        screen.blit(light, (0, 0))
        pygame.draw.circle(screen, (255, 245, 200), pool, self.POOL, 2)
        pygame.draw.circle(screen, STEEL_DARK, tower, 9)
        pygame.draw.circle(screen, (255, 250, 220), tower, 4)
