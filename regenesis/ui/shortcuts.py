"""The Keyboard Shortcuts page of the Preferences window."""

from collections.abc import Mapping
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QKeySequenceEdit, QLabel, QMessageBox, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

NATIVE, PORTABLE = QKeySequence.SequenceFormat.NativeText, QKeySequence.SequenceFormat.PortableText
# Keys that panels use themselves
TAKEN = {"F3": "Find Next in a panel", "Shift+F3": "Find Previous in a panel", "Ctrl+/": "turning commands into comments",
         "Ctrl+Shift+/": "turning comments into commands", "Ctrl+Shift+O": "importing a macro"}


@dataclass(frozen=True)
class Command:
    name: str
    menu: str
    text: str
    standard: str       # keys as portable text, or "" for none


def why_not(keys: QKeySequence) -> str:
    """Why keys cannot be a shortcut. Empty if they can."""
    combination = keys[0]
    key, held = combination.key(), combination.keyboardModifiers()
    if keys.toString(PORTABLE) in TAKEN:
        return f"{keys.toString(NATIVE)} is always used for {TAKEN[keys.toString(PORTABLE)]}."
    function_key = Qt.Key.Key_F1 <= key <= Qt.Key.Key_F35
    if not function_key and not held & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                                        | Qt.KeyboardModifier.MetaModifier):
        return f"{keys.toString(NATIVE)} alone is needed for typing. Hold down another key with it, such as Cmd or Ctrl."
    return ""


class ShortcutsPage(QWidget):
    def __init__(self, commands: list[Command], changed: Mapping[str, str]):
        super().__init__(objectName="page")
        self.commands = {c.name: c for c in commands}
        self.changed = dict(changed)        # only commands that differ from the standard
        self.list = QTreeWidget(objectName="shortcuts")
        self.list.setHeaderLabels(["Command", "Shortcut"])
        self.list.setRootIsDecorated(False)
        self.list.setItemsExpandable(False)
        self.list.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.list.header().setStretchLastSection(False)
        self.list.header().resizeSection(1, 130)
        self.items: dict[str, QTreeWidgetItem] = {}
        for menu in dict.fromkeys(c.menu for c in commands):
            heading = QTreeWidgetItem(self.list, [menu])
            heading.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = heading.font(0)
            font.setBold(True)
            heading.setFont(0, font)
            for command in (c for c in commands if c.menu == menu):
                item = self.items[command.name] = QTreeWidgetItem(heading, [command.text])
                item.setData(0, Qt.ItemDataRole.UserRole, command.name)
        self.list.expandAll()
        self.keys = QKeySequenceEdit()
        self.keys.setMaximumSequenceLength(1)
        self.keys.setAccessibleName("New shortcut")
        self.message = QLabel(objectName="note")
        self.message.setWordWrap(True)
        self.remove, self.standard, self.reset = (QPushButton(t) for t in ("Remove", "Use Standard", "Reset All"))
        self.remove.setToolTip("Leave this command without a shortcut.")
        self.standard.setToolTip("Go back to this command's standard shortcut.")
        self.reset.setToolTip("Go back to the standard shortcuts for all commands.")
        help_text = QLabel("Click a command, then click the box below and press the keys you want. If nothing appears there, your "
                           "computer is using those keys itself. For example, a Mac can use Cmd+1 to switch desktops. "
                           "Try adding Shift.", objectName="subLabel")
        help_text.setWordWrap(True)
        row = QHBoxLayout()
        row.setSpacing(6)
        for widget in (self.keys, self.remove, self.standard, self.reset):
            row.addWidget(widget, 1 if widget is self.keys else 0)
        column = QVBoxLayout(self)
        column.setContentsMargins(14, 12, 14, 8)
        column.setSpacing(8)
        for part in (help_text, self.list, row, self.message):
            column.addLayout(part) if part is row else column.addWidget(part, 1 if part is self.list else 0)
        self.list.currentItemChanged.connect(self._show)
        self.keys.editingFinished.connect(self._typed)
        self.remove.clicked.connect(lambda: self._set(self.current, ""))
        self.standard.clicked.connect(self._use_standard)
        self.reset.clicked.connect(self._reset_all)
        self._show()

    @property
    def current(self) -> str | None:
        item = self.list.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def keys_of(self, name: str) -> str:
        return self.changed.get(name, self.commands[name].standard)

    def _show(self, *_) -> None:
        for name, item in self.items.items():
            item.setText(1, QKeySequence(self.keys_of(name)).toString(NATIVE))
            font = item.font(1)
            font.setBold(name in self.changed)
            item.setFont(1, font)
        name = self.current
        self.keys.blockSignals(True)
        self.keys.setKeySequence(QKeySequence(self.keys_of(name) if name else ""))
        self.keys.blockSignals(False)
        for widget, on in ((self.keys, name), (self.remove, name and self.keys_of(name)), (self.standard, name in self.changed),
                           (self.reset, self.changed)):
            widget.setEnabled(bool(on))
        self.message.clear()

    def _typed(self) -> None:
        name, keys = self.current, self.keys.keySequence()
        if not name or keys.toString(PORTABLE) == self.keys_of(name):
            return
        if keys.isEmpty():
            self._set(name, "")
        elif reason := why_not(keys):
            self._show()
            self.message.setText(reason)
        else:
            self._take(name, keys.toString(PORTABLE))

    def _take(self, name: str, keys: str) -> None:
        """Give keys to a command. If another one has them, ask first."""
        if other := next((n for n in self.commands if n != name and keys and self.keys_of(n) == keys), None):
            shown = QKeySequence(keys).toString(NATIVE)
            if not self.ask(f"{shown} is the shortcut for '{self.commands[other].text}'. "
                            f"Use it for '{self.commands[name].text}' instead?"):
                self._show()
                return
            self._set(other, "")
        self._set(name, keys)

    def ask(self, question: str) -> bool:
        buttons = QMessageBox.StandardButton
        return QMessageBox.question(self, "Keyboard Shortcuts", question, buttons.Yes | buttons.Cancel) == buttons.Yes

    def _set(self, name: str, keys: str) -> None:
        self.changed[name] = keys
        if keys == self.commands[name].standard:
            del self.changed[name]
        self._show()

    def _use_standard(self) -> None:
        self._take(self.current, self.commands[self.current].standard)

    def _reset_all(self) -> None:
        if self.ask("Go back to the standard shortcuts for all commands?"):
            self.changed.clear()
            self._show()
