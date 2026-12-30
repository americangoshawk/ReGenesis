"""Plants and the plant list file."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
NAME_DISPLAYS = ("Scientific", "Common", "Scientific/Common", "Common/Scientific")
SAMPLE_PLANTS = Path(__file__).resolve().parent.parent / "data" / "sample_plants.json"


@dataclass(frozen=True)
class Plant:
    plant_id: str
    scientific_name: str                      # the familiar one; see SPEC, Synonym Resolution
    common_names: tuple[str, ...]             # the first is shown by default
    accepted_name: str
    synonyms: tuple[str, ...] = ()            # older scientific names
    family: str = ""
    sun: frozenset[str] = frozenset()
    soil_moisture: frozenset[str] = frozenset()
    soil_type: frozenset[str] = frozenset()   # empty means unknown
    water_depths: frozenset[str] = frozenset()      # where it grows in water; empty for land plants
    height_min_ft: float | None = None
    height_max_ft: float | None = None
    spread_min_ft: float | None = None
    spread_max_ft: float | None = None
    bloom_months: tuple[int, ...] = ()        # 1 to 12, in order; empty means unknown
    bloom_color: str = ""                     # the main one, such as "Purple"; empty for most grasses
    bloom_form: tuple[str, str] = ("", "")    # its shape, such as ("composite", "ray"); ("none", "none") has no flowers

    # Only for the Plant Info window
    life_cycle: str = ""
    wildlife: tuple[str, ...] = ()
    zones: str = ""
    germination: str = ""
    seeds_per_oz: str = ""
    web_page: str = ""                        # where to read more about it
    source: str = ""                          # where the user found what they entered about it
    mine: bool = False                        # added by the user, or by someone whose project it came with
    other_ids: tuple[str, ...] = ()           # it may have these in projects saved with another database
    # How the user wants it named; see show_names
    shown_scientific: str = ""
    shown_common: str = ""
    display: str = "Scientific/Common"

    @property
    def flowering_months(self) -> tuple[int, ...]:
        """The bloom months, or none for ferns and others without flowers."""
        return () if self.bloom_form[0] == "none" else self.bloom_months

    @property
    def bloom_time(self) -> str:
        """Such as "April to May". Empty if it has no flowers or the time is not known."""
        months = [MONTHS[m - 1] for m in self.flowering_months]
        return " to ".join(dict.fromkeys((months[0], months[-1]))) if months else ""

    @property
    def scientific(self) -> str:
        """The scientific name to show."""
        return self.shown_scientific or self.scientific_name

    @property
    def common_name(self) -> str:
        """The common name to show."""
        return self.shown_common or (self.common_names[0] if self.common_names else self.scientific)

    @property
    def title(self) -> str:
        """The name to show where there is room for only one."""
        return self.scientific if self.display == "Scientific" else self.common_name

    @property
    def full_name(self) -> str:
        """For a line of text, such as "Wild Bergamot (Monarda fistulosa)"."""
        two = "/" in self.display and self.common_name != self.scientific
        return f"{self.common_name} ({self.scientific})" if two else self.title

    @property
    def name_lines(self) -> tuple[tuple[str, bool], ...]:
        """The names for a list, first line first, each with whether it is the scientific one."""
        names = {"Scientific": (self.scientific, True), "Common": (self.common_name, False)}
        return tuple(names[kind] for kind in self.display.split("/"))

    @property
    def all_names(self) -> tuple[str, ...]:
        """Every name except older scientific ones."""
        return tuple(dict.fromkeys(filter(None, (self.scientific, self.common_name, *self.common_names, self.scientific_name,
                                                 self.accepted_name))))


def plant_from(entry: dict) -> Plant:
    return Plant(
        plant_id=entry["plant_id"],
        scientific_name=entry["scientific_name"],
        common_names=tuple(entry.get("common_names") or ()),
        accepted_name=entry.get("accepted_name") or entry["scientific_name"],
        synonyms=tuple(entry.get("synonyms") or ()),
        family=entry.get("family") or "",
        sun=frozenset(entry.get("sun") or ()),
        soil_moisture=frozenset(entry.get("soil_moisture") or ()),
        soil_type=frozenset(entry.get("soil_type") or ()),
        water_depths=frozenset(entry.get("water_depths") or ()),
        height_min_ft=entry.get("height_min_ft"),
        height_max_ft=entry.get("height_max_ft"),
        spread_min_ft=entry.get("spread_min_ft"),
        spread_max_ft=entry.get("spread_max_ft"),
        bloom_months=_months(entry.get("bloom_start"), entry.get("bloom_end")),
        bloom_color=entry.get("bloom_color_main") or "",
        bloom_form=(entry.get("bloom_form_base") or "", entry.get("bloom_form_variant") or ""),
        life_cycle=entry.get("life_cycle") or "",
        wildlife=tuple(entry.get("wildlife_advantages") or ()),
        zones=entry.get("usda_zones") or "",
        germination=entry.get("germination_code") or "",
        seeds_per_oz=entry.get("seeds_per_oz") or "",
        web_page=web_page(entry),
        source=entry.get("source") or "",
        mine=bool(entry.get("mine")),
    )


def show_names(plants: Mapping[str, Plant], chosen: Mapping[str, Mapping[str, str]], official: bool,
               display: str) -> dict[str, Plant]:
    """The plants, named as the user wants. chosen has "common", "scientific" or both for some plant IDs."""
    def named(plant: Plant) -> Plant:
        names = next((chosen[p] for p in (plant.plant_id, *plant.other_ids) if p in chosen), {})
        return replace(plant, display=display, shown_common=names.get("common", ""),
                       shown_scientific=names.get("scientific") or (plant.accepted_name if official else ""))
    return {p: named(plant) for p, plant in plants.items()}


def _months(start: str | None, end: str | None) -> tuple[int, ...]:
    if start not in MONTHS or end not in MONTHS:
        return ()
    first, last = MONTHS.index(start), MONTHS.index(end)
    return tuple((first + i) % 12 + 1 for i in range((last - first) % 12 + 1))


def with_new_names(entry: Mapping) -> dict:
    """Older files have pm_ in front of the names of some fields."""
    return {**{k.removeprefix("pm_"): v for k, v in entry.items() if k.startswith("pm_")},
            **{k: v for k, v in entry.items() if not k.startswith("pm_")}}


def web_page(entry: Mapping) -> str:
    """The page about a plant. Databases can name it after the website, such as nursery_url."""
    return entry.get("web_page") or next((v for k, v in entry.items() if k.endswith("_url") and v), "")


def load_entries(path: Path = SAMPLE_PLANTS) -> dict[str, dict]:
    """What the file says about each plant, by ID. Raises ValueError if two entries share an ID."""
    entries: dict[str, dict] = {}
    for entry in json.loads(Path(path).read_text(encoding="utf-8")).values():
        if entry["plant_id"] in entries:
            raise ValueError(f"Two plants have the ID {entry['plant_id']}")
        entries[entry["plant_id"]] = with_new_names(entry)
    return entries


def load_plants(path: Path = SAMPLE_PLANTS) -> dict[str, Plant]:
    """Return plants by ID. Raises ValueError if two entries share an ID."""
    return {p: plant_from(entry) for p, entry in load_entries(path).items()}
