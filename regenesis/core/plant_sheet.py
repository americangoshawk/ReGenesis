"""Many plants at once from a spreadsheet saved as CSV: the blank one to fill in, and reading it back.

Nothing here changes the user's plants. read_sheet says what each row would do, and accept makes the new MyPlants.
"""

import csv
import io
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path

from regenesis.core.database import Database
from regenesis.core.filters import SOIL_MOISTURE, SOIL_TYPE, SUN, WATER_DEPTHS
from regenesis.core.my_plants import (BLOOM_COLORS, FIELDS, LARGEST, NEEDED, SHAPE_NAMES, STATES, MyPlants, WildPlants, new_plant_id,
                                      tidy, words_for)
from regenesis.core.plants import MONTHS
from regenesis.core.project import FEET_PER_METER

MOST_ROWS = 5000
# Field, heading, what to enter, example
COLUMNS = (
    ("scientific_name", "Scientific name", "Fills in the family, native states and web page if ReGenesis knows it", "Hypoxis hirsuta"),
    ("common_names", "Common names", "Separate names with ; (the first is the one shown)", "Common Goldstar; Yellow Star-grass"),
    ("sun", "Sun", f"Needed. One or more of: {'; '.join(SUN)}", "full sun; part shade"),
    ("soil_moisture", "Soil moisture", f"Needed. One or more of: {'; '.join(SOIL_MOISTURE)}", "Medium; Medium-Dry"),
    ("height_min_ft", "Height from", "Needed: one height or both", "0.5"),
    ("height_max_ft", "Height to", "", "1"),
    ("spread_min_ft", "Spread from", "Width of the grown plant", ""),
    ("spread_max_ft", "Spread to", "", "0.5"),
    ("bloom_start", "Blooms from", "Month", "April"),
    ("bloom_end", "Blooms to", "Month", "June"),
    ("bloom_color_main", "Bloom color", f"One of: {'; '.join(BLOOM_COLORS)}", "Yellow"),
    ("shape", "Flower shape", "Leave empty for the usual one of its family, or use a name from Add Plant", "Single, 6 pointed petals"),
    ("native_states", "Native states", "Leave empty if ReGenesis knows the scientific name, or enter codes such as MN; WI", ""),
    ("water_depths", "Grows in water", f"Only for water plants: {'; '.join(WATER_DEPTHS)}", ""),
    ("soil_type", "Soil type", f"One or more of: {'; '.join(SOIL_TYPE)}", ""),
    ("family", "Family", "", ""),
    ("life_cycle", "Life cycle", "", "Perennial"),
    ("usda_zones", "Hardiness zones", "Write 3 to 8, because 3-8 may turn into a date", "3 to 8"),
    ("wildlife_advantages", "Wildlife and garden notes", "Separate notes with ;", "Visited by small bees"),
    ("seeds_per_oz", "Seeds per ounce", "", ""),
    ("germination_code", "Germination code", "", ""),
    ("web_page", "Web page", "Begins with https://", ""),
    ("source", "Where these facts come from", "", ""))
HEADINGS = {name: heading for name, heading, _, _ in COLUMNS}
LISTS = {"sun": SUN, "soil_moisture": SOIL_MOISTURE, "water_depths": WATER_DEPTHS, "soil_type": SOIL_TYPE}
SIZES = {"height_min_ft": "height_max_ft", "spread_min_ft": "spread_max_ft"}
SIZE_FIELDS = frozenset({*SIZES, *SIZES.values()})
UNITS = {"ft": 1.0, "feet": 1.0, "in": 1 / 12, "inches": 1 / 12, "m": FEET_PER_METER, "cm": FEET_PER_METER / 100}


class SheetError(Exception):
    """The file cannot be used. The message is written for the user."""


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


OTHER_HEADINGS = {"commonname": "common_names", "moisture": "soil_moisture", "minheight": "height_min_ft", "maxheight": "height_max_ft",
                  "minspread": "spread_min_ft", "maxspread": "spread_max_ft", "bloomcolour": "bloom_color_main", "source": "source"}
_HEADINGS = {**OTHER_HEADINGS, **{_plain(heading): name for name, heading in HEADINGS.items()}}
OTHER_WORDS = {"partialshade": "part shade", "fullshade": "shade"}


@dataclass(frozen=True)
class SheetRow:
    number: int             # as the spreadsheet program counts them
    name: str
    kind: str               # "new", "update", "maybe" (the database may have it), "check" (perhaps misspelled), "need", "have" or "same"
    notes: tuple[str, ...]
    plant_id: str = ""
    values: Mapping = field(default_factory=dict)

    @property
    def usable(self) -> bool:
        return self.kind in ("new", "update", "maybe", "check")


@dataclass(frozen=True)
class Sheet:
    rows: tuple[SheetRow, ...]
    notes: tuple[str, ...]          # about the whole file


def template(metric: bool) -> bytes:
    """A blank spreadsheet. The rows that begin with # explain it, and are skipped when it is read."""
    unit, text = "m" if metric else "ft", io.StringIO(newline="")
    write = csv.writer(text)

    def example(name, value):
        return f"{float(value) / FEET_PER_METER:.2g}" if metric and value and name in SIZE_FIELDS else value
    write.writerow([f"{heading} ({unit})" if name in SIZE_FIELDS else heading for name, heading, _, _ in COLUMNS])
    write.writerow([("# " if i == 0 else "") + hint for i, (_, _, hint, _) in enumerate(COLUMNS)])
    write.writerow([("# Example: " if i == 0 else "") + example(name, value) for i, (name, _, _, value) in enumerate(COLUMNS)])
    return text.getvalue().encode("utf-8-sig")      # the mark tells Excel how to read accented letters


# Reading

def _open(path: Path) -> tuple[list[tuple[int, list[str]]], list[str]]:
    """The rows that are not empty or explanations, with their numbers, and notes about the file."""
    try:
        if path.stat().st_size > LARGEST:
            raise SheetError(f"'{path.name}' is too large to be a list of plants.")
        data = path.read_bytes()
    except OSError as error:
        raise SheetError(f"'{path.name}' could not be opened: {error.strerror}.") from error
    if data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise SheetError(f"'{path.name}' is not a CSV file. In your spreadsheet program, save or export it as CSV, and import that file.")
    notes = []
    try:
        text = data.decode("utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
        notes.append("Accented letters may be wrong. If so, save the spreadsheet as \"CSV UTF-8\".")
    first = next((line for line in text.splitlines() if line.strip()), "")
    try:
        # Excel separates cells with semicolons in countries that write 0,5
        separator = max(",;\t", key=lambda s: len(next(csv.reader([first], delimiter=s), [])))
        rows = [(i, [" ".join(cell.split()) if "\n" not in cell else cell.strip() for cell in row])
                for i, row in enumerate(csv.reader(io.StringIO(text, newline=""), delimiter=separator), 1)]
    except csv.Error as error:
        raise SheetError(f"'{path.name}' could not be read as a spreadsheet. Save it as CSV again.") from error
    return [(i, row) for i, row in rows if any(row) and not next(filter(None, row)).startswith("#")], notes


def _columns(head: list[str]) -> tuple[dict[int, tuple[str, float]], list[str]]:
    """Which field each column has, with the feet in its unit, and notes."""
    found, unknown, notes = {}, [], []
    for i, heading in enumerate(head):
        parts = re.fullmatch(r"(.*?)\s*(?:\(([^()]*)\))?", heading, re.S)
        name = _HEADINGS.get(_plain(parts[1]))
        if name in SIZE_FIELDS:
            unit = (parts[2] or "").strip().lower()
            if unit and unit not in UNITS:
                raise SheetError(f"The column '{heading}' has an unknown unit. Use ft, in, m or cm.")
            if not unit:
                notes.append(f"The column '{heading}' has no unit, so its numbers are taken as feet.")
            factor = UNITS.get(unit, 1.0)
        else:
            name, factor = name or _HEADINGS.get(_plain(heading)), 1.0
        if name in (n for n, _ in found.values()):
            raise SheetError(f"There are two columns for '{HEADINGS[name]}'. Keep one of them.")
        if name:
            found[i] = name, factor
        elif heading:
            unknown.append(f"'{heading[:40]}'")
    if not {"scientific_name", "common_names"} & {n for n, _ in found.values()}:
        raise SheetError("There is no column for 'Scientific name' or 'Common names'. The first row must have the headings of the "
                         "blank spreadsheet that ReGenesis saves.")
    if unknown:
        notes.append(f"Not used, because ReGenesis does not know {'this column' if len(unknown) == 1 else 'these columns'}: {', '.join(unknown)}.")
    return found, notes


def _read(name: str, text: str, factor: float):
    """The value of a cell. Raises ValueError with what is wrong."""
    if name in LISTS:
        known, found = {**{_plain(v): v for v in LISTS[name]}}, set()
        known |= {k: v for k, v in OTHER_WORDS.items() if v in LISTS[name]}
        for part in filter(str.strip, re.split(r"[;,/|\n]", text)):
            if _plain(part) not in known:
                raise ValueError(f"'{part.strip()[:40]}' is not known. Use {'; '.join(LISTS[name])}")
            found.add(known[_plain(part)])
        return [v for v in LISTS[name] if v in found]
    if name == "native_states":
        states = list(dict.fromkeys(filter(None, re.split(r"[^A-Z]+", text.upper()))))
        if unknown := [s for s in states if s not in STATES]:
            raise ValueError(f"use two-letter codes such as MN; WI. Not known: {', '.join(unknown)[:60]}")
        return states
    if name in SIZE_FIELDS:
        try:
            feet = round(float(text.replace(",", ".")) * factor, 2)
        except ValueError:
            raise ValueError(f"'{text[:40]}' is not a number") from None
        if not FIELDS[name](feet):
            raise ValueError("enter a number above 0 and no more than 400 ft")
        return feet
    if name in ("bloom_start", "bloom_end"):
        plain = _plain(text)
        month = next((m for m in MONTHS if len(plain) >= 3 and (m.lower().startswith(plain) or plain == "sept" and m == "September")), None)
        if not month:
            raise ValueError(f"'{text[:40]}' is not a month")
        return month
    if name == "bloom_color_main":
        if color := next((c for c in BLOOM_COLORS if c.lower() == text.lower()), None):
            return color
        raise ValueError(f"'{text[:40]}' is not known. Use one of {'; '.join(BLOOM_COLORS)}")
    if name == "shape":
        if shape := next((s for s, called in SHAPE_NAMES.items() if _plain(called) == _plain(text)), None):
            return shape
        raise ValueError(f"'{text[:40]}' is not known. Use a name from the list in Add Plant, or leave it empty")
    if name == "usda_zones" and re.fullmatch(r"\d+[-/ ][A-Za-z]{3}|[A-Za-z]{3}[-/ ]\d+|\d+/\d+/\d+|\d{4}-\d\d-\d\d", text):
        raise ValueError(f"the spreadsheet program made the date '{text}' of it. Write it as 3 to 8")
    value = list(dict.fromkeys(filter(None, (" ".join(t.split()) for t in re.split(r"[;\n]", text))))) if name in (
        "common_names", "wildlife_advantages") else " ".join(text.split())
    if not value:
        raise ValueError("this has no text")
    if not FIELDS[name](value):
        raise ValueError("the address must begin with https:// or http://" if name == "web_page" and len(text) <= 500 else "this is too long")
    return value


def _cells(row: list[str], columns: Mapping[int, tuple[str, float]]) -> tuple[dict, list[str]]:
    """What the user entered, and what is wrong with it."""
    given, wrong = {}, []
    for i, (name, factor) in columns.items():
        if i < len(row) and row[i]:
            try:
                given[name] = _read(name, row[i], factor)
            except ValueError as error:
                wrong.append(f"{HEADINGS[name]}: {error}.")
    # One number or month is enough for both. If one of them is wrong, the user hears about that one only
    for low, high in (*SIZES.items(), ("bloom_start", "bloom_end")):
        if low in given or high in given:
            given |= {low: given.get(low, given.get(high)), high: given.get(high, given.get(low))}
        if low in SIZES and low in given and given[low] > given[high]:
            wrong.append(f"{HEADINGS[low].split()[0]}: the second number must be the larger one.")
    if shape := given.pop("shape", None):
        given |= {"bloom_form_base": shape[0], "bloom_form_variant": shape[1]}
    return given, wrong


def read_sheet(path: Path, db: Database, mine: MyPlants, wild: WildPlants) -> Sheet:
    """What each row of a CSV file would do. Raises SheetError."""
    rows, notes = _open(Path(path))
    if not rows:
        raise SheetError(f"'{Path(path).name}' is empty.")
    columns, more = _columns(rows[0][1])
    if len(rows) == 1:
        raise SheetError(f"'{Path(path).name}' has no plants yet. Rows that begin with # are explanations and are skipped.")
    if len(rows) > MOST_ROWS + 1:
        raise SheetError(f"'{Path(path).name}' has {len(rows) - 1:,} rows. Import no more than {MOST_ROWS:,} at a time.")
    known, older, common = {}, {}, {}
    # A project from someone else can bring plants that this user does not have
    base = {p: entry for p, entry in db.under.items() if not entry.get("mine")}
    for plant_id, entry in base.items():
        for names, name in ((known, entry.get("accepted_name")), (known, entry["scientific_name"]),
                            *((older, n) for n in entry.get("synonyms") or ()), *((common, n) for n in entry.get("common_names") or ())):
            if name:
                names.setdefault(name.lower(), plant_id)
    own = {n.lower(): p for p, v in mine.added.items() for n in (v.get("accepted_name"), v["scientific_name"]) if n}
    epithets: dict[str, list[str]] = {}
    for plant in wild.plants:
        for part in plant.scientific.split()[:2]:
            epithets.setdefault(part.lower(), []).append(plant.scientific)
    taken, seen, found = {*base, *mine.ids}, {}, []

    for number, row in rows[1:]:
        given, wrong = _cells(row, columns)
        typed = given.get("scientific_name", "")
        names = given.get("common_names") or []
        title = names[0] if names else typed or "(no name)"
        plant = wild.find(typed) if typed else None
        if typed:
            typed = plant.scientific if plant and plant.scientific.lower() == typed.lower() else typed[0].upper() + typed[1:]
            title = f"{names[0]} ({typed})" if names else f"{plant.common} ({typed})" if plant and plant.common else typed
            given["scientific_name"] = typed
        elif names:
            given["scientific_name"] = names[0]
        else:
            wrong.insert(0, "Enter a scientific name, a common name, or both.")
        keys = [n.lower() for n in (given.get("scientific_name"), plant and plant.scientific) if n]

        def add(kind, *said, plant_id="", values=None):
            found.append(SheetRow(number, title, kind, said, plant_id, values or {}))
        if there := next((known[k] for k in keys if k in known), None):
            add("have", f"Your database has it as {db.plants[there].full_name}. To change it, use Modify Plant.")
            continue
        if again := next((seen[k] for k in keys if k in seen), None):
            add("need", f"The same plant is in row {again}. Remove one of them.")
            continue
        seen |= dict.fromkeys(keys, number)

        filled = {}
        if plant:
            filled = {"accepted_name": plant.scientific, "common_names": [plant.common] if plant.common else [], "family": plant.family,
                      "native_states": list(plant.states), "web_page": plant.web_page}
        old_id = next((own[k] for k in keys if k in own), None)
        old = mine.added[old_id] if old_id else {}
        if "bloom_form_base" not in {**old, **given}:
            base, variant = wild.shape(typed, given.get("family") or old.get("family") or filled.get("family", ""))
            filled |= {"bloom_form_base": base, "bloom_form_variant": variant}
        # A blank never hides what the user entered in the app, and neither does the list of wild plants
        values = tidy({**filled, **old, **given, **({"scientific_name": old["scientific_name"]} if old else {})})
        said = {name.split(":")[0] for name in wrong}
        for name in dict.fromkeys(HEADINGS[n].split()[0] if n in SIZE_FIELDS else HEADINGS[n] for n in NEEDED if n not in values):
            if not any(s.startswith(name) for s in said):
                wrong.append(f"{name}: this is needed.")
        if wrong:
            add("need", *wrong)
            continue
        about, close = [], []
        if typed and not plant and not old:
            close = get_close_matches(typed, {n for part in typed.lower().split()[:2] for n in epithets.get(part, ())}, 1, .85)
            about.append(f"Did you mean {close[0]}? Tick it only if the name is right." if close else
                         "Not in the list of wild plants, so check the spelling.")
        if "native_states" not in values:
            about.append("No native states, so a design needs an introduce line to use it.")
        if old:
            differ = words_for(k for k in values if values[k] != old.get(k))
            if differ:
                add("update", f"Changes your {', '.join(differ)}.", *about, plant_id=old_id, values=values)
            else:
                add("same", "You have added it already, with the same values.")
            continue
        plant_id = new_plant_id(values["scientific_name"], names[0] if names else "")
        while plant_id in taken:
            plant_id += "-2"
        taken.add(plant_id)
        maybe = next((older[k] for k in keys if k in older), None) or (not typed and common.get(names[0].lower())) or None
        if maybe:
            add("maybe", f"Your database may have it as {db.plants[maybe].full_name}. Tick it only if it is another plant.",
                plant_id=plant_id, values=values)
        else:
            add("check" if close else "new", *about, plant_id=plant_id, values=values)
    return Sheet(tuple(found), (*notes, *more))


def accept(mine: MyPlants, rows: Iterable[SheetRow]) -> MyPlants:
    """The user's plants with these rows."""
    for row in rows:
        mine = mine.add(row.plant_id, row.values)
    return mine
