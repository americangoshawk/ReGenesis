"""What the rows of a spreadsheet would do, before any plant is added."""

from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QStyledItemDelegate, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from regenesis.core.database import Database
from regenesis.core.plant_sheet import Sheet, SheetError, SheetRow, accept, read_sheet
from regenesis.ui.plant_form import store, wild_plants
from regenesis.ui.preferences import Preferences

# What needs a decision comes first
GROUPS = (("need", "Needs something. These are not added", "#a33a00"), ("maybe", "Your database may have these", "#7a5300"),
          ("check", "Name may be misspelled", "#7a5300"), ("update", "Different from what you added before", "#7a5300"), ("new", "Ready to add", "#22601f"),
          ("have", "In your database already", "#555555"), ("same", "In My Plants already", "#555555"))
ROW = Qt.ItemDataRole.UserRole


class _Wrapped(QStyledItemDelegate):
    """Rows as high as their text needs. Qt's own height is for one line when a style sheet is used."""

    def sizeHint(self, option, index):
        size, view = super().sizeHint(option, index), self.parent()
        if index.parent().isValid():
            depth = 2 * view.indentation() + 30 if index.column() == 0 else 0       # its check box is there too
            room = QRect(0, 0, max(60, view.columnWidth(index.column()) - depth - 14), 10_000)
            text = view.fontMetrics().boundingRect(room, Qt.TextFlag.TextWordWrap, index.data() or "")
            size.setHeight(max(24, text.height() + 8))
        else:
            size.setHeight(28)
        return size


class SheetWindow(QDialog):
    """The user ticks the rows to add. The file can be corrected in the spreadsheet program and checked again."""

    def __init__(self, preferences: Preferences, db: Database, path: Path, sheet: Sheet, parent: QWidget | None = None):
        super().__init__(parent)
        self.preferences, self.db, self.path = preferences, db, path
        self.setObjectName("page")
        self.setWindowTitle(f"Import Spreadsheet: {path.name}")
        self.resize(820, 560)
        self.note = QLabel(objectName="subLabel")
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)        # it has words from the file
        self.list = QTreeWidget(objectName="sheet")
        self.list.setHeaderLabels(["Plant", "Row", "What to know"])
        self.list.setWordWrap(True)
        self.list.setItemDelegate(_Wrapped(self.list))
        self.list.header().sectionResized.connect(lambda *_: self.list.scheduleDelayedItemsLayout())
        self.list.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self.list.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.list.setColumnWidth(0, 320)
        self.list.setColumnWidth(1, 50)
        self.list.itemChanged.connect(lambda *_: self._update())
        self.again = QPushButton("Check Again", autoDefault=False)
        self.again.setToolTip("Read the file again, after you corrected it in your spreadsheet program and saved it as CSV.")
        self.again.clicked.connect(self.check_again)
        cancel = QPushButton("Cancel", autoDefault=False)
        cancel.clicked.connect(self.reject)
        self.add = QPushButton(default=True)
        self.add.clicked.connect(self._add)
        buttons = QHBoxLayout()
        buttons.addWidget(self.again)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(self.add)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(10)
        column.addWidget(self.note)
        column.addWidget(self.list, 1)
        column.addLayout(buttons)
        self.show_sheet(sheet)

    def show_sheet(self, sheet: Sheet) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for kind, title, color in GROUPS:
            rows = [r for r in sheet.rows if r.kind == kind]
            if not rows:
                continue
            group = QTreeWidgetItem([f"{title} ({len(rows)})"])
            group.setFlags(Qt.ItemFlag.ItemIsEnabled)
            group.setForeground(0, QColor(color))
            font = self.list.font()
            font.setBold(True)
            group.setFont(0, font)
            self.list.addTopLevelItem(group)
            group.setFirstColumnSpanned(True)
            for row in rows:
                item = QTreeWidgetItem([row.name, str(row.number), "\n".join(row.notes)])
                item.setToolTip(0, row.name)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | (Qt.ItemFlag.ItemIsUserCheckable if row.usable else Qt.ItemFlag.NoItemFlags))
                if row.usable:
                    item.setCheckState(0, Qt.CheckState.Checked if kind == "new" else Qt.CheckState.Unchecked)
                item.setData(0, ROW, row)
                group.addChild(item)
            group.setExpanded(True)
        self.list.blockSignals(False)
        lines = ["Nothing is added until you click the Add button. Only ticked plants are added, and they start switched off in your designs."]
        self.note.setText("\n".join([*lines, *sheet.notes]))
        self._update()

    @property
    def items(self) -> list[QTreeWidgetItem]:
        groups = [self.list.topLevelItem(i) for i in range(self.list.topLevelItemCount())]
        return [g.child(i) for g in groups for i in range(g.childCount())]

    @property
    def ticked(self) -> list[SheetRow]:
        return [item.data(0, ROW) for item in self.items if item.checkState(0) == Qt.CheckState.Checked]

    def _update(self) -> None:
        rows = self.ticked
        new, changed = sum(r.kind != "update" for r in rows), sum(r.kind == "update" for r in rows)
        words = [f"{verb} {n} Plant{'s' * (n != 1)}" for verb, n in (("Add", new), ("Change", changed)) if n]
        self.add.setText(" and ".join(words) or "Add Plants")
        self.add.setEnabled(bool(rows))

    def check_again(self) -> None:
        try:
            sheet = read_sheet(self.path, self.db, self.preferences.mine, wild_plants())
        except SheetError as error:
            QMessageBox.warning(self, "Import Spreadsheet", str(error))
            return
        self.show_sheet(sheet)

    def _add(self) -> None:
        if self.ticked and store(self, self.preferences, accept(self.preferences.mine, self.ticked)):
            self.accept()
