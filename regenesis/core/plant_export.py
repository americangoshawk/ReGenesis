"""The plant list as it leaves the app, for shopping and sharing."""

import csv
import io
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from regenesis.core.filters import SOIL_MOISTURE, SUN, WATER_DEPTHS
from regenesis.core.plant_list import PlantRow, sort_rows
from regenesis.core.planner import Planner
from regenesis.core.plants import Plant
from regenesis.core.project import Design, Project

CM_PER_FOOT = 30.48


@dataclass(frozen=True)
class PlantList:
    """Plants that have places, for a design, a region or a whole project."""
    plants: tuple[Plant, ...]               # in the order of the Plant Selector
    beds: tuple[tuple[str, dict[str, int]], ...]    # each design's name and its numbers, by plant ID
    problems: tuple[str, ...]               # designs in which not all count plants fit

    @property
    def totals(self) -> Counter[str]:
        total: Counter[str] = Counter()
        for _, numbers in self.beds:
            total.update(numbers)
        return total


def listed_designs(project: Project, node_id: str) -> list[Design]:
    """A design itself, included or not, or the included designs in a region or project."""
    node = project.find(node_id)
    if isinstance(node, Design):
        return [node] if node.holds_plants else []
    return project.designs(node_id)


def plant_list(planner: Planner, project: Project, node_id: str,
               cancelled: Callable[[], bool] = lambda: False) -> PlantList:
    designs = listed_designs(project, node_id)
    names = Counter(d.name for d in designs)
    beds, problems = [], []
    for design in designs:
        plan = planner.plan(project, design, cancelled)
        # Beds in different regions can have the same name
        name = design.name if names[design.name] == 1 else " / ".join(n.name for n in project.path(design.id)[1:])
        if plan.error:
            problems.append(name)
        if numbers := {p: n for p, n in plan.quantities.items() if n}:
            beds.append((name, numbers))
    found = {p for _, numbers in beds for p in numbers}
    return PlantList(tuple(r.plant for r in sort_rows(PlantRow(planner.db.plants[p], True) for p in found)),
                     tuple(beds), tuple(problems))


def as_csv(plants: PlantList, metric: bool) -> bytes:
    """A spreadsheet: a row for each plant and a column for each design."""
    unit = "cm" if metric else "ft"
    # Lowest and highest are apart, because spreadsheet programs turn "2-4" into a date
    head = ["Quantity", "Common Name", "Scientific Name", "Official Name", "Bloom Months", "Bloom Color",
            f"Min Height ({unit})", f"Max Height ({unit})", f"Min Spread ({unit})", f"Max Spread ({unit})", "Sun", "Moisture"]
    text = io.StringIO(newline="")
    write, totals = csv.writer(text), plants.totals
    write.writerow(head + [_safe(name) for name, _ in plants.beds])
    for p in plants.plants:
        sizes = (p.height_min_ft, p.height_max_ft, p.spread_min_ft, p.spread_max_ft)
        write.writerow([totals[p.plant_id], *map(_safe, (p.common_name, p.scientific, p.accepted_name)), p.bloom_time,
                        bloom_color(p), *(length(s, metric) for s in sizes), light(p), moisture(p),
                        *(numbers.get(p.plant_id, 0) for _, numbers in plants.beds)])
    return text.getvalue().encode("utf-8-sig")      # the mark tells Excel how to read accented letters


def _safe(text: str) -> str:
    """A spreadsheet program must not take a name for a formula."""
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def length(feet: float | None, metric: bool) -> str:
    """A size without its unit. Empty if it is not known."""
    if feet is None:
        return ""
    return f"{feet * CM_PER_FOOT:.0f}" if metric else f"{round(feet, 2):g}"


def size_range(low: float | None, high: float | None, metric: bool) -> str:
    """Such as "2–4 ft", or "10–17 in" if feet would need odd fractions. Empty if it is not known."""
    known = [s for s in (low, high) if s is not None]
    inches = not metric and any(s * 2 % 1 for s in known)
    ends = dict.fromkeys(f"{s * 12:.0f}" if inches else length(s, metric) for s in known)
    return f"{'–'.join(ends)} {'cm' if metric else 'in' if inches else 'ft'}" if ends else ""


def bloom_color(plant: Plant) -> str:
    return plant.bloom_color if plant.flowering_months else ""


def light(plant: Plant) -> str:
    return ", ".join(s for s in SUN if s in plant.sun)


def moisture(plant: Plant) -> str:
    """Such as "Wet, Medium-Wet, Water (Shoreline, Shallow)"."""
    water = [f"Water ({water_depths(plant)})"] if plant.water_depths else []
    return ", ".join([s for s in SOIL_MOISTURE if s in plant.soil_moisture] + water)


def water_depths(plant: Plant) -> str:
    return ", ".join(d for d in WATER_DEPTHS if d in plant.water_depths)
