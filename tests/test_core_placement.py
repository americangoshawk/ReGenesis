import math
import time

import pytest

from regenesis.core.geometry import Polygon
from regenesis.core.names import NameIndex
from regenesis.core.pipeline import plan_bed
from regenesis.core.placement import Cancelled, place
from regenesis.core.plants import Plant
from regenesis.core.quantities import Request, find_targets, spread_of

SQUARE = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
L_SHAPE = Polygon([(0, 0), (20, 0), (20, 6), (10, 6), (10, 12), (0, 12)])
STRIP = Polygon([(0, 0), (25, 0), (25, 4), (0, 4)])
SLANTED = Polygon([(3, -5), (30, 12), (24, 21), (-3, 4)])
MIX = [Request("a", 1.5), Request("b", 1.25, weight=2), Request("c", 2.5, count=5), Request("d", 1.0)]


def check_rules(bed, requests, layout):
    """Every plant is far enough from the edge and from every other plant. Checks all pairs, simply."""
    radius = {r.plant_id: r.radius for r in requests}
    for i, p in enumerate(layout.plants):
        assert bed.depth(p.x, p.y) >= radius[p.plant_id] - 1e-9
        for q in layout.plants[:i]:
            assert math.dist((p.x, p.y), (q.x, q.y)) >= radius[p.plant_id] + radius[q.plant_id] - 1e-9
    for plant_id, number in layout.placed.items():
        assert number == sum(p.plant_id == plant_id for p in layout.plants)


def test_polygon():
    assert (SQUARE.area, L_SHAPE.area) == (100, 180)
    assert Polygon(L_SHAPE.corners[::-1]).area == 180           # drawn the other way round
    assert SQUARE.depth(5, 4) == 4 and SQUARE.depth(12, 5) == -2 and SQUARE.depth(13, 14) == -5
    assert L_SHAPE.depth(15, 9) == -3 and L_SHAPE.depth(9, 9) == 1
    assert L_SHAPE.depth(8, 4) == pytest.approx(math.hypot(2, 2))   # nearest to the inside corner
    with pytest.raises(ValueError):
        Polygon([(0, 0), (1, 1)])


def test_worked_example_from_the_spec():
    assert find_targets(100, MIX) == {"a": 8, "b": 17, "c": 5, "d": 8}


def test_targets():
    assert find_targets(100, [Request("a", 1, count=3)]) == {"a": 3}
    crowded = [Request("big", 8, count=2), Request("small", 1), Request("few", 1, weight=.01)]
    assert find_targets(100, crowded) == {"big": 2, "small": 1, "few": 1}    # never below 1
    # Wider spacing means fewer plants
    assert find_targets(100, [Request("a", 1, spacing=2)])["a"] < find_targets(100, [Request("a", 1)])["a"]


def test_spread():
    def plant(low, high):
        return Plant("x", "X y", (), "X y", spread_min_ft=low, spread_max_ft=high)
    assert spread_of(plant(1, 2)) == 1.5
    assert spread_of(plant(None, None)) == 1.0 and spread_of(plant(None, None), 2.5) == 2.5


@pytest.mark.parametrize("bed", [SQUARE, L_SHAPE, STRIP, SLANTED], ids=["square", "L", "strip", "slanted"])
@pytest.mark.parametrize("seed", range(5))
def test_layouts_meet_targets_and_obey_the_rules(bed, seed):
    requests = MIX + [Request("wide", 1.0, spacing=1.4), Request("tight", 1.5, spacing=.5)]
    layout = place(bed, requests, find_targets(bed.area, requests), seed=seed)
    check_rules(bed, requests, layout)
    assert layout.complete and layout.count_plants_fit


def test_crowded_layouts_still_obey_the_rules():
    """Too many plants, so every round of nudging runs."""
    requests = [Request("a", 1.5), Request("b", .8), Request("c", 3, count=2)]
    layout = place(SQUARE, requests, {"a": 60, "b": 60, "c": 2}, seed=1, layouts=2)
    check_rules(SQUARE, requests, layout)
    assert layout.count_plants_fit and not layout.complete and layout.placed["c"] == 2
    assert layout.placed["a"] > 25


def test_nudging_finds_room(monkeypatch):
    requests = [Request("a", 1.0, spacing=1.0)]

    def placed():
        layouts = [place(SQUARE, requests, {"a": 200}, seed=s, layouts=1) for s in range(3)]
        for layout in layouts:
            check_rules(SQUARE, requests, layout)
        return [layout.placed["a"] for layout in layouts]
    nudged = placed()
    monkeypatch.setattr("regenesis.core.placement.NUDGE_ROUNDS", 0)
    assert min(nudged) > max(placed()) + 5


def test_more_layouts_never_do_worse():
    requests = [Request("a", 1.5), Request("b", .8)]
    targets = {"a": 40, "b": 60}
    unplaced = [sum((targets[r.plant_id] - layout.placed[r.plant_id]) * r.footprint for r in requests)
                for layout in (place(SQUARE, requests, targets, seed=2, layouts=n) for n in (1, 3, 6))]
    assert unplaced == sorted(unplaced, reverse=True)


@pytest.mark.parametrize("number, best_radius", [(10, 1.48204), (20, 1.11382), (30, .91671), (50, .71377)])
def test_count_plants_fit_almost_as_tightly_as_possible(number, best_radius):
    """best_radius is the largest known at which this many equal circles fit in a 10 ft square."""
    requests = [Request("a", 2 * best_radius * .97, spacing=1.0, count=number)]
    layout = place(SQUARE, requests, {"a": number}, seed=1)
    check_rules(SQUARE, requests, layout)
    assert layout.complete
    too_big = [Request("a", 2 * best_radius * 1.01, spacing=1.0, count=number)]
    assert not place(SQUARE, too_big, {"a": number}, seed=1, layouts=1).count_plants_fit


@pytest.mark.parametrize("bed", [L_SHAPE, STRIP, SLANTED], ids=["L", "strip", "slanted"])
def test_crowded_count_plants_obey_the_rules_in_other_shapes(bed):
    """Claims 68% of the bed, well past the 55% that weight plants aim for."""
    big, small = Request("big", 2.4, count=1), Request("small", 1.2, count=1)
    pairs = int(.68 * bed.area / (big.footprint + 2 * small.footprint))
    requests = [Request("big", 2.4, count=pairs), Request("small", 1.2, count=2 * pairs), Request("w", .5)]
    layout = place(bed, requests, find_targets(bed.area, requests), seed=1)
    check_rules(bed, requests, layout)
    assert layout.count_plants_fit


def test_count_plants_that_cannot_fit():
    requests = [Request("big", 4, count=20), Request("small", 1)]
    layout = place(SQUARE, requests, find_targets(100, requests), seed=1, layouts=3)
    check_rules(SQUARE, requests, layout)
    assert not layout.count_plants_fit
    assert 4 <= layout.placed["big"] < 20 and layout.placed["small"] == 0


def test_same_seed_gives_the_same_layout():
    targets = find_targets(100, MIX)
    assert place(SQUARE, MIX, targets, seed=7) == place(SQUARE, MIX, targets, seed=7)
    assert place(SQUARE, MIX, targets, seed=7) != place(SQUARE, MIX, targets, seed=8)


def test_can_be_cancelled():
    with pytest.raises(Cancelled):
        place(SQUARE, MIX, find_targets(100, MIX), cancelled=lambda: True)


def test_largest_supported_bed_is_quick():
    """About 0.1 seconds on a Mac. The limit is loose, for slow computers."""
    side = math.sqrt(1000)
    bed, requests = Polygon([(0, 0), (side, 0), (side, side), (0, side)]), [Request("a", 1.0)]
    start = time.perf_counter()
    layout = place(bed, requests, find_targets(bed.area, requests), seed=1)
    assert time.perf_counter() - start < 3
    assert layout.complete and layout.placed["a"] == 864


# plan_bed: Stages 4 to 6 together

PLANTS = {p.plant_id: p for p in [
    Plant("a", "Exampla alta", ("Tall Example",), "Exampla alta", spread_min_ft=2, spread_max_ft=2),
    Plant("b", "Exampla minor", ("Little Example",), "Exampla minor", spread_min_ft=1, spread_max_ft=1),
    Plant("c", "Fictaria rosea", ("Rose Fiction",), "Fictaria rosea")]}
NAMES = NameIndex(PLANTS.values())


def plan(macro="", bed=SQUARE, unavailable=None, **options):
    return plan_bed(bed, macro, PLANTS, NAMES, unavailable or {}, seed=1, **options)


def test_nothing_chosen():
    empty = plan()
    assert empty.layout is None and empty.quantities == {} and not empty.chosen


def test_choices_by_macro_and_by_hand():
    macro = "count tall example 2\nspacing little example 2x"
    assert plan(macro).quantities == {"a": 2}
    both = plan(macro, turned_on={"b"})
    assert both.quantities["a"] == 2 and 0 < both.quantities["b"] < plan("count tall example 2", turned_on={"b"}).quantities["b"]
    assert plan(macro, turned_off={"a"}).chosen == frozenset()


def test_plants_that_stop_matching_are_remembered():
    result = plan("exclude genus=Exampla", turned_on={"a", "c"}, unavailable={"c": "needs shade"})
    assert result.no_longer_match == {"a": "excluded by line 1", "c": "needs shade"}
    assert result.layout is None


def test_messages():
    assert plan("count tall example 60").error.startswith("Could not fit all count plants: Tall Example, ")
    assert plan("count tall example 2").error is None and plan().warning is None
    assert "larger than 1,000 sq ft" in plan(bed=Polygon([(0, 0), (40, 0), (40, 30), (0, 30)])).warning


def test_error_names_a_spacing_that_works():
    macro = "count tall example 25"                             # 25 plants of 2 ft in 100 sq ft
    error = plan(macro, spacing=1.2).error
    suggested = float(error.split("would fit at spacing ")[1].split("x")[0])
    assert .8 < suggested < 1.2
    for seed in range(5):
        assert plan_bed(SQUARE, macro, PLANTS, NAMES, {}, spacing=suggested, seed=seed).error is None


def test_error_when_closer_spacing_is_not_enough():
    assert "Closer spacing alone is not enough." in plan("count tall example 200").error
    # The macro line sets this plant's spacing, so the design's setting cannot help
    assert "Closer spacing alone is not enough." in plan("count tall example 40\nspacing tall example 1.2x").error
