"""Stage 6, steps 3 to 5: how many of each plant to aim for."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from regenesis.core.plants import Plant

PLANTABLE_SHARE = 0.55      # the rest of a bed is gaps between circles
DEFAULT_SPACING = 0.9
DEFAULT_SPREAD_FT = 1.0     # for plants whose spread is not in the database


@dataclass(frozen=True)
class Request:
    """One species wanted in a bed."""
    plant_id: str
    spread_ft: float
    spacing: float = DEFAULT_SPACING
    count: int | None = None    # exact number; if None, weight applies
    weight: float = 1.0

    @property
    def radius(self) -> float:
        """Half the room the plant is given."""
        return self.spread_ft * self.spacing / 2

    @property
    def footprint(self) -> float:
        return math.pi * self.radius ** 2


def spread_of(plant: Plant, default_ft: float = DEFAULT_SPREAD_FT) -> float:
    """Middle of the plant's spread range, or the default if it is unknown."""
    known = [s for s in (plant.spread_min_ft, plant.spread_max_ft) if s]
    return sum(known) / len(known) if known else default_ft


def find_targets(area: float, requests: Sequence[Request]) -> dict[str, int]:
    """Target number of each plant. count plants take their room first; weight plants share the rest."""
    counted = sum(r.count * r.footprint for r in requests if r.count is not None)
    shares = sum(r.weight * r.footprint for r in requests if r.count is None)
    per_weight = (area * PLANTABLE_SHARE - counted) / shares if shares else 0.0
    return {r.plant_id: r.count if r.count is not None
            else max(1, math.floor(per_weight * r.weight + 1e-9)) for r in requests}
