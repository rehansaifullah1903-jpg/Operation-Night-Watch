"""HUD for Operation Nightfall: crosshairs, minimap, compass, objective, mission screens.

Layout follows the usual modern shooter HUD: crosshair in the centre, objective
top left, minimap top right, detection status bottom left, view and controls
bottom right. Crosshair art: Kenney Crosshair Pack (CC0), in assets/ui/crosshairs.
"""
import math
import os

import pygame

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "ui", "crosshairs")

PANEL = (12, 16, 22, 190)
TEXT = (232, 236, 240)
MUTED = (150, 160, 172)
ACCENT = (90, 230, 140)
WARN = (240, 200, 60)
DANGER = (255, 70, 70)


def _font(size, bold=False):
    return pygame.font.SysFont("helveticaneue,arial", size, bold=bold)


def _tint(image, color):
    tinted = image.copy()
    tinted.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return tinted


def _panel(screen, rect, radius=8):
    surf = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(surf, PANEL, surf.get_rect(), border_radius=radius)
    pygame.draw.rect(surf, (255, 255, 255, 28), surf.get_rect(), 1, border_radius=radius)
    screen.blit(surf, rect.topleft)


class HUD:
    def __init__(self, window_size, world_size):
        self.w, self.h = window_size
        self.world_w, self.world_h = world_size
        self.images = {}
        for name in ("glow-016", "glow-052", "glow-028", "light-116"):
            path = os.path.join(ASSETS, name + ".png")
            if os.path.exists(path):
                self.images[name] = pygame.image.load(path).convert_alpha()
        self.crosshair = self._prep("glow-016", 46, TEXT)
        self.crosshair_target = self._prep("glow-052", 52, DANGER)
        self.cursor = self._prep("glow-028", 40, ACCENT)
        self.eye = self._prep("light-116", 22, TEXT)
        self.mini_rect = pygame.Rect(self.w - 196, 12, 184, 138)

    def _prep(self, name, size, color):
        if name not in self.images:
            return None
        return _tint(pygame.transform.smoothscale(self.images[name], (size, size)), color)

    # ---------- crosshair and cursor ----------
    def draw_crosshair(self, screen, on_target, danger):
        image = self.crosshair_target if on_target else self.crosshair
        center = (self.w // 2, self.h // 2)
        if image is None:  # fallback if the asset is missing
            pygame.draw.circle(screen, DANGER if on_target else TEXT, center, 3)
            return
        if danger > 0.7 and not on_target:
            image = _tint(image, (255, 150, 150))
        screen.blit(image, image.get_rect(center=center))

    def draw_cursor(self, screen):
        pos = pygame.mouse.get_pos()
        if self.cursor is None:
            pygame.draw.circle(screen, ACCENT, pos, 8, 2)
            return
        screen.blit(self.cursor, self.cursor.get_rect(center=pos))

    # ---------- detection (bottom left) ----------
    def draw_detection(self, screen, level):
        level = max(0.0, min(1.0, level))
        rect = pygame.Rect(12, self.h - 62, 230, 50)
        _panel(screen, rect)
        label = "HIDDEN" if level < 0.3 else ("SUSPICIOUS" if level < 0.7 else "DETECTED")
        color = ACCENT if level < 0.3 else (WARN if level < 0.7 else DANGER)
        x = rect.x + 12
        if self.eye:
            screen.blit(_tint(self.eye, color), (x, rect.y + 7))
            x += 28
        screen.blit(_font(15, True).render(label, True, color), (x, rect.y + 9))
        bar = pygame.Rect(rect.x + 12, rect.y + 32, rect.w - 24, 8)
        pygame.draw.rect(screen, (40, 46, 54), bar, border_radius=4)
        if level > 0:
            pygame.draw.rect(screen, color, (bar.x, bar.y, max(4, int(bar.w * level)), bar.h), border_radius=4)

    # ---------- objective (top left) ----------
    def draw_objective(self, screen, has_intel, elapsed):
        rect = pygame.Rect(12, 12, 250, 52)
        _panel(screen, rect)
        screen.blit(_font(12, True).render("OPERATION NIGHTFALL", True, MUTED), (rect.x + 12, rect.y + 8))
        text = "Reach the helipad (H)" if has_intel else "Recover the intel briefcase"
        dot = ACCENT if has_intel else WARN
        pygame.draw.circle(screen, dot, (rect.x + 17, rect.y + 34), 4)
        screen.blit(_font(16).render(text, True, TEXT), (rect.x + 28, rect.y + 25))
        timer = _font(14).render(f"{int(elapsed // 60):02d}:{int(elapsed % 60):02d}", True, MUTED)
        screen.blit(timer, (rect.right - timer.get_width() - 12, rect.y + 8))

    # ---------- view and controls (bottom right) ----------
    def draw_controls(self, screen, first_person):
        lines = (["FIRST PERSON", "WASD move  Shift run  Mouse look", "V third person   M map"]
                 if first_person else
                 ["THIRD PERSON", "Mouse steers the squad", "V first person   M map   P route"])
        rect = pygame.Rect(self.w - 232, self.h - 70, 220, 58)
        _panel(screen, rect)
        screen.blit(_font(12, True).render(lines[0], True, ACCENT), (rect.x + 12, rect.y + 8))
        screen.blit(_font(13).render(lines[1], True, MUTED), (rect.x + 12, rect.y + 24))
        screen.blit(_font(13).render(lines[2], True, MUTED), (rect.x + 12, rect.y + 39))

    # ---------- compass (top centre, first person) ----------
    def draw_compass(self, screen, heading):
        width = 220
        rect = pygame.Rect(self.w // 2 - width // 2, 12, width, 26)
        _panel(screen, rect, radius=6)
        marks = {0: "E", 90: "S", 180: "W", 270: "N", 45: "SE", 135: "SW", 225: "NW", 315: "NE"}
        deg = math.degrees(heading) % 360
        clip = screen.get_clip()
        screen.set_clip(rect)
        for a in range(0, 360, 15):
            diff = (a - deg + 180) % 360 - 180
            if abs(diff) > 80:
                continue
            x = rect.centerx + diff * (width / 160)
            if a in marks:
                label = _font(13, True).render(marks[a], True, ACCENT if marks[a] == "N" else TEXT)
                screen.blit(label, label.get_rect(center=(x, rect.centery)))
            else:
                pygame.draw.line(screen, MUTED, (x, rect.bottom - 8), (x, rect.bottom - 3))
        screen.set_clip(clip)
        pygame.draw.polygon(screen, WARN, [(rect.centerx - 5, rect.bottom), (rect.centerx + 5, rect.bottom),
                                           (rect.centerx, rect.bottom - 6)])

    # ---------- minimap (top right) ----------
    def draw_minimap(self, screen, chain, heading, ropes, drones, minefields, intel, start_area, end_area):
        r = self.mini_rect
        _panel(screen, r.inflate(8, 8))
        sx, sy = r.w / self.world_w, r.h / self.world_h

        def m(p):
            return (r.x + p[0] * sx, r.y + p[1] * sy)

        pygame.draw.rect(screen, (20, 26, 32), r)
        pygame.draw.rect(screen, (60, 140, 80), pygame.Rect(m(start_area.topleft), (max(3, start_area.w * sx), max(2, start_area.h * sy))))
        pygame.draw.circle(screen, WARN, m(end_area.center), 4, 1)
        for rope in ropes:
            pygame.draw.circle(screen, (200, 60, 60) if rope.is_active else (110, 50, 50), m(rope.anchor_pos), 1)
        for field in minefields:
            if field.revealed:
                pygame.draw.circle(screen, (200, 90, 50), m(field.center), max(2, int(field.radius * sx)), 1)
        for drone in drones:
            pygame.draw.circle(screen, (90, 190, 255), m(drone.points[0] if drone.is_active else drone.anchor_pos), 1)
        if not intel.collected:
            pygame.draw.circle(screen, WARN, m(intel.position), 3)
        head = pygame.Vector2(m(chain.joints[0]))
        fwd = pygame.Vector2(math.cos(heading), math.sin(heading))
        side = fwd.rotate(90)
        pygame.draw.polygon(screen, ACCENT, [head + fwd * 7, head - fwd * 4 + side * 4, head - fwd * 4 - side * 4])

    # ---------- start and end screens ----------
    def draw_start(self, screen, first_person):
        msg = "Click to deploy" if first_person else "Click the INSERTION pad to deploy"
        self._center_card(screen, "OPERATION NIGHTFALL", msg, ACCENT, height=96,
                          sub="Steal the intel. Reach the helipad. Stay unseen.")

    def draw_end(self, screen, won, restart_button, menu_button, elapsed):
        shade = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        screen.blit(shade, (0, 0))
        title = "INTEL SECURED" if won else "MISSION FAILED"
        sub = f"Extraction complete in {int(elapsed // 60):02d}:{int(elapsed % 60):02d}" if won else "The squad was compromised."
        self._center_card(screen, title, sub, ACCENT if won else DANGER, y=self.h // 2 - 110, height=110)
        mouse = pygame.mouse.get_pos()
        for rect, label in ((restart_button, "Play again" if won else "Retry"), (menu_button, "Main menu")):
            hover = rect.collidepoint(mouse)
            pygame.draw.rect(screen, (40, 120, 70) if hover else (30, 36, 44), rect, border_radius=8)
            pygame.draw.rect(screen, ACCENT if hover else (90, 100, 110), rect, 2, border_radius=8)
            text = _font(18, True).render(label, True, TEXT)
            screen.blit(text, text.get_rect(center=rect.center))

    def _center_card(self, screen, title, msg, color, y=None, height=90, sub=None):
        rect = pygame.Rect(0, 0, 420, height)
        rect.center = (self.w // 2, self.h // 2) if y is None else (self.w // 2, y + height // 2)
        _panel(screen, rect, radius=10)
        pygame.draw.rect(screen, color, (rect.x, rect.y, rect.w, 4), border_top_left_radius=10, border_top_right_radius=10)
        t = _font(24, True).render(title, True, color)
        screen.blit(t, t.get_rect(center=(rect.centerx, rect.y + 30)))
        m = _font(16).render(msg, True, TEXT)
        screen.blit(m, m.get_rect(center=(rect.centerx, rect.y + 60)))
        if sub:
            s = _font(13).render(sub, True, MUTED)
            screen.blit(s, s.get_rect(center=(rect.centerx, rect.y + 82)))
