"""The enemy commander designs the base. Each step uses one course algorithm.

1. Linear programming (Simplex)  - how many of each defence the budget buys
2. CSP (backtracking, MRV, LCV, AC-3) - which sector gets which defence
3. CSP (map colouring)          - alarm channel for every sector
4. Search (UCS)                 - the squad's safest route, for the P-key overlay
5. Game theory (zero-sum, LP)   - which corridor to reinforce with extra patrols

The result is a LevelPlan: plain data that main.py turns into game objects.
Nothing here imports pygame.
"""
import math
import random
from dataclasses import dataclass, field

from ai import csp as csp_mod
from ai import game_theory, lp, search

WORLD = (3200, 2400)
SECTOR = 400                       # 8 x 6 sectors
CELL = 80                          # fine grid for search, HMM and minimax: 40 x 30 cells
SECTOR_COLS, SECTOR_ROWS = WORLD[0] // SECTOR, WORLD[1] // SECTOR
COLS, ROWS = WORLD[0] // CELL, WORLD[1] // CELL

DEFENCES = ["empty", "turret", "mines", "searchlight", "drone_post"]
HEAVY = {"turret", "mines"}        # defences that close off most of a sector
CHANNELS = ["A", "B", "C", "D"]    # alarm radio channels (map colouring)
CORRIDORS = {"West": (0, 2), "Centre": (3, 4), "East": (5, 7)}   # sector columns
COMMANDER_ACTIONS = ["Reinforce West", "Reinforce Centre", "Reinforce East", "Spread out"]

# LP data: threat each unit adds, what it costs, and how many the stores hold
THREAT = {"turret": 6.0, "mines": 4.0, "searchlight": 3.2, "drone_post": 7.5}
COST = {"turret": 4.0, "mines": 2.5, "searchlight": 2.0, "drone_post": 5.0}
STOCK = {"turret": 10, "mines": 6, "searchlight": 8, "drone_post": 5}
BUDGET = {"EASY": 36.0, "MEDIUM": 70.0, "HARD": 92.0}


@dataclass
class LevelPlan:
    difficulty: str
    start_sector: tuple
    end_sector: tuple
    budget_lp: object                   # LPResult for the defence budget
    counts: dict                        # defence -> number of sectors
    sectors: dict                       # (sc, sr) -> defence
    csp_stats: object
    csp_trace: list                     # ("assign", sector, value) / ("undo", sector) events, for the briefing
    channels: dict                      # (sc, sr) -> alarm channel
    channel_stats: object
    danger: dict                        # fine cell -> extra path cost
    route: list                         # UCS safest route (fine cells)
    route_search: object                # SearchResult
    corridor_routes: dict               # corridor -> fine-cell route
    payoff: list                        # commander actions x corridors, P(detection)
    equilibrium: object                 # ZeroSumSolution
    dominance_log: list
    commander_choice: int               # index into COMMANDER_ACTIONS
    rng_seed: int
    notes: list = field(default_factory=list)
    sequential: tuple = None            # (P(detection), plan) if the squad had to commit first


# ---------- geometry helpers ----------
def sector_of(x, y):
    return int(x // SECTOR), int(y // SECTOR)


def cell_of(x, y):
    return min(COLS - 1, max(0, int(x // CELL))), min(ROWS - 1, max(0, int(y // CELL)))


def cell_center(cell):
    return (cell[0] + 0.5) * CELL, (cell[1] + 0.5) * CELL


def sector_center(sector):
    return (sector[0] + 0.5) * SECTOR, (sector[1] + 0.5) * SECTOR


def sector_neighbors(sector, diagonal=False):
    c, r = sector
    steps = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        steps += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    for dc, dr in steps:
        n = (c + dc, r + dr)
        if 0 <= n[0] < SECTOR_COLS and 0 <= n[1] < SECTOR_ROWS:
            yield n


# ---------- 1. Linear programming: the defence budget ----------
def plan_budget(difficulty, free_sectors):
    """maximise total threat  s.t.  cost <= budget,  stock limits,
    heavy defences (turret + mines) <= 25% of free sectors (they may not touch),
    all defences <= 70% of free sectors."""
    kinds = list(THREAT)
    c = [THREAT[k] for k in kinds]
    A, b = [[COST[k] for k in kinds]], [BUDGET[difficulty]]
    for i, k in enumerate(kinds):
        A.append([1.0 if j == i else 0.0 for j in range(len(kinds))])
        b.append(STOCK[k])
    A.append([1.0 if k in HEAVY else 0.0 for k in kinds])
    b.append(math.floor(0.25 * free_sectors))
    A.append([1.0] * len(kinds))
    b.append(math.floor(0.7 * free_sectors))
    result = lp.simplex(c, A, b)
    counts = {k: int(math.floor(result.x[i] + 1e-9)) for i, k in enumerate(kinds)}
    # spend what rounding down left over, best threat-per-cost first, without breaking a constraint
    left = BUDGET[difficulty] - sum(COST[k] * n for k, n in counts.items())
    for k in sorted(kinds, key=lambda k: -THREAT[k] / COST[k]):
        while (COST[k] <= left and counts[k] < STOCK[k]
               and sum(counts.values()) < b[-1]
               and (k not in HEAVY or sum(counts[h] for h in HEAVY) < b[-2])):
            counts[k] += 1
            left -= COST[k]
    return result, counts


# ---------- 2. CSP: placing defences in sectors ----------
def plan_sectors(counts, start_sector, end_sector, seed, mrv=True, lcv=False, inference="mac", max_assignments=20000,
                 trace=None):
    """MRV + AC-3. LCV is off here: it prefers 'empty' (the value that rules out the least), which
    fights the count constraints and caused late failures (see experiments/csp_heuristics.py)."""
    variables = [(c, r) for r in range(SECTOR_ROWS) for c in range(SECTOR_COLS)]
    near_start = set(sector_neighbors(start_sector)) | {start_sector}

    def unary(sector, value):
        if sector in (start_sector, end_sector):
            return value == "empty"                 # safe insertion point and helipad
        if sector in near_start:
            return value == "empty"                 # a fair first step: nothing next to the insertion point
        return True

    def binary(A, a, B, b):
        return not (a in HEAVY and b in HEAVY)      # heavy sectors never touch: always a way round

    def solvable(assignment):
        open_sectors = {s for s, v in assignment.items() if v not in HEAVY}
        problem = search.GridProblem(SECTOR_COLS, SECTOR_ROWS, start_sector, end_sector,
                                     blocked=set(variables) - open_sectors)
        return search.breadth_first_search(problem).found

    neighbors = {s: list(sector_neighbors(s)) for s in variables}
    limits = {k: (n, n) for k, n in counts.items()}
    problem = csp_mod.CSP(variables, {s: list(DEFENCES) for s in variables}, neighbors, binary,
                          count_limits=limits, global_check=solvable, unary=unary)
    return csp_mod.backtracking_search(problem, mrv=mrv, lcv=lcv, inference=inference, seed=seed,
                                       max_assignments=max_assignments, trace=trace)


# ---------- 3. CSP: alarm channels (map colouring) ----------
def plan_channels(seed):
    """Sectors that touch, including diagonally, need different radio channels so an
    alarm can be traced to one sector. This 'king's graph' needs exactly 4 colours."""
    regions = [(c, r) for r in range(SECTOR_ROWS) for c in range(SECTOR_COLS)]
    borders = {tuple(sorted((s, n))) for s in regions for n in sector_neighbors(s, diagonal=True)}
    problem = csp_mod.map_coloring_csp(regions, sorted(borders), CHANNELS)
    return csp_mod.backtracking_search(problem, inference="mac", seed=seed)


# ---------- 4. Danger map and safest route (UCS) ----------
def danger_map(sectors, turret_specs, mine_specs, light_specs, drone_posts=()):
    danger = {}

    def add(x, y, radius, amount):
        c0, r0 = cell_of(x - radius, y - radius)
        c1, r1 = cell_of(x + radius, y + radius)
        for c in range(c0, c1 + 1):
            for r in range(r0, r1 + 1):
                cx, cy = cell_center((c, r))
                d = math.hypot(cx - x, cy - y)
                if d <= radius:
                    danger[(c, r)] = danger.get((c, r), 0.0) + amount * (1 - d / (radius + 1))

    for x, y, length, points in turret_specs:
        add(x, y, length * points, 12.0)
    for x, y, radius in mine_specs:
        add(x, y, radius + 40, 25.0)
    for x, y in light_specs:
        add(x, y, 170, 8.0)                          # a searchlight sweeps up to ~160 px round its tower
    for x, y in drone_posts:
        add(x, y, 260, 6.0)
    return danger


def safest_route(start, goal, danger):
    problem = search.GridProblem(COLS, ROWS, start, goal, extra_cost=danger)
    return search.uniform_cost_search(problem)


# ---------- 5. Game theory: which corridor to reinforce ----------
def corridor_game(start_cell, end_cell, danger):
    """Rows: commander actions. Columns: the squad's corridor. Entry: P(detection)."""
    routes, risks = {}, {}
    for name, (c0, c1) in CORRIDORS.items():
        mid = (((c0 + c1 + 1) * SECTOR // 2) // CELL, ROWS // 2)
        leg1 = safest_route(start_cell, mid, danger)
        leg2 = safest_route(mid, end_cell, danger)
        path = leg1.path + leg2.path[1:]
        routes[name] = path
        risks[name] = sum(danger.get(cell, 0.0) for cell in path) + 0.15 * len(path)
    names = list(CORRIDORS)
    base = {n: 1 - math.exp(-risks[n] / 60.0) for n in names}
    payoff = []
    for action in range(len(COMMANDER_ACTIONS)):
        row = []
        for j, n in enumerate(names):
            if action == j:
                p = base[n] + 0.55 * (1 - base[n])         # the reinforced corridor
            elif action == len(names):
                p = base[n] + 0.2 * (1 - base[n])          # spread thinly everywhere
            else:
                p = base[n]
            row.append(round(p, 4))
        payoff.append(row)
    return routes, payoff


# ---------- everything together ----------
def design_level(difficulty, start_area, end_area, seed=None):
    rng = random.Random(seed)
    seed = rng.randrange(1 << 30) if seed is None else seed
    start_sector = sector_of(*start_area.center) if hasattr(start_area, "center") else sector_of(*start_area)
    end_sector = sector_of(*end_area.center) if hasattr(end_area, "center") else sector_of(*end_area)
    start_sector = (start_sector[0], min(start_sector[1], SECTOR_ROWS - 1))
    free = SECTOR_COLS * SECTOR_ROWS - 2

    budget_result, counts = plan_budget(difficulty, free)
    notes = []
    trace = []
    for attempt in range(4):                          # a different value order if one seed gets stuck
        trace.clear()
        sectors, csp_stats = plan_sectors(counts, start_sector, end_sector, seed + attempt, trace=trace)
        if sectors is not None:
            break
        notes.append(f"CSP attempt {attempt + 1} hit its limit; retrying with a new value order")
    if sectors is None:                               # keep the game playable no matter what
        notes.append("CSP found no placement; fell back to an empty base")
        sectors = {(c, r): "empty" for r in range(SECTOR_ROWS) for c in range(SECTOR_COLS)}
    channels, channel_stats = plan_channels(seed)

    return LevelPlan(difficulty, start_sector, end_sector, budget_result, counts, sectors, csp_stats, list(trace),
                     channels, channel_stats, {}, [], None, {}, [], None, [], 0, seed, notes)


def finish_plan(plan, start_area, end_area, turret_specs, mine_specs, light_specs, rng):
    """After main.py has placed the concrete objects: danger map, UCS route and corridor game."""
    drone_posts = [sector_center(s) for s, v in plan.sectors.items() if v == "drone_post"]
    plan.danger = danger_map(plan.sectors, turret_specs, mine_specs, light_specs, drone_posts)
    start_cell, end_cell = cell_of(*start_area.center), cell_of(*end_area.center)
    plan.route_search = safest_route(start_cell, end_cell, plan.danger)
    plan.route = plan.route_search.path
    plan.corridor_routes, plan.payoff = corridor_game(start_cell, end_cell, plan.danger)
    plan.equilibrium = game_theory.solve_zero_sum(plan.payoff)
    plan.sequential = game_theory.corridor_sequential(plan.payoff, COMMANDER_ACTIONS, list(CORRIDORS))
    _, _, plan.dominance_log = game_theory.iterated_elimination(plan.payoff)
    # the commander plays its equilibrium mixed strategy: sample one action
    plan.commander_choice = rng.choices(range(len(COMMANDER_ACTIONS)), weights=plan.equilibrium.row_strategy)[0]
    return plan
