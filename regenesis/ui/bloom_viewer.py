"""The Bloom Movie: plays the growing season on the canvas, month by month.

The canvas draws the plants. This is the bar below it, with the controls, the months and a legend.
"""

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from regenesis.core.plants import MONTHS, Plant
from regenesis.ui.blooms import SHAPES, bloom_picture, shade
from regenesis.ui.canvas import Canvas
from regenesis.ui.style import ACCENT, plant_color, scaled

SPEEDS = (300, 600, 900)        # ms for each month
LEGEND_HEIGHT = 96              # at most; it scrolls beyond that
SWATCH, ROW_HEIGHT, GAP = 22, 27, 18


def reduced_motion() -> bool:
    """Whether the user has asked the operating system for less movement."""
    hints = QGuiApplication.styleHints()
    accessibility = hints.accessibility()
    return accessibility.motionPreference() == Qt.MotionPreference.ReducedMotion


@dataclass(frozen=True)
class _Entry:
    plant: Plant
    color: str

    @property
    def when(self) -> str:
        months = [MONTHS[m - 1][:3] for m in self.plant.flowering_months]
        if not months:
            return "no flowers" if self.plant.bloom_form[0] == "none" else ""
        return months[0] if len(months) == 1 else f"{months[0]}–{months[-1]}"


def _font(base: QFont, size: int, bold: bool = False) -> QFont:
    font = QFont(base)
    font.setPixelSize(scaled(size))
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
    return font


class Timeline(QWidget):
    """A dot for each month. Click one to go there."""
    chosen = Signal(int)

    def __init__(self):
        super().__init__()
        self.months, self.month = range(0), 0
        self.setMinimumWidth(120)
        self.setFixedHeight(scaled(30))

    def show_month(self, months: range, month: int) -> None:
        self.months, self.month = months, month
        self.setCursor(Qt.CursorShape.PointingHandCursor if months else Qt.CursorShape.ArrowCursor)
        self.update()

    def center(self, month: int) -> QPointF:
        return QPointF((month - self.months.start + .5) * self.width() / len(self.months), 9)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(QRectF(0, 8, self.width(), 2), QColor("#c8c8c8"))
        for month in self.months:
            now, at = month == self.month, self.center(month)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(ACCENT if now else "#b4b4b4"))
            painter.drawEllipse(at, *([6, 6] if now else [4, 4]))
            painter.setPen(QColor(ACCENT if now else "#666666"))
            painter.setFont(_font(self.font(), 10, bold=now))
            painter.drawText(QRectF(at.x() - 30, 17, 60, scaled(13)), Qt.AlignmentFlag.AlignCenter, MONTHS[month - 1][:3])

    def mousePressEvent(self, event) -> None:
        if self.months and event.button() == Qt.MouseButton.LeftButton:
            i = int(event.position().x() * len(self.months) / self.width())
            self.chosen.emit(self.months[min(max(i, 0), len(self.months) - 1)])


class Legend(QWidget):
    """Every species with its shape or color and its bloom time, in as many lines as it takes."""

    def __init__(self, canvas: Canvas):
        super().__init__(objectName="legend")
        self.canvas = canvas
        canvas.changed.connect(self.update)
        self.entries: list[_Entry] = []
        self.month = 0

    def show_entries(self, entries: list[_Entry]) -> None:
        self.entries = entries
        self.updateGeometry()
        self.setFixedHeight(self.heightForWidth(self.width()))
        self.update()

    def places(self, width: int) -> list[QRect]:
        big, small = QFontMetricsF(_font(self.font(), 11)), QFontMetricsF(_font(self.font(), 10))
        x, y, places = 12, 6, []
        for entry in self.entries:
            w = round(SWATCH + 6 + big.horizontalAdvance(entry.plant.title) + 5 + small.horizontalAdvance(entry.when) + 2)
            if x > 12 and x + w > width - 12:
                x, y = 12, y + scaled(ROW_HEIGHT)
            places.append(QRect(x, y, w, scaled(ROW_HEIGHT)))
            x += w + GAP
        return places

    def heightForWidth(self, width: int) -> int:
        places = self.places(width)
        return places[-1].bottom() + 7 if places else 0

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.height() != (height := self.heightForWidth(self.width())):
            self.setFixedHeight(height)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        sides = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        for entry, box in zip(self.entries, self.places(self.width())):
            painter.setOpacity(1 if self.month in entry.plant.flowering_months else .4)
            middle = box.center().y() + .5
            if self.canvas.flowers and entry.plant.bloom_form in SHAPES:
                painter.drawPixmap(QPointF(box.left(), middle - SWATCH / 2),
                                   bloom_picture(*entry.plant.bloom_form, entry.color, SWATCH, self.devicePixelRatioF()))
            else:
                color = "#9cc497" if entry.plant.bloom_form[0] == "none" else entry.color
                painter.setPen(QPen(QColor(shade(color, -.35)), 1))         # so that white can be seen
                painter.setBrush(QColor(color))
                painter.drawEllipse(QPointF(box.left() + SWATCH / 2, middle), 6, 6)
            painter.setFont(_font(self.font(), 11))
            painter.setPen(QColor("#333333"))
            text = QRectF(box).adjusted(SWATCH + 6, 0, 0, 0)
            painter.drawText(text, sides, entry.plant.title)
            text.adjust(painter.fontMetrics().horizontalAdvance(entry.plant.title) + 5, 0, 4, 0)
            painter.setFont(_font(self.font(), 10))
            painter.setPen(QColor("#666666"))
            painter.drawText(text, sides, entry.when)


class BloomBar(QWidget):
    """Shown under the canvas while the Bloom Movie is open."""

    def __init__(self, canvas: Canvas):
        super().__init__(objectName="bloomBar")
        self.canvas, self.plans = canvas, canvas.plans
        self.months, self.month = range(0), 0
        self.playing = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: self._step(1))

        def button(icon, tip, run, name=""):
            made = QPushButton(objectName=name)
            made.setIcon(_icon(icon, "white" if name else "#333333"))
            made.setIconSize(QSize(14, 14))
            made.setFixedSize(40 if name else 30, 26)
            made.setToolTip(tip)
            made.setAccessibleName(tip)
            made.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            made.clicked.connect(lambda: run())
            return made
        self.first = button("first", "First Month", lambda: self.go_to(self.months[0]))
        self.previous = button("previous", "Previous Month", lambda: (self.pause(), self._step(-1)))
        self.play_button = button("play", "Play", lambda: self.pause() if self.playing else self.play(), "play")
        self.next = button("next", "Next Month", lambda: (self.pause(), self._step(1)))
        self.last = button("last", "Last Month", lambda: self.go_to(self.months[-1]))
        self.timeline = Timeline()
        self.timeline.chosen.connect(self.go_to)
        self.loop = QPushButton("Loop", checkable=True, checked=True, objectName="loop")
        self.loop.setToolTip("Start again after the last month.")
        self.loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.speed = QComboBox()
        for ms in SPEEDS:
            self.speed.addItem(f"{ms} ms/month", ms)
        self.speed.setCurrentIndex(1)
        self.speed.setToolTip("How long each month is shown.")
        self.speed.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.speed.currentIndexChanged.connect(lambda: self._timer.setInterval(self.speed.currentData()))
        self._timer.setInterval(self.speed.currentData())
        self.controls = (self.first, self.previous, self.play_button, self.next, self.last, self.timeline, self.loop, self.speed)

        bar = QFrame(objectName="transport")
        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 7, 12, 7)
        row.setSpacing(7)
        for widget in self.controls:
            row.addWidget(widget, 1 if widget is self.timeline else 0)
        self.legend = Legend(canvas)
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setObjectName("legendArea")
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.legend)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(bar)
        column.addWidget(self.scroll)
        self.hide()
        workspace = canvas.workspace
        for signal in (workspace.selection_changed, workspace.projects_changed, workspace.project_changed, self.plans.changed):
            signal.connect(self.refresh)

    # Opening and closing

    def open(self) -> None:
        """Start at the first month, and play unless the user prefers less movement."""
        self.show()
        self.month = 0
        self.refresh()
        self.pause() if reduced_motion() else self.play()

    def close_viewer(self) -> None:
        self.pause()
        self.hide()
        self.canvas.set_month(None)

    def refresh(self, *_) -> None:
        """Bring the months and the legend up to date with the plants of the selected node."""
        if self.isHidden():
            return
        planner, project = self.plans.planner, self.canvas.project
        found: dict[str, Plant] = {}
        for design in self.canvas.viewed_designs() if planner else ():
            plan = self.plans.get(design)
            if plan and plan.layout:
                found |= {p: planner.db.plants[p] for p, n in plan.layout.placed.items() if n and p in planner.db.plants}
        blooming = {m for plant in found.values() for m in plant.flowering_months}
        self.months = range(min(blooming), max(blooming) + 1) if blooming else range(0)
        if self.month not in self.months:
            self.month = self.months[0] if blooming else 0
        order = sorted(found.values(), key=lambda p: (p.flowering_months[:1] or (13,), p.title.casefold()))
        self.legend.show_entries([_Entry(p, plant_color(project, p)) for p in order])
        self._fit_legend()
        for control in self.controls:
            control.setEnabled(bool(self.months))
        self._show_month()
        self._run()

    def _fit_legend(self) -> None:
        height = self.legend.heightForWidth(max(self.scroll.width(), 100))
        self.timeline.setFixedHeight(17 + scaled(13))
        self.scroll.setFixedHeight(min(height + 1, LEGEND_HEIGHT) if height else 0)       # 1 for the line above it

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_legend()

    # Playing

    def _show_month(self) -> None:
        self.timeline.show_month(self.months, self.month)
        self.legend.month = self.month
        self.legend.update()
        self.canvas.set_month(self.month)

    def _run(self) -> None:
        """Keep the timer going only while there is something to play."""
        run = self.playing and bool(self.months)
        if run != self._timer.isActive():
            self._timer.start() if run else self._timer.stop()
        self.play_button.setIcon(_icon("pause" if self.playing else "play", "white"))
        self.play_button.setToolTip("Pause" if self.playing else "Play")
        self.play_button.setAccessibleName(self.play_button.toolTip())

    def play(self) -> None:
        self.playing = True
        if self.months and not self.loop.isChecked() and self.month == self.months[-1]:
            self.month = self.months[0]
            self._show_month()
        self._run()

    def pause(self) -> None:
        self.playing = False
        self._run()

    def go_to(self, month: int) -> None:
        self.pause()
        self.month = month
        self._show_month()

    def _step(self, by: int) -> None:
        month = self.month + by
        if month not in self.months:
            if not self.loop.isChecked():
                self.pause()
                return
            month = self.months[0 if by > 0 else -1]
        self.month = month
        self._show_month()


def _icon(kind: str, color: str) -> QIcon:
    """Drawn here, because the usual symbols turn into colored emoji on some computers."""
    picture = QPixmap(42, 42)
    picture.setDevicePixelRatio(3)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    if kind in ("first", "previous"):       # the mirror image of last and next
        painter.translate(14, 0)
        painter.scale(-1, 1)
    if kind == "pause":
        painter.drawRect(QRectF(3, 2, 3, 10))
        painter.drawRect(QRectF(8, 2, 3, 10))
    else:
        bar = kind in ("first", "last")
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ((3, 2), (10 if bar else 12, 7), (3, 12))]))
        if bar:
            painter.drawRect(QRectF(10, 2, 2, 10))
    painter.end()
    return QIcon(picture)
