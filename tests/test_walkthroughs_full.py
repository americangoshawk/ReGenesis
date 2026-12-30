"""The five walkthroughs in SPEC.md, Appendix-4, from start to finish, without a window.

Each step is done the way the screens will do it: through a Document and a Planner.
test_walkthroughs.py checks the same numbers stage by stage.
"""
from collections import Counter

import pytest

from regenesis.core.database import Database, Locality
from regenesis.core.document import Document
from regenesis.core.planner import Planner
from regenesis.core.geometry import Polygon
from test_walkthroughs import (BACK_BED, BLUESTEM, BUTTON, DATA, DULUTH, ELY, LA_CRESCENT, PLANTS, ROCHESTER,
                               SHADE_CLICKS, SMOKE, STIFF, box, pytestmark)  # noqa: F401


class User:
    """Does what a person would do in the app, and reads what it shows."""

    def __init__(self, planner, place=ROCHESTER):
        self.planner, self.doc = planner, Document()
        self.root = self.doc.project.id
        self.ids = {p.scientific_name: p.plant_id for p in planner.db.plants.values()}
        self.doc.set_location(*place, planner.db)

    def design(self, parent, name, corners=None, **properties):
        node = self.doc.add_design(parent)
        self.doc.rename(node, name)
        if corners:
            self.doc.set_corners(node, corners)
        for prop, value in properties.items():
            self.doc.set_property(node, prop, value)
        return node

    def region(self, parent, name):
        node = self.doc.add_region(parent)
        self.doc.rename(node, name)
        return node

    def types(self, node, *lines):
        """Type more macro lines at the end."""
        old = self.doc.project.find(node).macro
        self.doc.set_macro(node, "\n".join([*filter(None, [old]), *lines]))
        self.doc.end_merge()

    def clicks(self, node, *names):
        for name in names:
            self.doc.turn_plants(node, [self.ids[name]], True)

    def plan(self, node):
        return self.planner.plan(self.doc.project, self.doc.project.find(node))

    def listed(self, node):
        return len(self.plan(node).macro.resolved)

    def quantities(self, node):
        return self.named(self.plan(node).quantities)

    def totals(self, node=None):
        return self.named(self.planner.totals(self.doc.project, node))

    def named(self, numbers):
        return {self.planner.db.plants[i].scientific_name: n for i, n in numbers.items()}

    def area(self, node):
        return Polygon(self.doc.project.find(node).corners).area

    def check_reopening(self, tmp_path):
        """Save, reopen in a fresh app and get the same project, with every plant in the same place."""
        self.doc.save(tmp_path / "project.rgp")
        again = Document.open(tmp_path / "project.rgp")
        fresh = Planner(self.planner.db)
        assert again.project == self.doc.project and not again.modified
        for design in again.project.designs():
            assert fresh.plan(again.project, design).layout == self.plan(design.id).layout


@pytest.fixture(scope="module")
def planner():
    return Planner(Database(DATA, PLANTS))


def test_example_1_simple_yard(planner, tmp_path):
    user = User(planner)
    doc = user.doc
    doc.rename(user.root, "Smith Residence")
    assert doc.undo_label == "Rename Project"
    assert doc.project.home_county == "MN_Olmsted" and doc.project.locality is Locality.ADJACENT
    assert len(planner.candidates(doc.project)) == 435
    doc.set_locality(Locality.SAME)
    assert len(planner.candidates(doc.project)) == 294
    doc.undo()
    doc.set_size(80, 60)

    yard = user.region(user.root, "Yard")
    front = user.design(yard, "Front Bed", box(24, 6))
    assert user.area(front) == 144 and user.listed(front) == 217
    doc.set_property(front, "max_height_ft", 4)
    assert user.listed(front) == 170
    user.types(front, "exclude genus=Carex")
    assert user.listed(front) == 150
    user.types(front, "count little bluestem 5", "weight prairie smoke 2x")
    clicks = ("Asclepias tuberosa", "Rudbeckia hirta", BUTTON, "Symphyotrichum oolentangiense", "Dalea purpurea")
    user.clicks(front, *clicks)
    assert user.quantities(front) == {BLUESTEM: 5, SMOKE: 15, **dict.fromkeys(clicks, 7)}

    back = user.design(yard, "Back Bed", BACK_BED, sun="part shade")
    assert user.area(back) == 180 and user.listed(back) == 251
    user.types(back, "count sweet joe pye weed 3", "weight wild blue phlox 2x", "weight pennsylvania sedge 2x")
    user.clicks(back, *SHADE_CLICKS)
    assert user.quantities(back) == {"Eutrochium purpureum": 3, "Phlox divaricata": 31, "Carex pensylvanica": 31,
                                     **dict.fromkeys(SHADE_CLICKS, 15)}

    combined = user.totals(yard)
    assert (len(combined), sum(combined.values())) == (14, 180) and combined == user.totals()
    user.check_reopening(tmp_path)


def test_example_2_inherited_properties(planner, tmp_path):
    user = User(planner)
    doc = user.doc
    yard, slope = user.region(user.root, "Yard"), user.region(user.root, "Slope")
    doc.set_property(slope, "soil_moisture", "Dry")
    assert doc.project.find(slope).overrides == {"soil_moisture": "Dry"}

    bank = user.design(slope, "Dry Bank", box(15, 8))
    assert user.listed(bank) == 138
    user.types(bank, "count little bluestem 4", "weight june grass 2x", "weight prairie smoke 2x",
               "weight button blazing star 2x")
    clicks = ("Asclepias tuberosa", "Dalea purpurea")
    user.clicks(bank, *clicks)
    sunny = {BLUESTEM: 4, "Koeleria macrantha": 12, SMOKE: 12, BUTTON: 12, **dict.fromkeys(clicks, 6)}
    assert user.quantities(bank) == sunny

    garden = user.design(slope, "Rain Garden")
    dry_list = user.plan(garden).macro.resolved
    assert user.area(garden) == 100 and len(dry_list) == 138
    doc.set_property(garden, "soil_moisture", "Medium-Wet")
    assert user.listed(garden) == 223 and len(user.plan(garden).macro.resolved & dry_list) == 36
    user.types(garden, "count rose milkweed 3")
    wet = ("Iris virginica var. shrevei", "Lobelia siphilitica", "Liatris pycnostachya", "Helenium autumnale", "Zizia aurea")
    user.clicks(garden, *wet)
    rainy = {"Asclepias incarnata": 3, **dict.fromkeys(wet, 6)}
    assert user.quantities(garden) == rainy

    doc.set_property(slope, "sun", "part shade")
    assert (user.listed(bank), user.listed(garden)) == (113, 224)
    assert user.quantities(bank) == {BLUESTEM: 4, SMOKE: 15, BUTTON: 15, **dict.fromkeys(clicks, 7)}
    assert [d.line for d in user.plan(bank).macro.diagnostics] == [2]
    doc.undo()
    assert user.quantities(bank) == sunny

    doc.move(bank, yard)
    assert doc.project.value(bank, "soil_moisture") == "Medium" and user.listed(bank) == 217
    doc.undo()
    doc.inherit(garden, "soil_moisture")
    plan = user.plan(garden)
    assert not plan.quantities and len(plan.no_longer_match) == 5     # the sixth, rose milkweed, is a macro line
    assert "Medium-Wet" in plan.no_longer_match[user.ids["Zizia aurea"]]
    doc.set_property(garden, "soil_moisture", "Medium-Wet")
    assert user.quantities(garden) == rainy
    user.check_reopening(tmp_path)


def test_example_3_border_and_large_counties(planner, tmp_path):
    db = planner.db
    user = User(planner, LA_CRESCENT)
    assert db.counties[user.doc.project.home_county].label == "Houston, MN"
    assert len(planner.candidates(user.doc.project)) == 451
    houston = planner.candidates(user.doc.project)
    user.doc.set_home_county("WI_La Crosse")
    assert len(planner.candidates(user.doc.project)) == 442
    assert len(planner.candidates(user.doc.project) ^ houston) == 17
    user.check_reopening(tmp_path)

    lists = {}
    for place, number in ((DULUTH, 412), (ELY, 352)):
        user = User(planner, place)
        user.doc.set_locality(Locality.MILES_100)
        lists[place] = planner.candidates(user.doc.project)
        assert user.doc.project.home_county == "MN_St. Louis" and len(lists[place]) == number
    assert len(lists[DULUTH] ^ lists[ELY]) == 60


def test_example_4_lawn_driveway_house_and_bed(planner, tmp_path):
    user = User(planner)
    doc = user.doc
    doc.set_size(100, 80)
    yard = user.region(user.root, "Front Yard")
    assert user.area(yard) == 98 * 78      # one foot inside the project
    for name, kind, corners in (("House", "building", box(40, 28)), ("Driveway", "hard surface", box(12, 40)),
                                ("Front Walk", "pathway", box(4, 20)), ("Lawn", "turf grass", box(75, 40))):
        node = user.design(yard, name, corners)
        doc.set_design_type(node, kind)
        assert user.plan(node) is None
    lawn = node

    left = user.design(yard, "Left Bed", box(18, 6), sun="part shade", max_height_ft=3)
    assert user.area(left) == 108 and user.listed(left) == 172
    user.types(left, "weight wild blue phlox 2x", "weight pennsylvania sedge 2x")
    user.clicks(left, *SHADE_CLICKS)
    bed = {"Phlox divaricata": 24, "Carex pensylvanica": 24, **dict.fromkeys(SHADE_CLICKS, 12)}
    assert user.quantities(left) == bed

    right = doc.duplicate(left)
    assert doc.project.find(right).name == "Left Bed 2"
    doc.set_corners(right, [(x + 22, y) for x, y in doc.project.find(right).corners], "Move Shape")
    doc.rename(right, "Right Bed")
    assert user.quantities(right) == bed
    places = [sorted((p.x - min(x for x, _ in doc.project.find(n).corners)) for p in user.plan(n).layout.plants)
              for n in (left, right)]
    assert places[0] != places[1]                               # its own arrangement
    assert user.totals(yard) == {name: 2 * n for name, n in bed.items()}
    assert sum(user.totals(yard).values()) == 192

    doc.set_design_type(lawn, "plants")
    assert "larger than 1,000 sq ft" in user.plan(lawn).warning
    doc.undo()
    assert user.plan(lawn) is None
    user.check_reopening(tmp_path)


def test_each_design_keeps_its_own_arrangement(planner):
    """Two beds alike in everything but their seed, one exactly on top of the other."""
    user = User(planner)
    first = user.design(user.root, "Bed", box(10, 10))
    user.types(first, "count little bluestem 5")
    second = user.doc.duplicate(first)
    user.doc.set_corners(second, box(10, 10))
    layouts = [user.plan(n).layout for n in (first, second)]
    assert layouts[0] != layouts[1] and layouts[0].placed == layouts[1].placed
    user.doc.set_size(90, 90)                                   # an unrelated change moves nothing
    assert user.plan(first).layout is layouts[0]


def test_example_5_macro_language(planner, tmp_path):
    user = User(planner)
    bed = user.design(user.root, "Pollinator Bed", box(14, 12))
    assert user.area(bed) == 168 and user.listed(bed) == 217 and not user.quantities(bed)
    user.types(bed, "exclude genus=Solidago")
    assert user.listed(bed) == 212
    user.types(bed, "include Solidago rigida")
    assert user.listed(bed) == 213 and list(user.quantities(bed)) == [STIFF]
    user.types(bed, "count compass plant 2", "count rose milkweed 3", "weight little bluestem 3x",
               "weight prairie blazing star 2x")
    before = user.quantities(bed)
    user.types(bed, "weight golden alexanders 2x")
    assert user.quantities(bed) == before and user.plan(bed).macro.notes
    user.doc.undo()
    user.types(bed, "weight Zizia aurea 2x")
    counted = {"Silphium laciniatum": 2, "Asclepias incarnata": 3}
    assert user.quantities(bed) == {**counted, BLUESTEM: 11, "Liatris pycnostachya": 7, "Zizia aurea": 7, STIFF: 3}

    user.types(bed, "count little bluestem 5")
    assert user.plan(bed).macro.superseded == {5}
    crowded = {**counted, BLUESTEM: 5, "Liatris pycnostachya": 15, "Zizia aurea": 15, STIFF: 7}
    assert user.quantities(bed) == crowded and sum(crowded.values()) == 47

    macro = user.doc.project.find(bed).macro
    user.doc.set_macro(bed, macro.replace("plant 2", "plant 12"))
    assert user.plan(bed).error is None
    assert Counter(user.quantities(bed)) >= Counter({"Silphium laciniatum": 12, "Asclepias incarnata": 3, BLUESTEM: 5})
    user.doc.set_macro(bed, macro.replace("plant 2", "plant 20"))
    assert "All of them would fit at spacing" in user.plan(bed).error
    user.doc.undo()
    assert user.quantities(bed) == crowded

    user.types(bed, "exclude aster")
    assert user.listed(bed) == 200
    user.doc.undo()
    user.types(bed, "exclude Asclepias")
    assert user.listed(bed) == 205
    assert "'rose milkweed' is excluded by line 9." in [d.message for d in user.plan(bed).macro.diagnostics]
    assert "Asclepias incarnata" not in user.quantities(bed)
    user.check_reopening(tmp_path)
