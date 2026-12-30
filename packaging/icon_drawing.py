"""The app's icon, drawn: two native flowers among the circles of a planting plan, seen from above.

There are two versions. ICON in make_images.py says which one the app uses.
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

BACKGROUND = "#1F4A72"
CORNER = .225           # radius of the corners, as a part of the width
SMALL = 32              # pixels; up to this size the tiniest circles are left out and the rest is larger
WHITE, PURPLE, BLUE, ORANGE, PINK, YELLOW = "#F6F1E4", "#B07FDB", "#86A8F5", "#F0832F", "#F0609E", "#F5BE2E"

# petals, width of a petal, color, color and radius of the middle. The radius of the flower is 1.
SUSAN = (10, .27, YELLOW, "#4A2110", .35)
ASTER = (12, .235, "#BC97F2", "#FFD24A", .37)
ROSE = (5, .50, "#F57BB0", "#FFE07A", .29)
# Flowers and circles, from the middle of the icon: x, y (down), radius
FLOWERS = ((-.36, -.34, .56), (.42, .34, .50))
CIRCLES = ((.47, -.47, .26), (-.44, .51, .28), (-.02, .85, .13), (.11, -.82, .11))
VERSIONS = {"aster": ((SUSAN, ASTER), (PINK, ORANGE, BLUE, WHITE)),
            "rose": ((SUSAN, ROSE), (PURPLE, BLUE, ORANGE, WHITE))}


def _petal(width: float) -> QPainterPath:
    path = QPainterPath(QPointF(0, 0))
    path.cubicTo(-width * 1.2, -.35, -width * 1.2, -1, 0, -1)
    path.cubicTo(width * 1.2, -1, width * 1.2, -.35, 0, 0)
    return path


def _flower(painter: QPainter, petals: int, width: float, color: str, middle: str, radius: float) -> None:
    painter.setBrush(QColor(color))
    for _ in range(petals):
        painter.drawPath(_petal(width))
        painter.rotate(360 / petals)
    painter.setBrush(QColor(middle))
    painter.drawEllipse(QPointF(0, 0), radius, radius)


def draw_icon(version: str, size: int, share: float = 1) -> QImage:
    """The icon, size pixels wide. It takes up share of the width, and the rest is a transparent margin."""
    flowers, colors = VERSIONS[version]
    small = size <= SMALL
    side = 1024 * share
    big = QImage(1024, 1024, QImage.Format.Format_ARGB32_Premultiplied)
    big.fill(Qt.GlobalColor.transparent)
    painter = QPainter(big)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(BACKGROUND))
    painter.drawRoundedRect(QRectF(512 - side / 2, 512 - side / 2, side, side), side * CORNER, side * CORNER)
    painter.translate(512, 512)
    painter.scale(side / 2 * (.93 if small else .86), side / 2 * (.93 if small else .86))
    for (x, y, radius), color in zip(CIRCLES[:2] if small else CIRCLES, colors):
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(x, y), radius, radius)
    for (x, y, radius), flower in zip(FLOWERS, flowers):
        painter.save()
        painter.translate(x, y)
        painter.scale(radius, radius)
        _flower(painter, *flower)
        painter.restore()
    painter.end()
    return big.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
