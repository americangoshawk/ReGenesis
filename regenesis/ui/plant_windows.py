"""The Choose Name and Plant Info windows."""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QButtonGroup, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QScrollArea, QVBoxLayout, QWidget)

from regenesis.core.filters import WATER_DEPTHS
from regenesis.core.plants import Plant
from regenesis.ui.blooms import SHAPES, bloom_picture
from regenesis.ui.preferences import Preferences
from regenesis.ui.properties import height_label

# The fields behind each line of Plant Info that the user can change
FIELDS_OF = {"Blooms": ("bloom_start", "bloom_end", "bloom_color_main", "bloom_form_base", "bloom_form_variant"),
             "Height": ("height_min_ft", "height_max_ft"), "Spread": ("spread_min_ft", "spread_max_ft"), "Sun": ("sun",),
             "Soil moisture": ("soil_moisture",), "Water depth": ("water_depths",), "Soil type": ("soil_type",),
             "Life cycle": ("life_cycle",), "Hardiness zones": ("usda_zones",), "Wildlife and garden": ("wildlife_advantages",),
             "Seeds per ounce": ("seeds_per_oz",), "Germination code": ("germination_code",), "Source": ("source",)}
FIRST_NAMES = 4         # scientific names shown before "Show older names"


class ChooseName(QDialog):
    def __init__(self, plant: Plant, preferences: Preferences, parent: QWidget | None = None):
        super().__init__(parent)
        self.plant, self.preferences = plant, preferences
        self.setObjectName("page")
        self.setWindowTitle(f"Choose Name: {plant.title}")
        self.setMinimumWidth(380)
        self.usual_common = plant.common_names[0] if plant.common_names else ""
        self.usual_scientific = plant.accepted_name if preferences.now.official_names else plant.scientific_name
        self.common, self.scientific = QButtonGroup(self), QButtonGroup(self)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(6)

        def option(group, name, note=""):
            button = QRadioButton(f"{name}  ({note})" if note else name)
            button.setProperty("name", name)
            group.addButton(button)
            column.addWidget(button)
            return button
        now = plant.shown_common or self.usual_common
        column.addWidget(QLabel("Common name", objectName="fieldLabel"))
        for name in plant.common_names:
            option(self.common, name).setChecked(name == now)
        self.mine = QRadioButton()
        self.mine.setAccessibleName("Use my own name")
        self.common.addButton(self.mine)
        self.own = QLineEdit(placeholderText="My own name", maxLength=80)
        self.own.textEdited.connect(lambda: self.mine.setChecked(True))
        self.mine.clicked.connect(lambda: self.own.setFocus())
        if now not in plant.common_names:
            self.mine.setChecked(True)
            self.own.setText(now)
        row = QHBoxLayout()
        row.addWidget(self.mine)
        row.addWidget(self.own, 1)
        column.addLayout(row)
        column.addSpacing(8)

        column.addWidget(QLabel("Scientific name", objectName="fieldLabel"))
        same = plant.scientific_name == plant.accepted_name
        notes = {plant.accepted_name: "official", plant.scientific_name: "familiar and official" if same else "familiar"}
        names = list(dict.fromkeys((plant.scientific_name, plant.accepted_name, *plant.synonyms)))
        self.older = []
        for i, name in enumerate(names):
            button = option(self.scientific, name, notes.get(name, ""))
            font = button.font()
            font.setItalic(True)
            button.setFont(font)
            button.setChecked(name == plant.scientific)
            if i >= FIRST_NAMES and name != plant.scientific:
                button.hide()
                self.older.append(button)
        self.more = QPushButton(f"Show {len(self.older)} older name{'s' * (len(self.older) != 1)}")
        self.more.setVisible(bool(self.older))
        self.more.setAutoDefault(False)
        self.more.clicked.connect(self._show_older)
        column.addWidget(self.more, 0, Qt.AlignmentFlag.AlignLeft)
        column.addSpacing(8)
        kinds = QDialogButtonBox.StandardButton
        self.buttons = QDialogButtonBox(kinds.Save | kinds.Cancel)
        self.general = self.buttons.addButton("Use General Names", QDialogButtonBox.ButtonRole.ResetRole)
        self.general.setToolTip("Forget the names chosen for this plant, and name it as set in Preferences.")
        self.general.setEnabled(plant.plant_id in preferences.names)
        self.general.clicked.connect(lambda: (preferences.choose_name(plant.plant_id), self.accept()))
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        column.addWidget(self.buttons)

    def _show_older(self) -> None:
        for button in self.older:
            button.show()
        self.more.hide()
        self.adjustSize()

    def _save(self) -> None:
        """Only names that differ from the usual ones are kept."""
        picked = self.common.checkedButton()
        common = self.own.text().strip() if picked in (self.mine, None) else picked.property("name")
        scientific = self.scientific.checkedButton().property("name")
        self.preferences.choose_name(self.plant.plant_id, common if common != self.usual_common else "",
                                     scientific if scientific != self.usual_scientific else "")
        self.accept()


class PlantInfo(QDialog):
    """Everything the database says about a plant. facts are extra lines about it in this project."""

    def __init__(self, plant: Plant, color: str, facts: list[tuple[str, str]], choose_name, parent: QWidget | None = None, *,
                 modify=None, original: Plant | None = None, reset=None):
        """original is the plant without the user's changes. modify opens Modify Plant, and reset takes back the changes
        to the fields it is given."""
        super().__init__(parent)
        self.setWindowTitle(plant.title)
        self.setObjectName("page")
        self.resize(460, 560)
        top = QHBoxLayout()
        top.setSpacing(12)
        if plant.bloom_form in SHAPES:
            picture = QLabel()
            picture.setPixmap(bloom_picture(*plant.bloom_form, color, 64, self.devicePixelRatioF()))
            top.addWidget(picture)
        names = QVBoxLayout()
        names.setSpacing(2)
        for text, name in ((plant.common_name, "plantTitle"), (plant.scientific, "plantScientific"), (plant.family, "subLabel")):
            label = QLabel(text, objectName=name)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            names.addWidget(label)
        top.addLayout(names, 1)

        self.lines = [(label, text) for label, text in (*facts, *_facts(plant)) if text]
        before = dict(_facts(original)) if original else {}
        self.resets: dict[str, QPushButton] = {}
        details = QWidget(objectName="page")
        grid = QGridLayout(details)
        grid.setContentsMargins(0, 4, 8, 4)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(1, 1)
        for row, (label, text) in enumerate(self.lines):
            grid.addWidget(QLabel(label, objectName="infoLabel"), row, 0, Qt.AlignmentFlag.AlignTop)
            value = QLabel(text, objectName="infoValue")
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(value, row, 1)
            if original and label in before and before[label] != text and label in FIELDS_OF:
                changed = QHBoxLayout()
                note = QLabel(f"Mine. Database: {before[label] or 'not known'}", objectName="mineLabel")
                note.setTextFormat(Qt.TextFormat.PlainText)
                note.setWordWrap(True)
                self.resets[label] = button = QPushButton("Reset", autoDefault=False)
                button.setToolTip(f"Use the database's value for {label.lower()} again.")
                button.clicked.connect(lambda _=False, names=FIELDS_OF[label]: (self.accept(), reset(names)))
                changed.addWidget(note, 1)
                changed.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
                both = QVBoxLayout()
                both.setSpacing(1)
                grid.removeWidget(value)
                both.addWidget(value)
                both.addLayout(changed)
                grid.addLayout(both, row, 1)
        grid.setRowStretch(len(self.lines), 1)
        scroll = QScrollArea(widgetResizable=True, objectName="scrolling")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(details)

        self.name, self.web, close = QPushButton("Choose Name..."), QPushButton("More on the Web"), QPushButton("Close")
        self.name.clicked.connect(lambda: (self.accept(), choose_name()))
        address = QUrl(plant.web_page)
        self.modify = QPushButton("Modify Plant...")
        self.modify.setVisible(modify is not None)
        self.modify.clicked.connect(lambda: (self.accept(), modify()))
        self.web.setVisible(address.scheme() in ("http", "https"))
        self.web.setToolTip(f"Open {plant.web_page} in your web browser.")
        self.web.clicked.connect(lambda: QDesktopServices.openUrl(address))
        close.clicked.connect(self.accept)
        close.setDefault(True)
        bottom = QHBoxLayout()
        for button in (self.modify, self.name, self.web, close):
            button.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)     # line up on a Mac
        for widget in (self.modify, self.name, self.web, None, close):
            bottom.addStretch() if widget is None else bottom.addWidget(widget)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(10)
        column.addLayout(top)
        column.addWidget(scroll, 1)
        column.addLayout(bottom)


def _facts(plant: Plant) -> list[tuple[str, str]]:
    def span(low, high, show):
        if low is None or high is None:
            return ""
        return show(low) if low == high else f"{show(low)} to {show(high)}"
    bloom = plant.bloom_time
    if plant.bloom_form[0] == "none":
        bloom = "Has no flowers"
    elif bloom and plant.bloom_color:
        bloom += f", {plant.bloom_color.lower()}"
    others = [n for n in plant.all_names if n not in (plant.common_name, plant.scientific, plant.accepted_name)]
    return [("Blooms", bloom),
            ("Height", span(plant.height_min_ft, plant.height_max_ft, height_label)),
            ("Spread", span(plant.spread_min_ft, plant.spread_max_ft, height_label) or "Not known"),
            ("Sun", _in_order(plant.sun, ("full sun", "part shade", "shade"))),
            ("Soil moisture", _in_order(plant.soil_moisture, ("Wet", "Medium-Wet", "Medium", "Medium-Dry", "Dry"))),
            ("Water depth", _in_order(plant.water_depths, WATER_DEPTHS)),
            ("Soil type", ", ".join(sorted(plant.soil_type))),
            ("Life cycle", plant.life_cycle.capitalize()),
            ("Hardiness zones", plant.zones.replace("-", "–")),
            ("Wildlife and garden", "\n".join(plant.wildlife)),
            ("Seeds per ounce", plant.seeds_per_oz),
            ("Germination code", plant.germination),
            ("Source", plant.source),
            ("Official name", plant.accepted_name),
            ("Other names", ", ".join(others)),
            ("Older scientific names", ", ".join(plant.synonyms))]


def _in_order(found: frozenset[str], order: tuple[str, ...]) -> str:
    return ", ".join(x for x in order if x in found)
