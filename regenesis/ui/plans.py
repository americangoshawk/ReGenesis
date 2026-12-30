"""Keeps the plants of the open project up to date. All panels that show plants use it."""

from PySide6.QtCore import QObject, QTimer, Signal

from regenesis.core.pipeline import BedPlan
from regenesis.core.planner import Planner
from regenesis.core.project import Design
from regenesis.ui.background import Background
from regenesis.ui.workspace import Workspace

PAUSE_MS = 120      # wait this long after an edit, in case another follows


class Plans(QObject):
    changed = Signal()      # the plan of one or more designs is new

    def __init__(self, workspace: Workspace):
        super().__init__()
        self.workspace = workspace
        self.background = Background(self)
        self._latest: dict[str, BedPlan] = {}       # by design; shown until a newer one is ready
        self._failed: list[Design] = []            # not tried again until something changes
        self._timer = QTimer(self, singleShot=True, interval=PAUSE_MS)
        self._timer.timeout.connect(self._next)
        workspace.project_changed.connect(self._look)
        workspace.selection_changed.connect(self._look)
        workspace.projects_changed.connect(self._look)

    @property
    def planner(self) -> Planner | None:
        document = self.workspace.document
        return self.workspace.databases.planner(document.project) if document else None

    def get(self, design: Design) -> BedPlan | None:
        """The design's plan, or the one before it while the new one is being worked out."""
        return self._known(design) or (self._latest.get(design.id) if design.holds_plants else None)

    def ready(self, designs) -> bool:
        """Whether the plans of these designs are up to date."""
        return all(self._known(d) for d in designs)

    def failed(self, designs) -> bool:
        """Whether something went wrong in working out one of these designs."""
        return any(d in self._failed for d in designs)

    @property
    def busy(self) -> bool:
        return self._timer.isActive() or self.background.busy

    def stop(self) -> None:
        self._timer.stop()
        self.background.stop()

    def _known(self, design: Design) -> BedPlan | None:
        planner = self.planner
        plan = planner.known(self.workspace.document.project, design) if planner else None
        if plan:
            self._latest[design.id] = plan
        return plan

    def _missing(self) -> list[Design]:
        """Designs still to do, the selected one first."""
        if not self.planner:
            return []
        designs = [n for n, _ in self.workspace.document.project.walk() if isinstance(n, Design) and n.holds_plants]
        return sorted((d for d in designs if d not in self._failed and not self._known(d)),
                      key=lambda d: d.id != self.workspace.selected_id)

    def _look(self, *_) -> None:
        self.stop()
        self._failed = []
        if self._missing():
            self._timer.start()

    def _next(self) -> None:
        missing = self._missing()
        if not missing:
            return
        planner, project, design = self.planner, self.workspace.document.project, missing[0]

        def done(plan):
            if plan is None:
                self._failed.append(design)
            self.changed.emit()
            self._next()
        self.background.run(lambda cancelled: planner.plan(project, design, cancelled), done)
