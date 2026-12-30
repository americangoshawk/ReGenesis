"""The Preferences window."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QLocale, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QDialog, QDialogButtonBox, QFileDialog, QFrame, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QStackedWidget, QTabBar, QVBoxLayout, QWidget)

from regenesis.core.databases import plants_file
from regenesis.core.exchange import ExchangeError, read_names_file, write_names_file
from regenesis.core.macro import SPACING_RANGE
from regenesis.core.plants import NAME_DISPLAYS
from regenesis.core.project import FEET_PER_METER
from regenesis.core.settings import AUTOSAVE_MINUTES, DATE_FORMATS, FONT_SIZES, GRIDS, SPREADS, Settings
from regenesis.ui.fields import Choice, Multiplier, NumberField
from regenesis.ui.preferences import Preferences
from regenesis.ui.properties import PROPERTIES, REGION_ORDER
from regenesis.ui.shortcuts import Command, ShortcutsPage

BOUNDARIES = {"project": "Project Boundary", "region": "Region Boundary", "design": "Design Boundary"}


class SettingsWindow(QDialog):
    def __init__(self, preferences: Preferences, commands: list[Command], parent: QWidget | None = None):
        super().__init__(parent)
        self.preferences = preferences
        self.setWindowTitle("Preferences")
        self.resize(560, 640)
        self.names = dict(preferences.names)
        self.fields: dict[str, QWidget] = {}
        self._sections = QVBoxLayout()
        self._sections.setSpacing(12)
        self._build()
        self._sections.addStretch()
        page = QWidget(objectName="page")
        page.setLayout(self._sections)
        self._sections.setContentsMargins(14, 12, 14, 12)
        scroll = QScrollArea(widgetResizable=True, objectName="scrolling")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        self.shortcuts = ShortcutsPage(commands, preferences.now.shortcuts)
        self.tabs = QTabBar(objectName="panelTabs")
        self.tabs.setDrawBase(False)
        self.stack = QStackedWidget()
        for title, widget in (("General", scroll), ("Keyboard Shortcuts", self.shortcuts)):
            self.tabs.addTab(title)
            self.stack.addWidget(widget)
        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        self.message = QLabel(objectName="note")
        kinds = QDialogButtonBox.StandardButton
        self.buttons = QDialogButtonBox(kinds.Ok | kinds.Cancel | kinds.Apply)
        self.buttons.accepted.connect(lambda: self.apply() and self.accept())
        self.buttons.rejected.connect(self.reject)
        self.buttons.button(kinds.Apply).clicked.connect(self.apply)
        for button in self.buttons.buttons():       # Enter in a field must not close the window
            button.setAutoDefault(False)
        bottom = QHBoxLayout()
        bottom.setContentsMargins(14, 8, 14, 12)
        bottom.addWidget(self.message, 1)
        bottom.addWidget(self.buttons)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.tabs)
        column.addWidget(self.stack, 1)
        column.addLayout(bottom)

    # The sections

    def _section(self, title: str, note: str = "") -> QGridLayout:
        box = QGroupBox(title)
        grid = QGridLayout(box)
        grid.setContentsMargins(12, 8, 12, 10)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.setColumnMinimumWidth(0, 150)
        grid.setColumnStretch(1, 1)
        self._sections.addWidget(box)
        if note:
            text = QLabel(note, objectName="subLabel")
            text.setWordWrap(True)
            grid.addWidget(text, 0, 0, 1, 2)
        return grid

    def _add(self, grid: QGridLayout, name: str, label: str, field: QWidget, tip: str, whole: QWidget | None = None) -> None:
        """A label and its field. whole is the widget to show, if the field is only a part of it."""
        row = grid.rowCount()
        grid.addWidget(QLabel(label, objectName="fieldLabel"), row, 0)
        grid.addWidget(whole or field, row, 1)
        field.setToolTip(tip)
        field.setAccessibleName(label)
        self.fields[name] = field

    def _choice(self, options, value) -> Choice:
        field = Choice(options)
        field.show_value(value)
        return field

    def _build(self) -> None:
        now, databases = self.preferences.now, self.preferences.databases
        grid = self._section("Display")
        self._add(grid, "font_size", "Font Size", self._choice([(s, s) for s in FONT_SIZES], now.font_size),
                  "Adjust text size throughout the application. Does not affect the canvas.")
        self._add(grid, "grid", "Grid Spacing", self._choice([(g, f"{g} feet or meters") for g in GRIDS], now.grid),
                  "Distance between the main grid lines, in the units of the project.")

        self._add(grid, "date_format", "Date Format", self._choice([(d, d) for d in DATE_FORMATS], date_format(now)),
                  "Format for dates in exported plant lists.")

        grid = self._section("Boundaries")
        self.outlines: dict[str, str] = {}
        for kind, label in BOUNDARIES.items():
            color, width = now.outlines[kind]
            button = QPushButton("Change...")
            button.clicked.connect(lambda _=False, k=kind: self._choose_color(k))
            field = self._choice([(w, f"{w} px") for w in range(1, 6)], width)
            self._add(grid, f"{kind}_width", label, field, f"Thickness of {kind} boundaries.", _row(button, field))
            self.fields[f"{kind}_color"] = button
            button.setToolTip(f"Color of {kind} boundaries.")
            button.setAccessibleName(f"{label} color")
            self._show_color(kind, color)

        grid = self._section("New Projects", "Used when a project is created. Projects you already have are not changed.")
        self._add(grid, "metric", "Measurement Units", self._choice([(False, "Imperial"), (True, "Metric")], now.metric),
                  "Units for distances and areas.")
        private = "Lat./Long. are restricted to 2 decimal places for security, which is about 1.1 km."
        for name, label, limit, hint in (("lat", "Latitude", 90, "e.g. 44.02"), ("lng", "Longitude", 180, "e.g. -92.47")):
            field, value = NumberField(-limit, limit, hint), getattr(now, name)
            field.show_text(self, "" if value is None else f"{value:.2f}")
            self._add(grid, name, label, field, private)
        for name in REGION_ORDER:
            label, _, options, tip = PROPERTIES[name]
            if options:
                field = self._choice(options, now.defaults[name])
            else:
                field = Multiplier(*SPACING_RANGE)
                field.setValue(now.defaults[name])
                tip = "Starting spacing for new projects. 1.0x means mature plants just touch; lower values plant more closely."
            self._add(grid, name, f"Default {label}", field, tip)

        grid = self._section("Plants")
        self._add(grid, "double_click", "Turn Plants On With",
                  self._choice([(False, "Space bar"), (True, "Double-click")], now.double_click),
                  "Space bar: a double-click opens the plant's menu.\nDouble-click: turns the plant on or off. The space bar works "
                  "too, and the right mouse button opens the menu.")
        self._add(grid, "name_display", "Plant Name Display", self._choice([(d, d) for d in NAME_DISPLAYS], now.name_display),
                  "Controls how plant names appear throughout ReGenesis.")
        self._add(grid, "official_names", "Scientific Names",
                  self._choice([(False, "Familiar (used by nurseries)"), (True, "Official (WCVP)")], now.official_names),
                  "Some plants have been renamed. Familiar names are the ones used by native plant nurseries.")
        self.chosen = QWidget()
        QVBoxLayout(self.chosen).setContentsMargins(0, 0, 0, 0)
        self._add(grid, "names", "Names I Chose", self.chosen, "")
        load, self.save_names = QPushButton("Import Names..."), QPushButton("Export Names...")
        load.setToolTip("Add names from a file, for example from another computer.")
        self.save_names.setToolTip("Save these names in a file, to use on another computer or to share.")
        load.clicked.connect(self._import_names)
        self.save_names.clicked.connect(self._export_names)
        self.fields |= {"import_names": load, "export_names": self.save_names}
        grid.addWidget(_row(load, self.save_names), grid.rowCount(), 1, Qt.AlignmentFlag.AlignLeft)
        self._show_names()

        grid = self._section("Plant Placement")
        attempts = self._choice([(n, str(n)) for n in (1, 5, 10, 20, 30, 50)], now.packing_attempts)
        self._add(grid, "packing_attempts", "Packing Attempts", attempts, "How many plant layouts to try before keeping the best "
                  "one. Higher values may fit more plants but take longer.")
        spread = NumberField(*(round(s * self._unit, 2) for s in SPREADS))
        spread.show_text(self, f"{now.default_spread_ft * self._unit:.2f}")
        self._add(grid, "default_spread", f"Default Spread ({'m' if now.metric else 'ft'})", spread,
                  "Used for plants whose spread is not in the database, mostly grasses and sedges.")

        grid = self._section("Plant Database")
        self.database = databases.default
        self.database_name = QLabel(objectName="readOnly")
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._choose_database)
        self._add(grid, "database", "Default Database", browse, "Choose the folder that holds the plant database.",
                  _row(self.database_name, browse))

        grid = self._section("Files")
        self.save_folder = now.save_folder
        self.folder_name = QLabel(objectName="readOnly")
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._choose_folder)
        self._add(grid, "save_folder", "Default Save Location", browse, "Default folder for new project files.",
                  _row(self.folder_name, browse))
        self._add(grid, "reopen_projects", "When ReGenesis Starts", self._choice(
            [(True, "Reopen last projects"), (False, "Start empty")], now.reopen_projects),
                  "Whether to open the projects that were open when you quit.")
        self._add(grid, "show_splash", "Splash Page", self._choice([(True, "Show"), (False, "Don't show")], now.show_splash),
                  "Whether to show the picture with the butterfly while ReGenesis starts.")
        self._add(grid, "autosave_minutes", "Auto-save", self._choice(
            [(m, f"Every {m} minute{'s' * (m > 1)}" if m else "Off") for m in AUTOSAVE_MINUTES], now.autosave_minutes),
                  "Save projects by themselves at regular intervals. A new project must be saved once first.")
        self._add(grid, "recent_projects_max", "Recent Projects",
                  self._choice([(n, str(n)) for n in (5, 10, 15, 20, 30)], now.recent_projects_max),
                  "How many projects to remember in the Open Recent list.")
        self._show_folders()

    @property
    def _unit(self) -> float:
        """Lengths are shown in the units new projects have now."""
        return 1 / FEET_PER_METER if self.preferences.now.metric else 1.0

    # Values that have their own windows

    def _show_color(self, kind: str, color: str) -> None:
        self.outlines[kind] = color
        swatch = QPixmap(QSize(28, 14))
        swatch.fill(QColor(color))
        button = self.fields[f"{kind}_color"]
        button.setIcon(QIcon(swatch))
        button.setIconSize(swatch.size())

    def _choose_color(self, kind: str) -> None:
        color = QColorDialog.getColor(QColor(self.outlines[kind]), self, BOUNDARIES[kind])
        if color.isValid():
            self._show_color(kind, color.name())

    def _choose_folder(self) -> None:
        if chosen := QFileDialog.getExistingDirectory(self, "Default Save Location", self.save_folder or str(_documents())):
            self.save_folder = chosen
            self._show_folders()

    def _choose_database(self) -> None:
        start = str(self.database.parent if self.database else Path.home())
        if chosen := QFileDialog.getExistingDirectory(self, "Choose a Plant Database Folder (not a file)", start):
            if plants_file(Path(chosen)):
                self.database = Path(chosen)
                self._show_folders()
                self.message.clear()
            else:
                self.message.setText(f"'{Path(chosen).name}' is not a plant database.")

    def _show_folders(self) -> None:
        self.folder_name.setText(Path(self.save_folder or _documents()).name)
        self.folder_name.setToolTip(self.save_folder or str(_documents()))
        self.database_name.setText(self.database.name if self.database else "Not found")
        self.database_name.setToolTip(str(self.database or ""))

    def _show_names(self) -> None:
        """The plants the user has named, each with a Reset button."""
        layout, plants = self.chosen.layout(), self._plants
        while layout.count():
            layout.takeAt(0).widget().deleteLater()
        self.save_names.setEnabled(bool(self.names))
        for plant_id, chosen in self.names.items():
            text = QLabel(" · ".join(chosen[k] for k in ("common", "scientific") if k in chosen))
            text.setTextFormat(Qt.TextFormat.PlainText)
            if plant_id in plants:
                text.setToolTip(f"Instead of {', '.join((*plants[plant_id].common_names[:1], plants[plant_id].scientific_name))}")
            reset = QPushButton("Reset")
            reset.setAccessibleName(f"Reset {text.text()}")
            reset.clicked.connect(lambda _=False, p=plant_id: (self.names.pop(p), self._show_names()))
            layout.addWidget(_row(text, reset))
        if not self.names:
            layout.addWidget(QLabel("None yet.", objectName="subLabel"))

    @property
    def _plants(self) -> dict:
        """From all databases in use."""
        return {p: plant for planner in self.preferences.databases.planners for p, plant in planner.db.plants.items()}

    def _import_names(self) -> None:
        """They are put to use with OK or Apply, like everything here."""
        chosen, _ = QFileDialog.getOpenFileName(self, "Import Names", self.save_folder or str(_documents()), "Plant names (*.json)")
        if not chosen:
            return
        try:
            names = read_names_file(Path(chosen))
        except ExchangeError as error:
            QMessageBox.warning(self, "Import Names", str(error))
            return
        both = [p for p in names if p in self.names and self.names[p] != names[p]]
        if both:
            answer = self.ask_which(len(both))
            if answer is None:
                return
            self.names = {**self.names, **names} if answer else {**names, **self.names}
        else:
            self.names |= names
        self._show_names()

    def ask_which(self, number: int) -> bool | None:
        """Whether imported names replace the user's own. None to stop."""
        box = QMessageBox(QMessageBox.Icon.Question, "Import Names",
                          f"{number} plant{' has' if number == 1 else 's have'} a different name in the file than the one you chose. "
                          "Which should be used?", QMessageBox.StandardButton.Cancel, self)
        mine = box.addButton("Keep Mine", QMessageBox.ButtonRole.AcceptRole)
        theirs = box.addButton("Use the File's", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        return {mine: False, theirs: True}.get(box.clickedButton())

    def _export_names(self) -> None:
        start = Path(self.save_folder or _documents()) / "My Plant Names.json"
        chosen, _ = QFileDialog.getSaveFileName(self, "Export Names", str(start), "Plant names (*.json)")
        if chosen:
            path = Path(chosen)
            path = path if path.suffix.lower() == ".json" else path.with_name(f"{path.name}.json")
            try:
                write_names_file(path, self.names, self._plants)
            except OSError as error:
                QMessageBox.warning(self, "Export Names", f"'{path.name}' could not be saved: {error.strerror}.")

    # Saving

    def apply(self) -> bool:
        """Put the settings to use. False if something has to be corrected first."""
        get, now = self.fields, self.preferences.now
        lat, lng = get["lat"], get["lng"]
        blank = not lat.text().strip() and not lng.text().strip()
        problem, field = "", None
        if not blank and (lat.value is None or lng.value is None):
            problem, field = "Enter both a latitude and a longitude, or neither.", lat if lat.value is None else lng
        elif get["default_spread"].value is None:
            problem, field = "Enter a default spread.", get["default_spread"]
        self.message.setText(problem)
        if field:
            self.tabs.setCurrentIndex(0)
            field.setFocus()
            self.stack.widget(0).ensureWidgetVisible(field)
            return False
        spread = get["default_spread"]
        same = {name: get[name].value for name in ("font_size", "grid", "metric", "double_click", "name_display",
                                                   "official_names", "packing_attempts", "autosave_minutes",
                                                   "recent_projects_max", "reopen_projects", "show_splash")}
        settings: Settings = replace(
            now, **same, lat=None if blank else lat.value, lng=None if blank else lng.value,
            outlines={kind: (color, get[f"{kind}_width"].value) for kind, color in self.outlines.items()},
            defaults={name: round(get[name].value(), 2) if name == "spacing" else get[name].value for name in now.defaults},
            date_format=get["date_format"].value if get["date_format"].value != date_format(now) else now.date_format,
            # An unchanged number keeps its exact value, not the rounded one shown
            default_spread_ft=min(max(spread.value / self._unit, SPREADS[0]), SPREADS[1]) if spread.changed else
            now.default_spread_ft,
            save_folder=self.save_folder, shortcuts=dict(self.shortcuts.changed))
        databases = self.preferences.databases
        new_database = self.database and self.database != databases.default
        if new_database:
            databases.set_default(self.database)
        self.preferences.save(settings, self.names)
        if new_database:
            self.preferences.changed.emit()
        spread.show_text(self, f"{settings.default_spread_ft * self._unit:.2f}")
        return True


def _row(*widgets: QWidget) -> QWidget:
    whole = QWidget()
    row = QHBoxLayout(whole)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    for i, widget in enumerate(widgets):
        row.addWidget(widget, 1 if isinstance(widget, (QLabel, Choice)) else 0)
    return whole


def date_format(settings: Settings) -> str:
    """The one the user chose, or else the way of the computer."""
    usual = QLocale.system().dateFormat(QLocale.FormatType.ShortFormat).lower()
    return settings.date_format or ("DD/MM/YYYY" if usual.find("d") < usual.find("m") else "MM/DD/YYYY")


def _documents() -> Path:
    return Path.home() / "Documents"
