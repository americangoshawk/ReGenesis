"""Counties: which one a point is in, and which others are near it."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

MILES_PER_DEGREE = 69.1
EARTH_RADIUS_MILES = 3958.8
OFFSHORE_MILES = 3   # a point just off the shore takes the nearest county


@dataclass(frozen=True)
class County:
    key: str                    # for example "MN_Olmsted"
    name: str
    state: str
    lat: float                  # center
    lng: float
    adjacent: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"{self.name}, {self.state}"


def miles_between(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance."""
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lng2 - lng1) / 2) ** 2)
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


class Boundaries:
    """County outlines. Each ring is a flat list: [lng, lat, lng, lat, ...]."""

    def __init__(self, rings_by_county: dict[str, list[list[float]]]):
        self._items = [
            (key, rings,
             min(min(r[::2]) for r in rings), max(max(r[::2]) for r in rings),
             min(min(r[1::2]) for r in rings), max(max(r[1::2]) for r in rings))
            for key, rings in rings_by_county.items()]

    def find(self, lat: float, lng: float) -> str | None:
        """Key of the county containing the point, or the nearest within OFFSHORE_MILES."""
        for key, rings, west, east, south, north in self._items:
            if west <= lng <= east and south <= lat <= north and _inside(rings, lat, lng):
                return key
        pad_lat = OFFSHORE_MILES / MILES_PER_DEGREE
        pad_lng = pad_lat / max(0.1, math.cos(math.radians(lat)))
        near = [(_miles_to_edge(rings, lat, lng), key)
                for key, rings, west, east, south, north in self._items
                if west - pad_lng <= lng <= east + pad_lng and south - pad_lat <= lat <= north + pad_lat]
        distance, key = min(near, default=(math.inf, None))
        return key if distance <= OFFSHORE_MILES else None


def _inside(rings: list[list[float]], lat: float, lng: float) -> bool:
    """True if the point is inside an odd number of rings, so holes work without special care."""
    odd = False
    for ring in rings:
        x1, y1 = ring[-2], ring[-1]
        for i in range(0, len(ring), 2):
            x2, y2 = ring[i], ring[i + 1]
            if (y1 > lat) != (y2 > lat) and lng < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                odd = not odd
            x1, y1 = x2, y2
    return odd


def _miles_to_edge(rings: list[list[float]], lat: float, lng: float) -> float:
    shrink, best = math.cos(math.radians(lat)), math.inf
    for ring in rings:
        points = [((ring[i] - lng) * shrink * MILES_PER_DEGREE, (ring[i + 1] - lat) * MILES_PER_DEGREE)
                  for i in range(0, len(ring), 2)]
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, -(ax * dx + ay * dy) / ((dx * dx + dy * dy) or 1)))
            best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def load_counties(path: Path) -> dict[str, County]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {key: County(key, c["name"], c["state_province"], c["centroid_lat"], c["centroid_lng"],
                        tuple(a for a in c["adjacent"] if a in data and a != key))
            for key, c in data.items()}
