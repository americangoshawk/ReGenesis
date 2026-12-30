"""Works out the plants for the designs in a project."""

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from functools import cached_property

from regenesis.core.database import Database
from regenesis.core.filters import ANY_DEPTH, Conditions
from regenesis.core.geometry import Ground, Polygon
from regenesis.core.names import NameIndex
from regenesis.core.pipeline import BedPlan, Selection, plan_bed, select_plants, unavailable_plants
from regenesis.core.placement import LAYOUTS, Placed
from regenesis.core.project import Design, Project
from regenesis.core.quantities import DEFAULT_SPREAD_FT, spread_of

KEPT_PLANS = 600


class Planner:
    """Plans are remembered, so a design is worked out again only when something about it changes."""

    def __init__(self, db: Database, *, layouts: int = LAYOUTS, default_spread_ft: float = DEFAULT_SPREAD_FT):
        self.db, self.layouts, self.default_spread_ft = db, layouts, default_spread_ft
        self._plans: dict[tuple, Selection] = {}

    @cached_property
    def names(self) -> NameIndex:
        return NameIndex(self.db.plants.values())

    def candidates(self, project: Project) -> frozenset[str]:
        """Plants native to the project's area, before any design settings."""
        return self.db.native_to(self._reach(project))

    def _reach(self, project: Project) -> frozenset[str]:
        home = self.db.counties.get(project.home_county)
        if home is None:
            return frozenset()
        return self.db.counties_in_reach(home, project.locality, project.lat, project.lng)

    def _conditions(self, project: Project, design: Design) -> tuple[Conditions, float]:
        value = {name: project.value(design.id, name) for name in project.defaults}
        spacing = value.pop("spacing")
        if design.design_type == "water":
            value |= {"soil_moisture": None, "water": design.water_depth or ANY_DEPTH}
        return Conditions(**value), spacing

    def selection(self, project: Project, design: Design) -> Selection | None:
        """Which plants a design offers and which are on. None for designs that have no plants."""
        if not design.holds_plants:
            return None
        wanted, reach = self._conditions(project, design)[0], self._reach(project)
        on, off = self._switched(design)
        key = "selection", reach, wanted, design.macro, on, off
        if key not in self._plans:
            self._keep(key, select_plants(design.macro, self.db.plants, self.names, unavailable_plants(self.db, reach, wanted),
                                          on, off))
        return self._plans[key]

    def _switched(self, design: Design) -> tuple[frozenset[str], frozenset[str]]:
        """The plants turned on and off by hand, by their IDs in this database."""
        if not self.db.same:
            return design.turned_on, design.turned_off
        return tuple(frozenset(self.db.same.get(p, p) for p in plants) for plants in (design.turned_on, design.turned_off))

    def _keys(self, project: Project, design: Design) -> tuple[tuple, tuple]:
        """What a plan depends on: without the bed's position, and with it. The shape comes first."""
        wanted, spacing = self._conditions(project, design)
        x, y = design.corners[0]
        ground = project.ground(design)
        shape, *openings = (tuple((round(cx - x, 6), round(cy - y, 6)) for cx, cy in corners)
                            for corners in (ground.corners, *(o.corners for o in getattr(ground, "openings", ()))))
        key = (shape, tuple(openings), self._reach(project), wanted, spacing, design.macro, *self._switched(design),
               design.seed, self.layouts, self.default_spread_ft)
        return key, (key, x, y)

    def known(self, project: Project, design: Design) -> BedPlan | None:
        """The plan, if it has been worked out already."""
        return self._plans.get(self._keys(project, design)[1]) if design.holds_plants else None

    def plan(self, project: Project, design: Design,
             cancelled: Callable[[], bool] = lambda: False) -> BedPlan | None:
        """The plan for one design, included or not. None for designs that have no plants.

        A bed that is only moved keeps its arrangement of plants.
        """
        if not design.holds_plants:
            return None
        key, here = self._keys(project, design)
        if here not in self._plans:
            plan = self._plans.get(key)
            if plan is None:
                wanted, spacing = self._conditions(project, design)
                on, off = self._switched(design)
                bed = Ground(key[0], key[1]) if key[1] else Polygon(key[0])
                plan = plan_bed(bed, design.macro, self.db.plants, self.names,
                                unavailable_plants(self.db, self._reach(project), wanted), turned_on=on, turned_off=off,
                                spacing=spacing, layouts=self.layouts,
                                default_spread_ft=self.default_spread_ft, seed=design.seed, cancelled=cancelled)
                if design.design_type == "water" and not plan.chosen:
                    plan = replace(plan, warning=None)      # open water can be of any size
                self._keep(key, plan)
            if plan.layout:
                plants = tuple(Placed(p.plant_id, p.x + here[1], p.y + here[2]) for p in plan.layout.plants)
                plan = replace(plan, layout=replace(plan.layout, plants=plants))
            self._keep(here, plan)
            return plan
        return self._plans[here]

    def spread(self, plant_id: str) -> float:
        """How wide a plant is drawn, in feet."""
        return spread_of(self.db.plants[plant_id], self.default_spread_ft)

    def _keep(self, key: tuple, plan: Selection) -> None:
        while len(self._plans) >= KEPT_PLANS:
            self._plans.pop(next(iter(self._plans)), None)
        self._plans[key] = plan

    def totals(self, project: Project, node_id: str | None = None,
               cancelled: Callable[[], bool] = lambda: False) -> Counter[str]:
        """The combined plant list: plant ID -> number, for a node or the whole project."""
        total: Counter[str] = Counter()
        for design in project.designs(node_id):
            total.update(self.plan(project, design, cancelled).quantities)
        return +total
