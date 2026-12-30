"""The macro language on a few made-up plants."""
import pytest

from regenesis.core.macro import NOT_LOCAL, Problem, Severity, evaluate
from regenesis.core.names import NameIndex
from regenesis.core.plants import Plant

PLANTS = [
    Plant("tall", "Exampla alta", ("Tall Blue Aster", "Jacob's Star"), "Exampla alta",
          synonyms=("Aster altus", "Vetus magna"), family="Asteraceae"),
    Plant("little", "Exampla novae-terrae", ("Little Aster",), "Exampla novae-terrae", family="Asteraceae"),
    # shown as Oldenia, but officially an Exampla
    Plant("stiff", "Oldenia rigida var. minor", ("Stiff Goldenrod",), "Exampla rigida", family="Asteraceae"),
    Plant("master", "Eryngo yuccus", ("Rattlesnake Master", "Black-eyed Button"), "Eryngo yuccus", family="Apiaceae"),
    Plant("shady", "Umbra silva", ("Wood Mint", "Blue Shade-flower"), "Umbra silva", family="Lamiaceae")]
NAMES = NameIndex(PLANTS)
EVERY = {p.plant_id for p in PLANTS}


def run(*lines, unavailable=None):
    return evaluate("\n".join(lines), NAMES, unavailable or {})


@pytest.mark.parametrize("noun, found", [
    ("tall blue aster", {"tall"}), ("ASTER tall", {"tall"}), ("aster", {"tall", "little"}),
    ("lit ast", {"little"}),                                    # starts of words
    ("ster", set()),                                            # not the middle of words
    ("jacobs star", {"tall"}), ("Jacob’s star", {"tall"}), ("jacob star", {"tall"}),
    ("black eyed button", {"master"}), ("blackeyed button", {"master"}), ("black-eyed", {"master"}),
    ("asters", {"tall", "little"}), ("tall asters", {"tall"}), ("wood mints", {"shady"}), ("goldenrodses", set()),
    ("wood blue", set()),                                       # words from two different names
    ("Exampla", {"tall", "little", "stiff"}), ("Exampla rigida", {"stiff"}), ("Oldenia rigida", {"stiff"}),
    ("exampla novae terrae", {"little"}),
    ("Aster altus", {"tall"}), ("Vetus magna", {"tall"}),        # older names, in full only
    ("Vetus", set()), ("altus", set()), ("vet*", set()),
    ("genus=Exampla", {"tall", "little", "stiff"}), ("genus = exam", {"tall", "little", "stiff"}),
    ("genus=Vetus", set()), ("species=rigida", {"stiff"}), ("family=aster", {"tall", "little", "stiff"}),
    ("genus=*denia", {"stiff"}),
    ("*aster*", {"tall", "little", "master"}), ("*blueaster", {"tall"}), ("umbr?", {"shady"}), ("umb?", set()),
    ("all", EVERY)])
def test_finding_plants(noun, found):
    assert NAMES.find(noun) == found


@pytest.mark.parametrize("typed, suggestion", [
    ("exampla alto", "Exampla alta"), ("litle aster", "Little Aster"), ("littleaster", "Little Aster"),
    ("goldnrod", "Goldenrod"), ("genus=Exmpla", "genus=Exampla"), ("vetus magma", "Vetus magna"),
    ("xyzabc", None), ("*xyz", None)])
def test_suggestions_and_that_they_work(typed, suggestion):
    assert NAMES.suggest(typed) == suggestion
    assert not NAMES.find(typed)
    assert suggestion is None or NAMES.find(suggestion)


@pytest.mark.parametrize("line, problem, underlined, message", [
    ("exclued aster", 1, "exclued", "Unknown command 'exclued'. Did you mean 'exclude'?"),
    ("xlceed aster", 2, "xlceed", "Unknown command 'xlceed'. Valid commands: include, add, exclude, remove, "
                                  "omit, delete, introduce, allow, weight, count, spacing"),
    ("  exclude", 3, "exclude", "Command requires a plant name."),
    ("count 5", 3, "count", "Command requires a plant name."),
    ("exclude genus=", 3, "genus=", "Command requires a plant name."),
    ("exclude 12", 4, "12", "Expected a plant name, got a number."),
    ("count 5 3", 4, "5", "Expected a plant name, got a number."),
    ("exclude color=red", 5, "color=red", "Unknown qualifier 'color'. Valid qualifiers: genus, species, family"),
    ("exclude ---", 6, "---", "Noun field does not appear to contain a plant name."),
    ("exclude exampla alto", 7, "exampla alto", "No plants match 'exampla alto'. Did you mean 'Exampla alta'?"),
    ("exclude xyzabc", 8, "xyzabc", "No plants matching 'xyzabc' found in the current database."),
    ("count tall blue 2.5", 9, "2.5", "Count requires a whole number."),
    ("count tall blue 0", 9, "0", "Count requires a whole number."),
    ("count tall blue", 9, "count", "Count requires a whole number."),
    ("weight tall blue 2", 10, "2", "Weight value must include the x suffix, for example 2x or 0.5x."),
    ("spacing tall blue 1", 10, "1", "Spacing value must include the x suffix, for example 2x or 0.5x."),
    ("weight tall blue 0x", 11, "0x", "Weight value must be greater than zero."),
    ("weight tall blue -1x", 11, "-1x", "Weight value must be greater than zero."),
    ("spacing tall blue 2.1x", 13, "2.1x", "Spacing must be between 0.5x and 2x.")])
def test_problems(line, problem, underlined, message):
    result = run("# a comment", "", line)
    (found,) = result.diagnostics
    assert (found.line, found.problem, line[found.start:found.end]) == (3, problem, underlined)
    assert found.message == message
    assert found.severity is (Severity.WARNING if problem == 8 else Severity.ERROR)
    assert result.resolved == EVERY and not result.enabled and not result.quantities


def test_verbs_and_values():
    for verb in ("exclude", "REMOVE", "omit", "Delete"):
        assert run(f"{verb} little aster").resolved == EVERY - {"little"}
    assert run("exclude all", "add little aster").resolved == {"little"}
    result = run("weight little aster .5X", "count tall blue 7", "spacing little aster 2x")
    assert (result.quantities["little"].kind, result.quantities["little"].value) == ("weight", 0.5)
    assert (result.quantities["tall"].kind, result.quantities["tall"].value) == ("count", 7)
    assert result.spacing == {"little": 2.0}


def test_later_filter_lines_win():
    result = run("exclude genus=Exampla", "include Exampla rigida")
    assert result.resolved == {"stiff", "master", "shady"}
    assert not result.superseded                                 # line 1 still removes two plants
    assert run("include Exampla rigida", "exclude genus=Exampla").superseded == {1}


def test_later_quantity_lines_win_and_spacing_is_separate():
    result = run("weight little aster 3x", "spacing little aster 1x", "count little aster 5")
    assert result.quantities["little"].kind == "count" and result.spacing == {"little": 1.0}
    assert result.superseded == {1}
    assert not run("weight aster 2x", "weight little aster 3x").superseded


def test_a_line_naming_one_plant_turns_it_on():
    assert run("weight little aster 2x", "count stiff goldenrod 1", "include wood mint").enabled == {"little", "stiff", "shady"}
    assert not run("spacing little aster 1x", "exclude stiff goldenrod").enabled
    several = run("weight aster 2x")
    assert not several.enabled and set(several.quantities) == {"tall", "little"}
    assert several.notes == [(1, "'aster' matches 2 plants; it applies only to those you have enabled.")]
    # Only one of the two is left in the list
    assert run("weight aster 2x", unavailable={"tall": "too tall"}).enabled == {"little"}


def test_warnings_for_plants_not_in_the_list():
    result = run("count little aster 3", "exclude aster")
    assert [(d.line, d.problem, d.message) for d in result.diagnostics] == [
        (1, Problem.NOT_IN_LIST, "'little aster' is excluded by line 2.")]
    assert not result.quantities and not result.enabled
    for line in ("include wood mint", "weight wood mint 2x", "count wood mint 2", "spacing wood mint 1x"):
        result = run(line, unavailable={"shady": "needs shade"})
        assert result.diagnostics[0].message == "'wood mint' does not match this design: needs shade. To use it anyway, type: allow wood mint"
        assert "shady" not in result.resolved                    # include cannot bring it back
    mixed = run("exclude tall blue", "weight aster 2x", unavailable={"little": "too short"})
    assert mixed.diagnostics[0].message == "'aster' matches 2 plants, but none of them are in this design's list."


def test_a_superseded_line_gets_no_warning():
    result = run("count little aster 3", "count little aster 4", "exclude little aster")
    assert result.superseded == {1}
    assert [d.line for d in result.diagnostics] == [2]


def test_introduce_lets_in_a_plant_from_elsewhere():
    far = {"shady": NOT_LOCAL, "tall": NOT_LOCAL}
    result = run("introduce wood mint", "count wood mint 3", unavailable=far)
    assert result.resolved == EVERY - {"tall"} and result.enabled == {"shady"} and result.quantities["shady"].value == 3
    assert not result.diagnostics and not result.superseded
    assert result.notes == [(1, "'wood mint' is introduced here. It is not known to be native in the chosen counties.")]
    assert run("count wood mint 3", "Introduce wood mint", unavailable=far).quantities["shady"].value == 3     # any order
    local = run("introduce wood mint")
    assert local.enabled == {"shady"} and not local.notes


def test_introduce_a_group():
    far = {"little": NOT_LOCAL, "tall": NOT_LOCAL}
    result = run("introduce genus=Exampla", unavailable=far)
    assert result.resolved == EVERY and not result.enabled
    assert result.notes == [(1, "'genus=Exampla' introduces 2 plants not known to be native in the chosen counties. "
                                "Turn on the ones you want in the Plant Selector.")]


def test_introduce_and_allow_set_aside_different_reasons():
    both = {"shady": f"{NOT_LOCAL}; needs shade; too tall"}
    result = run("introduce wood mint", unavailable=both)
    assert "shady" not in result.resolved and result.unavailable == {"shady": "needs shade; too tall"} and not result.notes
    assert result.diagnostics[0].message == ("'wood mint' does not match this design: needs shade; too tall. "
                                             "To use it anyway, type: allow wood mint")
    result = run("allow wood mint", unavailable=both)
    assert "shady" not in result.resolved and result.unavailable == {"shady": NOT_LOCAL} and not result.notes
    assert result.diagnostics[0].message.endswith("type: introduce wood mint")
    result = run("count wood mint 2", "allow wood mint", "introduce wood mint", unavailable=both)       # any order
    assert result.enabled == {"shady"} and result.quantities["shady"].value == 2
    assert not result.diagnostics and not result.unavailable
    assert result.notes == [(2, "'wood mint' is allowed here. The database says it needs shade and is too tall."),
                            (3, "'wood mint' is introduced here. It is not known to be native in the chosen counties.")]


def test_allow_a_plant_that_suits_the_design_anyway():
    result = run("Allow wood mint")
    assert result.enabled == {"shady"} and not result.notes and not result.diagnostics


def test_allow_takes_one_plant_at_a_time():
    result = run("allow genus=Exampla", unavailable={"tall": "too tall"})
    (found,) = result.diagnostics
    assert found.problem == Problem.NOT_ONE_PLANT and found.severity == Severity.ERROR and (found.start, found.end) == (6, 19)
    assert found.message.startswith("allow works on one plant at a time, but 'genus=Exampla' matches ")
    assert "tall" not in result.resolved
    aster = run("allow aster").diagnostics[0].message
    assert "matches 2: " in aster and "Tall Blue Aster (Exampla alta)" in aster and "more" not in aster
    assert " more." in run("allow all").diagnostics[0].message


def test_exclude_removes_an_allowed_plant():
    result = run("exclude wood mint", "allow wood mint", unavailable={"shady": "needs shade"})
    assert "shady" not in result.resolved and "is excluded by line 1" in result.diagnostics[0].message


def test_exclude_removes_an_introduced_plant():
    for lines in (("introduce wood mint", "exclude wood mint"), ("exclude wood mint", "introduce wood mint")):
        result = run(*lines, unavailable={"shady": NOT_LOCAL})
        assert "shady" not in result.resolved and "is excluded by line" in result.diagnostics[0].message


@pytest.mark.parametrize("line", ["include Wood Mint", "count Wood Mint 2", "weight Wood Mint 2x"])
def test_the_warning_says_how_to_introduce_a_plant(line):
    result = run(line, unavailable={"shady": NOT_LOCAL})
    assert result.diagnostics[0].message == ("'Wood Mint' is not known to be native in the chosen counties. "
                                             "To use it anyway, type: introduce Wood Mint")
    assert "shady" not in result.resolved
    both = run(line, unavailable={"shady": f"{NOT_LOCAL}; needs shade"})
    assert both.diagnostics[0].message == (
        "'Wood Mint' is not known to be native in the chosen counties, and it does not match this design: needs shade. "
        "To use it anyway, type two lines: introduce Wood Mint and allow Wood Mint")
