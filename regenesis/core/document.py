"""An open project: its current state, undo history and file."""

from collections.abc import Callable, Iterable, Set
from dataclasses import dataclass, replace
from pathlib import Path

from regenesis.core.database import Database, Locality
from regenesis.core.filters import WATER_DEPTHS
from regenesis.core.geometry import Point, Polygon
from regenesis.core.my_plants import MyPlants
from regenesis.core.project import (DESIGN_TYPES, PROPERTY_NAMES, Design, Node, Project, Region,
                                    check_color, check_property)
from regenesis.core.project_file import read_project, write_project


@dataclass(frozen=True)
class _Step:
    label: str
    project: Project            # after the step
    merge: object = None        # steps in a row with the same value become one


class Document:
    """Every edit goes through here, so that it can be undone.

    on_change, if set, is called after each edit, undo or redo.
    """

    def __init__(self, project: Project | None = None, path: Path | None = None, ui_state: dict | None = None):
        project = project or Project()
        self._steps = [_Step("", project)]
        self._at = 0
        self._saved: Project | None = project
        self.path = path
        self.ui_state = ui_state or {}      # what was selected, zoom and so on; not undoable
        self.read_only = False              # then edits are ignored
        self.news: list[tuple[bool, str]] | None = None if path else []     # see Databases.news; None until asked for
        self.on_change: Callable[[], None] = lambda: None

    @property
    def project(self) -> Project:
        return self._steps[self._at].project

    # Undo and redo

    @property
    def undo_label(self) -> str | None:
        """What Undo would take back, such as "Add Design". None if there is nothing to undo."""
        return self._steps[self._at].label if self._at else None

    @property
    def redo_label(self) -> str | None:
        return self._steps[self._at + 1].label if self._at + 1 < len(self._steps) else None

    def undo(self) -> None:
        if self._at:
            self._at -= 1
            self.on_change()

    def redo(self) -> None:
        if self._at + 1 < len(self._steps):
            self._at += 1
            self.on_change()

    def _do(self, label: str, project: Project, merge: object = None) -> None:
        if self.read_only or project == self.project:
            return
        last = self._steps[self._at]
        if merge is not None and last.merge == merge:
            self._at -= 1       # replace the last step
        self._steps[self._at + 1:] = [_Step(label, project, merge)]
        self._at += 1
        self.on_change()

    def end_merge(self) -> None:
        """Make the next edit a separate undo step, even if it is like the last one."""
        self._steps[self._at] = replace(self._steps[self._at], merge=None)

    # Files

    @property
    def modified(self) -> bool:
        """True if there are changes that are not in the file."""
        return self.project is not self._saved

    @classmethod
    def open(cls, path: Path) -> "Document":
        project, ui_state = read_project(path)
        return cls(project, Path(path), ui_state)

    @classmethod
    def unsaved(cls, project: Project, ui_state: dict) -> "Document":
        """A project that has never been in a file, but has something to save."""
        document = cls(project, None, ui_state)
        document._saved = None
        return document

    def recover(self, project: Project) -> None:
        """Bring back changes that were not saved."""
        self._do("Recover Changes", project)

    def save(self, path: Path | None = None, own_plants: tuple[MyPlants, ...] | None = None) -> None:
        """Save to the given file, which becomes the project's file, or to the one it already has.

        own_plants is a copy of the users' own plants in the project, so that others can open it.
        """
        path = Path(path) if path else self.path
        if path is None:
            raise ValueError("The project has not been saved before, so it needs a file name")
        write_project(path, self.project, self.ui_state, own_plants)
        self.path, self._saved, self.news = path, self.project, []
        self.end_merge()

    # The tree. Methods that add a node return its ID.

    def add_region(self, parent_id: str) -> str:
        region = self.project.new_region()
        self._do("Add Region", self.project.insert(parent_id, region))
        return region.id

    def add_design(self, parent_id: str) -> str:
        design = self.project.new_design(parent_id)
        self._do("Add Design", self.project.insert(parent_id, design))
        return design.id

    def rename(self, node_id: str, name: str) -> None:
        """An empty name is ignored."""
        if name := name.strip():
            self._do(f"Rename {self._kind(node_id)}", self._changed(node_id, name=name))

    def delete(self, node_id: str) -> None:
        self._do(f"Delete {self._kind(node_id)}", self.project.remove(node_id))

    def cut(self, node_id: str) -> Node:
        """Remove a node and return it, for pasting."""
        node = self.project.find(node_id)
        self._do(f"Cut {self._kind(node_id)}", self.project.remove(node_id))
        return node

    def paste(self, node: Node, target_id: str) -> str:
        """Paste into a project or region, or just below a design or the node that was copied."""
        target = self.project.find(target_id)
        copy = self.project.copy_of(node)
        inside = not isinstance(target, Design) and target_id != node.id
        self._do(f"Paste {_kind(node)}", self.project.insert(target_id, copy) if inside
                 else self._insert_below(target_id, copy))
        return copy.id

    def duplicate(self, node_id: str) -> str:
        copy = self.project.copy_of(self.project.find(node_id))
        self._do(f"Duplicate {self._kind(node_id)}", self._insert_below(node_id, copy))
        return copy.id

    def move(self, node_id: str, parent_id: str, index: int | None = None) -> None:
        """index counts the parent's other children. The end is used if it is not given."""
        self._do(f"Move {self._kind(node_id)}", self.project.move(node_id, parent_id, index))

    def set_included(self, node_id: str, included: bool) -> None:
        self._do("Include in Project" if included else "Leave Out of Project",
                 self._changed(node_id, included=included))

    # Properties

    def set_property(self, node_id: str, name: str, value: object) -> None:
        """Set a shared property on a region or design, or the project's default for it.

        Spacing is changed in small steps, so changes in a row are one undo step. Call end_merge after them.
        """
        check_property(name, value)
        node = self.project.find(node_id)
        field = "defaults" if isinstance(node, Project) else "overrides"
        self._do(f"Change {PROPERTY_NAMES[name]}",
                 self._changed(node_id, **{field: {**getattr(node, field), name: value}}),
                 merge=(name, node_id) if name == "spacing" else None)

    def inherit(self, node_id: str, name: str, inherit: bool = True) -> None:
        """Follow the parent's value, or keep the present value whatever the parent does."""
        overrides = dict(self.project.find(node_id).overrides)
        if inherit:
            overrides.pop(name, None)
        else:
            overrides.setdefault(name, self.project.value(node_id, name))
        self._do(f"Inherit {PROPERTY_NAMES[name]}" if inherit else f"Stop Inheriting {PROPERTY_NAMES[name]}",
                 self._changed(node_id, overrides=overrides))

    def set_location(self, lat: float, lng: float, db: Database | None) -> None:
        """Set the location, to two decimals, and choose the county it is in.

        Changes while typing are one undo step. Call end_merge when done.
        """
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise ValueError("Latitude must be between -90 and 90, and longitude between -180 and 180")
        lat, lng = round(lat, 2), round(lng, 2)
        if (lat, lng) == (self.project.lat, self.project.lng) and self.project.home_county:
            return      # keep a county the user chose
        self._do("Change Location", replace(self.project, lat=lat, lng=lng, home_county=_home(db, lat, lng)),
                 merge="location")

    def set_home_county(self, key: str) -> None:
        self._do("Change Home County", replace(self.project, home_county=key))

    def set_database(self, folder: str | None, db: Database | None) -> None:
        """Use the plant database in a folder, or the default one if folder is None. db is that database."""
        p = self.project
        home = p.home_county or _home(db, p.lat, p.lng)
        self._do("Change Database", replace(p, database=folder, home_county=home))

    def set_locality(self, locality: Locality) -> None:
        self._do("Change Locality Preference", replace(self.project, locality=locality))

    def set_size(self, width: float, height: float) -> None:
        if not (width > 0 and height > 0):
            raise ValueError("The project's width and depth must be more than zero")
        self._do("Change Project Size", replace(self.project, width=float(width), height=float(height)))

    def set_north(self, angle: float | None) -> None:
        """Where north is, in degrees clockwise from the top of the canvas. None if not known."""
        self._do("Change North Angle", replace(self.project, north=None if angle is None else float(angle) % 360))

    def set_units(self, *, metric: bool | None = None, kilometers: bool | None = None) -> None:
        changes = {k: v for k, v in (("metric", metric), ("kilometers", kilometers)) if v is not None}
        self._do("Change Units", replace(self.project, **changes))

    def set_plant_colors(self, plant_ids: Iterable[str], color: str | None) -> None:
        """Show plants in a color of the user's choice ("#rrggbb") all over the project, or in their own if None."""
        colors = {p: c for p, c in self.project.colors.items() if p not in (plant_ids := set(plant_ids))}
        if color:
            colors |= dict.fromkeys(plant_ids, check_color(color))
        self._do("Change Plant Color" if color else "Reset Plant Color", replace(self.project, colors=colors))

    # Designs

    def set_design_type(self, node_id: str, design_type: str) -> None:
        if design_type not in DESIGN_TYPES:
            raise ValueError(f"{design_type!r} is not a design type")
        self._do("Change Design Type", self._changed(node_id, design_type=design_type))

    def set_water_depth(self, node_id: str, depth: str | None) -> None:
        """How deep the water is where this design lies, or None for any depth."""
        if depth is not None and depth not in WATER_DEPTHS:
            raise ValueError(f"{depth!r} is not a water depth")
        self._do("Change Water Depth", self._changed(node_id, water_depth=depth))

    def set_macro(self, node_id: str, text: str) -> None:
        """Typing without a pause is one undo step. Call end_merge at a pause."""
        self._do("Edit Macro", self._changed(node_id, macro=text), merge=("macro", node_id))

    def turn_plants(self, node_id: str, plant_ids: Iterable[str], on: bool, macro_enabled: Set[str] = frozenset()) -> None:
        """Switch plants on or off by hand. macro_enabled are those that macro lines turn on."""
        design, plants = self.project.find(node_id), frozenset(plant_ids)
        turned_on = design.turned_on | plants if on else design.turned_on - plants
        turned_off = design.turned_off - plants if on else design.turned_off | (plants & macro_enabled)
        self._do(("Enable" if on else "Disable") + (" Plant" if len(plants) == 1 else " Plants"),
                 self._changed(node_id, turned_on=turned_on, turned_off=turned_off))

    def clear_design(self, node_id: str) -> None:
        self._do("Clear Plants and Macros", self._changed(
            node_id, macro="", turned_on=frozenset(), turned_off=frozenset()))

    # Shapes

    def set_corners(self, node_id: str, corners: Iterable[Point], label: str = "Change Shape") -> None:
        self._do(label, self._changed(node_id, corners=tuple(Polygon(list(corners)).corners)))

    def shift(self, node_id: str, dx: float, dy: float) -> None:
        """Move a shape. A region takes everything inside it along."""
        self._do(f"Move {self._kind(node_id)}", self.project.shift(node_id, dx, dy))

    def transform(self, node_id: str, move: Callable[[Point], Point], label: str) -> None:
        """Rotate or mirror a shape. A region takes everything inside it along."""
        self._do(label, self.project.transform(node_id, move))

    def set_label(self, node_id: str, place: Point) -> None:
        """Put the middle of a name at a place on the canvas."""
        self._do("Move Label", self._changed(node_id, label=place))

    def reset_shape(self, node_id: str) -> None:
        """The label goes back to its usual place too."""
        if isinstance(self.project.find(node_id), Region):
            corners = self.project.new_region().corners
        else:
            corners = self.project.starting_square(self.project.parent(node_id).id, ignore=node_id)
        self._do("Reset Shape", self._changed(node_id, corners=corners, label=None))

    # Helpers

    def _changed(self, node_id: str, **changes) -> Project:
        return self.project.change(node_id, lambda node: replace(node, **changes))

    def _insert_below(self, node_id: str, node: Node) -> Project:
        parent = self.project.parent(node_id)
        index = [c.id for c in parent.children].index(node_id) + 1
        return self.project.insert(parent.id, node, index)

    def _kind(self, node_id: str) -> str:
        return _kind(self.project.find(node_id))


def _home(db: Database | None, lat: float | None, lng: float | None) -> str | None:
    county = db.home_county(lat, lng) if db and lat is not None else None
    return county.key if county else None


def _kind(node: Project | Node) -> str:
    return type(node).__name__
