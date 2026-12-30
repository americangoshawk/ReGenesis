"""The canvas panel, which switches between the Design Editor and the Bloom Movie."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from regenesis.ui.bloom_viewer import BloomBar
from regenesis.ui.canvas import Canvas
from regenesis.ui.plans import Plans
from regenesis.ui.workspace import Workspace


class CanvasPanel(QWidget):
    """The canvas under its toolbar, with the Bloom Movie's controls below it."""
    mode_changed = Signal()

    def __init__(self, workspace: Workspace, plans: Plans):
        super().__init__()
        self.canvas = canvas = Canvas(workspace, plans)
        bar = QFrame(objectName="toolbar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 4)
        row.setSpacing(4)

        def button(text, tip, run, checkable=False):
            made = QPushButton(text, checkable=checkable)
            made.setToolTip(tip)
            made.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            made.clicked.connect(lambda: run())
            row.addWidget(made)
            return made
        self.editor = button("Edit", "", lambda: self.show_viewer(False), True)
        self.viewer = button("Movie", "", lambda: self.show_viewer(True), True)
        self.flowers = button("Flowers", "", lambda: canvas.toggle("flowers"), True)
        # The buttons before the line choose what the canvas shows, and work in both views
        self.divider = QFrame(objectName="divider")
        self.divider.setFixedSize(1, 18)
        row.addSpacing(4)
        row.addWidget(self.divider)
        row.addSpacing(4)
        self.grid = button("Grid", "Show the grid and snap to it.", lambda: canvas.toggle("grid"), True)
        self.origin = button("Origin", "Show the origin, the center of the project.", lambda: canvas.toggle("origin"), True)
        self.reset = button("Reset Polygon", "Go back to the starting shape.", canvas.reset_shape)
        self.delete = button("Delete Vertex", "Delete the selected vertex. The Delete key does the same.", canvas.delete_vertex)
        row.addStretch()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(bar)
        column.addWidget(canvas, 1)
        self.blooms = BloomBar(canvas)
        column.addWidget(self.blooms)
        canvas.changed.connect(self._update)
        self.show_keys("", "")
        self._update()

    def show_keys(self, editor: str, viewer: str) -> None:
        """The keys that do the same as the first two buttons, which the user can change."""
        for button, text, keys in ((self.editor, "Design Editor: draw and change regions and designs.", editor),
                                   (self.viewer, "Bloom Movie: watch what blooms through the season.", viewer)):
            button.setToolTip(f"{text} Key: {keys}" if keys else text)

    def show_viewer(self, on: bool) -> None:
        """Switch between the Bloom Movie and the Design Editor."""
        if on != self.canvas.viewing:
            self.blooms.open() if on else self.blooms.close_viewer()
            self.mode_changed.emit()
        self._update()

    def _update(self) -> None:
        canvas = self.canvas
        self.editor.setChecked(not canvas.viewing)
        self.viewer.setChecked(canvas.viewing)
        for button, on in ((self.grid, canvas.grid), (self.origin, canvas.origin)):
            button.setChecked(on)
            button.setEnabled(canvas.project is not None and not canvas.viewing)
        self.flowers.setChecked(canvas.flowers)
        self.flowers.setEnabled(canvas.project is not None)
        self.flowers.setToolTip("Show flower symbols instead of circles. Zoom in to see them." if canvas.viewing else
                                "Show every plant as its flower, whatever the season. Zoom in to see them.")
        self.reset.setEnabled(canvas.active is not None)
        self.delete.setEnabled(canvas.can_delete_vertex)
