"""Who the plant data comes from, and on what terms.

Every outside source needs a credit before its data ships: in IN_THE_APP for data that is part of ReGenesis,
or in sources.json in the folder of a plant database. See Data Credits in SPEC.md.
"""

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace
from pathlib import Path

FILE = "sources.json"


@dataclass(frozen=True)
class Credit:
    name: str
    gives: str = ""         # what came from there
    terms: str = ""         # the license, or what may be done with it
    link: str = ""
    citation: str = ""      # as the source asks to be cited


USDA = Credit("USDA PLANTS Database", "Names, symbols and web pages of wild plants", "Not copyrighted, free for any use",
              "https://plants.usda.gov", "USDA, NRCS. 2026. The PLANTS Database (https://plants.usda.gov). National Plant Data Team, "
              "Greensboro, NC USA.")
KEW = Credit("World Checklist of Vascular Plants, Royal Botanic Gardens, Kew", "Accepted names, families and native states",
             "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). ReGenesis selected and combined the data",
             "https://doi.org/10.34885/rvc3-4d77", "Govaerts R (ed.). 2026. WCVP: World Checklist of Vascular Plants, version 15. "
             "Facilitated by the Royal Botanic Gardens, Kew. Accessed 06 Jan 2026.")
# Each data file in regenesis/data, with its sources. None for our own work.
IN_THE_APP: dict[str, tuple[Credit, ...] | None] = {"wild_plants.json": (USDA, KEW), "sample_plants.json": None}
# What databases call their sources in the data_sources of each plant
CALLED = {"USDA_PLANTS": replace(USDA, gives=""), "Kew_WCVP": replace(KEW, gives="")}


def app_credits() -> tuple[Credit, ...]:
    return joined(credit for credits in IN_THE_APP.values() for credit in credits or ())


def joined(credits: Iterable[Credit]) -> tuple[Credit, ...]:
    """Each source once, with everything that came from it."""
    found: dict[str, Credit] = {}
    for credit in credits:
        old = found.get(credit.name)
        if old and credit.gives and credit.gives not in old.gives.split("; "):
            credit = replace(old, gives="; ".join(filter(None, (old.gives, credit.gives))))
        elif old:
            continue
        found[credit.name] = credit
    return tuple(found.values())


def read_credits(folder: Path) -> tuple[Credit, ...]:
    """From sources.json in a database folder. Empty if there is none or it makes no sense."""
    try:
        listed = json.loads((Path(folder) / FILE).read_text(encoding="utf-8-sig"))["sources"]
        return joined(Credit(**{k: str(v.get(k) or "")[:1000] for k in Credit.__dataclass_fields__}) for v in listed[:100] if v.get("name"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ()


def named_by_plants(entries: Iterable[dict]) -> tuple[Credit, ...]:
    """What the plants themselves say, for a database without sources.json."""
    dates: dict[str, str] = {}
    for entry in entries:
        for source, date in (entry.get("data_sources") or {}).items():
            dates[source] = max(dates.get(source, ""), str(date))
    return tuple(CALLED.get(s) or Credit(s.replace("_", " ").title(), f"Data of {d}", "The database does not say on what terms")
                 for s, d in sorted(dates.items()))


def credits_data(credits: Iterable[Credit]) -> dict:
    """What sources.json has."""
    return {"sources": [{k: v for k, v in asdict(c).items() if v} for c in credits]}
