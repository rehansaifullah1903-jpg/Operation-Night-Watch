"""First-person view for Operation Night Watch (pseudo-3D, raycast style).

The game world stays 2D: every object keeps its top-down position and the same
logic and collisions. This module only draws that world from the commando's
eyes and turns WASD + mouse into movement of the commando's head.

Coordinates: the world's x, y are the ground plane. "height" is how far above
the ground a point is, in the same pixel units.
"""
import math
import os
import random

import numpy as np
import pygame

import paths

TEXTURES = os.path.join(paths.ASSETS, "textures")

FOV = math.radians(70)
EYE_HEIGHT = 34
WALL_HEIGHT = 140
NEAR = 6.0
WALK_SPEED = 3.2
RUN_SPEED = 6.0
TURN_SENSITIVITY = 0.0032
GROUND_TILE = 160      # world pixels covered by one ground texture tile
FLOOR_SCALE = 2        # the ground is computed at 1/2 resolution, then scaled up
WALL_SHADES = 10


class FirstPersonView:
    def __init__(self, window_size, world_size):
        self.w, self.h = window_size
        self.world_w, self.world_h = world_size
        self.focal = (self.w / 2) / math.tan(FOV / 2)
        self.horizon = self.h // 2
        self.heading = -math.pi / 2  # facing "up" the map, towards the helipad
        self.pos = pygame.Vector2(0, 0)
        self.bob = 0.0
        rng = random.Random(42)
        self.stars = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.05, 0.9), rng.choice((1, 1, 2)))
                      for _ in range(160)]
        self.sky = self._gradient((8, 10, 22), (24, 30, 52), self.horizon)
        self.ground = self._gradient((26, 32, 30), (10, 13, 14), self.h - self.horizon)
        self._load_textures()

    def _load_textures(self):
        """CC0 textures (see assets/CREDITS.md). Falls back to flat colours if missing."""
        def load(name):
            path = os.path.join(TEXTURES, name)
            return pygame.image.load(path).convert() if os.path.exists(path) else None

        # sky: the panorama is stretched so one field of view fills the screen width
        sky = load("sky_night.png")
        self.sky_pano = None
        if sky:
            pano_w = int(self.w * 2 * math.pi / FOV)
            self.sky_pano = pygame.transform.smoothscale(sky, (pano_w, self.horizon))

        # wall: one 1-pixel column per texture x, pre-darkened at a few distance levels
        wall = load("wall_concrete.png")
        self.wall_shades = None
        if wall:
            self.wall_tex_w = wall.get_width()
            self.wall_shades = []
            for i in range(WALL_SHADES):
                level = 1.0 - i / WALL_SHADES * 0.85
                shaded = wall.copy()
                shaded.fill((int(255 * level),) * 3, special_flags=pygame.BLEND_RGB_MULT)
                self.wall_shades.append(shaded)

        # ground: texture as a numpy array plus the per-row / per-column ray tables
        ground = load("ground_rocky.png")
        self.ground_tex = pygame.surfarray.array3d(ground) if ground else None
        if self.ground_tex is not None:
            fw, fh = self.w // FLOOR_SCALE, (self.h - self.horizon) // FLOOR_SCALE
            rows = (np.arange(fh) + 0.5) * FLOOR_SCALE + 1          # pixels below the horizon
            self.floor_dist = EYE_HEIGHT * self.focal / rows         # ground distance per row
            cols = (np.arange(fw) + 0.5) * FLOOR_SCALE - self.w / 2
            self.floor_angle = np.arctan(cols / self.focal)          # ray offset per column
            self.floor_inv_cos = 1.0 / np.cos(self.floor_angle)
            fog = np.clip(1.15 - self.floor_dist / 900.0, 0.12, 1.0)  # far ground fades into the dark
            self.floor_fog = fog[None, :, None]
            self.floor_size = (fw, fh)

    # ---------- setup ----------
    def _gradient(self, top, bottom, height):
        surf = pygame.Surface((self.w, max(1, height)))
        for y in range(height):
            t = y / max(1, height - 1)
            color = [int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)]
            pygame.draw.line(surf, color, (0, y), (self.w, y))
        return surf

    def face_along(self, chain):
        """Look the way the squad was moving (used when switching into first person)."""
        head, neck = pygame.Vector2(chain.joints[0]), pygame.Vector2(chain.joints[1])
        d = head - neck
        if d.length() > 0.1:
            self.heading = math.atan2(d.y, d.x)

    # ---------- controls ----------
    def move_target(self, chain, mouse_dx, can_run=True):
        """Returns the world point the commando's head moves to this frame."""
        self.heading = (self.heading + mouse_dx * TURN_SENSITIVITY) % (2 * math.pi)
        keys = pygame.key.get_pressed()
        forward = pygame.Vector2(math.cos(self.heading), math.sin(self.heading))
        right = pygame.Vector2(-forward.y, forward.x)
        move = pygame.Vector2(0, 0)
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move += forward
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move -= forward
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move += right
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move -= right
        head = pygame.Vector2(chain.joints[0])
        if move.length() > 0:
            running = (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and can_run
            speed = RUN_SPEED if running else WALK_SPEED
            head += move.normalize() * speed
            self.bob += 0.25 if speed == WALK_SPEED else 0.4
        head.x = min(max(head.x, 10), self.world_w - 10)
        head.y = min(max(head.y, 10), self.world_h - 10)
        return head

    # ---------- projection ----------
    def _camera_space(self, point):
        rel = pygame.Vector2(point) - self.pos
        c, s = math.cos(self.heading), math.sin(self.heading)
        depth = rel.x * c + rel.y * s
        lateral = -rel.x * s + rel.y * c
        return depth, lateral

    def project(self, point, height=0.0):
        """World point (+height) -> (screen x, screen y, depth), or None if behind the eye."""
        depth, lateral = self._camera_space(point)
        if depth < NEAR:
            return None
        eye = EYE_HEIGHT + math.sin(self.bob) * 1.5
        x = self.w / 2 + lateral / depth * self.focal
        y = self.horizon + (eye - height) / depth * self.focal
        return x, y, depth

    def _scale(self, depth, size):
        return size * self.focal / depth

    def on_target(self, ropes, drones, max_range=700):
        """True when a turret or drone sits under the crosshair (for the crosshair swap)."""
        cx = self.w / 2
        for rope in ropes:
            p = self.project(rope.anchor_pos, 20)
            if p and p[2] < max_range and abs(p[0] - cx) < max(8, self._scale(p[2], 14)):
                return True
        for drone in drones:
            p = self.project(drone.points[0] if drone.is_active else drone.anchor_pos, 70)
            if p and p[2] < max_range and abs(p[0] - cx) < max(8, self._scale(p[2], 16)):
                return True
        return False

    # ---------- drawing ----------
    def draw(self, screen, chain, ropes, drones, searchlights, minefields, intel, start_area, end_area, sensors=()):
        self.pos = pygame.Vector2(chain.joints[0])
        self._draw_sky(screen)
        self._draw_ground(screen)
        self._draw_walls(screen)

        items = []  # (depth, draw function)
        self._queue_ground_rect(items, start_area, (30, 90, 50), (90, 220, 120), "INSERTION")
        self._queue_helipad(items, end_area)
        for light in searchlights:
            self._queue_searchlight(items, light)
        for field in minefields:
            if field.revealed:
                self._queue_mines(items, field)
        for rope in ropes:
            self._queue_turret(items, rope)
        for drone in drones:
            self._queue_drone(items, drone)
        for sensor in sensors:
            self._queue_sensor(items, sensor)
        if not intel.collected:
            self._queue_intel(items, intel)

        items.sort(key=lambda item: -item[0])
        for _, fn in items:
            fn(screen)
        self._draw_weapon(screen)

    def _draw_ground(self, screen):
        if self.ground_tex is None:
            screen.blit(self.ground, (0, self.horizon))
            return
        angles = self.heading + self.floor_angle                       # (fw,)
        dist = self.floor_dist[:, None] * self.floor_inv_cos[None, :]  # (fh, fw)
        wx = self.pos.x + dist * np.cos(angles)[None, :]
        wy = self.pos.y + dist * np.sin(angles)[None, :]
        size = self.ground_tex.shape[0]
        tx = ((wx / GROUND_TILE) * size).astype(np.int64) % size
        ty = ((wy / GROUND_TILE) * size).astype(np.int64) % size
        pixels = self.ground_tex[tx.T, ty.T]                            # (fw, fh, 3)
        pixels = (pixels * self.floor_fog).astype(np.uint8)
        small = pygame.surfarray.make_surface(pixels)
        screen.blit(pygame.transform.scale(small, (self.w, self.h - self.horizon)), (0, self.horizon))

    def _draw_sky(self, screen):
        if self.sky_pano is not None:
            pano_w = self.sky_pano.get_width()
            start = int((self.heading / (2 * math.pi)) * pano_w) % pano_w
            screen.blit(self.sky_pano, (-start, 0))
            if start + self.w > pano_w:  # wrap around the seam
                screen.blit(self.sky_pano, (pano_w - start, 0))
            return
        screen.blit(self.sky, (0, 0))
        for angle, elevation, size in self.stars:
            diff = (angle - self.heading + math.pi) % (2 * math.pi) - math.pi
            if abs(diff) < FOV / 2 + 0.1:
                x = self.w / 2 + math.tan(diff) * self.focal
                y = self.horizon * (1 - elevation)
                pygame.draw.circle(screen, (200, 210, 230), (int(x), int(y)), size)

    def _draw_walls(self, screen):
        """Perimeter fence of the base, found by casting one ray per strip."""
        strip = 4
        for col in range(0, self.w, strip):
            ray = self.heading + math.atan((col + strip / 2 - self.w / 2) / self.focal)
            dx, dy = math.cos(ray), math.sin(ray)
            ts = []
            if dx > 1e-6:
                ts.append(((self.world_w - self.pos.x) / dx, "x"))
            elif dx < -1e-6:
                ts.append((-self.pos.x / dx, "x"))
            if dy > 1e-6:
                ts.append(((self.world_h - self.pos.y) / dy, "y"))
            elif dy < -1e-6:
                ts.append((-self.pos.y / dy, "y"))
            if not ts:
                continue
            t, axis = min(ts)
            perp = max(NEAR, t * math.cos(ray - self.heading))
            top = self.horizon - (WALL_HEIGHT - EYE_HEIGHT) / perp * self.focal
            bottom = self.horizon + EYE_HEIGHT / perp * self.focal
            hit = self.pos.y + dy * t if axis == "x" else self.pos.x + dx * t
            if self.wall_shades is not None:
                height = int(bottom - top)
                if height <= 0:
                    continue
                level = min(WALL_SHADES - 1, int(perp / 140))
                tex_x = int((hit % 240) / 240 * self.wall_tex_w)
                column = self.wall_shades[level].subsurface((tex_x, 0, 1, self.wall_tex_w))
                if height > self.h * 3:  # very close: draw only the visible part
                    crop = self.wall_tex_w * (self.h * 3) / height
                    off = (self.wall_tex_w - crop) / 2
                    column = column.subsurface((0, int(off), 1, max(1, int(crop))))
                    top, height = self.horizon - self.h * 1.5, self.h * 3
                screen.blit(pygame.transform.scale(column, (strip, height)), (col, top))
                continue
            shade = max(0.18, min(1.0, 260 / perp))
            post = (hit % 120) < 8
            base = (70, 76, 70) if not post else (110, 116, 108)
            color = [int(c * shade) for c in base]
            pygame.draw.rect(screen, color, (col, top, strip, bottom - top))
            # razor wire along the top of the fence
            pygame.draw.rect(screen, [int(c * shade) for c in (150, 150, 140)], (col, top, strip, max(1, 3 * shade)))

    def _ground_polygon(self, points, height=0.0):
        projected = [self.project(p, height) for p in points]
        if any(p is None for p in projected):
            return None, None
        depth = sum(p[2] for p in projected) / len(projected)
        return [(p[0], p[1]) for p in projected], depth

    def _queue_ground_rect(self, items, rect, fill, edge, label):
        corners = [rect.topleft, rect.topright, rect.bottomright, rect.bottomleft]
        poly, depth = self._ground_polygon(corners)
        if poly:
            def draw(screen, poly=poly, depth=depth):
                pygame.draw.polygon(screen, fill, poly)
                pygame.draw.polygon(screen, edge, poly, 2)
            items.append((depth, draw))

    def _queue_helipad(self, items, rect):
        center = pygame.Vector2(rect.center)
        ring = [center + pygame.Vector2(70, 0).rotate(a) for a in range(0, 360, 15)]
        poly, depth = self._ground_polygon(ring)
        beacon_bottom = self.project(center, 0)
        beacon_top = self.project(center, 110)

        def draw(screen):
            if poly:
                pygame.draw.polygon(screen, (40, 44, 52), poly)
                pygame.draw.polygon(screen, (240, 200, 60), poly, 3)
            if beacon_bottom and beacon_top:
                on = (pygame.time.get_ticks() // 400) % 2
                width = max(1, int(self._scale(beacon_bottom[2], 3)))
                pygame.draw.line(screen, (90, 90, 90), beacon_bottom[:2], beacon_top[:2], width)
                pygame.draw.circle(screen, (90, 255, 120) if on else (30, 90, 40), beacon_top[:2],
                                   max(3, int(self._scale(beacon_top[2], 7))))
                if beacon_bottom[2] < 900:
                    font = pygame.font.SysFont(None, max(14, int(self._scale(beacon_bottom[2], 60))))
                    label = font.render("H", True, (235, 235, 235))
                    screen.blit(label, label.get_rect(center=(beacon_bottom[0], beacon_bottom[1])))
        p = self.project(center)
        if p:
            items.append((p[2], draw))

    def _queue_searchlight(self, items, light):
        poly, depth = self._ground_polygon(light.current_points)
        tower = getattr(light, "tower", light.position)
        tower_bottom = self.project(tower, 0)
        tower_top = self.project(tower, 160)
        if not (poly or tower_bottom):
            return

        def draw(screen):
            if poly:
                xs, ys = [p[0] for p in poly], [p[1] for p in poly]
                left, top = int(min(xs)), int(min(ys))
                w, h = int(max(xs)) - left + 2, int(max(ys)) - top + 2
                if 0 < w < 4000 and 0 < h < 4000:
                    surf = pygame.Surface((w, h), pygame.SRCALPHA)
                    pygame.draw.polygon(surf, (255, 225, 110, 110), [(x - left, y - top) for x, y in poly])
                    screen.blit(surf, (left, top))
            pool = self.project(light.position, 0)
            if tower_bottom and tower_top:
                # the tower, and a beam from its lamp down to the moving pool of light
                width = max(1, int(self._scale(tower_bottom[2], 5)))
                pygame.draw.line(screen, (70, 76, 84), tower_bottom[:2], tower_top[:2], width)
                if pool:
                    beam = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
                    spread = max(2, self._scale(pool[2], 40))
                    pygame.draw.polygon(beam, (255, 235, 150, 40), [tower_top[:2],
                                        (pool[0] - spread, pool[1]), (pool[0] + spread, pool[1])])
                    screen.blit(beam, (0, 0))
                pygame.draw.circle(screen, (255, 250, 220), tower_top[:2], max(2, int(self._scale(tower_top[2], 6))))
        depth = depth if poly else tower_bottom[2]
        items.append((depth, draw))

    def _queue_mines(self, items, field):
        for mine in field.mines:
            p = self.project(mine, 0)
            if p:
                def draw(screen, p=p):
                    on = (pygame.time.get_ticks() // 300) % 2
                    r = max(2, int(self._scale(p[2], 5)))
                    pygame.draw.ellipse(screen, (60, 60, 52), (p[0] - r * 1.6, p[1] - r * 0.6, r * 3.2, r * 1.2))
                    pygame.draw.circle(screen, (255, 60, 40) if on else (120, 30, 20), (p[0], p[1] - r * 0.3), max(1, r // 2))
                items.append((p[2], draw))

    def _queue_turret(self, items, rope):
        base = self.project(rope.anchor_pos, 0)
        top = self.project(rope.anchor_pos, 46)
        segments = []
        if rope.is_active:
            # the laser follows the trap's physics, at chest height
            for a, b in zip(rope.points, rope.points[1:]):
                pa, pb = self.project(a, 24), self.project(b, 24)
                if pa and pb:
                    segments.append((pa, pb))
        if not base and not segments:
            return

        def draw(screen):
            for pa, pb in segments:
                width = max(1, int(self._scale((pa[2] + pb[2]) / 2, 2.5)))
                pygame.draw.line(screen, (255, 40, 40), pa[:2], pb[:2], width + 2)
                pygame.draw.line(screen, (255, 200, 200), pa[:2], pb[:2], max(1, width // 2))
            if base and top:
                w = max(3, self._scale(base[2], 22))
                body = pygame.Rect(0, 0, w, base[1] - top[1])
                body.midbottom = (base[0], base[1])
                pygame.draw.rect(screen, (60, 66, 74), body)
                pygame.draw.rect(screen, (110, 118, 128), body, max(1, int(w / 10)))
                eye_r = max(2, int(w / 5))
                pygame.draw.circle(screen, (220, 30, 30), (body.centerx, body.top + eye_r * 2), eye_r)
        depth = base[2] if base else segments[0][0][2]
        items.append((depth, draw))

    def _queue_drone(self, items, drone):
        point = drone.points[0] if drone.is_active else drone.anchor_pos
        hover = 70 + math.sin(pygame.time.get_ticks() / 300 + point.x) * 6
        p = self.project(point, hover)
        g = self.project(point, 0)
        if not p:
            return

        def draw(screen):
            size = min(140, max(3, self._scale(p[2], 26)))
            if g:
                cone = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
                pygame.draw.polygon(cone, (80, 200, 255, 35), [p[:2], (g[0] - size, g[1]), (g[0] + size, g[1])])
                screen.blit(cone, (0, 0))
            pygame.draw.ellipse(screen, (35, 40, 48), (p[0] - size / 2, p[1] - size / 6, size, size / 3))
            for k in (-1, 1):
                rotor = (p[0] + k * size * 0.6, p[1] - size * 0.15)
                pygame.draw.ellipse(screen, (130, 140, 150), (rotor[0] - size * 0.3, rotor[1] - 2, size * 0.6, 4))
            on = (pygame.time.get_ticks() // 330) % 2
            pygame.draw.circle(screen, (255, 40, 40) if on else (90, 20, 20), p[:2], max(1, int(size / 10)))
            if drone.has_coin:
                pygame.draw.rect(screen, (130, 88, 44), (p[0] - size / 4, p[1] + size / 6, size / 2, size / 3))
        items.append((p[2], draw))

    SENSOR_COLORS = {"A": (255, 90, 90), "B": (90, 200, 255), "C": (255, 210, 70), "D": (170, 120, 255)}

    def _queue_sensor(self, items, sensor):
        bottom, top = self.project(sensor.pos, 0), self.project(sensor.pos, 28)
        if not (bottom and top) or bottom[2] > 900:
            return

        def draw(screen):
            width = min(8, max(1, int(self._scale(bottom[2], 3))))
            pygame.draw.line(screen, (80, 86, 94), bottom[:2], top[:2], width)
            color = self.SENSOR_COLORS.get(sensor.channel, (200, 200, 200))
            if not sensor.flash:
                color = tuple(c // 3 for c in color)
            pygame.draw.circle(screen, color, top[:2], min(9, max(2, int(self._scale(top[2], 4 if sensor.flash else 3)))))
        items.append((bottom[2], draw))

    def _queue_intel(self, items, intel):
        p = self.project(intel.position, 0)
        if not p:
            return

        def draw(screen):
            w = max(4, self._scale(p[2], 18))
            h = w * 0.7
            g = int(min(w * 1.6, 60))
            glow = pygame.Surface((g * 2, g * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 210, 60, 60), (g, g), g)
            screen.blit(glow, (p[0] - g, p[1] - h / 2 - g))
            case = pygame.Rect(0, 0, w, h)
            case.midbottom = (p[0], p[1])
            pygame.draw.rect(screen, (130, 88, 44), case)
            pygame.draw.rect(screen, (40, 28, 16), case, max(1, int(w / 12)))
        items.append((p[2], draw))

    def _draw_weapon(self, screen):
        """Rifle held at the bottom right, swaying a little while walking."""
        sway = math.sin(self.bob) * 6
        bx, by = self.w * 0.66 + sway, self.h + abs(math.cos(self.bob)) * 4
        stock = [(bx + 40, by), (bx + 150, by), (bx + 120, by - 60), (bx + 60, by - 70)]
        barrel = [(bx + 60, by - 70), (bx + 120, by - 60), (bx + 10, by - 190), (bx - 2, by - 186)]
        pygame.draw.polygon(screen, (34, 38, 32), stock)
        pygame.draw.polygon(screen, (48, 54, 46), barrel)
        pygame.draw.polygon(screen, (20, 22, 20), barrel, 2)
        pygame.draw.circle(screen, (90, 255, 120), (int(bx + 52), int(by - 120)), 3)  # sight dot
