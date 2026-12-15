"""Main menu: pick a difficulty and start the mission. Mouse or keyboard (1/2/3, Enter)."""
import math

import pygame

BG = (10, 13, 18)
TEXT = (232, 236, 240)
MUTED = (150, 160, 172)
ACCENT = (90, 230, 140)
PANEL = (20, 26, 34)

DIFFICULTIES = [
    ("EASY", "Easy", "Small budget: mines and searchlights,\nno turrets, one slower drone post"),
    ("MEDIUM", "Medium", "Turrets join the defences;\nthe commander reinforces a corridor"),
    ("HARD", "Hard", "Ten turrets, five drone posts;\nthe budget is no longer the limit"),
]


def _font(size, bold=False):
    return pygame.font.SysFont("helveticaneue,arial", size, bold=bold)


class Menu:
    def __init__(self, window_size, difficulty="MEDIUM"):
        self.w, self.h = window_size
        self.difficulty = difficulty
        card_w, gap = 236, 14
        x0 = (self.w - (3 * card_w + 2 * gap)) // 2
        self.cards = {key: pygame.Rect(x0 + i * (card_w + gap), 250, card_w, 120)
                      for i, (key, _, _) in enumerate(DIFFICULTIES)}
        self.play = pygame.Rect(0, 0, 260, 56)
        self.play.center = (self.w // 2, 430)
        self.stars = [((i * 97) % self.w, (i * 53) % 220, 1 + i % 2) for i in range(90)]

    def handle_event(self, event):
        """Returns "PLAY" when the mission should start, else None."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, rect in self.cards.items():
                if rect.collidepoint(event.pos):
                    self.difficulty = key
            if self.play.collidepoint(event.pos):
                return "PLAY"
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.difficulty = DIFFICULTIES[event.key - pygame.K_1][0]
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return "PLAY"
        return None

    def draw(self, screen):
        screen.fill(BG)
        t = pygame.time.get_ticks() / 1000.0
        for x, y, s in self.stars:
            a = 120 + int(100 * (0.5 + 0.5 * math.sin(t * 1.5 + x)))
            pygame.draw.circle(screen, (a, a, min(255, a + 20)), (x, y), s)
        title = _font(44, True).render("OPERATION NIGHT WATCH", True, TEXT)
        screen.blit(title, title.get_rect(center=(self.w // 2, 120)))
        sub = _font(16).render("Steal the intel. Reach the helipad. The commander is watching.", True, MUTED)
        screen.blit(sub, sub.get_rect(center=(self.w // 2, 165)))
        mouse = pygame.mouse.get_pos()
        for key, name, blurb in DIFFICULTIES:
            rect = self.cards[key]
            chosen, hover = key == self.difficulty, rect.collidepoint(mouse)
            pygame.draw.rect(screen, PANEL, rect, border_radius=10)
            pygame.draw.rect(screen, ACCENT if chosen else ((90, 100, 110) if hover else (45, 52, 60)), rect,
                             2, border_radius=10)
            label = _font(20, True).render(name, True, ACCENT if chosen else TEXT)
            screen.blit(label, (rect.x + 16, rect.y + 14))
            for i, line in enumerate(blurb.split("\n")):
                screen.blit(_font(12).render(line, True, MUTED), (rect.x + 14, rect.y + 48 + i * 18))
            hint = _font(11).render(str(DIFFICULTIES.index((key, name, blurb)) + 1), True, (90, 100, 110))
            screen.blit(hint, (rect.right - 18, rect.y + 10))
        hover = self.play.collidepoint(mouse)
        pygame.draw.rect(screen, (40, 120, 70) if hover else (30, 90, 55), self.play, border_radius=10)
        play = _font(20, True).render("Start mission", True, TEXT)
        screen.blit(play, play.get_rect(center=self.play.center))
        foot = _font(12).render("1/2/3 difficulty  -  Enter to start  -  in game: V view, P route, B belief, "
                                "G game theory, T think mode, I stats", True, (110, 120, 130))
        screen.blit(foot, foot.get_rect(center=(self.w // 2, self.h - 30)))
