"""The numbers in the Info tab and the Summary tab."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from regenesis.core.messages import Message, design_messages, overlaps
from regenesis.core.pipeline import BedPlan
from regenesis.core.planner import Planner
from regenesis.core.plants import MONTHS
from regenesis.core.project import Design, Project


@dataclass(frozen=True)
class Summary:
    """Covers the plants that have places. The last five are None or 0 if there are none."""
    species: int
    quantity: int
    first_bloom: int | None         # month, 1 to 12
    last_bloom: int | None
    months_covered: int             # months from first to last with something in bloom
    shortest_ft: float | None
    tallest_ft: float | None

    @property
    def months(self) -> int:
        return self.last_bloom - self.first_bloom + 1 if self.first_bloom else 0


def summarize(planner: Planner, project: Project, node_id: str,
              cancelled: Callable[[], bool] = lambda: False) -> Summary:
    """A design's own plants, or those of all included designs in a region or project."""
    node = project.find(node_id)
    if isinstance(node, Design):
        plan = planner.plan(project, node, cancelled)
        quantities = plan.quantities if plan else {}
    else:
        quantities = planner.totals(project, node_id, cancelled)
    quantities = {plant_id: n for plant_id, n in quantities.items() if n}
    plants = [planner.db.plants[plant_id] for plant_id in quantities]
    months = {m for p in plants for m in p.flowering_months}
    return Summary(
        species=len(plants), quantity=sum(quantities.values()),
        first_bloom=min(months, default=None), last_bloom=max(months, default=None), months_covered=len(months),
        shortest_ft=min((p.height_min_ft for p in plants if p.height_min_ft is not None), default=None),
        tallest_ft=max((p.height_max_ft for p in plants if p.height_max_ft is not None), default=None))


@dataclass(frozen=True)
class BedRow:
    """A line of the Summary tab. Numbers are None while the plants are being placed."""
    node_id: str | None             # None for the total
    name: str
    included: bool
    area_sq_ft: float
    species: int | None
    plants: int | None
    months: tuple[int, ...] = ()    # with something in bloom, 1 to 12
    problems: tuple[Message, ...] = ()
    brief: str = ""                 # the problems in a few words

    @property
    def bloom(self) -> str:
        """Such as "Apr–Jun, Aug", which shows where nothing blooms."""
        spans: list[list[int]] = []
        for month in self.months:
            if spans and month == spans[-1][-1] + 1:
                spans[-1].append(month)
            else:
                spans.append([month])
        return ", ".join("–".join(dict.fromkeys(MONTHS[m - 1][:3] for m in (span[0], span[-1]))) for span in spans)


def bed_rows(planner: Planner, project: Project, plan_of: Callable[[Design], BedPlan | None]) -> list[BedRow]:
    """Every design in the project that can hold plants, and the total of those that are included."""
    rows, totals = [], Counter()
    plants = planner.db.plants

    def months(quantities):
        return tuple(sorted({m for p in quantities for m in plants[p].flowering_months}))
    shared = overlaps(project, lambda bed: bool(planner.selection(project, bed).chosen))
    for design in (n for n, _ in project.walk() if isinstance(n, Design) and n.holds_plants):
        plan, selection, included = plan_of(design), planner.selection(project, design), project.is_included(design.id)
        placed = {p: n for p, n in plan.quantities.items() if n and p in plants} if plan else {}
        if included:
            totals.update(placed)
        brief = []
        if plan and plan.error:
            brief.append("Not all plants fit")
        if plan and plan.warning:
            brief.append("Over 1,000 sq ft")
        if lost := len(selection.no_longer_match):
            brief.append(f"{lost} no longer match{'es' * (lost == 1)}")
        if not selection.chosen and design.design_type == "plants":     # open water is fine
            brief.append("No plants chosen")
        mine = [o for o in shared if design in (o.bed, o.other)]
        brief += [f"Overlaps {(o.other if o.bed is design else o.bed).name}" for o in mine]
        problems = (*(m for m in design_messages(design.name, selection, plan) if m.kind != "info"),
                    *(o.message for o in mine))
        rows.append(BedRow(design.id, design.name, included, project.ground(design).area, len(placed) if plan else None,
                           sum(placed.values()) if plan else None, months(placed), problems, "; ".join(brief)))
    if rows:
        counted = [r for r in rows if r.included]
        known = all(r.plants is not None for r in counted)
        rows.append(BedRow(None, "Total", True, sum(r.area_sq_ft for r in counted), len(totals) if known else None,
                           totals.total() if known else None, months(totals)))
    return rows
