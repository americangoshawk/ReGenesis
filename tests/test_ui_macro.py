"""The macro editor and the Log, used the way a person would."""
import json

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QTextCharFormat, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from test_ui_main_window import do
from test_ui_properties import wait_for
from test_ui_selector import User as SelectorUser

from regenesis.core.completion import offers

KEYS, CTRL, SHIFT = Qt.Key, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier


class User(SelectorUser):
    def __init__(self, window):
        super().__init__(window)
        self.macro, self.edit, self.log = window.macro, window.macro.edit, window.console
        self.edit.setFocus()

    def type(self, text):
        for i, line in enumerate(text.split("\n")):
            if i:
                QTest.keyClick(self.edit, KEYS.Key_Return)
            QTest.keyClicks(self.edit, line)

    def pause(self):
        """Wait until the text has been checked and its undo step has ended."""
        wait_for(lambda: not (self.macro._check.isActive() or self.macro._step.isActive() or self.window.plans.busy))

    def color(self, line, column):
        """The color of a character, and whether it is struck out or underlined."""
        block = self.edit.document().findBlockByNumber(line)
        look = next(QTextCharFormat(f.format) for f in block.layout().formats() if f.start <= column < f.start + f.length)
        return look.foreground().color().name(), look.fontStrikeOut(), look.underlineStyle() != look.UnderlineStyle.NoUnderline

    def messages(self):
        return [self.log.log.item(i).text().split("  ", 1)[1] for i in range(self.log.log.count())]


@pytest.fixture
def user(window):
    return User(window)


def test_typing_changes_the_design_and_the_plants(user):
    user.type("count una 3")
    assert user.design.macro == ""                      # not at every letter
    user.pause()
    assert user.design.macro == "count una 3" and user.rows() == {"duo": "–", "una": "3"}
    assert user.macro.count.text() == "2 plants matched" and "Valid" in user.macro.state.text()


def test_typing_is_undone_with_everything_else(user):
    user.type("count una 3")
    user.pause()
    user.type("\nexclude duo")
    user.pause()
    QTest.keyClick(user.edit, KEYS.Key_Z, CTRL)
    assert user.edit.toPlainText() == user.design.macro == "count una 3"
    user.type("4")
    do(user.window, "undo")                             # before the pause is over
    assert user.edit.toPlainText() == "count una 3"
    user.macro.undo.click()
    assert user.edit.toPlainText() == "" and not user.macro.undo.isEnabled()        # the step before was not typing
    user.macro.redo.click()
    assert user.edit.toPlainText() == "count una 3"


def test_each_design_has_its_own_text(user):
    user.type("count una 3")
    other = user.doc.add_design(user.doc.project.id)
    user.select(other)                                  # without waiting
    assert user.design.macro == "count una 3" and user.edit.toPlainText() == ""
    assert user.doc.project.find(other).macro == ""
    user.select(user.doc.project.id)
    assert user.macro.stack.currentIndex() == 1 and "Select a design" in user.macro.hint.text()
    user.select(user.bed)
    assert user.edit.toPlainText() == "count una 3"


def test_saving_includes_what_was_just_typed(user, tmp_path):
    user.doc.path = tmp_path / "a.rgp"
    user.type("count una 3")
    do(user.window, "save")
    assert "count una 3" in (tmp_path / "a.rgp").read_text()


def test_colors_and_problems(user):
    user.type("exclude genus=Exampla\ninclude una\ncoutn duo 3\nweight zzyzx 2x\n# note\ncount una 2\ncount una 4")
    assert user.color(0, 0)[0] == "#a80000" and user.color(1, 0)[0] == "#0057d8" and user.color(1, 9)[0] == "#8a5a2b"
    assert user.color(0, 9)[0] == "#036666" and user.color(4, 3)[0] == "#2e7d32"
    user.pause()
    assert user.color(2, 0)[2] and user.color(3, 8)[2] and not user.color(1, 0)[2]
    assert user.color(5, 0)[1] and not user.color(6, 0)[1]              # overridden by the line after it
    assert "Did you mean 'count'" in user.edit.explain(2, 2) and "No plants matching" in user.edit.explain(3, 9)
    assert "1 error" in user.macro.state.text()
    user.macro.overridden.click()
    assert not user.edit.document().findBlockByNumber(5).isVisible() and user.edit.document().findBlockByNumber(6).isVisible()
    user.macro.overridden.click()
    assert user.edit.document().findBlockByNumber(5).isVisible()


def test_marks_do_not_stay_on_a_line_that_changed(user):
    user.type("coutn una 3")
    user.pause()
    assert user.edit.explain(0, 1)
    user.type("0")
    assert not user.edit.explain(0, 1)


def test_offers(user):
    user.type("count u")
    assert user.edit.popup.isHidden()                   # after two letters
    user.type("n")
    assert user.edit.popup.item(0).text() == "Exampla una (una)"
    QTest.keyClick(user.edit, KEYS.Key_Down)
    QTest.keyClick(user.edit, KEYS.Key_Return)
    assert user.edit.toPlainText() == "count una" and user.edit.popup.isHidden()
    user.type(" 2\nweight ex")
    assert user.edit.popup.count() == 3
    QTest.keyClick(user.edit, KEYS.Key_Return)          # nothing was chosen, so this is just a new line
    assert user.edit.toPlainText() == "count una 2\nweight ex\n"
    user.type("weight ex")
    QTest.keyClick(user.edit, KEYS.Key_Escape)
    assert user.edit.popup.isHidden()
    user.type("a")
    QTest.keyClick(user.edit, KEYS.Key_Tab)
    assert user.edit.toPlainText().endswith("weight duo") or user.edit.toPlainText().endswith("weight Exampla duo")


def test_what_is_offered(user):
    planner = user.window.plans.planner

    def offered(line, column=None, listed=frozenset()):
        found = offers(line, len(line) if column is None else column, planner.names, planner.db.plants, listed)
        return [(o.insert, o.start) for o in found]
    assert offered("  count  tr") == [("tria", 9)]
    assert offered("weight exam", listed={"tria"})[0] == ("Exampla tria", 7)        # those in the list come first
    for line in ("tr", "blah tr", "count una", "count una 3", "exclude genus=Ex", "exclude ex*", "exclude all", "# add un"):
        assert offered(line) == [], line
    assert offered("count un 3", 8) == []               # not at the end of the name


def test_comments(user):
    user.type("count una 1\ncount duo 2\ncount duo 3")
    cursor = user.edit.textCursor()
    cursor.setPosition(0)
    cursor.setPosition(len("count una 1\ncount duo 2\n"), QTextCursor.MoveMode.KeepAnchor)
    user.edit.setTextCursor(cursor)
    QTest.keyClick(user.edit, KEYS.Key_Slash, CTRL)
    assert user.edit.toPlainText() == "# count una 1\n# count duo 2\ncount duo 3"
    user.macro.uncomment.click()
    assert user.edit.toPlainText() == "count una 1\ncount duo 2\ncount duo 3"


def test_find_in_commands(user):
    user.type("count una 1\ncount duo 2")
    do(user.window, "find")
    QTest.keyClicks(user.macro.find, "COUNT")
    assert user.macro.matches.text() == "Match 1 of 2"
    QTest.keyClick(user.macro.find, KEYS.Key_F3)
    assert user.macro.matches.text() == "Match 2 of 2" and user.edit.textCursor().blockNumber() == 1
    QTest.keyClick(user.macro.find, KEYS.Key_F3)
    assert user.macro.matches.text() == "Match 1 of 2"
    QTest.keyClick(user.macro.find, KEYS.Key_Escape)
    assert user.macro.find_bar.isHidden() and not user.edit.found and user.edit.hasFocus()
    user.list.setFocus()
    do(user.window, "find")
    assert user.panel.find.hasFocus()


def test_validate_and_clear(user, monkeypatch):
    said = []
    for kind in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, kind, lambda parent, title, text: said.append(text))
    user.type("count una 3")
    do(user.window, "validate")
    assert said.pop() == "No problems found. 2 plants match."
    user.type("\ncount duo x")
    do(user.window, "validate")
    assert said.pop().startswith("Line 2: Count requires a whole number.") and user.edit.textCursor().blockNumber() == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    user.macro.clear.click()
    assert user.design.macro == ""
    do(user.window, "undo")
    assert user.design.macro == "count una 3\ncount duo x"


# The Log

def test_an_error_is_shown_until_it_is_solved(user):
    user.window.panels["console"].hide()
    user.log.tabs.setCurrentIndex(0)
    user.doc.set_corners(user.bed, ((0, 0), (3, 0), (3, 3), (0, 3)))        # small, so that giving up is quick
    user.type("count una 30")
    user.pause()
    (message,) = user.messages()
    assert message.startswith("Design 1: Could not fit all count plants: una") and user.log.tabs.tabText(1) == "Log (1)"
    assert not user.window.panels["console"].isHidden() and user.log.tabs.currentIndex() == 1
    assert int(user.rows()["una"]) < 30
    user.doc.set_macro(user.bed, "count una 3")
    user.pause()
    assert user.messages() == [] and user.log.tabs.tabText(1) == "Log"


def test_names_of_the_console_tabs_are_not_cut_off(user):
    tabs, pond = user.log.tabs, user.doc.add_design(user.doc.project.id)
    user.doc.set_design_type(pond, "water")
    user.doc.set_corners(pond, ((-5, -5), (5, -5), (5, 5), (-5, 5)))
    for macro, name in (("", "Log"), ("count una 2", "Log (1)")):       # plants in a bed that overlaps the pond
        user.doc.set_macro(user.bed, macro)
        user.pause()
        assert tabs.tabText(1) == name
        for i in (0, 1, 2):
            tabs.setCurrentIndex(i)
            QApplication.processEvents()
            assert tabs.width() >= tabs.sizeHint().width(), (name, i)


def test_overlap_warning_colors_the_log_tab_until_it_is_opened(user):
    tabs, pond = user.log.tabs, user.doc.add_design(user.doc.project.id)
    user.doc.set_design_type(pond, "water")
    user.doc.rename(pond, "Pond")
    user.doc.set_corners(pond, ((-5, -5), (5, -5), (5, 5), (-5, 5)))
    tabs.setCurrentIndex(0)
    user.pause()
    assert user.messages() == [] and not tabs.property("alert")         # no plants yet

    def background():
        return tabs.grab().toImage().pixelColor(tabs.tabRect(1).topLeft() * tabs.devicePixelRatio() + QPoint(4, 4)).name()
    plain = background()
    user.doc.set_macro(user.bed, "count una 2")
    user.pause()
    assert user.messages() == ["Design 1 overlaps Pond by about 100 sq ft. Plants are still placed there."]
    assert (tabs.currentIndex(), tabs.tabText(1), tabs.property("alert")) == (0, "Log (1)", "warning")
    assert background() == "#ffe2a8"
    tabs.setCurrentIndex(1)
    assert not tabs.property("alert") and tabs.tabText(1) == "Log (1)"
    tabs.setCurrentIndex(2)
    user.doc.set_macro(user.bed, "count una 3")         # the same warning is not new
    user.pause()
    assert not tabs.property("alert") and background() == plain
    user.doc.set_corners(user.bed, ((0, 0), (10, 0), (10, 10), (0, 10)))
    user.pause()
    assert "about 25 sq ft" in user.messages()[0] and len(user.messages()) == 1 and tabs.property("alert") == "warning"
    user.doc.set_corners(user.bed, ((20, 0), (30, 0), (30, 10), (20, 10)))      # solved without a look at the Log
    user.pause()
    assert user.messages() == [] and tabs.tabText(1) == "Log" and not tabs.property("alert")


def test_introducing_a_plant_from_elsewhere(user):
    folder = user.window.plans.planner.db.folder
    file = folder / "plant_locations" / "XX_locations.json"
    natives = json.loads(file.read_text())
    natives["una"]["native_jurisdictions"] = ["XX_C"]       # two counties away
    file.write_text(json.dumps(natives))
    user.window.plans.planner.db._natives.clear()
    user.window.plans.planner._plans.clear()
    user.type("include una")
    user.pause()
    assert user.rows() == {"duo": "–"} and "type: introduce una" in user.edit.explain(0, 9)
    user.edit.selectAll()
    user.type("introduce una")
    user.pause()
    assert int(user.rows()["una"]) > 5 and user.edit.explain(0, 11) == ""
    assert user.color(0, 0)[0] == "#0057d8"
    assert user.messages() == ["Design 1, line 1: 'una' is introduced here. "
                               "It is not known to be native in the chosen counties."]
    assert user.log.tabs.tabText(1) == "Log"


def test_warnings_and_notes(user):
    user.type("weight exampla 2x")
    user.pause()
    assert user.messages() == ["Design 1, line 1: 'exampla' matches 2 plants; it applies only to those you have enabled."]
    assert user.log.tabs.tabText(1) == "Log"            # not a problem, so it is not counted
    user.panel.all_on.click()
    user.doc.set_property(user.bed, "sun", "shade")
    user.pause()
    assert "Design 1: 1 chosen plant no longer matches." in user.messages()
    other = user.doc.add_design(user.doc.project.id)
    user.select(other)
    item = next(user.log.log.item(i) for i in range(user.log.log.count()) if "no longer" in user.log.log.item(i).text())
    user.log.log.itemClicked.emit(item)
    assert user.window.workspace.selected_id == user.bed
    user.doc.set_corners(user.bed, ((0, 0), (40, 0), (40, 40), (0, 40)))
    user.pause()
    assert any("larger than 1,000 sq ft" in m for m in user.messages())
    user.window.workspace.new_project()
    assert user.messages() == []


def test_water_designs_take_plants(user):
    """The macro editor, the Plant Selector and the canvas work as they do for a bed."""
    user.doc.set_design_type(user.bed, "water")
    user.doc.set_macro(user.bed, "count una 2\ninclude duo")
    user.pause()
    assert set(user.rows()) == {"una"} and user.rows()["una"] == "2"
    assert len(user.window.plans.get(user.doc.project.find(user.bed)).layout.plants) == 2
