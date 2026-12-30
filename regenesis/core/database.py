"""The plant database: Stages 1 and 2 of the plant selection pipeline."""

import copy
import json
from collections.abc import Iterable, Set
from dataclasses import replace
from datetime import datetime
from enum import Enum
from functools import cached_property
from pathlib import Path

from regenesis.core.counties import Boundaries, County, load_counties, miles_between
from regenesis.core.credits import Credit, named_by_plants, read_credits
from regenesis.core.my_plants import MyPlants, merge
from regenesis.core.plants import Plant, load_entries, plant_from

WIDE_MILES = 100


class Locality(Enum):
    SAME = "same county"
    ADJACENT = "adjacent county"
    MILES_100 = "100 mi./160 km"


class Database:
    """Plants, counties and native ranges read from one folder.

    Expects plant_properties.json, jurisdictions.json, county_boundaries.json and
    plant_locations/. Files are read when first needed.
    """

    def __init__(self, folder: Path, plants_file: Path | None = None):
        self.folder = Path(folder)
        self.plants_file = plants_file or self.folder / "plant_properties.json"
        self._natives: dict[str, dict[str, frozenset[str]]] = {}   # state -> county -> plant IDs
        self._states: dict[str, frozenset[str]] = {}    # plants the user gave a native range, in whole states
        self.same: dict[str, str] = {}                  # other IDs that mean a plant of this database
        self.mine = MyPlants()

    @cached_property
    def entries(self) -> dict[str, dict]:
        """Everything known about each plant, by ID."""
        return load_entries(self.plants_file)

    @cached_property
    def plants(self) -> dict[str, Plant]:
        return {p: plant_from(entry) for p, entry in self.entries.items()}

    def with_plants(self, mine: MyPlants, borrowed: Iterable[MyPlants] = ()) -> "Database":
        """This database with the user's own plants and changes on top. borrowed came with a project from someone else."""
        db = copy.copy(self)
        db.under, first = merge(self.entries, borrowed)         # what the user's own changes lie on
        db.entries, second = merge(db.under, [mine])
        db.same, db.mine = first | second, mine
        others: dict[str, list[str]] = {}
        for other, plant_id in db.same.items():
            others.setdefault(plant_id, []).append(other)
        db.plants = self.plants | {p: replace(plant_from(e), other_ids=tuple(others.get(p, ())))
                                   for p, e in db.entries.items() if e is not self.entries.get(p)}
        db._states = {}
        for plant_id, entry in db.entries.items():
            if entry is not self.entries.get(plant_id):
                states = entry.get("native_states")
                if not states and entry.get("states_if_unknown") and plant_id not in self._ranged:
                    states = entry["states_if_unknown"]
                if states:
                    db._states[plant_id] = frozenset(states)
        return db

    @cached_property
    def under(self) -> dict[str, dict]:
        """The entries without the user's own changes."""
        return self.entries

    @cached_property
    def counties(self) -> dict[str, County]:
        return load_counties(self.folder / "jurisdictions.json")

    @cached_property
    def _boundaries(self) -> Boundaries:
        path = self.folder / "county_boundaries.json"
        return Boundaries(json.loads(path.read_text(encoding="utf-8")))

    def _state_natives(self, state: str) -> dict[str, frozenset[str]]:
        if state not in self._natives:
            found: dict[str, set[str]] = {}
            path = self._state_file(state)
            if path.exists():
                for plant_id, entry in json.loads(path.read_text(encoding="utf-8")).items():
                    if plant_id in self.plants:
                        for county in entry["native_jurisdictions"]:
                            found.setdefault(county, set()).add(plant_id)
            self._natives[state] = {c: frozenset(ids) for c, ids in found.items()}
        return self._natives[state]

    def _state_file(self, state: str) -> Path:
        return self.folder / "plant_locations" / f"{state}_locations.json"

    def home_county(self, lat: float, lng: float) -> County | None:
        """The county containing the point. None outside the area the database covers."""
        key = self._boundaries.find(lat, lng)
        county = self.counties.get(key) if key else None
        return county if county and self._state_file(county.state).exists() else None

    def home_county_choices(self, home: County) -> list[County]:
        """The Home County list: the county itself, then its neighbors by name."""
        return [home] + sorted((self.counties[k] for k in home.adjacent), key=lambda c: (c.name, c.state))

    def counties_in_reach(self, home: County, locality: Locality,
                          lat: float | None = None, lng: float | None = None) -> frozenset[str]:
        """Keys of the counties whose native plants are candidates."""
        if locality is Locality.SAME:
            return frozenset({home.key})
        reach = {home.key, *home.adjacent}
        if locality is Locality.MILES_100:
            if lat is None or lng is None:
                raise ValueError("The 100-mile setting needs the project's location")
            reach |= {c.key for c in self.counties.values()
                      if miles_between(lat, lng, c.lat, c.lng) <= WIDE_MILES}
        return frozenset(reach)

    def native_to(self, county_keys: Iterable[str]) -> frozenset[str]:
        """IDs of plants native to at least one of the counties."""
        county_keys = list(county_keys)
        found = frozenset().union(*(
            self._state_natives(self.counties[key].state).get(key, frozenset()) for key in county_keys))
        if not self._states:
            return found
        states = {self.counties[key].state for key in county_keys}
        return (found - self._states.keys()) | {p for p, native in self._states.items() if native & states}

    @property
    def given_range(self) -> Set[str]:
        """Plants whose native range is what the user entered."""
        return self._states.keys()

    def native_by_state(self, state: str) -> Set[str]:
        """Plants that are native to the whole state, because the user said so."""
        return {p for p, native in self._states.items() if state in native}

    def plants_without_range(self) -> list[Plant]:
        """Plants with no county data, which only an introduce line lets into a design. Listed in database Details."""
        ranged = self._ranged | self._states.keys()
        return sorted((p for p in self.plants.values() if p.plant_id not in ranged),
                      key=lambda p: p.scientific_name)

    @cached_property
    def _ranged(self) -> frozenset[str]:
        """Plants with county data."""
        ranged: set[str] = set()
        for path in (self.folder / "plant_locations").glob("*_locations.json"):
            ranged |= json.loads(path.read_text(encoding="utf-8")).keys()
        return frozenset(ranged)

    @cached_property
    def credits(self) -> tuple[Credit, ...]:
        """Where its data comes from."""
        return read_credits(self.folder) or named_by_plants(self.entries.values())

    def details(self) -> list[tuple[str, str]]:
        """What the database Details window tells, as labels and texts."""
        states = sorted(p.name.split("_")[0] for p in (self.folder / "plant_locations").glob("*_locations.json"))
        plants = self.plants.values()
        own = [f"{len(part):,} {what}" for part, what in ((self.mine.added, "added"), (self.mine.changed, "changed")) if part]
        return [("Folder", str(self.folder)),
                ("Plants", f"{len(plants):,}"),
                *([("My Plants", f"{', '.join(own)} (kept in your own ReGenesis folder)")] if own else []),
                ("Families", f"{len({p.family for p in plants if p.family}):,}"),
                ("With a known range", f"{len(plants) - len(self.plants_without_range()):,}"),
                ("States covered", f"{len(states)}: {', '.join(states)}" if states else "None"),
                ("Counties", f"{sum(c.state in states for c in self.counties.values()):,}"),
                ("Last changed", f"{datetime.fromtimestamp(self.plants_file.stat().st_mtime):%B} "
                                 f"{datetime.fromtimestamp(self.plants_file.stat().st_mtime):%d, %Y}".replace(" 0", " "))]
