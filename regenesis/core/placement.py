"""Stage 6, steps 6 to 9: finding a spot in the bed for every plant.

Plants are tried at random points, largest first. When no more fit, every plant is nudged
at random to join small gaps into usable ones. Several layouts are made and the best is kept.

count plants are a promise: the user has that many and wants them all in this bed. If nudging
leaves any out, all of them are put in anyway and pushed apart until everything has room
(see _Attempt.squeeze). Only if that fails in every layout is it reported as an error.

Two things keep this quick. A _FreeSpace grid drops the parts of the bed where a plant of the
current size certainly cannot go, so random points are only tried where one might. A _Neighbors
grid finds the plants near a point without looking at all of them.
"""

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from regenesis.core.geometry import Polygon
from regenesis.core.quantities import Request

LAYOUTS = 10            # "Packing Attempts" in Preferences
NUDGE_ROUNDS = 10       # for the count plants, and again for the weight plants
NUDGE_PASSES = 20
NUDGE_REACH = 0.4       # of the plant's radius
MAX_TRIES = 3000        # failed tries in a row before a species is set aside
MAX_CELLS = 40_000

# Squeezing in count plants that nudging could not fit
SLACK = 0.0005          # push this much too far, so that plants come to rest just clear of each other
STUCK_STEPS = 8         # steps without progress before one plant is moved elsewhere
STEP_BUDGET = 120_000   # steps x plants, for one layout
MIN_STEPS, MAX_STEPS = 60, 6000
# Give up early if plants still overlap by this share of their radii after so many steps. In tests,
# every arrangement that worked out was below 0.15 by step 200 and 0.09 by step 800.
HOPELESS = {200: 0.3, 800: 0.18}
FULLEST = 0.9           # share of the bed that circles can fill at the very best


@dataclass(frozen=True)
class Placed:
    plant_id: str
    x: float
    y: float


@dataclass(frozen=True)
class Layout:
    plants: tuple[Placed, ...]
    placed: dict[str, int]          # plant ID -> number placed
    targets: dict[str, int]
    count_plants_fit: bool          # if False, only count plants are shown, and some are missing

    @property
    def complete(self) -> bool:
        return self.placed == self.targets


class Cancelled(Exception):
    """The caller asked for placement to stop."""


def place(bed: Polygon, requests: Sequence[Request], targets: dict[str, int], *, layouts: int = LAYOUTS,
          seed: int | None = None, cancelled: Callable[[], bool] = lambda: False) -> Layout:
    """Return the best layout found. The same seed gives the same layout."""
    rng = random.Random(seed)
    grids: dict[float, _Template] = {}
    best, best_score = None, None
    for _ in range(max(1, layouts)):
        attempt = _Attempt(bed, requests, targets, rng, grids, cancelled)
        counted = [r for r in requests if r.count is not None]
        fits = attempt.fill(counted) or attempt.squeeze(counted)
        if fits:
            attempt.fill([r for r in requests if r.count is None])
        score = (not fits, sum(attempt.missing[r.plant_id] * r.footprint for r in requests
                               if fits or r.count is not None))
        if best is None or score < best_score:
            best, best_score = attempt.layout(fits), score
        if best.complete:
            break
    return best


class _Attempt:
    """One layout, starting from an empty bed."""

    def __init__(self, bed, requests, targets, rng, grids, cancelled):
        self.bed, self.targets, self.rng, self.grids, self.cancelled = bed, targets, rng, grids, cancelled
        self.missing = {r.plant_id: targets[r.plant_id] for r in requests}
        self.ids: list[str] = []
        self.xs: list[float] = []
        self.ys: list[float] = []
        self.radii: list[float] = []

    def layout(self, count_plants_fit: bool) -> Layout:
        return Layout(tuple(map(Placed, self.ids, self.xs, self.ys)),
                      {p: self.targets[p] - n for p, n in self.missing.items()}, dict(self.targets),
                      count_plants_fit)

    def fill(self, requests: list[Request]) -> bool:
        """Place these plants among those already there. True if all of them fit."""
        by_size: dict[float, list[str]] = {}
        for r in requests:
            by_size.setdefault(r.radius, []).append(r.plant_id)
        for round_ in range(NUDGE_ROUNDS + 1):
            for radius in sorted(by_size, reverse=True):
                self._fill_size(radius, by_size[radius])
            if not any(self.missing[r.plant_id] for r in requests):
                return True
            if round_ < NUDGE_ROUNDS and self.ids:
                self._nudge()
        return False

    def squeeze(self, requests: list[Request]) -> bool:
        """Add every plant still missing, then push plants apart until all of them have room.

        Finds much tighter arrangements than nudging. True if it works; if not, nothing changes.
        """
        if sum(self.targets[r.plant_id] * r.footprint for r in requests) > self.bed.area * FULLEST:
            return False
        xs, ys, radii, ids = self.xs.copy(), self.ys.copy(), self.radii.copy(), self.ids.copy()
        neighbors = _Neighbors(xs, ys, radii)
        for r in sorted(requests, key=lambda r: -r.radius):
            for _ in range(self.missing[r.plant_id]):
                neighbors.add(*self._roomiest(neighbors, len(ids), r.radius), r.radius)
                ids.append(r.plant_id)
        steps = max(MIN_STEPS, min(MAX_STEPS, STEP_BUDGET // len(ids)))
        least, since, best = math.inf, 0, math.inf
        for step in range(steps):
            if self.cancelled():
                raise Cancelled
            crowding = self._push_apart(neighbors)
            worst = max(crowding)
            if worst <= 0:
                self.xs, self.ys, self.radii, self.ids = xs, ys, radii, ids
                for r in requests:
                    self.missing[r.plant_id] = 0
                return True
            total = sum(crowding)
            best = min(best, total)
            if step in HOPELESS and best > HOPELESS[step] * sum(radii):
                return False
            if total < .98 * least:
                least, since = total, 0
            else:
                since += 1
            if since > STUCK_STEPS:     # move one of the most crowded plants somewhere roomier
                i = max(range(len(ids)), key=lambda i: crowding[i] / radii[i] * (.5 + self.rng.random()))
                neighbors.move(i, *self._roomiest(neighbors, i, radii[i]))
                least, since = math.inf, 0
        return False

    def _push_apart(self, neighbors: "_Neighbors") -> list[float]:
        """One round of pushing. Returns how far each plant intruded on others or on the edge."""
        xs, ys, radii, edge = neighbors.xs, neighbors.ys, neighbors.radii, self.bed.nearest_edge
        crowding = [0.0] * len(xs)
        for i, r in enumerate(radii):
            x, y = xs[i], ys[i]
            for j in neighbors.near(i, x, y, r):
                other = radii[j]
                dx, dy = x - xs[j], y - ys[j]
                apart = math.hypot(dx, dy)
                if apart >= r + other:
                    continue
                crowding[i] += r + other - apart
                push = (r + other) * (1 + SLACK) - apart
                if apart < 1e-9:
                    angle = 2 * math.pi * self.rng.random()
                    dx, dy, apart = math.cos(angle), math.sin(angle), 1.0
                mine = push * other * other / (r * r + other * other)     # small plants move further
                x, y = x + dx / apart * mine, y + dy / apart * mine
                theirs = push - mine
                neighbors.move(j, xs[j] - dx / apart * theirs, ys[j] - dy / apart * theirs)
            depth, inx, iny = edge(x, y)
            if depth < r:
                crowding[i] += r - depth
                move = r * (1 + SLACK) - depth
                x, y = x + inx * move, y + iny * move
            neighbors.move(i, x, y)
        return crowding

    def _roomiest(self, neighbors: "_Neighbors", i: int, radius: float) -> tuple[float, float]:
        """The best of some random points for plant i, though it may not quite fit there."""
        xs, ys, radii = neighbors.xs, neighbors.ys, neighbors.radii
        left, top, right, bottom = self.bed.bounds
        best = None
        for _ in range(60):
            x, y = left + self.rng.random() * (right - left), top + self.rng.random() * (bottom - top)
            room = self.bed.depth(x, y)
            if best is None or room > best[0]:
                room = min([min(room, radius)] + [math.hypot(x - xs[j], y - ys[j]) - radii[j]
                                                  for j in neighbors.near(i, x, y, radius)])
                if best is None or room > best[0]:
                    best = room, x, y
        return best[1:]

    def _fill_size(self, radius: float, plant_ids: list[str]) -> None:
        if not any(self.missing[p] for p in plant_ids):
            return
        if radius not in self.grids:
            self.grids[radius] = _Template(self.bed, radius)
        space = _FreeSpace(self.grids[radius])
        for x, y, r in zip(self.xs, self.ys, self.radii):
            space.block(x, y, r + radius)
        while True:
            plant_id = max(plant_ids, key=self.missing.__getitem__)
            if not self.missing[plant_id]:
                return
            if self.cancelled():
                raise Cancelled
            spot = space.find(self.rng.random)
            if spot is None:
                return
            space.block(*spot, 2 * radius)
            self.ids.append(plant_id)
            self.xs.append(spot[0])
            self.ys.append(spot[1])
            self.radii.append(radius)
            self.missing[plant_id] -= 1

    def _nudge(self) -> None:
        xs, ys, radii, depth, rnd = self.xs, self.ys, self.radii, self.bed.depth, self.rng.random
        neighbors = _Neighbors(xs, ys, radii)
        clear = neighbors.clear
        # How far each plant is from the edge at least. Checked again only when it might matter.
        margins = [depth(x, y) for x, y in zip(xs, ys)]
        for _ in range(NUDGE_PASSES):
            if self.cancelled():
                raise Cancelled
            for i, r in enumerate(radii):
                reach = 2 * NUDGE_REACH * r
                dx, dy = (rnd() - .5) * reach, (rnd() - .5) * reach
                x, y = xs[i] + dx, ys[i] + dy
                margin = margins[i] - math.hypot(dx, dy)
                if margin < r:
                    margin = depth(x, y)
                    if margin < r:
                        continue
                if clear(i, x, y, r):
                    neighbors.move(i, x, y)
                    margins[i] = margin


class _Template:
    """The bed cut into small squares, for plants of one size. Shared by all layouts."""

    def __init__(self, bed: Polygon, radius: float):
        left, top, right, bottom = bed.bounds
        self.bed, self.radius, self.left, self.top = bed, radius, left, top
        self.size = max(0.6 * radius, math.sqrt((right - left) * (bottom - top) / MAX_CELLS))
        self.columns = max(1, math.ceil((right - left) / self.size))
        self.rows = max(1, math.ceil((bottom - top) / self.size))
        half_diagonal = self.size * math.sqrt(.5)
        self.open: list[int] = []                                   # squares a plant's center may be in
        self.near_edge = bytearray(self.columns * self.rows)        # squares only partly inside
        for row in range(self.rows):
            y = top + (row + .5) * self.size
            for column in range(self.columns):
                depth = bed.depth(left + (column + .5) * self.size, y)
                if depth + half_diagonal >= radius:
                    cell = row * self.columns + column
                    self.open.append(cell)
                    self.near_edge[cell] = depth - half_diagonal < radius
        self.position = [-1] * (self.columns * self.rows)           # where each square is in self.open
        for i, cell in enumerate(self.open):
            self.position[cell] = i


class _FreeSpace:
    """Where another plant of one size might still go."""

    def __init__(self, template: _Template):
        self.template = template
        self.open = template.open.copy()
        self.position = template.position.copy()
        self.blockers: dict[int, list[tuple[float, float, float]]] = {}   # square -> x, y, distance squared

    def block(self, x: float, y: float, distance: float) -> None:
        """Keep plant centers at least this far from the point."""
        t, size, reach2 = self.template, self.template.size, distance * distance
        opened, position, blockers = self.open, self.position, self.blockers
        px, py = x - t.left, y - t.top
        first, last = max(0, int((px - distance) / size)), min(t.columns - 1, int((px + distance) / size))
        spans = []
        for column in range(first, last + 1):
            a = column * size - px
            b = a + size
            low, high = a * a, b * b
            spans.append((column, 0.0 if a <= 0 <= b else min(low, high), max(low, high)))
        for row in range(max(0, int((py - distance) / size)), min(t.rows - 1, int((py + distance) / size)) + 1):
            a = row * size - py
            b = a + size
            low, high = a * a, b * b
            near, far = (0.0 if a <= 0 <= b else min(low, high)), max(low, high)
            base = row * t.columns
            for column, near_x, far_x in spans:
                if near + near_x >= reach2:
                    continue
                cell = base + column
                at = position[cell]
                if at < 0:
                    continue
                if far + far_x <= reach2:       # wholly covered, so close it
                    end = opened.pop()
                    if end != cell:
                        opened[at] = end
                        position[end] = at
                    position[cell] = -1
                elif cell in blockers:
                    blockers[cell].append((x, y, reach2))
                else:
                    blockers[cell] = [(x, y, reach2)]

    def find(self, rnd: Callable[[], float]) -> tuple[float, float] | None:
        """A random spot with room for the plant, or None if none is found."""
        t, opened, blockers = self.template, self.open, self.blockers
        n = len(opened)
        if not n:
            return None
        size, columns, left, top, near_edge = t.size, t.columns, t.left, t.top, t.near_edge
        for _ in range(MAX_TRIES):
            cell = opened[int(rnd() * n)]
            x = left + (cell % columns + rnd()) * size
            y = top + (cell // columns + rnd()) * size
            for bx, by, reach2 in blockers.get(cell, ()):
                if (x - bx) ** 2 + (y - by) ** 2 < reach2:
                    break
            else:
                if not near_edge[cell] or t.bed.depth(x, y) >= t.radius:
                    return x, y
        return None


class _Neighbors:
    """Finds plants near a point. Plants of similar size share a grid, so small plants
    around a large shrub do not all fall in one square."""

    def __init__(self, xs: list[float], ys: list[float], radii: list[float]):
        self.xs, self.ys, self.radii = xs, ys, radii
        self.level: list[int] = []
        self.grids: dict[int, tuple[float, dict[tuple[int, int], list[int]]]] = {}
        for i in range(len(xs)):
            self._file(i)

    def _file(self, i: int) -> None:
        level = math.frexp(self.radii[i])[1]                # sizes within a factor of two
        size, grid = self.grids.setdefault(level, (2.0 * 2.0 ** level, {}))
        grid.setdefault((int(self.xs[i] // size), int(self.ys[i] // size)), []).append(i)
        self.level.append(level)

    def add(self, x: float, y: float, radius: float) -> None:
        self.xs.append(x)
        self.ys.append(y)
        self.radii.append(radius)
        self._file(len(self.xs) - 1)

    def clear(self, i: int, x: float, y: float, r: float) -> bool:
        """True if plant i would be far enough from every other plant at x, y."""
        xs, ys, radii = self.xs, self.ys, self.radii
        for size, grid in self.grids.values():
            reach = r + size / 2
            rows = range(int((y - reach) // size), int((y + reach) // size) + 1)
            for column in range(int((x - reach) // size), int((x + reach) // size) + 1):
                for row in rows:
                    for j in grid.get((column, row), ()):
                        if (x - xs[j]) ** 2 + (y - ys[j]) ** 2 < (r + radii[j]) ** 2 and j != i:
                            return False
        return True

    def near(self, i: int, x: float, y: float, r: float) -> list[int]:
        """Plants close enough to touch plant i at x, y."""
        xs, ys, radii, found = self.xs, self.ys, self.radii, []
        for size, grid in self.grids.values():
            reach = r + size / 2
            rows = range(int((y - reach) // size), int((y + reach) // size) + 1)
            for column in range(int((x - reach) // size), int((x + reach) // size) + 1):
                for row in rows:
                    for j in grid.get((column, row), ()):
                        if (x - xs[j]) ** 2 + (y - ys[j]) ** 2 < (r + radii[j]) ** 2 and j != i:
                            found.append(j)
        return found

    def move(self, i: int, x: float, y: float) -> None:
        size, grid = self.grids[self.level[i]]
        old = int(self.xs[i] // size), int(self.ys[i] // size)
        new = int(x // size), int(y // size)
        self.xs[i], self.ys[i] = x, y
        if new != old:
            grid[old].remove(i)
            grid.setdefault(new, []).append(i)
