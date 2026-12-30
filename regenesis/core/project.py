"""A project: a tree of regions and designs.

Everything here is a value that never changes. An edit returns a new Project that shares the
untouched parts of the old one, so undo only has to keep the earlier Projects.

Lengths are in feet, whatever units are shown. Points are measured from the center of the
project, with x to the right and y up.
"""

import re
import uuid
import random
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from functools import cached_property

from regenesis.core.database import Locality
from regenesis.core.filters import SOIL_MOISTURE, SOIL_TYPE, SUN
from regenesis.core.geometry import Ground, Point, Polygon, contains
from regenesis.core.macro import SPACING_RANGE
from regenesis.core.my_plants import MyPlants

FEET_PER_METER = 1 / 0.3048
DESIGN_TYPES = ("plants", "water", "turf grass", "pathway", "hard surface", "building")
PLANTED_TYPES = ("plants", "water")         # designs that can hold plants

# Shared properties, inherited from parent to child, with their starting values.
# A max_height_ft of None means "no limit".
DEFAULT_PROPERTIES = {"soil_moisture": "Medium", "soil_type": "loam", "sun": "full sun",
                      "min_height_ft": 0.5, "max_height_ft": None, "spacing": 0.9}
PROPERTY_NAMES = {"soil_moisture": "Soil Moisture", "soil_type": "Soil Type", "sun": "Sun",
                  "min_height_ft": "Min Height", "max_height_ft": "Max Height", "spacing": "Spacing"}
_CHOICES = {"soil_moisture": SOIL_MOISTURE, "soil_type": SOIL_TYPE, "sun": SUN}


def check_property(name: str, value) -> None:
    """Raise ValueError if the value is not allowed."""
    if name not in DEFAULT_PROPERTIES:
        raise ValueError(f"There is no property called {name!r}")
    if name in _CHOICES:
        good = value in _CHOICES[name]
    elif name == "max_height_ft" and value is None:
        good = True
    else:
        low, high = SPACING_RANGE if name == "spacing" else (0, 1000)
        good = isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high
    if not good:
        raise ValueError(f"{value!r} is not a valid {PROPERTY_NAMES[name]}")


def check_color(color: str) -> str:
    """The color, such as "#8f5cb8", in lower case. Raises ValueError if it is anything else."""
    if not re.fullmatch("#[0-9a-fA-F]{6}", color):
        raise ValueError(f"{color!r} is not a color")
    return color.lower()


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def new_seed() -> int:
    return random.randrange(2 ** 31)


@dataclass(frozen=True)
class Node:
    name: str
    corners: tuple[Point, ...]
    overrides: Mapping[str, object] = field(default_factory=dict)   # shared properties not inherited
    included: bool = True
    label: Point | None = None      # middle of the name on the canvas, or None for the usual place
    id: str = field(default_factory=new_id)


@dataclass(frozen=True)
class Region(Node):
    children: tuple[Node, ...] = ()


@dataclass(frozen=True)
class Design(Node):
    design_type: str = "plants"
    macro: str = ""
    turned_on: frozenset[str] = frozenset()     # plant IDs the user switched on by hand
    turned_off: frozenset[str] = frozenset()    # plants a macro line turns on, switched off by hand
    seed: int = field(default_factory=new_seed)     # keeps the plants in the same places
    water_depth: str | None = None      # for the type "water": one of WATER_DEPTHS, or None for any depth

    @property
    def holds_plants(self) -> bool:
        return self.design_type in PLANTED_TYPES


@dataclass(frozen=True)
class Project:
    name: str = "Untitled Project"
    lat: float | None = None
    lng: float | None = None
    home_county: str | None = None              # key in jurisdictions.json
    locality: Locality = Locality.ADJACENT
    metric: bool = False                        # lengths shown in meters
    kilometers: bool = False                    # distances shown in kilometers
    width: float = 60.0
    height: float = 40.0
    north: float | None = None                  # degrees clockwise from the top of the canvas, or None if not known
    defaults: Mapping[str, object] = field(default_factory=lambda: dict(DEFAULT_PROPERTIES))
    database: str | None = None                 # folder of a plant database, or None for the default one
    label: Point | None = None                  # middle of the name on the canvas, or None for the usual place
    colors: Mapping[str, str] = field(default_factory=dict)     # plant ID -> "#rrggbb", where the user chose one
    borrowed: tuple[MyPlants, ...] = ()         # copies of the users' own plants, as they were in the project's file
    children: tuple[Node, ...] = ()
    id: str = field(default_factory=new_id)

    # Looking things up

    def walk(self) -> Iterator[tuple[Node, tuple["Project | Region", ...]]]:
        """Every region and design from top to bottom, each with the nodes above it."""
        def visit(parent, above):
            for child in parent.children:
                yield child, above
                if isinstance(child, Region):
                    yield from visit(child, (*above, child))
        yield from visit(self, (self,))

    def find(self, node_id: str) -> "Project | Node":
        return self.path(node_id)[-1]

    def path(self, node_id: str) -> tuple["Project | Node", ...]:
        """The project, then each region down to the node itself."""
        if node_id == self.id:
            return (self,)
        for node, above in self.walk():
            if node.id == node_id:
                return (*above, node)
        raise KeyError(node_id)

    def parent(self, node_id: str) -> "Project | Region":
        return self.path(node_id)[-2]

    def value(self, node_id: str, name: str) -> object:
        """A shared property, from the node or the nearest one above that sets it."""
        for node in reversed(self.path(node_id)[1:]):
            if name in node.overrides:
                return node.overrides[name]
        return self.defaults[name]

    def is_included(self, node_id: str) -> bool:
        """True if the node and every region above it are included."""
        return all(node.included for node in self.path(node_id)[1:])

    def designs(self, node_id: str | None = None) -> list[Design]:
        """Designs in the node (or in the whole project) that count toward plant lists."""
        node_id = node_id or self.id
        return [node for node, above in self.walk()
                if isinstance(node, Design) and node.holds_plants
                and node_id in (node.id, *(a.id for a in above)) and self.is_included(node.id)]

    # Shapes inside shapes: the inner one takes its space from the outer one

    @cached_property
    def around(self) -> dict[str, tuple[Design, ...]]:
        """For each design's ID, the designs it lies completely inside of."""
        designs = [node for node, _ in self.walk() if isinstance(node, Design)]
        return {d.id: tuple(o for o in designs if o is not d and contains(o.corners, d.corners)) for d in designs}

    def openings(self, design: Design, corners: tuple[Point, ...] | None = None) -> list[tuple[Point, ...]]:
        """The shapes that take space from a design, because they lie completely inside it.

        Designs left out of the project take no space. Give corners to try out another shape.
        """
        corners = corners or design.corners
        mine = {n.id for n in self.path(design.id)}
        inner = {node.corners for node, above in self.walk() if isinstance(node, Design) and node.id != design.id
                 and all(n.included for n in (*above[1:], node) if n.id not in mine) and contains(corners, node.corners)}
        # One inside another opening makes no difference
        return sorted(i for i in inner if not any(contains(o, i) for o in inner))

    def ground(self, design: Design, corners: tuple[Point, ...] | None = None) -> Polygon:
        """The part of a design's shape that is its own: without its openings."""
        corners = corners or design.corners
        openings = self.openings(design, corners)
        return Ground(corners, openings) if openings else Polygon(list(corners))

    def names(self) -> set[str]:
        return {node.name for node, _ in self.walk()}

    # Changing the tree

    def change(self, node_id: str, change: Callable[[Node], Node]) -> "Project":
        """Replace one node (or the project itself) with a changed copy."""
        def visit(node):
            if node.id == node_id:
                return change(node)
            if not hasattr(node, "children"):
                return node
            children = tuple(visit(c) for c in node.children)
            same = all(a is b for a, b in zip(children, node.children))
            return node if same else replace(node, children=children)
        self.find(node_id)      # raises KeyError if it is missing
        return visit(self)

    def insert(self, parent_id: str, node: Node, index: int | None = None) -> "Project":
        """Put a node inside the project or a region, at the end unless index is given."""
        def add(parent):
            if isinstance(parent, Design):
                raise ValueError("Nothing can be placed inside a design")
            at = len(parent.children) if index is None else index
            return replace(parent, children=(*parent.children[:at], node, *parent.children[at:]))
        return self.change(parent_id, add)

    def remove(self, node_id: str) -> "Project":
        return self.change(self.parent(node_id).id, lambda parent: replace(
            parent, children=tuple(c for c in parent.children if c.id != node_id)))

    def move(self, node_id: str, parent_id: str, index: int | None = None) -> "Project":
        """Move a node to another parent, or to another place in its own.

        index counts the parent's children without the moved node.
        """
        if node_id in (above.id for above in self.path(parent_id)):
            raise ValueError("A region cannot be moved into itself")
        return self.remove(node_id).insert(parent_id, self.find(node_id), index)

    def shift(self, node_id: str, dx: float, dy: float) -> "Project":
        """Move a shape on the canvas."""
        return self.transform(node_id, lambda p: (p[0] + dx, p[1] + dy))

    def transform(self, node_id: str, move: Callable[[Point], Point]) -> "Project":
        """Change where every point of a shape is. A region takes everything inside it along."""
        def visit(node):
            changes = {"corners": tuple(map(move, node.corners)), "label": node.label and move(node.label)}
            if isinstance(node, Region):
                changes["children"] = tuple(visit(c) for c in node.children)
            return replace(node, **changes)
        return self.change(node_id, visit)

    # New nodes

    def new_region(self) -> Region:
        """It starts one unit inside the project's outline, so that both can be seen."""
        inset = min(FEET_PER_METER if self.metric else 1.0, self.width / 4, self.height / 4)
        x, y = self.width / 2 - inset, self.height / 2 - inset
        return Region(_numbered("Region", self.names()), ((-x, -y), (x, -y), (x, y), (-x, y)))

    def new_design(self, parent_id: str) -> Design:
        return Design(_numbered("Design", self.names()), self.starting_square(parent_id))

    def starting_square(self, parent_id: str, ignore: str | None = None) -> tuple[Point, ...]:
        """A 10 ft (3 m) square in the middle of the parent, moved a little if one is there already."""
        parent = self.find(parent_id)
        if isinstance(parent, Project):
            left, bottom, right, top = -self.width / 2, -self.height / 2, self.width / 2, self.height / 2
        else:
            xs, ys = zip(*parent.corners)
            left, bottom, right, top = min(xs), min(ys), max(xs), max(ys)
        side = min(3 * FEET_PER_METER if self.metric else 10.0, right - left, top - bottom)
        x, y = (left + right - side) / 2, (bottom + top - side) / 2
        square = ((x, y), (x + side, y), (x + side, y + side), (x, y + side))
        taken = {c.corners for c in parent.children if isinstance(c, Design) and c.id != ignore}
        while square in taken:
            square = shifted(square, *self.nudge)
        return square

    @property
    def nudge(self) -> Point:
        """How far a copy is moved from its original: right and down."""
        step = 0.5 * FEET_PER_METER if self.metric else 2.0
        return step, -step

    def copy_of(self, node: Node) -> Node:
        """A copy that can be added to this project: new IDs, unique names, moved a little."""
        taken = self.names()

        def copy(original):
            name = original.name
            if name in taken:
                number = 2
                while f"{name} {number}" in taken:
                    number += 1
                name = f"{name} {number}"
            taken.add(name)
            changes = dict(id=new_id(), name=name, corners=shifted(original.corners, *self.nudge),
                           label=_shifted_label(original, *self.nudge))
            if isinstance(original, Region):
                changes["children"] = tuple(copy(c) for c in original.children)
            else:
                changes["seed"] = new_seed()
            return replace(original, **changes)
        return copy(node)


def shifted(corners: tuple[Point, ...], dx: float, dy: float) -> tuple[Point, ...]:
    return tuple((x + dx, y + dy) for x, y in corners)


def _shifted_label(node: Node, dx: float, dy: float) -> Point | None:
    return node.label and (node.label[0] + dx, node.label[1] + dy)


def _numbered(word: str, taken: set[str]) -> str:
    used = {int(m.group(1)) for name in taken if (m := re.fullmatch(rf"{word} (\d+)", name))}
    return f"{word} {next(n for n in range(1, len(used) + 2) if n not in used)}"
