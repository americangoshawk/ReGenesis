"""The Plant Selector, used the way a person would."""
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QColorDialog, QLabel
from test_ui_main_window import do
from test_ui_properties import wait_for

from regenesis.core.project_file import ProjectFileError, read_project
from regenesis.ui.selector import BLOOM, LOST, NAME, QUANTITY, ROW

CTRL, NONE = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.NoModifier


class User:
    """A project in county A with one 10 x 10 ft bed, which is selected. una and duo suit it; tria needs shade."""

    def __init__(self, window):
        self.window, self.panel, self.list, self.canvas = window, window.selector, window.selector.list, window.canvas
        self.doc = window.workspace.new_project()
        self.doc.set_location(45.5, -99.5, window.plans.planner.db)
        self.bed = self.doc.add_design(self.doc.project.id)
        self.select(self.bed)

    def select(self, node):
        self.window.workspace.select(self.doc, node)

    @property
    def design(self):
        return self.doc.project.find(self.bed)

    def rows(self):
        """What the list shows once all plants have places: name -> number."""
        wait_for(lambda: not self.window.plans.busy)
        model = self.panel.model
        return {model.index(i, NAME).data().split()[-1]: model.index(i, QUANTITY).data() for i in range(model.rowCount())}

    def index(self, name, column=NAME):
        model = self.panel.model
        return next(model.index(i, column) for i in range(model.rowCount()) if model.index(i, NAME).data().endswith(name))

    def click(self, name, modifiers=NONE):
        QTest.mouseClick(self.list.viewport(), Qt.MouseButton.LeftButton, modifiers, self.list.visualRect(self.index(name)).center())

    def key(self, key, modifiers=NONE):
        QTest.keyClick(self.list, key, modifiers)


@pytest.fixture
def user(window):
    return User(window)


def test_space_turns_plants_on_and_off(user):
    assert user.rows() == {"duo": "–", "una": "–"}
    user.click("una")
    assert user.rows()["una"] == "–"                    # a click only selects
    user.key(Qt.Key.Key_Space)
    assert int(user.rows()["una"]) > 5 and user.rows()["duo"] == "–" and user.doc.undo_label == "Enable Plant"
    user.click("duo", CTRL)
    user.key(Qt.Key.Key_Space)                          # one of the two is off, so both go on
    assert user.design.turned_on == {"una", "duo"} and len(user.list.selected_ids()) == 2
    user.key(Qt.Key.Key_Space)
    assert user.rows() == {"duo": "–", "una": "–"}
    do(user.window, "undo")
    assert user.design.turned_on == {"una", "duo"}
    user.click("una")
    user.key(Qt.Key.Key_Space)
    user.click("duo", CTRL)
    user.key(Qt.Key.Key_Space)                          # the first of the two is on already, the second is off
    assert user.design.turned_on == {"una", "duo"}


def test_auto_enable(user):
    user.key(Qt.Key.Key_T)
    assert user.panel.auto.isChecked()
    user.click("una")
    user.click("duo")
    user.click("una")
    assert user.design.turned_on == {"duo"}


def test_a_plant_the_macro_turns_on_can_be_turned_off(user):
    user.doc.set_macro(user.bed, "count una 3")
    assert user.rows() == {"duo": "–", "una": "3"}
    user.click("una")
    user.key(Qt.Key.Key_Space)
    assert user.rows()["una"] == "–" and user.design.turned_off == {"una"}


def test_enable_all_and_what_is_shown(user):
    user.panel.all_on.click()
    assert user.design.turned_on == {"una", "duo"}
    user.click("una")
    user.key(Qt.Key.Key_Space)
    user.panel.show_on.click()
    assert set(user.rows()) == {"una"}
    user.panel.show_off.click()
    assert user.rows() == {}
    other = user.doc.add_design(user.doc.project.id)    # each design keeps its own buttons
    user.select(other)
    assert user.panel.show_on.isChecked() and len(user.rows()) == 2
    user.select(user.bed)
    assert not user.panel.show_on.isChecked() and user.rows() == {}
    user.panel.show_on.click()
    user.panel.all_off.click()
    assert not user.design.turned_on


def test_a_plant_that_no_longer_matches(user):
    user.panel.all_on.click()
    user.doc.set_property(user.bed, "sun", "shade")
    model = user.panel.model
    assert list(user.rows()) == ["duo", "tria", LOST.split()[-1], "una"]
    lost = user.index("una").data(ROW)
    assert "needs full sun" in lost.reason and not model.index(2, NAME).flags() & Qt.ItemFlag.ItemIsSelectable
    user.click("una")
    user.key(Qt.Key.Key_Space)
    assert user.design.turned_on == {"duo"} and len(user.rows()) == 2


def test_finding(user):
    user.panel.show_off.click()
    user.panel.show_off.click()
    QTest.keyClicks(user.panel.find, "UNA")
    assert user.list.currentIndex().data().endswith("una") and user.panel.next.isEnabled()
    user.panel.only.click()
    assert list(user.rows()) == ["una"]
    user.list.setFocus()
    user.window._select_all()
    user.key(Qt.Key.Key_Space)
    assert user.design.turned_on == {"una"}
    user.key(Qt.Key.Key_Escape)
    assert user.panel.find.text() == "" and not user.panel.only.isChecked() and len(user.rows()) == 2
    QTest.keyClicks(user.panel.find, "exampla")         # both match
    first = user.list.currentIndex().row()
    user.key(Qt.Key.Key_F3)
    assert user.list.currentIndex().row() == 1 - first
    user.key(Qt.Key.Key_F3)
    assert user.list.currentIndex().row() == first


def test_copying_rows_does_not_touch_the_design(user):
    user.doc.set_macro(user.bed, "count una 3")
    user.rows()
    user.click("una")
    user.list.setFocus()
    do(user.window, "copy")
    assert QApplication.clipboard().text() == "Exampla una\tuna\t3"
    do(user.window, "cut")
    assert user.design and user.window.workspace.clipboard is None


def test_sorting_and_columns(user):
    user.doc.set_macro(user.bed, "count una 3\ncount duo 1")
    user.rows()
    user.panel._sort_by(QUANTITY)
    assert list(user.rows()) == ["duo", "una"]
    user.panel._sort_by(QUANTITY)
    assert list(user.rows()) == ["una", "duo"]
    user.panel.bloom.click()
    assert user.list.isColumnHidden(BLOOM)


def test_regions_and_projects_show_totals(user):
    user.doc.set_macro(user.bed, "count una 3")
    user.select(user.doc.duplicate(user.bed))
    user.select(user.doc.project.id)
    assert user.rows() == {"una": "6"} and not user.panel.all_on.isEnabled()
    user.click("una")
    user.key(Qt.Key.Key_Space)
    assert user.rows() == {"una": "6"}


def test_when_there_is_no_list(user):
    def why():
        return user.panel.hint.text() if user.panel.stack.currentIndex() else ""
    assert why() == ""
    user.doc.set_design_type(user.bed, "pathway")
    assert why() == "This design type has no plants."
    empty = user.window.workspace.new_project()
    assert why() == "No designs found in this node type."
    user.window.workspace.select(empty, empty.add_design(empty.project.id))
    assert "latitude" in why()
    for document in (empty, user.doc):
        user.window.workspace.close(document)
    assert why() == "Select a node in the Project Tree."


def test_the_menu(user):
    user.click("una")
    actions = {a.text(): a for a in user.panel.menu().actions() if a.text()}
    assert list(actions) == ["Enable", "Change Color...", "Reset Color", "View Plant Info...", "Choose Name...", "Modify Plant..."]
    actions["Enable"].trigger()
    assert user.design.turned_on == {"una"} and user.panel.menu().actions()[0].text() == "Disable"


def test_plants_are_drawn_in_the_bed(user):
    canvas = user.canvas
    assert not canvas._plants
    user.doc.set_macro(user.bed, "count una 3")
    user.rows()
    layout = user.window.plans.get(user.design).layout
    circles = [box for boxes in canvas._plants[user.bed]._groups.values() for box in boxes]
    assert len(circles) == 3 and circles[0].width() == 1            # as wide as the plant
    place = layout.plants[0].x, layout.plants[0].y
    assert canvas._plant_at(user.design, place) == "una (Exampla una)" and canvas._plant_at(user.design, (4.9, 4.9)) in (
        None, "una (Exampla una)")
    user.doc.shift(user.bed, 5, 0)                      # until the new places are known, nothing else may break
    canvas.viewport().grab()
    user.rows()
    moved = user.window.plans.get(user.design).layout.plants[0]
    assert (moved.x, moved.y) == pytest.approx((place[0] + 5, place[1]))
    user.doc.set_design_type(user.bed, "building")
    assert not canvas._plants


def test_changing_a_plants_color(user, monkeypatch):
    asked = []

    def choose(start, parent, title):
        asked.append((start.name().upper(), title))
        return QColor(answer)
    monkeypatch.setattr(QColorDialog, "getColor", choose)

    def pick(text):
        menu = user.panel.menu()
        action = next(a for a in menu.actions() if a.text() == text)
        assert action.isEnabled()
        action.trigger()
    user.click("una")
    user.key(Qt.Key.Key_Space)
    user.rows()
    before = set(user.canvas._plants[user.bed]._groups)
    answer = "#12AB34"
    pick("Change Color...")
    assert asked == [(*before, "Color of una")] and user.doc.project.colors == {"una": "#12ab34"}
    assert set(user.canvas._plants[user.bed]._groups) == {"#12ab34"}
    assert "You chose this color" in user.index("una", BLOOM).data(Qt.ItemDataRole.ToolTipRole)
    answer = ""                                         # Cancel
    pick("Change Color...")
    assert asked[-1][0] == "#12AB34" and user.doc.project.colors == {"una": "#12ab34"}
    pick("Reset Color")
    assert user.doc.project.colors == {} and set(user.canvas._plants[user.bed]._groups) == before
    assert not next(a for a in user.panel.menu().actions() if a.text() == "Reset Color").isEnabled()
    do(user.window, "undo")
    assert user.doc.project.colors == {"una": "#12ab34"}
    user.select(user.doc.project.id)                    # also from the combined list
    user.click("una")
    pick("Reset Color")
    assert user.doc.project.colors == {}


def test_a_chosen_color_is_saved(user, tmp_path):
    user.doc.set_plant_colors(["una"], "#12AB34")
    user.doc.path = tmp_path / "a.rgp"
    do(user.window, "save")
    assert read_project(user.doc.path)[0].colors == {"una": "#12ab34"}
    text = user.doc.path.read_text()
    user.doc.path.write_text(text.replace("#12ab34", "red"))
    with pytest.raises(ProjectFileError):
        read_project(user.doc.path)
    old = json.loads(text)
    del old["project"]["plant_colors"]                  # a file from before colors could be chosen
    user.doc.path.write_text(json.dumps(old))
    assert read_project(user.doc.path)[0].colors == {}


def test_a_plants_name_is_shown_beside_the_measurements(user):
    user.window.resize(1500, 900)
    labels = [w for w in user.window.statusBar().findChildren(QLabel)]
    user.canvas.status.emit("Una", "10 x 10 ft   |   x 1, y 1")
    QApplication.processEvents()
    hint, numbers = labels
    assert hint.alignment() & Qt.AlignmentFlag.AlignRight and hint.text().startswith("Una")
    assert 0 <= numbers.x() - (hint.x() + hint.width()) < 12
    width = numbers.width()
    user.canvas.status.emit("Una", "10 x 10 ft   |   x 1, y")
    QApplication.processEvents()
    assert numbers.width() == width                     # the name does not shake
