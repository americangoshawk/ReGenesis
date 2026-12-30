"""Location rules on a made-up map: a row of one-degree counties, A to E, west to east.

At latitude 45 each is about 49 miles wide. B has a lake (a hole) in it.
"""
import json

import pytest

from regenesis.core.database import Database, Locality


@pytest.fixture
def db(tmp_path):
    names, jurisdictions, outlines = "ABCDE", {}, {}
    for i, n in enumerate(names):
        state = "XX" if i < 3 else "YY"
        key = lambda j: f"{'XX' if j < 3 else 'YY'}_{names[j]}"
        w = -100 + i
        jurisdictions[key(i)] = {
            "name": n, "state_province": state, "centroid_lat": 45.5, "centroid_lng": w + .5,
            "adjacent": [key(j) for j in (i + 1, i - 1) if 0 <= j < 5]}
        outlines[key(i)] = [[w, 45, w + 1, 45, w + 1, 46, w, 46]]
    outlines["XX_B"].append([-98.8, 45.4, -98.4, 45.4, -98.4, 45.6, -98.8, 45.6])
    plants = {f"p{i}": {"plant_id": f"P-{i}", "scientific_name": f"Exampla {n}", "common_names": [n]}
              for i, n in enumerate(["una", "duo", "tria", "nulla"])}
    places = {"XX": {"P-0": ["XX_A"], "P-1": ["XX_A", "XX_B", "XX_C"], "P-9": ["XX_A"]},
              "YY": {"P-2": ["YY_D"]}}
    (tmp_path / "plant_locations").mkdir()
    for state, entries in places.items():
        (tmp_path / "plant_locations" / f"{state}_locations.json").write_text(
            json.dumps({k: {"native_jurisdictions": v} for k, v in entries.items()}))
    for name, data in (("plant_properties", plants), ("jurisdictions", jurisdictions),
                       ("county_boundaries", outlines)):
        (tmp_path / f"{name}.json").write_text(json.dumps(data))
    return Database(tmp_path)


def test_home_county(db):
    assert db.home_county(45.5, -99.9).key == "XX_A"
    assert db.home_county(45.97, -96.5).key == "YY_D"
    assert db.home_county(46.02, -99.5).key == "XX_A"    # 1.4 miles outside
    assert db.home_county(46.10, -99.5) is None           # 7 miles outside
    assert db.home_county(45.41, -98.6).key == "XX_B"    # in the lake, near its shore
    assert db.home_county(45.5, -98.6) is None            # in the middle of the lake


def test_county_without_plant_data_is_not_covered(db):
    (db.folder / "plant_locations" / "YY_locations.json").unlink()
    assert db.home_county(45.5, -96.5) is None


def test_choices_are_home_first_then_by_name(db):
    assert [c.label for c in db.home_county_choices(db.counties["XX_C"])] == ["C, XX", "B, XX", "D, YY"]


def test_locality(db):
    home = db.counties["XX_C"]
    assert db.counties_in_reach(home, Locality.SAME) == {"XX_C"}
    assert db.counties_in_reach(home, Locality.ADJACENT) == {"XX_B", "XX_C", "YY_D"}
    assert db.counties_in_reach(home, Locality.MILES_100, 45.5, -97.5) == {"XX_A", "XX_B", "XX_C", "YY_D", "YY_E"}
    # neighbors stay in even when their centers are out of range
    assert "YY_D" in db.counties_in_reach(home, Locality.MILES_100, 45.5, -120)
    with pytest.raises(ValueError):
        db.counties_in_reach(home, Locality.MILES_100)


def test_native_plants_cross_state_lines(db):
    assert db.native_to({"XX_C", "YY_D"}) == {"P-1", "P-2"}
    assert db.native_to({"XX_A"}) == {"P-0", "P-1"}       # P-9 is not in the plant list
    assert db.native_to(set()) == frozenset()


def test_plants_without_range(db):
    assert [p.plant_id for p in db.plants_without_range()] == ["P-3"]


def test_100_mile_cutoff(db):
    home = db.counties["XX_C"]
    assert "XX_A" in db.counties_in_reach(home, Locality.MILES_100, 45.5, -97.45)       # 99.3 miles
    assert "XX_A" not in db.counties_in_reach(home, Locality.MILES_100, 45.5, -97.42)   # 100.7 miles
