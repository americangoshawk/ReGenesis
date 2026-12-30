import json
import random

import pytest

from regenesis.core import project_file
from regenesis.core.database import Locality
from regenesis.core.document import Document
from regenesis.core.project import Design, Region
from regenesis.core.project_file import ProjectFileError

SQUARE = [(0, 0), (4, 0), (4, 4), (0, 4)]


@pytest.fixture
def doc():
    return Document()


@pytest.fixture
def yard(doc):
    """A project with Yard (holding Front and Back) and, outside it, Side. Returns their IDs."""
    ids = {"yard": doc.add_region(doc.project.id)}
    ids |= {"front": doc.add_design(ids["yard"]), "back": doc.add_design(ids["yard"]),
            "side": doc.add_design(doc.project.id)}
    for name, node_id in ids.items():
        doc.rename(node_id, name.title())
    return ids


def outline(doc, node=None):
    """The tree as nested names, for easy comparison."""
    return [(c.name, outline(doc, c)) if isinstance(c, Region) else c.name for c in (node or doc.project).children]


def node(doc, node_id):
    """Looks in the project as it is after node_id was worked out, which may have been an edit."""
    return doc.project.find(node_id)


def test_new_nodes(doc):
    region, design = doc.add_region(doc.project.id), doc.add_design(doc.project.id)
    inner = doc.add_design(region)
    assert outline(doc) == [("Region 1", ["Design 2"]), "Design 1"]
    assert doc.project.find(region).corners == ((-29, -19), (29, -19), (29, 19), (-29, 19))
    assert doc.project.find(design).corners == ((-5, -5), (5, -5), (5, 5), (-5, 5))
    second = doc.add_design(region)
    assert doc.project.find(second).corners[0] == (-3, -7)      # 2 ft right and down from the first
    assert doc.project.find(inner).seed != doc.project.find(second).seed
    doc.delete(design)
    assert node(doc, doc.add_design(region)).name == "Design 1"


def test_new_square_fits_a_small_parent_and_metric_projects(doc):
    region = doc.add_region(doc.project.id)
    doc.set_corners(region, [(10, 10), (16, 10), (16, 14), (10, 14)])
    assert node(doc, doc.add_design(region)).corners == ((11, 10), (15, 10), (15, 14), (11, 14))
    doc.set_units(metric=True)
    xs = [x for x, _ in node(doc, doc.add_design(doc.project.id)).corners]
    assert (max(xs) - min(xs)) * .3048 == pytest.approx(3)


def test_inheritance(doc, yard):
    value = doc.project.value
    doc.set_property(doc.project.id, "sun", "shade")
    assert value(yard["front"], "sun") == "full sun"            # value() read the earlier project
    value = lambda *a: doc.project.value(*a)
    assert value(yard["front"], "sun") == "shade"
    doc.set_property(yard["yard"], "sun", "part shade")
    doc.set_property(yard["front"], "soil_moisture", "Dry")
    assert (value(yard["front"], "sun"), value(yard["side"], "sun")) == ("part shade", "shade")
    assert (value(yard["front"], "soil_moisture"), value(yard["back"], "soil_moisture")) == ("Dry", "Medium")
    doc.inherit(yard["front"], "soil_moisture")
    assert value(yard["front"], "soil_moisture") == "Medium"
    doc.inherit(yard["front"], "sun", False)                     # keeps part shade from now on
    doc.set_property(yard["yard"], "sun", "full sun")
    assert (value(yard["front"], "sun"), value(yard["back"], "sun")) == ("part shade", "full sun")


def test_no_limit_can_override_a_limit(doc, yard):
    doc.set_property(yard["yard"], "max_height_ft", 4)
    doc.set_property(yard["front"], "max_height_ft", None)
    assert doc.project.value(yard["front"], "max_height_ft") is None
    assert doc.project.value(yard["back"], "max_height_ft") == 4


@pytest.mark.parametrize("name, value", [("sun", "Sunny"), ("spacing", 2.5), ("spacing", None), ("spacing", True),
                                         ("min_height_ft", None), ("min_height_ft", "1"), ("size", 3)])
def test_bad_properties_are_refused(doc, yard, name, value):
    with pytest.raises(ValueError):
        doc.set_property(yard["front"], name, value)


def test_moving(doc, yard):
    doc.move(yard["side"], yard["yard"], 1)
    assert outline(doc) == [("Yard", ["Front", "Side", "Back"])]
    doc.move(yard["back"], yard["yard"], 0)
    assert outline(doc) == [("Yard", ["Back", "Front", "Side"])]
    inner = doc.add_region(yard["yard"])
    for target in (yard["yard"], inner):
        with pytest.raises(ValueError):
            doc.move(yard["yard"], target)
    with pytest.raises(ValueError):
        doc.move(yard["front"], yard["side"])


def test_duplicate_and_paste(doc, yard):
    doc.set_macro(yard["front"], "count x 5")
    copy = node(doc, doc.duplicate(yard["yard"]))
    assert outline(doc) == [("Yard", ["Front", "Back"]), ("Yard 2", ["Front 2", "Back 2"]), "Side"]
    front, front2 = doc.project.find(yard["front"]), copy.children[0]
    assert front2.macro == front.macro and front2.id != front.id and front2.seed != front.seed
    assert front2.corners[0] == (front.corners[0][0] + 2, front.corners[0][1] - 2)
    side = doc.project.find(yard["side"])
    doc.paste(side, yard["yard"])
    doc.paste(side, yard["front"])                               # onto a design: just below it
    assert outline(doc)[0] == ("Yard", ["Front", "Side 3", "Back", "Side 2"])
    region = doc.project.find(yard["yard"])
    doc.paste(region, yard["yard"])                              # onto itself: beside, not inside
    assert [n[0] if isinstance(n, tuple) else n for n in outline(doc)] == ["Yard", "Yard 3", "Yard 2", "Side"]


def test_cut_and_paste_keeps_the_name(doc, yard):
    doc.paste(doc.cut(yard["side"]), yard["yard"])
    assert outline(doc) == [("Yard", ["Front", "Back", "Side"])]


def test_included(doc, yard):
    def counted(node=None):
        return [d.name for d in doc.project.designs(node)]
    assert counted() == ["Front", "Back", "Side"] and counted(yard["yard"]) == ["Front", "Back"]
    doc.set_included(yard["front"], False)
    doc.set_design_type(yard["side"], "building")
    assert counted() == ["Back"]
    doc.set_included(yard["yard"], False)
    assert counted() == counted(yard["yard"]) == []
    doc.set_included(yard["yard"], True)
    assert counted() == ["Back"]                                 # Front is still left out


def test_switching_plants(doc, yard):
    front = lambda: doc.project.find(yard["front"])
    doc.turn_plants(yard["front"], ["a", "b"], True)
    doc.turn_plants(yard["front"], ["a", "m"], False, macro_enabled={"m"})
    assert (front().turned_on, front().turned_off) == ({"b"}, {"m"})
    doc.turn_plants(yard["front"], ["m"], True)
    assert (front().turned_on, front().turned_off) == ({"b", "m"}, set())
    doc.clear_design(yard["front"])
    assert front().turned_on == front().turned_off == set() and front().macro == ""


def test_undo_labels_and_saved_state(doc, tmp_path):
    assert doc.undo_label is None and doc.redo_label is None and not doc.modified
    region = doc.add_region(doc.project.id)
    doc.rename(region, "  Yard ")
    assert doc.undo_label == "Rename Region" and doc.modified
    doc.save(tmp_path / "a.rgp")
    assert not doc.modified
    doc.undo()
    assert (doc.undo_label, doc.redo_label, doc.modified) == ("Add Region", "Rename Region", True)
    doc.redo()
    assert not doc.modified                                     # back at the saved state
    doc.undo()
    doc.add_design(region)
    assert doc.redo_label is None


def test_an_edit_after_several_undos_drops_everything_undone(doc, yard):
    for _ in range(4):
        doc.undo()
    doc.set_size(10, 10)
    assert doc.redo_label is None
    doc.undo()
    assert doc.redo_label == "Change Project Size"


def test_edits_that_change_nothing_are_not_undo_steps(doc, yard):
    label = doc.undo_label
    doc.rename(yard["side"], "Side")
    doc.rename(yard["side"], "   ")
    doc.set_property(doc.project.id, "sun", "full sun")
    doc.inherit(yard["front"], "sun")
    assert doc.undo_label == label and doc.redo_label is None
    assert doc.project.find(yard["side"]).name == "Side"


def test_typing_is_one_undo_step(doc, yard, tmp_path):
    macro = lambda: doc.project.find(yard["front"]).macro
    for text in ("c", "co", "cou"):
        doc.set_macro(yard["front"], text)
    doc.end_merge()                                             # a pause
    doc.set_macro(yard["front"], "coun")
    doc.save(tmp_path / "a.rgp")
    doc.set_macro(yard["front"], "count")
    doc.undo()
    assert macro() == "coun" and not doc.modified               # saving is also a pause
    doc.undo()
    assert macro() == "cou"
    doc.undo()
    assert macro() == ""


def test_reset_shape(doc, yard):
    for node, start in ((yard["yard"], (-29, -19)), (yard["side"], (-5, -5))):
        doc.set_corners(node, SQUARE)
        doc.reset_shape(node)
        assert doc.project.find(node).corners[0] == start
    with pytest.raises(ValueError):
        doc.set_corners(yard["side"], SQUARE[:2])


def random_edit(doc, rng):
    nodes = [n for n, _ in doc.project.walk()]
    parents = [doc.project.id, *(n.id for n in nodes if isinstance(n, Region))]
    if len(nodes) < 3 or rng.random() < .15:
        return rng.choice([doc.add_region, doc.add_design])(rng.choice(parents))
    node = rng.choice(nodes)
    design = rng.choice([n for n in nodes if isinstance(n, Design)] or [None])
    edits = [lambda: doc.rename(node.id, rng.choice("ABCDE")), lambda: doc.duplicate(node.id) if len(nodes) < 40 else None,
             lambda: doc.set_included(node.id, rng.random() < .5), lambda: doc.set_corners(node.id, SQUARE),
             lambda: doc.set_property(node.id, "spacing", rng.randint(10, 40) / 20),
             lambda: doc.set_property(node.id, "max_height_ft", rng.choice([None, 2, 4.0])),
             lambda: doc.inherit(node.id, rng.choice(["spacing", "sun"]), rng.random() < .5),
             lambda: doc.move(node.id, rng.choice(parents)), lambda: doc.delete(node.id),
             lambda: doc.set_size(rng.randint(5, 90), 30),
             lambda: doc.set_north(rng.choice([None, 0, 50.5, -45])), lambda: doc.set_locality(rng.choice(list(Locality)))]
    if design:
        edits += [lambda: doc.set_macro(design.id, f"count été {rng.random()}"),
                  lambda: doc.turn_plants(design.id, rng.sample("abcdef", 2), rng.random() < .6, {"a", "b"})]
    try:
        rng.choice(edits)()
    except ValueError as error:
        assert "into itself" in str(error)


@pytest.mark.parametrize("seed", range(6))
def test_random_edits_undo_redo_and_reopen_exactly(seed, tmp_path):
    rng, doc = random.Random(seed), Document()
    for _ in range(120):
        random_edit(doc, rng)
        doc.end_merge()
    states = [doc.project]
    while doc.undo_label:
        doc.undo()
        states.append(doc.project)
    assert len(states) > 60 and doc.project.children == () and not doc.modified
    for state in reversed(states[:-1]):
        doc.redo()
        assert doc.project == state
    doc.ui_state = {"zoom": 2}
    doc.save(tmp_path / "project.rgp")
    reopened = Document.open(tmp_path / "project.rgp")
    assert reopened.project == states[0] and reopened.ui_state == {"zoom": 2} and not reopened.modified


def test_files_from_before_the_north_angle_still_open(doc, tmp_path):
    path = tmp_path / "a.rgp"
    doc.set_north(30)
    doc.save(path)
    data = json.loads(path.read_text())
    assert data["project"].pop("north_angle") == 30
    path.write_text(json.dumps(data))
    assert Document.open(path).project.north is None


def test_a_failed_save_keeps_the_old_file(doc, yard, tmp_path, monkeypatch):
    path = tmp_path / "a.rgp"
    doc.save(path)
    before = path.read_text()
    doc.rename(yard["side"], "New name")

    def fail(*_):
        raise OSError("disk full")
    monkeypatch.setattr(project_file.os, "replace", fail)
    with pytest.raises(OSError):
        doc.save()
    assert path.read_text() == before and doc.modified
    assert [f.name for f in tmp_path.iterdir()] == ["a.rgp"]


def test_saving_needs_a_file_name_the_first_time(doc):
    with pytest.raises(ValueError):
        doc.save()


@pytest.mark.parametrize("change, message", [
    (lambda d: d.update(format="something else"), "is not a ReGenesis project"),
    (lambda d: d.update(format_version=99, saved_by="9.0"), r"newer version of ReGenesis \(9.0\)"),
    (lambda d: d["project"].pop("name"), "damaged"),
    (lambda d: d["project"].update(locality="nearby"), "damaged"),
    (lambda d: d["project"]["children"][0].update(corners_ft=[[0, 0]]), "damaged"),
    (lambda d: d["project"]["children"][0]["properties"].update(sun="Sunny"), "damaged"),
    (lambda d: d["project"]["children"][1].update(id=d["project"]["id"]), "damaged"),
    (lambda d: d["project"]["children"][1].update(design_type="pond"), "damaged"),
    (lambda d: d["project"]["children"].append(5), "damaged")])
def test_bad_files_are_explained(doc, yard, tmp_path, change, message):
    path = tmp_path / "a.rgp"
    doc.save(path)
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))
    with pytest.raises(ProjectFileError, match=message):
        Document.open(path)


def test_unreadable_files_are_explained(tmp_path):
    (tmp_path / "text.rgp").write_text("hello")
    (tmp_path / "binary.rgp").write_bytes(b"\xff\xfe\x00")
    for name, message in (("text", "damaged"), ("binary", "damaged"), ("missing", "could not be opened")):
        with pytest.raises(ProjectFileError, match=message):
            Document.open(tmp_path / f"{name}.rgp")


def test_database_choice_is_saved_and_undone(doc, tmp_path):
    doc.set_database("/some/where", None)
    doc.save(tmp_path / "a.rgp")
    assert Document.open(tmp_path / "a.rgp").project.database == "/some/where"
    assert doc.undo_label == "Change Database"
    doc.undo()
    assert doc.project.database is None


def test_files_from_before_databases_could_be_chosen_still_open(doc, tmp_path):
    doc.save(tmp_path / "a.rgp")
    data = json.loads((tmp_path / "a.rgp").read_text())
    del data["project"]["database"]
    (tmp_path / "a.rgp").write_text(json.dumps(data))
    assert Document.open(tmp_path / "a.rgp").project == doc.project
