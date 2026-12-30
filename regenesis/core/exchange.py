"""Files for taking parts of the user's work elsewhere: macros, plant names and smaller plant databases."""

import json
import os
import re
import shutil
import tempfile
from collections.abc import Mapping, Set
from pathlib import Path

from regenesis.core.credits import FILE, app_credits, credits_data, joined
from regenesis.core.database import Database
from regenesis.core.plants import Plant
from regenesis.core.settings import read_names

LARGEST = 1_000_000                     # bytes; no real macro or list of names comes near this
OWN = ("mine", "native_states", "states_if_unknown")       # not needed in a database, which has counties
NAMES_FORMAT = "ReGenesis plant names"


class ExchangeError(Exception):
    """The file cannot be used. The message is written for the user."""


def _read(path: Path, what: str) -> str:
    path = Path(path)
    try:
        if path.stat().st_size > LARGEST:
            raise ExchangeError(f"'{path.name}' is too large to be {what}.")
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise ExchangeError(f"'{path.name}' could not be opened: {error.strerror}.") from error
    except UnicodeDecodeError as error:
        raise ExchangeError(f"'{path.name}' is not {what}.") from error
    if "\0" in text:
        raise ExchangeError(f"'{path.name}' is not {what}.")
    return text


def read_macro(path: Path) -> str:
    """The commands in a .rgmacro file, which is plain text."""
    return "\n".join(_read(path, "a macro").splitlines())


def write_macro(path: Path, text: str) -> None:
    Path(path).write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def read_names_file(path: Path) -> dict[str, dict[str, str]]:
    """Names from a file made by write_names_file, or the app's own plant_names.json."""
    try:
        data = json.loads(_read(path, "a list of plant names"))
        names = read_names(data["names"] if data.get("format") == NAMES_FORMAT else data)
    except (ValueError, KeyError, AttributeError):
        names = {}
    if not names:
        raise ExchangeError(f"There are no plant names in '{Path(path).name}'.")
    return names


def write_names_file(path: Path, names: Mapping[str, Mapping[str, str]], plants: Mapping[str, Plant]) -> None:
    """Each entry also has the plant's familiar name, for people who read the file."""
    listed = {p: {**chosen, **({"plant": plants[p].scientific_name} if p in plants else {})} for p, chosen in names.items()}
    Path(path).write_text(json.dumps({"format": NAMES_FORMAT, "names": listed}, indent=1, ensure_ascii=False), encoding="utf-8")


def export_database(db: Database, plant_ids: Set[str], folder: Path) -> None:
    """Make a new plant database with only these plants, and the user's changes to them. Raises OSError, also if the folder exists already."""
    folder = Path(folder)
    if folder.exists():
        raise FileExistsError(17, "there is already something with that name", str(folder))
    making = Path(tempfile.mkdtemp(dir=folder.parent, prefix=f".{folder.name}."))
    try:
        _write(making / "plant_properties.json",
               {re.sub("[^a-z0-9]+", "_", f"{e['scientific_name']} {p}".lower()): {k: v for k, v in e.items() if k not in OWN}
                for p, e in db.entries.items() if p in plant_ids})
        # The credits go along with the data, also those for the user's own plants, which can come from the list of wild plants
        own = app_credits() if plant_ids & {db.same.get(p, p) for p in db.mine.added} else ()
        _write(making / FILE, credits_data(joined((*db.credits, *own))))
        for name in ("jurisdictions.json", "county_boundaries.json"):
            shutil.copyfile(db.folder / name, making / name)
        (making / "plant_locations").mkdir()
        for file in (db.folder / "plant_locations").glob("*_locations.json"):
            # A state without any of the plants keeps its file, which says that the state is covered
            ranges = json.loads(file.read_text(encoding="utf-8"))
            state = file.name.split("_")[0]
            counties = [c.key for c in db.counties.values() if c.state == state]
            native = db.native_by_state(state)      # the user may have given a plant another range
            ranges = {p: r for p, r in ranges.items() if p in plant_ids and p not in db.given_range}
            ranges |= {p: {"scientific_name": db.entries[p]["scientific_name"], "native_jurisdictions": counties}
                       for p in sorted(native & plant_ids)}
            _write(making / "plant_locations" / file.name, ranges)
        making.chmod(0o755)
        os.rename(making, folder)
    except BaseException:
        shutil.rmtree(making, ignore_errors=True)
        raise


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
