"""Plants from a spreadsheet."""
import csv
import io
import json

import pytest
from conftest import small_database

from regenesis.core.database import Database
from regenesis.core.my_plants import BLOOM_COLORS, MyPlants, WildPlants
from regenesis.core.plant_sheet import COLUMNS, SheetError, accept, read_sheet, template

WILD = WildPlants()
HEAD = "Scientific name,Common names,Sun,Soil moisture,Height from (ft),Height to (ft)"
GOOD = "Hypoxis hirsuta,,full sun,Medium,,1"


@pytest.fixture
def db(tmp_path):
    return Database(small_database(tmp_path / "plants"))


@pytest.fixture
def read(tmp_path, db):
    def run(*lines, mine=None, data=None, db=db):
        path = tmp_path / "sheet.csv"
        path.write_bytes(data if data is not None else "\r\n".join(lines).encode())
        return read_sheet(path, db, mine or MyPlants(), WILD)
    return run


def one(sheet):
    (row,) = sheet.rows
    return row


def test_the_example_of_the_template_works(read):
    for metric in (False, True):
        with pytest.raises(SheetError, match="no plants yet"):
            read(data=template(metric))
        table = list(csv.reader(io.StringIO(template(metric).decode("utf-8-sig"))))
        table[2][0] = table[2][0].removeprefix("# Example: ")
        text = io.StringIO()
        csv.writer(text).writerows([table[0], table[1], table[2]])
        sheet = read(data=text.getvalue().encode())
        row = one(sheet)
        assert (row.kind, row.number, row.notes, sheet.notes) == ("new", 3, (), ())
        assert row.values["height_max_ft"] == pytest.approx(1, abs=.03) and row.values["sun"] == ["full sun", "part shade"]
        assert row.values["common_names"] == ["Common Goldstar", "Yellow Star-grass"] and row.values["family"] == "Hypoxidaceae"
        assert "MN" in row.values["native_states"] and row.values["web_page"].endswith("HYHI2")
        assert (row.values["bloom_form_base"], row.values["bloom_form_variant"]) == ("solitary", "pointed_6")
        assert row.values["bloom_end"] == "June" and row.values["usda_zones"] == "3 to 8"
    assert len({name for name, *_ in COLUMNS}) == len(COLUMNS)


def test_a_known_name_fills_the_rest(read, db):
    row = one(read(HEAD, "asclepias syriaca,,Full Sun; PART SHADE,medium wet / Dry,3,4"))
    assert row.kind == "new" and row.plant_id == "MY-asclepias-syriaca" and row.name == "Common Milkweed (Asclepias syriaca)"
    assert row.values["bloom_form_base"] == "umbel" and row.values["soil_moisture"] == ["Medium-Wet", "Dry"]
    mine = accept(MyPlants(), [row])
    assert db.with_plants(mine).plants["MY-asclepias-syriaca"].height_max_ft == 4 and "water_depths" not in row.values


def test_what_is_entered_counts_more_than_what_is_known(read):
    row = one(read(HEAD + ",Native states,Family", GOOD + ",\"mn, WI\",Mine"))
    assert row.values["native_states"] == ["MN", "WI"] and row.values["family"] == "Mine"


@pytest.mark.parametrize("column, cell, words", [
    ("Sun", "moonlight", "'moonlight' is not known"), ("Native states", "Minnesota", "two-letter"), ("Blooms from", "Smarch", "not a month"),
    ("Blooms to", "Ma", "not a month"), ("Bloom color", "teal", "Use one of"), ("Flower shape", "blob", "Add Plant"),
    ("Web page", "example.org", "https://"), ("Hardiness zones", "8-Mar", "date"), ("Hardiness zones", "Mar-08", "date"),
    ("Spread to (ft)", "wide", "not a number"), ("Spread to (ft)", "0", "above 0"), ("Spread to (ft)", "nan", "above 0"),
    ("Spread to (ft)", "500", "400"), ("Family", "x" * 600, "too long"), ("Grows in water", "Ocean", "Shoreline"), ("Common names", ";", "no text")])
def test_wrong_cells_are_told(read, column, cell, words):
    cells = dict(zip(HEAD.split(","), GOOD.split(","), strict=True)) | {column: cell}
    row = one(read(",".join(cells), ",".join(cells.values())))
    assert row.kind == "need" and not row.usable and len(row.notes) == 1 and words in row.notes[0], row.notes


def test_what_is_needed_is_told_once(read):
    sheet = read(HEAD, "Hypoxis hirsuta", ",,full sun,Medium,,1", "Asclepias syriaca,,full sun,Medium,4,2", "Asclepias incarnata,,,Medium,x,")
    first, second, third, fourth = sheet.rows
    assert first.notes == ("Sun: this is needed.", "Soil moisture: this is needed.", "Height: this is needed.")
    assert second.notes == ("Enter a scientific name, a common name, or both.",)
    assert third.notes == ("Height: the second number must be the larger one.",)
    assert fourth.notes == ("Height from: 'x' is not a number.", "Sun: this is needed.")


def test_plants_the_database_has(read, db, tmp_path):
    sheet = read(HEAD, "exampla UNA,,full sun,Medium,,1", GOOD, "Hypoxis  hirsuta,,shade,Dry,,1")
    assert [r.kind for r in sheet.rows] == ["have", "new", "need"] and "row 3" in sheet.rows[2].notes[0]
    path = db.folder / "plant_properties.json"
    data = json.loads(path.read_text())
    entries = data["plants"] if isinstance(data, dict) and "plants" in data else data
    entry = next(e for e in (entries.values() if isinstance(entries, dict) else entries) if e["scientific_name"] == "Exampla una")
    entry["synonyms"] = ["Olda una"]
    path.write_text(json.dumps(data))
    sheet = read(HEAD, "Olda una,,full sun,Medium,,1", ",una,full sun,Medium,,1", db=Database(db.folder))
    assert [r.kind for r in sheet.rows] == ["maybe", "maybe"] and all("una" in r.notes[0] for r in sheet.rows)


def test_a_plant_added_before(read, db):
    mine = accept(MyPlants("me"), read(HEAD, GOOD).rows)
    mine = mine.add("MY-hypoxis-hirsuta", {**mine.added["MY-hypoxis-hirsuta"], "native_states": ["MN"], "family": "Mine"})
    own = db.with_plants(mine)
    assert one(read(HEAD, GOOD, mine=mine, db=own)).kind == "same"
    row = one(read(HEAD, "Hypoxis hirsuta,,,,,2", mine=mine, db=own))          # the rest may be empty now
    assert row.kind == "update" and row.notes == ("Changes your height.",)
    values = accept(mine, [row]).added
    assert set(values) == {"MY-hypoxis-hirsuta"}
    assert values["MY-hypoxis-hirsuta"] == {**mine.added["MY-hypoxis-hirsuta"], "height_min_ft": 2, "height_max_ft": 2}


def test_a_plant_that_only_a_friends_project_has(read, db):
    friend = accept(MyPlants("friend"), read(HEAD, GOOD).rows)
    row = one(read(HEAD, GOOD, db=db.with_plants(MyPlants("me"), [friend])))
    assert row.kind == "new" and row.plant_id == "MY-hypoxis-hirsuta"


def test_names_that_are_not_known(read):
    sheet = read(HEAD, "Asclepias syriacca,,full sun,Medium,,1", "Xyz abc,,full sun,Medium,,1", ",Oma's Peony,full sun,Medium,,1",
                 "Oma's peony,,full sun,Medium,,2", "é1,,full sun,Medium,,1", "É-1,,full sun,Medium,,1")
    assert [r.kind for r in sheet.rows[:3]] == ["check", "new", "new"]
    assert "Did you mean Asclepias syriaca?" in sheet.rows[0].notes[0] and "check the spelling" in sheet.rows[1].notes[0]
    assert sheet.rows[2].notes == ("No native states, so a design needs an introduce line to use it.",)
    assert sheet.rows[3].kind == "need"
    assert len({r.plant_id for r in sheet.rows if r.usable}) == 5         # never the same ID twice


def test_files_from_other_programs(read):
    european = one(read((HEAD + ";Spread to (cm)").replace(",", ";"), 'Hypoxis hirsuta;;"full sun;shade";Medium;;0,5;30'))
    assert european.values["height_max_ft"] == .5 and european.values["spread_max_ft"] == .98 and european.values["sun"] == ["full sun", "shade"]
    tabs = f"{HEAD}\r\n{GOOD}".replace(",", "\t")
    assert one(read(data=tabs.encode("utf-16"))).kind == "new"
    old = read(data=f"{HEAD}\r{GOOD.replace(',,', ',Goldstär,', 1)}".encode("cp1252"))
    assert one(old).values["common_names"] == ["Goldstär"] and "UTF-8" in old.notes[0]
    sheet = read("", "# note", HEAD.replace(" (ft)", "") + ",Price", "", GOOD + ",3")
    assert one(sheet).number == 5 and any("'Price'" in n for n in sheet.notes) and sum("taken as feet" in n for n in sheet.notes) == 2


@pytest.mark.parametrize("data, words", [(b"", "empty"), (b"PK\x03\x04abc", "not a CSV"), (b"a,b\n1,2", "no column"), (b"\x00\x01\x02", "could not be read|no column"),
                                         (HEAD.encode(), "no plants yet"), (f"{HEAD},Sun\n{GOOD}".encode(), "two columns"),
                                         (b"Scientific name,Height to (miles)\nA b,1", "unknown unit"),
                                         (f"{HEAD}\n".encode() + b"A b\n" * 5001, "no more than")])
def test_files_that_cannot_be_used(read, data, words):
    with pytest.raises(SheetError, match=words):
        read(data=data)


def test_missing_file(tmp_path, db):
    with pytest.raises(SheetError, match="could not be opened"):
        read_sheet(tmp_path / "none.csv", db, MyPlants(), WILD)


def test_the_colors_are_those_of_the_app():
    from regenesis.ui.style import SHADES
    assert tuple(SHADES) == BLOOM_COLORS
