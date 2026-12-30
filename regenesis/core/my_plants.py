"""The user's own plants and corrections, which lie on top of whatever plant database is in use.

Added plants and changes use the same field names as plant_properties.json, plus native_states and source.
The user's value always wins, and a blank never hides the database's value.
"""

import json
import os
import re
import tempfile
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import cached_property
from pathlib import Path

from regenesis.core.filters import SOIL_MOISTURE, SOIL_TYPE, SUN, WATER_DEPTHS
from regenesis.core.plants import MONTHS, with_new_names

FORMAT = "ReGenesis my plants"
LARGEST = 20_000_000        # bytes; no real file comes near this
STATES = frozenset("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK "
                   "OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
NEEDED = ("sun", "soil_moisture", "height_min_ft", "height_max_ft")     # besides the name

BLOOM_COLORS = ("White", "Cream", "Yellow", "Orange", "Red", "Pink", "Purple", "Blue", "Green")
SHAPE_NAMES = {
    ("composite", "ray"): "Daisy", ("composite", "reflexed"): "Daisy, drooping petals", ("composite", "discoid"): "Daisy without petals",
    ("umbel", "tight"): "Flat cluster", ("umbel", "open"): "Flat cluster, open", ("umbel", "round"): "Round cluster",
    ("spike", "dense"): "Spike, dense", ("spike", "bilateral"): "Spike, lipped flowers", ("spike", "regular"): "Spike, open",
    ("panicle", "loose"): "Plume, loose", ("panicle", "flat"): "Plume, flat-topped",
    ("solitary", "rounded_3"): "Single, 3 round petals", ("solitary", "rounded_4"): "Single, 4 round petals",
    ("solitary", "rounded_5"): "Single, 5 round petals", ("solitary", "pointed_5"): "Single, 5 pointed petals",
    ("solitary", "pointed_6"): "Single, 6 pointed petals", ("solitary", "irregular"): "Single, uneven petals",
    ("solitary", "cup"): "Single, cup or bell", ("solitary", "tubular"): "Single, tube",
    ("pea", "standard"): "Pea", ("pea", "clustered"): "Pea, clustered", ("grass", "feathery"): "Grass, feathery",
    ("grass", "bristled"): "Grass, bristled", ("grass", "nodding"): "Grass, nodding", ("none", "none"): "Has no flowers"}


class MyPlantsError(Exception):
    """The file cannot be used. The message is written for the user."""


def _text(value) -> bool:
    return isinstance(value, str) and 0 < len(value.strip()) <= 500


def _texts(value) -> bool:
    return isinstance(value, list) and len(value) <= 100 and all(map(_text, value))


def _some_of(allowed: Iterable[str]):
    return lambda value: isinstance(value, list) and all(isinstance(v, str) and v in allowed for v in value)


def _feet(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= 400


FIELDS = {
    "scientific_name": _text, "accepted_name": _text, "common_names": _texts, "synonyms": _texts, "family": _text,
    "sun": _some_of(SUN), "soil_moisture": _some_of(SOIL_MOISTURE), "soil_type": _some_of(SOIL_TYPE),
    "water_depths": _some_of(WATER_DEPTHS), "height_min_ft": _feet, "height_max_ft": _feet, "spread_min_ft": _feet,
    "spread_max_ft": _feet, "bloom_start": lambda v: v in MONTHS, "bloom_end": lambda v: v in MONTHS, "bloom_color_main": _text,
    "bloom_form_base": _text, "bloom_form_variant": _text, "life_cycle": _text, "wildlife_advantages": _texts,
    "usda_zones": _text, "germination_code": _text, "seeds_per_oz": _text, "source": _text,
    "web_page": lambda v: _text(v) and v.startswith(("https://", "http://")),
    "native_states": lambda v: isinstance(v, list) and all(isinstance(s, str) and re.fullmatch("[A-Z]{2}", s) for s in v)}


def tidy(values: Mapping) -> dict:
    """Only the values that have a meaning. An empty list of water depths means "does not grow in water"."""
    values, good = with_new_names(values), {}
    for name, check in FIELDS.items():
        value = values.get(name)
        if name == "water_depths" and value == [] or value and check(value):
            good[name] = value
    for low, high in (("height_min_ft", "height_max_ft"), ("spread_min_ft", "spread_max_ft")):
        if low in good and high in good and good[low] > good[high]:
            del good[low], good[high]
    return good


def new_plant_id(scientific: str, common: str = "") -> str:
    """Two people who add the same species get the same ID."""
    name = scientific or common
    return "MY-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or uuid.uuid4().hex[:8])


@dataclass(frozen=True)
class MyPlants:
    owner: str = field(default_factory=lambda: uuid.uuid4().hex[:12])       # whose plants these are
    added: Mapping[str, dict] = field(default_factory=dict)         # ID -> all values
    changed: Mapping[str, dict] = field(default_factory=dict)       # ID -> scientific_name and the changed values

    def __bool__(self) -> bool:
        return bool(self.added or self.changed)

    @cached_property
    def key(self) -> str:
        """Two with the same key have the same plants."""
        return json.dumps([self.added, self.changed], sort_keys=True)

    @property
    def ids(self) -> frozenset[str]:
        return frozenset({*self.added, *self.changed})

    def values(self, plant_id: str) -> dict:
        """What the user entered for a plant."""
        return dict(self.added.get(plant_id) or
                    {k: v for k, v in self.changed.get(plant_id, {}).items() if k != "scientific_name"})

    # Each of these returns a new MyPlants

    def add(self, plant_id: str, values: Mapping) -> "MyPlants":
        values = tidy(values)
        if missing := [n for n in ("scientific_name", *NEEDED) if n not in values]:
            raise ValueError(f"A plant needs {', '.join(missing)}")
        return replace(self, added={**self.added, plant_id: values})

    def change(self, plant_id: str, scientific: str, values: Mapping) -> "MyPlants":
        """These are now all the changes to a plant of the database. Without any, it is as in the database again."""
        values = {k: v for k, v in tidy(values).items() if k != "scientific_name"}
        others = {p: v for p, v in self.changed.items() if p != plant_id}
        return replace(self, changed=others | ({plant_id: {"scientific_name": scientific, **values}} if values else {}))

    def without(self, plant_ids: Iterable[str]) -> "MyPlants":
        """Added plants are removed, and changed ones are as in the database again."""
        gone = set(plant_ids)
        return replace(self, added={p: v for p, v in self.added.items() if p not in gone},
                       changed={p: v for p, v in self.changed.items() if p not in gone})

    def only(self, plant_ids: Iterable[str]) -> "MyPlants":
        return self.without(self.ids - set(plant_ids))

    def joined(self, other: "MyPlants") -> "MyPlants":
        """With the plants of other as well. Where both have a plant, the one in other is used."""
        rest = self.without(other.ids)
        return replace(self, added={**rest.added, **other.added}, changed={**rest.changed, **other.changed})

    def data(self) -> dict:
        return {"owner": self.owner, "added": dict(self.added), "changed": dict(self.changed)}


def read_plants(data) -> MyPlants:
    """From a file. Parts that make no sense are left out. Raises ValueError if it is something else altogether."""
    if not isinstance(data, dict) or not isinstance(data.get("added", {}), dict) or not isinstance(data.get("changed", {}), dict):
        raise ValueError("not a list of plants")
    added, changed = {}, {}
    for plant_id, values in data.get("added", {}).items():
        good = tidy(values) if isinstance(values, dict) else {}
        if all(n in good for n in ("scientific_name", *NEEDED)):
            added[plant_id] = good
    for plant_id, values in data.get("changed", {}).items():
        good = tidy(values) if isinstance(values, dict) else {}
        if len(good) > 1 and "scientific_name" in good:
            changed[plant_id] = good
    owner = data.get("owner")
    return MyPlants(owner if isinstance(owner, str) and owner else "unknown", added, changed)


def read_file(path: Path) -> MyPlants:
    """From my_plants.json or a file made by Export. Raises MyPlantsError."""
    path = Path(path)
    try:
        if path.stat().st_size > LARGEST:
            raise MyPlantsError(f"'{path.name}' is too large to be a list of plants.")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data["format"] != FORMAT:
            raise ValueError
        return read_plants(data)
    except OSError as error:
        raise MyPlantsError(f"'{path.name}' could not be opened: {error.strerror}.") from error
    except (ValueError, KeyError, TypeError) as error:
        raise MyPlantsError(f"'{path.name}' is not a list of plants from ReGenesis.") from error


def write_file(path: Path, mine: MyPlants) -> None:
    """The file that was there before is kept if anything goes wrong. Raises OSError."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump({"format": FORMAT, **mine.data()}, file, indent=1, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def read_own(path: Path) -> tuple[MyPlants, str]:
    """The user's own file, and what to tell the user. A damaged file is kept under another name, never overwritten."""
    if not Path(path).exists():
        return MyPlants(), ""
    try:
        return read_file(path), ""
    except MyPlantsError as error:
        aside = Path(path).with_name(f"{Path(path).stem} damaged {datetime.now():%Y-%m-%d %H%M%S}.json")
        try:
            os.replace(path, aside)
        except OSError:
            return MyPlants(), f"{error} Your own plants are not shown."
        return MyPlants(), f"{error} Your own plants are not shown. The file is kept as '{aside.name}' in {aside.parent}."


# Joining them with a database

def merge(entries: Mapping[str, dict], layers: Iterable[MyPlants]) -> tuple[dict[str, dict], dict[str, str]]:
    """The database's entries by ID, with each layer on top of the one before.

    Also returns other IDs that mean the same plant: one the user added may be in the database under its own ID.
    """
    entries, same = dict(entries), {}
    by_name: dict[str, str] = {}
    for plant_id, entry in entries.items():
        for name in (entry.get("accepted_name"), entry["scientific_name"]):
            if name:
                by_name.setdefault(name.lower(), plant_id)
    for plant_id, entry in entries.items():         # a plant's own name counts before another's official name
        by_name[entry["scientific_name"].lower()] = plant_id

    def find(plant_id, values):
        if plant_id in entries:
            return plant_id
        return by_name.get(values["scientific_name"].lower())
    for layer in layers:
        for plant_id, values in layer.added.items():
            there = find(plant_id, values)
            if there and there != plant_id:
                same[plant_id] = there
            if there and not entries[there].get("mine"):
                # The database knows its names and probably its counties, which are more exact than states
                values = {("states_if_unknown" if k == "native_states" else k): v for k, v in values.items()
                          if k not in ("scientific_name", "accepted_name")}
            entries[there or plant_id] = {**entries.get(there, {"mine": True}), **values, "plant_id": there or plant_id}
            by_name.setdefault(layer.added[plant_id]["scientific_name"].lower(), there or plant_id)
        for plant_id, values in layer.changed.items():
            if there := find(plant_id, values):
                if there != plant_id:
                    same[plant_id] = there
                entries[there] = {**entries[there], **{k: v for k, v in values.items() if k != "scientific_name"}}
    return entries, same



def in_use(part: MyPlants, used: Iterable[str], same: Mapping[str, str]) -> MyPlants:
    """Only the plants in used, which has the database's IDs."""
    used = set(used)
    return part.only(p for p in part.ids if same.get(p, p) in used)


# What each field is called, and whether it can change which plants a design has or how many
WORDS = {"sun": ("sun", True), "soil_moisture": ("soil moisture", True), "soil_type": ("soil type", True),
         "water_depths": ("water depth", True), "height_min_ft": ("height", True), "height_max_ft": ("height", True),
         "spread_min_ft": ("spread", True), "spread_max_ft": ("spread", True), "native_states": ("native range", True),
         "bloom_start": ("bloom time", False), "bloom_end": ("bloom time", False), "bloom_color_main": ("bloom color", False),
         "bloom_form_base": ("flower shape", False), "bloom_form_variant": ("flower shape", False),
         "common_names": ("common names", False), "family": ("family", False), "life_cycle": ("life cycle", False),
         "wildlife_advantages": ("wildlife notes", False), "usda_zones": ("zones", False), "web_page": ("web page", False),
         "germination_code": ("germination code", False), "seeds_per_oz": ("seeds per ounce", False), "source": ("source", False)}


def words_for(names: Iterable[str]) -> list[str]:
    """What the fields are called, each once."""
    names = set(names)
    return list(dict.fromkeys(word for name, (word, _) in WORDS.items() if name in names))


def changes(before: MyPlants, now: MyPlants, mine: MyPlants, titles: Mapping[str, str]) -> list[tuple[bool, str]]:
    """What is different about the user's plants in a project: whether it can change the design, and a sentence.

    before and now have the plants the project used and uses; mine has all of the user's.
    """
    found = []
    for plant_id in sorted(before.ids | now.ids, key=lambda p: titles.get(p, p)):
        name = titles.get(plant_id) or before.values(plant_id).get("common_names", [""])[0] or before.values(plant_id).get("scientific_name", plant_id)
        if plant_id in before.added and plant_id not in mine.added:
            found.append((True, f"{name} is no longer in My Plants."))
        elif plant_id in mine.added and plant_id not in before.added:
            found.append((True, f"{name} was added to My Plants, and a macro in this project includes it."))
        else:
            old, new = before.values(plant_id), mine.values(plant_id)
            differ = {k for k in WORDS if old.get(k) != new.get(k)}
            if differ:
                words = words_for(differ)
                listed = " and ".join(filter(None, [", ".join(words[:-1]), words[-1]]))
                found.append((any(WORDS[k][1] for k in differ), f"You changed the {listed} of {name}."))
    return found


# Wild plants to choose from in Add Plant

@dataclass(frozen=True)
class WildPlant:
    scientific: str
    usda_name: str          # if it is another one
    common: str
    family: str
    symbol: str
    states: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"{self.common} ({self.scientific})" if self.common else self.scientific

    @property
    def web_page(self) -> str:
        return f"https://plants.usda.gov/plant-profile/{self.symbol}"


class WildPlants:
    """Species native to the United States, from USDA and Kew. See databases/build/build_wild_plants.py."""

    def __init__(self, path: Path | None = None):
        data = json.loads(Path(path or Path(__file__).resolve().parent.parent / "data" / "wild_plants.json").read_text(encoding="utf-8"))
        self.plants = [WildPlant(*p[:5], tuple(p[5].split())) for p in data["plants"]]
        self._shapes: dict[str, str] = data["shapes"]
        self._by_name = {name.lower(): p for p in reversed(self.plants) for name in (p.usda_name, p.scientific) if name}

    def find(self, scientific: str) -> WildPlant | None:
        return self._by_name.get(" ".join(scientific.lower().split()))

    def shape(self, scientific: str, family: str) -> tuple[str, str]:
        """The flower shape that is usual for the genus or family. Empty if it is not known."""
        found = self._shapes.get(scientific.split(" ")[0].capitalize()) or self._shapes.get(family.capitalize())
        return tuple(found.split()) if found else ("", "")
