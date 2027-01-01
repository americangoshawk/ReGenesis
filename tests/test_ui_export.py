"""Exporting plant lists."""
import csv
import io
import re

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from test_ui_main_window import do
from test_ui_selector import User as SelectorUser

from regenesis.core.plant_export import _safe, as_csv, plant_list, size_range
from regenesis.ui.plant_report import as_pdf, cells


class User(SelectorUser):
    """Two beds in a region and one outside it. The first bed has 3 una, the second 2 una and 4 duo, the third 5 duo."""

    def __init__(self, window, monkeypatch, folder):
        super().__init__(window)
        project, self.folder = self.doc.project, folder
        self.yard = self.doc.add_region(project.id)
        self.two, self.three = self.doc.add_design(self.yard), self.doc.add_design(self.yard)
        for bed, macro in ((self.bed, "count duo 5"), (self.two, "count una 3"), (self.three, "count una 2\ncount duo 4")):
            self.doc.set_macro(bed, macro)
        self.told, self.asked, self.save_as = [], [], None
        for kind in ("information", "warning"):
            monkeypatch.setattr(QMessageBox, kind, lambda *a: self.told.append(a[2]))
        monkeypatch.setattr(window, "confirm", lambda question, yes: self.asked.append(question) or self.answer)
        monkeypatch.setattr(QFileDialog, "getSaveFileName", self._choose)
        self.answer = True

    def _choose(self, parent, title, start, kinds):
        self.title, self.start = title, start
        return (str(self.folder / self.save_as) if self.save_as else ""), kinds

    def export(self, node, kind="csv", save_as="list.csv"):
        self.select(node)
        self.save_as = save_as
        do(self.window, f"export_{kind}")
        return self.folder / save_as if save_as else None

    def table(self, node):
        text = self.export(node).read_bytes().decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))


@pytest.fixture
def user(window, monkeypatch, tmp_path):
    return User(window, monkeypatch, tmp_path)


def test_the_whole_project(user):
    duo, una = user.table(user.doc.project.id)
    assert list(duo)[:4] == ["Quantity", "Common Name", "Scientific Name", "Official Name"]
    assert list(duo)[12:] == [user.doc.project.find(n).name for n in (user.bed, user.two, user.three)]
    assert list(duo.values())[12:] == ["5", "0", "4"] and list(una.values())[12:] == ["0", "3", "2"]
    assert duo["Quantity"] == "9" and una["Quantity"] == "5"
    assert una["Scientific Name"] == una["Official Name"] == "Exampla una" and una["Bloom Months"] == "April to May"
    assert (una["Min Height (ft)"], una["Max Height (ft)"], una["Min Spread (ft)"]) == ("1", "2", "1")
    assert duo["Sun"] == "full sun, shade" and duo["Moisture"] == "Medium"
    assert "list.csv" in user.window.statusBar().currentMessage()


def test_a_region_and_a_design(user):
    assert [r["Quantity"] for r in user.table(user.yard)] == ["4", "5"]
    assert [r["Quantity"] for r in user.table(user.two)] == ["3"]
    assert user.doc.project.find(user.two).name in user.start and user.start.endswith(" Plant List.csv")


def test_beds_left_out_of_the_project(user):
    user.doc.set_included(user.three, False)
    assert [r["Quantity"] for r in user.table(user.doc.project.id)] == ["5", "3"]
    assert [r["Quantity"] for r in user.table(user.three)] == ["4", "2"]        # chosen itself


def test_beds_with_the_same_name(user):
    user.doc.rename(user.bed, "Bed")
    user.doc.rename(user.two, "Bed")
    assert {"Bed", f"{user.doc.project.find(user.yard).name} / Bed"} < set(user.table(user.doc.project.id)[0])


def test_names_the_user_chose_and_meters(user):
    user.preferences = user.window.preferences
    user.preferences.choose_name("una", "=Grandma's daisy")
    user.doc.set_units(metric=True)
    una = next(r for r in user.table(user.doc.project.id) if r["Official Name"] == "Exampla una")
    assert una["Common Name"] == "'=Grandma's daisy" and una["Max Height (cm)"] == "61"
    assert _safe("Bed - 1") == "Bed - 1"


def test_when_there_is_nothing_to_export(user):
    user.doc.set_macro(user.two, "")
    user.export(user.two)
    assert "no plants" in user.told[0] and not (user.folder / "list.csv").exists()
    user.doc.set_design_type(user.two, "building")
    assert not user.window.actions_by_name["export"].isEnabled()


def test_plants_that_do_not_fit(user):
    user.doc.set_macro(user.two, "count una 5000")
    user.answer = False
    user.export(user.doc.project.id)
    assert user.doc.project.find(user.two).name in user.asked[0] and not (user.folder / "list.csv").exists()
    user.answer = True
    assert user.export(user.doc.project.id).exists()


def test_file_names(user):
    user.doc.rename(user.doc.project.id, "Smith/Jones")
    user.export(user.doc.project.id, save_as=None)                 # canceled
    assert user.start.endswith("Smith-Jones Plant List.csv")
    user.export(user.doc.project.id, save_as="plants")
    assert (user.folder / "plants.csv").exists() and not user.asked
    before = (user.folder / "plants.csv").read_bytes()
    user.doc.set_macro(user.bed, "")
    user.answer = False
    user.export(user.doc.project.id, save_as="plants")             # .csv is added, so the file dialog has not asked
    assert "Replace" in user.asked[0] and (user.folder / "plants.csv").read_bytes() == before


def test_a_file_that_cannot_be_saved(user):
    user.export(user.doc.project.id, save_as="missing/list.csv")
    assert "could not be saved" in user.told[0]


def test_the_context_menu_asks_which_kind(user, monkeypatch):
    user.select(user.doc.project.id)
    for kind, made in (("pdf", b"%PDF"), ("csv", b"\xef\xbb\xbfQuantity")):
        monkeypatch.setattr(user.window, "ask_kind", lambda name: kind)
        user.save_as = f"a.{kind}"
        do(user.window, "export")
        assert (user.folder / f"a.{kind}").read_bytes().startswith(made)
    monkeypatch.setattr(user.window, "ask_kind", lambda name: None)
    user.save_as = "b.csv"
    do(user.window, "export")
    assert not (user.folder / "b.csv").exists()


def pages(pdf):
    return len(re.findall(rb"/Type\s*/Page\b", pdf))


def test_pdf(user):
    planner, project = user.window.plans.planner, user.doc.project
    for node in (project.id, user.yard, user.two):
        assert pages(as_pdf(plant_list(planner, project, node), planner, project, node, "12/26/2026")) == 1
    una = planner.db.plants["una"]
    assert cells(una, 5, False) == ["5", "una\nExampla una", "Exampla una", "April to May", "", "1–2 ft", "1 ft", "full sun", "Medium, Water (Shoreline)"]


def test_a_long_pdf_has_more_pages(user):
    from dataclasses import replace

    from regenesis.core.plant_export import PlantList
    planner, project = user.window.plans.planner, user.doc.project
    una = planner.db.plants["una"]
    plants = tuple(replace(una, plant_id=str(i)) for i in range(60))
    many = PlantList(plants, (("Bed", {p.plant_id: 1 for p in plants}),), ())
    assert 3 <= pages(as_pdf(many, planner, project, project.id, "")) <= 5
    assert as_csv(many, False).count(b"\r\n") == 61


def test_sizes():
    assert size_range(None, None, False) == "" and size_range(.5, 2, False) == "0.5–2 ft" and size_range(1, 1, True) == "30 cm"
    assert size_range(.83, 1.42, False) == "0.8–1.4 ft" and size_range(None, 3, False) == "3 ft"


def test_dates(user):
    from regenesis.ui.settings import SettingsWindow
    settings = SettingsWindow(user.window.preferences, user.window.commands, user.window)
    settings.fields["date_format"].show_value("DD/MM/YYYY")
    settings.apply()
    assert user.window.preferences.now.date_format == "DD/MM/YYYY"


def test_a_name_in_the_drawing_keeps_off_the_design_inside(app):
    """Both are centered on the same point, where only the inner one's name belongs."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage, QPolygonF

    from regenesis.core.project import Design, Project
    from regenesis.ui.plant_report import _Report
    outer = Design("Outer", ((-90, -90), (90, -90), (90, 90), (-90, 90)))
    inner = Design("Inner", ((-30, -30), (30, -30), (30, 30), (-30, 30)), design_type="water")
    boxes = {}

    class Report(_Report):
        def __init__(self):
            self.project, self.writer = Project(children=(outer, inner)), QImage(10, 10, QImage.Format.Format_RGB32)
            self.painter = type("Painter", (), {"fillRect": lambda *_: None})()

        def _text_line(self, box, text):
            boxes[text] = box
    for node in (outer, inner):
        Report()._name(node, QPolygonF([QPointF(x * 20, y * 20) for x, y in node.corners]), lambda x, y: QPointF(x * 20, y * 20))
    assert boxes["Inner"].contains(QPointF(0, 0)) and not boxes["Outer"].intersects(boxes["Inner"])
