"""What is open: the projects, the selected node and the clipboard. All panels share it."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from regenesis.core import locks
from regenesis.core.databases import Databases
from regenesis.core.document import Document
from regenesis.core.project import FEET_PER_METER, Design, Node, Project, new_id
from regenesis.core.recovery import Copy, Recovery, remove
from regenesis.ui.preferences import Preferences


class Clipboard:
    """The region or design that was cut or copied. All windows share it."""

    def __init__(self):
        self.node: Node | None = None


class Workspace(QObject):
    projects_changed = Signal()             # a project was opened or closed
    project_changed = Signal(object)        # the Document that was edited
    selection_changed = Signal()

    def __init__(self, databases: Databases, preferences: Preferences, clipboard: Clipboard | None = None):
        super().__init__()
        self.databases, self.preferences = databases, preferences
        preferences.changed.connect(self.projects_changed)      # everything that is shown may look different
        self.documents: list[Document] = []
        self.document: Document | None = None       # the project the selected node belongs to
        self.selected_id: str | None = None
        self.shared_clipboard = clipboard or Clipboard()
        self.window_id = new_id()
        self.recovery = Recovery(preferences.storage.folder / "recovery", self.window_id)
        locks.open_windows.add(self.window_id)

    @property
    def clipboard(self) -> Node | None:
        return self.shared_clipboard.node

    @clipboard.setter
    def clipboard(self, node: Node | None) -> None:
        self.shared_clipboard.node = node

    @property
    def node(self) -> Project | Node | None:
        """The selected node as it is now."""
        return self.document.project.find(self.selected_id) if self.document else None

    @property
    def container_id(self) -> str | None:
        """Where a new node goes: the selected project or region, or the one holding the selected design."""
        node = self.node
        if isinstance(node, Design):
            return self.document.project.parent(node.id).id
        return node.id if node else None

    def select(self, document: Document | None, node_id: str | None = None) -> None:
        """Select a node, or the project itself if no node is given."""
        node_id = (node_id or document.project.id) if document else None
        if (document, node_id) != (self.document, self.selected_id):
            self.document, self.selected_id = document, node_id
            self.selection_changed.emit()

    def add(self, document: Document) -> None:
        self.documents.append(document)
        document.on_change = lambda: self._changed(document)
        self.projects_changed.emit()
        selected = document.ui_state.get("selected")
        self.select(document, selected if selected in _ids(document) else None)

    def new_project(self) -> Document:
        taken, name, number = {d.project.name for d in self.documents}, "Untitled Project", 2
        while name in taken:
            name, number = f"Untitled Project {number}", number + 1
        use = self.preferences.now
        size = {"width": 18 * FEET_PER_METER, "height": 12 * FEET_PER_METER} if use.metric else {}
        project = Project(name=name, metric=use.metric, kilometers=use.metric, defaults=dict(use.defaults), **size)
        planner = self.databases.planner(project) if use.lat is not None and use.lng is not None else None
        if planner:
            home = planner.db.home_county(use.lat, use.lng)
            project = replace(project, lat=use.lat, lng=use.lng, home_county=home and home.key)
        document = Document(project)
        self.add(document)
        return document

    def find(self, path: Path) -> Document | None:
        """The project from that file, if it is open here."""
        return next((d for d in self.documents if d.path and d.path.resolve() == Path(path).resolve()), None)

    def open(self, path: Path, read_only: bool = False, copy: Copy | None = None) -> Document:
        """Open a project, or select it if it is open already. copy has changes to bring back. Raises ProjectFileError."""
        if document := self.find(path):
            self.select(document)
            return document
        document = Document.open(path)
        document.read_only = read_only or not locks.take(path, self.window_id)
        if copy and not document.read_only:
            document.recover(copy.project)
        self.add(document)
        if copy and not document.read_only:
            self.recovery.keep(document)
            remove(copy.file)
        return document

    def save(self, document: Document, path: Path | None = None) -> None:
        if document is self.document:
            document.ui_state["selected"] = self.selected_id
        old = document.path
        document.save(path, self.databases.own_plants_in(document.project))
        self.recovery.drop(document)
        if old != document.path or document.read_only:
            if old and not document.read_only:
                locks.release(old, self.window_id)
            document.read_only = False
            locks.take(document.path, self.window_id)
        self.project_changed.emit(document)

    def close(self, document: Document) -> None:
        """Close without asking. The caller deals with unsaved changes first."""
        self.let_go(document)
        at = self.documents.index(document)
        self.documents.remove(document)
        if document is self.document:
            left = self.documents[min(at, len(self.documents) - 1)] if self.documents else None
            self.select(left)
        self.projects_changed.emit()

    def let_go(self, document: Document) -> None:
        """Give up the lock, and the copy of unsaved work."""
        self.recovery.drop(document)
        if document.path and not document.read_only:
            locks.release(document.path, self.window_id)

    def keep_copies(self) -> None:
        """Copy unsaved work, in case ReGenesis stops unexpectedly."""
        for document in self.documents:
            self.recovery.keep(document)

    def _changed(self, document: Document) -> None:
        # If the selected node is gone, select the project
        if document is self.document and self.selected_id not in _ids(document):
            self.selected_id = document.project.id
            self.project_changed.emit(document)
            self.selection_changed.emit()
        else:
            self.project_changed.emit(document)


def _ids(document: Document) -> set[str]:
    return {document.project.id, *(node.id for node, _ in document.project.walk())}
