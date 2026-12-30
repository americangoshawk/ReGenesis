"""The Summary tab."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from test_ui_properties import wait_for
from test_ui_selector import User as SelectorUser

from regenesis.core.summary import BedRow
from regenesis.ui.console import SUMMARY


class User(SelectorUser):
    def __init__(self, window):
        super().__init__(window)
        self.table = window.console.summary.table
        window.console.tabs.setCurrentIndex(SUMMARY)

    def lines(self):
        wait_for(lambda: not self.window.plans.busy)
        return [[self.table.topLevelItem(i).text(c) for c in range(6)] for i in range(self.table.topLevelItemCount())]


@pytest.fixture
def user(window):
    return User(window)


def test_beds_and_total(user):
    p = user.doc.project.id
    assert user.lines()[0] == ["Design 1", "100 sq ft", "0", "0", "–", "No plants chosen"]
    second, third, lawn = (user.doc.add_design(p) for _ in range(3))
    user.doc.set_design_type(lawn, "turf grass")
    for i, bed in enumerate((second, third), 1):        # side by side
        user.doc.set_corners(bed, tuple((x + 10 * i, y) for x, y in user.doc.project.find(user.bed).corners))
    for bed, macro in ((user.bed, "count una 3\ncount duo 1"), (second, "count una 2"), (third, "count duo 4")):
        user.doc.set_macro(bed, macro)
    user.doc.set_included(third, False)
    assert user.lines() == [["Design 1", "100 sq ft", "2", "4", "Apr–May, Aug", ""], ["Design 2", "100 sq ft", "1", "2", "Apr–May", ""],
                            ["Design 3", "100 sq ft", "1", "4", "Aug", ""], ["Total", "200 sq ft", "2", "6", "Apr–May, Aug", ""]]
    user.doc.set_units(metric=True)
    assert user.lines()[0][1] == "9.3 m²"


def test_problems(user):
    user.doc.set_macro(user.bed, "count una 5000")
    user.lines()
    user.window.console.tabs.setCurrentIndex(SUMMARY)       # the error opened the Log
    assert user.lines()[0][5] == "Not all plants fit" and "5000" in user.table.topLevelItem(0).toolTip(5)
    user.doc.set_macro(user.bed, "")
    user.doc.turn_plants(user.bed, ["duo"], True)
    user.doc.set_property(user.bed, "max_height_ft", 1.0)
    assert user.lines()[0][5] == "1 no longer matches; No plants chosen"


def test_overlapping_beds_each_name_the_other(user):
    second = user.doc.add_design(user.doc.project.id)
    for bed in (user.bed, second):
        user.doc.set_macro(bed, "count una 2")
    assert [line[5] for line in user.lines()] == ["Overlaps Design 2", "Overlaps Design 1", ""]
    assert "about 64 sq ft" in user.table.topLevelItem(1).toolTip(5)


def test_ferns_are_not_in_bloom(user):
    user.doc.set_property(user.bed, "sun", "shade")
    user.doc.set_macro(user.bed, "count tria 2")
    assert user.lines()[0][3:5] == ["2", "–"]


def test_clicking_selects_the_bed(user):
    second = user.doc.add_design(user.doc.project.id)
    user.lines()
    assert user.table.topLevelItem(0).isSelected()
    for row, expected in ((1, second), (2, second), (0, user.bed)):         # the total selects nothing
        place = user.table.visualItemRect(user.table.topLevelItem(row)).center()
        QTest.mouseClick(user.table.viewport(), Qt.MouseButton.LeftButton, pos=place)
        QTest.qWait(10)
        assert user.window.workspace.selected_id == expected
        assert [user.table.topLevelItem(i).isSelected() for i in range(3)] == [expected == user.bed, expected == second, False]


def test_without_beds_or_project(user):
    user.doc.set_design_type(user.bed, "building")
    summary = user.window.console.summary
    assert summary.currentIndex() == 1 and "no planting beds" in summary.hint.text()
    user.window.workspace.close(user.doc)
    assert "Open a project" in summary.hint.text()


@pytest.mark.parametrize("months,text", [((), ""), ((5,), "May"), ((4, 5, 6, 8, 10), "Apr–Jun, Aug, Oct")])
def test_months(months, text):
    assert BedRow("x", "x", True, 1, 1, 1, months).bloom == text
