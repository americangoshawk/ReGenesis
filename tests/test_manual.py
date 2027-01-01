"""MANUAL.md must say what the app does: its commands, messages, menus, keys and numbers are checked here."""
import hashlib
import re
from pathlib import Path

import pytest

from regenesis.core.database import Database, Locality
from regenesis.core.databases import plants_file
from regenesis.core.document import Document
from regenesis.core.macro import evaluate
from regenesis.core.planner import Planner
from regenesis.core.project import Design, Project
from regenesis.core.shape_commands import COMMANDS, run_command
from regenesis.core.storage import Storage
from regenesis.ui.macro import TEMPLATES
from regenesis.ui.main_window import MANUAL, MainWindow

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "MANUAL.md").read_text(encoding="utf-8")
BLOCKS = re.findall(r"```regenesis\n(.*?)```", TEXT, flags=re.S)
# In the public copy the starter database is straight in the databases folder
STARTER = next((f for f in (ROOT / "databases" / "OpenStarter", ROOT / "databases")
                if (file := plants_file(f)) and file.parent == f), None)
needs_plants = pytest.mark.skipif(not STARTER, reason="the starter database is not on this computer")
MADISON = 43.07, -89.40


def section(title):
    return re.search(rf"^##+ {re.escape(title)}\n(.*?)(?=^##+ |\Z)", TEXT, flags=re.S | re.M)[1]


def rows(title):
    """The rows of a section's first table, without the heading."""
    lines = [line for line in section(title).split("\n") if line.startswith("|")]
    return [[cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]] for line in lines[2:]]


def typed(cell):
    return re.findall(r"`([^`]+)`", cell)


@pytest.fixture(scope="module")
def planner():
    return Planner(Database(STARTER, plants_file(STARTER)))


@pytest.fixture
def bed(planner):
    """The bed of "Your first garden", with the given commands and plants."""
    def make(macro="", on=()):
        ids = {p.common_name: i for i, p in planner.db.plants.items()}
        design = Design("Sunny Bed", ((-8, -4), (8, -4), (8, 4), (-8, 4)), macro=macro, overrides={"max_height_ft": 4.0},
                        turned_on=frozenset(ids[name] for name in on), seed=1)
        home = planner.db.home_county(*MADISON)
        project = Project(lat=MADISON[0], lng=MADISON[1], home_county=home.key, width=40, height=30, children=(design,))
        return planner.plan(project, design)
    return make


@needs_plants
def test_your_first_garden(planner, bed):
    home, text = planner.db.home_county(*MADISON), section("Your first garden")
    assert f'"{home.label}"' in text and f'"{len(bed().macro.resolved)} plants matched"' in text
    chosen = ["Foxglove Beardtongue", *re.findall(r"^- (.+)$", text, flags=re.M)]
    assert len(chosen) == 6

    def planned(macro):
        return {planner.db.plants[i].common_name: n for i, n in bed(macro, chosen).quantities.items()}
    assert planned("") == dict.fromkeys(chosen, 5)
    assert planned(BLOCKS[0]) == {**dict.fromkeys(chosen, 4), "Butterfly Milkweed": 8, "Little Bluestem": 5}
    blooming = set().union(*(planner.db.plants[i].flowering_months for i in bed(BLOCKS[0], chosen).quantities))
    assert blooming == set(range(5, 12))        # May to November, without a gap


@needs_plants
def test_numbers_of_plants(planner):
    home = planner.db.home_county(*MADISON)
    counts = [len(planner.db.native_to(planner.db.counties_in_reach(home, far, *MADISON))) for far in Locality]
    assert "starter database has {}, {} and {}.".format(*counts) in section("Location and native plants")
    assert f"has {len(planner.db.plants):,} native plants" in section("What ReGenesis can't do")


@needs_plants
@pytest.mark.parametrize("macro", BLOCKS)
def test_examples_work(bed, macro):
    result = bed(macro).macro
    assert not result.diagnostics, result.diagnostics
    assert len(result.commands) == len([line for line in macro.splitlines() if not line.startswith("#")])


@needs_plants
@pytest.mark.parametrize("example", [e for group in TEMPLATES.values() for e in group])
def test_templates_find_plants(planner, example):
    result = evaluate(example, planner.names, {})
    assert not result.diagnostics and result.commands[0].matches


@needs_plants
def test_tables_of_commands_and_names(bed):
    examples = [typed(row[2])[0] for row in rows("All commands")]
    assert len(examples) == 8 and not [d for e in examples for d in bed(e).macro.diagnostics if "excluded" not in d.message]
    for row in rows("Naming plants"):
        found = bed(f"exclude {typed(row[0])[0]}").macro
        assert not found.diagnostics and found.commands[0].matches, row


@needs_plants
@pytest.mark.parametrize(("command", "message"), [(typed(r[0])[0], r[1]) for r in rows("Mistakes")])
def test_messages(bed, command, message):
    assert [d.message for d in bed(command).macro.diagnostics] == [message]


def test_console_commands():
    table = rows("Exact sizes with the Console")
    assert {name for row in table for name in typed(row[0])} == {*COMMANDS, "help"}
    for row in table:
        document = Document(Project())
        node = document.add_design(document.project.id)
        assert run_command(typed(row[2])[0], document, getattr(node, "id", node), 0)


@pytest.fixture
def window(app, tmp_path):
    window = MainWindow(Storage(tmp_path / "home"))
    yield window
    window.close()


def test_menus_and_shortcuts(window):
    there = {f"{c.menu} > {c.text}": c for c in window.commands}
    named = {name.removesuffix("...") for name in re.findall(r"\*\*((?:File|Project|Plants|Edit|View|Help) > [^*]+)\*\*", TEXT)}
    assert len(named) > 12 and named <= there.keys(), named - there.keys()
    keys = {c.text: c.standard for c in window.commands}
    for typed_keys, name in rows("Keyboard shortcuts"):
        *held, key = typed_keys.replace("++", "+Plus").split("+")
        expected = [{"Cmd": "Ctrl", "Option": "Alt"}.get(h, h) for h in held] + [key]
        if name != "Redo":      # the manual says that it differs on Windows
            assert sorted(expected) == sorted(keys[name].split("+")), name


def test_links_and_pictures():
    titles = {re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-") for t in re.findall(r"^#+ (.+)$", TEXT, flags=re.M)}
    links = re.findall(r"\]\(([^)]+)\)", TEXT)
    assert len(links) > 25
    assert not [x for x in links if (x[1:] not in titles if x.startswith("#") else not (ROOT / x).is_file())]


def test_pdf_is_up_to_date_and_help_opens_it(window, monkeypatch):
    pictures = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", TEXT)
    mark = hashlib.sha256((ROOT / "MANUAL.md").read_bytes() + b"".join((ROOT / p).read_bytes() for p in pictures)).hexdigest()[:16]
    data = MANUAL.read_bytes()
    assert mark.encode() in data or mark.encode("utf-16-be") in data, "Run packaging/make_manual.py"
    opened = []
    monkeypatch.setattr("regenesis.ui.main_window.QDesktopServices.openUrl", lambda url: opened.append(Path(url.toLocalFile())) or True)
    window.actions_by_name["help"].trigger()
    assert opened == [MANUAL]
