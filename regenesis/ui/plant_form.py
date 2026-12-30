"""The Add Plant and Modify Plant window, and the My Plants window."""

from functools import cache
from html import escape
from pathlib import Path

from PySide6.QtCore import QSize, QStringListModel, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox, QCompleter, QDialog, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from regenesis.core.database import Database
from regenesis.core.filters import SOIL_MOISTURE, SOIL_TYPE, SUN, WATER_DEPTHS
from regenesis.core.my_plants import (SHAPE_NAMES, STATES, MyPlants, MyPlantsError, WildPlant, WildPlants, new_plant_id, read_file, tidy,
                                      words_for, write_file)
from regenesis.core.plant_sheet import template
from regenesis.core.plants import MONTHS, web_page
from regenesis.core.project import FEET_PER_METER
from regenesis.ui.blooms import bloom_picture
from regenesis.ui.fields import Choice, NumberField, set_look
from regenesis.ui.preferences import Preferences
from regenesis.ui.style import SHADES

USUAL = ("usual", "")
TEXTS = {"life_cycle": "Life cycle", "usda_zones": "Hardiness zones", "seeds_per_oz": "Seeds per ounce",
         "germination_code": "Germination code", "web_page": "Web page", "source": "Where these facts come from"}


@cache
def wild_plants() -> WildPlants:
    return WildPlants()


def _split(text: str) -> list[str]:
    return list(dict.fromkeys(filter(None, (" ".join(t.split()) for t in text.split(";")))))


class _Checks(QWidget):
    """A check box for each of a few values."""

    def __init__(self, values, changed):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.boxes = {value: QCheckBox(value[0].upper() + value[1:]) for value in values}
        for box in self.boxes.values():
            box.toggled.connect(changed)
            row.addWidget(box)
        row.addStretch()

    @property
    def values(self) -> list[str]:
        return [v for v, box in self.boxes.items() if box.isChecked()]

    def show_values(self, values) -> None:
        for value, box in self.boxes.items():
            box.setChecked(value in values)


class PlantForm(QDialog):
    """Without a plant_id, for adding a plant. With one, for changing that plant of the database, or one the user added."""

    def __init__(self, db: Database, preferences: Preferences, metric: bool = False, plant_id: str | None = None,
                 name: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.db, self.preferences, self.plant_id = db, preferences, plant_id
        self.unit = FEET_PER_METER if metric else 1.0       # feet in what the user types
        mine = preferences.mine
        # The user's entry for this plant may be under another ID, if the database got the plant later
        self.entry_id = next((p for p in sorted(mine.ids) if db.same.get(p, p) == plant_id), plant_id) if plant_id else None
        self.adding = plant_id is None
        self.whole = self.adding or self.entry_id in mine.added      # an entry of the user's own, not changes to another
        self.base = {} if self.whole else db.under.get(plant_id, {})
        self.known = {n.lower(): p for p in db.plants.values() for n in (p.accepted_name, p.scientific_name)}
        self.saved_id: str | None = None
        self.setObjectName("page")
        title = "Add Plant" if self.adding else f"Modify Plant: {db.plants[plant_id].title}"
        self.setWindowTitle(title)
        self.resize(900, 700)
        self._timer = QTimer(self, singleShot=True, interval=0)
        self._timer.timeout.connect(self._check)
        self._build(metric)
        if not self.adding:
            # What the fields say for the database's values, to tell later what the user changed
            self._fill(self.base)
            self.unchanged = self._values()
            self._fill({**self.base, **mine.values(self.entry_id)})
        elif name:
            self.lookup.setText(name)
        (self.lookup if self.adding else self.names).setFocus()
        self._check()

    # Building it

    def _build(self, metric: bool) -> None:
        self.changed = lambda *_: self._timer.start()
        fields = QWidget(objectName="page")
        self._column = QVBoxLayout(fields)
        self._column.setContentsMargins(16, 12, 14, 12)
        self._column.setSpacing(12)
        grid = self._group("Name and where it grows wild")
        self.lookup = self._text("Type a name, such as milkweed, and choose from the list")
        if self.adding:
            self._place(grid, 0, "Look up a wild plant (native to the United States)", self.lookup, whole=True)
            self._offer_wild_plants()
        self.names, self.scientific = self._text("The first is the one shown"), self._text("Such as Asclepias syriaca")
        self.family, self.states = self._text(), self._text("Such as MN, WI, IA")
        self._place(grid, 2, "Common names, separated by semicolons", self.names)
        self._place(grid, 2, "Scientific name", self.scientific, 1)
        self._place(grid, 4, "Family", self.family)
        self._place(grid, 4, "Native states", self.states, 1)
        self.states.setToolTip("The plant is treated as native in every county of these states. Without any, "
                               "a design needs an introduce line to use it.")
        if not self.whole:
            self.scientific.setReadOnly(True)
            self.scientific.setToolTip("To see the plant under another name, use Choose Name.")
            self.states.setPlaceholderText("Counties known to the database")
            self.states.setToolTip("Leave this empty to use the database's counties. If you enter states, such as MN, WI, "
                                   "the plant is treated as native in all of their counties, and only there.")

        unit = "m" if metric else "ft"
        grid = self._group("Needed to offer it for a bed")
        self.sun, self.moisture = _Checks(SUN, self.changed), _Checks(SOIL_MOISTURE, self.changed)
        self._place(grid, 0, "Sun", self.sun, whole=True)
        self._place(grid, 2, "Soil moisture", self.moisture, whole=True)
        self.low, self.high = self._number(), self._number()
        self._place(grid, 4, f"Height from ({unit})", self.low)
        self._place(grid, 4, f"Height to ({unit})", self.high, 1)

        grid = self._group("Makes the design better")
        self.narrow, self.wide = self._number("Not known"), self._number("Not known")
        self._place(grid, 0, f"Spread from ({unit})", self.narrow)
        self._place(grid, 0, f"Spread to ({unit})", self.wide, 1)
        months = [("", "Not known"), *((m, m) for m in MONTHS)]
        self.start, self.end = self._choice(months), self._choice(months)
        self._place(grid, 2, "Blooms from", self.start)
        self._place(grid, 2, "Blooms to", self.end, 1)
        self.color = self._choice([("", "Not known"), *((c, c) for c in SHADES)])
        first = (USUAL, "Usual for its family") if self.adding else (("", ""), "Not known")
        self.shape = self._choice([first, *SHAPE_NAMES.items()])
        self.shape.setIconSize(QSize(18, 18))
        for i, shape in enumerate(SHAPE_NAMES, 1):
            if shape[0] != "none":
                self.shape.setItemIcon(i, QIcon(bloom_picture(*shape, SHADES["Purple"], 18, 2.0)))
        self._place(grid, 4, "Bloom color", self.color)
        self._place(grid, 4, "Flower shape", self.shape, 1)
        self.water, self.soil = _Checks(WATER_DEPTHS, self.changed), _Checks(SOIL_TYPE, self.changed)
        self._place(grid, 6, "Grows in water (none for land plants)", self.water)
        self._place(grid, 6, "Soil type (none if not known)", self.soil, 1)

        self.more = QPushButton("More Fields for Plant Info", checkable=True)
        self.more.setAutoDefault(False)
        self._column.addWidget(self.more, 0, Qt.AlignmentFlag.AlignLeft)
        grid = self._group("Shown in Plant Info only")
        self.extra = grid.parentWidget()
        self.texts = {name: self._text() for name in TEXTS}
        for i, (name, label) in enumerate(TEXTS.items()):
            self._place(grid, i // 2 * 2, label, self.texts[name], i % 2)
        self.wildlife = QPlainTextEdit()
        self.wildlife.setTabChangesFocus(True)
        self.wildlife.setFixedHeight(70)
        self.wildlife.textChanged.connect(self.changed)
        self._place(grid, 6, "Wildlife and garden notes, one on each line", self.wildlife, whole=True)
        self.extra.hide()
        self.more.toggled.connect(self.extra.setVisible)
        self._column.addStretch()
        scroll = QScrollArea(widgetResizable=True, objectName="scrolling")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(fields)

        self.effects = QLabel(objectName="effects")
        self.effects.setWordWrap(True)
        self.effects.setTextFormat(Qt.TextFormat.RichText)
        self.effects.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.save = QPushButton("Add Plant" if self.adding else "Save", default=True)
        self.save.clicked.connect(self._save)
        cancel = QPushButton("Cancel", autoDefault=False)
        cancel.clicked.connect(self.reject)
        self.reset = QPushButton("Reset All", autoDefault=False)
        self.reset.setToolTip("Use the database's values again for everything about this plant.")
        self.reset.setVisible(not self.whole)
        self.reset.clicked.connect(lambda: self._fill(self.base))
        buttons = QHBoxLayout()
        for widget in (self.reset, cancel, self.save):
            widget.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)     # line up on a Mac
        for widget in (self.reset, None, cancel, self.save):
            buttons.addStretch() if widget is None else buttons.addWidget(widget)
        side = QFrame(objectName="formSide")
        side.setFixedWidth(290)
        column = QVBoxLayout(side)
        column.setContentsMargins(16, 14, 16, 14)
        column.addWidget(QLabel("What ReGenesis will do with it", objectName="fieldLabel"))
        column.addWidget(self.effects, 1)
        column.addLayout(buttons)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(scroll, 1)
        row.addWidget(side)

    def _group(self, title: str) -> QGridLayout:
        box = QGroupBox(title)
        grid = QGridLayout(box)
        grid.setContentsMargins(12, 8, 12, 10)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(3)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._column.addWidget(box)
        return grid

    def _place(self, grid: QGridLayout, row: int, label: str, field: QWidget, column: int = 0, whole: bool = False) -> None:
        text = QLabel(label, objectName="fieldLabel")
        text.setBuddy(field)
        field.setAccessibleName(label)
        for i, widget in enumerate((text, field)):
            grid.addWidget(widget, row + i, column, 1, 2 if whole else 1)

    def _text(self, hint: str = "") -> QLineEdit:
        field = QLineEdit(placeholderText=hint, maxLength=500)
        field.textChanged.connect(self.changed)
        return field

    def _number(self, hint: str = "") -> NumberField:
        field = NumberField(.01, 400, hint)
        field.textChanged.connect(self.changed)
        return field

    def _choice(self, options) -> Choice:
        field = Choice(options)
        field.currentIndexChanged.connect(self.changed)
        return field

    def _offer_wild_plants(self) -> None:
        self._wild = {p.label: p for p in wild_plants().plants}
        finder = QCompleter(QStringListModel(sorted(self._wild), self), self.lookup)
        finder.setFilterMode(Qt.MatchFlag.MatchContains)
        finder.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        finder.setMaxVisibleItems(12)
        finder.activated[str].connect(self._choose_wild)
        self.lookup.setCompleter(finder)

    def _choose_wild(self, label: str) -> None:
        """Fill in what is known about a wild plant. What the user typed below stays."""
        plant: WildPlant = self._wild[label]
        self.names.setText(plant.common)
        self.scientific.setText(plant.scientific)
        self.family.setText(plant.family)
        self.states.setText(", ".join(plant.states))
        self.states.setCursorPosition(0)        # show the first ones
        self.texts["web_page"].setText(plant.web_page)

    # Values

    def _fill(self, values: dict) -> None:
        def number(feet):
            return f"{round(feet / self.unit, 2):g}" if feet else ""
        self.names.setText("; ".join(values.get("common_names") or ()))
        self.scientific.setText(values.get("scientific_name") or "")
        self.family.setText(values.get("family") or "")
        self.states.setText(", ".join(values.get("native_states") or ()))
        self.states.setCursorPosition(0)
        for checks, name in ((self.sun, "sun"), (self.moisture, "soil_moisture"), (self.water, "water_depths"), (self.soil, "soil_type")):
            checks.show_values(values.get(name) or ())
        for field, name in ((self.low, "height_min_ft"), (self.high, "height_max_ft"), (self.narrow, "spread_min_ft"),
                            (self.wide, "spread_max_ft")):
            field.setText(number(values.get(name)))
        for field, name in ((self.start, "bloom_start"), (self.end, "bloom_end"), (self.color, "bloom_color_main")):
            field.show_value(values.get(name) or "")
        shape = values.get("bloom_form_base") or "", values.get("bloom_form_variant") or ""
        self.shape.show_value(shape if any(shape) or not self.adding else USUAL, "Not known" if not any(shape) else " ".join(shape))
        for name, field in self.texts.items():
            field.setText(values.get(name) or (web_page(values) if name == "web_page" else ""))
        self.wildlife.setPlainText("\n".join(values.get("wildlife_advantages") or ()))

    def _state_list(self) -> list[str]:
        return list(dict.fromkeys(self.states.text().upper().replace(",", " ").split()))

    def _values(self) -> dict:
        """What the fields say now. Empty ones are left out."""
        def pair(low: NumberField, high: NumberField):
            """One number is enough for both."""
            return [round(n * self.unit, 2) if n else None for n in (low.value or high.value, high.value or low.value)]
        names, scientific = _split(self.names.text()), " ".join(self.scientific.text().split())
        heights, spreads = pair(self.low, self.high), pair(self.narrow, self.wide)
        shape = self.shape.value
        if shape == USUAL:
            shape = wild_plants().shape(scientific, self.family.text().strip())
        wild = wild_plants().find(scientific) if self.whole else None
        values = {"scientific_name": scientific or (names[0] if names else ""), "common_names": names, "family": self.family.text().strip(),
                  "accepted_name": wild.scientific if wild else "",
                  "native_states": self._state_list(), "sun": self.sun.values, "soil_moisture": self.moisture.values,
                  "water_depths": self.water.values, "soil_type": self.soil.values, "height_min_ft": heights[0], "height_max_ft": heights[1],
                  "spread_min_ft": spreads[0], "spread_max_ft": spreads[1], "bloom_start": self.start.value or self.end.value,
                  "bloom_end": self.end.value or self.start.value, "bloom_color_main": self.color.value,
                  "bloom_form_base": shape[0], "bloom_form_variant": shape[1],
                  "wildlife_advantages": [line.strip() for line in self.wildlife.toPlainText().splitlines() if line.strip()],
                  **{name: field.text().strip() for name, field in self.texts.items()}}
        if self.whole and not values["water_depths"]:
            del values["water_depths"]      # not known, rather than known not to grow in water
        return tidy(values)

    def _changes(self) -> dict:
        """Only what differs from the database. An empty field means the database's value."""
        values = self._values()
        found = {k: v for k, v in values.items() if v != self.unchanged.get(k) and not (k == "water_depths" and not v and k not in self.unchanged)}
        for low, high in (("height_min_ft", "height_max_ft"), ("spread_min_ft", "spread_max_ft"), ("bloom_start", "bloom_end"),
                          ("bloom_form_base", "bloom_form_variant")):
            if low in found or high in found:       # two halves of one fact stay together
                found |= {low: values[low], high: values[high]}
        return found

    # What it will do

    def _check(self) -> None:
        values, lines = self._values(), []
        wrong = [f for f in (self.low, self.high, self.narrow, self.wide) if f.text().strip() and f.value is None]
        blank = not self.whole

        def say(kind: str, what: str, effect: str) -> None:
            mark, color = {"ok": ("✓", "#22601f"), "need": ("Needed:", "#a33a00"), "mild": ("–", "#555555")}[kind]
            lines.append((kind, f"<p style='margin:0 0 9px 0'><span style='color:{color};font-weight:600'>{mark} {what}</span>"
                                f"<br>{escape(effect)}</p>"))
        same = self.known.get(values.get("scientific_name", "").lower()) if self.adding else None
        if "scientific_name" not in values:
            say("need", "Name", "Enter a common name, a scientific name, or both.")
        elif same:
            say("need", "Another plant", f"{same.full_name} is already in your database. Use Modify Plant to change it.")
        else:
            say("ok", "Name", (values.get("common_names") or [values["scientific_name"]])[0])
        unknown = [s for s in self._state_list() if s not in STATES]
        if unknown:
            say("need", "Native states", f"Use two-letter state codes. Not known: {', '.join(unknown)[:80]}.")
        elif states := values.get("native_states"):
            say("ok", "Native range", f"Offered in every county of {len(states)} states." if len(states) > 1 else
                f"Offered in every county of {states[0]}.")
        else:
            say("mild", "Native range", "Offered in the counties the database gives." if blank and self.plant_id not in
                {p.plant_id for p in self.db.plants_without_range()} else "Not known to be native, so a design needs an introduce line.")
        for name, what, order in (("sun", "Sun", "beds with"), ("soil_moisture", "Soil moisture", "soil that is")):
            if found := values.get(name):
                say("ok", what, f"Offered for {order} {' or '.join(f.lower() for f in found)}.")
            else:
                say("mild" if blank and self.base.get(name) else "need", what,
                    "Uses the database's value." if blank and self.base.get(name) else "Choose at least one.")

        def length(low, high):
            a, b = (f"{round(values[n] / self.unit, 2):g}" for n in (low, high))
            return (a if a == b else f"{a} to {b}") + (" ft" if self.unit == 1 else " m")
        for first, second, low, high, what in ((self.low, self.high, "height_min_ft", "height_max_ft", "Height"),
                                               (self.narrow, self.wide, "spread_min_ft", "spread_max_ft", "Spread")):
            if first in wrong or second in wrong:
                say("need", what, "Enter a number above 0.")
            elif low in values:
                say("ok", what, f"Offered where plants of {length(low, high)} fit." if what == "Height" else f"Given room for {length(low, high)}.")
            elif first.value and second.value:
                say("need", what, "The second number must be the larger one.")
            elif blank and self.base.get(low):
                say("mild", what, "Uses the database's value.")
            elif what == "Height":
                say("need", what, "Enter at least one number.")
            else:
                spread = self.preferences.now.default_spread_ft
                say("mild", what, f"Uses the default spread, {round(spread / self.unit, 2):g} {'ft' if self.unit == 1 else 'm'}.")
        if values.get("bloom_form_base") == "none":
            say("ok", "Bloom", "Has no flowers.")
        elif "bloom_start" in values:
            time = " to ".join(dict.fromkeys((values["bloom_start"], values["bloom_end"])))
            say("ok", "Bloom", f"{time}, {values['bloom_color_main'].lower()}." if "bloom_color_main" in values else f"{time}, in a neutral color.")
        else:
            say("mild", "Bloom", "Uses the database's value." if blank and self.base.get("bloom_start") else
                "Never shown in flower until a bloom month is chosen.")
        if self.shape.value == USUAL and "scientific_name" in values and "bloom_form_base" not in values:
            say("mild", "Flower shape", "Not known for this family, so it is drawn as a circle. Choose a shape if you like.")
        if depths := values.get("water_depths"):
            say("ok", "Water", f"Also offered in water designs: {', '.join(d.lower() for d in depths)}.")
        page = self.texts["web_page"].text().strip()
        if page and "web_page" not in values:
            say("need", "Web page", "The address must begin with https:// or http://.")
        ready = all(kind != "need" for kind, _ in lines)
        lines.sort(key=lambda line: line[0] != "need")
        text = "".join(html for _, html in lines)
        if blank:
            words = words_for(self._changes())
            text = f"<p style='margin:0 0 12px 0'><b>Your changes:</b> {', '.join(words) if words else 'none'}</p>" + text
            self.reset.setEnabled(bool(words))
        self.effects.setText(text)
        self.save.setEnabled(ready)
        for field in (self.low, self.high, self.narrow, self.wide):
            set_look(field, "wrong", field in wrong)
        set_look(self.states, "wrong", bool(unknown))

    def _save(self) -> None:
        self._check()           # the last key may not have been looked at yet
        if not self.save.isEnabled():
            return
        mine, values = self.preferences.mine, self._values()
        if self.whole:
            plant_id = self.entry_id or new_plant_id(values["scientific_name"], values.get("common_names", [""])[0])
            while self.adding and (plant_id in self.db.plants or plant_id in mine.ids):
                plant_id += "-2"        # such as two unnamed plants with the same common name
            mine = mine.add(plant_id, values)
        else:
            plant_id = self.entry_id
            mine = mine.change(plant_id, self.base["scientific_name"], self._changes())
        if store(self, self.preferences, mine):
            self.saved_id = plant_id
            self.accept()


def store(parent: QWidget, preferences: Preferences, mine: MyPlants) -> bool:
    """Keep the user's plants. If that fails, say so and return False."""
    try:
        preferences.save_plants(mine)
    except OSError as error:
        QMessageBox.warning(parent, "My Plants", f"Your plants could not be saved in {preferences.plants_file}: {error.strerror}.\n\n"
                                                 "Nothing was changed.")
        return False
    return True


class MyPlantsWindow(QDialog):
    """Everything the user added or changed. edit opens the form for a plant, or an empty one without a plant.

    sheet opens the preview of a spreadsheet.
    """

    def __init__(self, preferences: Preferences, edit, folder: str, parent: QWidget | None = None, sheet=None,
                 metric: bool = False):
        super().__init__(parent)
        self.preferences, self.edit, self.folder, self.sheet, self.in_meters = preferences, edit, folder, sheet, metric
        self.setObjectName("page")
        self.setWindowTitle("My Plants")
        self.resize(700, 460)
        self.note = QLabel(objectName="subLabel")
        self.note.setWordWrap(True)
        self.list = QTreeWidget(objectName="shortcuts", rootIsDecorated=False)
        self.list.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.list.setHeaderLabels(["Plant", "What you did"])
        self.list.setColumnWidth(0, 300)
        self.list.itemSelectionChanged.connect(self._update)
        self.list.itemDoubleClicked.connect(lambda item: self._edit(item.data(0, Qt.ItemDataRole.UserRole)))

        def button(text, tip, run):
            made = QPushButton(text, autoDefault=False)
            made.setToolTip(tip)
            made.clicked.connect(lambda: run())
            return made
        self.add = button("Add Plant...", "Add a plant that is not in the database.", lambda: self._edit(None))
        self.modify = button("Edit...", "Change what you entered for the selected plant.", lambda: self._edit(self.selected[0]))
        self.remove = button("Remove...", "Remove the plants you added, and take back your changes to the others.", self.remove_selected)
        self.bring = button("Import...", "Bring in plants from a file made by Export, or from a spreadsheet.", self.import_plants)
        self.export = button("Export...", "Save a copy of all your plants and changes, to keep safe or to share.", self.export_plants)
        self.many = QPushButton("Spreadsheet", autoDefault=False)
        self.many.setToolTip("Add many plants at once. Save the blank spreadsheet, fill it in, and import it.")
        menu = QMenu(self.many)
        menu.addAction("Save Blank Spreadsheet...", self.save_template)
        menu.addAction("Import Spreadsheet...", self.import_sheet)
        self.many.setMenu(menu)
        close = button("Close", "", self.accept)
        rows = QHBoxLayout()
        for widget in (self.add, self.many, self.modify, self.remove, None, self.bring, self.export, close):
            rows.addStretch() if widget is None else rows.addWidget(widget)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(10)
        column.addWidget(self.note)
        column.addWidget(self.list, 1)
        column.addLayout(rows)
        self.refresh()

    def refresh(self) -> None:
        mine = self.preferences.mine
        plants = {p: plant for planner in self.preferences.databases.planners for p, plant in planner.db.plants.items()}
        same = {k: v for planner in self.preferences.databases.planners for k, v in planner.db.same.items()}
        self.list.clear()
        rows = []
        for plant_id in mine.ids:
            values = mine.values(plant_id)
            plant = plants.get(plant_id) or plants.get(same.get(plant_id))
            name = plant.full_name if plant else (values.get("common_names") or
                                                  [(mine.added.get(plant_id) or mine.changed[plant_id])["scientific_name"]])[0]
            what = "Added" if plant_id in mine.added else f"Changed {', '.join(words_for(values))}"
            rows.append((name, what, plant_id))
        for name, what, plant_id in sorted(rows, key=lambda r: r[0].lower()):
            item = QTreeWidgetItem([name, what])
            item.setToolTip(1, what)
            item.setData(0, Qt.ItemDataRole.UserRole, plant_id)
            self.list.addTopLevelItem(item)
        self.note.setText("Plants you added or changed. All your projects use them, whichever database is chosen." if rows else
                          "You have not added or changed any plants yet. What you add is used by all your projects.")
        self._update()

    @property
    def selected(self) -> list[str]:
        return [item.data(0, Qt.ItemDataRole.UserRole) for item in self.list.selectedItems()]

    def _update(self) -> None:
        self.modify.setEnabled(len(self.selected) == 1)
        self.remove.setEnabled(bool(self.selected))
        self.export.setEnabled(bool(self.preferences.mine))

    def _edit(self, plant_id: str | None) -> None:
        self.edit(plant_id)
        self.refresh()

    def ask(self, title: str, text: str, *answers: str) -> str:
        """The answer that was clicked. Empty for Cancel."""
        box = QMessageBox(QMessageBox.Icon.Question, title, text, QMessageBox.StandardButton.Cancel, self)
        buttons = [box.addButton(a, QMessageBox.ButtonRole.AcceptRole) for a in answers]
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        return next((b.text() for b in buttons if b is box.clickedButton()), "")

    def remove_selected(self) -> None:
        mine, chosen = self.preferences.mine, self.selected
        added = sum(p in mine.added for p in chosen)
        parts = []
        if added:
            parts.append(f"{'The plant' if added == 1 else f'The {added} plants'} you added will be removed. "
                         "Designs that use one will no longer have it.")
        if changed := len(chosen) - added:
            parts.append(f"{'One plant' if changed == 1 else f'{changed} plants'} you changed will have the database's values again.")
        if self.ask("Remove from My Plants", "\n\n".join([*parts, "This cannot be undone."]), "Remove"):
            store(self, self.preferences, mine.without(chosen))
            self.refresh()

    def export_plants(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Export My Plants", str(Path(self.folder) / "My Plants.json"), "ReGenesis plants (*.json)")
        if chosen:
            path = Path(chosen)
            if path.suffix.lower() != ".json":
                path = path.with_name(f"{path.name}.json")
                if path.exists() and not self.ask("Export My Plants", f"'{path.name}' already exists. Replace it?", "Replace"):
                    return
            try:
                write_file(path, self.preferences.mine)
            except OSError as error:
                QMessageBox.warning(self, "Export My Plants", f"'{path.name}' could not be saved: {error.strerror}.")

    def save_template(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, "Save Blank Spreadsheet", str(Path(self.folder) / "Plants to add.csv"), "Spreadsheet (*.csv)")
        if not chosen:
            return
        path = Path(chosen)
        if path.suffix.lower() != ".csv":
            path = path.with_name(f"{path.name}.csv")
            if path.exists() and not self.ask("Save Blank Spreadsheet", f"'{path.name}' already exists. Replace it?", "Replace"):
                return
        try:
            path.write_bytes(template(self.in_meters))
        except OSError as error:
            QMessageBox.warning(self, "Save Blank Spreadsheet", f"'{path.name}' could not be saved: {error.strerror}.")
            return
        QMessageBox.information(self, "Save Blank Spreadsheet", f"'{path.name}' is saved in {path.parent}.\n\nOpen it in Excel, Numbers or "
                                "Google Sheets, enter one plant in each row, and save or export it as CSV. Then choose Import Spreadsheet.")

    def import_sheet(self, chosen: str = "") -> None:
        chosen = chosen or QFileDialog.getOpenFileName(self, "Import Spreadsheet", self.folder, "Spreadsheet (*.csv *.txt *.tsv)")[0]
        if chosen:
            self.sheet(Path(chosen), self)
            self.refresh()

    def import_plants(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, "Import Plants", self.folder, "Plants (*.json *.csv)")
        if not chosen:
            return
        if Path(chosen).suffix.lower() != ".json":
            self.import_sheet(chosen)
            return
        try:
            new = read_file(Path(chosen))
        except MyPlantsError as error:
            QMessageBox.warning(self, "Import Plants", str(error))
            return
        mine = self.preferences.mine
        both = [p for p in new.ids & mine.ids if new.values(p) != mine.values(p)]
        fresh = len(new.ids - mine.ids)
        if not fresh and not both:
            QMessageBox.information(self, "Import Plants", f"'{Path(chosen).name}' has nothing that you do not have already.")
            return
        answers = ["Import"]
        text = f"'{Path(chosen).name}' has {fresh} plant{'s' * (fresh != 1)} that you do not have."
        if both:
            text += f"\n\nIt also has different values for {len(both)} of your plants. Which should be used for those?"
            answers = ["Keep Mine", "Use the File's"]
        if answer := self.ask("Import Plants", text, *answers):
            joined = mine.joined(new) if answer == "Use the File's" else mine.joined(new.without(mine.ids))
            store(self, self.preferences, joined)
            self.refresh()
