"""Small input fields used in the panels."""

import re

from PySide6.QtCore import QPointF, QRegularExpression, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF, QRegularExpressionValidator
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QLineEdit

from regenesis.ui.style import MUTED

TYPING_PAUSE_MS = 500


def set_look(widget, name: str, value) -> None:
    """Set a property that the stylesheet looks at."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def _arrow(widget, x: float, y: float, up: bool = False) -> None:
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(MUTED))
    tip = -2 if up else 2
    painter.drawPolygon(QPolygonF([QPointF(x - 3, y - tip), QPointF(x + 3, y - tip), QPointF(x, y + tip)]))
    painter.end()


class _NoWheel:
    """Scrolling the panel must not change the value under the pointer."""

    def wheelEvent(self, event) -> None:
        event.ignore()


class Choice(_NoWheel, QComboBox):
    """A list of values, each with its own label. chosen is sent only when the user picks something."""

    chosen = Signal(object)

    def __init__(self, options=()):
        super().__init__()
        self.setMinimumContentsLength(1)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._values: list = []
        self.set_options(options)
        self.activated.connect(lambda i: self.chosen.emit(self._values[i]))

    def set_options(self, options) -> None:
        """options are pairs of value and label."""
        options = list(options)
        if [(v, self.itemText(i)) for i, v in enumerate(self._values)] != options:
            self.clear()
            self._values = [value for value, _ in options]
            self.addItems([label for _, label in options])

    @property
    def value(self):
        """The value shown."""
        return self._values[self.currentIndex()]

    def show_value(self, value, label: str = "") -> None:
        """Show a value. One that is not in the list is added to it."""
        if value not in self._values:
            self._values.append(value)
            self.addItem(label or str(value))
        self.setCurrentIndex(self._values.index(value))

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        _arrow(self, self.width() - 10, self.height() / 2)


class DetailedChoice(Choice):
    """A list with labels such as "Shallow, 6–18 in". Once chosen, only the part before the comma is shown."""

    def initStyleOption(self, option) -> None:
        super().initStyleOption(option)
        option.currentText = option.currentText.partition(",")[0]

    def showPopup(self) -> None:
        super().showPopup()
        popup = self.view().window()        # as wide as the closed box, which is too narrow for the details
        widest = max(self.view().fontMetrics().horizontalAdvance(self.itemText(i)) for i in range(self.count()))
        popup.setFixedWidth(max(popup.width(), widest + 50))    # with room for the check mark


class Multiplier(_NoWheel, QDoubleSpinBox):
    """A spacing such as 0.90x."""

    def __init__(self, low: float, high: float):
        super().__init__(minimum=low, maximum=high, singleStep=.05, decimals=2, suffix="x")
        self.setKeyboardTracking(False)         # wait until a typed number is complete

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        for up in (True, False):
            _arrow(self, self.width() - 10, self.height() / 2 + (-4 if up else 4), up)


class NumberField(QLineEdit):
    """A number typed by the user, rounded to two decimals. It turns red while it is not usable.

    paused is sent when the user stops typing for a moment, and finished when they leave the field.
    """

    paused = Signal()
    finished = Signal()

    def __init__(self, low: float, high: float, hint: str = ""):
        super().__init__()
        self.low, self.high = low, high
        self.setPlaceholderText(hint)
        self.setValidator(QRegularExpressionValidator(QRegularExpression(r"\s*[-−]?\d{0,6}([.,]\d*)?°?\s*"), self))
        self._shown: tuple = (None, "")
        self._timer = QTimer(self, singleShot=True, interval=TYPING_PAUSE_MS)
        self._timer.timeout.connect(self.paused)
        self.textEdited.connect(self._edited)
        self.editingFinished.connect(self.finish)

    @property
    def value(self) -> float | None:
        """None if the text is not a number in the allowed range."""
        text = re.sub(r"[\s°]", "", self.text()).replace("−", "-").replace(",", ".")
        try:
            number = round(float(text), 2)
        except ValueError:
            return None
        return number if self.low <= number <= self.high else None

    @property
    def changed(self) -> bool:
        """True if the user typed something that is not in the project yet."""
        return self.text() != self._shown[1]

    def show_text(self, owner, text: str) -> None:
        """Show the project's value. What the user is typing is left alone unless the project changed under it."""
        if (owner, text) == self._shown:
            return
        typing = self.hasFocus() and owner == self._shown[0] and text and self.value == round(float(text), 2)
        self._shown = (owner, text)
        if not typing:
            self.reset()

    def finish(self) -> None:
        """The user has finished typing. Tidies the text, or puts back the old value if it is not usable."""
        self._timer.stop()
        if self.changed:
            self.finished.emit()
            if self.value is None or self._shown[1] and self.value == round(float(self._shown[1]), 2):
                self.reset()

    def reset(self) -> None:
        """Show the project's value again."""
        self._timer.stop()
        self.setText(self._shown[1])
        set_look(self, "wrong", False)

    def _edited(self) -> None:
        set_look(self, "wrong", bool(self.text().strip(" -−")) and self.value is None)
        self._timer.start()
