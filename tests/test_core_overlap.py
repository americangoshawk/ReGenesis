"""Shapes that overlap, and which overlaps are worth a warning."""
import math
import random

import pytest

from regenesis.core.document import Document
from regenesis.core.geometry import Polygon, overlap_area
from regenesis.core.messages import overlaps


def box(left, bottom, right, top):
    return ((left, bottom), (right, bottom), (right, top), (left, top))


L = ((0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10))


@pytest.mark.parametrize("a, b, area", [
    (box(0, 0, 10, 10), box(6, 7, 20, 20), 12),
    (box(0, 0, 10, 10), box(0, 0, 10, 10), 100),
    (box(0, 0, 10, 10), box(2, 2, 4, 5), 6),                    # one inside the other
    (box(0, 0, 10, 10), box(10, 0, 20, 10), 0),                 # side by side
    (box(0, 0, 10, 10), box(30, 0, 40, 10), 0),
    (L, box(5, 5, 9, 9), 0),                                    # in the notch
    (L, box(2, 2, 8, 8), 6 * 6 - 4 * 4),
    (box(0, 0, 10, 10), ((5, -5), (15, 5), (5, 15), (-5, 5)), 100),      # corners just touch the edges
    (((0, 0), (10, 0), (0, 10)), ((10, 10), (10, 0), (0, 10)), 0),       # two halves of a square
    (box(0, 0, 10, 10), ((5, 2), (20, 2), (5, 8)), 25),         # a slanted edge crosses between corners
    (box(0, -1, 10, 1), box(4, -9, 6, 9), 4)])                  # a cross: no corner is inside the other shape
def test_overlap_area(a, b, area):
    for first, second in ((a, b), (b, a), (a[::-1], b)):
        assert overlap_area(first, second) == pytest.approx(area, abs=1e-9)


@pytest.mark.parametrize("seed", range(5))
def test_overlap_of_irregular_shapes(seed):
    rng = random.Random(seed)

    def shape(x, y):
        turns = [(i + rng.random() * .8) * math.tau / 9 for i in range(9)]
        return tuple((x + r * math.cos(t), y + r * math.sin(t)) for t in turns for r in [rng.uniform(2, 10)])
    a, b = shape(0, 0), shape(4, 3)
    first, second, step = Polygon(a), Polygon(b), .2
    spots = [(-10 + step * (i + .5), -10 + step * (j + .5)) for i in range(100) for j in range(100)]
    counted = sum(first.depth(*p) > 0 and second.depth(*p) > 0 for p in spots) * step ** 2
    assert overlap_area(a, b) == pytest.approx(counted, abs=1.5) and counted > 5


@pytest.fixture
def doc():
    doc = Document()
    doc.set_size(100, 100)
    doc.bed = add(doc, "Bed", "plants", 0)
    return doc


def add(doc, name, kind, left):
    node = doc.add_design(doc.project.id)
    doc.rename(node, name)
    doc.set_design_type(node, kind)
    doc.set_corners(node, box(left, 0, left + 10, 10))
    return node


def texts(doc, planted=("Bed", "Second")):
    return [o.message.text for o in overlaps(doc.project, lambda bed: bed.name in planted)]


@pytest.mark.parametrize("kind", ["water", "pathway", "hard surface", "building"])
def test_beds_on_what_cannot_be_planted(doc, kind):
    add(doc, "Thing", kind, 8)
    assert texts(doc) == ["Bed overlaps Thing by about 20 sq ft. Plants are still placed there."]
    doc.set_units(metric=True)
    assert "about 1.9 m²." in texts(doc)[0]
    assert texts(doc, planted=()) == []


def test_two_beds_are_one_warning(doc):
    second = add(doc, "Second", "plants", 8)
    assert texts(doc) == ["Bed overlaps Second by about 20 sq ft. Both have plants there."]
    assert texts(doc, planted=("Bed",)) == []
    doc.set_included(second, False)
    assert texts(doc) == []


def test_overlaps_that_are_fine(doc):
    add(doc, "Lawn", "turf grass", 0)
    add(doc, "Walk", "pathway", 9.95)                   # only half a square foot
    add(doc, "House", "building", 40)
    add(doc, "Porch", "hard surface", 45)               # no plants in either
    assert texts(doc) == []
