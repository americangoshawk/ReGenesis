"""Data credits. Nothing from outside ships without one."""
import json
from pathlib import Path

import pytest
from conftest import small_database

from regenesis.core.credits import IN_THE_APP, KEW, USDA, Credit, app_credits, joined, read_credits
from regenesis.core.database import Database
from regenesis.core.exchange import export_database
from regenesis.core.my_plants import MyPlants

DATA = Path(__file__).resolve().parent.parent / "regenesis" / "data"
GOLD = {"scientific_name": "Hypoxis hirsuta", "sun": ["full sun"], "soil_moisture": ["Medium"], "height_min_ft": 1, "height_max_ft": 1}


@pytest.fixture
def db(tmp_path):
    return Database(small_database(tmp_path / "plants"))


def say(db, *sources):
    (db.folder / "sources.json").write_text(json.dumps({"sources": sources}))


def test_every_data_file_in_the_app_has_a_credit():
    """If this fails, a data file was added. Say in IN_THE_APP where it comes from, or None if it is our own work."""
    assert {p.name for p in DATA.glob("*") if p.suffix not in (".png", ".jpg", ".pdf")} == set(IN_THE_APP)
    for file, credits in IN_THE_APP.items():
        named = json.loads((DATA / file).read_text(encoding="utf-8")).get("sources", {})
        assert len(named) == len(credits or ())
    for credit in app_credits():
        assert credit.gives and credit.terms and credit.citation and credit.link.startswith("https://")
    assert "CC BY 4.0" in KEW.terms and "https://creativecommons.org/licenses/by/4.0/" in KEW.terms


def test_a_database_says_where_it_comes_from(db):
    say(db, {"name": "A", "gives": "names", "link": "https://a.example"}, {"gives": "no name"}, {"name": "A", "gives": "sizes"})
    assert db.credits == (Credit("A", "names; sizes", link="https://a.example"),)


def test_without_its_own_file_the_plants_tell(db):
    path = db.plants_file
    data = json.loads(path.read_text())
    for entry, sources in zip(data.values(), ({"USDA_PLANTS": "2026-06"}, {"green_nursery": "2025-01"}, {"green_nursery": "2025-03"}), strict=True):
        entry["data_sources"] = sources
    path.write_text(json.dumps(data))
    usda, nursery = Database(db.folder).credits
    assert usda.name == USDA.name and usda.terms and nursery.name == "Green Nursery" and "2025-03" in nursery.gives


def test_damaged_files(db):
    for text in ("{", "[]", '{"sources": 3}', '{"sources": [3]}', '{"sources": {"a": 1}}'):
        (db.folder / "sources.json").write_text(text)
        assert read_credits(db.folder) == ()


def test_an_exported_database_keeps_the_credits(db, tmp_path):
    say(db, {"name": "A", "terms": "CC BY"})
    own = db.with_plants(MyPlants().add("MY-gold", GOLD))
    export_database(own, frozenset({"una"}), tmp_path / "one")
    assert read_credits(tmp_path / "one") == (Credit("A", terms="CC BY"),)
    export_database(own, frozenset({"una", "MY-gold"}), tmp_path / "two")
    assert read_credits(tmp_path / "two") == (Credit("A", terms="CC BY"), USDA, KEW)


def test_each_source_is_named_once():
    assert joined([Credit("A", "x"), Credit("B"), Credit("A", "x"), Credit("A", "y")]) == (Credit("A", "x; y"), Credit("B"))
