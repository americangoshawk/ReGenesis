"""The plant list as a PDF, with a drawing of the beds. All sizes are in tenths of a point."""

from PySide6.QtCore import QBuffer, QIODevice, QLocale, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF

from regenesis import __version__
from regenesis.core.geometry import Ground
from regenesis.core.plant_export import PlantList, bloom_color, light, listed_designs, moisture, size_range
from regenesis.core.planner import Planner
from regenesis.core.plants import Plant
from regenesis.core.project import Design, Node, Project, Region
from regenesis.ui.canvas import FILL_OPACITY, FILLS, fill_path, stacked
from regenesis.ui.style import plant_color

MARGIN, DRAWING, PAD = 400, 2300, 45        # the edge of the page, the drawing's height, the space around text in a row
DOT = 130               # room for a plant's dot, in the color it has in the drawing
INK, SOFT, LINE, BAND = "#1a1a1a", "#666666", "#c8c8c8", "#f4f6f4"
LEFT, TOP, RIGHT, MIDDLE = (Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignTop, Qt.AlignmentFlag.AlignRight,
                            Qt.AlignmentFlag.AlignVCenter)
WRAP = Qt.TextFlag.TextWordWrap
COLUMNS = (("Qty", 34), ("Plant", 160), ("Official Name", 130), ("Blooms", 88), ("Color", 48), ("Height", 58), ("Spread", 58),
           ("Sun", 74), ("Moisture", 96))


def cells(plant: Plant, quantity: int, metric: bool) -> list[str]:
    """A row of the table. The plant's second name goes on a line of its own."""
    return [str(quantity), "\n".join(dict.fromkeys(name for name in (plant.common_name, plant.scientific))), plant.accepted_name,
            plant.bloom_time, bloom_color(plant), size_range(plant.height_min_ft, plant.height_max_ft, metric),
            size_range(plant.spread_min_ft, plant.spread_max_ft, metric), light(plant),
            moisture(plant).replace("-", "\u2011")]        # a hyphen at which lines do not break


def as_pdf(plants: PlantList, planner: Planner, project: Project, node_id: str, date: str) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    node = project.find(node_id)
    writer.setTitle(f"{node.name}: plant list")
    writer.setCreator(f"ReGenesis {__version__}")
    writer.setResolution(720)
    inches = QLocale.system().measurementSystem() == QLocale.MeasurementSystem.ImperialUSSystem
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.Letter if inches else QPageSize.PageSizeId.A4),
                                     QPageLayout.Orientation.Landscape, QMarginsF(0, 0, 0, 0)))
    painter = QPainter(writer)
    try:
        _Report(painter, writer, plants, planner, project, node, date).draw()
    finally:
        painter.end()
    return bytes(buffer.data())


class _Report:
    def __init__(self, painter: QPainter, writer: QPdfWriter, plants: PlantList, planner: Planner, project: Project,
                 node: Project | Node, date: str):
        self.painter, self.writer, self.plants, self.planner = painter, writer, plants, planner
        self.project, self.node, self.date = project, node, date
        self.width, self.height = writer.width() - 2 * MARGIN, writer.height() - 2 * MARGIN
        painter.translate(MARGIN, MARGIN)
        across = sum(w for _, w in COLUMNS)
        self.columns, x = [], 0.0
        for _, w in COLUMNS:
            self.columns.append((x, w * self.width / across))
            x += w * self.width / across

    def _text(self, box: QRectF, text: str, size: int, color: str = INK, bold: bool = False, italic: bool = False,
              flags=LEFT | TOP) -> None:
        self.painter.setFont(_font(size, bold, italic))
        self.painter.setPen(QColor(color))
        self.painter.drawText(box, int(flags | WRAP), text)

    def _tall(self, text: str, width: float, size: int, bold: bool = False) -> float:
        metrics = QFontMetricsF(_font(size, bold), self.writer)
        return metrics.boundingRect(QRectF(0, 0, width, 1e6), int(LEFT | TOP | WRAP), text).height()

    def draw(self) -> None:
        totals, metric = self.plants.totals, self.project.metric
        colors = [plant_color(self.project, p) for p in self.plants.plants]
        rows = [cells(p, totals[p.plant_id], metric) for p in self.plants.plants]
        heights = [max(self._tall(text, w - 2 * PAD - (DOT if title == "Plant" else 0), 85, title == "Plant")
                       for (title, _), text, (_, w) in zip(COLUMNS, row, self.columns)) + 2 * PAD for row in rows]
        first = self._heading_height() + 150
        pages, used, room = [[]], 0.0, self.height - first - 420        # 420 is for the table's head and the page's foot
        for row, tall, color in zip(rows, heights, colors):
            if used + tall > room and (pages[-1] or len(pages) == 1):
                pages.append([])
                used, room = 0.0, self.height - 420
            pages[-1].append((row, tall, color))
            used += tall
        for number, page in enumerate(pages, 1):
            if number > 1:
                self.writer.newPage()
            else:
                self._heading()
            if page:
                self._table(page, first if number == 1 else 0)
            foot = QRectF(0, self.height - 120, self.width, 120)
            self._text(foot, f"Made with ReGenesis {__version__}", 70, SOFT)
            self._text(foot, f"Page {number} of {len(pages)}", 70, SOFT, flags=RIGHT | TOP)

    # The top of the first page

    @property
    def _titles(self) -> list[tuple[str, int, str, bool]]:
        """Lines of text, each with its size, color and whether it is bold."""
        species, number = len(self.plants.plants), sum(self.plants.totals.values())
        lines = [(self.project.name, 200, INK, True)]
        if self.node is not self.project:
            lines.append((self.node.name, 130, INK, True))
        return [*lines, ("Plant List", 110, SOFT, False), (self.date, 90, SOFT, False),
                (f"{species} species, {number:,} plants", 90, INK, True)]

    def _heading_height(self) -> float:
        return max(DRAWING, sum(self._tall(text, self.width * .36, size, bold) + 60 for text, size, _, bold in self._titles))

    def _heading(self) -> None:
        y = 0.0
        for text, size, color, bold in self._titles:
            tall = self._tall(text, self.width * .36, size, bold)
            self._text(QRectF(0, y, self.width * .36, tall + 10), text, size, color, bold)
            y += tall + 60
        self._draw_beds(QRectF(self.width * .4, 0, self.width * .6, DRAWING))

    def _table(self, rows: list[tuple[list[str], float, str]], y: float) -> None:
        painter = self.painter
        for (title, _), (x, w) in zip(COLUMNS, self.columns):
            self._text(QRectF(x + PAD + (DOT if title == "Plant" else 0), y, w - 2 * PAD, 200), title, 80, SOFT, bold=True, flags=_side(title) | MIDDLE)
        y += 210
        painter.setPen(QPen(QColor(LINE), 8))
        painter.drawLine(QPointF(0, y), QPointF(self.width, y))
        for i, (row, tall, color) in enumerate(rows):
            if i % 2:
                painter.fillRect(QRectF(0, y, self.width, tall), QColor(BAND))
            for (title, _), (x, w), text in zip(COLUMNS, self.columns, row):
                box = QRectF(x + PAD, y + PAD, w - 2 * PAD, tall - PAD)
                if title == "Plant":
                    painter.setPen(QPen(QColor(color).darker(135), 3))
                    painter.setBrush(QColor(color))
                    painter.drawEllipse(QPointF(box.left() + 40, box.top() + 52), 38, 38)
                    box.setLeft(box.left() + DOT)
                if title == "Plant" and "\n" in text:
                    common, scientific = text.split("\n")
                    self._text(box, common, 85, bold=True)
                    self._text(box.adjusted(0, self._tall(common, box.width(), 85, True), 0, 0), scientific, 85, SOFT, italic=True)
                else:
                    self._text(box, text, 85, bold=title in ("Qty", "Plant"), italic=title == "Official Name", flags=_side(title) | TOP)
            y += tall

    # The drawing

    def _draw_beds(self, box: QRectF) -> None:
        """The selected part of the project, with its plants."""
        painter, project = self.painter, self.project
        x, y = project.width / 2, project.height / 2
        outline = ((-x, -y), (x, -y), (x, y), (-x, y)) if self.node is project else self.node.corners
        shown = {n.id for n, above in project.walk() if self.node in (project, n, *above)
                 and (n is self.node or project.is_included(n.id))}
        nodes = [n for n in stacked(project) if n.id in shown]
        corners = [c for shape in (outline, *(n.corners for n in nodes)) for c in shape]
        left, bottom = min(c[0] for c in corners), min(c[1] for c in corners)
        wide, tall = max(c[0] for c in corners) - left, max(c[1] for c in corners) - bottom
        scale = min((box.width() - 60) / max(wide, .1), (box.height() - 60) / max(tall, .1))
        # Against the right edge, with y up
        start = QPointF(box.right() - 30 - wide * scale, box.top() + 30 + tall * scale)

        def place(px, py):
            return QPointF(start.x() + (px - left) * scale, start.y() - (py - bottom) * scale)

        def shape(node_corners):
            return QPolygonF([place(*c) for c in node_corners])
        painter.save()
        listed = listed_designs(project, self.node.id)
        for kind, node_corners, node in (("project" if self.node is project else "", outline, None),
                                         *((type(n).__name__.lower(), n.corners, n) for n in nodes)):
            if not kind:
                continue
            color = {"project": "#0d47a1", "region": "#2e7d32", "design": "#757575"}[kind]
            polygon = shape(node_corners)
            painter.setPen(QPen(QColor(color), 12 if kind == "project" else 8, j=Qt.PenJoinStyle.MiterJoin))
            if kind == "design":
                fill = QColor(FILLS[node.design_type])
                fill.setAlphaF(FILL_OPACITY)
                painter.fillPath(fill_path(polygon, [shape(o) for o in project.openings(node)]), fill)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolygon(polygon)
            plan = self.planner.known(project, node) if any(node is d for d in listed) else None
            if plan and plan.layout:
                plants = self.planner.db.plants
                for p in plan.layout.plants:
                    color = QColor(plant_color(project, plants[p.plant_id]))
                    painter.setPen(QPen(color.darker(135), 3))
                    painter.setBrush(color)
                    r = self.planner.spread(p.plant_id) / 2 * scale
                    painter.drawEllipse(place(p.x, p.y), r, r)
        for node in (n for n in nodes if n is not self.node):      # its name is in the heading
            self._name(node, shape(node.corners), place)
        painter.restore()

    def _name(self, node: Node, polygon: QPolygonF, place) -> None:
        """A shape's name, where the user put it or else where it fits inside the shape."""
        metrics = QFontMetricsF(_font(65, True), self.writer)
        size = metrics.size(0, node.name)
        box = QRectF(0, 0, size.width() + 50, size.height() + 10)
        around = polygon.boundingRect()
        if node.label:
            box.moveCenter(place(*node.label))
        elif isinstance(node, Region):
            box.moveCenter(QPointF(around.left() + box.width() / 2 + 100, around.top()))
        else:
            openings = self.project.openings(node)      # those have names of their own
            shape = Ground([(p.x(), p.y()) for p in polygon], [[place(*c).toTuple() for c in o] for o in openings])
            middle = around.center()
            spots = [(around.left() + around.width() * i / 12, around.top() + around.height() * j / 12)
                     for i in range(1, 12) for j in range(1, 12)]
            spots.sort(key=lambda s: (s[0] - middle.x()) ** 2 + (s[1] - middle.y()) ** 2)
            inside = [s for s in spots if shape.depth(*s) > 0]
            half = box.width() / 2, box.height() / 2
            fits = (s for s in inside if all(shape.depth(s[0] + dx, s[1] + dy) > 0 for dx in (-half[0], 0, half[0])
                                             for dy in (-half[1], half[1])))
            box.moveCenter(QPointF(*next(fits, inside[0] if inside else (middle.x(), middle.y()))))
        self.painter.fillRect(box, QColor(255, 255, 255, 215))
        self._text_line(box, node.name)

    def _text_line(self, box: QRectF, text: str) -> None:
        self.painter.setFont(_font(65, True))
        self.painter.setPen(QColor(INK))
        self.painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine), text)


def _side(title: str):
    return RIGHT if title == "Qty" else LEFT


def _font(size: int, bold: bool = False, italic: bool = False) -> QFont:
    font = QFont("Helvetica")
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setPixelSize(size)
    font.setBold(bold)
    font.setItalic(italic)
    return font
