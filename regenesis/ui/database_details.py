"""The database Details window."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QGridLayout, QLabel, QListWidget, QVBoxLayout, QWidget

from regenesis.core.database import Database
from regenesis.ui.about import CreditsView, credits_html


class DatabaseDetails(QDialog):
    def __init__(self, db: Database, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("page")
        self.setWindowTitle("Plant Database Details")
        self.resize(520, 620)
        self.lines = db.details()
        grid = QGridLayout()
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
        missing = db.plants_without_range()
        number = "1 plant is" if len(missing) == 1 else f"{len(missing)} plants are"
        note = QLabel(f"{number} not listed for any location, because their native counties are not known. To use one "
                      "anyway, put an introduce line in a design's macro, or enter its native states with Modify Plant:"
                      if missing else "Every plant has a known range.", objectName="subLabel")
        note.setWordWrap(True)
        self.missing = QListWidget()
        self.missing.addItems([p.full_name for p in missing])
        self.missing.setVisible(bool(missing))
        self.credits = CreditsView(credits_html(db.credits) or "<p>This database does not name its sources.</p>")
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(10)
        column.addLayout(grid)
        column.addWidget(QLabel("Where the data comes from", objectName="infoLabel"))
        column.addWidget(self.credits, 1)
        column.addWidget(note)
        column.addWidget(self.missing, 1)
        column.addWidget(close)
