"""The plant macro language: Stage 4 of the plant selection pipeline.

One command per line, such as "exclude genus=Solidago" or "count compass plant 2".
introduce and allow lines come first, wherever they are: they let in plants from outside the area, or plants
that do not suit the design. Then come include and exclude lines, and last count, weight and spacing lines.
Within each pass a later line wins.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum, IntEnum

from regenesis.core.names import QUALIFIERS, NameIndex, edit_distance, is_all, letters

VERBS = {   # as typed -> command
    "include": "include", "add": "include",
    "exclude": "exclude", "remove": "exclude", "omit": "exclude", "delete": "exclude",
    "introduce": "introduce", "allow": "allow",
    "weight": "weight", "count": "count", "spacing": "spacing"}
FILTERS = ("include", "exclude")
QUANTITIES = ("weight", "count")
SPACING_RANGE = (0.5, 2.0)
NOT_LOCAL = "not known to be native in the chosen counties"     # introduce sets aside this reason, and allow all others


class Severity(Enum):
    ERROR = "error"
    WARNING = "warning"


class Problem(IntEnum):
    """Numbered as in SPEC, "Error Classification"."""
    MISSPELLED_VERB = 1
    UNKNOWN_VERB = 2
    NO_NOUN = 3
    NUMERIC_NOUN = 4
    UNKNOWN_QUALIFIER = 5
    PUNCTUATION_NOUN = 6
    MISSPELLED_NOUN = 7
    NO_MATCH = 8
    BAD_COUNT = 9
    MISSING_X = 10
    NOT_POSITIVE = 11
    NOT_IN_LIST = 12
    SPACING_RANGE = 13
    NOT_ONE_PLANT = 14


@dataclass(frozen=True)
class Diagnostic:
    line: int           # from 1
    start: int          # columns to underline, from 0; end is one past the last
    end: int
    problem: Problem
    message: str

    @property
    def severity(self) -> Severity:
        warning = self.problem in (Problem.NO_MATCH, Problem.NOT_IN_LIST)
        return Severity.WARNING if warning else Severity.ERROR


@dataclass(frozen=True)
class Command:
    line: int
    verb: str                       # include, exclude, introduce, allow, weight, count or spacing
    noun: str                       # as typed
    noun_span: tuple[int, int]
    value: float | None
    matches: frozenset[str]         # plant IDs, whether or not they suit the design


@dataclass(frozen=True)
class Quantity:
    kind: str                       # "count" or "weight"
    value: float
    line: int


@dataclass
class MacroResult:
    commands: list[Command] = field(default_factory=list)       # only the valid ones
    diagnostics: list[Diagnostic] = field(default_factory=list)
    superseded: set[int] = field(default_factory=set)           # lines to dim
    resolved: frozenset[str] = frozenset()                      # plants left in the list
    unavailable: dict[str, str] = field(default_factory=dict)   # plant ID -> reason, once some are introduced or allowed
    excluded_by: dict[str, int] = field(default_factory=dict)   # plant ID -> line
    enabled: set[str] = field(default_factory=set)              # turned on by a line naming one plant
    quantities: dict[str, Quantity] = field(default_factory=dict)
    spacing: dict[str, float] = field(default_factory=dict)
    notes: list[tuple[int, str]] = field(default_factory=list)  # (line, message) for the Log tab


def evaluate(text: str, names: NameIndex, unavailable: Mapping[str, str]) -> MacroResult:
    """Run the macro. unavailable gives the reasons each unsuitable plant fails Stages 2 and 3, joined with "; "."""
    result = MacroResult()
    for number, line in enumerate(text.splitlines(), 1):
        command, problems = _read_line(number, line, names)
        result.diagnostics += problems
        if command:
            result.commands.append(command)
    introduced = {p for c in result.commands if c.verb == "introduce" for p in c.matches
                  if unavailable.get(p, "").startswith(NOT_LOCAL)}
    allowed = {}        # plant ID -> why it does not suit the design
    for c in result.commands:
        if c.verb == "allow" and (unsuited := _unsuited(unavailable.get(min(c.matches), ""))):
            allowed[min(c.matches)] = unsuited
    remaining = {}
    for p, reasons in unavailable.items():
        far = reasons.startswith(NOT_LOCAL) and p not in introduced
        remaining[p] = "; ".join(filter(None, (NOT_LOCAL if far else "", "" if p in allowed else _unsuited(reasons))))
    unavailable = result.unavailable = {p: reasons for p, reasons in remaining.items() if reasons}
    available = names.ids - unavailable.keys()

    def affected(command: Command) -> frozenset[str]:
        return command.matches & available

    def last_line_wins(verbs: tuple[str, ...]) -> dict[str, Command]:
        """The command in force for each plant. Lines in force for none are superseded."""
        commands = [c for c in result.commands if c.verb in verbs]
        winners = {plant: c for c in commands for plant in c.matches}
        for c in commands:
            if not any(winners[plant] is c for plant in affected(c) or c.matches):
                result.superseded.add(c.line)
        return winners

    filters = last_line_wins(FILTERS)
    result.excluded_by = {p: c.line for p, c in filters.items() if c.verb == "exclude" and p in available}
    result.resolved = frozenset(available - result.excluded_by.keys())
    result.quantities = {p: Quantity(c.verb, c.value, c.line)
                         for p, c in last_line_wins(QUANTITIES).items() if p in result.resolved}
    result.spacing = {p: c.value for p, c in last_line_wins(("spacing",)).items() if p in result.resolved}

    for c in result.commands:
        if c.verb == "exclude":
            continue
        listed = c.matches & result.resolved
        if len(listed) == 1 and c.verb != "spacing":
            result.enabled |= listed
        if c.line in result.superseded:
            continue
        if not listed:
            result.diagnostics.append(Diagnostic(
                c.line, *c.noun_span, Problem.NOT_IN_LIST, _why_not_listed(c, result.excluded_by, unavailable)))
        elif len(listed) > 1 and c.verb in QUANTITIES:
            result.notes.append((c.line, f"'{c.noun}' matches {len(listed)} plants; "
                                         "it applies only to those you have enabled."))
        elif c.verb == "introduce" and (guests := listed & introduced):
            result.notes.append((c.line, f"'{c.noun}' is introduced here. It is {NOT_LOCAL}." if len(listed) == 1 else
                                 f"'{c.noun}' introduces {len(guests)} plant{'s' * (len(guests) > 1)} {NOT_LOCAL}. "
                                 "Turn on the ones you want in the Plant Selector."))
        elif c.verb == "allow" and listed & allowed.keys():
            said = " and ".join(f"is {r}" if r.startswith("too ") else r for r in allowed[min(listed)].split("; "))
            result.notes.append((c.line, f"'{c.noun}' is allowed here. The database says it {said}."))
    result.diagnostics.sort(key=lambda d: (d.line, d.start))
    return result


def _unsuited(reasons: str) -> str:
    """The reasons apart from not being local."""
    return reasons.removeprefix(NOT_LOCAL).removeprefix("; ")


def _why_not_listed(command: Command, excluded_by: Mapping[str, int], unavailable: Mapping[str, str]) -> str:
    noun, plants = command.noun, command.matches
    lines = {excluded_by.get(p) for p in plants}
    reasons = {unavailable.get(p) for p in plants}
    if len(lines) == 1 and None not in lines:
        return f"'{noun}' is excluded by line {lines.pop()}."
    if reasons == {NOT_LOCAL}:
        return f"'{noun}' is {NOT_LOCAL}. To use it anyway, type: introduce {noun}"
    if len(reasons) == 1 and None not in reasons:
        reason = reasons.pop()
        if len(plants) > 1:
            return f"'{noun}' does not match this design: {reason}."
        if reason.startswith(NOT_LOCAL):
            return (f"'{noun}' is {NOT_LOCAL}, and it does not match this design: {_unsuited(reason)}. "
                    f"To use it anyway, type two lines: introduce {noun} and allow {noun}")
        return f"'{noun}' does not match this design: {reason}. To use it anyway, type: allow {noun}"
    return f"'{noun}' matches {len(plants)} plants, but none of them are in this design's list."


def _read_line(number: int, line: str, names: NameIndex) -> tuple[Command | None, list[Diagnostic]]:
    problems: list[Diagnostic] = []

    def problem(kind: Problem, span: tuple[int, int], message: str) -> None:
        problems.append(Diagnostic(number, *span, kind, message))

    tokens = [(m.group(), m.span()) for m in re.finditer(r"\S+", line)]
    if not tokens or tokens[0][0].startswith("#"):
        return None, []
    typed_verb, verb_span = tokens.pop(0)
    verb = VERBS.get(typed_verb.lower())
    if verb is None:
        near = min(VERBS, key=lambda v: edit_distance(typed_verb.lower(), v))
        if edit_distance(typed_verb.lower(), near) <= 2:
            problem(Problem.MISSPELLED_VERB, verb_span,
                    f"Unknown command '{typed_verb}'. Did you mean '{near}'?")
        else:
            problem(Problem.UNKNOWN_VERB, verb_span,
                    f"Unknown command '{typed_verb}'. Valid commands: {', '.join(VERBS)}")
        return None, problems

    value = None
    if verb in (*QUANTITIES, "spacing"):
        typed_value, value_span = None, verb_span
        if tokens and re.search(r"\d", tokens[-1][0]):
            typed_value, value_span = tokens.pop()
        if tokens or typed_value is None:       # otherwise the missing name is the problem to report
            value, trouble = _read_value(verb, typed_value)
            if trouble and tokens:
                problem(trouble[0], value_span, trouble[1])
                if typed_value is None:
                    return None, problems
    if not tokens:
        problem(Problem.NO_NOUN, verb_span, "Command requires a plant name.")
        return None, problems

    span = tokens[0][1][0], tokens[-1][1][1]
    noun = line[span[0]:span[1]]
    trouble = _check_noun(noun)
    matches = frozenset() if trouble else names.find(noun)
    if not trouble and not matches:
        near = names.suggest(noun)
        trouble = ((Problem.MISSPELLED_NOUN, f"No plants match '{noun}'. Did you mean '{near}'?") if near else
                   (Problem.NO_MATCH, f"No plants matching '{noun}' found in the current database."))
    if verb == "allow" and len(matches) > 1:
        few = sorted(names.full_names[p] for p in matches)
        few = ", ".join(few[:3]) + (f" and {len(few) - 3} more" if len(few) > 3 else "")
        trouble = (Problem.NOT_ONE_PLANT, f"allow works on one plant at a time, but '{noun}' matches {len(matches)}: {few}.")
    if trouble:
        problem(trouble[0], span, trouble[1])
    if problems:
        return None, problems
    return Command(number, verb, noun, span, value, matches), []


def _check_noun(noun: str) -> tuple[Problem, str] | None:
    if is_all(noun):
        return None
    qualifier, equals, name = noun.partition("=")
    if equals:
        if qualifier.strip().lower() not in QUALIFIERS:
            return (Problem.UNKNOWN_QUALIFIER,
                    f"Unknown qualifier '{qualifier.strip()}'. Valid qualifiers: {', '.join(QUALIFIERS)}")
        if not name.strip():
            return Problem.NO_NOUN, "Command requires a plant name."
    else:
        name = noun
    if re.fullmatch(r"[-+\d.,\s]*\d[-+\d.,\s]*x?", name, re.IGNORECASE):
        return Problem.NUMERIC_NOUN, "Expected a plant name, got a number."
    if not letters(name):
        return Problem.PUNCTUATION_NOUN, "Noun field does not appear to contain a plant name."
    return None


def _read_value(verb: str, typed: str | None) -> tuple[float | None, tuple[Problem, str] | None]:
    if verb == "count":
        if typed and re.fullmatch(r"[0-9]+", typed) and int(typed) > 0:
            return int(typed), None
        return None, (Problem.BAD_COUNT, "Count requires a whole number.")
    match = re.fullmatch(r"([-+]?(?:[0-9]+\.?[0-9]*|\.[0-9]+))x", typed or "", re.IGNORECASE)
    if not match:
        return None, (Problem.MISSING_X,
                      f"{verb.capitalize()} value must include the x suffix, for example 2x or 0.5x.")
    value = float(match.group(1))
    if verb == "spacing" and not SPACING_RANGE[0] <= value <= SPACING_RANGE[1]:
        return None, (Problem.SPACING_RANGE, "Spacing must be between 0.5x and 2x.")
    if value <= 0:
        return None, (Problem.NOT_POSITIVE, "Weight value must be greater than zero.")
    return value, None
