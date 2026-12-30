"""Examples 1 and 5 from SPEC.md, Appendix-4, done by hand: with the real plants, typing and clicking."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from test_ui_macro import User
from test_ui_properties import wait_for
from test_walkthroughs import BUTTON, DATA, box, pytestmark  # noqa: F401

from regenesis.core.databases import Databases
from regenesis.core.storage import Storage
from regenesis.ui.main_window import MainWindow


@pytest.fixture
def user(app, tmp_path):
    storage = Storage(tmp_path / "home")
    storage.write("settings", {"database": str(DATA)})
    window = MainWindow(storage)
    window.show()
    window.activateWindow()
    app.processEvents()
    assert Databases(storage).default == DATA
    user = Gardener(window)
    yield user
    window.workspace.documents.clear()
    window.close()


class Gardener(User):
    def __init__(self, window):
        super().__init__(window)
        self.doc.set_location(44.02, -92.47, window.plans.planner.db)

    def listed(self):
        self.pause()
        assert self.macro.count.text() == f"{self.panel.model.rowCount()} plants matched"
        return self.panel.model.rowCount()

    def quantities(self):
        """What the Plant Selector shows for the plants that are on, by scientific name."""
        self.pause()
        rows = [r for r in self.panel.model.rows if not isinstance(r, str) and r.on]
        return {r.plant.scientific_name: r.quantity for r in rows}

    def turn_on(self, name):
        """Find a plant, click it and press the space bar."""
        self.panel.find.setText(name)
        index = self.list.currentIndex()
        QTest.mouseClick(self.list.viewport(), Qt.MouseButton.LeftButton, pos=self.list.visualRect(index).center())
        self.key(Qt.Key.Key_Space)
        self.key(Qt.Key.Key_Escape)

    def rewrite(self, line, text):
        """Replace a line, which is counted from 1. An empty text removes it."""
        lines = self.edit.toPlainText().split("\n")
        lines[line - 1:line] = [text] if text else []
        self.edit.setPlainText("\n".join(lines))


def test_example_1_front_bed(user):
    user.doc.set_corners(user.bed, box(24, 6))
    assert user.listed() == 217
    user.doc.set_property(user.bed, "max_height_ft", 4.0)
    assert user.listed() == 170
    user.type("exclude genus=Carex")
    assert user.listed() == 150
    user.type("\ncount little bluestem 5\nweight prairie smoke 2x")
    clicks = ("Asclepias tuberosa", "Rudbeckia hirta", BUTTON, "Symphyotrichum oolentangiense", "Dalea purpurea")
    for name in clicks:
        user.turn_on(name)
    assert user.quantities() == {"Schizachyrium scoparium": 5, "Geum triflorum": 15, **dict.fromkeys(clicks, 7)}
    assert len(user.window.plans.get(user.design).layout.plants) == 55 and not user.messages()
    boxes = user.canvas._plants[user.bed]._groups.values()
    assert sum(map(len, boxes)) == 55


def test_example_1_blooms_all_season(user):
    """Both beds in the Bloom Movie: April to October, with something in bloom every month."""
    user.doc.set_corners(user.bed, box(24, 6))
    user.doc.set_macro(user.bed, "exclude genus=Carex\ncount little bluestem 5\nweight prairie smoke 2x\nweight butterfly weed 1x\n"
                       "weight black-eyed susan 1x\nweight sky blue aster 1x\nweight purple prairie clover 1x")
    back = user.doc.add_design(user.doc.project.id)
    user.doc.set_corners(back, tuple((x, y - 15) for x, y in box(20, 9)))
    user.doc.set_property(back, "sun", "part shade")
    user.doc.set_macro(back, "count sweet joe pye weed 3\nweight wild blue phlox 2x\nweight pennsylvania sedge 2x")
    user.select(user.doc.project.id)
    wait_for(lambda: not user.window.plans.busy)
    user.window.canvas_panel.viewer.click()
    bar = user.window.canvas_panel.blooms
    assert bar.months == range(4, 11) and len(user.canvas._plants) == 2
    for month in bar.months:
        assert any(month in b.months for item in user.canvas._plants.values() for b in item.blooms), month


def test_example_5_macros(user):
    user.doc.set_corners(user.bed, box(14, 12))
    assert user.listed() == 217 and user.quantities() == {}
    user.type("exclude genus=Solidago")
    assert user.listed() == 212
    user.type("\ninclude Solidago rigida")
    assert user.listed() == 213
    user.type("\ncount compass plant 2\ncount rose milkweed 3\nweight little bluestem 3x\nweight prairie blazing star 2x"
              "\nweight golden alexanders 2x")
    user.pause()
    assert any("'golden alexanders' matches 2 plants" in m for m in user.messages())
    user.rewrite(7, "weight Zizia aurea 2x")
    names = ("Silphium laciniatum", "Asclepias incarnata", "Schizachyrium scoparium", "Liatris pycnostachya", "Zizia aurea",
             "Oligoneuron rigidum")
    assert user.quantities() == dict(zip(names, (2, 3, 11, 7, 7, 3))) and not user.messages()

    user.edit.moveCursor(user.edit.textCursor().MoveOperation.End)
    user.type("\ncount little bluestem 5")
    assert user.quantities() == dict(zip(names, (2, 3, 5, 15, 15, 7))) and user.color(4, 0)[1]
    user.rewrite(3, "count compass plant 20")
    user.pause()
    (error,) = user.messages()
    assert "Compass Plant" in error and "of 20 placed. All of them would fit at spacing" in error
    user.rewrite(3, "count compass plant 2")
    user.rewrite(8, "count little bluestem 5\nexclude aster")
    assert user.listed() == 200
    user.rewrite(9, "exclude Asclepias")
    assert user.listed() == 205 and "excluded by line 9" in user.edit.explain(3, 8) and "1 warning" in user.macro.state.text()
