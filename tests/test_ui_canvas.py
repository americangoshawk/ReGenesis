"""The canvas, used the way a person would: with the mouse, buttons and menus."""
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from test_ui_main_window import do

from regenesis.ui.canvas import stacked
from regenesis.core.document import Document
from regenesis.core.geometry import Polygon, grid_steps, nearest_on_outline
from regenesis.core.project import DESIGN_TYPES, FEET_PER_METER

LEFT = Qt.MouseButton.LeftButton
SQUARE = ((-5, -5), (5, -5), (5, 5), (-5, 5))


class Drawing:
    """A 100 x 80 ft project with one design, Bed, a 10 ft square in the middle, which is selected."""

    def __init__(self, window):
        self.window, self.canvas, self.panel = window, window.canvas, window.canvas_panel
        window.resize(1400, 1000)
        self.doc = window.workspace.new_project()
        self.doc.set_size(100, 80)
        self.home = self.doc.project.id
        self.bed = self.add("Bed", "plants")
        QApplication.processEvents()

    def add(self, name, kind="plants", corners=None, parent=None):
        node = self.doc.add_design(parent or self.home)
        self.doc.rename(node, name)
        self.doc.set_design_type(node, kind)
        if corners:
            self.doc.set_corners(node, corners)
        self.select(node)
        return node

    def select(self, node):
        self.window.workspace.select(self.doc, node)

    def corners(self, node=None):
        return self.doc.project.find(node or self.bed).corners

    def _send(self, kind, place, button, buttons):
        at = self.canvas.screen(place)
        view = self.canvas.viewport()
        QApplication.sendEvent(view, QMouseEvent(kind, at, QPointF(view.mapToGlobal(at)), button, buttons,
                                                 Qt.KeyboardModifier.NoModifier))

    def move(self, place, buttons=Qt.MouseButton.NoButton):
        self._send(QEvent.Type.MouseMove, place, Qt.MouseButton.NoButton, buttons)

    def press(self, place):
        self.move(place)
        self._send(QEvent.Type.MouseButtonPress, place, LEFT, LEFT)

    def release(self, place):
        self._send(QEvent.Type.MouseButtonRelease, place, LEFT, Qt.MouseButton.NoButton)

    def click(self, place):
        self.press(place)
        self.release(place)

    def drag(self, start, end, drop=True):
        self.press(start)
        self.move(((start[0] + end[0]) / 2, (start[1] + end[1]) / 2), LEFT)
        self.move(end, LEFT)
        if drop:
            self.release(end)

    def color(self, place):
        return self.canvas.viewport().grab().toImage().pixelColor(self.canvas.screen(place).toPoint())

    @property
    def status(self):
        return [label.text().removesuffix("   |") for label in self.window.statusBar().findChildren(QLabel)]


@pytest.fixture
def draw(window):
    return Drawing(window)


# Vertices

def test_dragging_a_vertex_snaps_and_is_one_undo_step(draw):
    draw.drag((5, 5), (13.8, 11.1))
    assert draw.corners() == ((-5, -5), (5, -5), (15, 10), (-5, 5))
    assert draw.doc.undo_label == "Move Vertex" and draw.canvas.vertex == 2 and not draw.canvas.carrying
    do(draw.window, "undo")
    assert draw.corners() == SQUARE


def test_picking_up_a_vertex_and_clicking_to_drop_it(draw):
    draw.click((5, 5))
    assert draw.canvas.vertex == 2 and draw.corners() == SQUARE
    draw.move((20, 20))
    assert draw.canvas.corners[2] == (20, 20) and draw.corners() == SQUARE       # only a preview
    QApplication.sendEvent(draw.canvas, QEvent(QEvent.Type.Leave))
    assert draw.canvas.corners == SQUARE        # the mouse went elsewhere, perhaps to a button
    draw.click((20, 20))
    assert draw.corners()[2] == (20, 20)
    draw.move((30, 30))
    draw.click((30, 30))                        # it was put down, so this click only lets go of it
    assert draw.corners()[2] == (20, 20) and draw.canvas.vertex is None


def test_clicking_the_vertex_again_puts_it_down_where_it_was(draw):
    draw.click((5, 5))
    draw.click((5, 5))
    draw.move((20, 20))
    assert draw.canvas.vertex == 2 and draw.canvas.corners == draw.corners() == SQUARE
    assert draw.doc.undo_label != "Move Vertex"


def test_escape_puts_things_back(draw):
    draw.canvas.setFocus()
    draw.drag((5, 5), (20, 20), drop=False)
    QTest.keyClick(draw.canvas, Qt.Key.Key_Escape)
    draw.release((20, 20))
    assert draw.corners() == draw.canvas.corners == SQUARE
    draw.click((5, 5))
    draw.move((20, 20))
    QTest.keyClick(draw.canvas, Qt.Key.Key_Escape)
    assert draw.canvas.corners == SQUARE and draw.canvas.vertex == 2
    QTest.keyClick(draw.canvas, Qt.Key.Key_Escape)
    assert draw.canvas.vertex is None


def test_adding_and_deleting_a_vertex(draw):
    assert not draw.panel.delete.isEnabled()
    draw.click((5, 0.3))                        # on the right edge
    assert draw.corners() == ((-5, -5), (5, -5), (5, 0), (5, 5), (-5, 5)) and draw.doc.undo_label == "Add Vertex"
    draw.move((10, 0))
    draw.click((10, 0))                         # it is ready to be moved
    assert draw.corners()[2] == (10, 0)
    draw.panel.delete.click()
    assert draw.corners() == SQUARE and draw.doc.undo_label == "Delete Vertex" and draw.canvas.vertex is None
    draw.click((5, 5))
    draw.panel.delete.click()
    draw.click((5, -5))
    assert len(draw.corners()) == 3 and draw.canvas.vertex == 1 and not draw.panel.delete.isEnabled()


def test_a_new_vertex_never_lands_on_another(draw):
    draw.click((5, 3.5))                        # the nearest grid crossing is the corner at 5, 5
    assert len(set(draw.corners())) == 5 and draw.corners()[2] == pytest.approx((5, 3.5))


def test_undo_lets_go_of_a_vertex_that_is_gone(draw):
    draw.click((5, 0))
    do(draw.window, "undo")
    assert draw.canvas.vertex is None and not draw.canvas.carrying and draw.corners() == SQUARE


# Whole shapes

def test_dragging_an_edge_moves_the_shape(draw):
    draw.drag((0, 5), (21, 14))
    assert draw.corners() == ((15, 5), (25, 5), (25, 15), (15, 15)) and draw.doc.undo_label == "Move Design"
    do(draw.window, "undo")
    assert draw.corners() == SQUARE


def test_scrolling_while_dragging_does_not_shift_the_shape(draw):
    draw.drag((0, 5), (10, 5), drop=False)
    assert draw.canvas.corners[0] == (5, -5) and draw.corners() == SQUARE      # shown, not yet done
    draw.canvas._look_at(20, 10, draw.canvas.scale_now)
    draw.release((20, 5))
    assert draw.corners() == ((15, -5), (25, -5), (25, 5), (15, 5))


def test_clicking_an_outline_selects_it(draw):
    walk = draw.add("Walk", "pathway", ((20, -20), (30, -20), (30, 20), (20, 20)))
    draw.click((5, 0))
    assert draw.window.workspace.selected_id == draw.bed and draw.corners() == SQUARE       # selected, not changed
    assert draw.window.tree.currentItem().text(0) == "Bed"
    draw.click((25, 0))                         # inside a design selects it too
    assert draw.window.workspace.selected_id == walk
    draw.click((40, 35))                        # empty space changes nothing
    assert draw.window.workspace.selected_id == walk
    draw.click((50, 30))
    assert draw.window.workspace.selected_id == draw.home and draw.canvas.active is None
    draw.drag((25, 20), (25, 30))               # select and move in one go
    assert draw.window.workspace.selected_id == walk and draw.corners(walk)[0] == (20, -10)


def test_clicking_inside_finds_the_design_on_top(draw):
    lawn = draw.add("Lawn", "turf grass", ((-30, -30), (30, -30), (30, 30), (-30, 30)))
    draw.move((0, 3))
    assert draw.status[0] == "Click to select Bed."
    draw.click((0, 3))                          # Lawn is on top while selected, but Bed belongs above it
    assert draw.window.workspace.selected_id == draw.bed
    draw.click((20, 0))
    assert draw.window.workspace.selected_id == lawn and draw.corners(lawn)[0] == (-30, -30)
    draw.press((0, 3))
    draw.move((10, 20), LEFT)                   # dragging pans instead
    draw.release((10, 20))
    assert draw.window.workspace.selected_id == lawn


def test_moving_a_region_takes_its_contents_along(draw):
    yard = draw.doc.add_region(draw.home)
    draw.doc.set_corners(yard, ((-20, -20), (20, -20), (20, 20), (-20, 20)))
    inner = draw.doc.add_region(yard)
    draw.doc.set_corners(inner, ((-10, 5), (10, 5), (10, 15), (-10, 15)))
    herbs = draw.add("Herbs", "plants", ((-5, 5), (5, 5), (5, 10), (-5, 10)), parent=inner)
    draw.select(yard)
    draw.drag((0, 20), (10, 25), drop=False)
    assert draw.canvas._items[herbs].pos().toTuple() == (10, 5) and draw.canvas._items[draw.bed].pos().toTuple() == (0, 0)
    draw.release((10, 25))
    assert [draw.corners(n)[0] for n in (yard, inner, herbs, draw.bed)] == [(-10, -15), (0, 10), (5, 10), (-5, -5)]
    assert draw.doc.undo_label == "Move Region"
    do(draw.window, "undo")
    assert draw.corners(herbs)[0] == (-5, 5)
    draw.drag((20, 20), (30, 30))               # moving one vertex takes nothing along
    assert draw.corners(yard)[2] == (30, 30) and draw.corners(herbs)[0] == (-5, 5)


def test_double_clicking_an_outline_only_selects(draw):
    draw.add("Walk", "pathway", ((20, -20), (30, -20), (30, 20), (20, 20)))
    draw.click((5, 0))
    draw._send(QEvent.Type.MouseButtonDblClick, (5, 0), LEFT, LEFT)
    draw.release((5, 0))
    assert draw.corners() == SQUARE


def test_reset_polygon(draw):
    draw.drag((5, 5), (20, 20))
    draw.panel.reset.click()
    assert draw.corners() == SQUARE and draw.doc.undo_label == "Reset Shape"
    draw.select(draw.home)
    assert not draw.panel.reset.isEnabled()


def test_clicking_the_canvas_finishes_a_name(draw):
    do(draw.window, "new_design")
    QTest.keyClicks(draw.window.tree.name_field, "Herbs")
    QTest.mouseClick(draw.canvas.viewport(), LEFT, pos=draw.canvas.screen((30, 30)).toPoint())
    QTest.qWait(10)
    assert draw.window.workspace.node.name == "Herbs"


# Grid and snapping

def test_grid_lines():
    assert grid_steps(5, 4) == (5, ())
    assert grid_steps(5, 8) == (5, (1,))        # one-foot lines once there is room, and then half-foot lines
    assert grid_steps(5, 16) == grid_steps(5, 400) == (5, (1, .5))
    assert grid_steps(5, 1) == (20, ())         # doubled until they are far enough apart
    assert grid_steps(1, 40) == (1, (.5,)) and grid_steps(2, 40) == (2, (1, .5)) and grid_steps(10, 40) == (10, (2, 1, .5))
    assert grid_steps(5, 16, True) == (5, (1, .5)) and grid_steps(5, 80, True) == (5, (1, .5, .1))


@pytest.mark.parametrize("metric,width,height", [(False, 45, 33), (True, 45, 33), (False, 40.7, 31.3)])
def test_a_vertex_can_reach_the_edges_of_the_project(draw, metric, width, height):
    """Its corner is at 22.5, 16.5, between the grid lines."""
    unit = FEET_PER_METER if metric else 1
    draw.doc.set_units(metric=metric)
    draw.doc.set_size(width * unit, height * unit)
    draw.canvas.fit_project()
    corner = width * unit / 2, height * unit / 2
    near = corner[0] - .1 * unit, corner[1] - .1 * unit
    draw.drag((5, 5), near)
    assert draw.corners()[2] == pytest.approx(corner)
    draw.drag(draw.corners()[0], (-near[0], -near[1]))
    assert draw.corners()[0] == pytest.approx((-corner[0], -corner[1]))


def test_the_tree_shows_the_type_of_a_design(draw):
    def picture():
        return draw.window.tree.item_for(draw.doc, draw.bed).icon(0).pixmap(16, 16).toImage()
    pictures = []
    for kind in DESIGN_TYPES:
        draw.doc.set_design_type(draw.bed, kind)
        assert picture() not in pictures
        pictures.append(picture())


def test_half_foot_steps(draw):
    draw.canvas._look_at(0, 0, 20)
    draw.move((0, 0))
    assert "Snaps to 0.5 ft" in draw.status[1]
    draw.drag((5, 5), (6.6, 7.4))
    assert draw.corners()[2] == (6.5, 7.5)


@pytest.mark.parametrize("key", [Qt.Key.Key_Delete, Qt.Key.Key_Backspace])
def test_the_delete_key_deletes_a_vertex(draw, key):
    QTest.keyClick(draw.canvas, key)
    assert draw.corners() == SQUARE                             # no vertex is selected
    draw.click((5, 5))
    draw.move((9, 9))
    assert "Delete removes it" in draw.status[0]
    QTest.keyClick(draw.canvas, key)
    assert draw.corners() == (SQUARE[0], SQUARE[1], SQUARE[3]) and draw.canvas.vertex is None and not draw.canvas.carrying
    assert draw.doc.undo_label == "Delete Vertex"
    draw.click((5, -5))
    assert "Delete removes it" not in draw.status[0]
    QTest.keyClick(draw.canvas, key)                            # a triangle stays a triangle
    assert len(draw.corners()) == 3


def test_deleting_a_picked_up_vertex_from_the_console(draw):
    draw.click((5, 5))
    draw.move((9, 9))
    console = draw.window.console.commands
    console.input.setText("del")
    console.run()
    assert draw.corners() == (SQUARE[0], SQUARE[1], SQUARE[3]) and draw.canvas.vertex is None and not draw.canvas.carrying


def test_snapping_follows_the_lines_on_screen(draw):
    assert "Snaps to 5 ft" in draw.status[1]
    draw.canvas.zoom(2)
    assert "Snaps to 1 ft" in draw.status[1]
    draw.drag((5, 5), (7.2, 8.9))
    assert draw.corners()[2] == (7, 9)
    do(draw.window, "show_grid")
    assert not draw.panel.grid.isChecked() and "Snap off" in draw.status[1]
    draw.drag((7, 9), (6.3, 8.4))
    assert draw.corners()[2] == pytest.approx((6.3, 8.4), abs=.02)


def test_meters(draw):
    draw.doc.set_units(metric=True)
    draw.drag((5, 5), (5.4 * FEET_PER_METER, 4.8 * FEET_PER_METER))
    assert draw.corners()[2] == pytest.approx((5.5 * FEET_PER_METER, 5 * FEET_PER_METER))
    assert "Snaps to 0.5 m" in draw.status[1] and "m²" in draw.status[1]


# Looking around

def test_zoom_is_about_the_mouse(draw):
    c = draw.canvas
    draw.move((30, 20))
    before = c.screen((30, 20))
    do(draw.window, "zoom_in")
    after = c.screen((30, 20))
    assert abs(before.x() - after.x()) < 1.5 and abs(before.y() - after.y()) < 1.5
    old = c.scale_now
    at = c.screen((30, 20))
    QApplication.sendEvent(c.viewport(), QWheelEvent(
        at, QPointF(c.viewport().mapToGlobal(at)), QPoint(), QPoint(0, 120), Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    assert c.scale_now == pytest.approx(old * 1.25)


def test_fitting(draw):
    c, size = draw.canvas, draw.canvas.viewport().size()

    def inside(*points):
        return all(0 < c.screen(p).x() < size.width() and 0 < c.screen(p).y() < size.height() for p in points)
    everything = ((-50, -40), (50, 40))
    assert inside(*everything)
    do(draw.window, "fit_design")
    assert inside(*SQUARE) and not inside(*everything)
    do(draw.window, "fit_project")
    draw.doc.set_size(300, 200)                 # stays fitted when the size changes
    assert inside((-150, -100), (150, 100))
    for _ in range(60):
        c.zoom_out()
    assert c.scale_now > 0 and inside(*everything)
    for _ in range(99):
        c.zoom_in()
    assert c.scale_now <= 400


def test_dragging_empty_space_pans_and_is_not_an_edit(draw):
    steps, was = draw.doc.undo_label, draw.canvas.screen((0, 0))
    draw.press((25, 20))
    at = draw.canvas.screen((25, 20)) + QPointF(60, 30)
    view = draw.canvas.viewport()
    QApplication.sendEvent(view, QMouseEvent(QEvent.Type.MouseMove, at, QPointF(view.mapToGlobal(at)),
                                             Qt.MouseButton.NoButton, LEFT, Qt.KeyboardModifier.NoModifier))
    draw.release((25, 20))
    now = draw.canvas.screen((0, 0))
    assert abs(now.x() - was.x() - 60) < 1.5 and abs(now.y() - was.y() - 30) < 1.5
    assert draw.doc.undo_label == steps


def test_the_view_is_saved_with_the_project(draw, tmp_path):
    draw.canvas.zoom(3)
    draw.canvas.toggle("origin")
    draw.window.workspace.save(draw.doc, tmp_path / "a.rgp")
    assert not draw.doc.modified
    again = Document.open(tmp_path / "a.rgp")
    assert again.ui_state["canvas"] == draw.doc.ui_state["canvas"] and again.ui_state["canvas"]["origin"] is False


def test_an_unreadable_view_is_ignored(draw):
    for bad in ("big", {"scale": -1, "x": "left", "grid": 3}):
        draw.doc.ui_state["canvas"] = bad
        draw.canvas.refresh()
        assert draw.canvas.grid and draw.canvas.scale_now > 0


# What is drawn

def test_colors_and_stacking(draw):
    lawn = draw.add("Lawn", "turf grass", ((-30, -30), (30, -30), (30, 30), (-30, 30)))     # added last
    draw.select(draw.home)
    draw.canvas.toggle("grid")
    order = [n.name for n in draw.canvas._stack()]
    assert order == ["Lawn", "Bed"]
    bed, grass, bare = draw.color((3, 3)), draw.color((20, 20)), draw.color((40, 35))
    assert bare.name() == "#fbfbfa" and bed != grass != bare and bed.green() > bed.red() and grass.lightness() > bed.lightness()
    draw.select(lawn)
    assert [n.name for n in draw.canvas._stack()] == ["Lawn", "Bed"]     # what lies inside stays on top
    draw.doc.set_corners(lawn, ((3, -30), (30, -30), (30, 30), (3, 30)))
    assert draw.canvas._stack()[-1].name == "Lawn"      # otherwise the one being edited does
    draw.doc.undo()
    draw.doc.set_included(lawn, False)
    assert draw.color((20, 20)).lightness() > grass.lightness()


def test_size_shows_while_shaping(draw):
    assert draw.status[1].startswith("10 x 10 ft   |   100 sq ft")
    draw.drag((5, 5), (5, 15), drop=False)
    assert draw.status[1].startswith("10 x 20 ft   |   150 sq ft") and "Release" in draw.status[0]
    assert Polygon(list(draw.corners())).area == 100
    draw.release((5, 15))


def test_projects_keep_apart(draw):
    draw.canvas.toggle("grid")
    other = draw.window.workspace.new_project()
    assert draw.canvas.grid and draw.canvas.active is None and set(draw.canvas._items) == {other.project.id}
    draw.select(draw.bed)
    assert not draw.canvas.grid
    for document in (draw.doc, other):
        draw.window.workspace.close(document)
    assert draw.canvas.project is None and not draw.panel.grid.isEnabled()
    draw.canvas.viewport().grab()
    draw.canvas.zoom_in()


def test_nearest_on_outline():
    assert nearest_on_outline(SQUARE, 7, 1) == (2, 1, (5, 1))
    assert nearest_on_outline(SQUARE, -5, -9)[2] == (-5, -5)


def test_example_4_yard(draw):
    """Part 1 and the shapes of Part 2, drawn with the mouse on the one-foot grid."""
    draw.doc.delete(draw.bed)
    yard = draw.doc.add_region(draw.home)
    assert Polygon(list(draw.corners(yard))).area == 98 * 78
    draw.canvas.zoom(2)
    shapes = {"House": ("building", -20, 8, 20, 36), "Driveway": ("hard surface", 30, -32, 42, 8),
              "Front Walk": ("pathway", -2, -26, 2, 8), "Lawn": ("turf grass", -46, -36, 30, 7),
              "Left Bed": ("plants", -20, 2, -2, 8)}
    for name, (kind, left, bottom, right, top) in shapes.items():
        node = draw.add(name, kind, parent=yard)
        for i, corner in enumerate(((left, bottom), (right, bottom), (right, top), (left, top))):
            draw.drag(draw.corners(node)[i], corner)
        assert draw.corners(node) == ((left, bottom), (right, bottom), (right, top), (left, top))
    assert draw.status[1].startswith("18 x 6 ft   |   108 sq ft")
    do(draw.window, "duplicate")
    copy = draw.window.workspace.selected_id
    assert draw.corners(copy)[0] == (-18, 0)            # moved a little, so that it does not hide the original
    draw.drag((-5, 0), (15, 2))
    assert draw.corners(copy) == ((2, 2), (20, 2), (20, 8), (2, 8))
    assert [n.name for n in draw.canvas._stack()][:5] == ["Region 1", "Lawn", "Driveway", "Front Walk", "House"]


def test_water_is_drawn_like_a_planting_bed(draw):
    """Above every other type. Between water and beds, the tree decides."""
    pond = draw.add("Pond", "water", corners=SQUARE)
    bridge = draw.add("Bridge", "pathway", corners=SQUARE)
    late_bed = draw.add("Late Bed", corners=SQUARE)
    house = draw.add("House", "building", corners=SQUARE)
    draw.select(draw.home)
    assert [n.id for n in draw.canvas._stack()] == [bridge, house, draw.bed, pond, late_bed]
    draw.doc.delete(late_bed)
    draw.doc.delete(draw.bed)
    draw.doc.delete(house)
    draw.doc.delete(bridge)
    shown = draw.color((2.5, 2.5))
    assert shown.blue() > shown.green() > shown.red()
    assert draw.window.plans.get(draw.doc.project.find(pond)) is None       # no plants


# Labels

def label(draw, node=None):
    """The middle of a label, in feet."""
    return draw.canvas._place(draw.canvas._name_box(draw.doc.project.find(node or draw.bed)).center())


def near(a, b):
    return a == pytest.approx(b, abs=.2)


def test_move_label_with_two_clicks(draw):
    x, y = label(draw)
    do(draw.window, "move_label")
    assert draw.window.actions_by_name["move_label"].isChecked() and "pick it up" in draw.status[0]
    draw.click((x + 1, y))                      # not quite in its middle, so it must not jump
    assert near(label(draw), (x, y)) and draw.doc.project.find(draw.bed).label is None
    draw.move((-60, 45))
    assert near(label(draw), (-61, 45))
    draw.click((-60, 45))                       # even outside the project
    assert near(draw.doc.project.find(draw.bed).label, (-61, 45)) and draw.doc.undo_label == "Move Label"
    assert not draw.canvas.moving_label and not draw.window.actions_by_name["move_label"].isChecked()
    draw.move((0, 0))
    assert near(label(draw), (-61, 45)) and draw.corners() == SQUARE
    do(draw.window, "undo")
    assert near(label(draw), (x, y))


def test_move_label_by_dragging_or_from_anywhere(draw):
    do(draw.window, "move_label")
    draw.drag(label(draw), (0, 0))
    assert near(label(draw), (0, 0)) and not draw.canvas.moving_label
    do(draw.window, "move_label")
    draw.click((30, 30))                        # not on the label: it comes to the mouse
    draw.click((25, 30))
    assert near(label(draw), (25, 30))


def test_escape_cancels_moving_a_label(draw):
    start = label(draw)
    for clicks in (0, 1):
        do(draw.window, "move_label")
        for _ in range(clicks):
            draw.click(start)
        draw.move((30, 30))
        QTest.keyClick(draw.canvas, Qt.Key.Key_Escape)
        assert not draw.canvas.moving_label and near(label(draw), start) and draw.doc.undo_label != "Move Label"
    do(draw.window, "move_label")
    do(draw.window, "move_label")               # choosing it again cancels too
    draw.click((30, 30))
    assert near(label(draw), start)


def test_a_label_goes_with_its_shape(draw):
    yard = draw.doc.add_region(draw.home)
    draw.doc.set_corners(yard, ((-20, -20), (20, -20), (20, 20), (-20, 20)))
    herbs = draw.add("Herbs", parent=yard)
    draw.doc.set_label(herbs, (0, 30))
    draw.doc.set_label(yard, (0, -30))
    draw.select(yard)
    draw.drag((0, 20), (10, 25), drop=False)
    assert near(label(draw, herbs), (10, 35)) and near(label(draw, yard), (10, -25))
    draw.release((10, 25))
    assert near(label(draw, herbs), (10, 35)) and near(label(draw, yard), (10, -25))
    copy = draw.doc.duplicate(herbs)
    assert draw.doc.project.find(copy).label == (12, 33)
    draw.doc.reset_shape(herbs)
    assert draw.doc.project.find(herbs).label is None


def test_labels_are_saved(draw, tmp_path):
    draw.doc.set_label(draw.bed, (3, 4.5))
    draw.doc.set_label(draw.home, (0, 50))      # the project's own label can be moved too
    draw.doc.save(tmp_path / "a.rgp")
    again = Document.open(tmp_path / "a.rgp").project
    assert again.find(draw.bed).label == (3, 4.5) and again.label == (0, 50) and again == draw.doc.project


def test_fit_shortcuts(draw):
    draw.canvas.zoom(3)
    fitted = draw.canvas._fitting(100, 80)
    QTest.keyClick(draw.window, Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert draw.canvas.scale_now == pytest.approx(fitted)
    QTest.keyClick(draw.window, Qt.Key.Key_2, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert draw.canvas.scale_now > 2 * fitted


def shown(draw):
    return {draw.doc.project.find(i).name: place for i, place in draw.canvas._names().items()}


def test_where_labels_start(draw):
    house = draw.add("House", "building", ((-20, 10), (20, 10), (20, 38), (-20, 38)))
    draw.add("Lawn", "turf grass", ((-46, -36), (30, -36), (30, 7), (-46, 7)))
    walk = draw.add("Front Walk", "pathway", ((8, -26), (12, -26), (12, 7), (8, 7)))
    yard = draw.doc.add_region(draw.home)
    draw.select(draw.home)
    names = shown(draw)
    assert set(names) == {"House", "Lawn", "Front Walk", "Bed", "Region 1"}         # the project's own name is not shown
    assert near(label(draw, house), (0, 24))
    assert label(draw)[1] < -5                                                      # below the bed
    assert names["Front Walk"][1] and not names["Lawn"][1]                          # only the narrow one reads upward
    lawn = names["Lawn"][0]
    for other in (draw.bed, walk):
        assert not draw.canvas._outline(draw.doc.project.find(other)).boundingRect().intersects(lawn)
    assert label(draw, yard)[1] == pytest.approx(39, abs=.2)                        # on its outline
    boxes = [box for box, _ in names.values()]
    assert not any(a.intersects(b) for a in boxes for b in boxes if a is not b)


def test_a_label_without_room_shows_when_pointed_at(draw):
    post = draw.add("A very long name for a post", "building", ((30, 30), (31, 30), (31, 31), (30, 31)))
    assert "A very long name for a post" in shown(draw)         # selected
    draw.select(draw.home)
    draw.move((-40, -30))
    assert "A very long name for a post" not in shown(draw)
    draw.move((30.5, 30.5))
    assert "A very long name for a post" in shown(draw)
    draw.move((-40, -30))
    draw.doc.set_label(post, (40, 0))
    assert "A very long name for a post" in shown(draw)         # placed by the user


def test_the_project_name_shows_once_placed(draw):
    draw.select(draw.home)
    assert "Untitled Project" not in shown(draw)
    do(draw.window, "move_label")
    draw.click(label(draw, draw.home))
    draw.click((0, 50))
    assert "Untitled Project" in shown(draw) and near(label(draw, draw.home), (0, 50))


@pytest.mark.parametrize("mode", ["edit", "movie"])
def test_north_arrow_points_clockwise_from_the_top(draw, mode):
    canvas = draw.canvas
    draw.window.workspace.select(draw.doc, draw.home)
    if mode == "movie":
        canvas.set_month(7)
    plain = canvas.viewport().grab().toImage()

    def dark_spots():
        """Where the arrow and its N are dark, in pixels from the middle of their circle."""
        image = canvas.viewport().grab().toImage()
        ratio, left = image.devicePixelRatio(), canvas.viewport().width() - 36
        return [(x, y) for x in range(-25, 26) for y in range(-25, 26)
                if image.pixelColor(int((left + x) * ratio), int((36 + y) * ratio)).lightness() < 90]
    for angle, (right, down) in ((0, (0, -1)), (90, (1, 0)), (180, (0, 1)), (270, (-1, 0))):
        draw.doc.set_north(angle)
        ahead = [x * right + y * down for x, y in dark_spots()]
        assert max(ahead) >= 20 and -19 <= min(ahead) <= -15, angle     # the N is beyond the tip; the tail is opposite
    draw.doc.set_north(None)
    assert canvas.viewport().grab().toImage() == plain


def test_a_design_inside_another(draw):
    """It is drawn over the outer one, can be clicked, and takes its space, whatever the types."""
    outer = draw.add("Outer", "plants", ((-30, -30), (30, -30), (30, 30), (-30, 30)))
    draw.doc.delete(draw.bed)
    draw.select(outer)
    draw.canvas.toggle("grid")
    green = draw.color((-10, -10))
    patio = draw.add("Patio", "hard surface", ((0, 0), (20, 0), (20, 20), (0, 20)))
    draw.select(outer)
    assert [n.name for n in draw.canvas._stack()] == [n.name for n in stacked(draw.doc.project)] == ["Outer", "Patio"]
    assert draw.status[1].startswith("60 x 60 ft   |   3,200 sq ft")
    paved = draw.color((10, 10))
    assert draw.color((-10, -10)) == green != paved and abs(paved.red() - paved.green()) < 4      # no green shines through
    assert draw.canvas._around((10, 10)).id == patio and draw.canvas._around((-10, -10)).id == outer


def test_a_shared_edge_moves_the_selected_design(draw):
    outer = draw.add("Outer", "plants", ((-30, -30), (30, -30), (30, 30), (-30, 30)))
    draw.add("Pond", "water", ((10, -10), (30, -10), (30, 10), (10, 10)))
    draw.select(outer)
    assert draw.canvas._hit(draw.canvas.screen((30, 3)))[0].id == outer
