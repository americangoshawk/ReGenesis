"""Draws the 24 bloom shapes, each in a circle of radius 1 around (0, 0) with y down.

The reference is the DRAW functions in mockups/bloom_shapes_detail.html, which this follows
shape by shape. See SPEC, "Bloom Form Lookup Table".
"""

import math
import re
from collections.abc import Callable, Iterator
from functools import lru_cache

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

STEM, LEAF, GOLD, BROWN, CREAM = "#5f8752", "#7da36d", "#e2b93b", "#5a3d22", "#f3ecc8"
ROUND, NO_PEN, NO_BRUSH = Qt.PenCapStyle.RoundCap, Qt.PenStyle.NoPen, Qt.BrushStyle.NoBrush
# Drawn slightly oversize, and scaled back into the circle
FIT = {("composite", "reflexed"): .93, ("grass", "feathery"): .96, ("spike", "dense"): .98}


def shade(color: str, amount: float) -> str:
    """Mixed toward white if amount is above 0, or toward black if below."""
    target, part = 255 if amount > 0 else 0, abs(amount)
    parts = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{math.floor(v + (target - v) * part + .5):02x}" for v in parts)


@lru_cache(maxsize=None)
def _path(text: str) -> QPainterPath:
    """A path written as in SVG, with absolute M, L, C, Q and Z."""
    path = QPainterPath()
    for letter, rest in re.findall(r"([MLCQZ])([^MLCQZ]*)", text):
        n = [float(v) for v in re.findall(r"-?(?:\d+\.?\d*|\.\d+)", rest)]
        if letter == "Z":
            path.closeSubpath()
        else:
            {"M": path.moveTo, "L": path.lineTo, "C": path.cubicTo, "Q": path.quadTo}[letter](*n)
    return path


@lru_cache(maxsize=None)
def round_petal(length: float, w: float) -> QPainterPath:
    """Petals start at (0, 0) and point up. w is half the width."""
    path = QPainterPath()
    path.cubicTo(-w * .3, -length * .25, -w * 1.15, -length * .5, -w * .85, -length * .82)
    path.cubicTo(-w * .6, -length * 1.05, w * .6, -length * 1.05, w * .85, -length * .82)
    path.cubicTo(w * 1.15, -length * .5, w * .3, -length * .25, 0, 0)
    path.closeSubpath()
    return path


@lru_cache(maxsize=None)
def point_petal(length: float, w: float) -> QPainterPath:
    path = QPainterPath()
    path.cubicTo(-w * 1.1, -length * .3, -w * 1.1, -length * .65, 0, -length)
    path.cubicTo(w * 1.1, -length * .65, w * 1.1, -length * .3, 0, 0)
    path.closeSubpath()
    return path


class Pencil:
    """The few kinds of marks the shapes are made of."""

    def __init__(self, painter: QPainter):
        self.painter = painter

    def moved(self, x: float = 0, y: float = 0, angle: float = 0, sx: float = 1, sy: float = 1,
              draw: Callable[[], None] | None = None) -> None:
        """Draw something shifted, then scaled and turned."""
        self.painter.save()
        self.painter.translate(x, y)
        self.painter.scale(sx, sy)
        self.painter.rotate(angle)
        draw()
        self.painter.restore()

    def shape(self, path: QPainterPath | str, fill: str, edge: str | None = None, width: float = .018,
              opacity: float = 1) -> None:
        p = self.painter
        p.setPen(QPen(QColor(edge), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin)
                 if edge else NO_PEN)
        p.setBrush(QColor(fill))
        p.setOpacity(opacity)
        p.drawPath(_path(path) if isinstance(path, str) else path)
        p.setOpacity(1)

    def petal(self, path: QPainterPath, angle: float, fill: str, edge: str, x: float = 0, y: float = 0) -> None:
        self.moved(x, y, angle, draw=lambda: self.shape(path, fill, edge))

    def dot(self, x: float, y: float, r: float, fill: str) -> None:
        self.painter.setPen(NO_PEN)
        self.painter.setBrush(QColor(fill))
        self.painter.drawEllipse(QPointF(x, y), r, r)

    def _pen(self, color: str, width: float) -> None:
        self.painter.setBrush(NO_BRUSH)
        self.painter.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, ROUND, Qt.PenJoinStyle.MiterJoin))

    def line(self, x1: float, y1: float, x2: float, y2: float, color: str, width: float) -> None:
        self._pen(color, width)
        self.painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def curve(self, x1: float, y1: float, qx: float, qy: float, x2: float, y2: float, color: str, width: float) -> None:
        path = QPainterPath(QPointF(x1, y1))
        path.quadTo(qx, qy, x2, y2)
        self._pen(color, width)
        self.painter.drawPath(path)

    def stroke(self, path: str, color: str, width: float) -> None:
        self._pen(color, width)
        self.painter.drawPath(_path(path))

    def ring(self, n: int, path: QPainterPath, length: float, color: str, start: float = 0) -> None:
        """Petals all around, each with a line along its middle."""
        dark = shade(color, -.3)

        def vein():
            self.painter.setOpacity(.55)
            self.line(0, -length * .22, 0, -length * .72, dark, .014)
        for i in range(n):
            angle = start + i * 360 / n
            self.petal(path, angle, color if i % 2 else shade(color, .1), dark)
            self.moved(angle=angle, draw=vein)

    def stamens(self, n: int, length: float, tip: str) -> None:
        for i in range(n):
            a = math.radians(i * 360 / n + 12)
            x, y = math.sin(a) * length, -math.cos(a) * length
            self.line(0, 0, x, y, CREAM, .025)
            self.dot(x, y, .042, tip)

    def floret(self, x: float, y: float, r: float, color: str) -> None:
        for i in range(5):
            self.petal(round_petal(r, r * .42), i * 72 + x * 90, color, shade(color, -.25), x, y)
        self.dot(x, y, r * .24, shade(color, .6))

    def leaves(self, length: float, width: float, angle: float, right: float, left: float) -> None:
        """Two leaves on the stem, at these heights."""
        self.petal(point_petal(length, width), angle, LEAF, STEM, 0, right)
        self.petal(point_petal(length, width), -angle, LEAF, STEM, 0, left)


def _spiral(n: int, radius: float) -> Iterator[tuple[int, float, float, float]]:
    """Points that cover a disc evenly, like sunflower seeds: number, x, y and distance out (0 to 1)."""
    for i in range(n):
        out, a = math.sqrt((i + .5) / n), i * 2.39996
        yield i, math.cos(a) * radius * out, math.sin(a) * radius * out, out


def _composite(p: Pencil, c: str, variant: str) -> None:
    if variant == "ray":
        p.ring(13, round_petal(.98, .15), .98, shade(c, -.14), 14)
        p.ring(13, round_petal(.95, .15), .95, c)
        # Yellow and orange daisies get a dark eye; white, pink, blue and purple ones a gold center
        eye = shade(BROWN, -.3) if int(c[1:3], 16) - int(c[5:7], 16) > 90 else "#c98f1e"
        p.dot(0, 0, .29, eye)
        for _, x, y, out in _spiral(46, .27):
            p.dot(x, y, .025, shade(eye, .5 if out > .75 else .25))
    elif variant == "reflexed":
        p.line(0, 0, 0, .98, STEM, .06)
        for i, a in enumerate((-74, 74, -52, 52, -31, 31, -10, 10)):
            p.petal(round_petal(.88 - abs(a) * .0012, .15), 180 + a, shade(c, -.1) if i % 4 < 2 else c, shade(c, -.32),
                    a * -.0042, -.12)
        p.shape("M-.4 -.1C-.42 -.52 -.2 -.78 0 -.78C.2 -.78 .42 -.52 .4 -.1C.2 .02 -.2 .02 -.4 -.1Z", "#8a4520")
        for r in range(6):
            y, w, n = -.13 - r * .12, .37 * math.sqrt(1 - (r / 6.3) ** 2), 7 - r
            for i in range(n):
                x = -w + 2 * w * i / (n - 1)
                p.line(x, y, x * 1.13, y - .08, "#e58a34" if i % 2 else "#c9661f", .035)
    else:
        for i in range(44):
            a, r = math.radians(i * 360 / 44), .94 if i % 2 else .8
            p.line(math.cos(a) * .35, math.sin(a) * .35, math.cos(a) * r, math.sin(a) * r, shade(c, -.12) if i % 2 else c, .05)
        p.dot(0, 0, .6, shade(c, -.22))
        for i, x, y, _ in _spiral(85, .74):
            p.line(x, y, x * 1.14, y * 1.14, shade(c, -.05 if i % 3 else -.25), .06)
            p.dot(x * 1.14, y * 1.14, .032, shade(c, .5))


def _umbel(p: Pencil, c: str, variant: str) -> None:
    if variant == "round":          # a globe of slender tubes: wild bergamot, onions, milkweeds
        def tube(degrees, r0, r1, color, w):
            a = math.radians(degrees)
            b = a + .16
            x, y = math.cos(b) * r1, math.sin(b) * r1
            p.curve(math.cos(a) * r0, math.sin(a) * r0, math.cos(a) * r1 * .75, math.sin(a) * r1 * .75, x, y, color, w)
            p.dot(x, y, w * .62, shade(color, .35))
        for i in range(30):
            tube(i * 12, .3, .95 if i % 2 else .84, shade(c, -.18 if i % 2 else -.06), .06)
        for i in range(22):
            tube(i * 360 / 22 + 5, .15, .68 if i % 2 else .58, c if i % 2 else shade(c, .12), .065)
        for i in range(12):
            tube(i * 30, .04, .38 if i % 2 else .28, shade(c, .22 if i % 2 else .08), .065)
        p.dot(0, 0, .1, shade(c, -.3))
        return
    tight = variant == "tight"
    if tight:
        spots = [(x, y) for _, x, y, _ in _spiral(19, .8)]
    else:
        rays = [(math.radians(i * 360 / 7 - 90), .78 if i % 2 else .66) for i in range(7)]
        spots = [(math.cos(a) * r, math.sin(a) * r) for a, r in rays]
    for x, y in spots:
        p.curve(0, 0, x * .5 + y * .08, y * .5 - x * .08, x, y, STEM, .032)
    size = .155 if tight else .17
    for k, (x, y) in enumerate(spots):
        for i in range(7):
            a, r = math.radians(i * 60 + k * 17), size * .74 if i < 6 else 0
            fx, fy = x + math.cos(a) * r, y + math.sin(a) * r
            p.dot(fx, fy, size * .42, shade(c, -.14 if i % 2 else .04))
            p.dot(fx, fy, size * .15, shade(c, .6))
    if not tight:
        p.dot(0, 0, .05, STEM)


def _spike(p: Pencil, c: str, variant: str) -> None:
    p.line(0, .98, 0, -.8, STEM, .055)
    p.leaves(.42, .06, 62, .88, .8)
    if variant == "dense":
        for r in range(15):
            t = r / 14
            y, w = .6 - t * 1.5, .3 * (1 - t * .72)
            for i in range(9):
                x = -1 + i / 4
                end = x * w * (1 if i % 2 else .8), y - .05 - (1 - abs(x)) * .05
                p.line(0, y, *end, shade(c, 0 if (i + r) % 3 else -.2), .042)
                if (i + r) % 2:
                    p.dot(*end, .022, shade(c, .5))
    elif variant == "bilateral":
        edge = shade(c, -.3)

        def flower():
            p.shape("M0 .02C.1 -.07 .2 -.09 .27 -.08L.27 .05C.18 .07 .1 .07 0 .05Z", shade(c, -.2))
            p.shape("M.24 -.08C.3 -.25 .44 -.25 .47 -.18C.4 -.16 .35 -.1 .33 -.03Z", c, edge, .014)
            p.shape("M.24 .04C.3 -.03 .38 -.03 .45 .02C.56 .05 .58 .13 .5 .15C.53 .24 .43 .28 .38 .21C.31 .25 .24 .18 .27 .13Z",
                    shade(c, .14), edge, .014)
            p.dot(.33, .06, .025, "#fff7d8")
        for i in range(9):
            t = i / 8
            k = 1 - t * .55
            p.moved(0, .55 - t * 1.25, -8, k if i % 2 else -k, k, flower)
        p.dot(.04, -.82, .05, shade(c, -.15))
        p.dot(0, -.9, .038, shade(c, -.15))
    else:
        at = ((-.2, .56), (.2, .38), (-.19, .18), (.18, -.01), (-.16, -.2), (.14, -.37))
        for x, y in at:
            p.line(0, y + .1, x, y, STEM, .035)
        for i, (x, y) in enumerate(at):
            p.floret(x, y, .25 - i * .02, c if i % 2 else shade(c, .08))
        for i, (x, y) in enumerate(((-.07, -.55), (.06, -.66), (-.04, -.77), (0, -.88))):
            p.dot(x, y, .07 - i * .011, shade(c, -.1))


def _panicle(p: Pencil, c: str, variant: str) -> None:
    flat = variant == "flat"
    p.line(0, .98, 0, .15 if flat else -.75, STEM, .055)
    p.leaves(.42, .06, 60, .92, .8)
    if flat:
        tips = []
        for i in range(9):
            u = -1 + i / 4
            tips.append((u * .78, -.42 + u * u * .2))
            p.curve(0, .55 - (1 - abs(u)) * .3, u * .78 * .7, .12, *tips[-1], STEM, .032)
        for k, (x, y) in enumerate(tips):
            for i, dx, dy, _ in _spiral(12, .17):
                p.dot(x + dx, y + dy * .75, .05, shade(c, (-.16, 0, .14)[(i + k) % 3]))
                if i % 3 == 0:
                    p.dot(x + dx, y + dy * .75, .016, shade(c, .6))
        return
    for i in range(11):
        t, side = i / 10, 1 if i % 2 else -1
        y, length = .42 - t * 1.1, .78 * (1 - t * .78)
        bx, by, qx, qy = side * length, y - .02 + length * .1, side * length * .55, y - .3 * (1 - t * .4)
        p.curve(0, y, qx, qy, bx, by, STEM, .026)
        n = math.floor(4 + length * 9 + .5)
        for k in range(1, n + 1):
            a = .18 + .82 * k / n
            b = 1 - a
            x, along = 2 * b * a * qx + a * a * bx, b * b * y + 2 * b * a * qy + a * a * by
            p.dot(x, along - .035, .052 * (1.1 - a * .35), shade(c, .06 if k % 2 else -.14))
            p.dot(x + .015 * side, along + .02, .036, shade(c, .22))
    for k in range(6):
        p.dot(.03 if k % 2 else -.03, -.6 - k * .06, .045 - k * .004, shade(c, .1 if k % 2 else -.1))


def _solitary(p: Pencil, c: str, variant: str) -> None:
    if variant == "cup":            # a nodding bell from the side: harebell, columbine
        p.stroke("M.1 .98C.32 .2 .36 -.75 0 -.86L0 -.6", STEM, .055)
        p.leaves(.3, .06, -115, -.58, -.58)
        p.shape("M0 -.64C-.4 -.62 -.42 -.2 -.5 .08C-.56 .26 -.66 .36 -.76 .42C-.5 .5 -.4 .4 -.28 .34C-.2 .5 -.1 .58 0 .62"
                "C.1 .58 .2 .5 .28 .34C.4 .4 .5 .5 .76 .42C.66 .36 .56 .26 .5 .08C.42 -.2 .4 -.62 0 -.64Z", c, shade(c, -.3), .022)
        p.shape("M-.14 -.58C-.32 -.45 -.32 -.1 -.38 .12C-.27 .06 -.2 -.3 -.14 -.58Z", shade(c, .4), opacity=.7)
        for path in ("M-.28 .34C-.24 .1 -.2 -.3 -.1 -.55", "M.28 .34C.24 .1 .2 -.3 .1 -.55"):
            p.stroke(path, shade(c, -.25), .02)
        p.line(0, .5, 0, .76, CREAM, .04)
        p.dot(0, .78, .05, GOLD)
    elif variant == "tubular":      # looking into a trumpet
        p.ring(5, round_petal(.95, .4), .95, c)
        for r, dark in ((.42, -.12), (.33, -.35), (.22, -.6)):
            p.dot(0, 0, r, shade(c, dark))
        for i in range(10):
            p.moved(angle=i * 36, draw=lambda: p.line(0, -.24, 0, -.41, shade(c, .45), .02))
        p.dot(0, 0, .06, CREAM)
    elif variant == "irregular":    # a violet, with lines that guide insects on its lowest petal
        edge = shade(c, -.32)
        for a, length, w, fill in ((-27, .88, .33, -.1), (27, .88, .33, -.1), (-103, .86, .29, 0), (103, .86, .29, 0),
                                   (180, .95, .42, .1)):
            p.petal(round_petal(length, w), a, shade(c, fill), edge)
        p.dot(0, .07, .17, "#fbf7ea")
        for a in (-22, -11, 0, 11, 22):
            p.moved(angle=a, draw=lambda: p.line(0, .16, 0, .58 - abs(a) * .006, shade(c, -.55), .02))
        p.dot(0, -.02, .065, GOLD)
    else:
        n, path, length = {"rounded_3": (3, round_petal(.97, .47), .97), "rounded_4": (4, round_petal(.95, .43), .95),
                           "rounded_5": (5, round_petal(.95, .37), .95), "pointed_5": (5, point_petal(1, .31), 1),
                           "pointed_6": (6, point_petal(1, .26), 1)}[variant]
        if variant == "rounded_3":
            for i in range(3):
                p.petal(point_petal(1, .2), 60 + i * 120, LEAF, STEM)
        p.ring(n, path, length, c)
        if variant == "pointed_6":
            for i in range(6):
                for x, y in ((-.05, .32), (.05, .4), (0, .5)):
                    p.moved(angle=i * 60, draw=lambda: p.dot(x, -y, .024, shade(c, -.55)))
            p.stamens(6, .38, "#9a4a1c")
        else:
            p.stamens(6 if variant == "rounded_3" else 10, .25 if variant == "rounded_4" else .24, GOLD)
        p.dot(0, 0, .085, shade(LEAF, .25))


def _pea(p: Pencil, c: str, variant: str) -> None:
    edge = shade(c, -.34)

    def flower():
        p.shape("M0 .12C-.5 .1 -.82 -.3 -.62 -.66C-.46 -.92 -.12 -.88 0 -.72C.12 -.88 .46 -.92 .62 -.66C.82 -.3 .5 .1 0 .12Z",
                shade(c, .06), edge, .022)                                                                      # banner
        p.line(0, -.66, 0, -.12, edge, .02)
        p.shape("M0 -.02C-.17 -.1 -.17 -.34 0 -.44C.17 -.34 .17 -.1 0 -.02Z", shade(c, .62))
        p.shape("M0 -.02C-.16 .5 -.12 .78 0 .86C.12 .78 .16 .5 0 -.02Z", shade(c, .42), edge, .022)             # keel
        p.shape("M-.02 -.04C-.42 -.04 -.56 .34 -.36 .62C-.16 .62 -.04 .3 -.02 -.04Z", shade(c, -.13), edge, .022)   # wings
        p.shape("M.02 -.04C.42 -.04 .56 .34 .36 .62C.16 .62 .04 .3 .02 -.04Z", shade(c, -.13), edge, .022)
    if variant == "standard":
        p.moved(0, .02, 0, 1.05, 1.05, flower)
        return
    p.line(0, .98, 0, -.85, STEM, .055)
    p.leaves(.4, .07, 60, .92, .84)
    for i in range(9):
        t, side = i / 8, 1 if i % 2 else -1
        k = .33 - t * .14
        p.moved(side * (.23 - t * .13), .5 - t * 1.17, 0, side * k, k, flower)
    p.dot(0, -.84, .05, shade(c, -.15))
    p.dot(0, -.92, .035, shade(c, -.15))


def _grass(p: Pencil, c: str, variant: str) -> None:
    p.stroke("M0 .98Q-.12 .5 -.55 .3", LEAF, .05)
    p.stroke("M0 .98Q.14 .55 .6 .42", LEAF, .05)
    if variant == "feathery":
        p.line(0, .98, 0, -.02, STEM, .05)

        def plume(length):
            p.line(0, 0, 0, -length, shade(c, -.25), .045)
            for k in range(1, 14):
                y, side = -length * k / 13, 1 if k % 2 else -1
                p.petal(point_petal(.15, .03), side * 24, shade(c, -.05 if k % 3 else -.2), shade(c, -.3), 0, y + .06)
                p.line(0, y + .05, side * .2, y - .09, shade(c, .3), .014)
                p.line(0, y + .05, -side * .15, y - .07, shade(c, .3), .014)
        for a, length in ((-34, .82), (2, .95), (36, .78)):
            p.moved(0, .02, a, draw=lambda: plume(length))
    elif variant == "bristled":
        def head(length, k):
            p.line(0, .2, 0, -length, STEM, .042)
            for r in range(8):
                y, w = -length + .26 * k - r * .07 * k, math.sin((r + 1.3) / 9.2 * math.pi) * .13 * k
                for side in (-1, 1):
                    p.line(0, y, side * (w + .13), y - .15, shade(c, .15), .014)
                    p.petal(point_petal(.13 * k + w * .3, .038), side * 48, shade(c, 0 if r % 2 else -.16), shade(c, -.35), 0, y)
        for a, length, k in ((-26, .72, .8), (24, .78, .8), (0, 1.18, 1)):
            p.moved(0, .75, a, draw=lambda: head(length, k))
    else:
        p.stroke("M0 .98C0 .1 -.2 -.75 .3 -.84C.55 -.88 .72 -.7 .8 -.48", STEM, .045)
        for x, y, length in ((-.03, -.42, .3), (.06, -.62, .4), (.2, -.8, .5), (.38, -.85, .55), (.55, -.81, .5),
                             (.69, -.69, .42), (.8, -.48, .3)):
            p.curve(x, y, x + .05, y + length * .3, x + .02, y + length * .55, STEM, .018)
            for k, (turn, tint) in enumerate(((14, -.14), (-14, -.05), (0, .1))):
                p.petal(point_petal(.21, .045), 180 + turn, shade(c, tint), shade(c, -.35), x + .02, y + length * .5 + k * .035)


FORMS = {"composite": _composite, "umbel": _umbel, "spike": _spike, "panicle": _panicle, "solitary": _solitary,
         "pea": _pea, "grass": _grass}
SHAPES = {("composite", "ray"), ("composite", "reflexed"), ("composite", "discoid"), ("umbel", "tight"), ("umbel", "open"),
          ("umbel", "round"), ("spike", "dense"), ("spike", "bilateral"), ("spike", "regular"), ("panicle", "loose"),
          ("panicle", "flat"), ("solitary", "rounded_3"), ("solitary", "rounded_4"), ("solitary", "rounded_5"),
          ("solitary", "pointed_5"), ("solitary", "pointed_6"), ("solitary", "irregular"), ("solitary", "cup"),
          ("solitary", "tubular"), ("pea", "standard"), ("pea", "clustered"), ("grass", "feathery"), ("grass", "bristled"),
          ("grass", "nodding")}


def draw_bloom(painter: QPainter, form: str, variant: str, color: str) -> None:
    """Draw a shape around (0, 0) with radius 1. The painter is already moved and scaled. Unknown shapes are left out."""
    if (form, variant) in SHAPES:
        painter.save()
        painter.scale(*[FIT.get((form, variant), 1)] * 2)
        FORMS[form](Pencil(painter), color, variant)
        painter.restore()


@lru_cache(maxsize=600)
def bloom_picture(form: str, variant: str, color: str, size: int, ratio: float = 1.0) -> QPixmap:
    """The shape as a square picture, size pixels wide. ratio is the number of real pixels in each."""
    picture = QPixmap(round(size * ratio), round(size * ratio))
    picture.setDevicePixelRatio(ratio)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(size / 2, size / 2)
    painter.scale(size / 2, size / 2)
    draw_bloom(painter, form, variant, color)
    painter.end()
    return picture
