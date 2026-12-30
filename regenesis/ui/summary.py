"""The Summary tab: a table of the project's planting beds."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QHeaderView, QLabel, QStackedWidget, QTreeWidget, QTreeWidgetItem

from regenesis.core.project import FEET_PER_METER
from regenesis.core.summary import BedRow, bed_rows
from regenesis.ui.plans import Plans
from regenesis.ui.style import LEFT_OUT

COLUMNS = ("Bed", "Area", "Species", "Plants", "In Bloom", "Problems")
NODE = Qt.ItemDataRole.UserRole
PROBLEM = {"error": "#b00020", "warning": "#a86a00"}


class SummaryTable(QStackedWidget):
    def __init__(self, plans: Plans):
        super().__init__()
        self.plans, self.workspace = plans, plans.workspace
        self._shown: tuple = ()
        self.table = QTreeWidget(objectName="summary")
        self.table.setFrameShape(QFrame.Shape.NoFrame)
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setAccessibleName("Summary of the beds")
        self.table.setHeaderLabels(COLUMNS)
        header = self.table.header()
        header.setSectionsMovable(False)
        header.setStretchLastSection(True)
        for column in range(len(COLUMNS) - 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
            if column in (1, 2, 3):
                self.table.headerItem().setTextAlignment(column, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.hint = QLabel(objectName="hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        self.addWidget(self.table)
        self.addWidget(self.hint)
        for signal in (self.table.itemClicked, self.table.itemActivated):
            signal.connect(lambda item, _: self._go_to(item.data(0, NODE)))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()

    def refresh(self) -> None:
        if not self.isVisible():
            return
        document, planner = self.workspace.document, self.plans.planner
        rows = bed_rows(planner, document.project, self.plans.get) if planner else []
        self.hint.setText("Open a project to see its beds." if document is None else
                          "No plant database was found. Choose one in the project's properties." if planner is None else
                          "This project has no planting beds yet.")
        self.setCurrentIndex(0 if rows else 1)
        shown = (id(document), document and document.project.metric, rows)
        if shown != self._shown:
            self._shown = shown
            self.table.clear()
            for row in rows:
                self.table.addTopLevelItem(self._item(row))
        for i in range(self.table.topLevelItemCount()):
            item = self.table.topLevelItem(i)
            item.setSelected(item.data(0, NODE) is not None and item.data(0, NODE) == self.workspace.selected_id)

    def _item(self, row: BedRow) -> QTreeWidgetItem:
        project = self.workspace.document.project
        area = (f"{row.area_sq_ft / FEET_PER_METER ** 2:,.1f} m²" if project.metric else f"{row.area_sq_ft:,.0f} sq ft")
        counts = ("..." if n is None else f"{n:,}" for n in (row.species, row.plants))
        item = QTreeWidgetItem([row.name, area, *counts, row.bloom or "–", row.brief])
        item.setData(0, NODE, row.node_id)
        for column in (1, 2, 3):
            item.setTextAlignment(column, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if row.node_id is None:
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = item.font(0)
            font.setBold(True)
            for column in range(len(COLUMNS)):
                item.setFont(column, font)
            item.setToolTip(0, "Beds that are included in the project. A species in several beds counts once.")
            return item
        where = " > ".join(n.name for n in project.path(row.node_id))
        for column in range(len(COLUMNS) - 1):
            item.setToolTip(column, where if row.included else f"{where}\nNot included in the project, so not in the total")
            if not row.included:
                item.setForeground(column, QColor(LEFT_OUT))
        if row.problems:
            item.setToolTip(5, "\n".join(m.text for m in row.problems))
            item.setForeground(5, QColor(PROBLEM["error" if any(m.kind == "error" for m in row.problems) else "warning"]))
        return item

    def _go_to(self, node_id: str | None) -> None:
        # Wait until Qt has finished with the click, in case the table is rebuilt
        document = self.workspace.document

        def go():
            if node_id and self.workspace.document is document:
                self.workspace.select(document, node_id)
            self.refresh()          # the total cannot be selected, so highlight the bed again
        QTimer.singleShot(0, self, go)
