"""The user's own plants and changes, on top of a database."""
import json

import pytest
from conftest import small_database

from regenesis.core.database import Database
from regenesis.core.databases import Databases, plants_file
from regenesis.core.document import Document
from regenesis.core.exchange import export_database
from regenesis.core.my_plants import (MyPlants, MyPlantsError, WildPlants, changes, merge, new_plant_id, read_file, read_own, read_plants,
                                      tidy, write_file)
from regenesis.core.project import Project
from regenesis.core.project_file import read_project
from regenesis.core.settings import Settings
from regenesis.core.storage import Storage

GOLD = {"scientific_name": "Hypoxis hirsuta", "common_names": ["Goldstar"], "sun": ["full sun"], "soil_moisture": ["Medium"],
        "height_min_ft": 1, "height_max_ft": 1, "native_states": ["XX"]}


@pytest.fixture
def db(tmp_path):
    return Database(small_database(tmp_path / "plants"))


def test_added_and_changed(db):
    mine = MyPlants().add("MY-gold", GOLD).change("una", "Exampla una", {"spread_min_ft": 3, "spread_max_ft": 3})
    own = db.with_plants(mine)
    assert len(own.plants) == 4 and own.plants["MY-gold"].mine and own.plants["una"].spread_max_ft == 3
    assert own.plants["una"].height_max_ft == 2 and own.plants["duo"] is db.plants["duo"]
    assert own.native_to(["XX_A"]) == {"una", "duo", "tria", "MY-gold"}
    assert len(db.plants) == 3 and db.plants["una"].spread_max_ft == 1 and "MY-gold" not in db.native_to(["XX_A"])
    assert dict(own.details())["Plants"] == "4" and "1 added, 1 changed" in dict(own.details())["My Plants"]


def test_blanks_never_hide_the_database(db):
    mine = MyPlants().change("una", "Exampla una", {"sun": [], "family": "", "height_min_ft": None, "bloom_color_main": "Orange"})
    assert mine.values("una") == {"bloom_color_main": "Orange"}
    plant = db.with_plants(mine).plants["una"]
    assert plant.sun == {"full sun"} and plant.bloom_color == "Orange" and plant.height_min_ft == 1
    assert not MyPlants().change("una", "Exampla una", {"sun": []}).changed
    # "Does not grow in water" is a value of its own
    assert not db.with_plants(MyPlants().change("una", "Exampla una", {"water_depths": []})).plants["una"].water_depths


def test_range(db):
    no_range = MyPlants().add("MY-gold", {k: v for k, v in GOLD.items() if k != "native_states"})
    own = db.with_plants(no_range)
    assert "MY-gold" not in own.native_to(["XX_A"]) and [p.plant_id for p in own.plants_without_range()] == ["MY-gold"]
    elsewhere = db.with_plants(MyPlants().change("una", "Exampla una", {"native_states": ["YY"]}))
    assert elsewhere.native_to(["XX_A"]) == {"duo", "tria"}


def test_database_gets_a_plant_the_user_added(db):
    """A project may still have the user's own ID for it. The user's values stay on top."""
    mine = MyPlants().add("MY-una", {**GOLD, "scientific_name": "exampla UNA", "native_states": ["YY"], "bloom_color_main": "Blue"})
    own = db.with_plants(mine)
    assert len(own.plants) == 3 and own.same == {"MY-una": "una"}
    una = own.plants["una"]
    assert una.bloom_color == "Blue" and una.scientific_name == "Exampla una" and una.other_ids == ("MY-una",) and not una.mine
    assert una.spread_max_ft == 1 and "una" in own.native_to(["XX_A"])       # its counties are better than states


def test_database_has_the_plant_but_not_its_range(db):
    path = db.folder / "plant_locations" / "XX_locations.json"
    ranges = json.loads(path.read_text())
    del ranges["una"]
    path.write_text(json.dumps(ranges))
    mine = MyPlants().add("MY-una", {**GOLD, "scientific_name": "Exampla una"})
    assert "una" in db.with_plants(mine).native_to(["XX_A"]) and "una" not in db.native_to(["XX_A"])


def test_a_project_keeps_a_plant_that_the_database_got_later(db, tmp_path):
    """It was turned on under the user's own ID."""
    me = databases(tmp_path, "me", MyPlants("me").add("MY-una", {**GOLD, "scientific_name": "Exampla una"}))
    project = project_with(db, "MY-una").project
    planner, design = me.planner(project), project.designs()[0]
    assert planner.selection(project, design).chosen == {"una"} and set(planner.plan(project, design).quantities) == {"una"}
    assert set(me.own_plants_in(project)[0].added) == {"MY-una"}


def test_changes_follow_a_plant_to_another_database(db):
    mine = MyPlants().change("RG-1", "Exampla duo", {"bloom_color_main": "Red"})
    assert db.with_plants(mine).plants["duo"].bloom_color == "Red"
    assert db.with_plants(MyPlants().change("RG-1", "Unknown plant", {"bloom_color_main": "Red"})).plants == db.plants


def test_only_good_values_are_kept():
    bad = {**GOLD, "sun": ["full sun", "moonlight"], "height_max_ft": True, "web_page": "javascript:alert(1)", "family": 5,
           "native_states": ["Minnesota"], "bloom_start": "Smarch", "unknown": 1, "wildlife_advantages": ["Bees", 3]}
    assert set(tidy(bad)) == {"scientific_name", "common_names", "soil_moisture", "height_min_ft"}
    assert "height_min_ft" not in tidy({"height_min_ft": 5, "height_max_ft": 2})
    with pytest.raises(ValueError, match="sun"):
        MyPlants().add("MY-x", {k: v for k, v in GOLD.items() if k != "sun"})
    read = read_plants({"added": {"a": GOLD, "b": bad, "c": 7}, "changed": {"una": {"scientific_name": "E", "sun": ["shade"]}, "x": {"sun": []}}})
    assert set(read.added) == {"a"} and set(read.changed) == {"una"}
    for wrong in ([], {"added": []}, None):
        with pytest.raises(ValueError):
            read_plants(wrong)


def test_plants_saved_with_older_names_of_fields():
    read = read_plants({"added": {"a": {**GOLD, "pm_usda_zones": "3 to 8"}}, "changed": {"una": {"scientific_name": "E", "pm_seeds_per_oz": "9"}}})
    assert read.added["a"]["usda_zones"] == "3 to 8" and read.values("una") == {"seeds_per_oz": "9"}


def test_a_plant_list_in_a_folder_of_its_own(db, tmp_path):
    (db.folder / "nursery").mkdir()
    db.plants_file.rename(db.folder / "nursery" / "plant_properties.json")
    other = small_database(db.folder / "another")         # a whole database, so not this one's list
    assert plants_file(db.folder) == db.folder / "nursery" / "plant_properties.json"
    assert plants_file(other) == other / "plant_properties.json" and plants_file(tmp_path) is None


def test_ids():
    assert new_plant_id("Hypoxis hirsuta") == "MY-hypoxis-hirsuta" == new_plant_id(" Hypoxis  hirsuta ")
    assert new_plant_id("", "Oma's Peony") == "MY-oma-s-peony" and new_plant_id("牡丹").startswith("MY-") and len(new_plant_id("牡丹")) > 5


def test_files(tmp_path):
    path, mine = tmp_path / "home" / "my_plants.json", MyPlants("me").add("MY-gold", GOLD)
    write_file(path, mine)
    assert read_file(path) == mine and read_own(path) == (mine, "") and [p.name for p in path.parent.iterdir()] == ["my_plants.json"]
    for text in ("{", "[]", '{"format": "something else"}', '{"format": "ReGenesis my plants", "added": 3}'):
        path.write_text(text)
        with pytest.raises(MyPlantsError):
            read_file(path)
    path.write_text('{"half a file')
    read, problem = read_own(path)
    assert not read and "damaged" in problem and not path.exists()
    (kept,) = path.parent.iterdir()             # never thrown away or overwritten
    assert kept.read_text() == '{"half a file'
    assert not read_own(path)[0] and read_own(path)[1] == ""


def test_exported_database_has_everything(db, tmp_path):
    mine = MyPlants().add("MY-gold", GOLD).change("una", "Exampla una", {"spread_max_ft": 4, "spread_min_ft": 4}).change(
        "duo", "Exampla duo", {"native_states": ["YY"]})
    own = db.with_plants(mine)
    export_database(own, frozenset(own.plants), tmp_path / "all")
    new = Database(tmp_path / "all")
    assert set(new.plants) == set(own.plants) and new.plants["una"].spread_max_ft == 4 and not new.plants["MY-gold"].mine
    for county in ("XX_A", "XX_C"):
        assert new.native_to([county]) == own.native_to([county]) == {"una", "tria", "MY-gold"}
    text = (tmp_path / "all" / "plant_properties.json").read_text()
    assert "native_states" not in text and '"mine"' not in text
    export_database(own, frozenset({"una"}), tmp_path / "one")
    assert set(Database(tmp_path / "one").plants) == {"una"}
    # The same person's own plants fit on top of it again
    assert len(new.with_plants(mine).plants) == 4


def databases(tmp_path, name, mine):
    storage = Storage(tmp_path / name)
    storage.write("settings", {"database": str(tmp_path / "plants")})
    made = Databases(storage)
    made.configure(Settings(), {}, mine)
    return made


def project_with(db, *plants):
    doc = Document(Project())
    doc.set_location(45.5, -99.5, db)
    bed = doc.add_design(doc.project.id)
    doc.turn_plants(bed, plants, True)
    return doc


def test_a_project_brings_its_own_plants(db, tmp_path):
    mine = MyPlants("me").add("MY-gold", GOLD).add("MY-other", {**GOLD, "scientific_name": "Other thing"}).change(
        "una", "Exampla una", {"spread_min_ft": 3, "spread_max_ft": 3})
    me, friend = databases(tmp_path, "me", mine), databases(tmp_path, "friend", MyPlants("friend"))
    doc, path = project_with(db, "MY-gold", "una"), tmp_path / "garden.rgp"
    doc.save(path, me.own_plants_in(doc.project))
    project, _ = read_project(path)
    (part,) = project.borrowed
    assert part.owner == "me" and set(part.added) == {"MY-gold"} and set(part.changed) == {"una"}       # not the unused one
    theirs = friend.planner(project)
    design = project.designs()[0]
    assert theirs.selection(project, design).chosen == {"MY-gold", "una"} and theirs.db.plants["una"].spread_max_ft == 3
    assert "MY-gold" not in friend.planner(Project()).db.plants                  # only in that project

    # The friend changes a plant, saves the project and sends it back
    friend.configure(Settings(), {}, MyPlants("friend").change("una", "Exampla una", {"bloom_color_main": "Red"}))
    back = Document.open(path)
    back.save(path, friend.own_plants_in(back.project))
    assert {p.owner for p in read_project(path)[0].borrowed} == {"me", "friend"}
    again, _ = read_project(path)
    una = friend.planner(again).db.plants["una"]
    assert una.bloom_color == "Red" and una.spread_max_ft == 3 and "MY-gold" in friend.planner(again).db.plants
    # On my computer my newest values count, not the copy in the file
    me.configure(Settings(), {}, mine.change("una", "Exampla una", {"spread_min_ft": 5, "spread_max_ft": 5}))
    assert me.planner(again).db.plants["una"].spread_max_ft == 5
    me.configure(Settings(), {}, mine.without(["una"]))
    assert me.planner(again).db.plants["una"].spread_max_ft == 1


def test_news(db, tmp_path):
    mine = MyPlants("me").add("MY-gold", GOLD)
    me = databases(tmp_path, "me", mine)
    doc, path = project_with(db, "MY-gold", "una", "duo"), tmp_path / "garden.rgp"
    doc.save(path, me.own_plants_in(doc.project))
    project, _ = read_project(path)
    assert me.news(project) == [] == me.news(Project())
    changed = mine.change("una", "Exampla una", {"spread_min_ft": 3, "spread_max_ft": 3, "bloom_color_main": "Red"}).change(
        "duo", "Exampla duo", {"bloom_color_main": "Red"}).change("tria", "Exampla tria", {"bloom_color_main": "Red"})
    me.configure(Settings(), {}, changed)
    assert me.news(project) == [(False, "You changed the bloom color of duo."), (True, "You changed the spread and bloom color of una.")]
    me.configure(Settings(), {}, mine.without(["MY-gold"]))
    assert me.news(project) == [(True, "Goldstar is no longer in My Plants.")]


def test_older_projects_have_no_own_plants(db, tmp_path):
    doc, path = project_with(db, "una"), tmp_path / "old.rgp"
    doc.save(path)
    data = json.loads(path.read_text())
    del data["my_plants"]
    path.write_text(json.dumps(data))
    assert read_project(path)[0].borrowed == ()


def test_later_layers_win():
    entries = {"a": {"plant_id": "a", "scientific_name": "A a", "sun": ["shade"]}}
    one, two = (MyPlants().change("a", "A a", {"sun": [s]}) for s in ("full sun", "part shade"))
    assert merge(entries, [one, two])[0]["a"]["sun"] == ["part shade"] and entries["a"]["sun"] == ["shade"]
    assert changes(one, one, one, {}) == []


def test_wild_plants():
    wild = WildPlants()
    milkweed = wild.find("asclepias  Syriaca")
    assert milkweed.common == "Common Milkweed" and milkweed.family == "Apocynaceae" and "MN" in milkweed.states and "CA" not in milkweed.states
    assert len(wild.plants) > 15_000 and wild.find("Paeonia lactiflora") is None
    assert wild.shape("Asclepias syriaca", "Apocynaceae") == ("umbel", "round") and wild.shape("X y", "Unknown") == ("", "")
