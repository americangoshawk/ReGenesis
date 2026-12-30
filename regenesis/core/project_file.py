"""Reading and writing .rgp files, which are JSON."""

import json
import math
import os
import tempfile
from dataclasses import replace
from pathlib import Path

from regenesis import __version__
from regenesis.core.database import Locality
from regenesis.core.filters import WATER_DEPTHS
from regenesis.core.my_plants import MyPlants, read_plants
from regenesis.core.project import (DEFAULT_PROPERTIES, DESIGN_TYPES, Design, Node, Project, Region,
                                    check_color, check_property)

FORMAT = "ReGenesis project"
FORMAT_VERSION = 1      # raise this when older versions of the app could not read the file


class ProjectFileError(Exception):
    """The file cannot be opened. The message is written for the user."""


def write_project(path: Path, project: Project, ui_state: dict, own_plants: tuple[MyPlants, ...] | None = None) -> None:
    """Save the project. own_plants is a copy of the users' own plants in it. If anything goes wrong, the file that was there before is kept."""
    path = Path(path)
    data = {"format": FORMAT, "format_version": FORMAT_VERSION, "saved_by": __version__,
            "project": _project_data(project), "ui_state": ui_state,
            "my_plants": [part.data() for part in (project.borrowed if own_plants is None else own_plants)]}
    text = json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        # A temporary file is private, so give it the permissions a normal file would have
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(temporary, path.stat().st_mode & 0o777 if path.exists() else 0o666 & ~umask)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def read_project(path: Path) -> tuple[Project, dict]:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ProjectFileError(f"'{path.name}' could not be opened: {error.strerror}.") from error
    except ValueError as error:
        raise ProjectFileError(f"'{path.name}' is damaged or is not a ReGenesis project.") from error
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ProjectFileError(f"'{path.name}' is not a ReGenesis project.")
    version = data.get("format_version")
    if isinstance(version, int) and version > FORMAT_VERSION:
        raise ProjectFileError(f"'{path.name}' was saved by a newer version of ReGenesis "
                               f"({data.get('saved_by', 'unknown')}). Update ReGenesis to open it.")
    try:
        project = _read_project(data["project"])
        project = replace(project, borrowed=tuple(filter(None, map(read_plants, data.get("my_plants") or []))))
        ui_state = data.get("ui_state") or {}
        if not isinstance(ui_state, dict):
            raise ValueError("ui_state")
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ProjectFileError(f"'{path.name}' is damaged and could not be read ({error}).") from error
    return project, ui_state


def _project_data(p: Project) -> dict:
    return {"id": p.id, "name": p.name, "lat": p.lat, "lng": p.lng, "home_county": p.home_county,
            "locality": p.locality.value, "metric": p.metric, "kilometers": p.kilometers,
            "width_ft": p.width, "height_ft": p.height, "north_angle": p.north,
            "defaults": dict(p.defaults), "database": p.database,
            "label_ft": p.label and list(p.label), "plant_colors": dict(p.colors),
            "children": [_node_data(c) for c in p.children]}


def _node_data(n: Node) -> dict:
    data = {"type": "region" if isinstance(n, Region) else "design", "id": n.id, "name": n.name,
            "included": n.included, "properties": dict(n.overrides), "corners_ft": [list(c) for c in n.corners],
            "label_ft": n.label and list(n.label)}
    if isinstance(n, Region):
        data["children"] = [_node_data(c) for c in n.children]
    else:
        data |= {"design_type": n.design_type, "macro": n.macro, "plants_on": sorted(n.turned_on),
                 "plants_off": sorted(n.turned_off), "seed": n.seed,
                 "water_depth": n.water_depth}
    return data


def _read_project(d: dict) -> Project:
    defaults = {**DEFAULT_PROPERTIES, **_properties(d["defaults"])}
    lat, lng = d["lat"], d["lng"]
    north = d.get("north_angle")        # not in files from before 2026-12-27
    project = Project(
        id=_text(d["id"]), name=_text(d["name"]), lat=None if lat is None else _number(lat),
        lng=None if lng is None else _number(lng),
        home_county=None if d["home_county"] is None else _text(d["home_county"]),
        locality=Locality(d["locality"]), metric=bool(d["metric"]), kilometers=bool(d["kilometers"]),
        width=_number(d["width_ft"]), height=_number(d["height_ft"]), defaults=defaults,
        north=None if north is None else _number(north) % 360,
        database=None if d.get("database") is None else _text(d["database"]), label=_label(d),
        colors={_text(p): check_color(_text(c)) for p, c in d.get("plant_colors", {}).items()},
        children=tuple(_read_node(c) for c in d["children"]))
    ids = [project.id, *(node.id for node, _ in project.walk())]
    if len(ids) != len(set(ids)):
        raise ValueError("two parts of the project have the same ID")
    return project


def _read_node(d: dict) -> Node:
    corners = tuple((_number(x), _number(y)) for x, y in d["corners_ft"])
    if len(corners) < 3:
        raise ValueError("a shape has fewer than three corners")
    common = dict(id=_text(d["id"]), name=_text(d["name"]), included=bool(d["included"]),
                  overrides=_properties(d["properties"]), corners=corners, label=_label(d))
    if d["type"] == "region":
        return Region(**common, children=tuple(_read_node(c) for c in d["children"]))
    if d["type"] != "design" or d["design_type"] not in DESIGN_TYPES:
        raise ValueError("unknown kind of design")
    depth = d.get("water_depth")        # not in files from before 2026-12-28
    if depth is not None and depth not in WATER_DEPTHS:
        raise ValueError("unknown water depth")
    return Design(**common, design_type=d["design_type"], macro=_text(d["macro"]),
                  turned_on=frozenset(map(_text, d["plants_on"])), turned_off=frozenset(map(_text, d["plants_off"])),
                  seed=int(d["seed"]), water_depth=depth)


def _label(d: dict) -> tuple[float, float] | None:
    if d.get("label_ft") is None:       # also in files from before labels could be moved
        return None
    x, y = d["label_ft"]
    return _number(x), _number(y)


def _properties(d: dict) -> dict:
    for name, value in d.items():
        check_property(name, value)
    return dict(d)


def _text(value) -> str:
    if not isinstance(value, str):
        raise TypeError(f"expected text, found {value!r}")
    return value


def _number(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise TypeError(f"expected a number, found {value!r}")
    return float(value)
