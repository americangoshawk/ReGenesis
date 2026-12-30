"""Designs inside designs, and plants in water."""
import math
import re

import pytest

from regenesis.core.document import Document
from regenesis.core.filters import Conditions, reasons_unsuitable
from regenesis.core.geometry import Ground, Polygon, contains, union_area
from regenesis.core.messages import overlaps
from regenesis.core.placement import place
from regenesis.core.plant_export import moisture
from regenesis.core.plants import Plant
from regenesis.core.project_file import ProjectFileError, read_project, write_project
from regenesis.core.quantities import Request, find_targets
from regenesis.core.summary import bed_rows


def box(left, bottom, right, top):
    return ((left, bottom), (right, bottom), (right, top), (left, top))


BIG = box(0, 0, 20, 20)


# Shapes

@pytest.mark.parametrize("inner, inside", [
    (box(5, 5, 10, 10), True), (box(0, 0, 10, 20), True), (box(0, 0, 20, 20), False), (box(5, 5, 21, 10), False),
    (box(30, 30, 31, 31), False), (box(5, 5, 5, 10), False)])      # touching, the same, crossing, apart, no area
def test_contains(inner, inside):
    assert contains(BIG, inner) is inside
    assert not contains(inner, BIG)


def test_contains_looks_at_the_shape_and_not_only_its_bounds():
    ell = ((0, 0), (20, 0), (20, 8), (8, 8), (8, 20), (0, 20))
    assert not contains(ell, box(10, 10, 19, 19)) and not contains(ell, box(5, 5, 12, 12)) and contains(ell, box(1, 1, 7, 19))


def test_union_area():
    assert union_area((box(0, 0, 10, 10), box(5, 5, 15, 15), box(6, 6, 7, 7), box(20, 0, 21, 1))) == pytest.approx(176)
    assert union_area(()) == 0


def test_ground():
    ground = Ground(BIG, [box(5, 5, 15, 15), box(10, 10, 18, 18)])      # the openings overlap
    assert ground.area == pytest.approx(400 - 100 - 64 + 25)
    assert ground.bounds == (0, 0, 20, 20)
    assert ground.depth(2, 10) == 2 and ground.depth(4, 10) == pytest.approx(1)
    assert ground.depth(12, 12) < 0 and ground.depth(7, 7) == pytest.approx(-2) and ground.depth(25, 10) == -5
    assert ground.nearest_edge(4.5, 10) == pytest.approx((.5, -1, 0))   # away from the opening
    assert ground.nearest_edge(7, 9) == pytest.approx((-2, -1, 0))      # out of it


def test_the_way_out_of_an_opening_on_the_edge_leads_to_the_ground():
    ground = Ground(BIG, [box(0, 5, 6, 15)])
    depth, x, y = ground.nearest_edge(1, 10)            # the edge at x = 0 is nearer, but nothing is behind it
    assert (depth, x, y) == pytest.approx((-5, 1, 0)) or (depth, abs(y)) == pytest.approx((-5, 1))
    assert ground.depth(1 + x * 5.01, 10 + y * 5.01) > 0


@pytest.mark.parametrize("opening", [box(5, 5, 15, 15), box(0, 4, 14, 16)])
def test_plants_stay_on_the_ground(opening):
    ground = Ground(BIG, [opening])
    requests = [Request("a", 1.5, 1.0, weight=1), Request("b", 2.0, 1.0, count=36)]
    layout = place(ground, requests, find_targets(ground.area, requests), seed=3)
    assert layout.count_plants_fit and layout.placed["b"] == 36 and layout.placed["a"] > 5
    radius = {r.plant_id: r.radius for r in requests}
    full = Polygon(list(BIG))
    for p in layout.plants:
        assert ground.depth(p.x, p.y) >= radius[p.plant_id] - 1e-6 and full.depth(p.x, p.y) > 0


# Which design gets the space

@pytest.fixture
def doc():
    doc = Document()
    doc.set_size(100, 100)
    return doc


def add(doc, name, kind, corners, parent=None):
    node = doc.add_design(parent or doc.project.id)
    doc.rename(node, name)
    doc.set_design_type(node, kind)
    doc.set_corners(node, corners)
    return node


def area(doc, node):
    return doc.project.ground(doc.project.find(node)).area


@pytest.mark.parametrize("outer", ["plants", "water", "turf grass"])
@pytest.mark.parametrize("inner", ["plants", "water", "turf grass", "pathway", "hard surface", "building"])
def test_the_inner_design_wins_whatever_the_types(doc, outer, inner):
    second = add(doc, "Inner", inner, box(5, 5, 10, 10))        # the order in the tree does not matter
    first = add(doc, "Outer", outer, BIG)
    assert area(doc, first) == pytest.approx(375) and area(doc, second) == 25
    assert overlaps(doc.project, lambda d: True) == []


def test_layers_of_designs(doc):
    a, b, c = (add(doc, n, "water", box(i, i, 20 - i, 20 - i)) for n, i in (("a", 0), ("b", 4), ("c", 8)))
    assert [area(doc, n) for n in (a, b, c)] == pytest.approx([400 - 144, 144 - 16, 16])


def test_designs_left_out_take_no_space(doc):
    bed = add(doc, "Bed", "plants", BIG)
    patio = add(doc, "Patio", "hard surface", box(5, 5, 10, 10))
    doc.set_included(patio, False)
    assert area(doc, bed) == 400
    region = doc.add_region(doc.project.id)
    doc.move(patio, region)
    doc.set_included(patio, True)
    assert area(doc, bed) == 375
    doc.set_included(region, False)
    assert area(doc, bed) == 400
    doc.move(bed, region)           # both are part of the same alternative
    assert area(doc, bed) == 375


def test_partly_overlapping_designs_keep_their_space(doc):
    bed, pond = add(doc, "Bed", "plants", BIG), add(doc, "Pond", "water", box(15, 5, 25, 15))
    assert area(doc, bed) == 400 and area(doc, pond) == 100
    said = [o.message.text for o in overlaps(doc.project, lambda d: d.name == "Bed")]
    assert said == ["Bed overlaps Pond by about 50 sq ft. Plants are still placed there."]
    both = [o.message.text for o in overlaps(doc.project, lambda d: True)]
    assert len(both) == 1 and both[0].endswith("Both have plants there.")
    pond_only = overlaps(doc.project, lambda d: d.name == "Pond")
    assert pond_only == []                      # a bed without plants chosen is no problem
    walk = add(doc, "Walk", "pathway", box(20, 0, 24, 30))
    assert walk and [o.bed.name for o in overlaps(doc.project, lambda d: d.name == "Pond")] == ["Pond"]


def test_trying_out_a_shape(doc):
    bed = add(doc, "Bed", "plants", BIG)
    add(doc, "Patio", "hard surface", box(5, 5, 10, 10))
    design = doc.project.find(bed)
    assert doc.project.ground(design, box(6, 0, 20, 20)).area == 280      # the patio now sticks out


# Water

def plant(**values):
    return Plant("p", "Exampla p", ("p",), "Exampla p", sun=frozenset(["full sun"]), soil_moisture=frozenset(["Wet"]),
                 **{k: frozenset(v) for k, v in values.items()})


def test_water_conditions():
    edge, land = plant(water_depths=["Shoreline", "Shallow"]), plant()
    assert not reasons_unsuitable(edge, Conditions(water="Any depth")) and not reasons_unsuitable(edge, Conditions(water="Shallow"))
    assert reasons_unsuitable(edge, Conditions(water="Deep")) == ["needs Shoreline or Shallow water"]
    assert reasons_unsuitable(land, Conditions(water="Any depth")) == ["does not grow in water"]
    assert reasons_unsuitable(land, Conditions(water="Deep")) == ["does not grow in water"]
    assert not reasons_unsuitable(edge, Conditions(soil_moisture="Wet"))        # a water plant may also suit a wet bed
    with pytest.raises(ValueError):
        Conditions(water="Bottomless")
    assert moisture(edge) == "Wet, Water (Shoreline, Shallow)" and moisture(land) == "Wet"


def test_water_depth_is_saved_and_undone(doc, tmp_path):
    pond = add(doc, "Pond", "water", BIG)
    doc.set_water_depth(pond, "Shallow")
    write_project(tmp_path / "a.rgp", doc.project, {})
    assert read_project(tmp_path / "a.rgp")[0].find(pond).water_depth == "Shallow"
    doc.undo()
    assert doc.project.find(pond).water_depth is None
    with pytest.raises(ValueError):
        doc.set_water_depth(pond, "Bottomless")
    text = (tmp_path / "a.rgp").read_text()
    old = re.sub(r',\s*"water_depth": "Shallow"', "", text)
    assert "water_depth" not in old
    (tmp_path / "old.rgp").write_text(old)
    assert read_project(tmp_path / "old.rgp")[0].find(pond).water_depth is None
    (tmp_path / "bad.rgp").write_text(text.replace("Shallow", "Bottomless"))
    with pytest.raises(ProjectFileError):
        read_project(tmp_path / "bad.rgp")


@pytest.fixture
def garden(doc, tmp_path):
    from conftest import small_database

    from regenesis.core.database import Database
    from regenesis.core.planner import Planner
    doc.planner = Planner(Database(small_database(tmp_path / "plants")), layouts=2)
    doc.set_location(45.5, -98.5, doc.planner.db)
    return doc


def plan(doc, node):
    return doc.planner.plan(doc.project, doc.project.find(node))


def test_a_pond_offers_water_plants_whatever_the_soil_moisture(garden):
    pond = add(garden, "Pond", "water", BIG)
    garden.set_property(garden.project.id, "soil_moisture", "Dry")
    assert plan(garden, pond).macro.resolved == {"una"}         # duo does not grow in water
    garden.set_water_depth(pond, "Deep")
    assert not plan(garden, pond).macro.resolved
    garden.set_water_depth(pond, "Shoreline")
    garden.turn_plants(pond, ["una"], True)
    assert plan(garden, pond).quantities["una"] > 100 and garden.planner.totals(garden.project)["una"] > 100


def test_only_the_outer_bed_changes_when_a_shape_is_put_inside_it(garden):
    garden.set_property(garden.project.id, "soil_moisture", "Medium")
    bed = add(garden, "Bed", "plants", BIG)
    garden.turn_plants(bed, ["una"], True)
    alone = plan(garden, bed).quantities["una"]
    pond = add(garden, "Pond", "water", box(5, 5, 15, 15))
    ring = plan(garden, bed)
    assert ring.quantities["una"] == pytest.approx(alone * .75, rel=.08)
    assert all(Polygon(list(box(5, 5, 15, 15))).depth(p.x, p.y) < 0 for p in ring.layout.plants)
    garden.shift(pond, 2, 0)
    moved = plan(garden, bed)
    assert moved.layout.plants != ring.layout.plants
    assert all(Polygon(list(box(7, 5, 17, 15))).depth(p.x, p.y) < 0 for p in moved.layout.plants)
    rows = {r.name: r for r in bed_rows(garden.planner, garden.project, lambda d: garden.planner.plan(garden.project, d))}
    assert rows["Bed"].area_sq_ft == 300 and rows["Pond"].area_sq_ft == 100 and rows["Total"].area_sq_ft == 400
    assert rows["Pond"].plants == 0 and rows["Pond"].brief == "" and not rows["Bed"].problems


def test_a_bed_and_what_is_inside_it_move_together_in_a_region(garden):
    region = garden.add_region(garden.project.id)
    bed = add(garden, "Bed", "plants", BIG, region)
    add(garden, "Pond", "water", box(5, 5, 15, 15), region)
    garden.turn_plants(bed, ["una"], True)
    before = plan(garden, bed).layout.plants
    garden.shift(region, 10, -5)
    after = plan(garden, bed).layout.plants
    assert all(math.isclose(a.x + 10, b.x) and math.isclose(a.y - 5, b.y) for a, b in zip(before, after, strict=True))


def test_open_water_of_any_size_gets_no_warning(garden):
    lake = add(garden, "Lake", "water", box(0, 0, 50, 50))
    assert plan(garden, lake).warning is None
    garden.turn_plants(lake, ["una"], True)
    assert "larger than 1,000 sq ft" in plan(garden, lake).warning
