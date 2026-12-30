"""The Plant Selector: the plants that suit a design, and which of them are on."""

import math

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMenu, QPushButton, QStackedWidget, QStyle, QStyledItemDelegate, QTreeView, QVBoxLayout, QWidget)

from regenesis.core.plant_list import PlantRow, bloom_range, combined_rows, design_rows, sort_rows
from regenesis.core.plants import MONTHS, plant_from
from regenesis.core.project import Design, Project
from regenesis.ui.plans import Plans
from regenesis.ui.plant_form import store
from regenesis.ui.plant_windows import ChooseName, PlantInfo
from regenesis.ui.style import ACCENT, NO_BLOOM_MONTH, plant_color, scaled

NAME, BLOOM, QUANTITY = range(3)
SORTS = {NAME: "name", BLOOM: "bloom", QUANTITY: "quantity"}
LOST = "Chosen, but no longer a match"      # the heading above those rows
ROW = Qt.ItemDataRole.UserRole


class PlantModel(QAbstractTableModel):
    """Rows are PlantRows, or a heading (a string)."""

    def __init__(self):
        super().__init__()
        self.rows: list[PlantRow | str] = []
        self.months = range(0)
        self.found = ""             # text being searched for
        self.project: Project | None = None
        self.sorted, self.arrow = NAME, " ▲"

    @staticmethod
    def _key(row: PlantRow | str) -> str:
        return row if isinstance(row, str) else row.plant.plant_id

    def show(self, rows: list[PlantRow | str], months: range, found: str, project: Project | None) -> None:
        """Replace the rows. The selection stays on the same plants."""
        old, new = [self._key(r) for r in self.rows], [self._key(r) for r in rows]
        self.months, self.found, self.project = months, found, project
        if old == new:
            self.rows = rows
            if rows:
                self.dataChanged.emit(self.index(0, 0), self.index(len(rows) - 1, 2))
            return
        self.layoutAboutToBeChanged.emit()
        place = {key: i for i, key in enumerate(new)}
        before = self.persistentIndexList()
        after = [self.createIndex(place[old[i.row()]], i.column()) if old[i.row()] in place else QModelIndex() for i in before]
        self.rows = rows
        self.changePersistentIndexList(before, after)
        self.layoutChanged.emit()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 3

    def flags(self, index) -> Qt.ItemFlag:
        flags = Qt.ItemFlag
        return flags.NoItemFlags if isinstance(self.rows[index.row()], str) else flags.ItemIsEnabled | flags.ItemIsSelectable

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            return ("Plant Name", "Bloom", "Qty")[section] + (self.arrow if section == self.sorted else "")
        if role == Qt.ItemDataRole.TextAlignmentRole:
            sides = Qt.AlignmentFlag
            return (sides.AlignLeft, sides.AlignHCenter, sides.AlignRight)[section] | sides.AlignVCenter
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        row = self.rows[index.row()]
        if role == ROW:
            return row
        if isinstance(row, str):
            return row if role == Qt.ItemDataRole.DisplayRole and index.column() == NAME else None
        if role == Qt.ItemDataRole.DisplayRole:
            if index.column() == NAME:
                return " ".join(name for name, _ in row.plant.name_lines)
            if index.column() == QUANTITY:
                return "–" if not row.on else "..." if row.quantity is None else str(row.quantity)
        if role == Qt.ItemDataRole.ToolTipRole:
            if index.column() == QUANTITY and row.short:
                return f"There was room for {row.quantity} of the {row.target} planned."
            if index.column() == BLOOM:
                months = row.plant.bloom_months
                when = f"{MONTHS[months[0] - 1]} to {MONTHS[months[-1] - 1]}" if months else "Bloom time not known"
                changed = "\nYou chose this color." if row.plant.plant_id in self.project.colors else ""
                return (f"{when}, {row.plant.bloom_color.lower()}" if row.plant.bloom_color else when) + changed
            return f"{row.plant.scientific}\n{row.plant.common_name}" + (f"\n{row.reason}" if row.reason else "")
        return None


class PlantDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:
        return QSize(40, scaled(24 if isinstance(index.data(ROW), str) else 36))

    def paint(self, painter: QPainter, option, index) -> None:
        row, model = index.data(ROW), index.model()
        painter.save()
        box = QRectF(option.rect)
        if isinstance(row, str):
            painter.setFont(_font(option.font, 11, bold=True))
            painter.setPen(QColor("#555555"))
            painter.drawText(box.adjusted(10, 0, 200, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, row)
            painter.restore()
            return
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            painter.fillRect(box, QColor(ACCENT))
        elif model.found and row.matches(model.found):
            painter.fillRect(box, QColor("#d9ecff"))
        painter.fillRect(QRectF(box.left(), box.bottom() - 1, box.width(), 1), QColor("#e6e6e6"))

        def color(on, off):
            return QColor("white" if selected else on if row.on else off)
        if index.column() == NAME:
            inside = box.adjusted(10, 3, -4, -4)
            lines, sides = list(row.plant.name_lines), Qt.AlignmentFlag
            if row.reason:
                lines[-1] = f"{lines[-1][0]} · {row.reason}", lines[-1][1]
            places = (sides.AlignVCenter,) if len(lines) == 1 else (sides.AlignTop, sides.AlignBottom)
            looks = (12, color("#222222", "#999999")), (11, color("#6a6a6a", "#a0a0a0"))
            for (text, italic), (size, shade), side in zip(lines, looks, places):
                painter.setFont(_font(option.font, size, italic=italic))
                painter.setPen(shade)
                painter.drawText(inside, side | Qt.AlignmentFlag.AlignLeft,
                                 painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(inside.width())))
        elif index.column() == BLOOM and not row.reason:
            shade = QColor(plant_color(model.project, row.plant))
            if not row.on:
                shade.setHslF(max(shade.hslHueF(), 0), shade.hslSaturationF() * .4, shade.lightnessF())
                painter.setOpacity(.45)
            for month, square in month_boxes(model.months, box):
                blooms = month in row.plant.bloom_months
                painter.fillRect(square, shade if blooms else QColor(NO_BLOOM_MONTH))
                if blooms:          # an outline, so that white shows
                    painter.setPen(QPen(shade.darker(135), 1))
                    painter.drawRect(square.adjusted(.5, .5, -.5, -.5))
        elif index.column() == QUANTITY and not row.reason:
            painter.setFont(_font(option.font, 12, bold=row.on))
            painter.setPen(color("#a86a00" if row.short else "#333333", "#a0a0a0"))
            painter.drawText(box.adjusted(0, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                             index.data())
        painter.restore()


def month_boxes(months: range, box: QRectF) -> list[tuple[int, QRectF]]:
    """A small box for each month, centered."""
    if not months:
        return []
    step = min(14.0, math.floor((box.width() - 6) / len(months)))
    left = box.center().x() - step * len(months) / 2 + 1
    return [(m, QRectF(left + i * step, box.center().y() - 5, step - 2, 9)) for i, m in enumerate(months)]


def _font(base: QFont, size: int, bold: bool = False, italic: bool = False) -> QFont:
    font = QFont(base)
    font.setPixelSize(scaled(size))
    font.setItalic(italic)
    font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    return font


class PlantView(QTreeView):
    def __init__(self, panel: "SelectorPanel"):
        super().__init__(objectName="plants")
        self.panel = panel
        self.setRootIsDecorated(False)
        self.setItemsExpandable(False)
        self.setIndentation(0)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setItemDelegate(PlantDelegate(self))
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space and not event.modifiers():
            self.panel.toggle_plants(self.selected_ids())
        elif event.key() == Qt.Key.Key_T and not event.modifiers():
            self.panel.auto.click()
        elif event.text() and event.text().isprintable() and not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            event.ignore()      # letters must not jump around in the list
        else:
            super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        index = self.indexAt(event.position().toPoint())
        if self.panel.auto.isChecked():
            self.mousePressEvent(event)         # two quick clicks turn a plant on and off
        elif not index.isValid() or not index.flags() & Qt.ItemFlag.ItemIsEnabled:
            return
        elif self.panel.workspace.preferences.now.double_click:
            self.panel.toggle_plants([index.data(ROW).plant.plant_id])
        else:
            self.panel.show_menu(index)

    def contextMenuEvent(self, event) -> None:
        index = self.indexAt(event.pos())
        if index.isValid() and index.flags() & Qt.ItemFlag.ItemIsEnabled:
            if not self.selectionModel().isSelected(index):
                self.setCurrentIndex(index)
            self.panel.show_menu(index)

    def selected_ids(self) -> list[str]:
        rows = self.selectionModel().selectedRows() if self.selectionModel() else []
        return [i.data(ROW).plant.plant_id for i in sorted(rows, key=lambda i: i.row())]


class MonthStrip(QWidget):
    """The first letter of each month, below its column of boxes."""

    def __init__(self, view: PlantView, model: PlantModel):
        super().__init__(objectName="months")
        self.view, self.model = view, model
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        view.header().sectionResized.connect(self.update)

    def paintEvent(self, event) -> None:
        header = self.view.header()
        if header.isSectionHidden(BLOOM):
            return
        painter = QPainter(self)
        painter.setFont(_font(self.font(), 9, bold=True))
        painter.setPen(QColor("#767676"))
        column = QRectF(header.sectionViewportPosition(BLOOM), 0, header.sectionSize(BLOOM), self.height())
        for month, box in month_boxes(self.model.months, column):
            painter.drawText(QRectF(box.center().x() - 10, 0, 20, self.height()), Qt.AlignmentFlag.AlignCenter,
                             MONTHS[month - 1][0])


class SelectorPanel(QWidget):
    focus_changed = Signal()            # another plant is selected, or none
    add_wanted = Signal(str)            # the user wants to add the plant they looked for
    modify_wanted = Signal(str)

    def __init__(self, plans: Plans):
        super().__init__()
        self.plans, self.workspace = plans, plans.workspace
        self._states: dict[str, tuple[bool, ...]] = {}      # the toggle buttons of each design
        self._design_id: str | None = None
        self._sort, self._descending = NAME, False
        self.model = PlantModel()
        self.list = PlantView(self)
        self.list.setModel(self.model)
        self.months = MonthStrip(self.list, self.model)
        self.hint = QLabel(objectName="hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        self.hint.setMargin(16)

        def button(text, tip, run, checkable=False, on=False):
            made = QPushButton(text, checkable=checkable)
            made.setChecked(on)
            made.setToolTip(tip)
            made.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            made.clicked.connect(lambda: run())
            return made
        self.auto = button("Auto-Enable", "Toggle Selection Mode (T)\nOn: a click turns a plant on or off.\n"
                           "Off: a click selects it, and the space bar turns selected plants on or off.",
                           self._set_mode, True)
        self.show_on = button("Show Enabled", "Show Enabled Plants", self.refresh, True, True)
        self.show_off = button("Show Disabled", "Show Disabled Plants", self.refresh, True, True)
        self.all_on = button("Enable All", "Enable All", lambda: self._turn_all(True))
        self.all_off = button("Disable All", "Disable All", lambda: self._turn_all(False))
        self.mode = QLabel(objectName="mode")
        self.mode.setTextFormat(Qt.TextFormat.PlainText)
        self.find = QLineEdit(placeholderText="Find plant...", clearButtonEnabled=True)
        self.find.textChanged.connect(self._find)
        self.find.returnPressed.connect(self.find_next)
        self.next = button("Next", "Find Next (F3)", self.find_next)
        self.only = button("Matches", "Show Only Matches", self.refresh, True)
        self.bloom, self.quantity = QCheckBox("Bloom"), QCheckBox("Qty")
        for box, column in ((self.bloom, BLOOM), (self.quantity, QUANTITY)):
            box.setChecked(True)
            box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            box.toggled.connect(lambda on, c=column: (self.list.setColumnHidden(c, not on), self.months.update()))

        bar = QFrame(objectName="toolbar")
        lines = QVBoxLayout(bar)
        lines.setContentsMargins(8, 4, 8, 4)
        lines.setSpacing(4)
        for widgets in ((self.auto, self.show_on, self.show_off, None), (self.all_on, self.all_off, None, self.mode),
                        (self.find, self.next, self.only, self.bloom, self.quantity)):
            line = QHBoxLayout()
            line.setSpacing(4)
            for widget in widgets:
                line.addStretch() if widget is None else line.addWidget(widget, 1 if widget is self.find else 0)
            lines.addLayout(line)

        header = self.list.header()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(40)
        header.setSectionResizeMode(NAME, QHeaderView.ResizeMode.Stretch)
        header.resizeSection(BLOOM, 104)
        header.resizeSection(QUANTITY, 52)
        header.setSectionsMovable(False)
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self._sort_by)
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.list, 1)
        column.addWidget(self.months)
        self.stack = QStackedWidget()
        self.stack.addWidget(page)
        self.stack.addWidget(self.hint)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(bar)
        column.addWidget(self.stack, 1)

        self.list.selectionModel().selectionChanged.connect(lambda *_: self.focus_changed.emit())
        self.model.modelReset.connect(self.focus_changed)
        self.no_match, self.no_match_text, self.add = QFrame(objectName="noMatch"), QLabel(), QPushButton("Add Plant...")
        self.no_match_text.setWordWrap(True)
        self.no_match_text.setTextFormat(Qt.TextFormat.PlainText)
        self.add.setToolTip("Add a plant of this name to your own plants.")
        self.add.clicked.connect(lambda: self.add_wanted.emit(self.find.text().strip()))
        row = QHBoxLayout(self.no_match)
        row.setContentsMargins(10, 4, 8, 4)
        row.addWidget(self.no_match_text, 1)
        row.addWidget(self.add)
        column.insertWidget(1, self.no_match)
        self.list.clicked.connect(lambda index: self.auto.isChecked() and self.toggle_plants([index.data(ROW).plant.plant_id]))
        for keys, run in (("F3", self.find_next), ("Esc", self.find.clear)):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)      # only while working in this panel
            shortcut.activated.connect(run)
        self.workspace.selection_changed.connect(self.refresh)
        self.workspace.projects_changed.connect(self.refresh)
        self.workspace.project_changed.connect(self.refresh)
        plans.changed.connect(self.refresh)
        self.refresh()

    # What is shown

    @property
    def design(self) -> Design | None:
        """The selected design, if it can have plants."""
        node = self.workspace.node
        return node if isinstance(node, Design) and node.holds_plants else None

    def _why_empty(self) -> str:
        """What to say when there is no list. Empty if there is one."""
        node = self.workspace.node
        if node is None:
            return "Select a node in the Project Tree."
        project = self.workspace.document.project
        if self.plans.planner is None:
            return "No plant database was found. Choose one in the project's properties."
        if isinstance(node, Design) and not self.design:
            return "This design type has no plants."
        if not isinstance(node, Design) and not any(
                isinstance(n, Design) and node.id in (a.id for a in above) for n, above in project.walk()):
            return "No designs found in this node type."
        if project.home_county not in self.plans.planner.db.counties:
            return "Enter the project's latitude and longitude to see its native plants."
        return ""

    def refresh(self, *_) -> None:
        node, design = self.workspace.node, self.design
        design_id = design.id if design else None
        toggles = self.auto, self.show_on, self.show_off, self.only
        if design_id != self._design_id:            # each design keeps its own buttons
            if self._design_id:
                self._states[self._design_id] = tuple(b.isChecked() for b in toggles)
            self._design_id = design_id
            for toggle, on in zip(toggles, self._states.get(design_id, (False, True, True, False))):
                toggle.setChecked(on)
            self._set_mode()
            self.list.clearSelection()
        for button in (self.auto, self.show_on, self.show_off, self.all_on, self.all_off):
            button.setEnabled(design is not None)
        if node and self.workspace.document.read_only:
            for button in (self.auto, self.all_on, self.all_off):
                button.setEnabled(False)
        self.mode.setText(f"Node: {type(node).__name__}\n" + self.mode.fontMetrics().elidedText(
            node.name, Qt.TextElideMode.ElideRight, 130) if node else "No selection")
        finding = self.find.text().strip()
        self.next.setEnabled(bool(finding))
        self.only.setEnabled(bool(finding))
        if not finding:
            self.only.setChecked(False)

        why = self._why_empty()
        self.hint.setText(why)
        self.stack.setCurrentIndex(1 if why else 0)
        rows: list[PlantRow] = []
        if not why:
            planner, project = self.plans.planner, self.workspace.document.project
            rows = (design_rows(planner, project, design, self.plans.get(design)) if design else
                    combined_rows(planner, project, node.id, self.plans.get))
        months = bloom_range(rows)
        if design:
            rows = [r for r in rows if (self.show_on if r.on or r.reason else self.show_off).isChecked()]
        if self.only.isChecked():
            rows = [r for r in rows if r.matches(finding)]
        rows = sort_rows(rows, SORTS[self._sort], self._descending)
        lost = next((i for i, r in enumerate(rows) if r.reason), None)
        self.model.show(rows if lost is None else [*rows[:lost], LOST, *rows[lost:]], months, finding,
                        self.workspace.document.project if node else None)
        self.months.setFixedHeight(scaled(17))
        self.months.update()
        self._tell_no_match(finding if not why else "")

    def _tell_no_match(self, finding: str) -> None:
        """If nothing in the list has the name, say whether the database has the plant at all."""
        missing = bool(finding) and not any(r.matches(finding) for r in self.model.rows if not isinstance(r, str))
        self.no_match.setVisible(missing)
        if missing:
            known = [PlantRow(p, False).matches(finding) and p for p in self.plans.planner.db.plants.values()]
            known = sorted(p.full_name for p in known if p)
            self.no_match_text.setText(
                "No plant in your database has that name." if not known else
                f"{known[0]} is in your database, but not in this list." if len(known) == 1 else
                f"{len(known)} plants with that name are in your database, but not in this list.")
            self.add.setVisible(not known)

    def modify_plant(self, plant_id: str) -> None:
        self.modify_wanted.emit(plant_id)

    def set_text_size(self) -> None:
        self.list.doItemsLayout()

    def _sort_by(self, column: int) -> None:
        self._descending = column == self._sort and not self._descending
        self._sort = column
        self.model.sorted, self.model.arrow = column, " ▼" if self._descending else " ▲"
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, 2)
        self.refresh()

    # Turning plants on and off

    def _set_mode(self) -> None:
        modes = QAbstractItemView.SelectionMode
        self.list.setSelectionMode(modes.SingleSelection if self.auto.isChecked() else modes.ExtendedSelection)

    def _row(self, plant_id: str) -> PlantRow | None:
        return next((r for r in self.model.rows if not isinstance(r, str) and r.plant.plant_id == plant_id), None)

    def toggle_plants(self, plant_ids: list[str]) -> None:
        """Turn plants on, or off if all of them are on already. A lost plant can only be turned off."""
        rows = [self._row(p) for p in plant_ids]
        if self.design and rows and not self.workspace.document.read_only:
            off = [r for r in rows if not r.on and not r.reason]
            self._turn([r.plant.plant_id for r in off or rows], bool(off))

    def _turn(self, plant_ids, on: bool) -> None:
        document, design = self.workspace.document, self.design
        enabled = self.plans.planner.selection(document.project, design).macro.enabled
        document.turn_plants(design.id, plant_ids if on else self._all_ids(plant_ids), on, enabled)

    def _turn_all(self, on: bool) -> None:
        selection = self.plans.planner.selection(self.workspace.document.project, self.design) if self.plans.planner else None
        if selection:
            plants = selection.macro.resolved if on else selection.chosen | selection.no_longer_match.keys()
            if plants:
                self._turn(plants, on)

    def show_menu(self, index) -> None:
        menu = self.menu()
        menu.popup(self.list.viewport().mapToGlobal(self.list.visualRect(index.siblingAtColumn(NAME)).topLeft() + QPoint(8, 4)))

    def menu(self) -> QMenu:
        """For the selected plants."""
        menu, rows = QMenu(self), [self._row(p) for p in self.list.selected_ids()]
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        fixed = self.workspace.document is None or self.workspace.document.read_only
        if self.design and rows and not fixed:
            on = any(not r.on and not r.reason for r in rows)
            menu.addAction("Enable" if on else "Disable", lambda: self.toggle_plants([r.plant.plant_id for r in rows]))
            menu.addSeparator()
        if rows:
            ids = [r.plant.plant_id for r in rows]
            menu.addAction("Change Color...", lambda: self.choose_color(ids)).setEnabled(not fixed)
            menu.addAction("Reset Color", lambda: self.workspace.document.set_plant_colors(self._all_ids(ids), None)).setEnabled(
                not fixed and any(p in self.workspace.document.project.colors for p in self._all_ids(ids)))
            menu.addSeparator()
            focused = self.focused
            menu.addAction("View Plant Info...", lambda: self.show_info(focused))
            menu.addAction("Choose Name...", lambda: self.choose_name(focused))
            menu.addAction("Modify Plant...", lambda: self.modify_plant(focused))
        return menu

    @property
    def focused(self) -> str | None:
        """The selected plant, or the one clicked last if there are several."""
        ids, now = self.list.selected_ids(), self.list.currentIndex().data(ROW)
        return now.plant.plant_id if isinstance(now, PlantRow) and now.plant.plant_id in ids else ids[0] if ids else None

    def _all_ids(self, plant_ids) -> list[str]:
        """With the IDs the plants may have in a project that was saved with another database."""
        plants = self.plans.planner.db.plants
        return [i for p in plant_ids for i in (p, *(plants[p].other_ids if p in plants else ()))]

    def choose_name(self, plant_id: str) -> None:
        ChooseName(self.plans.planner.db.plants[plant_id], self.workspace.preferences, self.window()).exec()

    def show_info(self, plant_id: str) -> None:
        planner, project, row = self.plans.planner, self.workspace.document.project, self._row(plant_id)
        plant, home = planner.db.plants[plant_id], planner.db.counties.get(project.home_county)
        where = ""
        if home:
            native = plant_id in planner.db.native_to([home.key])
            where = f"Native to {home.label}" if native else f"Not recorded in {home.label}"
        number = f"{row.quantity} in {self.workspace.node.name}" if row and row.quantity else ""
        preferences, mine = self.workspace.preferences, self.workspace.preferences.mine
        entry = next((p for p in mine.ids if planner.db.same.get(p, p) == plant_id), None)
        whose = "You added this plant." if entry in mine.added else "It came with this project." if plant.mine else ""
        original = plant_from(planner.db.under[plant_id]) if entry in mine.changed else None

        def reset(names):
            left = {k: v for k, v in mine.values(entry).items() if k not in names}
            if store(self.window(), preferences, mine.change(entry, plant.scientific_name, left)):
                self.show_info(plant_id)
        PlantInfo(plant, plant_color(project, plant), [("My Plants", whose), ("Range", where), ("Planned", number)],
                  lambda: self.choose_name(plant_id), self.window(), modify=lambda: self.modify_plant(plant_id),
                  original=original, reset=reset).exec()

    def choose_color(self, plant_ids: list[str]) -> None:
        """Ask for a color, starting from the one the first plant has now."""
        plant, document = self._row(plant_ids[0]).plant, self.workspace.document
        who = plant.title if len(plant_ids) == 1 else f"{len(plant_ids)} Plants"
        color = QColorDialog.getColor(QColor(plant_color(document.project, plant)), self, f"Color of {who}")
        if color.isValid():             # not canceled
            document.set_plant_colors(self._all_ids(plant_ids), color.name())

    # Finding, and copying

    def _find(self, text: str) -> None:
        self.refresh()
        if text.strip():
            self._go_to_match(0)

    def find_next(self) -> None:
        if self.find.text().strip():
            self._go_to_match(self.list.currentIndex().row() + 1)

    def _go_to_match(self, start: int) -> None:
        rows, text = self.model.rows, self.find.text().strip()
        for i in (*range(start, len(rows)), *range(min(start, len(rows)))):
            if not isinstance(rows[i], str) and rows[i].matches(text):
                self.list.setCurrentIndex(self.model.index(i, NAME))
                return

    def copy(self) -> None:
        chosen = set(self.list.selected_ids())
        rows = [r for r in self.model.rows if not isinstance(r, str) and r.plant.plant_id in chosen]
        if rows:
            QApplication.clipboard().setText("\n".join(
                f"{r.plant.scientific}\t{r.plant.common_name}\t{'' if r.quantity is None else r.quantity}" for r in rows))
