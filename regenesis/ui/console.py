"""The Console Panel. Its Console tab takes typed commands, its Log tab lists what needs
attention in the open project, and its Summary tab lists the beds."""

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QStackedWidget, QTabBar, QVBoxLayout, QWidget

from regenesis.core.messages import Message, design_messages, overlaps
from regenesis.core.project import Design
from regenesis.ui.canvas import Canvas
from regenesis.ui.command_line import CommandLine
from regenesis.ui.fields import set_look
from regenesis.ui.plans import Plans
from regenesis.ui.summary import SummaryTable

CONSOLE, LOG, SUMMARY = range(3)
COLORS = {"error": "#b00020", "warning": "#a86a00", "info": "#555555"}


class ConsolePanel(QWidget):
    error_raised = Signal()

    def __init__(self, plans: Plans, canvas: Canvas):
        super().__init__()
        self.plans, self.workspace = plans, plans.workspace
        self._shown: dict[tuple[str, Message], QListWidgetItem] = {}    # by design
        self._unseen: set[tuple[str, Message]] = set()      # came up while another tab was open
        self._document = None
        self.tabs = QTabBar(objectName="consoleTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setElideMode(Qt.TextElideMode.ElideNone)
        bar = QFrame(objectName="consoleBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(6, 0, 6, 0)
        row.addWidget(self.tabs)
        row.addStretch()
        for title in ("Console", "Log", "Summary"):
            self.tabs.addTab(title)
        self.log = QListWidget(objectName="log")
        self.log.setFrameShape(QFrame.Shape.NoFrame)
        self.log.setWordWrap(True)
        self.log.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.log.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.log.itemClicked.connect(self._go_to)
        self.commands, self.summary = CommandLine(canvas), SummaryTable(plans)
        self.stack = QStackedWidget()
        for widget in (self.commands, self.log, self.summary):
            self.stack.addWidget(widget)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(bar)
        column.addWidget(self.stack, 1)
        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        self.tabs.currentChanged.connect(self._call_attention)
        self.tabs.setCurrentIndex(LOG)
        self.tabs.tabBarClicked.connect(lambda i: i == CONSOLE and QTimer.singleShot(0, self.commands.input.setFocus))
        for signal in (self.workspace.project_changed, self.workspace.projects_changed, self.workspace.selection_changed,
                       plans.changed):
            signal.connect(self.refresh)
        self.refresh()

    def refresh(self, *_) -> None:
        """Add what is new and take away what no longer applies."""
        self.summary.refresh()
        document, planner = self.workspace.document, self.plans.planner
        if document is not self._document:
            self._document = document
            self._shown.clear()
            self.log.clear()
        now: dict[tuple[str, Message], None] = {}
        for node, _ in document.project.walk() if planner else ():
            if isinstance(node, Design) and node.holds_plants:
                plan = planner.known(document.project, node)
                now |= dict.fromkeys((node.id, m) for m in design_messages(
                    node.name, planner.selection(document.project, node), plan))
                if plan is None:        # keep what was said about its plants until they are placed again
                    now |= dict.fromkeys(k for k in self._shown if k[0] == node.id and k[1].about_places)
        if planner and document:
            project = document.project
            if document.news is None:       # the first time it is shown
                document.news = self.workspace.databases.news(project)
            now |= dict.fromkeys((project.id, Message("warning" if matters else "info", f"{text} Saving the project clears this message."))
                                 for matters, text in document.news)
            now |= dict.fromkeys((o.bed.id, o.message) for o in overlaps(
                project, lambda bed: bool(planner.selection(project, bed).chosen)))
        for key in [k for k in self._shown if k not in now]:
            self.log.takeItem(self.log.row(self._shown.pop(key)))
        new = [key for key in now if key not in self._shown]
        for node_id, message in new:
            item = QListWidgetItem(f"{datetime.now():%H:%M:%S}  {message.text}")
            item.setForeground(QColor(COLORS[message.kind]))
            item.setData(Qt.ItemDataRole.UserRole, node_id)
            item.setToolTip("" if node_id == document.project.id else "Click to go to this design.")
            self.log.addItem(item)
            self._shown[node_id, message] = item
        if new:
            self.log.scrollToBottom()
        issues = sum(m.kind != "info" for _, m in self._shown)
        self.tabs.setTabText(LOG, f"Log ({issues})" if issues else "Log")
        # Someone typing a command is not interrupted; the number on the tab still tells of the error
        if any(m.kind == "error" for _, m in new) and not self.commands.input.hasFocus():
            self.tabs.setCurrentIndex(LOG)
            self.error_raised.emit()
        self._unseen = {k for k in self._unseen | set(new) if k in self._shown and k[1].kind != "info"}
        self._call_attention()

    def _call_attention(self, *_) -> None:
        """Color the Log tab while it has errors or warnings that came up since it was last open."""
        if self.tabs.currentIndex() == LOG:
            self._unseen.clear()
        kinds = {m.kind for _, m in self._unseen}
        set_look(self.tabs, "alert", "error" if "error" in kinds else "warning" if kinds else "")
        self.tabs.updateGeometry()      # the open tab is bold and the Log may have a number; without this the last name is cut off

    def _go_to(self, item: QListWidgetItem) -> None:
        self.workspace.select(self.workspace.document, item.data(Qt.ItemDataRole.UserRole))
