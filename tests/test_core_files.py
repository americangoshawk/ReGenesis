"""Locks, recovery copies, console commands, and files for taking work elsewhere."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest

from regenesis.core import locks
from regenesis.core.database import Database
from regenesis.core.document import Document
from regenesis.core.exchange import (ExchangeError, export_database, read_macro, read_names_file, write_macro,
                                     write_names_file)
from regenesis.core.recovery import Recovery, left_behind
from regenesis.core.shape_commands import CommandError, run_command


@pytest.fixture(autouse=True)
def windows():
    locks.open_windows.update({"one", "two"})
    yield
    locks.open_windows.difference_update({"one", "two"})


# Locks

def test_only_one_window_has_the_project(tmp_path):
    path = tmp_path / "Smith.rgp"
    assert locks.take(path, "one") and (tmp_path / "Smith.rgp.lock").exists()
    assert set(locks.read_lock(path)) == {"pid", "user", "hostname", "timestamp", "window_id", "regenesis_version"}
    assert not locks.take(path, "two") and locks.holder(path, "two") and not locks.holder(path, "one")
    locks.release(path, "two")
    assert locks.read_lock(path)["window_id"] == "one"
    locks.release(path, "one")
    assert locks.read_lock(path) is None and locks.take(path, "two")


def lock(path, **changes):
    info = locks.owner("gone") | changes
    locks.lock_file(path).write_text(json.dumps(info))
    return info


def ago(hours):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


def test_locks_left_behind(tmp_path):
    path = tmp_path / "a.rgp"
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    running = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert not locks.is_active(lock(path))                              # this app, but a window that is gone
        assert not locks.is_active(lock(path, pid=ended.pid))
        assert locks.is_active(lock(path, pid=running.pid))
        assert not locks.take(path, "one")
        assert not locks.is_active(lock(path, pid=running.pid, timestamp=ago(1)))    # the number belongs to a newer program
    finally:
        running.kill()
    assert locks.is_active(lock(path, hostname="other", timestamp=ago(23)))
    assert not locks.is_active(lock(path, hostname="other", timestamp=ago(25)))
    assert locks.take(path, "one") and locks.read_lock(path)["window_id"] == "one"


@pytest.mark.parametrize("text", ["", "[]", "{", '{"pid": "x", "timestamp": 5, "hostname": 1}'])
def test_a_damaged_lock_does_not_keep_anyone_out(tmp_path, text):
    path = tmp_path / "a.rgp"
    locks.lock_file(path).write_text(text)
    assert not locks.holder(path, "one") and locks.take(path, "one")


def test_where_no_lock_can_be_written(tmp_path):
    assert locks.take(tmp_path / "missing" / "a.rgp", "one")


# Recovery

def test_copies_of_unsaved_work(tmp_path):
    document, copies = Document(), Recovery(tmp_path / "copies", "one")
    copies.keep(document)
    assert not (tmp_path / "copies").exists()                   # nothing to lose yet
    document.add_design(document.project.id)
    copies.keep(document)
    assert left_behind(copies.folder) == []                     # its window is still open
    locks.open_windows.discard("one")
    (copy,) = left_behind(copies.folder)
    assert copy.project == document.project and copy.path is None and "recovery" not in copy.ui_state
    document.save(tmp_path / "a.rgp")
    copies.keep(document)
    assert left_behind(copies.folder) == []
    again = Document.unsaved(copy.project, copy.ui_state)
    assert again.modified and again.undo_label is None


def test_damaged_copies_are_passed_over(tmp_path):
    (tmp_path / "x.rgp").write_text("{")
    assert left_behind(tmp_path) == [] and (tmp_path / "x.rgp").exists()


def test_a_read_only_project_does_not_change():
    document = Document()
    document.read_only = True
    document.add_design(document.project.id)
    document.rename(document.project.id, "x")
    assert not document.project.children and document.project.name != "x" and not document.modified


# Console commands

class Bed:
    """A 4 x 2 ft design with its corner on the origin, inside a region."""

    def __init__(self):
        self.doc = Document()
        self.yard = self.doc.add_region(self.doc.project.id)
        self.id = self.doc.add_design(self.yard)
        self.doc.set_corners(self.id, ((0, 0), (4, 0), (4, 2), (0, 2)))

    def run(self, line, vertex=None, node=None):
        return run_command(line, self.doc, node or self.id, vertex)

    @property
    def corners(self):
        return self.doc.project.find(self.id).corners


@pytest.mark.parametrize("line,vertex,corners,reply", [
    ("dx 3.5", None, ((3.5, 0), (7.5, 0), (7.5, 2), (3.5, 2)), "Moved 'Design 1' by (3.5, 0) ft"),
    ("dy -2", 2, ((0, 0), (4, 0), (4, 0), (0, 2)), "Moved the selected vertex by (0, -2) ft"),
    ("dxy 2,3", None, ((2, 3), (6, 3), (6, 5), (2, 5)), "Moved 'Design 1' by (2, 3) ft"),
    ("DXY 2 , 3", None, ((2, 3), (6, 3), (6, 5), (2, 5)), "Moved 'Design 1' by (2, 3) ft"),
    ("x 5", 1, ((0, 0), (5, 0), (4, 2), (0, 2)), "Moved the selected vertex to (5, 0) ft"),
    ("y -1.5", 1, ((0, 0), (4, -1.5), (4, 2), (0, 2)), "Moved the selected vertex to (4, -1.5) ft"),
    ("xy 2 4", 3, ((0, 0), (4, 0), (4, 2), (2, 4)), "Moved the selected vertex to (2, 4) ft"),
    ("dxy 2 3", 2, ((0, 0), (4, 0), (6, 5), (0, 2)), "Moved the selected vertex by (2, 3) ft"),
    ("del", 1, ((0, 0), (4, 2), (0, 2)), "Deleted the selected vertex"),
    ("rot 90", 1, ((1, 3), (1, -1), (3, -1), (3, 3)), "Rotated 'Design 1' 90° clockwise"),
    ("rot -90", None, ((3, -1), (3, 3), (1, 3), (1, -1)), "Rotated 'Design 1' 90° counter-clockwise"),
    ("fliph", None, ((4, 0), (0, 0), (0, 2), (4, 2)), "Mirrored 'Design 1' left to right"),
    ("flipv", None, ((0, 2), (4, 2), (4, 0), (0, 0)), "Mirrored 'Design 1' top to bottom")])
def test_console_commands(line, vertex, corners, reply):
    bed = Bed()
    before = bed.corners
    assert bed.run(line, vertex) == reply and bed.corners == corners
    bed.doc.undo()
    assert bed.corners == before


def test_a_triangle_keeps_its_vertices():
    bed = Bed()
    bed.run("del", 0)
    with pytest.raises(CommandError, match="at least three"):
        bed.run("del", 0)
    assert len(bed.corners) == 3


@pytest.mark.parametrize("line,problem", [
    ("jump 3", "Unknown command: jump. Type help for a list of commands."), ("dx", "Type it like this: dx <distance>"),
    ("dx three", "Invalid argument: expected a number."), ("dx nan", "Invalid argument"), ("dx 1e99", "Invalid argument"),
    ("dx 3 5", "Type it like this"), ("dxy 3", "Type it like this: dxy <x> <y>"), ("dxy 1 2 3", "Type it like this"),
    ("del", "No vertex selected"), ("del 1", "Type it like this: del"), ("fliph 2", "Type it like this: fliph"),
    ("x 5", "No vertex selected. Click a vertex handle on the canvas first.")])
def test_console_mistakes(line, problem):
    bed = Bed()
    before = bed.doc.project
    with pytest.raises(CommandError, match=problem.replace("(", r"\(").replace("?", r"\?")):
        bed.run(line)
    assert bed.doc.project is before


def test_console_on_other_things():
    bed = Bed()
    with pytest.raises(CommandError, match="Select a region or design"):
        bed.run("dx 1", node=bed.doc.project.id)
    assert "rot <degrees>" in bed.run("help")
    bed.doc.set_units(metric=True)
    assert bed.run("x 1", 1).endswith("(1, 0) m") and bed.corners[1][0] == pytest.approx(3.28084)
    assert bed.run("dy 1").endswith("(0, 1) m") and bed.corners[0] == (0, pytest.approx(3.28084))
    bed.doc.read_only = True
    with pytest.raises(CommandError, match="read-only"):
        bed.run("dx 1")


def test_a_region_takes_its_designs_along():
    bed = Bed()
    bed.doc.set_label(bed.id, (4, 2))
    before = bed.doc.project
    bed.run("fliph", node=bed.yard)                         # the region is centered on the origin
    assert bed.corners == ((0, 0), (-4, 0), (-4, 2), (0, 2)) and bed.doc.project.find(bed.id).label == (-4, 2)
    bed.run("fliph", node=bed.yard)
    for _ in range(4):
        bed.run("rot 90", node=bed.yard)
    assert bed.doc.project == before


# Files

def test_macro_files(tmp_path):
    path = tmp_path / "a.rgmacro"
    write_macro(path, "exclude *\ncount una 3\n\n")
    assert path.read_text() == "exclude *\ncount una 3\n" and read_macro(path) == "exclude *\ncount una 3"
    path.write_bytes(b"\xef\xbb\xbfexclude *\r\ncount una 3\r\n")
    assert read_macro(path) == "exclude *\ncount una 3"
    for bad in (b"\xff\xfe\x00", b"a\0b", b"x" * 1_000_001):
        path.write_bytes(bad)
        with pytest.raises(ExchangeError):
            read_macro(path)
    with pytest.raises(ExchangeError, match="could not be opened"):
        read_macro(tmp_path / "missing")


def test_names_files(tmp_path):
    path, names = tmp_path / "names.json", {"una": {"common": "Größe"}, "other": {"scientific": "X y"}}
    from conftest import small_database
    write_names_file(path, names, Database(small_database(tmp_path / "db")).plants)
    assert read_names_file(path) == names and "Exampla una" in path.read_text(encoding="utf-8")
    path.write_text(json.dumps(names))                      # the app's own file, copied from another computer
    assert read_names_file(path) == names
    for bad in ("[]", "{}", "x", '{"format": "ReGenesis plant names"}', '{"format": "ReGenesis project", "project": {}}'):
        path.write_text(bad)
        with pytest.raises(ExchangeError):
            read_names_file(path)


def test_exporting_a_database(tmp_path):
    from conftest import small_database

    from regenesis.core.databases import plants_file
    db = Database(small_database(tmp_path / "db"))
    export_database(db, {"una", "tria"}, tmp_path / "small")
    small = Database(tmp_path / "small", plants_file(tmp_path / "small"))
    assert set(small.plants) == {"una", "tria"} == small.native_to(["XX_A"])
    assert small.home_county(45.5, -99.5).key == "XX_A" and dict(small.details())["Plants"] == "2"
    with pytest.raises(OSError):
        export_database(db, {"duo"}, tmp_path / "small")
    assert set(Database(tmp_path / "small").plants) == {"una", "tria"}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["db", "small"]
