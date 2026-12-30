"""Adding and modifying plants, used the way a person would."""
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from test_ui_main_window import do
from test_ui_properties import wait_for
from test_ui_selector import User

from regenesis.core.database import Database
from regenesis.core.my_plants import MyPlants
from regenesis.ui.main_window import MainWindow
from regenesis.ui.plant_form import MyPlantsWindow, PlantForm
from regenesis.ui.plant_windows import PlantInfo

GOLD = {"scientific_name": "Hypoxis hirsuta", "common_names": ["Goldstar"], "sun": ["full sun"], "soil_moisture": ["Medium"],
        "height_min_ft": 1, "height_max_ft": 1, "native_states": ["XX"]}


@pytest.fixture
def user(window, monkeypatch):
    """form(use) makes the next Add or Modify window run use(form) and then click its default button."""
    user = User(window)
    user.used = []

    def form(use, save=True):
        def run(shown):
            use(shown)
            shown._check()
            user.used.append(shown)
            if save and shown.save.isEnabled():
                shown.save.click()
                return 1
            return 0
        monkeypatch.setattr(PlantForm, "exec", run)
    user.form = form
    user.mine = lambda: window.preferences.mine
    return user


def fill_gold(form):
    QTest.keyClicks(form.names, "Goldstar")
    QTest.keyClicks(form.scientific, "Hypoxis hirsuta")
    QTest.keyClicks(form.states, "mn, XX")
    form.sun.boxes["full sun"].click()
    form.moisture.boxes["Medium"].click()
    QTest.keyClicks(form.high, "1")


def test_add_plant_needs_four_things(user):
    seen = []

    def use(form):
        form._check()
        seen.append(form.save.isEnabled())
        for step in (lambda: QTest.keyClicks(form.names, "Oma's Peony; Peony"), form.sun.boxes["full sun"].click, form.moisture.boxes["Wet"].click,
                     lambda: QTest.keyClicks(form.low, "2")):
            step()
            form._check()
            seen.append(form.save.isEnabled())
        assert "introduce line" in form.effects.text() and "default spread, 1 ft" in form.effects.text()
    user.form(use)
    do(user.window, "add_plant")
    assert seen == [False, False, False, False, True]
    (plant_id, values), = user.mine().added.items()
    assert plant_id == "MY-oma-s-peony" and values["common_names"] == ["Oma's Peony", "Peony"]
    assert "water_depths" not in values and values["scientific_name"] == "Oma's Peony" and values["height_min_ft"] == values["height_max_ft"] == 2
    assert plant_id in user.window.plans.planner.db.plants


def test_a_known_wild_plant_fills_itself_in(user):
    def use(form):
        QTest.keyClicks(form.lookup, "common milkw")
        finder = form.lookup.completer()
        assert finder.completionCount() >= 1 and finder.currentCompletion() == "Common Milkweed (Asclepias syriaca)"
        finder.activated[str].emit(finder.currentCompletion())
        assert form.scientific.text() == "Asclepias syriaca" and form.family.text() == "Apocynaceae" and "MN" in form.states.text()
        form.sun.boxes["full sun"].click()
        form.moisture.boxes["Medium"].click()
        QTest.keyClicks(form.low, "3")
        QTest.keyClicks(form.high, "4")
    user.form(use)
    do(user.window, "add_plant")
    values = user.mine().added["MY-asclepias-syriaca"]
    assert values["bloom_form_base"] == "umbel" and values["web_page"].endswith("/ASSY") and values["height_max_ft"] == 4


def test_added_plant_is_offered_everywhere_but_off(user):
    other = user.window.workspace.new_project()
    other.set_location(45.5, -98.5, user.window.plans.planner.db)
    second = other.add_design(other.project.id)
    user.select(user.bed)
    user.click("una")
    user.key(Qt.Key.Key_Space)
    before = user.rows()
    user.form(lambda form: (form.states.setText("XX"), fill_gold(form), form.states.setText("XX")), save=True)
    # XX is not a real state, so the form refuses it; enter the plant directly instead
    do(user.window, "add_plant")
    assert not user.mine() and "Not known: XX" in user.used[0].effects.text()
    user.window.preferences.save_plants(MyPlants().add("MY-hypoxis-hirsuta", GOLD))
    assert user.rows() == before | {"Goldstar": "–"}
    user.window.workspace.select(other, second)
    assert user.rows()["Goldstar"] == "–"


def test_wrong_entries_are_refused(user):
    def use(form):
        fill_gold(form)
        form.states.setText("MN")
        form._check()
        assert form.save.isEnabled()
        for field, wrong, right in ((form.high, "0", "1"), (form.low, "3", "1"), (form.texts["web_page"], "example.org", ""),
                                    (form.scientific, "Exampla una", "Hypoxis hirsuta"), (form.wide, "500", "")):
            field.setText(wrong)
            form._check()
            assert not form.save.isEnabled(), wrong
            field.setText(right)
            form._check()
            assert form.save.isEnabled(), right
    user.form(use, save=False)
    do(user.window, "add_plant")
    assert user.used and not user.mine()


def test_modify_plant(user):
    user.click("una")
    user.key(Qt.Key.Key_Space)
    many = int(user.rows()["una"])

    def use(form):
        assert form.unchanged and form._changes() == {} and "none" in form.effects.text() and form.scientific.isReadOnly()
        form.wide.setText("3")
        form.narrow.setText("3")
        form.color.show_value("Orange")
    user.form(use)
    user.click("una")
    do(user.window, "modify_plant")
    assert user.mine().changed == {"una": {"scientific_name": "Exampla una", "spread_min_ft": 3, "spread_max_ft": 3, "bloom_color_main": "Orange"}}
    assert 0 < int(user.rows()["una"]) < many
    saved = json.loads(user.window.preferences.plants_file.read_text())
    assert saved["changed"] == dict(user.mine().changed)

    def back(form):
        assert form.wide.text() == "3" and "spread" in form.effects.text()
        form.reset.click()
    user.form(back)
    user.click("una")
    do(user.window, "modify_plant")
    assert not user.mine().changed and int(user.rows()["una"]) == many


def test_both_halves_of_a_range_are_kept(user):
    """Or a newer database could have a lowest height above the user's highest."""
    user.form(lambda form: (form.high.setText("5"), form.end.show_value("June")))
    user.rows()
    user.click("una")
    do(user.window, "modify_plant")
    assert user.mine().values("una") == {"height_min_ft": 1, "height_max_ft": 5, "bloom_start": "April", "bloom_end": "June"}


def test_opening_and_saving_changes_nothing(user):
    """Units and rounding must not look like changes."""
    db = user.window.plans.planner.db
    for metric in (False, True):
        for plant_id in db.plants:
            form = PlantForm(db, user.window.preferences, metric, plant_id)
            assert form._changes() == {} and form.save.isEnabled(), (plant_id, metric)
            form.save.click()
    assert not user.mine()


def test_metric(user):
    def use(form):
        fill_gold(form)
        form.states.setText("MN")
        form.high.setText("0,5")
    user.doc.set_units(metric=True)
    user.form(use)
    do(user.window, "add_plant")
    assert user.mine().added["MY-hypoxis-hirsuta"]["height_max_ft"] == 1.64


def test_edit_an_added_plant(user):
    user.window.preferences.save_plants(MyPlants().add("MY-hypoxis-hirsuta", GOLD))
    user.rows()

    def use(form):
        assert form.whole and not form.adding and form.high.text() == "1"
        form.states.setText("MN")
        form.high.setText("2")
    user.form(use)
    user.click("Goldstar")
    do(user.window, "modify_plant")
    values = user.mine().added["MY-hypoxis-hirsuta"]
    assert values["height_max_ft"] == 2 and values["native_states"] == ["MN"] and values["accepted_name"] == "Hypoxis hirsuta"


def test_plant_info_marks_what_is_mine(user, monkeypatch):
    shown = []
    monkeypatch.setattr(PlantInfo, "exec", lambda self: shown.append(self))
    user.window.preferences.save_plants(MyPlants().change("una", "Exampla una", {
        "spread_min_ft": 3, "spread_max_ft": 3, "bloom_color_main": "Orange"}).add("MY-gold", GOLD))
    user.rows()
    user.click("una")
    do(user.window, "plant_info")
    assert set(shown[0].resets) == {"Spread", "Blooms"} and shown[0].modify.isVisibleTo(shown[0])
    shown[0].resets["Spread"].click()
    assert user.mine().values("una") == {"bloom_color_main": "Orange"}
    assert set(shown[1].resets) == {"Blooms"}           # shown again, with the database's spread
    user.rows()
    user.click("Goldstar")
    do(user.window, "plant_info")
    assert dict(shown[2].lines)["My Plants"] == "You added this plant." and not shown[2].resets


def test_find_offers_to_add_what_is_missing(user):
    panel = user.panel
    assert not panel.no_match.isVisible()
    panel.find.setText("una")
    assert not panel.no_match.isVisible()
    panel.find.setText("tria")          # needs shade
    assert panel.no_match.isVisible() and "but not in this list" in panel.no_match_text.text() and not panel.add.isVisible()
    panel.find.setText("milkweed")
    names = []
    user.form(lambda form: names.append(form.lookup.text()), save=False)
    panel.add.click()
    assert names == ["milkweed"]
    panel.find.clear()
    assert not panel.no_match.isVisible()


def test_menu_needs_a_plant(user):
    act = user.window.actions_by_name
    assert act["add_plant"].isEnabled() and not act["modify_plant"].isEnabled()
    user.rows()
    user.click("una")
    assert all(act[n].isEnabled() for n in ("modify_plant", "plant_info", "choose_name"))
    user.window.workspace.select(user.doc)
    assert not act["modify_plant"].isEnabled()


def test_my_plants_window(user, monkeypatch, tmp_path):
    prefs = user.window.preferences
    prefs.save_plants(MyPlants().add("MY-gold", GOLD).change("una", "Exampla una", {"bloom_color_main": "Red"}))
    page = MyPlantsWindow(prefs, lambda p: None, str(tmp_path))
    assert [(page.list.topLevelItem(i).text(0), page.list.topLevelItem(i).text(1)) for i in range(2)] == [
        ("Goldstar (Hypoxis hirsuta)", "Added"), ("una (Exampla una)", "Changed bloom color")]
    # Export, remove, import again
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "copy"), ""))
    page.export.click()
    questions = []

    def answer(what):
        monkeypatch.setattr(page, "ask", lambda title, text, *answers: questions.append(text) or what)
    page.list.selectAll()
    answer("")
    page.remove.click()
    assert len(prefs.mine.ids) == 2                     # canceled
    answer("Remove")
    page.remove.click()
    assert not prefs.mine and page.list.topLevelItemCount() == 0 and "cannot be undone" in questions[-1]
    prefs.save_plants(prefs.mine.change("una", "Exampla una", {"bloom_color_main": "Blue"}))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(tmp_path / "copy.json"), ""))
    answer("Keep Mine")
    page.bring.click()
    assert prefs.mine.values("una") == {"bloom_color_main": "Blue"} and set(prefs.mine.added) == {"MY-gold"}
    answer("Use the File's")
    page.bring.click()
    assert prefs.mine.values("una") == {"bloom_color_main": "Red"}
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: told.append(a[2]))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: told.append(a[2]))
    page.bring.click()
    (tmp_path / "copy.json").write_text("{}")
    page.bring.click()
    assert "nothing" in told[0] and "not a list of plants" in told[1]


def test_a_failed_save_changes_nothing(user, monkeypatch):
    told = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: told.append(a[2]))
    prefs = user.window.preferences
    prefs.plants_file = prefs.plants_file.parent / "settings.json" / "my_plants.json"       # a file is in the way
    user.form(lambda form: (fill_gold(form), form.states.setText("MN")))
    do(user.window, "add_plant")
    assert "could not be saved" in told[0] and not user.mine() and "MY-hypoxis-hirsuta" not in user.window.plans.planner.db.plants


def test_log_tells_of_changes_until_saved(user, tmp_path):
    window, path = user.window, tmp_path / "garden.rgp"
    user.doc.turn_plants(user.bed, {"una"}, True)
    window.workspace.save(user.doc, path)
    window.workspace.close(user.doc)
    window.preferences.save_plants(MyPlants().change("una", "Exampla una", {"spread_min_ft": 3, "spread_max_ft": 3}))
    window.workspace.open(path)
    wait_for(lambda: not window.plans.busy)

    def log():
        return [window.console.log.item(i).text() for i in range(window.console.log.count())]
    assert any("You changed the spread of una." in line for line in log())
    window.save_project()
    assert not any("spread of una" in line for line in log())
    window.workspace.close(window.workspace.document)
    window.workspace.open(path)
    assert not any("spread of una" in line for line in log())


def test_damaged_file_is_told_at_start(window, monkeypatch):
    told = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: told.append(a[2]))
    window.preferences.plants_file.write_text("{")
    from regenesis.core.storage import Storage
    other = MainWindow(Storage(window.storage.folder))
    other.restore_session()
    assert "is kept as" in told[0] and not other.preferences.mine
    other.close()


def test_export_db_can_have_all_plants(user, monkeypatch, tmp_path):
    user.window.preferences.save_plants(MyPlants().add("MY-gold", GOLD))
    user.rows()
    monkeypatch.setattr(user.window.macro, "ask_which", lambda matched, everything: everything)
    monkeypatch.setattr(user.window.macro, "_ask_where", lambda *a: tmp_path / "copy")
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    user.window.macro.export_db.click()
    assert set(Database(tmp_path / "copy").plants) == {"una", "duo", "tria", "MY-gold"}
