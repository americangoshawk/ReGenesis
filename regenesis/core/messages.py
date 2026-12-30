"""What the Log tab says about a design."""

from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations

from regenesis.core.geometry import contains, overlap_area
from regenesis.core.pipeline import BedPlan, Selection
from regenesis.core.project import FEET_PER_METER, Design, Project

LEAST_OVERLAP = 1.0     # square feet; less is not worth a warning


@dataclass(frozen=True)
class Message:
    kind: str       # "error", "warning" or "info"
    text: str
    about_places: bool = False      # known only once the plants have been placed


def design_messages(name: str, selection: Selection, plan: BedPlan | None) -> list[Message]:
    """plan is None while the plants are still being placed."""
    found = []
    if plan and plan.error:
        found.append(Message("error", f"{name}: {plan.error}", True))
    if plan and plan.warning:
        found.append(Message("warning", f"{name}: {plan.warning}", True))
    if lost := len(selection.no_longer_match):
        found.append(Message("warning", f"{name}: {lost} chosen plant{'s' * (lost > 1)} no longer match{'es' * (lost == 1)}."))
    found += [Message("info", f"{name}, line {line}: {text}") for line, text in selection.macro.notes]
    return found


@dataclass(frozen=True)
class Overlap:
    bed: Design         # has plants
    other: Design       # another bed with plants, or something plants cannot grow in
    message: Message


def overlaps(project: Project, has_plants: Callable[[Design], bool]) -> list[Overlap]:
    """Beds whose plants are also in another bed, or on open water, a building, a pathway or a hard surface.

    Beds normally lie on turf grass, so that is fine, and a design completely inside another takes its space
    from it. Designs left out of the project may be alternatives.
    """
    planted = {n.id for n, _ in project.walk() if isinstance(n, Design) and n.holds_plants and has_plants(n)}
    designs = [n for n, _ in project.walk() if isinstance(n, Design) and n.design_type != "turf grass"
               and project.is_included(n.id) and (n.design_type != "plants" or n.id in planted)]
    found = []
    for pair in combinations(designs, 2):
        bed, other = sorted(pair, key=lambda d: d.id not in planted)
        if (bed.id not in planted or contains(bed.corners, other.corners) or contains(other.corners, bed.corners)
                or (area := overlap_area(bed.corners, other.corners)) < LEAST_OVERLAP):
            continue
        size = f"{area / FEET_PER_METER ** 2:,.1f} m²" if project.metric else f"{area:,.0f} sq ft"
        effect = "Both have plants there." if other.id in planted else "Plants are still placed there."
        found.append(Overlap(bed, other, Message("warning", f"{bed.name} overlaps {other.name} by about {size}. {effect}")))
    return found
