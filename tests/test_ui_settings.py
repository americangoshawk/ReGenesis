"""The Preferences window, choosing names and Plant Info, used the way a person would."""
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QColorDialog, QDialogButtonBox, QFileDialog, QMessageBox, QPushButton
from test_ui_main_window import do
from test_ui_selector import User as SelectorUser

import regenesis.ui.main_window as main_window
from regenesis.core.plants import Plant
from regenesis.core.settings import Settings
from regenesis.core.storage import Storage
from regenesis.ui.main_window import MainWindow
from regenesis.ui.plant_windows import ChooseName, PlantInfo
from regenesis.ui.selector import NAME, ROW
from regenesis.ui.settings import SettingsWindow
from regenesis.ui.shortcuts import PORTABLE
from regenesis.ui.style import scaled, set_scale

KINDS = QDialogButtonBox.StandardButton


class User(SelectorUser):
    def __init__(self, window):
        super().__init__(window)
        self.preferences, self.storage = window.preferences, window.storage

    def open(self):
        self.settings = SettingsWindow(self.preferences, self.window.commands, self.window)
        self.settings.show()
        return self.settings

    def choose(self, name, value):
        self.settings.fields[name].show_value(value)

    def press(self, kind):
        self.settings.buttons.button(kind).click()


@pytest.fixture
def user(window):
    yield User(window)
    set_scale(1.0)


def test_the_menu_opens_it(user, monkeypatch):
    opened = []
    monkeypatch.setattr(SettingsWindow, "exec", lambda self: opened.append(self))
    do(user.window, "settings")
    assert len(opened) == 1


def test_ok_apply_and_cancel(user):
    window = user.open()
    user.choose("grid", 10)
    user.press(KINDS.Cancel)
    assert user.preferences.now == Settings() and not window.isVisible()
    window = user.open()
    user.choose("grid", 10)
    user.press(KINDS.Apply)
    assert user.preferences.now.grid == 10 and window.isVisible() and user.canvas._steps()[0] % 10 == 0
    user.choose("grid", 1)
    user.press(KINDS.Ok)
    assert user.preferences.now.grid == 1 and not window.isVisible()
    saved = json.loads((user.storage.folder / "settings.json").read_text())
    assert saved["grid"] == 1 and "database" in saved       # what else is in the file is kept


def test_settings_are_there_next_time(user, tmp_path):
    user.open()
    user.choose("name_display", "Common")
    user.choose("recent_projects_max", 5)
    user.press(KINDS.Ok)
    again = MainWindow(Storage(user.storage.folder))
    assert again.preferences.now == user.preferences.now != Settings()
    again.close()


def test_new_projects_start_with_the_settings(user):
    before = user.doc.project
    settings = user.open()
    settings.fields["lat"].setText("45.5")
    user.press(KINDS.Ok)
    assert settings.isVisible() and "both" in settings.message.text() and user.preferences.now.lat is None
    settings.fields["lng"].setText("-98.5")
    user.choose("metric", True)
    user.choose("sun", "shade")
    settings.fields["spacing"].setValue(1.1)
    user.press(KINDS.Ok)
    assert not settings.isVisible() and user.doc.project is before
    project = user.window.workspace.new_project().project
    assert (project.lat, project.lng, project.home_county) == (45.5, -98.5, "XX_B")
    assert project.metric and project.defaults["sun"] == "shade" and project.defaults["spacing"] == 1.1
    assert round(project.width * .3048, 3) == 18 and round(project.height * .3048, 3) == 12


def test_colors_and_widths_of_boundaries(user, monkeypatch):
    monkeypatch.setattr(QColorDialog, "getColor", lambda *a: QColor("#FF0000"))
    user.open()
    user.settings.fields["project_color"].click()
    user.choose("project_width", 1)
    user.press(KINDS.Ok)
    pen = user.canvas._items[user.doc.project.id].pen()
    assert pen.color().name() == "#ff0000" and pen.width() == 1


def test_text_size(user):
    height = user.list.visualRect(user.index("una")).height()
    user.open()
    user.choose("font_size", "Extra Large")
    user.press(KINDS.Ok)
    QApplication.processEvents()
    assert scaled(10) == 13 and user.list.visualRect(user.index("una")).height() > height * 1.2
    assert user.window.macro.edit.font().pixelSize() == 16
    user.open()
    user.choose("font_size", "Default")
    user.press(KINDS.Ok)
    assert scaled(10) == 10


def test_a_double_click_can_turn_plants_on(user):
    def double_click():
        place = user.list.visualRect(user.index("una")).center()
        QTest.mouseClick(user.list.viewport(), Qt.MouseButton.LeftButton, pos=place)
        QTest.mouseDClick(user.list.viewport(), Qt.MouseButton.LeftButton, pos=place)
        QTest.mouseRelease(user.list.viewport(), Qt.MouseButton.LeftButton, pos=place)
        if menu := QApplication.activePopupWidget():
            menu.close()
            return "menu"
    assert double_click() == "menu" and not user.design.turned_on
    user.open()
    user.choose("double_click", True)
    user.press(KINDS.Ok)
    assert double_click() is None and user.design.turned_on == {"una"}
    assert double_click() is None and not user.design.turned_on


def test_placement_settings(user):
    user.open()
    user.choose("packing_attempts", 1)
    user.settings.fields["default_spread"].setText("2.5")
    user.press(KINDS.Ok)
    planner = user.window.plans.planner
    assert planner.layouts == 1 and planner.default_spread_ft == 2.5
    user.open()
    assert user.settings.fields["default_spread"].text() == "2.50"
    user.settings.fields["default_spread"].setText("0")
    user.press(KINDS.Ok)
    assert user.settings.isVisible() and user.preferences.now.default_spread_ft == 2.5


def test_folders(user, monkeypatch, tmp_path):
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path))
    user.open()
    user.settings.fields["save_folder"].click()
    user.settings.fields["database"].click()
    assert "not a plant database" in user.settings.message.text()
    user.press(KINDS.Ok)
    assert user.window._folder() == str(tmp_path)


def test_autosave(user, tmp_path, monkeypatch):
    timer = user.window._autosave
    assert timer.isActive() and timer.interval() == 600_000
    user.window.save_quietly()                          # never saved, so it has no file yet
    assert user.doc.modified
    user.doc.save(tmp_path / "a.rgp")
    user.doc.set_macro(user.bed, "count una 3")
    user.window._autosave.timeout.emit()
    assert not user.doc.modified and "count una 3" in (tmp_path / "a.rgp").read_text()
    user.doc.set_macro(user.bed, "count una 4")
    do(user.window, "move_label")
    monkeypatch.setattr(main_window, "BUSY_MS", 10)
    user.window.save_quietly()
    assert user.doc.modified and user.canvas.moving_label       # not in the middle of something
    user.canvas._stop_label()
    from test_ui_properties import wait_for
    wait_for(lambda: not user.doc.modified)
    user.open()
    user.choose("autosave_minutes", 0)
    user.press(KINDS.Ok)
    assert not timer.isActive()


# Keyboard shortcuts

class Keys:
    def __init__(self, user, monkeypatch, answer=True):
        self.page, self.user, self.asked = user.open().shortcuts, user, []
        user.settings.tabs.setCurrentIndex(1)
        self.page.ask = lambda question: self.asked.append(question) or answer

    def set(self, name, keys):
        self.page.list.setCurrentItem(self.page.items[name])
        self.page.keys.setKeySequence(QKeySequence(keys))
        self.page.keys.editingFinished.emit()

    def now(self, name):
        return self.user.window.actions_by_name[name].shortcut().toString(PORTABLE)


def test_changing_a_shortcut(user, monkeypatch):
    keys = Keys(user, monkeypatch)
    names = {c.name for c in user.window.commands}
    assert {"fit_project", "save", "undo", "bloom_viewer", "rename"} <= names and all(c.menu for c in user.window.commands)
    keys.set("fit_project", "Ctrl+9")
    assert keys.now("fit_project") == "Ctrl+Shift+1"            # not before OK
    user.press(KINDS.Ok)
    assert keys.now("fit_project") == "Ctrl+9" and user.preferences.now.shortcuts == {"fit_project": "Ctrl+9"}
    keys = Keys(user, monkeypatch)
    keys.page.list.setCurrentItem(keys.page.items["fit_project"])
    keys.page.standard.click()
    user.press(KINDS.Ok)
    assert keys.now("fit_project") == "Ctrl+Shift+1" and user.preferences.now.shortcuts == {}


def test_keys_that_another_command_has(user, monkeypatch):
    keys = Keys(user, monkeypatch, answer=False)
    keys.set("fit_project", "Ctrl+D")
    assert "'Duplicate'" in keys.asked[0] and "'Fit to Project'" in keys.asked[0] and not keys.page.changed
    keys = Keys(user, monkeypatch)
    keys.set("fit_project", "Ctrl+D")
    user.press(KINDS.Ok)
    assert keys.now("fit_project") == "Ctrl+D" and keys.now("duplicate") == ""
    keys = Keys(user, monkeypatch)
    keys.page.reset.click()
    user.press(KINDS.Ok)
    assert keys.now("duplicate") == "Ctrl+D"


@pytest.mark.parametrize("keys", ["K", "Shift+K", "Space", "F3", "Ctrl+/"])
def test_keys_that_cannot_be_used(user, monkeypatch, keys):
    page = Keys(user, monkeypatch)
    page.set("fit_project", keys)
    assert not page.page.changed and page.page.message.text()


def test_a_command_without_a_shortcut(user, monkeypatch):
    keys = Keys(user, monkeypatch)
    keys.set("new_region", "F6")
    keys.page.list.setCurrentItem(keys.page.items["save"])
    keys.page.remove.click()
    user.press(KINDS.Ok)
    assert keys.now("save") == "" and keys.now("new_region") == "F6"


# Names

def chooser(user, plant="una"):
    window = ChooseName(user.window.plans.planner.db.plants[plant], user.preferences, user.window)
    window.show()
    return window


def test_choosing_my_own_name(user):
    window = chooser(user)
    QTest.keyClicks(window.own, "Grandma's daisy")
    window.buttons.button(KINDS.Save).click()
    assert user.preferences.names == {"una": {"common": "Grandma's daisy"}}
    assert user.index("Grandma's daisy").data(ROW).plant.plant_id == "una"
    user.doc.set_macro(user.bed, "count grandma's daisy 2")     # it works in commands too
    assert user.design and user.window.plans.planner.selection(user.doc.project, user.design).chosen == {"una"}
    assert json.loads((user.storage.folder / "plant_names.json").read_text()) == user.preferences.names
    settings = user.open()
    reset = next(b for b in settings.chosen.findChildren(QPushButton))
    reset.click()
    assert user.preferences.names                       # not before OK
    user.press(KINDS.Ok)
    assert user.preferences.names == {} and user.index("Exampla una una")


def test_general_name_settings_and_back(user):
    window = chooser(user)
    assert not window.general.isEnabled()
    window.buttons.button(KINDS.Save).click()
    assert user.preferences.names == {}                 # the usual name is not a choice
    user.preferences.choose_name("una", "Uno")
    window = chooser(user)
    assert window.mine.isChecked() and window.own.text() == "Uno"
    window.general.click()
    assert user.preferences.names == {}


def test_name_display_changes_the_list(user):
    user.open()
    user.choose("name_display", "Common")
    user.press(KINDS.Ok)
    assert [user.panel.model.index(i, NAME).data() for i in range(2)] == ["duo", "una"]


def test_plant_info(user, monkeypatch):
    shown = []
    monkeypatch.setattr(PlantInfo, "exec", lambda self: shown.append(self))
    user.click("una")
    user.key(Qt.Key.Key_Space)
    user.rows()
    next(a for a in user.panel.menu().actions() if a.text() == "View Plant Info...").trigger()
    lines = dict(shown[0].lines)
    assert lines["Range"] == "Native to A, XX" and lines["Blooms"] == "April to May" and "in Design 1" in lines["Planned"]
    assert lines["Height"] == "1'/30cm to 2'/61cm" and not shown[0].web.isVisibleTo(shown[0])


def test_plant_info_opens_the_plants_page(app, monkeypatch):
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    plant = Plant("X-1", "Exampla una", ("Una",), "Exampla una", web_page="https://plants.usda.gov/plant-profile/UNA")
    info = PlantInfo(plant, "#8F5CB8", [], lambda: None)
    assert info.web.isVisibleTo(info) and info.web.text() == "More on the Web"
    info.web.click()
    assert opened == [plant.web_page]


def test_one_name_for_the_window(user):
    title = user.open().windowTitle()
    assert title == "Preferences" and user.window.actions_by_name["settings"].text() == f"{title}..."


def test_chosen_names_are_used_with_every_database(user, tmp_path):
    from conftest import small_database
    user.preferences.choose_name("una", "Grandma's daisy")
    other = small_database(tmp_path / "other")
    user.doc.set_database(str(other), None)
    assert user.window.plans.planner.db.plants["una"].title == "Grandma's daisy"
    user.preferences.databases.set_default(other)
    again = MainWindow(Storage(user.storage.folder))
    again.workspace.new_project()
    assert again.plans.planner.db.plants["una"].title == "Grandma's daisy"
    again.ask_to_save = user.window.ask_to_save = lambda name: QMessageBox.StandardButton.Discard
    again.close()
