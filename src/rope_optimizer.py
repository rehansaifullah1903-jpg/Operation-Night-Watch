"""Base layout generator: Genetic Algorithm + Constraint Satisfaction.

Derived from the genetic algorithm in The_Annoying_Traps by abdullah-naeem-gh
(https://github.com/abdullah-naeem-gh/The_Annoying_Traps, MIT). Extended by us and
kept only as a baseline for the CSP level design (experiments/ga_baseline.py).

An individual is one level layout: a list of genes, the turrets first and
then the minefields.

    turret gene:    (x, y, length, points)   reach = length * points pixels
    minefield gene: (x, y, radius)

Constraints (checked by the fitness function):
    C1  no turret reach and no minefield touches the insertion point
    C2  no turret reach and no minefield touches the helipad
    C3  a safe path exists from the insertion point to the helipad
        (BFS on a coarse grid, see is_path_clear)

Fitness = hard constraints + difficulty objective:
    - every gene that breaks C1/C2 costs 1000, a layout without a safe path
      (C3) costs 5000, so any valid layout beats every invalid one;
    - among valid layouts the GA prefers harder levels: more of the map under
      threat (coverage) and a longer safe route (detours).
The GA stops early when the best fitness has not improved for `patience`
generations, or after `max_generations`.
"""
import random
import time
from collections import deque

import numpy as np
import pygame

ROPE_LENGTH = (3, 7)
ROPE_POINTS = (30, 35)
MINE_RADIUS = (40, 80)
EDGE = 50


class RopeOptimizer:
    def __init__(self, window_size, num_of_ropes, start_area, end_area, num_minefields=0,
                 population_size=60, elite=12, mutation_rate=0.1, max_generations=120,
                 patience=20, cell_size=40, block_factor=1.0, seed=None):
        self.window_size = window_size  # the world size: kept under this name for compatibility
        self.num_of_ropes = num_of_ropes
        self.num_minefields = num_minefields
        self.start_area = start_area
        self.end_area = end_area
        self.population_size = population_size
        self.elite = elite
        self.mutation_rate = mutation_rate
        self.max_generations = max_generations
        self.patience = patience
        self.cell_size = cell_size
        self.block_factor = block_factor  # share of a turret's reach that counts as unsafe
        self.rng = random.Random(seed)

        cols = window_size[0] // cell_size
        rows = window_size[1] // cell_size
        xs = (np.arange(cols) + 0.5) * cell_size
        ys = (np.arange(rows) + 0.5) * cell_size
        self.cell_x, self.cell_y = np.meshgrid(xs, ys)  # shape (rows, cols)
        self.start_cells = self._cells_in(start_area)
        self.end_cells = set(self._cells_in(end_area))

        self._cache = {}
        self.history = []          # (generation, best fitness, average fitness, share of valid layouts)
        self.generations_run = 0
        self.elapsed = 0.0
        self.best_path = []        # grid cells of the safe path in the best layout

    # ---------- genes ----------
    def random_rope(self):
        return (self.rng.randint(EDGE, self.window_size[0] - EDGE),
                self.rng.randint(EDGE, self.window_size[1] - 100),
                self.rng.randint(*ROPE_LENGTH),
                self.rng.randint(*ROPE_POINTS))

    def random_mine(self):
        return (self.rng.randint(EDGE, self.window_size[0] - EDGE),
                self.rng.randint(EDGE + 100, self.window_size[1] - 150),
                self.rng.randint(*MINE_RADIUS))

    def init_population(self):
        return [[self.random_rope() for _ in range(self.num_of_ropes)] +
                [self.random_mine() for _ in range(self.num_minefields)]
                for _ in range(self.population_size)]

    # ---------- constraints ----------
    @staticmethod
    def gene_reach(gene):
        if len(gene) == 4:
            x, y, length, points = gene
            return x, y, length * points
        x, y, radius = gene
        return x, y, radius

    def touches_safe_zone(self, gene):
        """C1 and C2: the gene's danger box overlaps the insertion point or helipad."""
        x, y, reach = self.gene_reach(gene)
        box = pygame.Rect(x - reach, y - reach, reach * 2, reach * 2)
        return box.colliderect(self.start_area) or box.colliderect(self.end_area)

    def blocked_grid(self, individual):
        blocked = np.zeros(self.cell_x.shape, dtype=bool)
        for gene in individual:
            x, y, reach = self.gene_reach(gene)
            if len(gene) == 4:
                reach *= self.block_factor
            blocked |= (self.cell_x - x) ** 2 + (self.cell_y - y) ** 2 <= reach ** 2
        return blocked

    def is_path_clear(self, individual, return_path=False):
        """C3: breadth-first search from the insertion point to the helipad on a
        grid of cell_size cells, avoiding cells inside a turret's reach or a minefield."""
        blocked = self.blocked_grid(individual)
        rows, cols = blocked.shape
        came_from = {}
        queue = deque()
        for cell in self.start_cells:
            if not blocked[cell]:
                came_from[cell] = None
                queue.append(cell)
        while queue:
            cell = queue.popleft()
            if cell in self.end_cells:
                if not return_path:
                    return True
                path = []
                while cell is not None:
                    path.append(cell)
                    cell = came_from[cell]
                return path[::-1]
            r, c = cell
            for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in came_from and not blocked[nr, nc]:
                    came_from[(nr, nc)] = cell
                    queue.append((nr, nc))
        return [] if return_path else False

    def evaluate(self, individual):
        """Returns (fitness, details). Details are kept for the report."""
        violations = sum(self.touches_safe_zone(g) for g in individual)
        blocked = self.blocked_grid(individual)
        path = self.is_path_clear(individual, return_path=True)
        coverage = float(blocked.mean())          # share of the map under threat
        path_len = len(path)
        score = -1000 * violations - (5000 if not path else 0)
        score += 100 * coverage + 0.5 * path_len
        return score, {"violations": violations, "path_found": bool(path),
                       "coverage": coverage, "path_len": path_len}

    def fitness(self, individual):
        key = tuple(individual)
        if key not in self._cache:
            self._cache[key] = self.evaluate(individual)[0]
        return self._cache[key]

    def is_valid(self, individual):
        details = self.evaluate(individual)[1]
        return details["violations"] == 0 and details["path_found"]

    # ---------- operators ----------
    def crossover(self, parent1, parent2):
        point = self.rng.randint(1, len(parent1) - 1) if len(parent1) > 1 else 0
        return parent1[:point] + parent2[point:], parent2[:point] + parent1[point:]

    def mutate(self, gene):
        """Nudge a gene instead of re-rolling it, so good layouts change gradually."""
        if len(gene) == 4:
            x, y, length, points = gene
            x = min(max(EDGE, x + self.rng.randint(-10, 10)), self.window_size[0] - EDGE)
            y = min(max(EDGE, y + self.rng.randint(-10, 10)), self.window_size[1] - 100)
            length = min(max(ROPE_LENGTH[0], length + self.rng.choice((-1, 0, 1))), ROPE_LENGTH[1])
            points = min(max(ROPE_POINTS[0], points + self.rng.choice((-1, 0, 1))), ROPE_POINTS[1])
            return x, y, length, points
        x, y, radius = gene
        x = min(max(EDGE, x + self.rng.randint(-20, 20)), self.window_size[0] - EDGE)
        y = min(max(EDGE + 100, y + self.rng.randint(-20, 20)), self.window_size[1] - 150)
        radius = min(max(MINE_RADIUS[0], radius + self.rng.randint(-5, 5)), MINE_RADIUS[1])
        return x, y, radius

    def _mutate_child(self, child):
        if self.rng.random() < self.mutation_rate and child:
            i = self.rng.randrange(len(child))
            child[i] = self.mutate(child[i])
        return child

    def evolve(self):
        started = time.perf_counter()
        population = self.init_population()
        best, best_score, stale = None, float("-inf"), 0
        self.history = []

        for generation in range(1, self.max_generations + 1):
            scored = sorted(population, key=self.fitness, reverse=True)
            scores = [self.fitness(ind) for ind in scored]
            valid_share = sum(score >= 0 for score in scores) / len(scores)  # invalid layouts score below -900
            self.history.append((generation, scores[0], sum(scores) / len(scores), valid_share))

            if scores[0] > best_score:
                best, best_score, stale = scored[0], scores[0], 0
            else:
                stale += 1
            if stale >= self.patience:
                break

            parents = scored[:self.elite]
            next_population = [list(ind) for ind in scored[:2]]  # elitism: keep the two best
            while len(next_population) < self.population_size:
                p1, p2 = self.rng.sample(parents, 2)
                c1, c2 = self.crossover(p1, p2)
                next_population.append(self._mutate_child(list(c1)))
                next_population.append(self._mutate_child(list(c2)))
            population = next_population[:self.population_size]

        self.generations_run = generation
        self.elapsed = time.perf_counter() - started
        self.best_score = best_score
        self.best_details = self.evaluate(best)[1]
        self.best_path = self.is_path_clear(best, return_path=True)
        self._cache.clear()
        return best

    def _cells_in(self, rect):
        inside = ((self.cell_x >= rect.left) & (self.cell_x < rect.right) &
                  (self.cell_y >= rect.top) & (self.cell_y < rect.bottom))
        cells = [tuple(int(v) for v in rc) for rc in np.argwhere(inside)]
        if not cells:  # zone smaller than a cell: use the cell holding its centre
            cells = [(int(rect.centery // self.cell_size), int(rect.centerx // self.cell_size))]
        return cells

    def cell_center(self, cell):
        r, c = cell
        return ((c + 0.5) * self.cell_size, (r + 0.5) * self.cell_size)


def generate_base_layout(world_size, num_of_ropes, num_minefields, start_area, end_area, **options):
    """Returns (turret genes, minefield genes, optimizer). The optimizer keeps the
    search stats (history, generations_run, elapsed, best_path) for debugging and the report."""
    optimizer = RopeOptimizer(world_size, num_of_ropes, start_area, end_area,
                              num_minefields=num_minefields, **options)
    best = optimizer.evolve()
    return best[:num_of_ropes], best[num_of_ropes:], optimizer


def generate_optimized_ropes(window_size, num_of_ropes, start_area, end_area):
    """Old entry point, kept for compatibility: turret genes only, no minefields."""
    ropes, _, _ = generate_base_layout(window_size, num_of_ropes, 0, start_area, end_area)
    return ropes
