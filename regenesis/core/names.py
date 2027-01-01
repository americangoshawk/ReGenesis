"""Finding plants by name (SPEC, "Noun (Plant) Search and Matching")."""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from regenesis.core.plants import Plant

QUALIFIERS = ("genus", "species", "family")


def letters(text: str) -> str:
    """Lowercase letters only: "Ladies'-tresses" becomes "ladiestresses"."""
    plain = unicodedata.normalize("NFKD", text).lower()
    return "".join(c for c in plain if "a" <= c <= "z")


def words(text: str) -> list[str]:
    """Lowercase words. Hyphens separate words; apostrophes do not."""
    return [w for w in map(letters, re.split(r"[\s\-‐‑–—/]+", text)) if w]


def is_all(noun: str) -> bool:
    """Whether the noun means every plant."""
    return noun.strip().lower() in ("all", "*")


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance: single-letter changes needed to turn a into b."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
    return row[-1]


@dataclass(frozen=True)
class _Name:
    plant_id: str
    text: str
    joined: str                 # letters of the whole name
    words: tuple[str, ...]
    searchable: frozenset[str]  # words, plus hyphenated words run together ("blackeyed")


def _name(plant_id: str, text: str) -> _Name:
    parts = words(text)
    return _Name(plant_id, text, letters(text), tuple(parts),
                 frozenset(parts) | {letters(w) for w in text.split() if letters(w)})


class NameIndex:
    """Looks plants up by any of their names."""

    def __init__(self, plants: Iterable[Plant]):
        self.ids: set[str] = set()
        self.full_names: dict[str, str] = {}
        self._familiar: list[_Name] = []                 # common, shown and accepted names
        self._older: list[_Name] = []                    # match only when typed in full
        self._scientific: dict[str, set[str]] = {}       # full scientific name -> IDs
        self._fields: dict[str, dict[str, set[str]]] = {q: {} for q in QUALIFIERS}
        self._suggestions: dict[str, str | None] = {}
        for p in plants:
            self.ids.add(p.plant_id)
            self.full_names[p.plant_id] = p.full_name
            current = dict.fromkeys((p.scientific_name, p.accepted_name))
            self._familiar += [_name(p.plant_id, n) for n in dict.fromkeys((*p.common_names, *filter(None, [p.shown_common]), *current))]
            self._older += [_name(p.plant_id, n) for n in p.synonyms]
            for name in (*current, *p.synonyms):
                # A variety is also found by its first two words
                for full in {letters(name), letters(" ".join(name.split()[:2]))}:
                    self._scientific.setdefault(full, set()).add(p.plant_id)
            for name in current:
                genus, _, rest = name.partition(" ")
                self._add_field("genus", genus, p)
                self._add_field("species", rest.split(" ")[0], p)
            self._add_field("family", p.family, p)

    def _add_field(self, qualifier: str, value: str, plant: Plant) -> None:
        if value:
            self._fields[qualifier].setdefault(value, set()).add(plant.plant_id)

    def find(self, noun: str) -> frozenset[str]:
        """IDs of the plants the noun refers to, for example "genus=Carex" or "aster"."""
        qualifier, equals, value = noun.partition("=")
        if equals:
            fields = self._fields.get(qualifier.strip().lower(), {})
            if "*" in value or "?" in value:
                pattern = _pattern(value)
                return _union(ids for v, ids in fields.items() if pattern.fullmatch(letters(v)))
            start = letters(value)
            return _union(ids for v, ids in fields.items() if start and letters(v).startswith(start))
        if is_all(noun):
            return frozenset(self.ids)
        if "*" in noun or "?" in noun:
            pattern = _pattern(noun)
            return frozenset(n.plant_id for n in self._familiar if pattern.fullmatch(n.joined)) | _union(
                ids for q in ("genus", "species") for v, ids in self._fields[q].items()
                if pattern.fullmatch(letters(v)))
        typed = words(noun)
        if not typed:
            return frozenset()
        # A one-word noun is never a full scientific name
        if len(typed) > 1 and (exact := self._scientific.get(letters(noun))):
            return frozenset(exact)
        # "black-eyed susan" also finds "Blackeyed Susan", if nothing is written the way it was typed
        joined = [[*typed[:i], typed[i] + typed[i + 1], *typed[i + 2:]] for i in range(len(typed) - 1)]
        return (self._with_words([(t,) for t in typed]) or self._with_words([_singulars(t) for t in typed])
                or _union(self._with_words([_singulars(t) for t in some]) for some in joined))

    def _with_words(self, typed: list[tuple[str, ...]]) -> frozenset[str]:
        """Plants with a name containing every typed word, or the start of it, in any of its forms."""
        return frozenset(n.plant_id for n in self._familiar
                         if all(any(w.startswith(forms) for w in n.searchable) for forms in typed))

    def suggest(self, noun: str) -> str | None:
        """A close spelling that does match something, or None."""
        if noun not in self._suggestions:
            self._suggestions[noun] = self._suggest(noun)
        return self._suggestions[noun]

    def _suggest(self, noun: str) -> str | None:
        if "*" in noun or "?" in noun:
            return None
        qualifier, equals, value = noun.partition("=")
        if equals:
            qualifier = qualifier.strip().lower()
            typed = letters(value)
            near = [(edit_distance(typed, letters(v)), v) for v in self._fields.get(qualifier, {})]
            distance, best = min(near, default=(99, ""))
            return f"{qualifier}={best}" if distance <= _tolerance(typed) else None
        typed, joined = words(noun), letters(noun)
        for names in (self._familiar, self._older):
            distances = [_near_words(t, names) for t in typed]
            best = None
            for n in names:
                nearest = [min(((d[w], w) for w in n.words if w in d), default=None) for d in distances]
                if all(nearest):
                    score = sum(d for d, _ in nearest)
                    chosen = {w for _, w in nearest}
                elif (abs(len(joined) - len(n.joined)) <= 2
                      and (score := edit_distance(joined, n.joined)) <= _tolerance(joined)):
                    chosen = set(n.words)
                else:
                    continue
                key = (score, abs(len(n.joined) - len(joined)), n.text)
                if best is None or key < best[0]:
                    best = key, n, chosen
            if best:
                _, name, chosen = best
                if names is self._older or chosen == set(name.words):
                    return name.text
                # Only some words were typed, so suggest only those: "goldnrod" -> "Goldenrod"
                pieces = re.split(r"[\s\-‐‑–—/]+", name.text)
                return " ".join(p.strip("(),.") for p in pieces if letters(p) in chosen)
        return None


def _near_words(typed: str, names: list[_Name]) -> dict[str, int]:
    limit, near = _tolerance(typed), {}
    for w in {w for n in names for w in n.words}:
        if w.startswith(typed):
            near[w] = 0
        elif abs(len(w) - len(typed)) <= limit and (d := edit_distance(typed, w)) <= limit:
            near[w] = d
    return near


def _singulars(word: str) -> tuple[str, ...]:
    """The word and what it may be the plural of: "daisies" gives "daisy", "grasses" gives "grass"."""
    if len(word) < 4 or not word.endswith("s") or word.endswith("ss"):
        return (word,)
    if word.endswith("ies"):
        return word, word[:-3] + "y"
    if word.endswith(("sses", "ises", "xes", "ches", "shes")):
        return word, word[:-2]
    return word, word[:-1]


def _tolerance(typed: str) -> int:
    """Letters that may be wrong. Short words allow fewer, or anything would look close."""
    return 0 if len(typed) < 3 else 1 if len(typed) < 6 else 2


def _pattern(text: str) -> re.Pattern:
    """Wildcards: * is any letters, ? is one letter. Spaces and punctuation are ignored."""
    parts = re.split(r"([*?])", text)
    return re.compile("".join({"*": ".*", "?": "."}.get(p) or letters(p) for p in parts))


def _union(sets: Iterable[set[str]]) -> frozenset[str]:
    return frozenset().union(*sets)
