"""The Projects panel: every open project as a tree."""

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPolygonF
from PySide6.QtWidgets import (QAbstractItemDelegate, QAbstractItemView, QLabel, QLineEdit, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from regenesis.core.document import Document
from regenesis.core.project import Design, Project, Region
from regenesis.ui.icons import node_icon
from regenesis.ui.style import ACCENT, LEFT_OUT, PANEL, TEXT
from regenesis.ui.workspace import Workspace

NODE = Qt.ItemDataRole.UserRole


class ProjectTree(QTreeWidget):
    """Shows the workspace and sends edits to it. menu_wanted asks for a context menu at a screen position."""

    menu_wanted = Signal(object)

    def __init__(self, workspace: Workspace):
        super().__init__()
        self.workspace = workspace
        self._items: dict[tuple[int, str], QTreeWidgetItem] = {}
        self._filling = False
        self._typed: tuple[Document, str, str] | None = None        # a new name not yet passed on
        self.setHeaderHidden(True)
        self.setIndentation(18)
        self.setAnimated(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setExpandsOnDoubleClick(False)
        self.setAccessibleName("Projects")

        self.hint = QLabel("No project is open.\n\nChoose Project > New Project\nor File > Open.", self, objectName="hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        QVBoxLayout(self.viewport()).addWidget(self.hint)

        workspace.projects_changed.connect(self.refresh)
        workspace.project_changed.connect(self.refresh)
        workspace.selection_changed.connect(self._show_selection)
        self.currentItemChanged.connect(self._selected)
        self.itemChanged.connect(self._renamed)
        self.itemDoubleClicked.connect(lambda item, _: self.editItem(item))
        self.refresh()

    # Showing the workspace

    def refresh(self) -> None:
        """Rebuild the tree, keeping what was collapsed and the scroll position."""
        collapsed = {key for key, item in self._items.items() if item.childCount() and not item.isExpanded()}
        scroll = self.verticalScrollBar().value()
        self._filling = True
        self.clear()
        self._items = {}
        for document in self.workspace.documents:
            self._add(self.invisibleRootItem(), document, document.project, True)
        for key, item in self._items.items():
            item.setExpanded(key not in collapsed)
        self._filling = False
        self.hint.setVisible(not self.workspace.documents)
        self._show_selection()
        self.verticalScrollBar().setValue(scroll)

    def _add(self, parent: QTreeWidgetItem, document: Document, node, included: bool) -> None:
        item = QTreeWidgetItem(parent, [node.name])
        item.setData(0, NODE, (document, node.id))
        flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable
        if isinstance(node, Project):
            font = QFont(self.font())
            font.setBold(True)
            item.setFont(0, font)
        else:
            included = included and node.included
            flags |= Qt.ItemFlag.ItemIsDragEnabled
        if not isinstance(node, Design):
            flags |= Qt.ItemFlag.ItemIsDropEnabled
        if document.read_only:
            flags &= ~(Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
        item.setFlags(flags)
        item.setIcon(0, node_icon(getattr(node, "design_type", type(node).__name__), included))
        if not included:
            item.setForeground(0, QColor(LEFT_OUT))
            item.setToolTip(0, "Not included in the project: left out of plant lists, totals and exports")
        self._items[id(document), node.id] = item
        for child in getattr(node, "children", ()):
            self._add(item, document, child, included)

    def item_for(self, document: Document, node_id: str) -> QTreeWidgetItem:
        return self._items[id(document), node_id]

    def _show_selection(self) -> None:
        w = self.workspace
        item = self._items.get((id(w.document), w.selected_id))
        self._filling = True
        self.setCurrentItem(item)
        self._filling = False
        if item:
            self.scrollToItem(item)

    # What the user does

    def _selected(self, item: QTreeWidgetItem | None) -> None:
        if item and not self._filling:
            self.workspace.select(*item.data(0, NODE))

    def rename_selected(self) -> None:
        if item := self.currentItem():
            self.setFocus()
            self.editItem(item)

    def _renamed(self, item: QTreeWidgetItem) -> None:
        if self._filling:
            return
        # Renaming rebuilds the tree, which is not safe until Qt has finished with the text field
        self._typed = (*item.data(0, NODE), item.text(0))
        QTimer.singleShot(0, self._pass_on_name)

    def _pass_on_name(self) -> None:
        if self._typed:
            (document, node_id, name), self._typed = self._typed, None
            document.rename(node_id, name)
            self.refresh()      # an empty name is ignored, so show the old one again

    @property
    def name_field(self) -> QLineEdit | None:
        """The text field, while a name is being typed. (Closed ones linger, hidden, for a moment.)"""
        return next((f for f in self.viewport().findChildren(QLineEdit) if f.isVisible()), None)

    def finish_typing(self) -> None:
        """Accept a name that is still being typed, for example before saving."""
        if field := self.name_field:
            self.commitData(field)
            self.closeEditor(field, QAbstractItemDelegate.EndEditHint.NoHint)
        self._pass_on_name()

    def contextMenuEvent(self, event) -> None:
        """A right-click selects the node first, so the menu acts on the highlighted one."""
        if event.reason() == event.Reason.Keyboard:
            item = self.currentItem()
            position = self.viewport().mapToGlobal(self.visualItemRect(item).center()) if item else event.globalPos()
        else:
            item, position = self.itemAt(self.viewport().mapFromGlobal(event.globalPos())), event.globalPos()
        if item:
            self.setCurrentItem(item)
        self.menu_wanted.emit((position, item is not None))

    def keyPressEvent(self, event) -> None:
        item, key = self.currentItem(), event.key()
        if item and key == Qt.Key.Key_Right:
            if item.childCount() and not item.isExpanded():
                item.setExpanded(True)
            elif item.childCount():
                self.setCurrentItem(item.child(0))
        elif item and key == Qt.Key.Key_Left:
            if item.childCount() and item.isExpanded():
                item.setExpanded(False)
            elif item.parent():
                self.setCurrentItem(item.parent())
        elif item and key == Qt.Key.Key_Asterisk:
            self.expand_all(True)
        else:
            super().keyPressEvent(event)

    def expand_all(self, expanded: bool) -> None:
        """Expand or collapse the selected node and everything in it."""
        def visit(item):
            item.setExpanded(expanded)
            for i in range(item.childCount()):
                visit(item.child(i))
        if self.currentItem():
            visit(self.currentItem())

    # Drag and drop

    def drop_target(self, position) -> tuple[Document, str, int | None] | None:
        """Where the selected node would go if dropped here: project, new parent and place in it."""
        target = self.itemAt(position)
        source = self.workspace
        if target is None or isinstance(source.node, Project) or source.node is None:
            return None
        document, node_id = target.data(0, NODE)
        if document is not source.document:
            return None                     # between projects, copy and paste instead
        where, spot = self.dropIndicatorPosition(), QAbstractItemView.DropIndicatorPosition
        node, index = document.project.find(node_id), None
        if where in (spot.AboveItem, spot.BelowItem) and not isinstance(node, Project):
            below_open_region = where == spot.BelowItem and isinstance(node, Region) and node.children and target.isExpanded()
            if below_open_region:
                index = 0
            else:
                siblings = [c.id for c in document.project.parent(node_id).children if c.id != source.selected_id]
                if node_id == source.selected_id:
                    return None
                index = siblings.index(node_id) + (where == spot.BelowItem)
                node_id = document.project.parent(node_id).id
        elif isinstance(node, Design):
            return None
        if source.selected_id in [n.id for n in document.project.path(node_id)]:
            return None                     # a region cannot go inside itself
        return document, node_id, index

    def dragMoveEvent(self, event) -> None:
        super().dragMoveEvent(event)        # also works out dropIndicatorPosition
        if self.drop_target(event.position().toPoint()) is None:
            event.ignore()

    def dropEvent(self, event) -> None:
        target = self.drop_target(event.position().toPoint())
        event.setDropAction(Qt.DropAction.IgnoreAction)     # the tree is rebuilt from the project instead
        event.accept()
        self.setState(QAbstractItemView.State.NoState)
        if target:
            # Wait until Qt has finished the drag, because it may remove the dragged row itself
            QTimer.singleShot(0, lambda: self._move(self.workspace.selected_id, *target))

    def _move(self, node_id: str, document: Document, parent_id: str, index: int | None) -> None:
        document.move(node_id, parent_id, index)
        self.refresh()

    # Drawing

    def drawRow(self, painter: QPainter, option, index) -> None:
        if self.selectionModel().isSelected(index):
            self._highlight(painter, option.rect)
        super().drawRow(painter, option, index)

    def _highlight(self, painter: QPainter, rect: QRect) -> None:
        """A rounded bar across the whole row. Only the part inside rect is drawn."""
        painter.save()
        painter.setClipRect(rect)
        painter.fillRect(rect, QColor(PANEL))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ACCENT))
        painter.drawRoundedRect(QRectF(0, rect.top(), self.viewport().width(), rect.height()), 4, 4)
        painter.restore()

    def drawBranches(self, painter: QPainter, rect: QRect, index) -> None:
        item = self.itemFromIndex(index)
        if item.isSelected():
            self._highlight(painter, rect)      # over the Mac's own highlight, which is another blue
        if not item.childCount():
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#cfe2ff" if item.isSelected() else TEXT))
        x, y = rect.right() - self.indentation() / 2 + 1, rect.center().y() + .5
        shape = [(-3.5, -2), (3.5, -2), (0, 2.5)] if item.isExpanded() else [(-2, -3.5), (-2, 3.5), (2.5, 0)]
        painter.drawPolygon(QPolygonF([QPointF(x + dx, y + dy) for dx, dy in shape]))
        painter.restore()
