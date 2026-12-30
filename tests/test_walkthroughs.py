"""The walkthroughs in SPEC.md, Appendix-4, run on the real plant data.

That data is not in Git, so these are skipped where it is missing.
"""
import json
from pathlib import Path

import pytest

from regenesis.core.database import Database, Locality
from regenesis.core.databases import plants_file
from regenesis.core.filters import Conditions, suits
from regenesis.core.geometry import Polygon
from regenesis.core.macro import evaluate
from regenesis.core.my_plants import MyPlants
from regenesis.core.names import NameIndex
from regenesis.core.pipeline import plan_bed, unavailable_plants

DATA = Path(__file__).resolve().parent.parent / "databases"
PLANTS = plants_file(DATA)
if PLANTS and len(json.loads(PLANTS.read_text(encoding="utf-8"))) != 544:
    PLANTS = None       # another database, for which other results are right
pytestmark = pytest.mark.skipif(not PLANTS, reason="the real plant data is not on this computer")

ROCHESTER, LA_CRESCENT = (44.02, -92.47), (43.83, -91.30)
DULUTH, WEST_DULUTH, ELY = (46.79, -92.10), (46.70, -92.22), (47.90, -91.87)


@pytest.fixture(scope="module")
def db():
    return Database(DATA, PLANTS)


def candidates(db, place, locality, home=None):
    home = home or db.home_county(*place)
    return db.native_to(db.counties_in_reach(home, locality, *place))


@pytest.fixture(scope="module")
def near_rochester(db):
    return [db.plants[i] for i in candidates(db, ROCHESTER, Locality.ADJACENT)]


def matching(plants, **settings):
    return {p.plant_id for p in plants if suits(p, Conditions(**settings))}


@pytest.mark.parametrize("place, county", [
    (ROCHESTER, "MN_Olmsted"), (LA_CRESCENT, "MN_Houston"), (DULUTH, "MN_St. Louis"),
    (WEST_DULUTH, "MN_St. Louis"), (ELY, "MN_St. Louis"), ((35, -60), None), ((61.2, -149.9), None)])
def test_home_county(db, place, county):
    found = db.home_county(*place)
    assert (found.key if found else None) == county


@pytest.mark.parametrize("place, choices", [
    (ROCHESTER, ["Olmsted, MN", "Dodge, MN", "Fillmore, MN", "Goodhue, MN", "Mower, MN", "Wabasha, MN", "Winona, MN"]),
    (LA_CRESCENT, ["Houston, MN", "Allamakee, IA", "Fillmore, MN", "La Crosse, WI", "Vernon, WI", "Winneshiek, IA", "Winona, MN"])])
def test_home_county_list(db, place, choices):
    assert [c.label for c in db.home_county_choices(db.home_county(*place))] == choices


@pytest.mark.parametrize("place, same, adjacent, miles_100", [
    (ROCHESTER, 294, 435, 470), (LA_CRESCENT, 379, 451, 467), (DULUTH, 289, 339, 412), (ELY, 289, 339, 352)])
def test_example_3_candidate_plants(db, place, same, adjacent, miles_100):
    assert [len(candidates(db, place, x)) for x in Locality] == [same, adjacent, miles_100]


def test_example_3_choosing_the_other_county(db):
    la_crosse = candidates(db, LA_CRESCENT, Locality.ADJACENT, db.counties["WI_La Crosse"])
    assert len(la_crosse) == 442
    assert len(la_crosse ^ candidates(db, LA_CRESCENT, Locality.ADJACENT)) == 17


def test_example_3_counties_within_100_miles(db):
    reach = {p: db.counties_in_reach(db.home_county(*p), Locality.MILES_100, *p) for p in (DULUTH, ELY)}
    assert (len(reach[DULUTH]), len(reach[ELY])) == (20, 9)
    assert "MN_Koochiching" in reach[DULUTH]
    assert len(db.native_to(reach[DULUTH]) ^ db.native_to(reach[ELY])) == 60


def test_example_1_front_bed(near_rochester):
    steps = [dict(), dict(sun="full sun"), dict(sun="full sun", soil_moisture="Medium"),
             dict(sun="full sun", soil_moisture="Medium", soil_type="loam", min_height_ft=.5, max_height_ft=4)]
    assert [len(matching(near_rochester, **s)) for s in steps] == [435, 357, 221, 170]


def test_example_1_back_bed(near_rochester):
    assert len(matching(near_rochester, sun="part shade", soil_moisture="Medium", min_height_ft=.5)) == 251


def test_example_2(near_rochester):
    def beds(sun):
        return [matching(near_rochester, sun=sun, soil_moisture=m, min_height_ft=.5) for m in ("Dry", "Medium-Wet")]
    dry, wet = beds("full sun")
    assert (len(dry), len(wet), len(dry & wet)) == (138, 223, 36)
    assert [len(b) for b in beds("part shade")] == [113, 224]


def test_example_4_left_bed(near_rochester):
    assert len(matching(near_rochester, sun="part shade", soil_moisture="Medium", min_height_ft=.5, max_height_ft=3)) == 172


def test_example_5_bed(near_rochester):
    assert len(matching(near_rochester, sun="full sun", soil_moisture="Medium", min_height_ft=.5)) == 217


def test_plants_without_a_county_map(db):
    assert len(db.plants) == 544
    assert len(db.plants_without_range()) == 69


# Macros (Stage 4)

FRONT_BED = dict(sun="full sun", soil_moisture="Medium", soil_type="loam", min_height_ft=.5, max_height_ft=4)
POLLINATOR_BED = dict(sun="full sun", soil_moisture="Medium", min_height_ft=.5)


@pytest.fixture(scope="module")
def run(db):
    """Runs macro lines on a bed near Rochester, with the adjacent-county setting."""
    names = NameIndex(db.plants.values())
    reach = db.counties_in_reach(db.home_county(*ROCHESTER), Locality.ADJACENT)
    return lambda settings, *lines: evaluate(
        "\n".join(lines), names, unavailable_plants(db, reach, Conditions(**settings)))


def shown(db, ids):
    return {db.plants[i].scientific_name for i in ids}


def test_introducing_wild_petunia(db, run):
    """It grows wild in Iowa and Wisconsin, but is not recorded near Rochester."""
    dry = FRONT_BED | dict(soil_moisture="Medium-Dry")
    before = run(dry)
    assert run(dry, "include wild petunia").resolved == before.resolved
    result = run(dry, "introduce wild petunia", "count wild petunia 7")
    (petunia,) = result.resolved - before.resolved
    assert db.plants[petunia].scientific_name == "Ruellia humilis"
    assert result.enabled == {petunia} and result.quantities[petunia].value == 7 and not result.diagnostics
    in_shade = run(dry | dict(sun="shade"), "introduce wild petunia", "allow wild petunia")
    assert in_shade.enabled == {petunia} and not in_shade.diagnostics
    assert in_shade.notes[1] == (2, "'wild petunia' is allowed here. The database says it needs full sun.")


def test_wild_ginger_in_full_sun(db, run):
    assert [d.message for d in run(FRONT_BED, "include wild ginger").diagnostics] == [
        "'wild ginger' does not match this design: needs shade. To use it anyway, type: allow wild ginger"]
    result = run(FRONT_BED, "allow wild ginger", "count wild ginger 6")
    assert shown(db, result.enabled) == {"Asarum canadense"} and not result.diagnostics


def test_water_plants_near_rochester(db, run):
    """Allegheny monkey flower grows at the water's edge. Others need allow."""
    def offered(depth, *lines):
        return shown(db, run(dict(sun="full sun", min_height_ft=.5, water=depth), *lines).resolved)
    everywhere = offered("Any depth")
    assert len(everywhere) == 21
    assert "Mimulus ringens" in offered("Shoreline") and "Mimulus ringens" not in offered("Shallow")
    assert "Sagittaria latifolia" in offered("Shoreline") & offered("Shallow") - offered("Deep")
    assert offered("Shoreline") | offered("Shallow") | offered("Deep") == everywhere
    assert "Mimulus ringens" in offered("Deep", "allow allegheny monkey flower")
    assert "Asclepias incarnata" not in everywhere and "Asclepias incarnata" in offered("Any depth", "allow Asclepias incarnata")


def test_example_1_macros(db, run):
    result = run(FRONT_BED, "exclude genus=Carex", "count little bluestem 5", "weight prairie smoke 2x")
    assert len(result.resolved) == 150
    assert shown(db, result.enabled) == {"Schizachyrium scoparium", "Geum triflorum"}
    back = run(dict(sun="part shade", soil_moisture="Medium", min_height_ft=.5), "count sweet joe pye weed 3",
               "weight wild blue phlox 2x", "weight pennsylvania sedge 2x")
    assert len(back.enabled) == 3 and not back.diagnostics and not back.notes


def test_example_2_june_grass_drops_out(run):
    macro = ("count little bluestem 4", "weight june grass 2x", "weight prairie smoke 2x", "weight button blazing star 2x")
    dry = dict(sun="full sun", soil_moisture="Dry", min_height_ft=.5)
    assert len(run(dry, *macro).enabled) == 4 and not run(dry, *macro).diagnostics
    shaded = run(dry | dict(sun="part shade"), *macro)
    assert len(shaded.enabled) == 3
    assert [(d.line, d.message) for d in shaded.diagnostics] == [
        (2, "'june grass' does not match this design: needs full sun. To use it anyway, type: allow june grass")]


def test_example_5_filters(db, run):
    lines = ["exclude genus=Solidago", "include Solidago rigida"]
    assert [len(run(POLLINATOR_BED, *lines[:n]).resolved) for n in range(3)] == [217, 212, 213]
    assert shown(db, run(POLLINATOR_BED, *lines).enabled) == {"Oligoneuron rigidum"}


EXAMPLE_5 = ("exclude genus=Solidago", "include Solidago rigida", "count compass plant 2", "count rose milkweed 3",
             "weight little bluestem 3x", "weight prairie blazing star 2x")


def test_example_5_golden_alexanders(db, run):
    both = run(POLLINATOR_BED, *EXAMPLE_5, "weight golden alexanders 2x")
    assert len(both.enabled) == 5
    assert both.notes == [(7, "'golden alexanders' matches 2 plants; it applies only to those you have enabled.")]
    one = run(POLLINATOR_BED, *EXAMPLE_5, "weight Zizia aurea 2x")
    assert "Zizia aurea" in shown(db, one.enabled) and len(one.enabled) == 6 and not one.notes


def test_example_5_changes_and_mistakes(run):
    macro = (*EXAMPLE_5, "weight Zizia aurea 2x", "count little bluestem 5")
    result = run(POLLINATOR_BED, *macro)
    assert result.superseded == {5} and not result.diagnostics
    assert sorted((q.kind, q.value) for q in result.quantities.values()) == [
        ("count", 2), ("count", 3), ("count", 5), ("weight", 2), ("weight", 2)]
    assert len(run(POLLINATOR_BED, *macro, "exclude aster").resolved) == 200
    no_milkweed = run(POLLINATOR_BED, *macro, "exclude Asclepias")
    assert len(no_milkweed.resolved) == 205
    assert [(d.line, d.message) for d in no_milkweed.diagnostics] == [(4, "'rose milkweed' is excluded by line 9.")]


def test_every_name_finds_its_own_plant(db):
    names = NameIndex(db.plants.values())
    missed = [(p.plant_id, n) for p in db.plants.values()
              for n in (p.scientific_name, p.accepted_name, *p.common_names, *p.synonyms)
              if p.plant_id not in names.find(n)]
    assert missed == []


def test_plurals_find_the_same_plants(db):
    names = NameIndex(db.plants.values())
    plurals = "goldenrods asters sedges grasses daisies rushes lilies milkweeds roses irises phloxes"
    singular = "goldenrod aster sedge grass daisy rush lily milkweed rose iris phlox".split()
    for many, one in zip(plurals.split(), singular, strict=True):
        assert names.find(many) == names.find(one) != frozenset(), many


# Quantities and placement (Stage 6)

@pytest.fixture(scope="module")
def plan(db):
    """Plans a bed near Rochester. on lists the plants the user clicks. Returns names and numbers."""
    names = NameIndex(db.plants.values())
    reach = db.counties_in_reach(db.home_county(*ROCHESTER), Locality.ADJACENT)
    ids = {p.scientific_name: p.plant_id for p in db.plants.values()}

    def run_plan(corners, settings, *lines, on=(), seed=1):
        result = plan_bed(Polygon(corners), "\n".join(lines), db.plants, names,
                          unavailable_plants(db, reach, Conditions(**settings)),
                          turned_on={ids[n] for n in on}, seed=seed)
        return result, {db.plants[i].scientific_name: n for i, n in result.quantities.items()}
    return run_plan


def box(width, depth):
    return [(0, 0), (width, 0), (width, depth), (0, depth)]


BACK_BED = [(0, 0), (20, 0), (20, 6), (10, 6), (10, 12), (0, 12)]      # an L of 180 sq ft
SHADE = dict(sun="part shade", soil_moisture="Medium", min_height_ft=.5)
SHADE_CLICKS = ("Aquilegia canadensis", "Geranium maculatum", "Polemonium reptans", "Solidago flexicaulis")
DRY = dict(sun="full sun", soil_moisture="Dry", min_height_ft=.5)
DRY_MACRO = ("count little bluestem 4", "weight june grass 2x", "weight prairie smoke 2x",
             "weight button blazing star 2x")
BLUESTEM, SMOKE, BUTTON = "Schizachyrium scoparium", "Geum triflorum", "Liatris aspera"


def test_example_1_front_bed_quantities(plan):
    result, quantities = plan(
        box(24, 6), FRONT_BED, "exclude genus=Carex", "count little bluestem 5", "weight prairie smoke 2x",
        on=("Asclepias tuberosa", "Rudbeckia hirta", BUTTON, "Symphyotrichum oolentangiense", "Dalea purpurea"))
    assert result.layout.complete and sum(quantities.values()) == 55
    assert quantities == {BLUESTEM: 5, SMOKE: 15, "Asclepias tuberosa": 7, "Rudbeckia hirta": 7, BUTTON: 7,
                          "Symphyotrichum oolentangiense": 7, "Dalea purpurea": 7}


def test_example_1_back_bed_quantities(plan):
    result, quantities = plan(BACK_BED, SHADE, "count sweet joe pye weed 3", "weight wild blue phlox 2x",
                              "weight pennsylvania sedge 2x", on=SHADE_CLICKS)
    assert result.layout.complete and sum(quantities.values()) == 125
    assert quantities == {"Eutrochium purpureum": 3, "Phlox divaricata": 31, "Carex pensylvanica": 31,
                          **dict.fromkeys(SHADE_CLICKS, 15)}


def test_example_2_dry_bank_quantities(plan):
    clicks = ("Asclepias tuberosa", "Dalea purpurea")
    result, quantities = plan(box(15, 8), DRY, *DRY_MACRO, on=clicks)
    assert result.layout.complete
    assert quantities == {BLUESTEM: 4, "Koeleria macrantha": 12, SMOKE: 12, BUTTON: 12, **dict.fromkeys(clicks, 6)}
    result, quantities = plan(box(15, 8), DRY | dict(sun="part shade"), *DRY_MACRO, on=clicks)
    assert result.layout.complete
    assert quantities == {BLUESTEM: 4, SMOKE: 15, BUTTON: 15, **dict.fromkeys(clicks, 7)}


def test_example_2_rain_garden_quantities(plan):
    clicks = ("Iris virginica var. shrevei", "Lobelia siphilitica", "Liatris pycnostachya", "Helenium autumnale",
              "Zizia aurea")
    wet = dict(sun="full sun", soil_moisture="Medium-Wet", min_height_ft=.5)
    result, quantities = plan(box(10, 10), wet, "count rose milkweed 3", on=clicks)
    assert result.layout.complete
    assert quantities == {"Asclepias incarnata": 3, **dict.fromkeys(clicks, 6)}
    # Set back to Dry, the bed is empty but the choices are remembered
    result, quantities = plan(box(10, 10), DRY, "count rose milkweed 3", on=clicks)
    assert quantities == {} and len(result.no_longer_match) == 5


def test_example_4_left_bed_quantities(plan):
    result, quantities = plan(box(18, 6), SHADE | dict(max_height_ft=3), "weight wild blue phlox 2x",
                              "weight pennsylvania sedge 2x", on=SHADE_CLICKS)
    assert result.layout.complete
    assert quantities == {"Phlox divaricata": 24, "Carex pensylvanica": 24, **dict.fromkeys(SHADE_CLICKS, 12)}


STIFF, COMPASS = "Oligoneuron rigidum", "Silphium laciniatum"


def test_example_5_quantities(plan):
    macro = (*EXAMPLE_5, "weight Zizia aurea 2x")
    others = {"Liatris pycnostachya": 7, "Zizia aurea": 7, STIFF: 3}
    result, quantities = plan(box(14, 12), POLLINATOR_BED, *macro)
    assert result.layout.complete
    assert quantities == {COMPASS: 2, "Asclepias incarnata": 3, BLUESTEM: 11, **others}
    result, quantities = plan(box(14, 12), POLLINATOR_BED, *macro, "count little bluestem 5")
    assert result.layout.complete
    assert quantities == {COMPASS: 2, "Asclepias incarnata": 3, BLUESTEM: 5, "Liatris pycnostachya": 15,
                          "Zizia aurea": 15, STIFF: 7}


@pytest.mark.parametrize("compass", [12, 13])
@pytest.mark.parametrize("seed", range(4))
def test_example_5_every_count_plant_gets_a_place(plan, compass, seed):
    """These fit, though tightly, so settling for fewer is a bug."""
    macro = [line.replace("compass plant 2", f"compass plant {compass}") for line in EXAMPLE_5]
    result, quantities = plan(box(14, 12), POLLINATOR_BED, *macro, "weight Zizia aurea 2x",
                              "count little bluestem 5", seed=seed)
    assert result.error is None
    assert (quantities[COMPASS], quantities["Asclepias incarnata"], quantities[BLUESTEM]) == (compass, 3, 5)


def test_example_5_too_many_compass_plants(plan):
    macro = [line.replace("compass plant 2", "compass plant 20") for line in EXAMPLE_5]
    result, quantities = plan(box(14, 12), POLLINATOR_BED, *macro, "weight Zizia aurea 2x", "count little bluestem 5")
    assert result.error.startswith("Could not fit all count plants: ")
    assert quantities[COMPASS] < 20 and quantities[STIFF] == quantities["Zizia aurea"] == 0


def test_introducing_a_plant_without_a_county_map(db, run):
    """As Database Details tells the user to."""
    plant = next(p for p in db.plants_without_range() if suits(p, Conditions(**POLLINATOR_BED)))
    assert plant.plant_id not in run(POLLINATOR_BED).resolved
    assert plant.plant_id in run(POLLINATOR_BED, f"introduce {plant.scientific_name}").enabled
    mine = db.with_plants(MyPlants().change(plant.plant_id, plant.scientific_name, {"native_states": ["MN"]}))
    olmsted = [db.home_county(*ROCHESTER).key]
    assert plant.plant_id not in db.native_to(olmsted) and plant.plant_id in mine.native_to(olmsted)
    assert plant not in mine.plants_without_range() and len(mine.plants_without_range()) == 68
