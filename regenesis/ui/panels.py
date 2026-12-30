"""The panels of the main window and the dividers between them."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSplitter, QSplitterHandle, QVBoxLayout, QWidget

from regenesis.ui.style import DIVIDER, GRIP


class Panel(QFrame):
    """A heading above some content."""

    def __init__(self, title: str, content: QWidget):
        super().__init__(objectName="panel")
        heading = QFrame(objectName="panelHeading")
        row = QHBoxLayout(heading)
        row.setContentsMargins(12, 6, 12, 6)
        self.title = QLabel(title)
        row.addWidget(self.title)
        row.addStretch()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(heading)
        column.addWidget(content, 1)
        self.setMinimumSize(120, 60)


def later(text: str) -> QLabel:
    """Stands in for a panel that has not been built yet."""
    label = QLabel(text, objectName="later")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setWordWrap(True)
    label.setMargin(16)
    return label


class GripSplitter(QSplitter):
    """A splitter whose dividers show a small grip."""

    def __init__(self, orientation: Qt.Orientation, *widgets: QWidget):
        super().__init__(orientation)
        self.setHandleWidth(6)
        self.setChildrenCollapsible(False)
        for widget in widgets:
            self.addWidget(widget)

    def createHandle(self) -> QSplitterHandle:
        return _Grip(self.orientation(), self)


class _Grip(QSplitterHandle):
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(DIVIDER))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(GRIP))
        center = QRectF(self.rect()).center()
        w, h = (2, 40) if self.orientation() == Qt.Orientation.Horizontal else (40, 2)
        painter.drawRoundedRect(QRectF(center.x() - w / 2, center.y() - h / 2, w, h), 1, 1)
