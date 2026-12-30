"""Shapes on the canvas. All lengths are in feet."""

import math
from collections.abc import Iterator, Sequence
from functools import lru_cache
from itertools import combinations

Point = tuple[float, float]


class Polygon:
    """A closed outline. The last corner joins the first."""

    def __init__(self, corners: list[Point]):
        if len(corners) < 3:
            raise ValueError("A shape needs at least three corners")
        self.corners = [(float(x), float(y)) for x, y in corners]
        self._edges = [(ax, ay, bx - ax, by - ay, ((bx - ax) ** 2 + (by - ay) ** 2) or 1.0)
                       for (ax, ay), (bx, by) in zip(self.corners, self.corners[1:] + self.corners[:1])]

    @property
    def area(self) -> float:
        """Shoelace formula."""
        return abs(sum(ax * (ay + dy) - (ax + dx) * ay for ax, ay, dx, dy, _ in self._edges)) / 2

    @property
    def perimeter(self) -> float:
        return sum(math.hypot(dx, dy) for _, _, dx, dy, _ in self._edges)

    @property
    def centroid(self) -> Point:
        """The balance point. For a shape without any area, the middle of its corners."""
        ox, oy = self.corners[0]        # measured from a corner, to lose no precision
        doubled = x = y = 0.0
        for ax, ay, dx, dy, _ in self._edges:
            ax, ay = ax - ox, ay - oy
            cross = ax * (ay + dy) - (ax + dx) * ay
            doubled, x, y = doubled + cross, x + (2 * ax + dx) * cross, y + (2 * ay + dy) * cross
        if abs(doubled) < 1e-9:
            xs, ys = zip(*self.corners)
            return sum(xs) / len(xs), sum(ys) / len(ys)
        return ox + x / (3 * doubled), oy + y / (3 * doubled)

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        """Left, top, right, bottom."""
        xs, ys = zip(*self.corners)
        return min(xs), min(ys), max(xs), max(ys)

    def depth(self, x: float, y: float) -> float:
        """Distance to the nearest edge: positive inside the shape, negative outside."""
        return self.nearest_edge(x, y)[0]

    def nearest_edge(self, x: float, y: float) -> tuple[float, float, float]:
        """Depth, then the direction to move to get deeper (a vector of length 1, or 0 if on the edge)."""
        nearest, inside, nx, ny = math.inf, False, 0.0, 0.0
        for ax, ay, dx, dy, length2 in self._edges:
            px, py = x - ax, y - ay
            t = (px * dx + py * dy) / length2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            ex, ey = px - t * dx, py - t * dy
            d = ex * ex + ey * ey
            if d < nearest:
                nearest, nx, ny = d, ex, ey
            if (ay > y) != (ay + dy > y) and px < py * dx / dy:
                inside = not inside
        depth = math.sqrt(nearest) if inside else -math.sqrt(nearest)
        return (depth, nx / depth, ny / depth) if depth else (0.0, 0.0, 0.0)


class Ground(Polygon):
    """An outline without the smaller shapes that lie inside it, as a bed around a pond.

    The openings may touch the outline or each other, and may overlap.
    """

    def __init__(self, corners: Sequence[Point], openings: Sequence[Sequence[Point]]):
        super().__init__(list(corners))
        self.openings = [Polygon(list(o)) for o in openings]

    @property
    def area(self) -> float:
        return max(0.0, super().area - union_area(tuple(tuple(o.corners) for o in self.openings)))

    def depth(self, x: float, y: float) -> float:
        depth = super().nearest_edge(x, y)[0]
        for opening in self.openings:
            depth = min(depth, -opening.depth(x, y))
        return depth

    def nearest_edge(self, x: float, y: float) -> tuple[float, float, float]:
        best = super().nearest_edge(x, y)
        for opening in self.openings:
            depth, nx, ny = opening.nearest_edge(x, y)
            if -depth < best[0]:
                best = -depth, -nx, -ny
        return best if best[0] >= 0 else self._way_in(x, y)

    def _way_in(self, x: float, y: float) -> tuple[float, float, float]:
        """From outside: how far it is to the ground, and the direction.

        The nearest edge may have no ground behind it, such as one that an opening shares with the outline.
        """
        ways = []
        for corners in (self.corners, *(o.corners for o in self.openings)):
            for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
                dx, dy = bx - ax, by - ay
                t = min(1.0, max(0.0, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1.0)))
                ways.append((ax + t * dx - x, ay + t * dy - y))
        ways = sorted((math.hypot(dx, dy), dx, dy) for dx, dy in ways)
        ways = [(-d, dx / d, dy / d) for d, dx, dy in ways if d > 0] or [(0.0, 0.0, 0.0)]
        beyond = 1e-6
        return next((w for w in ways if self.depth(x + w[1] * (beyond - w[0]), y + w[2] * (beyond - w[0])) > 0), ways[0])


def nearest_on_outline(corners: Sequence[Point], x: float, y: float) -> tuple[float, int, Point]:
    """The closest place on an outline: its distance, the corner its edge starts from, and the point."""
    best = (math.inf, 0, corners[0])
    for i, (ax, ay) in enumerate(corners):
        bx, by = corners[(i + 1) % len(corners)]
        dx, dy = bx - ax, by - ay
        t = ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1.0)
        t = min(1.0, max(0.0, t))
        point = ax + t * dx, ay + t * dy
        best = min(best, (math.dist(point, (x, y)), i, point))
    return best


@lru_cache(maxsize=4096)
def overlap_area(a: tuple[Point, ...], b: tuple[Point, ...]) -> float:
    """The area that two shapes share, whatever their form."""
    (left, low, right, high), (left2, low2, right2, high2) = Polygon(a).bounds, Polygon(b).bounds
    low, high = max(low, low2), min(high, high2)
    if low >= high or max(left, left2) >= min(right, right2):
        return 0.0
    return sum(height * sum(max(0.0, min(e, e2) - max(s, s2)) for s, e in first for s2, e2 in second)
               for height, (first, second) in _strips((a, b), low, high))


def contains(outer: tuple[Point, ...], inner: tuple[Point, ...]) -> bool:
    """Whether a shape lies completely inside another, larger one. Their edges may touch."""
    (left, low, right, high), (left2, low2, right2, high2) = Polygon(outer).bounds, Polygon(inner).bounds
    if left2 < left - 1e-6 or low2 < low - 1e-6 or right2 > right + 1e-6 or high2 > high + 1e-6:
        return False
    area = Polygon(inner).area
    return 0 < area < Polygon(outer).area * (1 - 1e-6) and overlap_area(outer, inner) >= area * (1 - 1e-6)


@lru_cache(maxsize=1024)
def union_area(shapes: tuple[tuple[Point, ...], ...]) -> float:
    """The area that shapes cover together, counting what they share once."""
    if len(shapes) < 2:
        return sum(Polygon(s).area for s in shapes)
    bounds = [Polygon(s).bounds for s in shapes]
    total = 0.0
    for height, spans in _strips(shapes, min(b[1] for b in bounds), max(b[3] for b in bounds)):
        reached = -math.inf
        for start, end in sorted(span for shape in spans for span in shape):
            total += height * max(0.0, end - max(start, reached))
            reached = max(reached, end)
    return total


def _strips(shapes: Sequence[tuple[Point, ...]], low: float, high: float) -> Iterator[tuple[float, list[list[Point]]]]:
    """Cut shapes into level strips at every corner and crossing between two heights.

    Within a strip all edges are straight and do not cross, so an area in it is its height times the width
    halfway up. Gives each strip's height, and from where to where each shape reaches halfway up.
    """
    edges_of = [list(zip(s, s[1:] + s[:1])) for s in shapes]
    levels = {low, high, *(y for s in shapes for _, y in s)}
    for ((ax, ay), (bx, by)), ((cx, cy), (dx, dy)) in combinations([e for edges in edges_of for e in edges], 2):
        slant = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
        if slant:
            t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / slant
            if 0 < t < 1:
                levels.add(ay + t * (by - ay))
    levels = sorted(y for y in levels if low <= y <= high)
    for bottom, top in zip(levels, levels[1:]):
        y = (bottom + top) / 2
        spans = []
        for edges in edges_of:
            xs = sorted(ax + (y - ay) / (by - ay) * (bx - ax) for (ax, ay), (bx, by) in edges if (ay > y) != (by > y))
            spans.append(list(zip(xs[::2], xs[1::2])))
        yield top - bottom, spans


FINER = {False: (1, .5), True: (1, .5, .1)}      # finer grid lines, in feet or, if metric, in meters


def grid_steps(spacing: float, pixels: float, metric: bool = False) -> tuple[float, tuple[float, ...]]:
    """The distance between grid lines, and the distances between any finer lines there is room for, largest first.

    pixels is how large one unit is on screen. Lines too close together are thinned out by doubling.
    """
    major = spacing
    while major * pixels < 12:
        major *= 2
    finer = sorted({spacing / 5, *FINER[metric]}, reverse=True)
    return major, tuple(step for step in finer if FINER[metric][-1] <= step < spacing and step * pixels >= 8
                        and (step >= 1 or step in FINER[metric]))


def snap(value: float, step: float) -> float:
    return round(value / step) * step
