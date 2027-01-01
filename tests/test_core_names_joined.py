"""Names written as one word or two, and a lone * for every plant."""
import pytest

from regenesis.core.macro import evaluate
from regenesis.core.names import NameIndex
from regenesis.core.plant_list import PlantRow
from regenesis.core.plants import plant_from


def plant(number, common, scientific):
    return plant_from({"plant_id": str(number), "common_names": [common], "scientific_name": scientific, "accepted_name": scientific})


PLANTS = [plant(1, "Blackeyed Susan", "Rudbeckia hirta"), plant(2, "Cardinalflower", "Lobelia cardinalis"),
          plant(3, "Flower-of-an-hour", "Hibiscus trionum"), plant(4, "Blue Flag", "Iris versicolor")]
NAMES = NameIndex(PLANTS)


@pytest.mark.parametrize(("typed", "found"), [
    ("black-eyed susan", "1"), ("black eyed susans", "1"), ("blackeyed susan", "1"), ("cardinal flower", "2"),
    ("blue flag", "4"), ("flower", "3"), ("black susan", "1"), ("blue eyed susan", "")])
def test_one_word_or_two(typed, found):
    assert NAMES.find(typed) == set(found)


def test_find_field():
    assert [p.plant_id for p in PLANTS if PlantRow(p, False).matches("Black-eyed")] == ["1"]
    assert [p.plant_id for p in PLANTS if PlantRow(p, False).matches("cardinal flower")] == ["2"]
    assert [p.plant_id for p in PLANTS if PlantRow(p, False).matches("-")] == ["3"]


@pytest.mark.parametrize("line", ["exclude *", "weight * 0.5x", "exclude all"])
def test_a_lone_star_is_every_plant(line):
    result = evaluate(line, NAMES, {})
    assert not result.diagnostics and result.commands[0].matches == {"1", "2", "3", "4"}
