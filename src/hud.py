"""HUD for Operation Night Watch: crosshairs, minimap, compass, objective, mission screens.

Layout follows the usual modern shooter HUD: crosshair in the centre, objective
top left, minimap top right, detection status bottom left, view and controls
bottom right. Crosshair art: Kenney Crosshair Pack (CC0), in assets/ui/crosshairs.
"""
import math
import os

import numpy as np
import pygame

import paths

ASSETS = os.path.join(paths.ASSETS, "ui", "crosshairs")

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
    def draw_detection(self, screen, awareness, noise="still", stamina=1.0):
        """awareness = the commander's belief mass on your area: P(it knows roughly where you are)."""
        level = max(0.0, min(1.0, awareness))
        rect = pygame.Rect(12, self.h - 62, 250, 50)
        _panel(screen, rect)
        label = "UNTRACKED" if level < 0.25 else ("TRACKED" if level < 0.6 else "LOCATED")
        color = ACCENT if level < 0.25 else (WARN if level < 0.6 else DANGER)
        x = rect.x + 12
        if self.eye:
            screen.blit(_tint(self.eye, color), (x, rect.y + 7))
            x += 28
        screen.blit(_font(15, True).render(f"{label}  {level:.0%}", True, color), (x, rect.y + 9))
        noise_color = {"still": ACCENT, "walk": WARN, "run": DANGER}[noise]
        tag = _font(11, True).render(noise.upper(), True, noise_color)
        screen.blit(tag, (rect.right - tag.get_width() - 12, rect.y + 11))
        bar = pygame.Rect(rect.x + 12, rect.y + 30, rect.w - 24, 7)
        pygame.draw.rect(screen, (40, 46, 54), bar, border_radius=4)
        if level > 0:
            pygame.draw.rect(screen, color, (bar.x, bar.y, max(4, int(bar.w * level)), bar.h), border_radius=4)
        sprint = pygame.Rect(rect.x + 12, rect.y + 40, rect.w - 24, 4)       # stamina for running
        pygame.draw.rect(screen, (40, 46, 54), sprint, border_radius=2)
        pygame.draw.rect(screen, (120, 190, 255) if stamina > 0.05 else DANGER,
                         (sprint.x, sprint.y, max(2, int(sprint.w * stamina)), sprint.h), border_radius=2)

    def draw_vignette(self, screen, level):
        level = max(0.0, min(1.0, level))
        if level < 0.05:
            return
        edge = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        for i in range(10):
            alpha = int(140 * level * (1 - i / 10))
            pygame.draw.rect(edge, (255, 30, 30, alpha), (i * 8, i * 8, self.w - i * 16, self.h - i * 16), 8)
        screen.blit(edge, (0, 0))

    def draw_banner(self, screen, text):
        label = _font(16, True).render(text, True, TEXT)
        rect = label.get_rect(midtop=(self.w // 2, 12)).inflate(24, 12)
        _panel(screen, rect, radius=6)
        screen.blit(label, label.get_rect(center=rect.center))

    # ---------- objective (top left) ----------
    def draw_objective(self, screen, has_intel, elapsed):
        rect = pygame.Rect(12, 12, 250, 52)
        _panel(screen, rect)
        screen.blit(_font(12, True).render("OPERATION NIGHT WATCH", True, MUTED), (rect.x + 12, rect.y + 8))
        text = "Reach the helipad (H)" if has_intel else "Recover the intel briefcase"
        dot = ACCENT if has_intel else WARN
        pygame.draw.circle(screen, dot, (rect.x + 17, rect.y + 34), 4)
        screen.blit(_font(16).render(text, True, TEXT), (rect.x + 28, rect.y + 25))
        timer = _font(14).render(f"{int(elapsed // 60):02d}:{int(elapsed % 60):02d}", True, MUTED)
        screen.blit(timer, (rect.right - timer.get_width() - 12, rect.y + 8))

    # ---------- view and controls (bottom right) ----------
    def draw_controls(self, screen, first_person):
        lines = (["FIRST PERSON", "WASD move  Shift run  Mouse look", "V 3rd  M map  G game  T think  I AI"]
                 if first_person else
                 ["THIRD PERSON", "Mouse steers (near = quiet walk)", "V 1st  M  P route  B belief  G  T  I"])
        rect = pygame.Rect(self.w - 252, self.h - 70, 240, 58)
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
    def draw_minimap(self, screen, chain, heading, ropes, drones, minefields, intel, start_area, end_area,
                     belief=None, sensors=()):
        r = self.mini_rect
        _panel(screen, r.inflate(8, 8))
        sx, sy = r.w / self.world_w, r.h / self.world_h

        def m(p):
            return (r.x + p[0] * sx, r.y + p[1] * sy)

        pygame.draw.rect(screen, (20, 26, 32), r)
        if belief is not None:          # where the enemy thinks you are
            peak = float(belief.max()) or 1.0
            heat = np.zeros((belief.shape[1], belief.shape[0], 4), dtype=np.uint8)
            heat[..., 0], heat[..., 1], heat[..., 2] = 255, 60, 40
            heat[..., 3] = np.clip(belief.T / peak * 170, 0, 170).astype(np.uint8)
            surf = pygame.image.frombuffer(np.ascontiguousarray(heat.transpose(1, 0, 2)).tobytes(),
                                           (belief.shape[1], belief.shape[0]), "RGBA")
            screen.blit(pygame.transform.smoothscale(surf, r.size), r.topleft)
        for sensor in sensors:
            if sensor.flash:
                pygame.draw.circle(screen, (255, 255, 255), m(sensor.pos), 2)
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
        msg = "Click or press Space to deploy"
        self._center_card(screen, "OPERATION NIGHT WATCH", msg, ACCENT, height=96,
                          sub="Steal the intel. Reach the helipad. Stay unseen.")

    def draw_end(self, screen, won, restart_button, menu_button, elapsed, replay=None, route=None, cause=""):
        shade = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 165))
        screen.blit(shade, (0, 0))
        title = "INTEL SECURED" if won else "MISSION FAILED"
        sub = f"Extraction complete in {int(elapsed // 60):02d}:{int(elapsed % 60):02d}" if won else (cause or "The squad was compromised.")
        self._center_card(screen, title, sub, ACCENT if won else DANGER, y=24, height=84)
        if replay:
            self._draw_replay(screen, replay, route)
        mouse = pygame.mouse.get_pos()
        for rect, label in ((restart_button, "Play again" if won else "Retry"), (menu_button, "Main menu")):
            hover = rect.collidepoint(mouse)
            pygame.draw.rect(screen, (40, 120, 70) if hover else (30, 36, 44), rect, border_radius=8)
            pygame.draw.rect(screen, ACCENT if hover else (90, 100, 110), rect, 2, border_radius=8)
            text = _font(18, True).render(label, True, TEXT)
            screen.blit(text, text.get_rect(center=rect.center))

    def _draw_replay(self, screen, replay, route):
        """After-action report: your real path vs. the commander's Viterbi reconstruction."""
        true_cells, viterbi_path, accuracy = replay
        panel = pygame.Rect(0, 0, 330, 222)
        panel.midtop = (self.w // 2, 118)
        _panel(screen, panel)
        screen.blit(_font(12, True).render("ENEMY RECONSTRUCTION (VITERBI)", True, MUTED), (panel.x + 12, panel.y + 8))
        acc_color = DANGER if accuracy > 0.6 else (WARN if accuracy > 0.3 else ACCENT)
        area = pygame.Rect(panel.x + 12, panel.y + 28, 240, 180)
        pygame.draw.rect(screen, (20, 26, 32), area)
        cols, rows = 40, 30

        def p(cell):
            return (area.x + (cell[0] + 0.5) * area.w / cols, area.y + (cell[1] + 0.5) * area.h / rows)
        if route and len(route) > 1:
            pygame.draw.lines(screen, (60, 90, 120), False, [p(c) for c in route], 1)
        if len(true_cells) > 1:
            pygame.draw.lines(screen, ACCENT, False, [p(c) for c in true_cells], 2)
        if len(viterbi_path) > 1:
            pygame.draw.lines(screen, DANGER, False, [p(c) for c in viterbi_path], 2)
        legend = [(ACCENT, "Your path"), (DANGER, "Viterbi guess"), ((60, 90, 120), "Safest (UCS)")]
        for i, (color, text) in enumerate(legend):
            y = area.y + 8 + i * 20
            pygame.draw.line(screen, color, (area.right + 8, y + 7), (area.right + 22, y + 7), 3)
            screen.blit(_font(11).render(text, True, TEXT), (area.right + 26, y))
        screen.blit(_font(22, True).render(f"{accuracy:.0%}", True, acc_color), (area.right + 8, area.bottom - 58))
        screen.blit(_font(11).render("of steps the enemy", True, MUTED), (area.right + 8, area.bottom - 32))
        screen.blit(_font(11).render("placed within 1 cell", True, MUTED), (area.right + 8, area.bottom - 18))

    # ---------- demo mode ----------
    def draw_minimax_tree(self, screen, stats):
        """T key during a chase: the drone's last alpha-beta decision as a small tree.
        Root = the drone's move (MAX); one child per move with its backed-up value and
        how many nodes its subtree needed. The chosen move is highlighted."""
        if not stats or not stats.root:
            return
        names = {(0, 0): "stay", (1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}
        rect = pygame.Rect(self.w - 262, 160, 250, 150)
        _panel(screen, rect)
        screen.blit(_font(12, True).render("DRONE MINIMAX (alpha-beta, depth 4)", True, ACCENT), (rect.x + 10, rect.y + 8))
        root = (rect.centerx, rect.y + 40)
        pygame.draw.circle(screen, WARN, root, 9)
        screen.blit(_font(10, True).render("MAX", True, (20, 20, 20)), (root[0] - 10, root[1] - 6))
        best = max(stats.root, key=lambda r: r[1])
        n = len(stats.root)
        for i, (move, value, nodes) in enumerate(stats.root):
            x = rect.x + 25 + i * (rect.w - 50) / max(1, n - 1)
            y = rect.y + 92
            chosen = (move, value, nodes) == best
            pygame.draw.line(screen, ACCENT if chosen else (80, 90, 100), root, (x, y - 9), 3 if chosen else 1)
            pygame.draw.circle(screen, ACCENT if chosen else (60, 70, 80), (x, y), 9)
            label = "+" if value >= 100 else f"{value:.0f}"
            t = _font(10, True).render(label, True, (15, 15, 15) if chosen else TEXT)
            screen.blit(t, t.get_rect(center=(x, y)))
            screen.blit(_font(10).render(names.get(move, str(move)), True, MUTED), (x - 13, y + 12))
            screen.blit(_font(9).render(f"{nodes}n", True, (110, 120, 130)), (x - 8, y + 24))
        foot = f"{stats.nodes} nodes searched, {stats.cutoffs} cut-offs"
        screen.blit(_font(11).render(foot, True, MUTED), (rect.x + 10, rect.bottom - 18))

    def draw_briefing(self, screen, plan, t, LD):
        """Before each mission: replay how the commander built this level."""
        screen.fill((10, 13, 18))
        screen.blit(_font(22, True).render("COMMANDER'S BRIEFING", True, TEXT), (24, 18))
        screen.blit(_font(13).render(f"{plan.difficulty.title()} - how the enemy designed this base. "
                                     "Any key to deploy.", True, MUTED), (24, 48))
        icons = {"turret": ((230, 70, 60), "T"), "mines": ((210, 120, 60), "M"),
                 "searchlight": ((240, 210, 90), "L"), "drone_post": ((90, 190, 255), "D")}
        # 1. LP budget
        box = pygame.Rect(24, 84, 230, 200)
        _panel(screen, box)
        screen.blit(_font(12, True).render("1  LINEAR PROGRAM (Simplex)", True, ACCENT), (box.x + 10, box.y + 8))
        grow = min(1.0, t / 1.2)
        top = max(plan.counts.values()) or 1
        for i, (kind, n) in enumerate(plan.counts.items()):
            y = box.y + 36 + i * 34
            screen.blit(_font(12).render(kind.replace("_", " "), True, TEXT), (box.x + 10, y))
            width = int((box.w - 110) * n / top * grow)
            pygame.draw.rect(screen, icons[kind][0], (box.x + 92, y + 2, max(2, width), 14), border_radius=3)
            screen.blit(_font(12, True).render(str(n), True, TEXT), (box.x + 98 + width, y))
        screen.blit(_font(11).render(f"threat {plan.budget_lp.objective:.1f} in {plan.budget_lp.iterations} pivots",
                                     True, MUTED), (box.x + 10, box.bottom - 24))
        # 2. CSP placement, replayed from the solver's trace
        S = 36
        grid = pygame.Rect(276, 84, 8 * S + 20, 6 * S + 46)
        _panel(screen, grid)
        trace = plan.csp_trace or []
        shown = int(max(0.0, t - 0.8) * 40)                   # 40 solver steps per second
        assign, last_undo = {}, None
        for event in trace[:shown]:
            if event[0] == "assign":
                assign[event[1]] = event[2]
            else:
                assign.pop(event[1], None)
                last_undo = event[1]
        done = shown >= len(trace)
        title = "2  CSP: MRV + AC-3" + ("" if done else f"   step {min(shown, len(trace))}/{len(trace)}")
        screen.blit(_font(12, True).render(title, True, ACCENT), (grid.x + 10, grid.y + 8))
        for (sc, sr) in [(c, r) for r in range(LD.SECTOR_ROWS) for c in range(LD.SECTOR_COLS)]:
            cell = pygame.Rect(grid.x + 10 + sc * S, grid.y + 32 + sr * S, S - 4, S - 4)
            value = assign.get((sc, sr))
            if done and value is None:
                value = plan.sectors.get((sc, sr))
            channel_shade = {"A": (40, 26, 30), "B": (24, 34, 46), "C": (44, 40, 24), "D": (34, 28, 48)}
            base = channel_shade.get(plan.channels.get((sc, sr)), (30, 36, 44)) if t > 3.0 + len(trace) / 40 \
                else (30, 36, 44)
            pygame.draw.rect(screen, base, cell, border_radius=4)
            if (sc, sr) == plan.start_sector:
                screen.blit(_font(11, True).render("IN", True, ACCENT), (cell.x + 9, cell.y + 9))
            elif (sc, sr) == plan.end_sector:
                screen.blit(_font(14, True).render("H", True, WARN), (cell.x + 10, cell.y + 7))
            elif value in icons:
                color, letter = icons[value]
                pygame.draw.circle(screen, color, cell.center, 12)
                txt = _font(13, True).render(letter, True, (15, 15, 15))
                screen.blit(txt, txt.get_rect(center=cell.center))
            if not done and (sc, sr) == last_undo:
                pygame.draw.rect(screen, DANGER, cell, 2, border_radius=4)        # a backtrack
        legend = "T turret  M mines  L light  D drone   |   tint = alarm channel"
        screen.blit(_font(10).render(legend, True, MUTED), (grid.x + 10, grid.bottom - 14))
        stats = plan.csp_stats
        for i, line in enumerate((f"CSP: {stats.assignments} assignments,", f"{stats.backtracks} backtracks, {stats.pruned} pruned")):
            screen.blit(_font(11).render(line, True, MUTED), (24, 296 + i * 16))
        # 3. Game theory
        box = pygame.Rect(24, 362, 752, 172)
        _panel(screen, box)
        screen.blit(_font(12, True).render("3  CORRIDOR GAME: Nash mixed strategy (solved with Simplex), then one draw",
                                           True, ACCENT), (box.x + 10, box.y + 8))
        if t > 1.5 + len(trace) / 40:
            strategy = plan.equilibrium.row_strategy
            for i, name in enumerate(LD.COMMANDER_ACTIONS):
                y = box.y + 36 + i * 30
                chosen = i == plan.commander_choice and t > 2.5 + len(trace) / 40
                screen.blit(_font(13, chosen).render(name, True, WARN if chosen else TEXT), (box.x + 14, y))
                w = int(420 * strategy[i])
                pygame.draw.rect(screen, WARN if chosen else (70, 120, 200), (box.x + 170, y + 2, max(2, w), 16),
                                 border_radius=3)
                screen.blit(_font(12).render(f"{strategy[i]:.2f}", True, TEXT), (box.x + 176 + w, y + 1))
            screen.blit(_font(11).render(f"Guaranteed P(detection) = {plan.equilibrium.value:.2f}. "
                                         "No pure saddle point, so the commander randomises.", True, MUTED),
                        (box.x + 14, box.bottom - 24))
        hint = _font(14, True).render("Press any key to deploy", True, ACCENT if int(t * 2) % 2 else TEXT)
        screen.blit(hint, hint.get_rect(center=(self.w // 2, self.h - 34)))

    # ---------- AI overlays ----------
    def draw_game_theory(self, screen, plan, actions, corridors):
        """G key: the corridor game. Rows = commander actions, columns = your corridor,
        entries = P(detection). Bottom: the commander's Nash mixed strategy."""
        rect = pygame.Rect(0, 0, 470, 268)
        rect.center = (self.w // 2, self.h // 2)
        _panel(screen, rect)
        screen.blit(_font(13, True).render("CORRIDOR GAME  (zero-sum, solved with Simplex)", True, ACCENT), (rect.x + 14, rect.y + 10))
        x0, y0, cw, rh = rect.x + 150, rect.y + 36, 80, 24
        for j, name in enumerate(corridors):
            screen.blit(_font(12, True).render(name, True, MUTED), (x0 + j * cw + 8, y0))
        screen.blit(_font(12, True).render("Nash p", True, MUTED), (x0 + len(corridors) * cw + 4, y0))
        strategy = plan.equilibrium.row_strategy
        for i, action in enumerate(actions):
            y = y0 + (i + 1) * rh
            chosen = i == plan.commander_choice
            screen.blit(_font(12, chosen).render(("> " if chosen else "  ") + action, True, WARN if chosen else TEXT), (rect.x + 14, y))
            for j, v in enumerate(plan.payoff[i]):
                screen.blit(_font(12).render(f"{v:.2f}", True, TEXT), (x0 + j * cw + 8, y))
            screen.blit(_font(12, True).render(f"{strategy[i]:.2f}", True, ACCENT), (x0 + len(corridors) * cw + 4, y))
        foot = f"Value of the game: P(detect) = {plan.equilibrium.value:.2f}   Your best reply: " \
               f"{corridors[max(range(len(corridors)), key=lambda j: -sum(strategy[i] * plan.payoff[i][j] for i in range(len(actions))))]}"
        screen.blit(_font(12).render(foot, True, MUTED), (rect.x + 14, rect.y + 172))
        if plan.sequential:
            value, (corridor, response) = plan.sequential
            seq = f"If you had to commit first (backward induction): best {corridor}, " \
                  f"commander answers {response}, P(detect) = {value:.2f}"
            screen.blit(_font(11).render(seq, True, MUTED), (rect.x + 14, rect.y + 194))
        screen.blit(_font(11).render("Drone alarm dilemma: Keep is each drone's dominant strategy (Nash = Keep, Keep),",
                                     True, MUTED), (rect.x + 14, rect.y + 220))
        screen.blit(_font(11).render("but Share, Share is better for both, so the commander orders drones to share.",
                                     True, MUTED), (rect.x + 14, rect.y + 238))

    def draw_ai_panel(self, screen, lines):
        """I key: live numbers from every algorithm."""
        rect = pygame.Rect(12, 74, 360, 22 + 19 * len(lines))
        _panel(screen, rect)
        for i, (name, value) in enumerate(lines):
            y = rect.y + 10 + i * 19
            screen.blit(_font(12, True).render(name, True, ACCENT), (rect.x + 12, y))
            screen.blit(_font(12).render(value, True, TEXT), (rect.x + 150, y))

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
