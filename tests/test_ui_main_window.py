"""The main window, used the way a person would: menus, keys, typing and dragging."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication, QFileDialog, QMessageBox

from regenesis.core.storage import Storage
from regenesis.ui.main_window import MainWindow

Spot = QAbstractItemView.DropIndicatorPosition
Button = QMessageBox.StandardButton


def do(window, name):
    """Choose a menu item. Fails if it is grayed out."""
    action = window.actions_by_name[name]
    assert action.isEnabled(), f"{name} is disabled"
    action.trigger()
    QApplication.processEvents()


def type_name(window, text):
    """Type into the name field that is open in the tree, then press Return."""
    field = window.tree.name_field
    assert field, "no name is being edited"
    QTest.keyClicks(field, text)
    QTest.keyClick(field, Qt.Key.Key_Return)
    for _ in range(1000):               # Qt accepts the text a moment after Return, and later on a busy computer
        QTest.qWait(10)
        if window.tree.name_field is None and window.tree._typed is None:
            return
    raise AssertionError("the name was never accepted")


def rows(window):
    """The tree as shown: names indented by depth."""
    def visit(item, depth):
        for i in range(item.childCount()):
            child = item.child(i)
            yield "  " * depth + child.text(0)
            yield from visit(child, depth + 1)
    return list(visit(window.tree.invisibleRootItem(), 0))


def click(window, name):
    (item,) = window.tree.findItems(name, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
    QTest.mouseClick(window.tree.viewport(), Qt.MouseButton.LeftButton, pos=window.tree.visualItemRect(item).center())
    assert window.workspace.node.name == name


@pytest.fixture
def yard(window):
    """Built through the menus: Home > Yard > Front, Back; Home > Side."""
    do(window, "new_project")
    type_name(window, "Home")
    do(window, "new_region")
    type_name(window, "Yard")
    do(window, "new_design")
    type_name(window, "Front")
    do(window, "new_design")            # beside the selected design
    type_name(window, "Back")
    click(window, "Home")
    do(window, "new_design")
    type_name(window, "Side")
    return window


TREE = ["Home", "  Yard", "    Front", "    Back", "  Side"]


def test_starts_empty_with_a_hint(window):
    assert window.tree.hint.isVisible() and window.windowTitle() == "ReGenesis"
    for name in ("save", "new_region", "new_design", "undo", "close", "delete"):
        assert not window.actions_by_name[name].isEnabled()


def test_building_a_tree_from_the_menus(yard):
    assert rows(yard) == TREE and not yard.tree.hint.isVisible()
    assert yard.isWindowModified() and yard.windowTitle() == "ReGenesis — Home[*]"


def test_undo_and_redo_from_the_menu(yard):
    undo = yard.actions_by_name["undo"]
    assert undo.text() == "Undo Rename Design"
    do(yard, "undo")
    assert undo.text() == "Undo Add Design" and rows(yard)[-1] == "  Design 1"
    do(yard, "undo")
    assert rows(yard) == TREE[:-1] and yard.workspace.node.name == "Home"
    assert yard.actions_by_name["redo"].text() == "Redo Add Design"
    do(yard, "redo")
    do(yard, "redo")
    assert rows(yard) == TREE
    assert yard.actions_by_name["redo"].text() == "Can't Redo" and not yard.actions_by_name["redo"].isEnabled()


def test_an_empty_name_is_ignored(yard):
    label = yard.actions_by_name["undo"].text()
    yard.tree.rename_selected()
    yard.tree.name_field.clear()
    type_name(yard, "  ")
    assert rows(yard) == TREE and yard.actions_by_name["undo"].text() == label


def test_copy_cut_paste_duplicate(yard):
    click(yard, "Front")
    do(yard, "copy")
    click(yard, "Side")
    do(yard, "paste")
    assert rows(yard)[-2:] == ["  Side", "  Front 2"] and yard.workspace.node.name == "Front 2"
    do(yard, "cut")
    assert rows(yard) == TREE
    click(yard, "Yard")
    do(yard, "paste")
    do(yard, "duplicate")
    assert rows(yard)[1:6] == ["  Yard", "    Front", "    Back", "    Front 2", "    Front 2 2"]


def test_copy_and_paste_in_a_name_leave_the_tree_alone(yard):
    click(yard, "Front")
    yard.tree.rename_selected()
    do(yard, "copy")                    # the whole name is selected
    assert yard.workspace.clipboard is None and QApplication.clipboard().text() == "Front"
    do(yard, "delete")
    do(yard, "cut")
    assert rows(yard) == TREE and yard.tree.name_field.text() == ""


def test_delete_asks_only_when_there_is_more_inside(yard, monkeypatch):
    asked = []
    monkeypatch.setattr(yard, "confirm", lambda question, yes: asked.append(question) or False)
    click(yard, "Yard")
    do(yard, "delete")
    assert asked == ["Delete 'Yard' and all 2 items inside it?"] and rows(yard) == TREE
    click(yard, "Side")
    do(yard, "delete")
    assert len(asked) == 1 and rows(yard) == TREE[:-1] and yard.workspace.node.name == "Home"
    monkeypatch.setattr(yard, "confirm", lambda question, yes: True)
    click(yard, "Yard")
    do(yard, "delete")
    assert rows(yard) == ["Home"]


def test_leaving_out_a_region(yard):
    click(yard, "Yard")
    do(yard, "include")
    colors = [yard.tree.item_for(yard.workspace.document, n.id).foreground(0).color().name()
              for n, _ in yard.workspace.document.project.walk()]
    assert colors[:3] == ["#a0a0a0"] * 3 and colors[3] != "#a0a0a0"
    assert not yard.actions_by_name["include"].isChecked()
    # The colors above are only a request, so look at the drawn text too: nothing darker than the gray
    picture = yard.tree.viewport().grab().toImage()
    row = yard.tree.visualItemRect(yard.tree.item_for(yard.workspace.document, yard.workspace.document.project.children[0].children[0].id))
    scale = picture.devicePixelRatio()
    darkest = min(picture.pixelColor(int(x * scale), int(y * scale)).lightness()
                  for x in range(row.left() + 24, row.left() + 70) for y in range(row.top(), row.bottom()))
    assert 120 < darkest < 200
    do(yard, "include")
    assert yard.actions_by_name["include"].isChecked()


def test_context_menus_match_the_spec(yard):
    def items(on_node=True):
        menu = yard.tree_menu(on_node)
        return [a.text() for a in menu.actions() if not a.isSeparator()]
    click(yard, "Home")
    assert items() == ["Project: Home", "New Design", "New Region", "Paste", "Rename...", "Expand All", "Collapse All",
                       "Export Plant List...", "Close Project"]
    click(yard, "Yard")
    assert items() == ["Region: Yard", "New Design", "New Region", "Cut", "Copy", "Paste", "Duplicate", "Rename...",
                       "Delete", "Include in Project", "Expand All", "Collapse All", "Export Plant List..."]
    click(yard, "Side")
    assert items() == ["Design: Side", "Cut", "Copy", "Paste", "Duplicate", "Rename...", "Delete",
                       "Clear Plants and Macros...", "Include in Project", "Export Plant List..."]
    assert items(False) == ["New Project", "Open..."]


def test_arrow_and_asterisk_keys(yard):
    def press(key):
        QTest.keyClick(yard.tree, key)
        return yard.workspace.node.name
    click(yard, "Front")
    assert press(Qt.Key.Key_Left) == "Yard"
    assert press(Qt.Key.Key_Left) == "Yard"                     # collapses first
    assert press(Qt.Key.Key_Down) == "Side"
    assert press(Qt.Key.Key_Up) == "Yard"
    assert press(Qt.Key.Key_Right) == "Yard" and press(Qt.Key.Key_Right) == "Front"
    press(Qt.Key.Key_Left), press(Qt.Key.Key_Left), press(Qt.Key.Key_Left)
    do(yard, "collapse_all")
    press(Qt.Key.Key_Asterisk)
    assert yard.tree.currentItem().child(0).isExpanded()


def test_collapsed_regions_stay_collapsed_after_an_edit(yard):
    click(yard, "Yard")
    QTest.keyClick(yard.tree, Qt.Key.Key_Left)
    click(yard, "Side")
    do(yard, "duplicate")
    (item,) = yard.tree.findItems("Yard", Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
    assert not item.isExpanded()


@pytest.mark.parametrize("moving, onto, spot, result", [
    ("Side", "Yard", Spot.OnItem, ["Home", "  Yard", "    Front", "    Back", "    Side"]),
    ("Side", "Back", Spot.AboveItem, ["Home", "  Yard", "    Front", "    Side", "    Back"]),
    ("Side", "Yard", Spot.BelowItem, ["Home", "  Yard", "    Side", "    Front", "    Back"]),
    ("Side", "Yard", Spot.AboveItem, ["Home", "  Side", "  Yard", "    Front", "    Back"]),
    ("Front", "Back", Spot.BelowItem, ["Home", "  Yard", "    Back", "    Front", "  Side"]),
    ("Front", "Home", Spot.OnItem, ["Home", "  Yard", "    Back", "  Side", "  Front"]),
    ("Side", "Front", Spot.OnItem, TREE),                       # nothing goes inside a design
    ("Yard", "Front", Spot.AboveItem, TREE),                    # a region cannot go inside itself
    ("Yard", "Yard", Spot.OnItem, TREE), ("Home", "Yard", Spot.OnItem, TREE)])
def test_dragging(yard, monkeypatch, moving, onto, spot, result):
    click(yard, moving)
    (target,) = yard.tree.findItems(onto, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
    monkeypatch.setattr(yard.tree, "dropIndicatorPosition", lambda: spot)
    drop = yard.tree.drop_target(yard.tree.visualItemRect(target).center())
    assert (drop is None) == (result is TREE)
    if drop:
        yard.tree._move(yard.workspace.selected_id, *drop)
    assert rows(yard) == result and yard.workspace.node.name == moving


def test_right_click_selects_first(yard):
    seen = []
    yard.tree.menu_wanted.disconnect()
    yard.tree.menu_wanted.connect(seen.append)
    (item,) = yard.tree.findItems("Back", Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
    from PySide6.QtGui import QContextMenuEvent
    for point, on_node in ((yard.tree.visualItemRect(item).center(), True), (QPoint(20, yard.tree.viewport().height() - 5), False)):
        QApplication.sendEvent(yard.tree.viewport(), QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, point, yard.tree.viewport().mapToGlobal(point)))
        assert seen.pop()[1] is on_node and yard.workspace.node.name == "Back"


# Files

def save_to(monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(path) if path else "", ""))


def test_save_close_and_reopen(yard, tmp_path, monkeypatch):
    save_to(monkeypatch, tmp_path / "home")
    click(yard, "Back")
    do(yard, "save")
    assert (tmp_path / "home.rgp").exists() and not yard.isWindowModified()
    assert yard.windowTitle() == "ReGenesis — home.rgp[*]"
    do(yard, "close")                                           # nothing to ask
    assert rows(yard) == [] and yard.windowTitle() == "ReGenesis"
    yard._fill_recent()
    assert yard.recent_menu.actions()[0].text() == "home.rgp"
    yard.recent_menu.actions()[0].trigger()
    assert rows(yard) == TREE and yard.workspace.node.name == "Back"
    yard.open_project(tmp_path / "home.rgp")                    # already open: not opened twice
    assert rows(yard) == TREE


def test_a_name_still_being_typed_is_saved(yard, tmp_path, monkeypatch):
    save_to(monkeypatch, tmp_path / "home.rgp")
    yard.tree.rename_selected()
    QTest.keyClicks(yard.tree.name_field, "Late")
    do(yard, "save")
    assert rows(yard)[-1] == "  Late" and '"Late"' in (tmp_path / "home.rgp").read_text()


@pytest.mark.parametrize("answer, file, closes", [
    (Button.Cancel, None, False), (Button.Discard, None, True), (Button.Save, "a.rgp", True), (Button.Save, None, False)])
def test_closing_with_changes(yard, tmp_path, monkeypatch, answer, file, closes):
    monkeypatch.setattr(yard, "ask_to_save", lambda name: answer)
    save_to(monkeypatch, tmp_path / file if file else None)
    do(yard, "close")
    assert (rows(yard) == []) is closes
    assert (tmp_path / "a.rgp").exists() is bool(file)


def test_quitting_can_be_cancelled(yard, monkeypatch):
    asked = []
    do(yard, "new_project")
    type_name(yard, "Second")
    monkeypatch.setattr(yard, "ask_to_save", lambda name: asked.append(name) or (Button.Discard if name == "Home" else Button.Cancel))
    assert not yard.close() and yard.isVisible() and asked == ["Home", "Second"]
    assert rows(yard) == [*TREE, "Second"]


def test_problems_with_files_are_explained(window, tmp_path, monkeypatch):
    told = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: told.append(text))
    (tmp_path / "bad.rgp").write_text("?")
    window.open_project(tmp_path / "bad.rgp")
    do(window, "new_project")
    save_to(monkeypatch, tmp_path / "no such folder" / "a.rgp")
    do(window, "save")
    assert "damaged" in told[0] and "could not be saved" in told[1] and window.isWindowModified() is False


def test_two_projects_and_pasting_between_them(yard):
    click(yard, "Yard")
    do(yard, "copy")
    do(yard, "new_project")
    type_name(yard, "Second")
    do(yard, "paste")
    assert rows(yard) == [*TREE, "Second", "  Yard", "    Front", "    Back"]
    do(yard, "undo")                                            # undo belongs to the selected project
    assert rows(yard) == [*TREE, "Second"]


# Layout

def test_hiding_panels_and_columns(window):
    do(window, "show_properties")
    assert not window.panels["properties"].isVisible() and window.columns[0].isVisible()
    do(window, "show_tree")
    assert not window.columns[0].isVisible() and not window.actions_by_name["show_column_1"].isChecked()
    do(window, "show_column_1")
    assert window.panels["tree"].isVisible() and window.panels["properties"].isVisible()
    do(window, "show_column_2")
    do(window, "reset_layout")
    assert all(p.isVisible() for p in window.panels.values())


def test_layout_is_remembered(app, tmp_path):
    storage = Storage(tmp_path)
    first = MainWindow(storage)
    first.show()
    first.resize(780, 600)              # the invisible test screen is only 800 wide
    first.grid.setSizes([200, 250, 318])
    do(first, "show_console")
    sizes = first.grid.sizes()
    first.close()
    second = MainWindow(storage)
    second.show()
    assert second.grid.sizes() == sizes and not second.panels["console"].isVisible()
    second.close()


@pytest.mark.parametrize("text", ["", "{", "[]", '{"window": 5}', '{"window": {"geometry": 1, "columns": "x"}}'])
def test_damaged_settings_are_ignored(app, tmp_path, text):
    (tmp_path / "settings.json").write_text(text)
    window = MainWindow(Storage(tmp_path))
    window.show()
    assert all(p.isVisible() for p in window.panels.values())
    window.close()


def test_mac_menu_roles_and_unique_shortcuts(window):
    roles = {n: window.actions_by_name[n].menuRole() for n in ("about", "settings", "quit")}
    assert roles == {"about": QAction.MenuRole.AboutRole, "settings": QAction.MenuRole.PreferencesRole,
                     "quit": QAction.MenuRole.QuitRole}
    keys = [k.toString() for a in window.actions_by_name.values() for k in a.shortcuts() if not k.isEmpty()]
    assert len(keys) == len(set(keys))
