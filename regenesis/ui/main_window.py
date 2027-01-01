"""The main window: menus, six panels and what the menu items do."""

import platform
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QByteArray, QPoint, Qt, QTimer, QUrl, QUrlQuery
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QFileDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QVBoxLayout, QWidget)

from regenesis import __version__
from regenesis.core import locks
from regenesis.core.databases import Databases
from regenesis.core.document import Document
from regenesis.core.plant_export import as_csv, listed_designs, plant_list
from regenesis.core.plant_sheet import SheetError, read_sheet
from regenesis.core.project import Design, Project, Region
from regenesis.core.project_file import ProjectFileError
from regenesis.core.recovery import Copy, left_behind, remove
from regenesis.core.settings import DATE_FORMATS, FONT_SIZES
from regenesis.core.storage import Storage
from regenesis.ui.about import AboutWindow
from regenesis.ui.canvas_panel import CanvasPanel
from regenesis.ui.console import ConsolePanel
from regenesis.ui.macro import MacroPanel, file_name
from regenesis.ui.panels import GripSplitter, Panel
from regenesis.ui.plans import Plans
from regenesis.ui.plant_form import MyPlantsWindow, PlantForm, wild_plants
from regenesis.ui.plant_report import as_pdf
from regenesis.ui.plant_sheet_window import SheetWindow
from regenesis.ui.preferences import Preferences
from regenesis.ui.project_tree import ProjectTree
from regenesis.ui.properties import PropertiesPanel
from regenesis.ui.selector import SelectorPanel
from regenesis.ui.settings import SettingsWindow, date_format
from regenesis.ui.shortcuts import PORTABLE, Command
from regenesis.ui.style import scaled, set_scale, stylesheet
from regenesis.ui.workspace import Workspace

MAC = sys.platform == "darwin"
FILES = "ReGenesis projects (*.rgp)"
KEYS = QKeySequence.StandardKey
TYPING = ("undo", "redo", "cut", "copy", "paste", "select_all", "delete")     # may be meant for a text field

LEFT, MIDDLE = 236, 360     # widths of the first two columns, in the mockup
COPY_MS = 20_000        # between copies of unsaved work
BUG_PAGE = "https://github.com/americangoshawk/ReGenesis/issues/new"
MANUAL_PAGE = "https://github.com/americangoshawk/ReGenesis/blob/main/MANUAL.md"
MANUAL = Path(__file__).resolve().parents[1] / "data" / "manual.pdf"      # made from MANUAL.md by packaging/make_manual.py
# Menu items that change a project, so not for one that is read-only
CHANGES = ("save", "rename_project", "new_region", "new_design", "rename", "duplicate", "delete", "clear", "include")
BUSY_MS = 5000          # how long Auto-save waits if the user is in the middle of something


class MainWindow(QMainWindow):
    """beside is a window that is open already. It shares its preferences, plants and clipboard."""

    open_windows: list["MainWindow"] = []
    _closed: list["MainWindow"] = []    # kept, because Python could otherwise remove a window that Qt still uses
    _quitting = False

    def __init__(self, storage: Storage | None = None, beside: "MainWindow | None" = None):
        super().__init__()
        self.storage = beside.storage if beside else storage or Storage()
        if beside:
            self.preferences, databases = beside.preferences, beside.preferences.databases
        else:
            databases = Databases(self.storage)
            self.preferences = Preferences(self.storage, databases)
        self.workspace = Workspace(databases, self.preferences, beside and beside.workspace.shared_clipboard)
        self.last_open: dict = {}               # which projects it had when it closed
        self._asked = False                     # already asked about unsaved changes
        self._text_scale = 1.0
        self.commands: list[Command] = []       # everything that can have a shortcut
        self._autosave = QTimer(self)
        self._autosave.timeout.connect(self.save_quietly)
        self._copies = QTimer(self, interval=COPY_MS)
        self._copies.timeout.connect(self.workspace.keep_copies)
        self._copies.start()
        self.preferences.changed.connect(self._use_settings)
        self.actions_by_name: dict[str, QAction] = {}
        self._standard: dict[str, list[QKeySequence]] = {}
        self._build_panels()
        self._build_menus()
        self.workspace.selection_changed.connect(self._update)
        self.workspace.projects_changed.connect(self._update)
        self.workspace.project_changed.connect(self._update)
        self.canvas.changed.connect(self._update)
        self.tree.menu_wanted.connect(self._show_tree_menu)
        self.selector.focus_changed.connect(self._update_plants_menu)
        self.selector.add_wanted.connect(self.add_plant)
        self.selector.modify_wanted.connect(self.modify_plant)
        self.reset_layout()
        self._restore_layout()
        self._use_settings()
        self._update()
        self.open_windows.append(self)

    # Panels

    def _build_panels(self) -> None:
        self.plans = Plans(self.workspace)
        self.tree = ProjectTree(self.workspace)
        self.properties = PropertiesPanel(self.workspace, self.plans)
        self.selector = SelectorPanel(self.plans)
        self.canvas_panel = CanvasPanel(self.workspace, self.plans)
        self.canvas = self.canvas_panel.canvas
        self.macro, self.console = MacroPanel(self.plans), ConsolePanel(self.plans, self.canvas)
        self.console.error_raised.connect(self._show_console)
        self.canvas_panel.mode_changed.connect(self._show_mode)
        self.panels = {
            "tree": Panel("Projects", self.tree),
            "properties": Panel("Properties", self.properties),
            "macro": Panel("Plant Macro Language", self.macro),
            "selector": Panel("Plant Selector", self.selector),
            "canvas": Panel("Design Editor", self.canvas_panel),
            "console": Panel("Console Panel", self.console)}
        p = self.panels
        vertical = Qt.Orientation.Vertical
        self.columns = [GripSplitter(vertical, p["tree"], p["properties"]), GripSplitter(vertical, p["macro"], p["selector"]),
                        GripSplitter(vertical, p["canvas"], p["console"])]
        self.grid = GripSplitter(Qt.Orientation.Horizontal, *self.columns)
        for i, stretch in enumerate((0, 0, 1)):
            self.grid.setStretchFactor(i, stretch)      # a wider window gives the canvas the extra room
        self.banner = QLabel("READ-ONLY: This project is open elsewhere. To make changes, save it under another name "
                             "with File > Save As.", objectName="banner")
        self.banner.setWordWrap(True)
        whole = QWidget()
        column = QVBoxLayout(whole)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.banner)
        column.addWidget(self.grid, 1)
        self.setCentralWidget(whole)
        hint, numbers = QLabel(), QLabel()
        self.statusBar().addWidget(hint, 1)
        self.statusBar().addPermanentWidget(numbers)
        self.statusBar().setSizeGripEnabled(False)
        hint.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def tell(what: str, measured: str) -> None:
            """The hint is next to the measurements, where it is noticed in a wide window."""
            same = measured.count("|") == numbers.text().count("|")
            numbers.setText(measured)
            # Keep the widest size so far, or the hint would shake as the numbers change
            numbers.setMinimumWidth(max(numbers.minimumWidth() if same else 0, numbers.sizeHint().width()))
            hint.setText(f"{what}   |" if what else "")
        self.canvas.status.connect(tell)

    def reset_layout(self) -> None:
        """The sizes in the mockup, with every panel showing."""
        for panel in self.panels.values():
            panel.show()
        self._show_columns()
        self.resize(1280, 800)
        self.grid.setSizes([scaled(LEFT), scaled(MIDDLE), 1268 - scaled(LEFT) - scaled(MIDDLE)])
        for column, top in zip(self.columns, (.545, .435, .63)):
            column.setSizes([round(794 * top), round(794 * (1 - top))])

    def _show_columns(self) -> None:
        """A column with nothing in it closes up."""
        for column in self.columns:
            column.setVisible(any(not column.widget(i).isHidden() for i in range(column.count())))

    def _toggle(self, *names: str) -> None:
        shown = any(not self.panels[n].isHidden() for n in names)
        for name in names:
            self.panels[name].setVisible(not shown)
        self._show_columns()
        self._update()

    def _show_mode(self) -> None:
        viewing, panel = self.canvas.viewing, self.panels["canvas"]
        panel.title.setText("Bloom Movie" if viewing else "Design Editor")
        self._update()

    def _show_console(self) -> None:
        """A new error must be seen."""
        self.panels["console"].show()
        self._update()

    def _save_layout(self) -> None:
        settings = self.storage.read("settings", {})
        settings["window"] = {
            "geometry": self.saveGeometry().toBase64().data().decode(),
            "columns": self.grid.sizes(), "rows": [c.sizes() for c in self.columns],
            "hidden": [name for name, panel in self.panels.items() if panel.isHidden()]}
        self.storage.write("settings", settings)

    def _restore_layout(self) -> None:
        saved = self.storage.read("settings", {}).get("window")
        try:
            self.restoreGeometry(QByteArray.fromBase64(saved["geometry"].encode()))
            for name in saved["hidden"]:
                if name != "canvas":
                    self.panels[name].hide()
            self._show_columns()
            for splitter, sizes in zip([self.grid, *self.columns], [saved["columns"], *saved["rows"]], strict=True):
                if any(sizes):
                    splitter.setSizes([int(s) for s in sizes])
        except (KeyError, TypeError, ValueError, AttributeError):
            pass        # nothing saved yet, or not readable: keep the standard layout

    # Menus

    def _action(self, name: str, text: str, run=None, keys=None, role=None, checkable=False) -> QAction:
        """Make a menu item. One without anything to run belongs to a later build step, and is disabled."""
        action = QAction(text, self, checkable=checkable)
        action.setMenuRole(role or QAction.MenuRole.NoRole)
        if keys:
            action.setShortcuts(keys) if isinstance(keys, KEYS) else action.setShortcut(QKeySequence(keys))
            action.setShortcutVisibleInContextMenu(True)
        if run:
            def start(*_):
                if name not in TYPING:
                    self._finish_typing()
                run()
            action.triggered.connect(start)
        else:
            action.setEnabled(False)
        self.actions_by_name[name] = action
        self.commands.append(Command(name, "", {"undo": "Undo", "redo": "Redo"}.get(name, text.removesuffix("...")),
                                     action.shortcut().toString(PORTABLE)))
        self._standard[name] = action.shortcuts()
        return action

    def _build_menus(self) -> None:
        a, tree, canvas, roles = self._action, self.tree, self.canvas, QAction.MenuRole
        bar = self.menuBar()

        def menu(title, *items):
            made = bar.addMenu(title)
            self.commands = [c if c.menu else replace(c, menu=title) for c in self.commands]
            for item in items:
                if item is None:
                    made.addSeparator()
                elif isinstance(item, QMenu):
                    made.addMenu(item)
                else:
                    made.addAction(item)
            return made

        self.recent_menu = QMenu("Open Recent", self)
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        menu("File",
             a("new_window", "New Window", self.new_window, "Ctrl+Shift+N"),
             a("open", "Open...", self.open_project, KEYS.Open),
             a("close", "Close", self.close_project, "Ctrl+W"),
             a("save", "Save", self.save_project, KEYS.Save),
             a("save_as", "Save As...", self.save_project_as, "Ctrl+Shift+S"),
             a("rename_project", "Rename...", self._rename_project),
             None, self.recent_menu)
        menu("Project",
             a("new_project", "New Project", self.new_project, KEYS.New),
             a("new_region", "New Region", lambda: self._add_node(Document.add_region)),
             a("new_design", "New Design", lambda: self._add_node(Document.add_design)),
             None,
             a("project_settings", "Project Settings...", lambda: self._show_project(0), "Ctrl+:"),
             a("export_csv", "Export Plant List (CSV)...", lambda: self.export_list("csv")),
             a("export_pdf", "Export Plant List (PDF)...", lambda: self.export_list("pdf")),
             a("project_info", "Project Info...", lambda: self._show_project(1)),
             a("validate", "Validate Design", self.macro.validate, "Ctrl+Shift+V"))
        menu("Plants",
             a("add_plant", "Add Plant...", self.add_plant),
             a("modify_plant", "Modify Plant...", lambda: self.modify_plant(self.selector.focused)),
             a("my_plants", "My Plants...", self.show_my_plants),
             None,
             a("plant_info", "View Plant Info...", lambda: self.selector.show_info(self.selector.focused)),
             a("choose_name", "Choose Name...", lambda: self.selector.choose_name(self.selector.focused)))
        find = QMenu("Find", self)
        find.addActions([a("find", "Find...", self._find, KEYS.Find), a("find_next", "Find Next", lambda: self._find_again(1), "Ctrl+G"),
                         a("find_previous", "Find Previous", lambda: self._find_again(-1), "Ctrl+Shift+G")])
        menu("Edit",
             a("undo", "Can't Undo", lambda: self._undo("undo"), KEYS.Undo),
             a("redo", "Can't Redo", lambda: self._undo("redo"), KEYS.Redo),
             None,
             a("cut", "Cut", self.cut, KEYS.Cut), a("copy", "Copy", self.copy, KEYS.Copy),
             a("paste", "Paste", self.paste, KEYS.Paste),
             a("duplicate", "Duplicate", self.duplicate, "Ctrl+D"),
             a("delete", "Delete", self.delete, "Ctrl+Backspace" if MAC else "Ctrl+Del"),
             None,
             a("select_all", "Select All", self._select_all, KEYS.SelectAll),
             a("deselect_all", "Deselect All", self._deselect_all, "Ctrl+Shift+A"),
             None, find)

        def panel(name, text, keys, *names):
            return a(name, text, lambda: self._toggle(*names), keys, checkable=True)
        self.panel_actions = {"show_tree": ("tree",), "show_properties": ("properties",), "show_macro": ("macro",),
                              "show_selector": ("selector",), "show_column_1": ("tree", "properties"),
                              "show_column_2": ("macro", "selector"), "show_console": ("console",)}
        menu("View",
             a("design_editor", "Design Editor", lambda: self.canvas_panel.show_viewer(False), "F1", checkable=True),
             a("bloom_viewer", "Bloom Movie", lambda: self.canvas_panel.show_viewer(True), "F2", checkable=True),
             None,
             a("zoom_in", "Zoom In", canvas.zoom_in, "Ctrl+="), a("zoom_out", "Zoom Out", canvas.zoom_out, "Ctrl+-"),
             a("fit_project", "Fit to Project", canvas.fit_project, "Ctrl+Shift+1"),
             a("fit_design", "Fit to Design", canvas.fit_selected, "Ctrl+Shift+2"),
             a("show_grid", "Show Grid", lambda: canvas.toggle("grid"), "Ctrl+'", checkable=True),
             a("show_origin", "Show Origin", lambda: canvas.toggle("origin"), checkable=True),
             a("show_flowers", "Show Flowers", lambda: canvas.toggle("flowers"), checkable=True),
             a("move_label", "Move Label", self._move_label, "Ctrl+L", checkable=True),
             None,
             panel("show_tree", "Show Project Tree", "Ctrl+Shift+P", "tree"),
             panel("show_properties", "Show Properties", "Ctrl+Shift+I", "properties"),
             panel("show_macro", "Show Plant Filters", "Ctrl+Shift+F", "macro"),
             panel("show_selector", "Show Plant Selector", "Ctrl+Shift+L", "selector"),
             None,
             panel("show_column_1", "Toggle Column 1", "Ctrl+Alt+1", "tree", "properties"),
             panel("show_column_2", "Toggle Column 2", "Ctrl+Alt+2", "macro", "selector"),
             panel("show_console", "View Console Panel", "Ctrl+Alt+J", "console"),
             None,
             a("reset_layout", "Reset Layout", lambda: (self.reset_layout(), self._update())))
        menu("Window",
             a("minimize", "Minimize", self.showMinimized, "Ctrl+M"),
             a("zoom", "Zoom", lambda: self.showNormal() if self.isMaximized() else self.showMaximized()),
             None, a("to_front", "Bring All to Front", lambda: [w.raise_() for w in self._windows()]))
        menu("Help",
             a("help", "ReGenesis Help", self.show_manual, "Ctrl+Shift+?"), a("report", "Report a Bug", self.report_bug),
             a("about", "About ReGenesis", self.show_about, role=roles.AboutRole),
             a("settings", "Preferences...", self.show_settings, "Ctrl+,", roles.PreferencesRole),
             a("quit", "Quit ReGenesis", self.quit, KEYS.Quit, roles.QuitRole))

        # Items that appear only in the tree's context menus
        a("rename", "Rename...", tree.rename_selected)
        a("clear", "Clear Plants and Macros...", self.clear_design)
        a("include", "Include in Project", self._toggle_included, checkable=True)
        a("expand_all", "Expand All", lambda: tree.expand_all(True)).setShortcutVisibleInContextMenu(True)
        a("collapse_all", "Collapse All", lambda: tree.expand_all(False))
        a("export", "Export Plant List...", self.export_list)
        a("close_project", "Close Project", self.close_project)
        self.commands = [c if c.menu else replace(c, menu="Project Tree") for c in self.commands]

    def _update(self, *_) -> None:
        """Bring the title and menus up to date."""
        w, act = self.workspace, self.actions_by_name
        document, node = w.document, w.node
        for name, label, text in (("undo", document and document.undo_label, "Undo"),
                                  ("redo", document and document.redo_label, "Redo")):
            act[name].setText(f"{text} {label}" if label else f"Can't {text}")
            act[name].setEnabled(bool(label))
        for name in ("close", "save", "save_as", "rename_project", "new_region", "new_design", "rename", "close_project",
                     "zoom_in", "zoom_out", "fit_project", "project_settings", "project_info"):
            act[name].setEnabled(document is not None)
        for name in ("duplicate", "delete", "include", "fit_design"):
            act[name].setEnabled(isinstance(node, (Region, Design)))
        listed = node is not None and bool(listed_designs(document.project, node.id))
        for name in ("export", "export_csv", "export_pdf"):
            act[name].setEnabled(listed)
        act["validate"].setEnabled(isinstance(node, Design) and node.holds_plants)
        act["clear"].setEnabled(isinstance(node, Design) and bool(node.macro or node.turned_on or node.turned_off))
        act["include"].setChecked(isinstance(node, (Region, Design)) and node.included)
        for name in ("expand_all", "collapse_all"):
            act[name].setEnabled(bool(getattr(node, "children", ())))
        self._update_plants_menu()
        fixed = document is not None and document.read_only
        for name in CHANGES if fixed else ():
            act[name].setEnabled(False)
        self.banner.setVisible(fixed)
        viewing = self.canvas.viewing
        act["design_editor"].setChecked(not viewing)
        act["bloom_viewer"].setChecked(viewing)
        for name in ("show_grid", "show_origin", "move_label"):
            act[name].setEnabled(document is not None and not viewing and not (fixed and name == "move_label"))
        act["show_grid"].setChecked(self.canvas.grid)
        act["show_origin"].setChecked(self.canvas.origin)
        act["show_flowers"].setEnabled(document is not None)
        act["show_flowers"].setChecked(self.canvas.flowers)
        act["move_label"].setChecked(self.canvas.moving_label)
        for name, panels in self.panel_actions.items():
            act[name].setChecked(any(not self.panels[p].isHidden() for p in panels))
        name = (document.path.name if document.path else document.project.name) if document else ""
        self.setWindowTitle(f"ReGenesis — {name}[*]" if name else "ReGenesis")
        self.setWindowModified(bool(document and document.modified))
        self.setWindowFilePath(str(document.path) if document and document.path else "")

    def _update_plants_menu(self) -> None:
        for name in ("modify_plant", "plant_info", "choose_name"):
            self.actions_by_name[name].setEnabled(self.selector.focused is not None)

    def tree_menu(self, on_node: bool) -> QMenu:
        """The context menu for the selected node, or for the empty part of the tree."""
        menu, node = QMenu(self), self.workspace.node
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if not on_node or node is None:
            names = ["new_project", "open"]
        else:
            menu.addAction(f"{type(node).__name__}: {node.name.replace('&', '&&')}").setEnabled(False)
            names = {Project: "- new_design new_region - paste - rename - expand_all collapse_all - export - close_project",
                     Region: "- new_design new_region - cut copy paste duplicate - rename delete - include - "
                             "expand_all collapse_all - export",
                     Design: "- cut copy paste duplicate - rename delete clear - include - export"}[type(node)].split()
        for name in names:
            menu.addSeparator() if name == "-" else menu.addAction(self.actions_by_name[name])
        fixed = bool(self.workspace.document and self.workspace.document.read_only)
        self.actions_by_name["paste"].setEnabled(self.workspace.clipboard is not None and not fixed or not on_node)
        # Afterwards Paste must work again, because it also pastes text
        menu.aboutToHide.connect(lambda: self.actions_by_name["paste"].setEnabled(True))
        return menu

    def _show_tree_menu(self, where) -> None:
        position, on_node = where
        self.tree_menu(on_node).popup(position)

    def _fill_recent(self) -> None:
        self.recent_menu.clear()
        for path in self.storage.recent_projects():
            action = self.recent_menu.addAction(path.name, lambda p=path: self.open_project(p))
            action.setToolTip(str(path))
        if self.recent_menu.isEmpty():
            self.recent_menu.addAction("No Recent Projects").setEnabled(False)
        self.recent_menu.addSeparator()
        self.recent_menu.addAction("Clear Recent", self.storage.clear_recent_projects)

    # The user's own plants

    def _plant_form(self, plant_id: str | None, name: str = "") -> PlantForm | None:
        document = self.workspace.document
        planner = self.plans.planner or self.workspace.databases.planner(Project())
        if planner is None:
            QMessageBox.information(self, "My Plants", "No plant database was found. Choose one in Preferences first.")
            return None
        if plant_id is not None and plant_id not in planner.db.plants:
            plant_id = planner.db.same.get(plant_id)
            if plant_id is None:
                QMessageBox.information(self, "Modify Plant", "The database in use does not have this plant, so it cannot be shown here.")
                return None
        metric = document.project.metric if document else self.preferences.now.metric
        return PlantForm(planner.db, self.preferences, metric, plant_id, name, self)

    def add_plant(self, name: str = "") -> None:
        form = self._plant_form(None, name)
        if form and form.exec():
            self._tell_added(form.saved_id)

    def _tell_added(self, plant_id: str) -> None:
        """Say whether the selected design offers the new plant, and select it if so."""
        planner, node = self.plans.planner, self.workspace.node
        if not planner:
            return
        plant = planner.db.plants[planner.db.same.get(plant_id, plant_id)]
        text = f"{plant.title} is now in your plants."
        if isinstance(node, Design) and node.holds_plants:
            reason = planner.selection(self.workspace.document.project, node).unavailable.get(plant.plant_id)
            text += f" {node.name} does not offer it: {reason}." if reason else f" {node.name} offers it. Enable it in the Plant Selector."
            if not reason:
                self.selector.find.setText(plant.title)
        self.statusBar().showMessage(text, 15000)

    def modify_plant(self, plant_id: str) -> None:
        form = self._plant_form(plant_id)
        if form:
            form.exec()

    def show_my_plants(self) -> None:
        MyPlantsWindow(self.preferences, lambda p: self.modify_plant(p) if p else self.add_plant(), self._folder(), self,
                       self.preview_sheet, bool(self.workspace.document and self.workspace.document.project.metric)).exec()

    def preview_sheet(self, path: Path, parent: QWidget) -> None:
        """Show what a spreadsheet of plants would add, and add what the user ticks."""
        planner = self.plans.planner or self.workspace.databases.planner(Project())
        if planner is None:
            QMessageBox.information(parent, "Import Spreadsheet", "No plant database was found. Choose one in Preferences first.")
            return
        try:
            sheet = read_sheet(path, planner.db, self.preferences.mine, wild_plants())
        except SheetError as error:
            QMessageBox.warning(parent, "Import Spreadsheet", str(error))
            return
        SheetWindow(self.preferences, planner.db, path, sheet, parent).exec()

    # Settings

    def show_settings(self) -> None:
        SettingsWindow(self.preferences, self.commands, self).exec()

    def _use_settings(self) -> None:
        use = self.preferences.now
        for name, keys in self._standard.items():
            chosen = use.shortcuts.get(name)
            self.actions_by_name[name].setShortcuts(keys if chosen is None else [QKeySequence(chosen)] if chosen else [])
        self.canvas_panel.show_keys(*(self.actions_by_name[n].shortcut().toString(QKeySequence.SequenceFormat.NativeText)
                                      for n in ("design_editor", "bloom_viewer")))
        self._autosave.stop()
        if use.autosave_minutes:
            self._autosave.start(use.autosave_minutes * 60_000)
        if self._text_scale != FONT_SIZES[use.font_size]:
            self._text_scale = FONT_SIZES[use.font_size]
            set_scale(self._text_scale)
            if QApplication.instance().styleSheet() != stylesheet():        # it also resets the editor's font in all windows
                QApplication.instance().setStyleSheet(stylesheet())
            left, middle, right = self.grid.sizes()     # wide enough for the text, unless the user closed a column
            wide = [max(now, scaled(usual)) if now else 0 for now, usual in ((left, LEFT), (middle, MIDDLE))]
            self.grid.setSizes([*wide, max(left + middle + right - sum(wide), 200)])
            self.macro.edit.set_text_size()
            self.selector.set_text_size()
            self.workspace.projects_changed.emit()

    def save_quietly(self) -> None:
        """Auto-save. Only projects that have a file; one that cannot be saved stays marked as changed."""
        if self.canvas.busy or self.tree.name_field:
            QTimer.singleShot(BUSY_MS, self, self.save_quietly)     # saving would interrupt what the user is doing
            return
        for document in self.workspace.documents:
            if document.path and document.modified:
                try:
                    self.workspace.save(document)
                except OSError:
                    pass

    # Files

    def new_project(self) -> None:
        self.workspace.new_project()
        self.tree.rename_selected()

    def open_project(self, path: Path | None = None) -> None:
        if path is None:
            chosen, _ = QFileDialog.getOpenFileName(self, "Open Project", self._folder(), FILES)
            if not chosen:
                return
            path = Path(chosen)
        if self.workspace.find(path):
            self.workspace.open(path)
            return
        read_only = False
        copy = next((c for c in left_behind(self.workspace.recovery.folder) if c.path and c.path.resolve() == Path(path).resolve()), None)
        lock, name = locks.read_lock(path), Path(path).name
        if lock and locks.is_active(lock):
            copy, read_only = None, True
            if not self.ask_read_only(name, lock):
                return
        elif copy or lock and lock.get("hostname") != locks.this_computer():
            answer = self.ask_recover(name, copy)
            if answer == "cancel":
                return
            if answer == "open" and copy:
                remove(copy.file)
                copy = None
        try:
            self.workspace.open(path, read_only, copy)
        except ProjectFileError as error:
            QMessageBox.warning(self, "Open Project", str(error))
        else:
            self.storage.add_recent_project(path, self.preferences.now.recent_projects_max)
            self.save_session()

    def ask_read_only(self, name: str, lock: dict) -> bool:
        """Someone else has the project open. True to open it without being able to change it."""
        here = lock.get("hostname") == locks.this_computer()
        where = ("in another ReGenesis window" if here else
                 f"by {lock.get('user') or 'someone'} on the computer '{lock.get('hostname')}'")
        return self._ask("Project is already open", f"'{name}' is open {where}. You can look at it here, but not change it.",
                         {"Open Read-Only": True}, False)

    def ask_recover(self, name: str, copy: Copy | None) -> str:
        """The project was left open. Returns "recover", "open" or "cancel"."""
        title = "Project was not closed properly"
        if copy is None:
            return self._ask(title, f"'{name}' was open on another computer more than a day ago. If it is still open there, "
                             "changes made in one place can be lost.", {"Open Anyway": "open"}, "cancel")
        when = f"{copy.time:%B} {copy.time.day} at {copy.time:%H:%M}"
        return self._ask(title, f"'{name}' had changes that were not saved. ReGenesis has a copy of them from {when}.\n\n"
                         "Recover brings the changes back. Open Anyway deletes the copy and opens the project as it was last saved.",
                         {"Recover": "recover", "Open Anyway": "open"}, "cancel")

    def _ask(self, title: str, text: str, answers: dict, otherwise):
        """A question with a button for each answer, and Cancel."""
        box = QMessageBox(QMessageBox.Icon.Warning, title, title, QMessageBox.StandardButton.Cancel, self)
        box.setInformativeText(text)
        buttons = {box.addButton(label, QMessageBox.ButtonRole.AcceptRole): answer for label, answer in answers.items()}
        box.setDefaultButton(next(iter(buttons)))
        box.exec()
        return next((answer for button, answer in buttons.items() if button is box.clickedButton()), otherwise)

    # Windows, and what was open last time

    def _windows(self) -> list["MainWindow"]:
        return [w for w in self.open_windows if w.storage is self.storage]

    def new_window(self) -> "MainWindow":
        window = MainWindow(beside=self)
        window.move(self.pos() + QPoint(30, 30))
        window.show()
        return window

    def _now_open(self) -> dict:
        documents = [d for d in self.workspace.documents if d.path]
        current = self.workspace.document
        return {"projects": [str(d.path.resolve()) for d in documents],
                "selected": str(current.path.resolve()) if current in documents else None}

    def save_session(self) -> None:
        """Remember which projects are open, window by window."""
        if not MainWindow._quitting:
            self.storage.write("session", [w._now_open() for w in self._windows()])

    def restore_session(self) -> None:
        """Open what was open last time, and bring back new projects that were never saved."""
        if self.preferences.plants_problem:
            QMessageBox.warning(self, "My Plants", self.preferences.plants_problem)
            self.preferences.plants_problem = ""
        window, missing, busy = self, [], []
        for entry in self.storage.read("session", []) if self.preferences.now.reopen_projects else []:
            paths = entry.get("projects") if isinstance(entry, dict) else None
            paths = [Path(p) for p in paths if isinstance(p, str)] if isinstance(paths, list) else []
            missing += [p.name for p in paths if not p.is_file()]
            busy += [p.name for p in paths if locks.holder(p, "")]
            if not (paths := [p for p in paths if p.is_file() and not locks.holder(p, "")]):
                continue
            window = window or self.new_window()
            for path in paths:
                window.open_project(path)
            if isinstance(entry.get("selected"), str) and window.workspace.find(entry["selected"]):
                window.workspace.open(entry["selected"])
            window = None
        for copy in left_behind(self.workspace.recovery.folder):
            if copy.path is None:
                self.workspace.add(Document.unsaved(copy.project, copy.ui_state))
                self.workspace.keep_copies()
                remove(copy.file)
                self.statusBar().showMessage(f"'{copy.project.name}' was never saved. ReGenesis brought it back.", 15000)
        if missing:
            self.statusBar().showMessage(f"Could not find {_listed(missing)}, which {'was' if len(missing) == 1 else 'were'} "
                                         "open last time.", 15000)
        elif busy:
            self.statusBar().showMessage(f"Did not reopen {_listed(busy)}, because it is open elsewhere.", 15000)

    def quit(self) -> bool:
        """Close every window. False if the user cancels."""
        windows, MainWindow._quitting = self._windows(), True
        try:
            # Ask about everything first, so that Cancel leaves every window open
            done = all(w._may_close_all() for w in windows)
            for window in windows if done else ():
                window._asked = True
                window.close()
        finally:
            MainWindow._quitting = False
        if done:
            self.storage.write("session", [w.last_open for w in windows])
        else:
            self.save_session()
        return done

    def save_project(self, document: Document | None = None) -> bool:
        """True if the project was saved."""
        document = document or self.workspace.document
        return self._write(document, document.path) if document.path and not document.read_only else self.save_project_as(document)

    def save_project_as(self, document: Document | None = None) -> bool:
        document = document or self.workspace.document
        start = document.path or Path(self._folder()) / f"{file_name(document.project.name)}.rgp"
        chosen, _ = QFileDialog.getSaveFileName(self, "Save Project As", str(start), FILES)
        if not chosen:
            return False
        path = Path(chosen)
        path = path if path.suffix.lower() == ".rgp" else path.with_name(path.name + ".rgp")
        if locks.holder(path, self.workspace.window_id):
            QMessageBox.warning(self, "Save Project As", f"'{path.name}' is open elsewhere, so it cannot be replaced. Choose another name.")
            return False
        return self._write(document, path)

    def _write(self, document: Document, path: Path) -> bool:
        try:
            self.workspace.save(document, path)
        except OSError as error:
            QMessageBox.warning(self, "Save Project", f"'{path.name}' could not be saved: {error.strerror}.\n\n"
                                                      "Your changes are still open in ReGenesis.")
            return False
        self.storage.add_recent_project(path, self.preferences.now.recent_projects_max)
        self.save_session()
        return True

    def _folder(self) -> str:
        document = self.workspace.document
        if document and document.path:
            return str(document.path.parent)
        return self.preferences.now.save_folder or str(Path.home() / "Documents")

    def close_project(self, document: Document | None = None) -> bool:
        """Close a project, offering to save it first. False if the user cancels."""
        document = document or self.workspace.document
        if not self._may_close(document):
            return False
        self.workspace.close(document)
        self.save_session()
        return True

    def _may_close_all(self) -> bool:
        self._finish_typing()
        return all(self._may_close(document) for document in list(self.workspace.documents))

    def _may_close(self, document: Document) -> bool:
        if not document.modified:
            return True
        choice = self.ask_to_save(document.project.name)
        if choice == QMessageBox.StandardButton.Save:
            return self.save_project(document)
        return choice == QMessageBox.StandardButton.Discard

    def ask_to_save(self, name: str) -> QMessageBox.StandardButton:
        buttons = QMessageBox.StandardButton
        box = QMessageBox(QMessageBox.Icon.Warning, "ReGenesis",
                          f"Do you want to save the changes made to '{name}'?",
                          buttons.Save | buttons.Discard | buttons.Cancel, self)
        box.button(buttons.Discard).setText("Don't Save")
        box.setDefaultButton(buttons.Save)
        return buttons(box.exec())

    def closeEvent(self, event) -> None:
        """Asks about each project with changes. Cancel on any of them keeps the window open."""
        if self not in self.open_windows:
            event.accept()          # closed already
            return
        if self._asked or self._may_close_all():
            self.plans.stop()
            self._autosave.stop()
            self._copies.stop()
            self._save_layout()
            self.last_open = self._now_open()
            if self._windows() == [self]:
                self.save_session()             # closing the last window is quitting
            for document in self.workspace.documents:
                self.workspace.let_go(document)
            locks.open_windows.discard(self.workspace.window_id)
            self.open_windows.remove(self)
            self._closed.append(self)
            if others := self._windows():
                for document in list(self.workspace.documents):
                    self.workspace.close(document)
                others[0].save_session()
            event.accept()
        else:
            event.ignore()

    def export_list(self, kind: str | None = None) -> None:
        """Save the plant list of the selected node. kind is "csv", "pdf" or None to ask."""
        project, node, planner = self.workspace.document.project, self.workspace.node, self.plans.planner
        title = "Export Plant List"
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)       # beds not worked out yet may take a moment
        try:
            plants = plant_list(planner, project, node.id) if planner else None
        finally:
            QApplication.restoreOverrideCursor()
        if not plants or not plants.plants:
            QMessageBox.information(self, title, f"There are no plants in '{node.name}' yet. Turn some on in the Plant Selector first.")
            return
        if plants.problems and not self.confirm(
                f"Not all of the plants you asked for fit in {_listed(plants.problems)}, so the list has fewer. "
                "The Log explains how to fix it.", "Export Anyway"):
            return
        kind = kind or self.ask_kind(node.name)
        if not kind:
            return
        name = project.name if node is project else f"{project.name} - {node.name}"
        chosen, _ = QFileDialog.getSaveFileName(self, f"{title}: {node.name}", str(Path(self._folder()) / f"{file_name(name)} Plant List.{kind}"),
                                                {"csv": "Spreadsheet (*.csv)", "pdf": "PDF document (*.pdf)"}[kind])
        if not chosen:
            return
        path = Path(chosen)
        if path.suffix.lower() != f".{kind}":
            path = path.with_name(f"{path.name}.{kind}")
            if path.exists() and not self.confirm(f"'{path.name}' already exists. Replace it?", "Replace"):
                return
        date = datetime.now().strftime(DATE_FORMATS[date_format(self.preferences.now)])
        data = as_csv(plants, project.metric) if kind == "csv" else as_pdf(plants, planner, project, node.id, date)
        try:
            path.write_bytes(data)
        except OSError as error:
            QMessageBox.warning(self, title, f"'{path.name}' could not be saved: {error.strerror}.")
        else:
            self.statusBar().showMessage(f"Saved '{path.name}' in {path.parent.name}", 8000)

    def ask_kind(self, name: str) -> str | None:
        """Which kind of file to export: "csv", "pdf" or None if the user cancels."""
        box = QMessageBox(QMessageBox.Icon.Question, "Export Plant List", f"Export the plant list of '{name}' as:",
                          QMessageBox.StandardButton.Cancel, self)
        box.setInformativeText("PDF is for printing and sharing, and has a drawing of the beds. "
                               "CSV opens in spreadsheet programs, and has a column for each bed.")
        kinds = {box.addButton(text, QMessageBox.ButtonRole.AcceptRole): kind for text, kind in (("PDF", "pdf"), ("CSV", "csv"))}
        box.exec()
        return next((kind for button, kind in kinds.items() if button is box.clickedButton()), None)

    # Editing. Cut, copy and paste go to a text field if the user is typing in one.

    def _finish_typing(self) -> None:
        self.tree.finish_typing()
        self.properties.finish_typing()
        self.macro.finish_typing()

    def _text_field(self) -> QLineEdit | QPlainTextEdit | None:
        widget = QApplication.focusWidget()
        if isinstance(widget, QAbstractSpinBox):
            return widget.findChild(QLineEdit)
        return widget if isinstance(widget, (QLineEdit, QPlainTextEdit)) else None

    def _undo(self, what: str) -> None:
        field = self._text_field()
        self.macro.finish_typing()
        if self.tree.name_field or isinstance(field, QLineEdit) and what == "undo" and field.isUndoAvailable():
            getattr(field, what)()      # take back typing that is not in the project yet
        elif self.workspace.document:
            getattr(self.workspace.document, what)()

    def _select_all(self) -> None:
        if field := self._text_field():
            field.selectAll()
        elif self.selector.list.hasFocus():
            self.selector.list.selectAll()

    def _deselect_all(self) -> None:
        """The selected text, plants or vertex. A node in the tree stays selected."""
        field = self._text_field()
        if isinstance(field, QLineEdit):
            field.deselect()
        elif field:
            cursor = field.textCursor()
            cursor.clearSelection()
            field.setTextCursor(cursor)
        else:
            self.selector.list.clearSelection()
            self.canvas.deselect_vertex()

    def _show_project(self, tab: int) -> None:
        """The project's properties (0) or numbers (1)."""
        self.panels["properties"].show()
        self._show_columns()
        self.properties.show_project(tab)
        self._update()

    def _find(self) -> None:
        """In the commands if the user is working there, or else in the plant list."""
        if self.macro.isAncestorOf(QApplication.focusWidget() or self):
            self.macro.open_find()
        else:
            self.selector.find.setFocus()
            self.selector.find.selectAll()

    def _find_again(self, step: int) -> None:
        if self.macro.find.text():
            self.macro._step_match(step)
        elif step > 0:
            self.selector.find_next()

    def _selected_part(self) -> Region | Design | None:
        """The selected node, unless it is a project or the user is typing."""
        node = self.workspace.node
        return node if isinstance(node, (Region, Design)) and not self._text_field() else None

    def cut(self) -> None:
        if field := self._text_field():
            field.cut()
        elif self.selector.list.hasFocus():
            return          # the design itself must not be cut by mistake
        elif (node := self._selected_part()) and not self.workspace.document.read_only:
            self._remove(node, lambda document: document.cut(node.id))
            self.workspace.clipboard = node

    def copy(self) -> None:
        if field := self._text_field():
            field.copy()
        elif self.selector.list.hasFocus():
            self.selector.copy()
        elif node := self._selected_part():
            self.workspace.clipboard = node

    def paste(self) -> None:
        w = self.workspace
        if field := self._text_field():
            field.paste()
        elif w.clipboard and w.document and not w.document.read_only:
            w.select(w.document, w.document.paste(w.clipboard, w.selected_id))

    def duplicate(self) -> None:
        if node := self._selected_part():
            document = self.workspace.document
            self.workspace.select(document, document.duplicate(node.id))

    def delete(self) -> None:
        if not (node := self._selected_part()):
            return
        inside = len(list(_everything_in(node)))
        if inside:
            also = "the 1 item" if inside == 1 else f"all {inside} items"
            if not self.confirm(f"Delete '{node.name}' and {also} inside it?", "Delete"):
                return
        self._remove(node, lambda document: document.delete(node.id))

    def _remove(self, node, remove) -> None:
        """Take a node out and select what held it."""
        document = self.workspace.document
        self.workspace.select(document, document.project.parent(node.id).id)
        remove(document)

    def clear_design(self) -> None:
        node = self.workspace.node
        if isinstance(node, Design) and self.confirm(f"Remove all plant choices and macros from '{node.name}'?", "Clear"):
            self.workspace.document.clear_design(node.id)

    def confirm(self, question: str, yes: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, "ReGenesis", question, QMessageBox.StandardButton.Cancel, self)
        button = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(button)
        box.exec()
        return box.clickedButton() is button

    def _add_node(self, add) -> None:
        """Add a region or design, with its name ready to type over."""
        w = self.workspace
        w.select(w.document, add(w.document, w.container_id))
        self.tree.rename_selected()

    def _rename_project(self) -> None:
        self.workspace.select(self.workspace.document)
        self.tree.rename_selected()

    def _move_label(self) -> None:
        self.canvas.setFocus()          # so that Esc reaches it
        self.canvas.move_label()

    def _toggle_included(self) -> None:
        node = self.workspace.node
        if isinstance(node, (Region, Design)):
            self.workspace.document.set_included(node.id, not node.included)

    def show_manual(self) -> None:
        """Opens in the program that the computer uses for PDF files."""
        if not MANUAL.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(MANUAL))):
            QMessageBox.warning(self, "ReGenesis Help", f"The manual could not be opened. It is also on the web: {MANUAL_PAGE}")

    def report_bug(self) -> None:
        """Opens a page in the web browser. Nothing is sent until the user submits it there."""
        address, query = QUrl(BUG_PAGE), QUrlQuery()
        query.addQueryItem("body", f"What happened:\n\nWhat I expected:\n\nReGenesis {__version__}, {platform.system()} {platform.release()}")
        address.setQuery(query)
        QDesktopServices.openUrl(address)

    def show_about(self) -> None:
        planner = self.plans.planner or self.workspace.databases.planner(Project())
        AboutWindow(planner.db if planner else None, self).exec()


def _listed(names) -> str:
    """Such as 'Left Bed' and 'Right Bed'."""
    *most, last = (f"'{name}'" for name in names)
    return f"{', '.join(most)} and {last}" if most else last


def _everything_in(node):
    for child in getattr(node, "children", ()):
        yield child
        yield from _everything_in(child)
