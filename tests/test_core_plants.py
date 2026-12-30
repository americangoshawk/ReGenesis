import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from regenesis.core.plants import load_plants


def test_loads_sample_plants():
    plants = load_plants()
    assert len(plants) == 3
    assert plants["SAMPLE-2"].common_name == "Little Example"


def test_duplicate_ids_are_refused(tmp_path):
    entry = {"plant_id": "X-1", "scientific_name": "A b", "common_names": ["C"]}
    path = tmp_path / "plants.json"
    path.write_text(json.dumps({"a": entry, "b": entry}))
    with pytest.raises(ValueError, match="X-1"):
        load_plants(path)


def test_the_page_about_a_plant(tmp_path):
    entry = {"scientific_name": "A b", "common_names": ["C"]}
    path = tmp_path / "plants.json"
    path.write_text(json.dumps({"a": entry | {"plant_id": "X-1", "web_page": "https://one", "nursery_url": "https://two"},
                                "b": entry | {"plant_id": "X-2", "nursery_url": "https://two"}, "c": entry | {"plant_id": "X-3"}}))
    assert [p.web_page for p in load_plants(path).values()] == ["https://one", "https://two", ""]


def test_older_names_of_fields(tmp_path):
    path = tmp_path / "plants.json"
    path.write_text(json.dumps({"a": {"plant_id": "X-1", "scientific_name": "A b", "common_names": ["C"], "pm_usda_zones": "3-8",
                                      "pm_germination_code": "C", "pm_seeds_per_oz": "900"}}))
    plant = load_plants(path)["X-1"]
    assert (plant.zones, plant.germination, plant.seeds_per_oz) == ("3-8", "C", "900")


def test_the_app_is_not_tied_to_a_nursery():
    """Only the credits of a database name where its data comes from."""
    code = Path(__file__).resolve().parent.parent / "regenesis"
    for path in code.rglob("*"):
        if path.suffix in (".py", ".json"):
            assert not re.search("prairie.?moon", path.read_text(encoding="utf-8"), re.I), path


def test_core_never_loads_pyside():
    code = ("import sys, pkgutil, importlib, regenesis.core as c\n"
            "for m in pkgutil.walk_packages(c.__path__, 'regenesis.core.'): importlib.import_module(m.name)\n"
            "sys.exit(any(n.startswith('PySide6') for n in sys.modules))")
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
