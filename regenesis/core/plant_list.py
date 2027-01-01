"""The rows of the Plant Selector."""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from regenesis.core.names import letters
from regenesis.core.pipeline import BedPlan
from regenesis.core.planner import Planner
from regenesis.core.plants import Plant
from regenesis.core.project import Design, Project

# For sorting by color. Plants without one come last.
COLOR_ORDER = ("Red", "Pink", "Purple", "Blue", "White", "Cream", "Green", "Yellow", "Orange", "")


@dataclass(frozen=True)
class PlantRow:
    plant: Plant
    on: bool
    quantity: int | None = None     # None if the plant is off, or its number is not known yet
    target: int | None = None       # in a design, how many were aimed for
    reason: str = ""                # why a plant the user chose is no longer a match

    @property
    def short(self) -> bool:
        """True if there was no room for all of them."""
        return self.quantity is not None and self.target is not None and self.quantity < self.target

    def matches(self, text: str) -> bool:
        """Whether one of the plant's names contains the text. An older scientific name must be typed in full."""
        text = " ".join(text.casefold().split())
        joined = letters(text) if re.search(r"[\s\-]", text) else ""       # "black-eyed" also finds "Blackeyed"
        return (any(text in name.casefold() or joined and joined in letters(name) for name in self.plant.all_names)
                or text in (name.casefold() for name in self.plant.synonyms))


def design_rows(planner: Planner, project: Project, design: Design, plan: BedPlan | None) -> list[PlantRow]:
    """Every plant the design offers, then those chosen but no longer a match. plan may be an older one."""
    selection, plants = planner.selection(project, design), planner.db.plants
    placed = plan.layout.placed if plan and plan.layout else {}
    targets = plan.layout.targets if plan and plan.layout else {}

    def row(plant_id):
        if plant_id not in selection.chosen:
            return PlantRow(plants[plant_id], False)
        known = plan is not None and plant_id in plan.chosen
        return PlantRow(plants[plant_id], True, placed.get(plant_id, 0) if known else None, targets.get(plant_id))
    return [*map(row, selection.macro.resolved),
            *(PlantRow(plants[p], False, reason=reason) for p, reason in selection.no_longer_match.items())]


def combined_rows(planner: Planner, project: Project, node_id: str,
                  plan_of: Callable[[Design], BedPlan | None]) -> list[PlantRow]:
    """The plants that are on in any included design of a project or region, with their total numbers."""
    totals: dict[str, int | None] = {}
    for design in project.designs(node_id):
        plan = plan_of(design)
        for plant_id in planner.selection(project, design).chosen:
            before = totals.get(plant_id, 0)
            known = plan is not None and plant_id in plan.chosen
            totals[plant_id] = before + plan.quantities.get(plant_id, 0) if known and before is not None else None
    return [PlantRow(planner.db.plants[p], True, number) for p, number in totals.items()]


def sort_rows(rows: Iterable[PlantRow], by: str = "name", descending: bool = False) -> list[PlantRow]:
    """by is "name", "bloom" or "quantity". Plants without a number come last either way, and so do lost ones."""
    def name(row: PlantRow) -> str:
        return row.plant.name_lines[0][0].casefold()
    rows = sorted(rows, key=name)
    if by == "name":
        rows.sort(key=name, reverse=descending)
    elif by == "bloom":
        rows.sort(key=lambda r: COLOR_ORDER.index(r.plant.bloom_color) if r.plant.bloom_color in COLOR_ORDER else 99,
                  reverse=descending)
    else:
        rows.sort(key=lambda r: r.quantity or 0, reverse=descending)
        rows.sort(key=lambda r: r.quantity is None)
    return sorted(rows, key=lambda r: bool(r.reason))


def bloom_range(rows: Iterable[PlantRow]) -> range:
    """The months from the first bloom to the last, 1 to 12."""
    months = {m for r in rows for m in r.plant.bloom_months}
    return range(min(months), max(months) + 1) if months else range(0)
