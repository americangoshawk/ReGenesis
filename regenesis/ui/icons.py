"""Icons drawn in code, so they look the same on every computer and stay sharp at any size."""

from functools import cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


@cache
def node_icon(kind: str, included: bool = True) -> QIcon:
    """kind is "Project", "Region" or the type of a design."""
    icon = QIcon()
    for scale in (1, 2, 3):
        pixmap = QPixmap(16 * scale, 16 * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(1 if included else .4)
        PICTURES[kind](painter)
        painter.end()
        for mode in (QIcon.Mode.Normal, QIcon.Mode.Selected):
            icon.addPixmap(pixmap, mode)
    return icon


def _folder(painter: QPainter, back: str, front: str) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(back))
    painter.drawRoundedRect(QRectF(1.5, 2.5, 6.5, 5), 1.2, 1.2)
    painter.drawRoundedRect(QRectF(1.5, 4, 13, 9), 1.2, 1.2)
    painter.setBrush(QColor(front))
    painter.drawRoundedRect(QRectF(1.5, 6, 13, 7.5), 1.2, 1.2)


def _project(painter: QPainter) -> None:
    _folder(painter, "#5f7f9c", "#8fb0cb")


def _region(painter: QPainter) -> None:
    _folder(painter, "#b98a4b", "#e0b878")


def _plants(painter: QPainter) -> None:
    painter.setPen(QPen(QColor("#4b8f3a"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    stem = QPainterPath(QPointF(8, 14))
    stem.quadTo(QPointF(8.4, 10), QPointF(8, 7.5))
    painter.drawPath(stem)
    painter.setPen(QPen(QColor("#3c7d2e"), .6))
    for color, tip, bend1, bend2 in (("#6cbb52", (1.6, 3.6), (2, 8), (6.5, 3.4)),
                                     ("#57a640", (14.4, 2.2), (14, 7), (8.8, 2.4))):
        leaf = QPainterPath(QPointF(8, 8))
        leaf.quadTo(QPointF(*bend1), QPointF(*tip))
        leaf.quadTo(QPointF(*bend2), QPointF(8, 8))
        painter.setBrush(QColor(color))
        painter.drawPath(leaf)


def _turf(painter: QPainter) -> None:
    """Blades of grass on a strip of soil."""
    painter.setPen(Qt.PenStyle.NoPen)
    for color, foot, tip in (("#4b8f3a", 4, 1.6), ("#4b8f3a", 12, 14.4), ("#7cc75f", 6, 4.8), ("#7cc75f", 10, 11.4), ("#5fae48", 8, 8)):
        blade = QPainterPath(QPointF(foot - 1.3, 12.5))
        blade.quadTo(QPointF(foot - .9, 7), QPointF(tip, 3 if foot in (6, 10) else 4.6))
        blade.quadTo(QPointF(foot + 1, 7), QPointF(foot + 1.3, 12.5))
        painter.setBrush(QColor(color))
        painter.drawPath(blade)
    painter.setBrush(QColor("#9a7448"))
    painter.drawRoundedRect(QRectF(1.5, 12, 13, 2.2), 1, 1)


def _pathway(painter: QPainter) -> None:
    """A winding path that narrows with distance."""
    path = QPainterPath(QPointF(2, 14.5))
    path.cubicTo(QPointF(3, 9.5), QPointF(11, 9), QPointF(7.6, 1.5))
    path.lineTo(QPointF(10, 1.5))
    path.cubicTo(QPointF(16, 9), QPointF(9.5, 10), QPointF(10, 14.5))
    path.closeSubpath()
    painter.setPen(QPen(QColor("#a08a4c"), .9))
    painter.setBrush(QColor("#e3d5a0"))
    painter.drawPath(path)


def _hard_surface(painter: QPainter) -> None:
    """Pavers, laid like bricks."""
    painter.setPen(QPen(QColor("#6f7479"), .8))
    for y, xs in ((2, (1.5, 8.2)), (6.1, (1.5, 4.8, 11.5)), (10.2, (1.5, 8.2))):
        for x, end in zip(xs, (*xs[1:], 14.5)):
            painter.setBrush(QColor("#c3c8cc" if (x + y) % 2 > 1 else "#aab0b5"))
            painter.drawRect(QRectF(x, y, end - x, 4.1))


def _building(painter: QPainter) -> None:
    """A house."""
    painter.setPen(QPen(QColor("#8a6f5a"), .8))
    painter.setBrush(QColor("#f3e7d3"))
    painter.drawRect(QRectF(3.2, 7, 9.6, 7))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#a5533c"))
    painter.drawPolygon([QPointF(8, 1.4), QPointF(15, 8), QPointF(1, 8)])
    painter.setBrush(QColor("#6b5140"))
    painter.drawRect(QRectF(6.7, 9.8, 2.6, 4.2))


def _water(painter: QPainter) -> None:
    """Ripples, on a pale tile so that they show on the blue of a selected row."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#dceffc"))
    painter.drawRoundedRect(QRectF(1, 1, 14, 14), 2.5, 2.5)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for y, color in ((4.4, "#5aa9e6"), (8, "#3a8bd2"), (11.6, "#2670b8")):
        wave = QPainterPath(QPointF(3, y))
        for x in (3, 8):
            wave.cubicTo(QPointF(x + 1.7, y - 2.8), QPointF(x + 3.3, y + 2.8), QPointF(x + 5, y))
        painter.setPen(QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(wave)


PICTURES = {"Project": _project, "Region": _region, "plants": _plants, "turf grass": _turf, "pathway": _pathway,
            "hard surface": _hard_surface, "building": _building, "water": _water}
