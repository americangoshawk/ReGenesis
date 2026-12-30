"""The rows of the Plant Selector, and plans that move with their bed."""
import pytest
from conftest import small_database

from regenesis.core.databases import plants_file
from regenesis.core.database import Database
from regenesis.core.document import Document
from regenesis.core.plant_list import bloom_range, combined_rows, design_rows, sort_rows
from regenesis.core.planner import Planner


@pytest.fixture
def planner(tmp_path):
    folder = small_database(tmp_path / "plants")
    return Planner(Database(folder, plants_file(folder)))


@pytest.fixture
def doc(planner):
    doc = Document()
    doc.set_location(45.5, -99.5, planner.db)
    return doc


def rows(planner, doc, node, planned=True):
    design = doc.project.find(node)
    return {r.plant.plant_id: r for r in design_rows(planner, doc.project, design, planner.plan(doc.project, design) if planned else None)}


def test_design_rows(planner, doc):
    bed = doc.add_design(doc.project.id)
    doc.set_macro(bed, "count una 2")
    found = rows(planner, doc, bed)
    assert set(found) == {"una", "duo"}                 # tria needs shade
    assert (found["una"].on, found["una"].quantity) == (True, 2) and (found["duo"].on, found["duo"].quantity) == (False, None)
    assert rows(planner, doc, bed, planned=False)["una"].quantity is None       # on, but not worked out yet
    doc.turn_plants(bed, ["duo"], True)
    doc.set_property(bed, "max_height_ft", 1.0)
    lost = rows(planner, doc, bed)["duo"]
    assert not lost.on and lost.reason == "too tall"


def test_an_older_plan_does_not_number_new_plants(planner, doc):
    bed = doc.add_design(doc.project.id)
    doc.set_macro(bed, "count una 2")
    old = planner.plan(doc.project, doc.project.find(bed))
    doc.turn_plants(bed, ["duo"], True)
    now = {r.plant.plant_id: r.quantity for r in design_rows(planner, doc.project, doc.project.find(bed), old)}
    assert now == {"una": 2, "duo": None}


def test_combined_rows(planner, doc):
    yard = doc.add_region(doc.project.id)
    a, b = doc.add_design(yard), doc.add_design(yard)
    doc.set_macro(a, "count una 2\ncount duo 1")
    doc.set_macro(b, "count una 3")

    def total(plan_of=lambda d: planner.plan(doc.project, d)):
        return {r.plant.plant_id: r.quantity for r in combined_rows(planner, doc.project, yard, plan_of)}
    assert total() == {"una": 5, "duo": 1}
    assert total(lambda d: planner.plan(doc.project, d) if d.id == a else None) == {"una": None, "duo": 1}
    doc.set_included(b, False)
    assert total() == {"una": 2, "duo": 1}


def test_sorting(planner, doc):
    bed = doc.add_design(doc.project.id)
    doc.set_property(bed, "sun", "shade")
    doc.set_macro(bed, "count tria 4")
    found = list(rows(planner, doc, bed).values())
    names = [[r.plant.plant_id for r in sort_rows(found, by, down)] for by in ("name", "quantity") for down in (False, True)]
    assert names == [["duo", "tria"], ["tria", "duo"], ["tria", "duo"], ["tria", "duo"]]    # no number: last both ways
    assert bloom_range(found) == range(6, 9)            # June to August


def test_a_moved_bed_keeps_its_arrangement(planner, doc):
    bed = doc.add_design(doc.project.id)
    doc.set_macro(bed, "weight una 1x\nweight duo 1x")
    before = planner.plan(doc.project, doc.project.find(bed)).layout.plants
    doc.shift(bed, 13.7, -4.1)
    assert planner.known(doc.project, doc.project.find(bed)) is None
    after = planner.plan(doc.project, doc.project.find(bed), cancelled=lambda: 1 / 0).layout.plants     # not placed anew
    assert [(p.plant_id, round(p.x, 4), round(p.y, 4)) for p in after] == [
        (p.plant_id, round(p.x + 13.7, 4), round(p.y - 4.1, 4)) for p in before]
    assert planner.known(doc.project, doc.project.find(bed)).layout.plants == after
