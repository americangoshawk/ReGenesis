"""The canvas. In the Design Editor regions and designs are drawn and shaped; in the Bloom Movie their plants bloom.

The scene is measured in feet from the center of the project, with y up, like the project itself.
"""

import math
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import (QFrame, QGraphicsItem, QGraphicsPolygonItem, QGraphicsScene, QGraphicsView)

from regenesis.core.document import Document
from regenesis.core.geometry import Point, Polygon, grid_steps, nearest_on_outline, snap
from regenesis.core.plants import MONTHS, Plant
from regenesis.core.project import FEET_PER_METER, Design, Node, Project, Region, shifted
from regenesis.ui.blooms import SHAPES, bloom_picture, draw_bloom, shade
from regenesis.ui.plans import Plans
from regenesis.ui.style import ACCENT, CANVAS, GRID, GRID_FINE, GRID_MIDDLE, ORIGIN, TEXT, plant_color
from regenesis.ui.workspace import Workspace

FILLS = {"plants": "#2E7D32", "turf grass": "#A5D6A7", "pathway": "#D7CCA0", "hard surface": "#BDBDBD",
         "building": "#F5F0E8", "water": "#64B5F6"}
FILL_OPACITY = .4
LAYERS = {"turf grass": 1, "hard surface": 2, "pathway": 3, "building": 4, "plants": 5, "water": 5}    # bottom to top
MARGIN = 36             # pixels around the project when it is fitted to the window
ZOOM_STEP = 1.25
NAME_HEIGHT = 14        # pixels
NORTH_SIZE = 56         # pixels across, for the north arrow
FOLIAGE, FOLIAGE_EDGE = "#9cc497", "#6f9c6a"
SHAPE_FROM = 16         # pixels; a smaller bloom is drawn as a dot
PICTURE_UP_TO = 240     # pixels; a larger bloom is drawn afresh each time, to save memory
VIEWED_OUTLINES = {Project: .35, Region: .45, Design: .7}       # opacity in the Bloom Movie
VERTEX_REACH, EDGE_REACH, DRAG_START = 8, 6, 4      # pixels


@dataclass
class _Press:
    """What the mouse button went down on."""
    kind: str                   # "vertex", "edge", "drop" (put down the vertex being carried) or "empty"
    at: QPointF
    place: Point                # the same in the project, even if the view moves meanwhile
    center: Point               # of the view, for panning
    vertex: int = 0
    selecting: bool = False     # the same press selected the shape
    dragging: bool = False


class PlantsItem(QGraphicsItem):
    """The plants of one bed, each a circle as wide as the plant grows."""

    def __init__(self, circles: list[tuple[float, float, float, str]], bed: QGraphicsPolygonItem):
        super().__init__(bed)           # so that they move and fade with their bed
        self._groups: dict[str, list[QRectF]] = {}
        for x, y, radius, color in circles:
            self._groups.setdefault(color, []).append(QRectF(x - radius, y - radius, 2 * radius, 2 * radius))
        self._bounds = QRectF()
        for boxes in self._groups.values():
            for box in boxes:
                self._bounds |= box
        self._bounds.adjust(-1, -1, 1, 1)

    def boundingRect(self) -> QRectF:
        return self._bounds

    def paint(self, painter: QPainter, option, widget=None) -> None:
        for color, boxes in self._groups.items():
            pen = QPen(QColor(color).darker(165), 1)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(_faded(color, .75))
            for box in boxes:
                painter.drawEllipse(box)


def _circle(painter: QPainter, color: str, at: QPointF, radius: float) -> None:
    """A plant the way PlantsItem draws it, in pixels."""
    painter.setPen(QPen(QColor(color).darker(165), 1))
    painter.setBrush(_faded(color, .75))
    painter.drawEllipse(at, radius, radius)


@dataclass(frozen=True)
class _Bloom:
    place: QPointF
    radius: float           # feet
    color: str
    form: tuple[str, str]
    months: tuple[int, ...]     # empty for a plant without flowers


class BloomsItem(QGraphicsItem):
    """The plants of one bed with their flowers: those of the month in the Bloom Movie, all of them in the Design Editor."""

    def __init__(self, blooms: list[_Bloom], canvas: "Canvas", bed: QGraphicsPolygonItem):
        super().__init__(bed)
        self.canvas, self.blooms = canvas, blooms
        self._bounds = QRectF()
        for b in blooms:
            self._bounds |= QRectF(b.place.x() - b.radius, b.place.y() - b.radius, 2 * b.radius, 2 * b.radius)
        self._bounds.adjust(-1, -1, 1, 1)

    def boundingRect(self) -> QRectF:
        return self._bounds

    def paint(self, painter: QPainter, option, widget=None) -> None:
        to_screen, scale, whole = painter.worldTransform(), self.canvas.scale_now, painter.opacity()
        painter.resetTransform()        # in pixels, because y is up in the project but down in the shapes
        view = QRectF(self.canvas.viewport().rect())
        seen, month, flowers = [], self.canvas.month, self.canvas.flowers
        for bloom in self.blooms:
            at, r = to_screen.map(bloom.place), bloom.radius * scale
            if view.intersects(QRectF(at.x() - r, at.y() - r, 2 * r, 2 * r)):
                if month is None and (2 * r < SHAPE_FROM or bloom.form not in SHAPES):
                    _circle(painter, bloom.color, at, r)
                else:
                    seen.append((bloom, at, r, month is None or month in bloom.months))
        painter.setPen(QPen(QColor(FOLIAGE_EDGE), 1))
        painter.setBrush(QColor(FOLIAGE))
        for _, at, r, blooms in seen:
            painter.setOpacity(whole * (.45 if blooms else .8))
            painter.drawEllipse(at, r, r)
        painter.setOpacity(whole)
        for bloom, at, r, blooms in seen:
            if not blooms:
                continue
            if not flowers or 2 * r < SHAPE_FROM or bloom.form not in SHAPES:
                painter.setPen(QPen(QColor(shade(bloom.color, -.35)), 1))
                painter.setBrush(QColor(bloom.color))
                painter.drawEllipse(at, r, r)
            elif 2 * r <= PICTURE_UP_TO:
                size = round(2 * r)
                painter.drawPixmap(at - QPointF(size / 2, size / 2),
                                   bloom_picture(*bloom.form, bloom.color, size, self.canvas.devicePixelRatioF()))
            else:
                painter.save()
                painter.translate(at)
                painter.scale(r, r)
                draw_bloom(painter, *bloom.form, bloom.color)
                painter.restore()


class Canvas(QGraphicsView):
    changed = Signal()          # grid, origin, zoom or selected vertex
    status = Signal(str, str)   # a hint, and measurements

    def __init__(self, workspace: Workspace, plans: Plans):
        super().__init__()
        self.plans = plans
        self.setScene(QGraphicsScene(self))
        self.workspace = workspace
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.month: int | None = None       # shown in the Bloom Movie, 0 if nothing blooms; None in the Design Editor
        self.vertex: int | None = None      # the selected vertex of the active shape
        self.carrying = False               # the selected vertex follows the mouse until the next click
        self._press: _Press | None = None
        self._preview: tuple[Point, ...] | None = None      # the active shape while it is being changed
        self._dragged: Point = (0, 0)       # how far the active shape is being dragged
        self.moving_label = False           # the next click picks up the label, and the one after puts it down
        self._label: Point | None = None    # the middle of the label while it is held
        self._label_press: QPointF | None = None        # where it was picked up, until the button is released
        self._pointed: str | None = None    # the node under the mouse
        self._grip = QPointF()              # from the mouse to the middle of the label
        self._mouse: QPointF | None = None  # None when the mouse is elsewhere
        self._items: dict[str, QGraphicsPolygonItem] = {}
        self._plants: dict[str, PlantsItem] = {}
        self._shown: tuple[str, int] | None = None          # the active shape and its number of vertices
        self._just_selected = False
        workspace.selection_changed.connect(self.refresh)
        workspace.preferences.changed.connect(self.refresh)
        plans.changed.connect(self._show_plants)
        workspace.project_changed.connect(lambda document: document is workspace.document and self.refresh())
        self.refresh()

    # What is shown

    @property
    def project(self) -> Project | None:
        return self.workspace.document.project if self.workspace.document else None

    @property
    def active(self) -> Region | Design | None:
        """The shape being edited. A project's own outline is changed in the Properties panel."""
        node = None if self.viewing or self.workspace.document and self.workspace.document.read_only else self.workspace.node
        return node if isinstance(node, (Region, Design)) else None

    @property
    def busy(self) -> bool:
        """Whether something is being moved with the mouse."""
        return self._press is not None or self.carrying or self.moving_label

    @property
    def viewing(self) -> bool:
        """Whether this is the Bloom Movie. Nothing can be changed with the mouse there."""
        return self.month is not None

    def set_month(self, month: int | None) -> None:
        """Show a month in the Bloom Movie, or go back to the Design Editor if None."""
        switched = (month is None) != (self.month is None)
        self.month = month
        self.refresh() if switched else self.viewport().update()

    def viewed_designs(self) -> list[Design]:
        """The designs whose plants the Bloom Movie shows: the selected one, or all in the selected region or project."""
        node = self.workspace.node
        if isinstance(node, Design):
            return [node] if node.holds_plants else []
        return self.project.designs(node.id) if node else []

    @property
    def corners(self) -> tuple[Point, ...]:
        """The active shape as shown, including a change that is under way."""
        return self._preview or self.active.corners

    @property
    def unit(self) -> float:
        """Feet in one of the project's units."""
        return FEET_PER_METER if self.project.metric else 1.0

    def _stack(self, raise_active: bool = True) -> list[Node]:
        """Every region and design from bottom to top."""
        nodes, active = stacked(self.project), self.active if raise_active else None
        around = self.project.around        # what lies inside the active design stays above it
        return sorted(nodes, key=lambda n: active is not None and (n is active or active in around.get(n.id, ())))

    def refresh(self) -> None:
        """Draw the project as it is now. Anything half done with the mouse is dropped."""
        self._press = self._preview = None
        self.carrying = self.moving_label = False
        self._label = self._label_press = None
        self._dragged = 0, 0
        shown = (self.active.id, len(self.active.corners)) if self.active else None
        if shown != self._shown:
            self._shown, self.vertex = shown, None
        self.scene().clear()
        self._items, self._plants = {}, {}
        if self.project:
            x, y = self.project.width / 2, self.project.height / 2
            self._add(self.project, ((-x, -y), (x, -y), (x, y), (-x, y)))
            for node in self._stack():
                self._add(node, node.corners)
            self._show_plants()
            reach = 40 * max(self.project.width, self.project.height)
            self.setSceneRect(-reach, -reach, 2 * reach, 2 * reach)
        self._apply_view()
        self._tell()
        self.changed.emit()

    def _add(self, node: Project | Node, corners: tuple[Point, ...]) -> None:
        item = _Shape(_polygon(corners))
        color, width = self.workspace.preferences.now.outlines[type(node).__name__.lower()]
        pen = QPen(QColor(color), width)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        pen.setCosmetic(True)       # the same width at any zoom
        if node is self.active:
            pen.setColor(_faded(color, .6))
        elif self.viewing:
            pen.setColor(_faded(color, VIEWED_OUTLINES[type(node)]))
        item.setPen(pen)
        if isinstance(node, Design):
            item.openings = [_polygon(o) for o in self.project.openings(node)]
            item.setBrush(_faded(FILLS[node.design_type], FILL_OPACITY / 3 if self.viewing else FILL_OPACITY))
        if node is not self.project and not self.project.is_included(node.id):
            item.setOpacity(.35)
        item.setZValue(len(self._items))
        self.scene().addItem(item)
        self._items[node.id] = item

    def _show_plants(self) -> None:
        """Draw the plants of every bed, as last worked out."""
        for item in self._plants.values():
            self.scene().removeItem(item)
        self._plants = {}
        planner, viewed = self.plans.planner, self.viewed_designs() if self.viewing else None
        for node in self._stack():
            plan = self.plans.get(node) if planner and isinstance(node, Design) else None
            if viewed is not None and not any(node is d for d in viewed):
                continue
            if plan and plan.layout:
                look = {p: (planner.spread(p) / 2, plant_color(self.project, planner.db.plants[p]))
                        for p in plan.layout.placed if p in planner.db.plants}
                placed, bed = [p for p in plan.layout.plants if p.plant_id in look], self._items[node.id]
                if self.viewing or self.flowers:
                    self._plants[node.id] = BloomsItem([_bloom(planner.db.plants[p.plant_id], p, *look[p.plant_id])
                                                        for p in placed], self, bed)
                else:
                    self._plants[node.id] = PlantsItem([(p.x, p.y, *look[p.plant_id]) for p in placed], bed)

    def _plant_at(self, design: Design, place: Point) -> str | None:
        """The names of the plant at a place in a bed. Of several, the one whose middle is nearest."""
        planner, plan = self.plans.planner, self.plans.get(design)
        if not (planner and plan and plan.layout):
            return None
        near = min(((math.dist((p.x, p.y), place), p.plant_id) for p in plan.layout.plants), default=None)
        if near is None or near[0] > planner.spread(near[1]) / 2:
            return None
        return planner.db.plants[near[1]].full_name

    def _show_preview(self, corners: tuple[Point, ...] | None) -> None:
        self._preview = corners
        self._items[self.active.id].setPolygon(_polygon(self.corners))
        self._carry_along(0, 0)

    def _carry_along(self, dx: float, dy: float) -> None:
        """Show what is inside the active region moved with it."""
        self._dragged = dx, dy
        if self.active.id in self._plants:
            self._plants[self.active.id].setPos(dx, dy)     # the bed itself is redrawn, not moved
        for node, above in self.project.walk():
            if self.active in above:
                self._items[node.id].setPos(dx, dy)

    # The view. It is kept with the project, so that it is saved in the file.

    @property
    def _view(self) -> dict:
        """scale is in pixels per foot, or None to keep the whole project in sight."""
        state = self.workspace.document.ui_state if self.workspace.document else {}
        view = state.get("canvas")
        if not isinstance(view, dict):
            view = state["canvas"] = {}
        for name, standard in (("scale", None), ("x", 0.0), ("y", 0.0)):
            value = view.get(name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or name == "scale" and value <= 0:
                view[name] = standard
        for name, standard in (("grid", True), ("origin", True), ("flowers_f1", False), ("flowers_f2", True)):
            if not isinstance(view.get(name), bool):
                view[name] = standard
        return view

    @property
    def scale_now(self) -> float:
        """Pixels per foot."""
        return self._view["scale"] or self._fitting(self.project.width, self.project.height)

    def _fitting(self, width: float, height: float) -> float:
        room = self.viewport().size()
        return min(max(room.width() - 2 * MARGIN, 20) / max(width, .1), max(room.height() - 2 * MARGIN, 20) / max(height, .1))

    def _apply_view(self) -> None:
        if self.project:
            view, scale = self._view, self.scale_now
            self.setTransform(QTransform.fromScale(scale, -scale))
            self.centerOn(*((0, 0) if view["scale"] is None else (view["x"], view["y"])))
        self.viewport().update()

    def _look_at(self, x: float, y: float, scale: float) -> None:
        whole, limit = self._fitting(self.project.width, self.project.height), 5 * max(self.project.width, self.project.height)
        self._view.update(scale=min(max(scale, whole / 10), max(400.0, whole)),
                          x=min(max(x, -limit), limit), y=min(max(y, -limit), limit))
        self._apply_view()
        self._tell()

    def zoom(self, factor: float) -> None:
        """Zoom about the mouse, or about the middle when the mouse is elsewhere."""
        if not self.project:
            return
        old, (cx, cy) = self.scale_now, self._center()
        x, y = self._place(self._mouse) if self._mouse else (cx, cy)
        whole = self._fitting(self.project.width, self.project.height)
        new = min(max(old * factor, whole / 10), max(400.0, whole))
        self._look_at(x + (cx - x) * old / new, y + (cy - y) * old / new, new)

    def zoom_in(self) -> None:
        self.zoom(ZOOM_STEP)

    def zoom_out(self) -> None:
        self.zoom(1 / ZOOM_STEP)

    def fit_project(self) -> None:
        if self.project:
            self._view.update(scale=None, x=0.0, y=0.0)
            self._apply_view()
            self._tell()

    def fit_selected(self) -> None:
        node = self.workspace.node
        if not isinstance(node, (Region, Design)):
            self.fit_project()
            return
        left, bottom, right, top = Polygon(list(node.corners)).bounds
        self._look_at((left + right) / 2, (bottom + top) / 2, self._fitting(right - left, top - bottom))

    @property
    def grid(self) -> bool:
        """Whether the grid is shown, which is also whether points snap to it."""
        return bool(self.project) and self._view["grid"]

    @property
    def origin(self) -> bool:
        return bool(self.project) and self._view["origin"]

    @property
    def flowers(self) -> bool:
        """Whether plants are shown as flowers instead of circles. The Design Editor and the Bloom Movie each have their own."""
        return bool(self.project) and self._view["flowers_f2" if self.viewing else "flowers_f1"]

    def toggle(self, what: str) -> None:
        """what is "grid", "origin" or "flowers"."""
        if self.project:
            name = what if what != "flowers" else "flowers_f2" if self.viewing else "flowers_f1"
            self._view[name] = not self._view[name]
            if what == "flowers":
                self._show_plants()
            self.viewport().update()
            self._tell()
        self.changed.emit()

    def _center(self) -> Point:
        view = self._view
        return (0.0, 0.0) if view["scale"] is None else (view["x"], view["y"])

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_view()

    # Between the screen and the project

    def _place(self, at: QPointF) -> Point:
        point = self.viewportTransform().inverted()[0].map(at)
        return point.x(), point.y()

    def screen(self, point: Point) -> QPointF:
        """Where a place in the project is on the canvas, in pixels."""
        return self.viewportTransform().map(QPointF(*point))

    def _steps(self) -> tuple[float, tuple[float, ...]]:
        return grid_steps(self.workspace.preferences.now.grid, self.scale_now * self.unit, self.project.metric)

    def _snapped(self, point: Point) -> Point:
        """The nearest crossing of the grid lines on screen, or the point itself if the grid is hidden.

        The project's edges count as grid lines, because they lie between them when its size is an odd number.
        """
        if not self.grid:
            return point
        major, fine = self._steps()
        step = (*fine[-1:], major)[0] * self.unit

        def nearest(value: float, edge: float) -> float:
            return min(snap(value, step), -edge, edge, key=lambda line: abs(line - value))
        return nearest(point[0], self.project.width / 2), nearest(point[1], self.project.height / 2)

    def _hit(self, at: QPointF) -> tuple[Project | Node | None, int | None]:
        """What is under the mouse: a node, and which of its vertices if it is the active one."""
        if not self.project or self.viewing:
            return None, None
        x, y = self._place(at)
        reach = 1 / self.scale_now
        if active := self.active:
            distance, i = min((math.dist(c, (x, y)), i) for i, c in enumerate(active.corners))
            if distance <= VERTEX_REACH * reach:
                return active, i
            if nearest_on_outline(active.corners, x, y)[0] <= EDGE_REACH * reach:
                return active, None         # even if a shape inside it shares this edge
        for node in reversed(self._stack()):
            if nearest_on_outline(node.corners, x, y)[0] <= EDGE_REACH * reach:
                return node, None
        x_edge, y_edge = self.project.width / 2, self.project.height / 2
        outline = ((-x_edge, -y_edge), (x_edge, -y_edge), (x_edge, y_edge), (-x_edge, y_edge))
        return (self.project if nearest_on_outline(outline, x, y)[0] <= EDGE_REACH * reach else None), None

    def _around(self, place: Point) -> Design | None:
        """The design a place is inside. The one being edited does not hide what is normally above it."""
        return next((node for node in reversed(self._stack(raise_active=False))
                     if isinstance(node, Design) and Polygon(list(node.corners)).depth(*place) > 0), None)

    # The mouse

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self.project or self._press:
            return
        at = self._mouse = event.position()
        if self.moving_label:
            self._press_label(at)
            self._tell()
            return
        node, vertex = self._hit(at)
        press = _Press("empty", at, self._place(at), self._center())
        if vertex is not None:
            press.kind, press.vertex = "vertex", vertex
        elif self.carrying:
            press.kind = "drop"
        elif node is not None:
            if press_selects := node is not self.workspace.node:
                self.workspace.select(self.workspace.document, node.id)
            if self.active:
                press.kind, press.selecting = "edge", press_selects
        self._just_selected = press.selecting
        self._press = press
        self._tell()

    def mouseDoubleClickEvent(self, event) -> None:
        if not self._just_selected:         # double-clicking an outline selects it, without adding a vertex
            self.mousePressEvent(event)
        self._just_selected = False

    def mouseMoveEvent(self, event) -> None:
        at = self._mouse = event.position()
        press = self._press
        if not self.project:
            return
        if self._label:
            self._label = self._place(at + self._grip)
            self.viewport().update()
        if press and not press.dragging and (at - press.at).manhattanLength() >= DRAG_START:
            press.dragging = True
        if press and press.dragging:
            if press.kind == "vertex":
                self._show_preview(self._with_vertex(press.vertex, at))
            elif press.kind == "edge":
                dx, dy = self._shift(press.place, at)
                self._show_preview(shifted(self.active.corners, dx, dy))
                self._carry_along(dx, dy)
            else:
                scale, (x, y) = self.scale_now, press.center
                self._look_at(x - (at.x() - press.at.x()) / scale, y + (at.y() - press.at.y()) / scale, scale)
        elif self.carrying and not press:
            self._show_preview(self._with_vertex(self.vertex, at))
        self._tell()

    def mouseReleaseEvent(self, event) -> None:
        if self._label_press and event.button() == Qt.MouseButton.LeftButton:
            start, self._label_press = self._label_press, None
            if (event.position() - start).manhattanLength() >= DRAG_START:
                self._place_label(event.position())
            return
        press, self._press = self._press, None
        if event.button() != Qt.MouseButton.LeftButton or not press:
            self._press = press
            return
        at = event.position()
        if press.kind == "vertex":
            if press.dragging:
                self._change(self._with_vertex(press.vertex, at), "Move Vertex", press.vertex)
            else:
                again = self.carrying and press.vertex == self.vertex
                self._show_preview(None)
                self.vertex, self.carrying = press.vertex, not again
        elif press.kind == "edge" and press.dragging:
            self._show_preview(None)
            self.workspace.document.shift(self.active.id, *self._shift(press.place, at))
        elif press.kind == "edge" and not press.selecting:
            self._insert_vertex(press.place)
        elif press.kind == "drop" and not press.dragging:
            self._change(self._with_vertex(self.vertex, at), "Move Vertex", self.vertex)
        elif press.kind == "empty" and not press.dragging:
            self.vertex = None
            if design := self._around(press.place):
                self.workspace.select(self.workspace.document, design.id)
        self.viewport().update()
        self._tell()
        self.changed.emit()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._mouse = None
        if self._preview and not self._press:
            self._show_preview(None)
        self._tell()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self.moving_label:
            self._stop_label()
        elif event.key() == Qt.Key.Key_Escape and (self._press or self.vertex is not None):
            if self._press or self.carrying:        # first put back what is being moved, then let go of the vertex
                self._press, self.carrying = None, False
                if self.active:
                    self._show_preview(None)
            else:
                self.vertex = None
            self.viewport().update()
            self._tell()
            self.changed.emit()
        elif event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and not self._press and self.can_delete_vertex:
            self.delete_vertex()
        else:
            event.ignore()

    def wheelEvent(self, event) -> None:
        """A mouse wheel zooms. Two fingers on a trackpad pan, or zoom with Cmd (Ctrl) held down."""
        event.accept()
        if not self.project:
            return
        self._mouse = event.position()
        trackpad = not event.pixelDelta().isNull()
        if trackpad and not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            scale, (x, y), by = self.scale_now, self._center(), event.pixelDelta()
            self._look_at(x - by.x() / scale, y + by.y() / scale, scale)
        else:
            self.zoom(ZOOM_STEP ** (event.angleDelta().y() / 120))

    def viewportEvent(self, event) -> bool:
        if event.type() == QEvent.Type.NativeGesture and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
            self._mouse = event.position()
            self.zoom(max(1 + event.value(), .1))
            return True
        return super().viewportEvent(event)

    # Changing the active shape

    def _with_vertex(self, i: int, at: QPointF) -> tuple[Point, ...]:
        corners = self.active.corners
        return (*corners[:i], self._snapped(self._place(at)), *corners[i + 1:])

    def _shift(self, start: Point, at: QPointF) -> Point:
        """How far the whole shape is dragged. The vertex nearest to where it was grabbed lands on the grid."""
        (ax, ay), (bx, by) = start, self._place(at)
        x, y = min(self.active.corners, key=lambda c: math.dist(c, (ax, ay)))
        to_x, to_y = self._snapped((x + bx - ax, y + by - ay))
        return to_x - x, to_y - y

    def _insert_vertex(self, place: Point) -> None:
        corners = self.active.corners
        _, i, point = nearest_on_outline(corners, *place)
        snapped = self._snapped(point)
        if snapped not in corners:
            point = snapped
        self._change((*corners[:i + 1], point, *corners[i + 1:]), "Add Vertex", i + 1)
        self.carrying = True

    @property
    def can_delete_vertex(self) -> bool:
        return self.vertex is not None and len(self.active.corners) > 3

    def delete_vertex(self) -> None:
        if self.can_delete_vertex:
            corners, i = self.active.corners, self.vertex
            self._change(corners[:i] + corners[i + 1:], "Delete Vertex", None)

    def deselect_vertex(self) -> None:
        if self.vertex is not None and not self._press:
            if self.carrying:
                self._show_preview(None)
            self.vertex, self.carrying = None, False
            self.viewport().update()
            self._tell()
            self.changed.emit()

    def reset_shape(self) -> None:
        if self.active:
            self.vertex = None
            self.workspace.document.reset_shape(self.active.id)

    def _change(self, corners: tuple[Point, ...], label: str, vertex: int | None) -> None:
        self.workspace.document.set_corners(self.active.id, corners, label)
        if self._preview:               # nothing changed, so nothing was redrawn
            self._show_preview(None)
        self.vertex, self.carrying = vertex, False
        self.changed.emit()

    # Drawing around the shapes

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor(CANVAS))
        if not self.grid or self.viewing:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        major, fine = self._steps()
        for step in (*reversed(fine), major):
            pen = QPen(QColor(GRID if step == major else GRID_FINE if step == fine[-1] else GRID_MIDDLE), 1)
            pen.setCosmetic(True)
            painter.setPen(pen)
            step *= self.unit
            for i in range(math.ceil(rect.left() / step), math.floor(rect.right() / step) + 1):
                painter.drawLine(QPointF(i * step, rect.top()), QPointF(i * step, rect.bottom()))
            for i in range(math.ceil(rect.top() / step), math.floor(rect.bottom() / step) + 1):
                painter.drawLine(QPointF(rect.left(), i * step), QPointF(rect.right(), i * step))

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:
        painter.resetTransform()        # from here on in pixels
        if not self.project:
            painter.setPen(QColor("#767676"))
            painter.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter, "Create or open a project to start drawing.")
            return
        self._draw_names(painter)
        if self.project.north is not None:
            self._draw_north(painter, self.project.north)
        if self.viewing:
            self._draw_month(painter)
        elif self.origin:
            painter.setPen(QPen(QColor(ORIGIN), 2))
            x, y = self.screen((0, 0)).toTuple()
            painter.drawLine(QPointF(x - 9, y), QPointF(x + 9, y))
            painter.drawLine(QPointF(x, y - 9), QPointF(x, y + 9))
        if self.active:
            painter.setPen(QPen(QColor("#333333"), 2))
            for i, corner in enumerate(self.corners):
                painter.setBrush(QColor(ACCENT if i == self.vertex else "white"))
                painter.drawEllipse(self.screen(corner), 5, 5)

    def _draw_north(self, painter: QPainter, angle: float) -> None:
        """An arrow in the top right corner, with an N that stays upright beyond its tip."""
        middle = QPointF(self.viewport().width() - NORTH_SIZE / 2 - 8, NORTH_SIZE / 2 + 8)
        painter.save()
        painter.translate(middle)
        painter.setPen(QPen(QColor("#c8c8c8"), 1))
        painter.setBrush(QColor(255, 255, 255, 225))
        painter.drawEllipse(QPointF(0, 0), NORTH_SIZE / 2, NORTH_SIZE / 2)
        turn = math.radians(angle)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(TEXT))
        letter = QRectF(-10, -10, 20, 20)
        letter.moveCenter(QPointF(math.sin(turn) * 19, -math.cos(turn) * 19))
        painter.drawText(letter, Qt.AlignmentFlag.AlignCenter, "N")
        painter.rotate(angle)
        painter.setPen(QPen(QColor(TEXT), 1))
        for side, color in ((-1, TEXT), (1, "white")):
            painter.setBrush(QColor(color))
            painter.drawPolygon(QPolygonF([QPointF(0, -11), QPointF(side * 7, 18), QPointF(0, 12)]))
        painter.restore()

    def _draw_month(self, painter: QPainter) -> None:
        """The month at the top, or why there is nothing to see."""
        font = QFont(self.font())
        font.setWeight(QFont.Weight.Bold if self.month else QFont.Weight.Normal)
        font.setPixelSize(22 if self.month else 13)
        painter.setFont(font)
        text = MONTHS[self.month - 1] if self.month else self._why_no_blooms()
        if not text:
            return
        box = QRectF(0, 0, painter.fontMetrics().horizontalAdvance(text) + 40, 32)
        box.moveCenter(QPointF(self.viewport().width() / 2, 28))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 215))
        painter.drawRoundedRect(box, 6, 6)
        painter.setPen(QColor("#2E7D32" if self.month else "#666666"))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def _why_no_blooms(self) -> str:
        designs = self.viewed_designs()
        if any(item.blooms for item in self._plants.values()):
            return "None of these plants have flowers"
        if self.plans.planner and not self.plans.ready(designs) and not self.plans.failed(designs):
            return "Placing plants..."
        return "No plants to display"

    def _name_font(self) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        return font

    def _name_box(self, node: Project | Node) -> QRectF:
        """Where a name is, in pixels. If it is not showing, where it would start."""
        names = self._names()
        return names[node.id][0] if node.id in names else self._usual_places(node)[0][0]

    def _names(self) -> dict[str, tuple[QRectF, bool]]:
        """The names to show, each with its place in pixels and whether it reads upward.

        A name the user has placed always shows, and so does the selected one. Another is left out if
        it would cover a name or does not fit, until the mouse points at its shape.
        """
        selected = self.workspace.node
        names: dict[str, tuple[QRectF, bool]] = {}
        nodes = [*reversed(self._stack(raise_active=False)), self.project]
        for node in sorted(nodes, key=lambda n: (n is not selected, n.label is None)):
            held = self._label if node is selected else None
            if held or node.label:
                dx, dy = self._dragged if node is self.active else self._items[node.id].pos().toTuple()
                box = QRectF(0, 0, self._name_width(node), NAME_HEIGHT)
                box.moveCenter(self.screen(held or (node.label[0] + dx, node.label[1] + dy)))
                names[node.id] = box, False
            elif node is not self.project or self.moving_label and node is selected:
                places = self._usual_places(node)
                free = [p for p in places if p[2] and not any(p[0].intersects(other) for other, _ in names.values())]
                if free or node is selected or node.id == self._pointed:
                    names[node.id] = (free or places)[0][:2]
        return names

    def _name_width(self, node: Project | Node) -> float:
        return QFontMetricsF(self._name_font()).horizontalAdvance(node.name) + 8

    def _outline(self, node: Project | Node) -> QPolygonF:
        """A shape as shown now, in pixels."""
        item = self._items[node.id]
        return QPolygonF([self.screen(item.mapToScene(p).toTuple()) for p in item.polygon()])

    def _usual_places(self, node: Project | Node) -> list[tuple[QRectF, bool, bool]]:
        """Places for a name, best first: the box, whether it reads upward, and whether it fits there."""
        outline, width = self._outline(node), self._name_width(node)
        bounds = outline.boundingRect()
        middle = bounds.center()

        def at(x, y, w=width, h=NAME_HEIGHT):
            return QRectF(x - w / 2, y - h / 2, w, h)
        if isinstance(node, Project):
            return [(at(bounds.left() + width / 2, bounds.top() - 12), False, True)]
        if isinstance(node, Region):            # on its outline, along the edge at the top
            points = list(outline)
            i = min(range(len(points)), key=lambda i: (round(points[i].y()), points[i].x()))
            start, end = points[i], max(points[i - 1], points[(i + 1) % len(points)], key=lambda p: p.x())
            length = math.hypot(end.x() - start.x(), end.y() - start.y()) or 1.0
            near, far = min(16 + width / 2, length / 2), max(length - 16 - width / 2, length / 2)
            return [(at(*(start + (end - start) * (along / length)).toTuple()), False, True) for along in (near, far)]
        if node.design_type == "plants" or node.id in self._plants:        # clear of the plants
            return [(at(middle.x(), bounds.bottom() + 11), False, True), (at(middle.x(), bounds.top() - 13), False, True)]
        # Inside, as near the middle as possible without being on another shape
        order = self._stack(raise_active=False)
        above = [self._outline(n) for n in order[order.index(node) + 1:]]
        spots = sorted(((i, j) for i in range(-4, 5) for j in range(-4, 5)), key=lambda s: s[0] ** 2 + s[1] ** 2)
        places = [(at(middle.x(), middle.y()), False, False)]
        for upward in (False, True):
            w, h = (NAME_HEIGHT, width) if upward else (width, NAME_HEIGHT)
            if w + 4 > bounds.width() or h + 4 > bounds.height():
                continue
            for i, j in spots:
                box = at(middle.x() + i / 8 * (bounds.width() - w - 8), middle.y() + j / 8 * (bounds.height() - h - 8), w, h)
                if _holds(outline, box) and not any(QPolygonF(box).intersects(other) for other in above):
                    places.append((box, upward, True))
        return places

    def _draw_names(self, painter: QPainter) -> None:
        painter.setFont(self._name_font())
        selected = self.workspace.node
        for node_id, (box, upward) in self._names().items():
            node, item = self.project.find(node_id), self._items[node_id]
            painter.setOpacity(item.opacity())
            painter.fillRect(box, QColor(255, 255, 255, 255 if isinstance(node, Region) else 190))
            painter.setPen(QColor(ACCENT if node is selected else "#444444"))
            painter.save()
            painter.translate(box.center())
            if upward:
                painter.rotate(-90)
            painter.drawText(QRectF(-1000, -10, 2000, 20), Qt.AlignmentFlag.AlignCenter, node.name)
            painter.restore()
            if node is selected and self.moving_label:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(box)
        painter.setOpacity(1)

    # Moving a label: the first click picks it up and the second puts it down. Dragging it works too.

    def move_label(self) -> None:
        """Start moving the selected node's label, or stop if that was already under way."""
        start = self.project is not None and not self.moving_label and not self.viewing and not self.workspace.document.read_only
        self.refresh()          # drops anything else that is half done
        self.moving_label = start
        self.viewport().update()
        self._tell()
        self.changed.emit()

    def _press_label(self, at: QPointF) -> None:
        if self._label:
            self._place_label(at)
            return
        box = self._name_box(self.workspace.node)
        self._grip = box.center() - at if box.contains(at) else QPointF()   # clicked elsewhere, it jumps to the mouse
        self._label, self._label_press = self._place(at + self._grip), at

    def _place_label(self, at: QPointF) -> None:
        place = self._place(at + self._grip)
        self._stop_label()
        self.workspace.document.set_label(self.workspace.selected_id, place)

    def _stop_label(self) -> None:
        self.moving_label, self._label, self._label_press = False, None, None
        self.viewport().update()
        self._tell()
        self.changed.emit()

    # Hints and measurements

    def _tell(self) -> None:
        if not self.project:
            self.status.emit("", "")
            return
        unit = "m" if self.project.metric else "ft"
        numbers = []
        if self.active:
            shape = Polygon(list(self.corners))
            area = self.project.ground(self.active, self.corners).area if isinstance(self.active, Design) else shape.area
            left, bottom, right, top = (v / self.unit for v in shape.bounds)
            numbers.append(f"{_short(right - left)} x {_short(top - bottom)} {unit}")
            numbers.append(f"{area / self.unit ** 2:,.{1 if self.project.metric else 0}f} "
                           + ("m²" if self.project.metric else "sq ft"))
        if self._mouse:
            x, y = self._snapped(self._place(self._mouse)) if self.carrying or self._press else self._place(self._mouse)
            numbers.append(f"x {_short(x / self.unit)}, y {_short(y / self.unit)}")
        if self.viewing:
            self.status.emit(self._hint(), "   |   ".join(numbers))
            return
        major, fine = self._steps()
        numbers.append(f"Snaps to {_short((*fine[-1:], major)[0])} {unit}" if self.grid else "Snap off")
        self.status.emit(self._hint(), "   |   ".join(numbers))

    def _hint(self) -> str:
        """What the mouse would do here. It also sets the mouse pointer."""
        shapes, pointer, hint = Qt.CursorShape, Qt.CursorShape.ArrowCursor, ""
        node, vertex = self._hit(self._mouse) if self._mouse else (None, None)
        inside = self._around(self._place(self._mouse)) if self._mouse and node is None else None
        pointed = node or inside
        if (pointed and pointed.id) != self._pointed:
            self._pointed = pointed and pointed.id
            self.viewport().update()
        if self.moving_label:
            pointer, hint = shapes.CrossCursor, ("Click where the label should go. Esc puts it back." if self._label else
                                                 f"Click the label '{self.workspace.node.name}' to pick it up. Esc cancels.")
        elif self._press and self._press.dragging:
            pointer = shapes.ClosedHandCursor
            hint = "" if self._press.kind in ("empty", "drop") else "Release to place it. Esc puts it back."
        elif self.carrying:
            pointer, hint = shapes.CrossCursor, ("Click where the vertex should go. Esc puts it back."
                                                 + (" Delete removes it." if self.can_delete_vertex else ""))
        elif vertex is not None:
            pointer, hint = shapes.PointingHandCursor, "Drag to move this vertex, or click to pick it up."
        elif node is not None and node is self.active:
            pointer, hint = shapes.SizeAllCursor, "Drag to move the whole shape, or click to add a vertex."
        elif node is not None and node is not self.workspace.node:
            pointer, hint = shapes.PointingHandCursor, f"Click to select {node.name}."
        elif inside:
            plant = self._plant_at(inside, self._place(self._mouse))
            if inside is self.workspace.node:
                hint = plant or ""
            else:
                pointer = shapes.PointingHandCursor
                hint = (f"{plant}. " if plant else "") + f"Click to select {inside.name}."
        self.viewport().setCursor(pointer)
        return hint


def stacked(project: Project) -> list[Node]:
    """Every region and design from bottom to top. The order in the tree decides within a layer.

    A design completely inside another is above it, whatever their types.
    """
    def height(node: Node) -> tuple[int, int]:
        if not isinstance(node, Design):
            return 0, 0
        around = project.around[node.id]
        return max(LAYERS[d.design_type] for d in (node, *around)), len(around)
    return sorted((node for node, _ in project.walk()), key=height)


def fill_path(outline: QPolygonF, openings: list[QPolygonF]) -> QPainterPath:
    """What to fill of a shape: all but its openings."""
    path = QPainterPath()
    path.addPolygon(outline)
    path.closeSubpath()
    for opening in openings:
        hole = QPainterPath()
        hole.addPolygon(opening)
        hole.closeSubpath()
        path = path.subtracted(hole)
    return path


class _Shape(QGraphicsPolygonItem):
    """The outline of a node, filled except where designs inside it take the space."""

    openings: list[QPolygonF] = []

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.fillPath(fill_path(self.polygon(), self.openings), self.brush())
        painter.setPen(self.pen())
        painter.drawPolygon(self.polygon())


def _polygon(corners: tuple[Point, ...]) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in corners])


def _bloom(plant: Plant, placed, radius: float, color: str) -> _Bloom:
    return _Bloom(QPointF(placed.x, placed.y), radius, color, plant.bloom_form, plant.flowering_months)


def _holds(outline: QPolygonF, box: QRectF) -> bool:
    """True if a box is inside a shape."""
    return QPolygonF(box).subtracted(outline).isEmpty()


def _faded(color: str, opacity: float) -> QColor:
    faded = QColor(color)
    faded.setAlphaF(opacity)
    return faded


def _short(number: float) -> str:
    return f"{round(number, 1) + 0:g}"
