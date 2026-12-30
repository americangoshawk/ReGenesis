"""Plant names to offer while a macro line is being typed."""

from collections.abc import Set
from dataclasses import dataclass

from regenesis.core.macro import VERBS
from regenesis.core.names import NameIndex, words
from regenesis.core.plants import Plant

MOST = 40


@dataclass(frozen=True)
class Offer:
    insert: str     # replaces what was typed of the name
    label: str      # "Genus species (Common Name 1, Common Name 2)"
    start: int      # column where the name begins


def offers(line: str, column: int, names: NameIndex, plants: dict[str, Plant], listed: Set[str]) -> list[Offer]:
    """What could be meant by the name just before the cursor. Plants in listed come first."""
    before = line[:column]
    verb, _, rest = before.lstrip().partition(" ")
    noun = rest.lstrip()
    if (verb.lower() not in VERBS or line[column:].strip() or len(noun) < 2 or noun.strip().lower() == "all"
            or any(c in "=*?0123456789" for c in noun)):
        return []
    typed, found = words(noun), []
    if not typed:
        return []
    for plant_id in names.find(noun):
        plant = plants[plant_id]
        common = next((c for c in plant.common_names if all(any(w.startswith(t) for w in words(c)) for t in typed)), None)
        insert = common if common and len(names.find(common)) == 1 else plant.scientific_name
        if insert.casefold() == noun.strip().casefold():
            return []       # already complete
        label = plant.scientific_name + (f" ({', '.join(plant.common_names)})" if plant.common_names else "")
        found.append((plant_id not in listed, label.casefold(), Offer(insert, label, column - len(noun))))
    return [offer for *_, offer in sorted(found, key=lambda f: f[:2])][:MOST]
