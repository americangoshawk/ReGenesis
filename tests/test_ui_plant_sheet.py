"""Importing a spreadsheet from My Plants, used the way a person would."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox
from test_ui_main_window import do
from test_ui_selector import User

from regenesis.ui.plant_form import MyPlantsWindow
from regenesis.ui.plant_sheet_window import SheetWindow

HEAD = "Scientific name,Common names,Sun,Soil moisture,Height to (ft)\n"


@pytest.fixture
def user(window, monkeypatch, tmp_path):
    """work(use) opens My Plants, and the next preview runs use(preview)."""
    user = User(window)
    user.path, user.told = tmp_path / "plants.csv", []
    for kind in ("warning", "information"):
        monkeypatch.setattr(QMessageBox, kind, lambda *a: user.told.append(a[2]))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(user.path), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "plants"), ""))

    def work(use, way="Import Spreadsheet..."):
        monkeypatch.setattr(SheetWindow, "exec", use)

        def run(page):
            user.page = page
            if way == "Import...":
                page.bring.click()
            else:
                next(a for a in page.many.menu().actions() if a.text() == way).trigger()
        monkeypatch.setattr(MyPlantsWindow, "exec", run)
        do(window, "my_plants")
    user.work = work
    return user


def test_from_blank_to_plants(user):
    user.work(None, "Save Blank Spreadsheet...")
    assert "plants.csv" in user.told[0] and "Import Spreadsheet" in user.told[0]
    text = user.path.read_text(encoding="utf-8-sig")
    assert "Height to (ft)" in text
    user.work(None)
    assert "no plants yet" in user.told[1]
    head = text.splitlines()[0]
    row = ["Hypoxis hirsuta", "", "full sun", "Medium", "", "1"]
    user.path.write_text(f"{head}\n{','.join(row)}\n")

    def use(page):
        assert page.add.text() == "Add 1 Plant"
        page.add.click()
    user.work(use)
    assert set(user.window.preferences.mine.added) == {"MY-hypoxis-hirsuta"} and user.page.list.topLevelItemCount() == 1
    assert "MY-hypoxis-hirsuta" in user.window.plans.planner.db.plants


def test_only_ticked_rows_are_added(user):
    user.path.write_text(HEAD + "Hypoxis hirsuta,,full sun,Medium,1\nAsclepias syriaca,,full sun,Medium,4\n"
                         "Aralia nudicaulis,,moon,Medium,1\nExampla una,,shade,Wet,1\n,una,shade,Wet,1\n")

    def use(page):
        assert [r.number for r in page.ticked] == [2, 3] and page.add.text() == "Add 2 Plants"
        rows = {i.text(1): i for i in page.items}
        for number in ("4", "5"):
            assert not rows[number].flags() & Qt.ItemFlag.ItemIsUserCheckable
        assert "moon" in rows["4"].text(2)
        rows["2"].setCheckState(0, Qt.CheckState.Unchecked)
        assert page.add.text() == "Add 1 Plant"
        page.add.click()
    user.work(use, "Import...")
    assert set(user.window.preferences.mine.added) == {"MY-asclepias-syriaca"}


def test_correct_and_check_again(user):
    user.path.write_text(HEAD + "Hypoxis hirsuta,,moon,Medium,1\n")

    def use(page):
        assert not page.add.isEnabled() and page.add.text() == "Add Plants"
        user.path.write_text("nonsense")
        page.again.click()
        assert "no column" in user.told[-1] and len(page.items) == 1
        user.path.write_text(HEAD + "Hypoxis hirsuta,,full sun,Medium,1\n")
        page.again.click()
        assert page.add.isEnabled()
        page.reject()
    user.work(use)
    assert not user.window.preferences.mine


def test_changes_must_be_ticked(user):
    user.path.write_text(HEAD + "Hypoxis hirsuta,,full sun,Medium,1\n")
    user.work(lambda page: page.add.click())
    user.path.write_text(HEAD + "Hypoxis hirsuta,,full sun,Medium,2\n")

    def use(page):
        assert not page.ticked
        page.items[0].setCheckState(0, Qt.CheckState.Checked)
        assert page.add.text() == "Change 1 Plant"
        page.add.click()
    user.work(use)
    assert user.window.preferences.mine.added["MY-hypoxis-hirsuta"]["height_max_ft"] == 2


def test_a_failed_save_keeps_the_preview_open(user):
    prefs = user.window.preferences
    prefs.plants_file = prefs.plants_file.parent / "settings.json" / "my_plants.json"       # a file is in the way
    user.path.write_text(HEAD + "Hypoxis hirsuta,,full sun,Medium,1\n")
    results = []
    user.work(lambda page: (page.add.click(), results.append(page.result())))
    assert "could not be saved" in user.told[0] and not prefs.mine and results == [0]


def test_metric_template(user):
    user.doc.set_units(metric=True)
    user.work(None, "Save Blank Spreadsheet...")
    assert "Height to (m)" in user.path.read_text(encoding="utf-8-sig")
