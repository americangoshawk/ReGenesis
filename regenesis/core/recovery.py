"""Copies of unsaved work, kept in case ReGenesis stops unexpectedly."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from regenesis.core.document import Document
from regenesis.core.locks import is_active, owner
from regenesis.core.project import Project
from regenesis.core.project_file import ProjectFileError, read_project, write_project

NOTE = "recovery"       # what is added to a copy's ui_state


@dataclass(frozen=True)
class Copy:
    file: Path
    project: Project
    ui_state: dict
    path: Path | None       # the project's own file, if it had one
    time: datetime


class Recovery:
    """The copies made by one window."""

    def __init__(self, folder: Path, window_id: str):
        self.folder, self.window_id = Path(folder), window_id
        self._kept: dict[str, Project] = {}     # as last copied, by project ID

    def _file(self, document: Document) -> Path:
        return self.folder / f"{self.window_id}-{document.project.id}.rgp"

    def keep(self, document: Document) -> None:
        """Copy a project if it has changed since the last time. One without unsaved changes needs no copy."""
        project = document.project
        if not document.modified:
            self.drop(document)
        elif self._kept.get(project.id) is not project:
            note = owner(self.window_id) | {"path": str(document.path) if document.path else None}
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                write_project(self._file(document), project, {**document.ui_state, NOTE: note})
            except OSError:
                return
            self._kept[project.id] = project

    def drop(self, document: Document) -> None:
        if self._kept.pop(document.project.id, None):
            remove(self._file(document))


def left_behind(folder: Path) -> list[Copy]:
    """Copies whose window is gone, newest first."""
    copies = []
    for file in Path(folder).glob("*.rgp"):
        try:
            project, state = read_project(file)
            note = state.pop(NOTE)
            if not is_active(note):
                copies.append(Copy(file, project, state, Path(note["path"]) if note["path"] else None,
                                   datetime.fromtimestamp(file.stat().st_mtime)))
        except (ProjectFileError, OSError, KeyError, TypeError):
            continue
    return sorted(copies, key=lambda c: c.time, reverse=True)


def remove(file: Path) -> None:
    try:
        Path(file).unlink()
    except OSError:
        pass
