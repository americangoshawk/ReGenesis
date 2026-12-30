"""Puts the stages of the plant selection pipeline together."""

import math
from collections.abc import Callable, Iterable, Mapping, Set
from dataclasses import dataclass, replace

from regenesis.core.database import Database
from regenesis.core.filters import Conditions, reasons_unsuitable
from regenesis.core.geometry import Polygon
from regenesis.core.macro import NOT_LOCAL, SPACING_RANGE, MacroResult, evaluate
from regenesis.core.names import NameIndex
from regenesis.core.placement import LAYOUTS, Layout, place
from regenesis.core.plants import Plant
from regenesis.core.quantities import (DEFAULT_SPACING, DEFAULT_SPREAD_FT, Request, find_targets,
                                       spread_of)

LARGE_BED_SQ_FT = 1000
LARGE_BED_WARNING = ("This design is larger than 1,000 sq ft. Plant placement may be slow or incomplete. "
                     "Consider dividing it into smaller designs, or designing a smaller sample area.")


def unavailable_plants(db: Database, county_keys: Iterable[str], wanted: Conditions) -> dict[str, str]:
    """Stages 2 and 3: every plant that cannot be offered, with the reasons. That it is not local comes first."""
    native = db.native_to(county_keys)
    unavailable = {}
    for plant_id, plant in db.plants.items():
        if reasons := [NOT_LOCAL] * (plant_id not in native) + reasons_unsuitable(plant, wanted):
            unavailable[plant_id] = "; ".join(reasons)
    return unavailable


@dataclass(frozen=True)
class Selection:
    """Stages 4 and 5: which plants a design offers and which are on. Quick to work out."""
    macro: MacroResult
    unavailable: Mapping[str, str]
    chosen: frozenset[str]              # plants that are on and still match
    no_longer_match: dict[str, str]     # plants the user turned on that do not match now -> reason


@dataclass(frozen=True)
class BedPlan(Selection):
    """Everything the app shows for one planting bed."""
    layout: Layout | None               # None if there is nothing to place
    error: str | None
    warning: str | None

    @property
    def quantities(self) -> dict[str, int]:
        return dict(self.layout.placed) if self.layout else {}


def select_plants(macro_text: str, plants: Mapping[str, Plant], names: NameIndex, unavailable: Mapping[str, str],
                  turned_on: Set[str] = frozenset(), turned_off: Set[str] = frozenset()) -> Selection:
    """turned_on and turned_off are the plants the user switched by hand."""
    macro = evaluate(macro_text, names, unavailable)
    wanted = (macro.enabled - turned_off) | turned_on
    lost = {p: macro.unavailable.get(p) or f"excluded by line {macro.excluded_by[p]}"
            for p in sorted(turned_on - macro.resolved) if p in plants}
    return Selection(macro, unavailable, frozenset(wanted & macro.resolved), lost)


def plan_bed(bed: Polygon, macro_text: str, plants: Mapping[str, Plant], names: NameIndex,
             unavailable: Mapping[str, str], *, turned_on: Set[str] = frozenset(),
             turned_off: Set[str] = frozenset(), spacing: float = DEFAULT_SPACING,
             default_spread_ft: float = DEFAULT_SPREAD_FT, layouts: int = LAYOUTS, seed: int | None = None,
             cancelled: Callable[[], bool] = lambda: False) -> BedPlan:
    """Stages 4 to 6. turned_on and turned_off are the plants the user switched by hand."""
    selection = select_plants(macro_text, plants, names, unavailable, turned_on, turned_off)
    macro, chosen = selection.macro, selection.chosen
    requests = []
    for plant_id in sorted(chosen):
        quantity = macro.quantities.get(plant_id)
        amount = {quantity.kind: quantity.value} if quantity else {}
        requests.append(Request(plant_id, spread_of(plants[plant_id], default_spread_ft),
                                macro.spacing.get(plant_id, spacing), **amount))
    layout = error = None
    if requests and bed.area > 0:
        layout = place(bed, requests, find_targets(bed.area, requests), layouts=layouts, seed=seed,
                       cancelled=cancelled)
        if not layout.count_plants_fit:
            short = [f"{plants[r.plant_id].title}, {layout.placed[r.plant_id]} of {r.count} placed"
                     for r in requests if r.count is not None and layout.placed[r.plant_id] < r.count]
            counted = [r for r in requests if r.count is not None]
            closer = _spacing_that_fits(bed, counted, spacing, macro.spacing.keys(), seed, cancelled)
            fix = (f"All of them would fit at spacing {closer:g}x. You can also lower a count, enlarge the bed, "
                   "or remove a count plant." if closer else
                   "Closer spacing alone is not enough. Lower a count, enlarge the bed, or remove a count plant.")
            error = f"Could not fit all count plants: {'; '.join(short)}. {fix}"
    return BedPlan(macro, unavailable, chosen, selection.no_longer_match, layout, error,
                   LARGE_BED_WARNING if bed.area > LARGE_BED_SQ_FT else None)


def _spacing_that_fits(bed: Polygon, counted: list[Request], spacing: float, fixed: Set[str],
                       seed: int | None, cancelled: Callable[[], bool]) -> float | None:
    """The widest spacing for the design, in steps of 0.05, at which every count plant fits.

    Plants in fixed have a spacing line in the macro, so the design's setting does not affect them.
    """
    if all(r.plant_id in fixed for r in counted):
        return None
    for twentieths in range(math.ceil(spacing * 20 - 1e-9) - 1, round(SPACING_RANGE[0] * 20) - 1, -1):
        closer = twentieths / 20
        tried = [r if r.plant_id in fixed else replace(r, spacing=closer) for r in counted]
        if place(bed, tried, find_targets(bed.area, tried), layouts=2, seed=seed,
                 cancelled=cancelled).count_plants_fit:
            return closer
    return None
