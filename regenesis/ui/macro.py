"""The Plant Macro Language panel: a text editor for plant commands."""

import re
from pathlib import Path

from PySide6.QtCore import QEvent, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QKeySequence, QPainter, QShortcut, QSyntaxHighlighter,
                           QTextCharFormat, QTextCursor, QTextFormat)
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu,
                               QMessageBox, QPlainTextEdit, QPushButton, QStackedWidget, QTextEdit, QToolTip, QVBoxLayout, QWidget)

from regenesis.core.completion import Offer, offers
from regenesis.core.document import Document
from regenesis.core.exchange import ExchangeError, export_database, read_macro, write_macro
from regenesis.core.macro import VERBS, Diagnostic, MacroResult, Severity
from regenesis.core.project import Design
from regenesis.ui.plans import Plans
from regenesis.ui.style import WARNING, scaled

CHECK_MS, STEP_MS = 300, 1000       # pauses in typing: check the text; start a new undo step
INCLUDE, EXCLUDE, WEIGHT, COUNT = "#0057d8", "#a80000", "#007a7a", "#7a1fa0"
PLANT, QUALIFIER, WILDCARD, COMMENT, DIMMED = "#8a5a2b", "#036666", "#5b2a86", "#2e7d32", "#a0a0a0"
VERB_COLORS = {"include": INCLUDE, "exclude": EXCLUDE, "introduce": INCLUDE, "allow": INCLUDE, "weight": WEIGHT, "count": COUNT, "spacing": WEIGHT}
CAUTION = "#c79a00"
UNDERLINES = {Severity.ERROR: WARNING, Severity.WARNING: CAUTION}
LINE = re.compile(r"(?P<verb>\S+)(?:\s+(?P<noun>.*?))??(?:\s+(?P<value>[-+]?\d[\d.]*x?))?\s*$", re.IGNORECASE)


def _look(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    look = QTextCharFormat()
    look.setForeground(QColor(color))
    look.setFontItalic(italic)
    look.setFontWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    return look


class Highlighter(QSyntaxHighlighter):
    """Colors the words at once. Underlines and dimming come from the last check, for lines not changed since."""

    def __init__(self, document):
        super().__init__(document)
        self.checked: list[str] = []
        self.result = MacroResult()

    def problems(self, line: int, text: str) -> list[Diagnostic]:
        """line counts from 0."""
        fresh = line < len(self.checked) and self.checked[line] == text
        return [d for d in self.result.diagnostics if d.line == line + 1] if fresh else []

    def superseded(self, line: int, text: str) -> bool:
        return line < len(self.checked) and self.checked[line] == text and line + 1 in self.result.superseded

    def highlightBlock(self, text: str) -> None:
        line = self.currentBlock().blockNumber()
        start = len(text) - len(text.lstrip())
        if text[start:].startswith("#"):
            self.setFormat(0, len(text), _look(COMMENT, italic=True))
            return
        if self.superseded(line, text):
            look = _look(DIMMED)
            look.setFontStrikeOut(True)
            self.setFormat(0, len(text), look)
            return
        if match := LINE.match(text, start):
            color = VERB_COLORS.get(VERBS.get(match["verb"].lower()))
            if color:
                self.setFormat(match.start("verb"), len(match["verb"]), _look(color, bold=True))
            if match["noun"]:
                at, noun = match.start("noun"), match["noun"]
                self.setFormat(at, len(noun), _look(PLANT))
                if qualifier := re.match(r"\w+\s*=", noun):
                    self.setFormat(at, qualifier.end(), _look(QUALIFIER))
                for wild in re.finditer(r"[*?]", noun):
                    self.setFormat(at + wild.start(), 1, _look(WILDCARD, bold=True))
            if match["value"]:
                self.setFormat(match.start("value"), len(match["value"]), _look(color or PLANT, bold=True))
        for problem in self.problems(line, text):
            for i in range(problem.start, problem.end):
                look = self.format(i)
                look.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
                look.setUnderlineColor(QColor(UNDERLINES[problem.severity]))
                self.setFormat(i, 1, look)


class _Gutter(QWidget):
    def __init__(self, editor: "MacroEdit"):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event) -> None:
        self.editor.paint_gutter(event)


class MacroEdit(QPlainTextEdit):
    left = Signal()         # the editor lost the keyboard focus

    def __init__(self):
        super().__init__(objectName="macro")
        self.set_text_size()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setUndoRedoEnabled(False)      # typing is undone with everything else in the project
        self.setMouseTracking(True)
        self.setTabChangesFocus(True)
        self.highlighter = Highlighter(self.document())
        self.gutter = _Gutter(self)
        self.offer = lambda line, column: []        # set by the panel
        self.popup = QListWidget(self, objectName="offers")
        self.popup.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.popup.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.popup.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.popup.itemClicked.connect(lambda item: self.accept(self.popup.row(item)))
        self.popup.hide()
        self._offers: list[Offer] = []
        self.found: list[QTextCursor] = []
        self.current_found = -1
        self.updateRequest.connect(lambda rect, dy: self.gutter.scroll(0, dy) if dy else self.gutter.update())
        self.cursorPositionChanged.connect(self.mark)

    def set_text_size(self) -> None:
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPixelSize(scaled(12))
        self.setFont(font)
        self.setViewportMargins(self.gutter_width, 0, 0, 0)

    # Line numbers

    @property
    def gutter_width(self) -> int:
        return scaled(34)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        inside = self.contentsRect()
        self.gutter.setGeometry(QRect(inside.left(), inside.top(), self.gutter_width, inside.height()))

    def paint_gutter(self, event) -> None:
        painter = QPainter(self.gutter)
        painter.fillRect(event.rect(), QColor("#f7f7f7"))
        painter.fillRect(self.gutter_width - 1, 0, 1, self.gutter.height(), QColor("#e2e2e2"))
        painter.setFont(self.font())
        painter.setPen(QColor("#a0a0a0"))
        block = self.firstVisibleBlock()
        while block.isValid():
            box = self.blockBoundingGeometry(block).translated(self.contentOffset())
            if box.top() > self.gutter.height():
                break
            if block.isVisible():
                painter.drawText(QRectF(0, box.top(), self.gutter_width - 8, box.height()),
                                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(block.blockNumber() + 1))
            block = block.next()

    # Marks behind the text

    def mark(self) -> None:
        marks = []
        if not self.isReadOnly():
            line = QTextEdit.ExtraSelection()
            line.format.setBackground(QColor("#eef5ff"))
            line.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            line.cursor = self.textCursor()
            line.cursor.clearSelection()
            marks.append(line)
        for i, cursor in enumerate(self.found):
            match = QTextEdit.ExtraSelection()
            match.format.setBackground(QColor("#8dbdf5" if i == self.current_found else "#cfe4fb"))
            match.cursor = cursor
            marks.append(match)
        self.setExtraSelections(marks)

    # Explanations and offers

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            cursor = self.cursorForPosition(event.pos() - self.viewport().pos())
            QToolTip.showText(event.globalPos(), self.explain(cursor.blockNumber(), cursor.positionInBlock()), self)
            return True
        if event.type() == QEvent.Type.ShortcutOverride and (
                event.matches(QKeySequence.StandardKey.Undo) or event.matches(QKeySequence.StandardKey.Redo)):
            event.ignore()      # leave these to the Edit menu
            return False
        return super().event(event)

    def explain(self, line: int, column: int) -> str:
        text = self.document().findBlockByNumber(line).text()
        return "\n".join(d.message for d in self.highlighter.problems(line, text) if d.start <= column <= d.end)

    def keyPressEvent(self, event) -> None:
        keys, row = Qt.Key, self.popup.currentRow()
        if self.popup.isVisible():
            if event.key() in (keys.Key_Down, keys.Key_Up):
                step = 1 if event.key() == keys.Key_Down else -1
                self.popup.setCurrentRow(min(max(row + step, 0), self.popup.count() - 1))
                return
            if event.key() == keys.Key_Tab or event.key() in (keys.Key_Return, keys.Key_Enter) and row >= 0:
                self.accept(max(row, 0))
                return
        before = self.toPlainText()
        super().keyPressEvent(event)
        if self.toPlainText() != before:
            self.show_offers()
        elif event.key() not in (keys.Key_Shift, keys.Key_Control, keys.Key_Alt, keys.Key_Meta):
            self.popup.hide()

    def focusNextPrevChild(self, forward: bool) -> bool:
        """Tab moves on to the next field, unless it accepts an offer."""
        return not self.popup.isVisible() and super().focusNextPrevChild(forward)

    def show_offers(self) -> None:
        cursor = self.textCursor()
        self._offers = [] if self.isReadOnly() else self.offer(cursor.block().text(), cursor.positionInBlock())
        self.popup.setVisible(bool(self._offers))
        if not self._offers:
            return
        self.popup.clear()
        self.popup.addItems([o.label for o in self._offers])
        self.popup.setCurrentRow(-1)
        spot, room = self.cursorRect().translated(self.viewport().pos()), self.contentsRect()
        height = min(self.popup.sizeHintForRow(0) * len(self._offers) + 4, 132)
        below = spot.bottom() + 3
        top = below if below + height <= room.height() or spot.top() < height else spot.top() - height - 3
        self.popup.setGeometry(self.gutter_width + 4, top, room.width() - self.gutter_width - 24, height)
        self.popup.raise_()

    def accept(self, row: int) -> None:
        offer, cursor = self._offers[row], self.textCursor()
        cursor.setPosition(cursor.block().position() + offer.start, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(offer.insert)
        self.setTextCursor(cursor)
        self.popup.hide()

    def mousePressEvent(self, event) -> None:
        self.popup.hide()
        super().mousePressEvent(event)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.popup.hide()
        self.left.emit()

    # Commenting

    def _lines(self) -> range:
        cursor, document = self.textCursor(), self.document()
        first, last = document.findBlock(cursor.selectionStart()), document.findBlock(cursor.selectionEnd())
        if last != first and cursor.selectionEnd() == last.position():
            last = last.previous()      # the selection stops at the start of a line, which is not part of it
        return range(first.blockNumber(), last.blockNumber() + 1)

    def comment(self, on: bool) -> None:
        """Put "# " before each selected line, or take a "#" away."""
        if self.isReadOnly():
            return
        cursor = QTextCursor(self.document())
        cursor.beginEditBlock()
        for number in self._lines():
            block = self.document().findBlockByNumber(number)
            cursor.setPosition(block.position())
            if on:
                cursor.insertText("# ")
            elif mark := re.match(r"\s*# ?", block.text()):
                cursor.setPosition(block.position() + mark.end(), QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
        cursor.endEditBlock()

    def insert_line(self, text: str) -> None:
        """Put a command on the cursor's line if that is empty, or else on a new line below it."""
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        cursor.insertText(f"\n{text}" if cursor.block().text().strip() else text)
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    def insert_lines(self, text: str) -> None:
        """Put lines at the cursor, or in place of the selected text, without joining them to other commands."""
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.removeSelectedText()
        line, at = cursor.block().text(), cursor.positionInBlock()
        cursor.insertText(("\n" if line[:at].strip() else "") + text + ("\n" if line[at:].strip() else ""))
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    def hide_superseded(self, hide: bool) -> None:
        block, changed = self.document().begin(), False
        while block.isValid():
            show = not (hide and self.highlighter.superseded(block.blockNumber(), block.text()))
            if block.isVisible() != show:
                block.setVisible(show)
                changed = True
            block = block.next()
        if changed:
            self.document().markContentsDirty(0, self.document().characterCount())
            self.viewport().update()
            self.gutter.update()


MACRO_FILES = "ReGenesis macros (*.rgmacro)"
TEMPLATES = {"Exclude": ("exclude *", "exclude *milkweed", "exclude Monarda fistulosa"),
             "Include": ("include genus=Liatris", "include family=Liliaceae"),
             "Introduce": ("introduce wild petunia",), "Allow": ("allow swamp milkweed",),
             "Weight": ("weight little bluestem 2.5x", "weight * 0.5x"),
             "Count": ("count prairie blazing star 5",),
             "Spacing": ("spacing little bluestem 1.2x",)}


def file_name(name: str) -> str:
    """A name without the characters that cannot be in a file's name."""
    return "".join("-" if c in '/\\:*?"<>|' else c for c in name)


class MacroPanel(QWidget):
    def __init__(self, plans: Plans):
        super().__init__()
        self.plans, self.workspace = plans, plans.workspace
        self._document: Document | None = None      # whose text is shown
        self._design_id: str | None = None
        self._loading = False
        self.edit = edit = MacroEdit()
        edit.offer = self._offers
        self.hint = QLabel(objectName="hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        self.hint.setMargin(16)
        self._check, self._step = QTimer(self, singleShot=True, interval=CHECK_MS), QTimer(self, singleShot=True, interval=STEP_MS)
        self._check.timeout.connect(self._pass_on)
        self._step.timeout.connect(self._end_step)

        def button(text, tip, run=None, checkable=False, name=""):
            made = QPushButton(text, checkable=checkable, objectName=name)
            made.setToolTip(tip if run else f"{tip} Not available yet.")
            made.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            made.setEnabled(run is not None)
            if run:
                made.clicked.connect(lambda: run())
            return made
        self.undo = button("Undo", "Undo the last change to the commands.", lambda: self._history("undo"))
        self.redo = button("Redo", "Redo the last change to the commands.", lambda: self._history("redo"))
        self.comment = button("#", "Turn the selected lines into comments (Ctrl+/).", lambda: edit.comment(True), name="comment")
        self.uncomment = button("Un#", "Turn comments back into commands (Ctrl+Shift+/).", lambda: edit.comment(False), name="uncomment")
        self.validate_button = button("Validate", "Check the commands (Ctrl+Shift+V).", self.validate, name="validate")
        self.templates = button("Templates", "Insert an example command.", self.show_templates)
        self.importing = button("Import", "Insert commands from a file (Ctrl+Shift+O).", self.import_macro)
        self.exporting = button("Export", "Save the commands, or only the selected ones, in a file.", self.export_macro)
        self.export_db = button("Export DB", "Save the matched plants, or all plants, as a new plant database.", self.export_database, name="exportDb")
        self.overridden = button("Overridden", "Hide lines that a later line overrides.", self._show_or_hide, True, "overridden")
        self.key = button("Key", "What the colors mean.", self._toggle_key, True)
        self.clear = button("Clear All", "Delete all commands.", self.clear_all)
        self._live = (self.validate_button, self.overridden, self.key, self.exporting, self.export_db)
        self._changing = (self.comment, self.uncomment, self.clear, self.templates, self.importing)
        bar = QFrame(objectName="toolbar")
        lines = QVBoxLayout(bar)
        lines.setContentsMargins(8, 4, 8, 4)
        lines.setSpacing(4)
        for widgets in ((self.undo, self.redo, self.comment, self.uncomment, self.validate_button, self.key, self.clear, None),
                        (self.templates, self.importing, self.exporting, self.overridden, None, self.export_db)):
            line = QHBoxLayout()
            line.setSpacing(3)
            for widget in widgets:
                line.addStretch() if widget is None else line.addWidget(widget)
            lines.addLayout(line)

        self.find_bar = QFrame(objectName="toolbar")
        self.find = QLineEdit(placeholderText="Find...")
        self.previous, self.next = (button("Previous", "Previous Match (Shift+F3)", lambda: self._step_match(-1)),
                                    button("Next", "Next Match (F3)", lambda: self._step_match(1)))
        self.matches = QLabel(objectName="subLabel")
        close = button("Close", "Clear Search (Esc)", self.close_find)
        line = QHBoxLayout(self.find_bar)
        line.setContentsMargins(8, 4, 8, 4)
        line.setSpacing(4)
        for widget in (self.find, self.previous, self.next, self.matches, close):
            line.addWidget(widget, 1 if widget is self.find else 0)
        self.find_bar.hide()
        self.find.textChanged.connect(lambda: self._look_for(0))
        self.find.returnPressed.connect(lambda: self._step_match(1))

        self.key_box = self._make_key()
        self.key_box.hide()
        status = QFrame(objectName="macroStatus")
        line = QHBoxLayout(status)
        line.setContentsMargins(10, 3, 10, 3)
        self.position, self.count, self.state = QLabel(), QLabel(objectName="matched"), QLabel()
        for widget in (self.position, None, self.count, None, self.state):
            line.addStretch() if widget is None else line.addWidget(widget)
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        for widget in (self.find_bar, edit, self.key_box, status):
            column.addWidget(widget, 1 if widget is edit else 0)
        self.stack = QStackedWidget()
        self.stack.addWidget(page)
        self.stack.addWidget(self.hint)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(bar)
        column.addWidget(self.stack, 1)

        for keys, run in (("Ctrl+/", lambda: edit.comment(True)), ("Ctrl+Shift+/", lambda: edit.comment(False)),
                          ("Ctrl+Shift+O", self.import_macro), ("F3", lambda: self._step_match(1)),
                          ("Shift+F3", lambda: self._step_match(-1)), ("Esc", self._escape)):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(run)
        edit.textChanged.connect(self._typed)
        edit.cursorPositionChanged.connect(self._show_position)
        edit.left.connect(self.finish_typing)
        for signal in (self.workspace.selection_changed, self.workspace.projects_changed, self.workspace.project_changed):
            signal.connect(self.refresh)
        self.refresh()

    # Text to and from the design

    @property
    def design(self) -> Design | None:
        node = self.workspace.node
        return node if isinstance(node, Design) and node.holds_plants else None

    def _typed(self) -> None:
        # Coloring the text also counts as a change to it
        if not self._loading and self._design_id and self.edit.toPlainText() != self._stored():
            self._check.start()
            self._step.start()

    def _stored(self) -> str | None:
        """The text in the design that is shown. None if the design is gone."""
        try:
            return self._document.project.find(self._design_id).macro
        except (KeyError, AttributeError):
            return None

    def _pass_on(self) -> None:
        self._check.stop()
        stored, text = self._stored(), self.edit.toPlainText()
        if stored is not None and text != stored:
            self._document.set_macro(self._design_id, text)

    def _end_step(self) -> None:
        self._step.stop()
        if self._document:
            self._document.end_merge()

    def finish_typing(self) -> None:
        """Pass on anything still being typed, as an undo step of its own."""
        if self._check.isActive() or self._step.isActive():
            self._pass_on()
            self._end_step()

    def refresh(self, *_) -> None:
        document, design = self.workspace.document, self.design
        if (document, design and design.id) != (self._document, self._design_id):
            self.finish_typing()        # belongs to the design that was shown before
            self._document, self._design_id = document, design and design.id
            self.close_find()
        why = "" if design else ("This design type has no plants." if isinstance(self.workspace.node, Design) else
                                 "Select a design to enter plant commands.")
        self.hint.setText(why)
        self.stack.setCurrentIndex(1 if why else 0)
        fixed = document is not None and document.read_only
        for made in (*self._live, *self._changing):
            made.setEnabled(design is not None and not (fixed and made in self._changing))
        self.edit.setReadOnly(fixed)
        self.undo.setEnabled(bool(design) and document.undo_label == "Edit Macro")
        self.redo.setEnabled(bool(design) and document.redo_label == "Edit Macro")
        if design is None:
            return
        if self.edit.toPlainText() != design.macro and not self._check.isActive():
            self._load(design.macro)
        self._show_results()

    def _load(self, text: str) -> None:
        self._loading = True
        cursor = self.edit.textCursor()
        at = min(cursor.position(), len(text))
        self.edit.setPlainText(text)
        cursor = self.edit.textCursor()
        cursor.setPosition(at)
        self.edit.setTextCursor(cursor)
        self.edit.popup.hide()
        self._loading = False

    def _show_results(self) -> None:
        planner, design = self.plans.planner, self.design
        selection = planner.selection(self.workspace.document.project, design) if planner else None
        result = selection.macro if selection else MacroResult()
        lines, marks = design.macro.split("\n"), self.edit.highlighter
        if (marks.checked, marks.result) != (lines, result):
            marks.checked, marks.result = lines, result
            self._loading = True
            marks.rehighlight()
            self._loading = False
        self._show_or_hide()
        n = len(result.resolved)
        self.count.setText(f"{n} plant{'s' * (n != 1)} matched")
        errors = sum(d.severity is Severity.ERROR for d in result.diagnostics)
        warnings = len(result.diagnostics) - errors
        kind, number = ("error", errors) if errors else ("warning", warnings)
        color = WARNING if errors else CAUTION if warnings else COMMENT
        text = f"{number} {kind}{'s' * (number > 1)}" if number else "Valid"
        self.state.setText(f"{text} <span style='color:{color}'>●</span>")
        self._show_position()

    def _show_position(self) -> None:
        cursor = self.edit.textCursor()
        self.position.setText(f"Line {cursor.blockNumber() + 1}, Col {cursor.positionInBlock() + 1}")

    def _offers(self, line: str, column: int) -> list[Offer]:
        planner = self.plans.planner
        if not planner or not self.design:
            return []
        listed = planner.selection(self.workspace.document.project, self.design).macro.resolved
        return offers(line, column, planner.names, planner.db.plants, listed)

    # Buttons

    def _history(self, what: str) -> None:
        self.finish_typing()
        if getattr(self._document, f"{what}_label") == "Edit Macro":
            getattr(self._document, what)()

    def validate(self) -> None:
        """Say how many problems there are, and go to the first."""
        if not self.design:
            return
        self.finish_typing()
        result = self.edit.highlighter.result
        matched = f"{len(result.resolved)} plants match."
        if not result.diagnostics:
            QMessageBox.information(self, "Validate", f"No problems found. {matched}")
            return
        first = result.diagnostics[0]
        cursor = QTextCursor(self.edit.document().findBlockByNumber(first.line - 1))
        cursor.setPosition(cursor.position() + first.start)
        self.edit.setTextCursor(cursor)
        QMessageBox.warning(self, "Validate", "\n".join(f"Line {d.line}: {d.message}" for d in result.diagnostics[:10])
                            + (f"\n... and {len(result.diagnostics) - 10} more." if len(result.diagnostics) > 10 else "")
                            + f"\n\n{matched}")
        self.edit.setFocus()

    def clear_all(self) -> None:
        buttons = QMessageBox.StandardButton
        if self.edit.toPlainText() and QMessageBox.question(
                self, "Clear All", "Clear all macro commands?", buttons.Yes | buttons.Cancel) == buttons.Yes:
            self.finish_typing()
            self._document.set_macro(self._design_id, "")
            self._document.end_merge()

    def _insert(self, insert, text: str) -> None:
        """As an undo step of its own."""
        self.finish_typing()
        self._end_step()
        insert(text)
        self._pass_on()
        self._end_step()
        self.edit.setFocus()

    def templates_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for title, examples in TEMPLATES.items():
            menu.addSection(title)
            for example in examples:
                menu.addAction(example, lambda e=example: self._insert(self.edit.insert_line, e))
        return menu

    def show_templates(self) -> None:
        self.templates_menu().popup(self.templates.mapToGlobal(self.templates.rect().bottomLeft()))

    def _folder(self) -> Path:
        path = self._document.path
        return path.parent if path else Path(self.workspace.preferences.now.save_folder or Path.home() / "Documents")

    def import_macro(self) -> None:
        if not self.design or self.edit.isReadOnly():
            return
        chosen, _ = QFileDialog.getOpenFileName(self, "Import Macro", str(self._folder()), MACRO_FILES)
        if chosen:
            try:
                text = read_macro(Path(chosen))
            except ExchangeError as error:
                QMessageBox.warning(self, "Import Macro", str(error))
            else:
                self._insert(self.edit.insert_lines, text)

    def export_macro(self) -> None:
        """Only whole lines are saved, so part of a line counts as all of it."""
        self.finish_typing()
        lines, text = self.edit._lines(), self.edit.toPlainText()
        if self.edit.textCursor().hasSelection():
            text = "\n".join(text.split("\n")[lines.start:lines.stop])
        if not text.strip():
            QMessageBox.information(self, "Export Macro", "There are no commands to save.")
            return
        path = self._ask_where("Export Macro", f"{file_name(self.design.name)}.rgmacro", MACRO_FILES)
        if path:
            path = path if path.suffix.lower() == ".rgmacro" else path.with_name(f"{path.name}.rgmacro")
            self._save("Export Macro", path, lambda: write_macro(path, text))

    def export_database(self) -> None:
        planner = self.plans.planner
        self.finish_typing()
        if not planner:
            return
        matched, everything = planner.selection(self._document.project, self.design).macro.resolved, frozenset(planner.db.plants)
        plants = self.ask_which(matched, everything)
        if not plants:
            return
        name = "All My Plants" if plants == everything else f"{file_name(self.design.name)} Plants"
        path = self._ask_where("Export Database: a New Folder", name, "")
        if path and path.exists():
            QMessageBox.warning(self, "Export Database", f"'{path.name}' already exists. Choose a new name for the database's folder.")
        elif path and self._save("Export Database", path, lambda: export_database(planner.db, plants, path)):
            QMessageBox.information(self, "Export Database", f"The {len(plants)} {'' if plants == everything else 'matched '}plants are now in a plant database of their own, "
                                    f"the folder '{path.name}'. To use it, choose it with Browse... in a project's properties.")

    def ask_which(self, matched: frozenset[str], everything: frozenset[str]) -> frozenset[str]:
        """Which plants to save. None of them if the user cancels."""
        box = QMessageBox(QMessageBox.Icon.Question, "Export Database", "Which plants should the new database have?",
                          QMessageBox.StandardButton.Cancel, self)
        box.setInformativeText("Your own plants and changes are included.\n\n"
                               "All Plants makes a complete copy of the database you use now. "
                               "Matched Plants has only those that this design offers.")
        choices = {}
        for plants, label in ((matched, "Matched Plants"), (everything, "All Plants")):
            if plants:
                choices[box.addButton(f"{label} ({len(plants):,})", QMessageBox.ButtonRole.AcceptRole)] = plants
        box.exec()
        return next((plants for button, plants in choices.items() if button is box.clickedButton()), frozenset())

    def _ask_where(self, title: str, name: str, kinds: str) -> Path | None:
        chosen, _ = QFileDialog.getSaveFileName(self, title, str(self._folder() / name), kinds)
        return Path(chosen) if chosen else None

    def _save(self, title: str, path: Path, save) -> bool:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        problem = ""
        try:
            save()
        except OSError as error:
            problem = error.strerror or str(error)
        finally:
            QApplication.restoreOverrideCursor()
        if problem:
            QMessageBox.warning(self, title, f"'{path.name}' could not be saved: {problem}.")
        return not problem

    def _show_or_hide(self) -> None:
        self.edit.hide_superseded(self.overridden.isChecked())

    def _toggle_key(self) -> None:
        self.key_box.setVisible(self.key.isChecked())

    @staticmethod
    def _make_key() -> QFrame:
        box = QFrame(objectName="key")
        grid = QGridLayout(box)
        grid.setContentsMargins(12, 8, 12, 8)
        grid.setVerticalSpacing(3)
        wavy = "text-decoration: underline; color: {}"
        for i, (style, sample, meaning) in enumerate((
                (f"color:{INCLUDE}; font-weight:600", "include, add", "Puts plants back"),
                (f"color:{EXCLUDE}; font-weight:600", "exclude, remove", "Takes plants out"),
                (f"color:{INCLUDE}; font-weight:600", "introduce", "Lets in non-locals"),
                (f"color:{INCLUDE}; font-weight:600", "allow", "Ignores conditions"),
                (f"color:{WEIGHT}; font-weight:600", "weight 2x", "Share of the plants"),
                (f"color:{COUNT}; font-weight:600", "count 5", "Exact number"),
                (f"color:{WEIGHT}; font-weight:600", "spacing 1.2x", "Room for each plant"),
                (f"color:{PLANT}", "little bluestem", "Plant name"),
                (f"color:{QUALIFIER}", "genus=", "Where to look"),
                (f"color:{WILDCARD}; font-weight:600", "* ?", "Any letters, any letter"),
                (f"color:{COMMENT}; font-style:italic", "# note", "Comment, ignored"),
                (f"color:{DIMMED}; text-decoration:line-through", "overridden", "A later line wins"),
                (wavy.format(WARNING), "red wavy line", "Error"),
                (wavy.format(CAUTION), "yellow wavy line", "Warning"))):
            grid.addWidget(QLabel(f"<span style='{style}'>{sample}</span> &nbsp;{meaning}"), i % 7, i // 7)
        return box

    # Finding

    def open_find(self) -> None:
        if self.design:
            self.find_bar.show()
            self.find.setFocus()
            self.find.selectAll()

    def _escape(self) -> None:
        if self.edit.popup.isVisible():
            self.edit.popup.hide()
        else:
            self.close_find()

    def close_find(self) -> None:
        self.find.clear()
        if self.find.hasFocus():
            self.edit.setFocus()
        self.find_bar.hide()

    def _look_for(self, step: int) -> None:
        text, edit = self.find.text(), self.edit
        cursor, edit.found = QTextCursor(edit.document()), []
        while text and not (cursor := edit.document().find(text, cursor)).isNull():
            edit.found.append(cursor)
        n = len(edit.found)
        edit.current_found = (edit.current_found + step) % n if n and step else 0 if n else -1
        self.matches.setText(f"Match {edit.current_found + 1} of {n}" if n else "No matches" if text else "")
        for made in (self.previous, self.next):
            made.setEnabled(n > 0)
        edit.mark()
        if n:
            at = QTextCursor(edit.document())
            at.setPosition(edit.found[edit.current_found].selectionStart())
            edit.setTextCursor(at)

    def _step_match(self, step: int) -> None:
        if self.find.text():
            self._look_for(step)
