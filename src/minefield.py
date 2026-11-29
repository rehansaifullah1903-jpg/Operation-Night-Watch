"""Minefields placed by the base-layout GA (Member 1).

A minefield gene is (x, y, radius). Each field holds a few hidden mines. They
only show up when the commando gets close, and stepping on one ends the mission.
"""
import math
import random

import pygame

REVEAL_DISTANCE = 140   # mines become visible inside this distance of the commando
TRIGGER_DISTANCE = 12   # stepping this close to a mine sets it off


class Minefield:
    def __init__(self, x, y, radius, rng=None):
        rng = rng or random
        self.center = pygame.Vector2(x, y)
        self.radius = radius
        count = max(3, int(radius / 12))
        self.mines = []
        for _ in range(count * 4):  # rejection sampling keeps mines apart
            if len(self.mines) >= count:
                break
            angle = rng.uniform(0, 2 * math.pi)
            dist = radius * math.sqrt(rng.random())
            p = self.center + pygame.Vector2(math.cos(angle), math.sin(angle)) * dist
            if all(p.distance_to(m) > 22 for m in self.mines):
                self.mines.append(p)
        self.revealed = False

    def update(self, chain):
        """Returns True if the commando (the chain's lead joint) stepped on a mine."""
        head = pygame.Vector2(chain.joints[0])
        self.revealed = head.distance_to(self.center) < self.radius + REVEAL_DISTANCE
        return any(head.distance_to(m) < TRIGGER_DISTANCE for m in self.mines)

    def draw(self, screen, camera, show_all=False):
        if not (self.revealed or show_all):
            return
        center = camera.apply(self.center)
        pygame.draw.circle(screen, (120, 60, 40), center, int(self.radius), 1)
        blink = (pygame.time.get_ticks() // 300) % 2
        for m in self.mines:
            p = camera.apply(m)
            pygame.draw.circle(screen, (70, 70, 60), p, 6)
            pygame.draw.circle(screen, (255, 60, 40) if blink else (120, 30, 20), p, 2)
