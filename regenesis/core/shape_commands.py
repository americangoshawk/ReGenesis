"""The commands typed in the Console, which change the selected shape. See SPEC, "Console Panel Canvas Commands"."""

import math
import re

from regenesis.core.document import Document
from regenesis.core.geometry import Polygon
from regenesis.core.project import FEET_PER_METER, Project

# Each command with what follows it, how many numbers that is, and what it does
COMMANDS = {"dx": ("<distance>", 1, "Move right, or left if negative."),
            "dy": ("<distance>", 1, "Move up, or down if negative."),
            "dxy": ("<x> <y>", 2, "Move in both directions."),
            "x": ("<position>", 1, "Set the selected vertex's x."),
            "y": ("<position>", 1, "Set the selected vertex's y."),
            "xy": ("<x> <y>", 2, "Set both x and y of the selected vertex."),
            "del": ("", 0, "Delete the selected vertex."),
            "rot": ("<degrees>", 1, "Rotate clockwise, or the other way if negative."),
            "fliph": ("", 0, "Mirror left to right."),
            "flipv": ("", 0, "Mirror top to bottom.")}
HELP = "\n".join(f"{f'{name} {what}':<16}{does}" for name, (what, _, does) in COMMANDS.items()) + (
    "\ndx, dy and dxy move the selected vertex, or the whole shape if no vertex is selected."
    "\nTwo numbers can be separated by a space or a comma, such as dxy 2 3 or dxy 2,3."
    "\nPositions are measured from the origin, the center of the project.")
FARTHEST = 1e6


class CommandError(Exception):
    """The command cannot be carried out. The message is written for the user."""


def run_command(line: str, document: Document, node_id: str, vertex: int | None) -> str:
    """Carry out a command on a region or design, and return what was done. Lengths are in the project's units."""
    word, *rest = re.split(r"[\s,]+", line.strip().rstrip(","))
    name = word.lower()
    if name == "help":
        return HELP
    if name not in COMMANDS:
        raise CommandError(f"Unknown command: {word}. Type help for a list of commands.")
    if document.read_only:
        raise CommandError("This project is read-only.")
    what, count, _ = COMMANDS[name]
    try:
        numbers = [float(text) for text in rest]
    except ValueError:
        numbers = [math.nan]
    if not all(abs(n) <= FARTHEST for n in numbers):        # also false for "nan"
        raise CommandError("Invalid argument: expected a number.")
    if len(numbers) != count:
        raise CommandError(f"Type it like this: {f'{name} {what}'.strip()}")
    project = document.project
    node = project.find(node_id)
    if isinstance(node, Project):
        raise CommandError("Select a region or design first.")
    unit, unit_name = (FEET_PER_METER, "m") if project.metric else (1.0, "ft")
    if name in ("x", "y", "xy"):
        if vertex is None:
            raise CommandError("No vertex selected. Click a vertex handle on the canvas first.")
        x, y = node.corners[vertex]
        to = {"x": (numbers[0] * unit, y), "y": (x, numbers[0] * unit), "xy": tuple(n * unit for n in numbers)}[name]
        _move_vertex(document, node, vertex, to)
        return f"Moved the selected vertex to ({_short(to[0] / unit)}, {_short(to[1] / unit)}) {unit_name}"
    if name == "del":
        if vertex is None:
            raise CommandError("No vertex selected. Click a vertex handle on the canvas first.")
        if len(node.corners) <= 3:
            raise CommandError("A shape needs at least three vertices.")
        document.set_corners(node_id, node.corners[:vertex] + node.corners[vertex + 1:], "Delete Vertex")
        return "Deleted the selected vertex"
    if name in ("dx", "dy", "dxy"):
        dx, dy = {"dx": (*numbers, 0.0), "dy": (0.0, *numbers), "dxy": numbers}[name]
        if vertex is None:
            document.shift(node_id, dx * unit, dy * unit)
        else:
            x, y = node.corners[vertex]
            _move_vertex(document, node, vertex, (x + dx * unit, y + dy * unit))
        moved = f"'{node.name}'" if vertex is None else "the selected vertex"
        return f"Moved {moved} by ({_short(dx)}, {_short(dy)}) {unit_name}"
    shape = Polygon(list(node.corners))
    if name == "rot":
        (cx, cy), angle = shape.centroid, math.radians(-numbers[0])
        cos, sin = math.cos(angle), math.sin(angle)
        document.transform(node_id, lambda p: _tidy(cx + (p[0] - cx) * cos - (p[1] - cy) * sin,
                                                    cy + (p[0] - cx) * sin + (p[1] - cy) * cos), "Rotate Shape")
        return f"Rotated '{node.name}' {_short(abs(numbers[0]))}° {'counter-clockwise' if numbers[0] < 0 else 'clockwise'}"
    left, bottom, right, top = shape.bounds
    if name == "fliph":
        document.transform(node_id, lambda p: _tidy(left + right - p[0], p[1]), "Mirror Shape")
        return f"Mirrored '{node.name}' left to right"
    document.transform(node_id, lambda p: _tidy(p[0], bottom + top - p[1]), "Mirror Shape")
    return f"Mirrored '{node.name}' top to bottom"


def _move_vertex(document: Document, node, vertex: int, to: tuple[float, float]) -> None:
    document.set_corners(node.id, (*node.corners[:vertex], to, *node.corners[vertex + 1:]), "Move Vertex")


def _tidy(x: float, y: float) -> tuple[float, float]:
    """Four quarter turns must end exactly where they began."""
    return round(x, 9) + 0.0, round(y, 9) + 0.0


def _short(number: float) -> str:
    return f"{round(number, 2) + 0.0:g}" if abs(number) < 1e5 else f"{number:.0f}"
