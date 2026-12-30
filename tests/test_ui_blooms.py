"""The Bloom Movie, used the way a person would, and the bloom shapes."""
from dataclasses import replace
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from test_ui_main_window import do
from test_ui_properties import wait, wait_for
from test_ui_selector import User as SelectorUser

import regenesis.ui.bloom_viewer as bloom_viewer
from regenesis.core.document import Document
from regenesis.ui.blooms import SHAPES, bloom_picture, draw_bloom, shade
from regenesis.ui.canvas import FOLIAGE

ALL = "weight una 1x\nweight duo 1x"
SQUARE = ((-5, -5), (5, -5), (5, 5), (-5, 5))


class User(SelectorUser):
    """una (a daisy) blooms in April and May, duo (a grass) in August, and tria never."""

    def __init__(self, window):
        super().__init__(window)
        window.resize(1400, 1000)
        self.panel_, self.bar = window.canvas_panel, window.canvas_panel.blooms
        self.doc.set_corners(self.bed, SQUARE)
        self.doc.set_macro(self.bed, ALL)
        self.settle()

    def settle(self):
        wait_for(lambda: not self.window.plans.busy)
        QApplication.processEvents()

    def color(self, place):
        return self.canvas.viewport().grab().toImage().pixelColor(self.canvas.screen(place).toPoint())

    def plants(self, name):
        layout = self.window.plans.get(self.design).layout
        return [(p.x, p.y) for p in layout.plants if p.plant_id == name]

    @property
    def legend(self):
        return [(e.plant.plant_id, e.when) for e in self.bar.legend.entries]


@pytest.fixture
def user(window, monkeypatch):
    monkeypatch.setattr(bloom_viewer, "reduced_motion", lambda: False)
    return User(window)


def test_buttons_that_choose_the_view(user):
    panel, prefs = user.panel_, user.window.preferences
    row = panel.editor.parentWidget().layout()
    shown = [w for w in (row.itemAt(i).widget() for i in range(row.count())) if w]
    assert shown[:4] == [panel.editor, panel.viewer, panel.flowers, panel.divider]
    assert [b.text() for b in shown[:3]] == ["Edit", "Movie", "Flowers"]
    assert "Key: F1" in panel.editor.toolTip() and "Key: F2" in panel.viewer.toolTip()
    prefs.save(replace(prefs.now, shortcuts={"bloom_viewer": "F7", "design_editor": ""}))
    assert "Key: F7" in panel.viewer.toolTip() and "Key" not in panel.editor.toolTip()


def test_opening_and_closing(user):
    title = user.window.panels["canvas"].title
    assert user.bar.isHidden()
    user.panel_.viewer.click()
    assert not user.bar.isHidden() and title.text() == "Bloom Movie" and user.bar.playing
    assert user.bar.months == range(4, 9) and user.bar.month == 4
    assert user.legend == [("una", "Apr–May"), ("duo", "Aug")]
    act = user.window.actions_by_name
    assert not act["show_grid"].isEnabled() and not user.panel_.grid.isEnabled() and not act["move_label"].isEnabled()
    do(user.window, "design_editor")
    assert user.bar.isHidden() and title.text() == "Design Editor" and not user.bar._timer.isActive()
    assert act["show_grid"].isEnabled() and user.canvas.active is user.design
    do(user.window, "bloom_viewer")
    assert user.panel_.viewer.isChecked() and not user.panel_.editor.isChecked()
    user.panel_.viewer.click()                          # pressing it again changes nothing
    assert user.panel_.viewer.isChecked() and user.canvas.viewing


def test_it_plays_and_starts_again(user):
    user.panel_.viewer.click()
    user.bar._timer.setInterval(20)
    seen = []
    user.bar._timer.timeout.connect(lambda: seen.append(user.canvas.month))
    wait_for(lambda: len(seen) >= 6)
    assert seen[:6] == [5, 6, 7, 8, 4, 5]
    user.bar.play_button.click()
    month = user.bar.month
    wait(80)
    assert user.bar.month == month and not user.bar.playing


def test_without_loop_it_stops_at_the_end(user):
    user.panel_.viewer.click()
    user.bar.loop.click()
    user.bar._timer.setInterval(10)
    wait_for(lambda: not user.bar.playing)
    assert user.bar.month == 8
    user.bar.next.click()
    assert user.bar.month == 8
    user.bar.play_button.click()
    assert user.bar.month == 4 and user.bar.playing


def test_the_controls(user):
    user.panel_.viewer.click()
    bar = user.bar
    for press, month in ((bar.last, 8), (bar.previous, 7), (bar.next, 8), (bar.next, 4), (bar.previous, 8), (bar.first, 4)):
        bar.play()
        press.click()
        assert bar.month == user.canvas.month == month and not bar.playing
    QTest.mouseClick(bar.timeline, Qt.MouseButton.LeftButton, pos=bar.timeline.center(6).toPoint())
    assert bar.month == 6
    bar.speed.setCurrentIndex(0)
    assert bar._timer.interval() == 300


def test_it_does_not_play_if_the_user_wants_less_movement(user, monkeypatch):
    monkeypatch.setattr(bloom_viewer, "reduced_motion", lambda: True)
    user.panel_.viewer.click()
    assert not user.bar.playing and user.bar.month == 4


def test_the_system_can_be_asked_about_movement(app):
    assert bloom_viewer.reduced_motion() in (True, False)


def test_plants_bloom_in_their_months(user):
    user.doc.set_plant_colors(["una"], "#ff0000")
    user.panel_.viewer.click()
    user.canvas.fit_project()
    user.canvas._look_at(0, 0, 10)                      # 10 pixels wide: dots
    una, duo = user.plants("una")[0], user.plants("duo")[0]

    def like(place, color):
        c, want = user.color(place), QColor(color)
        return all(abs(a - b) < 45 for a, b in zip(c.getRgb()[:3], want.getRgb()[:3]))

    def has_eye():
        """Several points, because some are on pale seeds."""
        spots = [(una[0] + i * .05, una[1] + j * .05) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        return sum(like(spot, "#3f2b18") for spot in spots) >= 3
    user.bar.go_to(4)
    assert like(una, "#ff0000") and like(duo, FOLIAGE)
    user.bar.go_to(6)
    assert like(una, FOLIAGE) and like(duo, FOLIAGE)
    user.bar.go_to(8)
    assert like(una, FOLIAGE) and like(duo, "#b8a072")
    user.bar.go_to(5)
    user.canvas._look_at(*una, 40)                      # 40 pixels wide: a daisy, with its eye in the middle
    assert has_eye()
    user.canvas._look_at(*una, 300)                     # and when it is very large
    assert has_eye() and like((una[0], una[1] + .35), "#ff0000")


def test_circles_or_flowers(user, tmp_path):
    user.doc.set_plant_colors(["una"], "#ff0000")
    una, act = user.plants("una")[0], user.window.actions_by_name["show_flowers"]
    spots = [(una[0] + i * .05, una[1] + j * .05) for i in (-1, 0, 1) for j in (-1, 0, 1)]

    def middle():
        """Red all over is a circle, and a dark eye is a flower."""
        user.canvas._look_at(*una, 40)
        colors = [user.color(spot) for spot in spots]
        red = sum(c.red() > 200 and c.green() < 130 for c in colors)
        dark = sum(c.red() < 110 and c.green() < 90 for c in colors)
        return "circle" if red >= 7 and not dark else "flower" if dark >= 3 else (red, dark)
    button = user.panel_.flowers
    assert not button.isChecked() and middle() == "circle"          # the Design Editor starts with circles
    button.click()
    assert button.isChecked() and act.isChecked() and middle() == "flower"
    do(user.window, "show_flowers")
    assert not button.isChecked() and middle() == "circle"
    user.panel_.viewer.click()                                      # the Bloom Movie has its own setting
    user.bar.go_to(4)
    assert button.isChecked() and act.isChecked() and middle() == "flower"
    with_flowers = user.bar.legend.grab().toImage()
    button.click()
    assert middle() == "circle" and user.bar.month == 4 and user.bar.legend.grab().toImage() != with_flowers
    user.bar.go_to(6)
    assert middle() not in ("circle", "flower")                     # not in bloom
    user.panel_.editor.click()
    button.click()
    user.window.workspace.save(user.doc, tmp_path / "a.rgp")
    view = Document.open(tmp_path / "a.rgp").ui_state["canvas"]
    assert (view["flowers_f1"], view["flowers_f2"]) == (True, False)


def test_flowers_in_the_design_editor(user):
    """Small plants and those without flowers look the same with and without."""
    user.doc.set_property(user.bed, "sun", "shade")
    user.doc.set_macro(user.bed, "count tria 3")
    user.settle()
    for scale, macro in ((40, "count tria 3"), (10, "count una 3")):
        user.doc.set_property(user.bed, "sun", "shade" if "tria" in macro else "full sun")
        user.doc.set_macro(user.bed, macro)
        user.settle()
        user.canvas._look_at(0, 0, scale)
        pictures = []
        for _ in range(2):
            image = user.canvas.viewport().grab().toImage()
            pictures.append([image.pixelColor(user.canvas.screen(p).toPoint()).getRgb()
                             for p in user.plants(macro.split()[1])])
            user.panel_.flowers.click()
        assert all(abs(a - b) <= 2 for c, d in zip(*pictures) for a, b in zip(c, d)) and len(pictures[0]) == 3


def test_flowers_without_a_project(user):
    user.window.workspace.close(user.doc)
    assert not user.panel_.flowers.isEnabled() and not user.window.actions_by_name["show_flowers"].isEnabled()


def test_only_the_selected_node_blooms(user):
    other = user.doc.add_design(user.doc.project.id)
    user.doc.set_corners(other, tuple((x + 12, y) for x, y in SQUARE))
    user.doc.set_macro(other, "count duo 2")
    user.settle()
    user.panel_.viewer.click()
    assert set(user.canvas._plants) == {user.bed}
    user.select(user.doc.project.id)
    assert set(user.canvas._plants) == {user.bed, other}
    QTest.mouseClick(user.canvas.viewport(), Qt.MouseButton.LeftButton, pos=user.canvas.screen((12, 0)).toPoint())
    assert user.window.workspace.selected_id == other and user.legend == [("duo", "Aug")] and user.bar.months == range(8, 9)


def test_shapes_cannot_be_changed(user):
    user.panel_.viewer.click()
    before = user.doc.project
    view = user.canvas.viewport()
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=user.canvas.screen((5, 5)).toPoint())
    QTest.mouseMove(view, user.canvas.screen((9, 9)).toPoint())
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=user.canvas.screen((9, 9)).toPoint())
    assert user.canvas._hit(user.canvas.screen((5, 0))) == (None, None)         # outlines do not react
    assert user.canvas.active is None                   # so there are no handles, and no menu item can change it
    assert user.doc.project is before and not user.panel_.delete.isEnabled() and not user.panel_.reset.isEnabled()


def test_changes_show_at_once(user):
    user.panel_.viewer.click()
    user.bar.go_to(8)
    user.doc.set_macro(user.bed, "count una 3")
    user.settle()
    assert user.legend == [("una", "Apr–May")] and user.bar.month == 4 and len(user.canvas._plants[user.bed].blooms) == 3
    user.doc.set_macro(user.bed, "")
    user.settle()
    assert user.legend == [] and not user.bar.play_button.isEnabled() and user.canvas._why_no_blooms() == "No plants to display"
    user.doc.set_property(user.bed, "sun", "shade")
    user.doc.set_macro(user.bed, "count tria 3")
    assert user.canvas._why_no_blooms() == "Placing plants..."
    user.settle()
    assert user.legend == [("tria", "no flowers")] and user.canvas._why_no_blooms() == "None of these plants have flowers"
    assert [b.months for b in user.canvas._plants[user.bed].blooms] == [()] * 3 and user.bar.months == range(0)
    assert user.color(user.plants("tria")[0]) != user.color((0, 7))
    user.window.workspace.new_project()
    user.canvas.grab()
    assert user.legend == [] and user.canvas.viewing


def test_pointing_at_a_plant_names_it(user):
    user.panel_.viewer.click()
    at, view, none = user.canvas.screen(user.plants("una")[0]), user.canvas.viewport(), Qt.MouseButton.NoButton
    QApplication.sendEvent(view, QMouseEvent(QEvent.Type.MouseMove, at, QPointF(view.mapToGlobal(at)), none, none,
                                             Qt.KeyboardModifier.NoModifier))
    assert any(w.text().startswith("una (Exampla una)") for w in user.window.statusBar().findChildren(QLabel))


# The shapes

@pytest.mark.parametrize("form", sorted(SHAPES))
def test_a_shape_fills_its_circle_and_stays_inside(app, form):
    image = QImage(200, 200, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.translate(100, 100)
    painter.scale(80, 80)
    draw_bloom(painter, *form, "#8f5cb8")
    painter.end()
    marked = [(x, y) for x in range(200) for y in range(200) if image.pixelColor(x, y).alpha() > 60]
    reach = max(((x - 99.5) ** 2 + (y - 99.5) ** 2) ** .5 for x, y in marked) / 80
    assert .8 < reach < 1.09 and len(marked) > 2000


def test_pictures_are_sharp_on_a_fine_screen(app):
    picture = bloom_picture("composite", "ray", "#e8b92f", 30, 2.0)
    assert picture.width() == 60 and picture.deviceIndependentSize().width() == 30
    assert shade("#808080", .5) == "#c0c0c0" and shade("#808080", -.5) == "#404040"


def test_every_plant_in_the_real_database_has_a_shape():
    from test_walkthroughs import PLANTS
    if not PLANTS:
        pytest.skip("the plant database is not on this computer")
    from regenesis.core.plants import load_plants
    assert {p.bloom_form for p in load_plants(PLANTS).values()} <= SHAPES | {("none", "none")}
