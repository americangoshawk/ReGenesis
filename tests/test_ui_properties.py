"""The Properties panel, used the way a person would."""
import time

import pytest
from conftest import small_database
from PySide6.QtCore import QEventLoop, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from regenesis.core.database import Locality
from regenesis.core.project import Design, Project, Region
from regenesis.ui.fields import TYPING_PAUSE_MS
from regenesis.ui.properties import height_label


def wait(ms):
    """Unlike QTest.qWait, this lets background calculations run."""
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_for(check, seconds=30):
    end = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < end, "this never happened"
        wait(10)


class User:
    def __init__(self, window):
        self.window, self.panel = window, window.properties
        self.doc = window.workspace.new_project()
        self.root = self.doc.project.id
        self.yard = self.doc.add_region(self.root)
        self.bed = self.doc.add_design(self.yard)
        self.doc.rename(self.yard, "Yard")
        self.select(self.root)

    @property
    def project(self):
        return self.doc.project

    @property
    def page(self):
        return self.panel.pages[type(self.window.workspace.node)]

    def select(self, node_id):
        self.window.workspace.select(self.doc, node_id)

    def pick(self, choice, label):
        """Choose from a list with the keyboard."""
        assert choice.isEnabled()
        at = choice.findText(label)
        assert at >= 0, [choice.itemText(i) for i in range(choice.count())]
        choice.setCurrentIndex(at)
        choice.activated.emit(at)

    def type(self, field, text, enter=True):
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, text)
        if enter:
            QTest.keyClick(field, Qt.Key.Key_Return)

    def locate(self, lat="45.5", lng="-99.5"):
        self.type(self.page.lat, lat)
        self.type(self.page.lng, lng)

    def value(self, name, node=None):
        return self.project.value(node or self.window.workspace.selected_id, name)

    def info(self):
        self.panel.tabs.setCurrentIndex(1)
        values = self.panel.infos[type(self.window.workspace.node)].values
        wait_for(lambda: not any(v.text() == "..." for v in values.values()) and not self.panel.plans.busy)
        return {name: label.text() for name, label in values.items()}


@pytest.fixture
def user(window):
    return User(window)


# Which panel shows

def test_heading_and_tabs_follow_the_selection(user):
    panel = user.panel
    assert panel.heading.text() == "Project: Untitled Project"
    panel.tabs.setCurrentIndex(1)
    user.select(user.yard)
    assert panel.heading.text() == "Region: Yard" and panel.tabs.currentIndex() == 0    # another type of node
    panel.tabs.setCurrentIndex(1)
    user.select(user.doc.add_region(user.root))
    assert panel.heading.text() == "Region: Region 1" and panel.tabs.currentIndex() == 1
    user.window.workspace.documents[0]._saved = user.project
    user.window.close_project()
    assert panel.hint.isVisible() and not panel.tabs.isVisible()


# Location

def test_location_chooses_the_county(user):
    page = user.page
    assert not page.county.isEnabled() and page.county.currentText() == "Enter the location above"
    user.type(page.lat, "45.5049")
    assert user.project.lat is None and page.lat.text() == "45.5049"      # waits for the other number
    user.type(page.lng, "-99.504")
    assert (user.project.lat, user.project.lng, user.project.home_county) == (45.5, -99.5, "XX_A")
    assert (page.lat.text(), page.lng.text()) == ("45.50", "-99.50")
    assert [page.county.itemText(i) for i in range(page.county.count())] == ["A, XX", "B, XX"]


def test_location_is_used_after_a_pause_as_one_undo_step(user):
    user.locate()
    page = user.page
    user.type(page.lng, "-98.", enter=False)
    wait(TYPING_PAUSE_MS + 100)
    assert user.project.home_county == "XX_C" and page.lng.text() == "-98."       # not tidied while typing
    QTest.keyClicks(page.lng, "6")
    assert user.project.lng == -98
    QTest.keyClick(page.lng, Qt.Key.Key_Return)
    assert user.project.lng == -98.6 and page.lng.text() == "-98.60"
    user.window.actions_by_name["undo"].trigger()
    assert user.project.lng == -99.5 and page.lng.text() == "-99.50" and page.county.currentText() == "A, XX"


def test_a_county_can_be_corrected_and_is_kept(user):
    user.locate()
    user.pick(user.page.county, "B, XX")
    assert user.project.home_county == "XX_B"
    assert [user.page.county.itemText(i) for i in range(2)] == ["A, XX", "B, XX"]      # still based on the location
    user.type(user.page.lat, "45.501")                                                 # the same place
    assert user.project.home_county == "XX_B" and user.page.county.currentText() == "B, XX"


def test_unusable_numbers(user):
    user.locate()
    page = user.page
    user.type(page.lat, "95", enter=False)
    assert page.lat.property("wrong")
    QTest.keyClick(page.lat, Qt.Key.Key_Return)
    assert user.project.lat == 45.5 and page.lat.text() == "45.50" and not page.lat.property("wrong")
    user.type(page.lat, "abc4x4,25°")                # letters are refused; a comma and a degree sign are fine
    assert user.project.lat == 44.25
    assert page.county.currentText() == "No county found for this location." and not page.county.isEnabled()


# Size, units and locality

def test_size_and_units(user):
    page = user.page
    assert (page.wide.text(), page.deep.text()) == ("60", "40")
    user.type(page.wide, "120.5")
    assert (user.project.width, user.project.height) == (120.5, 40)
    page.length.button(1).click()
    assert user.project.metric and (page.wide.text(), page.deep.text()) == ("36.73", "12.19")
    user.type(page.wide, "30")
    assert user.project.width == pytest.approx(98.4252, abs=1e-4) and user.project.height == 40    # not 39.99
    user.type(page.deep, "0")
    assert user.project.height == 40 and page.deep.text() == "12.19"
    page.distance.button(1).click()
    assert user.project.kilometers


def test_north_angle(user):
    page = user.page
    assert page.north.text() == "" and page.faces.text() == "Not set, so no arrow is shown"
    for typed, angle, shown, faces in (("90", 90, "90", "west"), ("0", 0, "0", "north"), ("360", 0, "0", "north"),
                                       ("-45", 315, "315", "northeast"), ("50°", 50, "50", "about northwest"),
                                       ("12.5", 12.5, "12.5", "about north"), ("400", 12.5, "12.5", "about north")):
        user.type(page.north, typed)
        assert (user.project.north, page.north.text()) == (angle, shown), typed
        assert page.faces.text() == f"Top of drawing faces {faces}"
    page.north.selectAll()
    QTest.keyClick(page.north, Qt.Key.Key_Delete)
    QTest.keyClick(page.north, Qt.Key.Key_Return)
    assert user.project.north is None and page.north.text() == ""
    user.doc.undo()
    assert user.project.north == 12.5 and page.north.text() == "12.5"


def test_size_and_north_tooltips_explain_themselves(user):
    page = user.page
    assert "left to right" in page.wide.toolTip()
    assert "bottom to top" in page.deep.toolTip() and "not called Height" in page.deep.toolTip()
    assert "clockwise" in page.north.toolTip() and "90 the right side" in page.north.toolTip()


def test_locality(user):
    assert user.page.locality.currentText() == "adjacent county"
    user.pick(user.page.locality, "100 mi./160 km")
    assert user.project.locality is Locality.MILES_100


# Shared properties

def test_project_defaults_reach_nodes_that_inherit(user):
    user.pick(user.page.shared.fields["sun"], "shade")
    user.pick(user.page.shared.fields["max_height_ft"], "4'/122cm")
    assert user.value("sun", user.bed) == "shade" and user.value("max_height_ft", user.bed) == 4
    user.select(user.bed)
    assert user.page.shared.fields["sun"].currentText() == "shade"
    assert user.page.shared.fields["max_height_ft"].currentText() == "4'/122cm"


def test_inherit_boxes(user):
    user.select(user.yard)
    shared = user.page.shared
    assert all(b.isChecked() for b in shared.boxes.values()) and shared.fields["sun"].property("inherited")
    assert shared.boxes["sun"].toolTip() == "Use the value from Untitled Project."
    user.pick(shared.fields["sun"], "full sun")                         # what it already was: nothing changes
    assert shared.boxes["sun"].isChecked()
    user.pick(shared.fields["sun"], "part shade")
    assert [n for n, b in shared.boxes.items() if not b.isChecked()] == ["sun"]
    assert not shared.fields["sun"].property("inherited")
    user.select(user.bed)
    assert user.page.shared.fields["sun"].currentText() == "part shade"
    assert user.page.shared.boxes["sun"].toolTip() == "Use the value from Yard."
    user.page.shared.boxes["sun"].click()                               # keep it, whatever Yard does
    user.select(user.yard)
    shared.boxes["sun"].click()
    assert shared.fields["sun"].currentText() == "full sun" and user.value("sun", user.bed) == "part shade"
    user.window.actions_by_name["undo"].trigger()
    assert shared.fields["sun"].currentText() == "part shade" and not shared.boxes["sun"].isChecked()


def test_spacing_steps_are_one_undo_step(user):
    user.select(user.yard)
    spacing = user.page.shared.fields["spacing"]
    assert spacing.text() == "0.90x"
    spacing.stepUp(), spacing.stepUp(), spacing.stepUp()
    assert user.value("spacing") == 1.05 and not user.page.shared.boxes["spacing"].isChecked()
    user.doc.undo()
    assert user.value("spacing") == .9 and spacing.text() == "0.90x" and user.page.shared.boxes["spacing"].isChecked()


def test_min_height_above_max_is_pointed_out(user):
    user.select(user.bed)
    shared = user.page.shared
    user.pick(shared.fields["min_height_ft"], "5'/152cm")
    user.pick(shared.fields["max_height_ft"], "5'/152cm")                # the same is fine
    assert not shared.warning.isVisible()
    user.pick(shared.fields["max_height_ft"], "2'/61cm")
    assert shared.warning.isVisible()
    user.pick(shared.fields["max_height_ft"], "no limit")
    assert not shared.warning.isVisible() and user.value("max_height_ft") is None


def test_height_labels():
    assert [height_label(h) for h in (.5, 1, 8, None)] == ['6"/15cm', "1'/30cm", "8'/244cm", "no limit"]


def test_a_height_that_is_not_in_the_list_is_shown(user):
    user.doc.set_property(user.root, "max_height_ft", 7)
    assert user.page.shared.fields["max_height_ft"].currentText() == "7'/213cm"


def test_design_types_without_plants_hide_the_rest(user):
    user.select(user.bed)
    page = user.page
    user.pick(page.type, "pathway")
    assert user.project.find(user.bed).design_type == "pathway"
    assert not any(cell.isVisible() for cell in page.shared.cells) and page.type.isVisible()
    user.pick(page.type, "plants")
    assert all(cell.isVisible() for cell in page.shared.cells)


def test_water_designs(user):
    """Moisture is fixed, and the depth can be chosen. Neither is offered for a bed."""
    user.select(user.bed)
    page = user.page
    moisture, inherit = page.shared.fields["soil_moisture"], page.shared.boxes["soil_moisture"]
    assert page.depth.isVisible() and not page.depth.isEnabled() and page.depth.currentText() == "–"
    user.pick(page.type, "water")
    assert all(cell.isVisible() for cell in (*page.shared.cells, page.depth_cell))
    assert moisture.currentText() == "Water" and not moisture.isEnabled() and not inherit.isVisible()
    assert [page.depth.itemText(i) for i in range(page.depth.count())] == [
        "Any depth", "Shoreline, 0–6 in", "Shallow, 6–18 in", "Deep, over 18 in"]
    assert page.depth.currentText() == "Any depth"
    user.pick(page.depth, "Shallow, 6–18 in")
    assert user.project.find(user.bed).water_depth == "Shallow"
    user.doc.set_units(metric=True)
    assert page.depth.currentText() == "Shallow, 15–45 cm"
    user.doc.undo()
    user.doc.undo()
    assert page.depth.currentText() == "Any depth"
    user.pick(page.type, "plants")
    assert [moisture.itemText(i) for i in range(moisture.count())] == ["Wet", "Medium-Wet", "Medium", "Medium-Dry", "Dry"]
    assert moisture.currentText() == "Medium" and moisture.isEnabled() and inherit.isVisible() and not page.depth.isEnabled()
    user.pick(moisture, "Wet")
    assert user.value("soil_moisture") == "Wet"


def test_info_leaves_out_what_lies_inside(user):
    user.doc.set_corners(user.bed, ((0, 0), (20, 0), (20, 20), (0, 20)))
    pond = user.doc.add_design(user.yard)
    user.doc.set_corners(pond, ((5, 5), (10, 5), (10, 10), (5, 10)))
    user.select(user.bed)
    values = user.info()
    assert values["Area"] == "375 sq ft" and values["Perimeter"] == "80.0 ft"


def test_scrolling_does_not_change_values(user):
    before = user.project
    for field in (user.page.shared.fields["spacing"], user.page.shared.fields["sun"], user.page.locality):
        field.setFocus()
        point = QPointF(5, 5)
        QApplication.sendEvent(field, QWheelEvent(point, field.mapToGlobal(point), QPoint(), QPoint(0, -120),
                                                  Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                                  Qt.ScrollPhase.NoScrollPhase, False))
    assert user.project is before


# Working with the menus

def test_delete_and_copy_while_typing_leave_the_tree_alone(user):
    user.select(user.bed)
    user.page.shared.fields["spacing"].setFocus()
    for name in ("copy", "cut", "delete"):
        user.window.actions_by_name[name].trigger()
    assert user.window.workspace.clipboard is None and user.project.find(user.bed)


def test_undo_takes_back_typing_first(user):
    user.locate()
    user.type(user.page.lat, "4", enter=False)
    user.window.actions_by_name["undo"].trigger()
    assert user.page.lat.text() == "45.50" and user.project.lat == 45.5
    user.window.actions_by_name["undo"].trigger()
    assert user.project.lat is None and user.page.lat.text() == ""


def test_numbers_still_being_typed_are_saved(user, tmp_path, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "a.rgp"), ""))
    user.type(user.page.wide, "75", enter=False)
    user.window.actions_by_name["save"].trigger()
    assert '"width_ft": 75.0' in (tmp_path / "a.rgp").read_text() and not user.doc.modified


def test_typing_ends_when_another_node_is_selected(user):
    user.type(user.page.wide, "75", enter=False)
    item = user.window.tree.item_for(user.doc, user.yard)
    QTest.mouseClick(user.window.tree.viewport(), Qt.MouseButton.LeftButton,
                     pos=user.window.tree.visualItemRect(item).center())
    assert user.window.workspace.selected_id == user.yard and user.project.width == 75


# Database

def test_choosing_a_database(user, tmp_path, monkeypatch):
    told, opened, other = [], [], small_database(tmp_path / "other")
    page = user.page
    assert page.database.text() == "plants (3 plants)" and page.use_default.isChecked()
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: told.append(text))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path))
    page.browse.click()
    assert "not a ReGenesis plant database" in told[0] and user.project.database is None
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: opened.append(a) or "")
    page.use_default.click()                                            # then Cancel
    assert page.use_default.isChecked()
    folder = user.window.workspace.databases.default
    assert "Folder" in opened[0][1] and opened[0][2] == str(folder.parent)      # the folder itself can be picked
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(other))
    page.use_default.click()
    assert user.project.database == str(other) and page.database.text() == "other (3 plants)"
    assert not page.use_default.isChecked()
    page.use_default.click()
    assert user.project.database is None and page.database.text() == "plants (3 plants)"


def test_first_database_found_becomes_the_default(user, tmp_path, monkeypatch):
    from regenesis.core.databases import Databases
    databases = user.window.workspace.databases
    real = Databases.default.fget
    monkeypatch.setattr(Databases, "default", property(lambda self: None))
    user.panel.refresh()
    user.locate()
    assert user.project.lat == 45.5 and user.project.home_county is None
    assert user.page.database.property("wrong") and user.page.county.currentText() == "No plant database"
    other = small_database(tmp_path / "other")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(other))
    save = databases.set_default

    def set_default(folder):
        save(folder)
        monkeypatch.setattr(Databases, "default", property(real))
    monkeypatch.setattr(databases, "set_default", set_default)
    user.page.browse.click()
    assert user.project.database is None and user.page.database.text() == "other (3 plants)"
    assert user.project.home_county == "XX_A" and user.page.county.currentText() == "A, XX"


# Info

def test_info(user):
    user.locate()
    user.doc.set_macro(user.bed, "count una 2\ncount duo 3")
    other = user.doc.add_design(user.root)
    user.doc.set_macro(other, "count una 1")
    assert user.info() == {
        "Regions": "1", "Designs": "2", "Total species": "2", "Total quantity": "6", "Earliest bloom": "Apr",
        "Latest bloom": "Aug", "Months covered": "3 of 5", "Shortest": "12 in.", "Tallest": "60 in."}
    user.select(user.yard)
    info = user.info()
    assert (info["Sub-regions"], info["Designs"], info["Total quantity"]) == ("0", "1", "5")
    user.select(user.bed)
    info = user.info()
    assert (info["Species selected"], info["Area"], info["Perimeter"]) == ("2", "100 sq ft", "40.0 ft")
    user.doc.set_macro(user.bed, "count una 4")                         # updates by itself
    assert user.info()["Total quantity"] == "4"
    user.doc.set_units(metric=True)
    info = user.info()
    assert (info["Area"], info["Perimeter"], info["Tallest"]) == ("9.3 m²", "12.2 m", "61 cm")
    user.doc.set_design_type(user.bed, "pathway")
    assert user.info()["Species selected"] == "–"


def test_info_for_parts_left_out(user):
    user.locate()
    user.doc.set_macro(user.bed, "count una 2")
    user.doc.set_included(user.yard, False)
    assert user.info()["Total quantity"] == "0"
    user.select(user.yard)
    assert user.info()["Total quantity"] == "0" and user.panel.infos[Region].note.isVisible()
    user.select(user.bed)
    assert user.info()["Total quantity"] == "2" and user.panel.infos[Design].note.isVisible()
    user.doc.set_included(user.yard, True)
    assert user.info() and not user.panel.infos[Design].note.isVisible()


def test_only_the_newest_calculation_is_shown(user):
    background, seen = user.panel.plans.background, []
    background.run(lambda cancelled: wait_until(cancelled), lambda r: seen.append("old"))
    background.run(lambda cancelled: "new", seen.append)
    wait_for(lambda: seen)
    background.run(lambda cancelled: 1 / 0, seen.append)               # a failure still ends the wait
    wait_for(lambda: len(seen) == 2)
    assert seen == ["new", None]
    background.run(wait_until, seen.append)
    background._finished.emit(object(), "finished just as it was replaced")
    background.stop()
    assert len(seen) == 2


def wait_until(cancelled):
    while not cancelled():
        time.sleep(.001)


def test_every_kind_of_node_has_pages(user):
    assert set(user.panel.pages) == set(user.panel.infos) == {Project, Region, Design}
