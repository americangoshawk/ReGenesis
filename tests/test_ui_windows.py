"""Several windows, projects open elsewhere, crashes, the Console, and macro and name files."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QDesktopServices, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QMessageBox
from test_ui_main_window import do
from test_ui_selector import User as SelectorUser

from regenesis.core import locks
from regenesis.core.project_file import read_project
from regenesis.core.storage import Storage
from regenesis.ui.console import CONSOLE, LOG
from regenesis.ui.about import LICENSE, AboutWindow, LicenseWindow
from regenesis.ui.database_details import DatabaseDetails
from regenesis.ui.main_window import MainWindow
from regenesis.ui.settings import SettingsWindow

Button = QMessageBox.StandardButton


class User(SelectorUser):
    def __init__(self, window, monkeypatch, folder):
        super().__init__(window)
        self.folder, self.told, self.monkeypatch = folder, [], monkeypatch
        for kind in ("information", "warning"):
            monkeypatch.setattr(QMessageBox, kind, lambda *a: self.told.append(a[2]))

    def save(self, name="Smith.rgp"):
        assert self.window._write(self.doc, self.folder / name)
        return self.folder / name

    def pick(self, name):
        """What the next file dialog returns."""
        for kind in ("getOpenFileName", "getSaveFileName"):
            self.monkeypatch.setattr(QFileDialog, kind, lambda *a: (str(self.folder / name) if name else "", ""))
        return self.folder / name


@pytest.fixture
def user(window, monkeypatch, tmp_path):
    yield User(window, monkeypatch, tmp_path)
    for other in list(MainWindow.open_windows):
        if other is not window:
            other.ask_to_save = lambda name: Button.Discard
            other.close()


def test_a_second_window(user):
    do(user.window, "new_window")
    other = MainWindow.open_windows[-1]
    assert other is not user.window and not other.workspace.documents
    user.select(user.bed)
    user.window.workspace.clipboard = user.design
    document = other.workspace.new_project()
    do(other, "paste")                                  # copied in one window, pasted in the other
    assert [n.name for n, _ in document.project.walk()] == ["Design 1"]
    user.window.preferences.choose_name("una", "Uno")
    assert other.plans.planner is user.window.plans.planner and other.plans.planner.db.plants["una"].title == "Uno"
    other.ask_to_save = lambda name: Button.Discard
    assert other.close() and user.window.isVisible() and user.window.workspace.documents


def test_text_size_in_both_windows(user):
    from dataclasses import replace
    other, use = user.window.new_window(), user.window.preferences
    use.save(replace(use.now, font_size="Extra Large"))
    third = user.window.new_window()
    sizes = [w.macro.edit.font().pixelSize() for w in (user.window, other, third)]
    use.save(replace(use.now, font_size="Default"))
    assert sizes == [16, 16, 16] and other.macro.edit.font().pixelSize() == 12


# Locks

def test_a_project_is_locked_while_it_is_open(user):
    path = user.save()
    assert locks.read_lock(path)["window_id"] == user.window.workspace.window_id
    moved = user.save("Jones.rgp")
    assert locks.read_lock(path) is None and locks.read_lock(moved)
    do(user.window, "close")
    assert locks.read_lock(moved) is None


def open_read_only(user):
    path, other = user.save(), user.window.new_window()
    asked = []
    other.ask_read_only = lambda name, lock: asked.append(name) or True
    other.open_project(path)
    assert asked == ["Smith.rgp"]
    return path, other, other.workspace.document


def test_opening_it_twice(user):
    path, other = user.save(), user.window.new_window()
    other.ask_read_only = lambda name, lock: False
    other.open_project(path)
    assert not other.workspace.documents
    path, other, document = open_read_only(user)
    assert document.read_only and other.banner.isVisible() and not user.window.banner.isVisible()
    other.close()
    assert locks.read_lock(path)["window_id"] == user.window.workspace.window_id       # not taken away


def test_nothing_can_be_changed_when_read_only(user):
    path, other, document = open_read_only(user)
    before, bed = document.project, user.bed
    view = SelectorUser.__new__(SelectorUser)
    view.window, view.panel, view.list, view.canvas = other, other.selector, other.selector.list, other.canvas
    view.doc, view.bed = document, bed
    for node in (document.project.id, bed):
        other.workspace.select(document, node)
        for name in ("save", "rename", "rename_project", "new_region", "new_design", "duplicate", "delete", "clear", "include",
                     "move_label", "undo"):
            assert not other.actions_by_name[name].isEnabled(), name
        assert not other.properties.pages[type(document.project.find(node))].isEnabled()
    assert other.macro.edit.isReadOnly() and not other.macro.clear.isEnabled() and other.macro.exporting.isEnabled()
    view.click("una")
    view.key(Qt.Key.Key_Space)
    assert [a.text() for a in other.selector.menu().actions() if a.isEnabled() and a.text()] == [
        "View Plant Info...", "Choose Name...", "Modify Plant..."]      # those change the user's own files, not the project
    item = other.tree.item_for(document, bed)
    assert not item.flags() & (Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled)
    other.tree.setFocus()
    for name in ("cut", "paste"):
        other.workspace.clipboard = user.design
        do(other, name)
    corner = other.canvas.screen(document.project.find(bed).corners[0]).toPoint()
    for kind in (QTest.mousePress, QTest.mouseMove, QTest.mouseRelease):
        at = corner + (QPoint(0, 0) if kind is QTest.mousePress else QPoint(40, 40))
        kind(other.canvas.viewport(), *(() if kind is QTest.mouseMove else (Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)), at)
    other.console.commands.input.setText("dx 1")
    other.console.commands.run()
    assert "read-only" in other.console.commands.output.toPlainText()
    assert document.project is before and not document.modified
    assert other.actions_by_name["export_csv"].isEnabled() and other.actions_by_name["save_as"].isEnabled()


def test_saving_a_read_only_project_under_another_name(user):
    path, other, document = open_read_only(user)
    user.pick("Smith.rgp")
    do(other, "save_as")
    assert "open elsewhere" in user.told[-1] and document.read_only
    copy = user.pick("Mine.rgp")
    do(other, "save_as")
    assert not document.read_only and not other.banner.isVisible() and copy.exists()
    assert other.actions_by_name["new_design"].isEnabled() and locks.read_lock(path)["window_id"] == user.window.workspace.window_id


# Crashes and starting again

CRASH = """
import os, sys
sys.path[:0] = [{tests!r}, {root!r}]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from pathlib import Path
from PySide6.QtWidgets import QApplication
from regenesis.core.storage import Storage
from regenesis.ui.main_window import MainWindow
app = QApplication([])
window = MainWindow(Storage(Path({home!r})))
saved = window.workspace.new_project()
window._write(saved, Path({path!r}))
{change}
window.workspace.keep_copies()
os._exit(1)
"""


def crash(user, change):
    """Another ReGenesis stops suddenly while a project is open."""
    path = user.folder / "Crash.rgp"
    from pathlib import Path
    tests = Path(__file__).parent
    subprocess.run([sys.executable, "-c", CRASH.format(tests=str(tests), root=str(tests.parent), home=str(user.window.storage.folder),
                                                       path=str(path), change=change)], timeout=60, capture_output=True)
    assert path.exists() and locks.read_lock(path)
    return path


def test_after_a_crash(user):
    path = crash(user, "saved.add_design(saved.project.id)")
    asked, answers = [], ["cancel", "recover"]
    user.window.ask_recover = lambda name, copy: asked.append(copy) or answers.pop(0)
    user.window.open_project(path)
    assert not user.window.workspace.find(path)
    user.window.open_project(path)
    document = user.window.workspace.document
    assert document.path == path and len(document.project.children) == 1 and document.modified
    assert document.undo_label == "Recover Changes" and locks.read_lock(path)["window_id"] == user.window.workspace.window_id
    assert not read_project(path)[0].children           # the file itself is not touched
    user.window.workspace.close(document)
    user.window.open_project(path)                      # and it does not ask again
    assert len(asked) == 2 and not user.window.workspace.document.modified


def test_open_anyway_after_a_crash(user):
    path = crash(user, "saved.add_design(saved.project.id)")
    user.window.ask_recover = lambda name, copy: "open"
    user.window.open_project(path)
    assert not user.window.workspace.document.project.children
    assert not list((user.window.storage.folder / "recovery").glob("*"))


def test_a_crash_that_lost_nothing(user):
    path = crash(user, "")
    user.window.ask_recover = lambda name, copy: pytest.fail("nothing to ask")
    user.window.open_project(path)
    assert user.window.workspace.find(path) and not user.window.workspace.document.read_only


def test_a_new_project_comes_back_after_a_crash(user):
    crash(user, "new = window.workspace.new_project(); new.rename(new.project.id, 'Never Saved')")
    user.window.ask_recover = lambda name, copy: "open"
    user.window.restore_session()
    names = {d.project.name: d for d in user.window.workspace.documents}
    assert names["Never Saved"].modified and names["Never Saved"].path is None and "Never Saved" in user.window.statusBar().currentMessage()


def start_again(user):
    again = MainWindow(Storage(user.window.storage.folder))
    again.show()
    again.restore_session()
    return again


def test_projects_reopen(user):
    first = user.save("One.rgp")
    user.window.workspace.new_project()
    user.window._write(user.window.workspace.document, user.folder / "Two.rgp")
    user.window.open_project(first)
    other = user.window.new_window()
    other.workspace.new_project()
    other._write(other.workspace.document, user.folder / "Three.rgp")
    assert user.window.quit() and not MainWindow.open_windows
    again = start_again(user)
    windows = list(MainWindow.open_windows)
    assert [[d.path.name for d in w.workspace.documents] for w in windows] == [["One.rgp", "Two.rgp"], ["Three.rgp"]]
    assert again.workspace.document.path.name == "One.rgp"
    (user.folder / "Two.rgp").unlink()
    again.quit()
    again = start_again(user)
    assert "'Two.rgp', which was" in again.statusBar().currentMessage() and len(again.workspace.documents) == 1
    from dataclasses import replace
    again.preferences.save(replace(again.preferences.now, reopen_projects=False))
    again.quit()
    assert not start_again(user).workspace.documents


def test_canceling_quit_keeps_everything(user):
    path = user.save()
    user.doc.set_macro(user.bed, "count una 1")
    other = user.window.new_window()
    other.workspace.new_project().rename(other.workspace.document.project.id, "Unsaved")
    user.window.ask_to_save, other.ask_to_save = lambda name: Button.Discard, lambda name: Button.Cancel
    assert not user.window.quit() and user.window.isVisible() and other.isVisible()
    assert locks.read_lock(path) and json.loads((user.window.storage.folder / "session.json").read_text())[0]["projects"]



def reopened(user):
    entries = json.loads((user.window.storage.folder / "session.json").read_text())
    return [[Path(p).name for p in e["projects"]] for e in entries]


def test_what_is_remembered_when_windows_close(user):
    user.save("One.rgp")
    other = user.window.new_window()
    other.workspace.new_project()
    other._write(other.workspace.document, user.folder / "Two.rgp")
    assert reopened(user) == [["One.rgp"], ["Two.rgp"]]
    other.close()
    assert reopened(user) == [["One.rgp"]]
    user.window.workspace.new_project().add_region(user.window.workspace.document.project.id)
    user.pick("New.rgp")
    user.window.ask_to_save = lambda name: Button.Save          # saved for the first time while quitting
    assert user.window.quit() and reopened(user) == [["One.rgp", "New.rgp"]]


# The Console

def command(user, text):
    user.window.console.tabs.setCurrentIndex(CONSOLE)
    line = user.window.console.commands.input
    line.setFocus()
    QTest.keyClicks(line, text)
    QTest.keyClick(line, Qt.Key.Key_Return)
    return user.window.console.commands.output.toPlainText().split("\n")[-1].strip()


def test_typing_commands(user):
    before = user.design.corners
    assert command(user, "dx 3.5") == "Moved 'Design 1' by (3.5, 0) ft"
    assert user.design.corners == tuple((x + 3.5, y) for x, y in before)
    user.canvas.vertex = 2
    assert command(user, "dy 1") == "Moved the selected vertex by (0, 1) ft" and user.canvas.vertex == 2
    assert command(user, "dy 1").startswith("Moved the selected vertex")
    assert command(user, "nonsense").startswith("Unknown command: nonsense")
    line = user.window.console.commands.input
    for expected in ("nonsense", "dy 1", "dy 1", "dx 3.5", "dx 3.5"):
        QTest.keyClick(line, Qt.Key.Key_Up)
        assert line.text() == expected
    QTest.keyClick(line, Qt.Key.Key_Escape)
    assert line.text() == ""
    do(user.window, "undo")
    do(user.window, "undo")
    do(user.window, "undo")
    assert user.design.corners == before
    do(user.window, "bloom_viewer")
    assert "Click Edit" in command(user, "dx 1")


def test_an_error_does_not_interrupt_typing(user):
    command(user, "help")
    user.doc.set_macro(user.bed, "count una 5000")
    user.rows()
    tabs = user.window.console.tabs
    assert tabs.currentIndex() == CONSOLE and "(1)" in tabs.tabText(LOG)
    assert tabs.property("alert") == "error"


# Macro and name files

def test_templates(user):
    edit = user.window.macro.edit
    actions = {a.text(): a for a in user.window.macro.templates_menu().actions()}
    actions["exclude *"].trigger()
    actions["count prairie blazing star 5"].trigger()
    assert user.design.macro == "exclude *\ncount prairie blazing star 5" == edit.toPlainText()
    do(user.window, "undo")
    assert user.design.macro == "exclude *"


def test_exporting_and_importing_a_macro(user):
    macro, path = user.window.macro, user.pick("bed")
    macro.export_macro()
    assert "no commands" in user.told[-1]
    user.doc.set_macro(user.bed, "exclude *\ninclude una\ncount una 3")
    macro.export_macro()
    path = path.with_name("bed.rgmacro")
    assert path.read_text() == "exclude *\ninclude una\ncount una 3\n"
    cursor = macro.edit.textCursor()
    cursor.setPosition(12)
    cursor.setPosition(16, QTextCursor.MoveMode.KeepAnchor)     # part of the second line
    macro.edit.setTextCursor(cursor)
    macro.export_macro()
    assert path.read_text() == "include una\n"
    user.doc.set_macro(user.bed, "exclude duo")
    cursor = macro.edit.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.End)
    macro.edit.setTextCursor(cursor)
    user.pick("bed.rgmacro")
    macro.import_macro()
    assert user.design.macro == "exclude duo\ninclude una"
    do(user.window, "undo")
    assert user.design.macro == "exclude duo"
    path.write_bytes(b"\xff\x00")
    macro.import_macro()
    assert "not a macro" in user.told[-1] and user.design.macro == "exclude duo"


def test_exporting_a_database_and_using_it(user, monkeypatch):
    monkeypatch.setattr(type(user.window.macro), "ask_which", lambda self, matched, everything: matched)
    macro = user.window.macro
    user.doc.set_macro(user.bed, "exclude duo")
    path = user.pick("Sunny Plants")
    macro.export_database()
    assert "Browse" in user.told[-1]
    user.doc.set_database(str(path), None)
    assert set(user.window.plans.planner.db.plants) == {"una"}
    macro.export_database()
    assert "already exists" in user.told[-1]
    assert dict(DatabaseDetails(user.window.plans.planner.db).lines)["Plants"] == "1"


def test_database_details(user, monkeypatch):
    shown = []
    monkeypatch.setattr(DatabaseDetails, "exec", lambda self: shown.append(self))
    do(user.window, "project_settings")
    user.window.properties.pages[type(user.doc.project)].details.click()
    lines = dict(shown[0].lines)
    assert lines["Plants"] == "3" and lines["States covered"] == "1: XX" and lines["Counties"] == "3"
    assert not shown[0].missing.isVisibleTo(shown[0])


def test_taking_names_to_another_computer(user):
    names = user.window.preferences
    names.choose_name("una", "Uno")
    settings = SettingsWindow(names, user.window.commands, user.window)
    path = user.pick("names")
    settings.fields["export_names"].click()
    path = path.with_name("names.json")
    names.choose_name("una", "Mine")
    names.choose_name("duo", "Dos")
    settings = SettingsWindow(names, user.window.commands, user.window)
    user.pick("names.json")
    for answer, expected in ((None, "Mine"), (False, "Mine"), (True, "Uno")):
        settings.ask_which = lambda number: answer
        settings.fields["import_names"].click()
        assert settings.names["una"]["common"] == expected and settings.names["duo"]["common"] == "Dos"
    assert names.names["una"]["common"] == "Mine"       # not before OK
    settings.apply()
    assert names.names["una"]["common"] == "Uno"
    path.write_text("[]")
    settings.fields["import_names"].click()
    assert "no plant names" in user.told[-1]


# Menu items

def test_project_settings_info_and_deselect(user):
    do(user.window, "show_properties")
    do(user.window, "project_info")
    assert user.window.workspace.node is user.doc.project and user.window.properties.tabs.currentIndex() == 1
    assert user.window.panels["properties"].isVisible()
    do(user.window, "project_settings")
    assert user.window.properties.tabs.currentIndex() == 0
    user.select(user.bed)
    user.click("una")
    user.canvas.vertex = 1
    do(user.window, "deselect_all")
    assert not user.list.selected_ids() and user.canvas.vertex is None


def test_reporting_a_bug_only_opens_a_page(user, monkeypatch):
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", opened.append)
    do(user.window, "report")
    assert opened[0].toString().startswith("https://github.com/americangoshawk/ReGenesis/issues/new?body=")


def test_credits(user, monkeypatch):
    shown = []
    folder = user.window.plans.planner.db.folder
    (folder / "sources.json").write_text('{"sources": [{"name": "<b>Green</b> Nursery", "terms": "Ask first", "link": "javascript:alert(1)"}]}')
    monkeypatch.setattr(AboutWindow, "exec", lambda self: shown.append(self))
    monkeypatch.setattr(DatabaseDetails, "exec", lambda self: shown.append(self))
    do(user.window, "about")
    do(user.window, "project_settings")
    user.window.properties.pages[type(user.doc.project)].details.click()
    about, details = (w.credits for w in shown)
    for name in ("USDA PLANTS Database", "Royal Botanic Gardens, Kew", "CC BY 4.0"):
        assert name in about.toPlainText() and name not in details.toPlainText()
    for view in (about, details):
        assert "<b>Green</b> Nursery" in view.toPlainText() and "Ask first" in view.toPlainText()     # shown as it is written
        assert "javascript" not in view.toHtml() and view.openExternalLinks()
    assert 'href="https://plants.usda.gov"' in about.toHtml()


def test_about_without_a_database(app):
    assert "database in use" not in AboutWindow(None).credits.toPlainText()


def test_about_shows_the_licenses(app, monkeypatch):
    shown = []
    monkeypatch.setattr(LicenseWindow, "exec", lambda self: shown.append((self.windowTitle(), self.text.toPlainText())))
    window = AboutWindow(None)
    said = " ".join(label.text() for label in window.findChildren(QLabel))
    assert "GNU General Public License, version 3" in said and "no warranty" in said and "©" in said
    assert 'href="https://github.com/americangoshawk/ReGenesis"' in window.source.text() and window.source.openExternalLinks()
    window.license.click()
    window.others.click()
    (ours, gpl), (theirs, others) = shown
    assert ours != theirs and "GNU GENERAL PUBLIC LICENSE\n                       Version 3" in gpl and "END OF TERMS" in gpl
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in others
    assert "missing" in LicenseWindow("x", LICENSE.with_name("nothing.txt")).text.toPlainText()


def test_details_say_how_to_use_a_plant_without_a_range(user, monkeypatch):
    db = user.window.plans.planner.db
    for count, words in ((1, "1 plant is not listed"), (2, "2 plants are not listed"), (0, "Every plant has a known range")):
        monkeypatch.setattr(type(db), "plants_without_range", lambda self: list(self.plants.values())[:count])
        window = DatabaseDetails(db)
        said = " ".join(label.text() for label in window.findChildren(QLabel))
        assert words in said and ("introduce" in said and "Modify Plant" in said) == bool(count)
        assert window.missing.count() == count
