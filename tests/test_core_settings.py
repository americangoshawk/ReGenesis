"""Settings, chosen names, and how plants are named."""
import pytest

from regenesis.core.plants import NAME_DISPLAYS, Plant, show_names
from regenesis.core.names import NameIndex
from regenesis.core.plant_list import PlantRow
from regenesis.core.settings import Settings, read_names, read_settings

GOLDENROD = Plant("g", "Oligoneuron rigidum", ("Stiff Goldenrod", "Rigid Goldenrod"), "Solidago rigida", ("Aster rigidus",))


def test_settings_survive_the_file():
    changed = Settings(font_size="Large", metric=True, grid=10, lat=44.02, lng=-92.47, shortcuts={"save": "Ctrl+T"},
                       outlines={"project": ("#112233", 1), "region": ("#445566", 2), "design": ("#778899", 5)})
    import json
    assert read_settings(json.loads(json.dumps(changed.data()))) == changed


def test_bad_values_are_replaced_one_by_one():
    data = {"font_size": "Huge", "grid": 10, "packing_attempts": 0, "autosave_minutes": "x", "lat": 95, "double_click": 1,
            "outlines": {"region": ["red", 2]}, "defaults": {"sun": "moon"}, "shortcuts": ["x"], "window": {}, "database": "d"}
    assert read_settings(data) == Settings(grid=10)
    assert read_settings({"defaults": {"sun": "shade"}}).defaults["spacing"] == .9
    with pytest.raises(ValueError):
        Settings(packing_attempts=51)


def test_bad_names_are_left_out():
    assert read_names({"a": {"common": "  My   plant "}, "b": {"common": " "}, "c": 3, "d": {"scientific": 5, "x": "y"}}) == {
        "a": {"common": "My plant"}}


@pytest.mark.parametrize("display,title,full,first", [
    ("Scientific", "Oligoneuron rigidum", "Oligoneuron rigidum", "Oligoneuron rigidum"),
    ("Common", "Stiff Goldenrod", "Stiff Goldenrod", "Stiff Goldenrod"),
    ("Scientific/Common", "Stiff Goldenrod", "Stiff Goldenrod (Oligoneuron rigidum)", "Oligoneuron rigidum"),
    ("Common/Scientific", "Stiff Goldenrod", "Stiff Goldenrod (Oligoneuron rigidum)", "Stiff Goldenrod")])
def test_how_names_are_shown(display, title, full, first):
    plant = show_names({"g": GOLDENROD}, {}, False, display)["g"]
    assert (plant.title, plant.full_name, plant.name_lines[0][0]) == (title, full, first)
    assert len(plant.name_lines) == (2 if "/" in display else 1) and display in NAME_DISPLAYS


def test_a_chosen_name_wins_over_the_general_setting():
    def shown(chosen, official):
        plant = show_names({"g": GOLDENROD}, {"g": chosen}, official, "Scientific/Common")["g"]
        return plant.scientific, plant.common_name
    assert shown({}, False) == ("Oligoneuron rigidum", "Stiff Goldenrod")
    assert shown({}, True) == ("Solidago rigida", "Stiff Goldenrod")
    assert shown({"scientific": "Aster rigidus"}, True) == ("Aster rigidus", "Stiff Goldenrod")
    assert shown({"common": "Grandma's gold"}, False) == ("Oligoneuron rigidum", "Grandma's gold")


def test_every_name_finds_the_plant():
    plants = show_names({"g": GOLDENROD}, {"g": {"common": "Grandma's gold"}}, False, "Common")
    index, row = NameIndex(plants.values()), PlantRow(plants["g"], True)
    for name in ("grandma's gold", "stiff goldenrod", "rigid goldenrod", "solidago rigida", "oligoneuron rigidum", "aster rigidus"):
        assert index.find(name) == {"g"} and row.matches(name), name
    assert not row.matches("aster") and not index.find("aster")         # an older name only in full
