"""The Console tab: what was typed and answered, with the line to type in below it."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget

from regenesis.core.shape_commands import CommandError, run_command
from regenesis.ui.canvas import Canvas
from regenesis.ui.style import ACCENT

ANSWER, PROBLEM = "#666666", "#b00020"
KEPT_LINES = 1000


class CommandLine(QWidget):
    def __init__(self, canvas: Canvas):
        super().__init__(objectName="console")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.canvas = canvas
        self.typed: list[str] = []
        self._back = 0                      # how far the up arrow has gone into what was typed
        self.output = QPlainTextEdit(readOnly=True)
        self.output.setMaximumBlockCount(KEPT_LINES)
        self.output.setFrameShape(QFrame.Shape.NoFrame)
        self.output.setAccessibleName("Console output")
        self.input = QLineEdit(placeholderText="Type a command, such as dxy 2 3, or help")
        self.input.setAccessibleName("Command")
        self.input.setAttribute(Qt.WidgetAttribute.WA_MacShowFocusRect, False)
        self.input.returnPressed.connect(self.run)
        self.input.installEventFilter(self)
        family = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()
        for widget in (self.output, self.input):
            widget.setStyleSheet(f"font-family: '{family}';")
        line = QHBoxLayout()
        line.setContentsMargins(4, 0, 0, 0)
        line.setSpacing(4)
        line.addWidget(QLabel("›"))
        line.addWidget(self.input, 1)
        column = QVBoxLayout(self)
        column.setContentsMargins(6, 4, 6, 6)
        column.setSpacing(0)
        column.addWidget(self.output, 1)
        column.addLayout(line)

    def run(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.setText("")
        self.typed.append(text)
        self._back = 0
        self._say(f"› {text}", ACCENT)
        workspace = self.canvas.workspace
        try:
            if workspace.document is None:
                raise CommandError("Open a project first.")
            if self.canvas.viewing and text.lower() != "help":
                raise CommandError("Click Edit above the canvas first. Shapes cannot be changed in the Bloom Movie.")
            self._say(run_command(text, workspace.document, workspace.selected_id, self.canvas.vertex), ANSWER, "  ")
        except CommandError as error:
            self._say(str(error), PROBLEM, "  ")

    def _say(self, text: str, color: str, indent: str = "") -> None:
        cursor, look = self.output.textCursor(), QTextCharFormat()
        look.setForeground(QColor(color))
        cursor.movePosition(QTextCursor.MoveOperation.End)
        for line in text.split("\n"):
            cursor.insertText(("" if self.output.document().isEmpty() else "\n") + indent + line, look)
        self.output.verticalScrollBar().setValue(self.output.verticalScrollBar().maximum())

    def eventFilter(self, watched, event) -> bool:
        """The up and down arrows go through what was typed before. Esc empties the line."""
        if event.type() == event.Type.KeyPress and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Escape):
            step = {Qt.Key.Key_Up: 1, Qt.Key.Key_Down: -1}.get(event.key(), -self._back)
            self._back = min(max(self._back + step, 0), len(self.typed))
            self.input.setText(self.typed[-self._back] if self._back else "")
            return True
        return super().eventFilter(watched, event)
