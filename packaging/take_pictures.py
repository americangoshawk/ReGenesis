"""Takes pictures of ReGenesis with the garden of the manual, to see how it looks on another system.

    python packaging/take_pictures.py <folder with a plant database> <folder for the pictures>
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from regenesis.core.storage import Storage  # noqa: E402
from regenesis.ui.app import App, prepare  # noqa: E402
from regenesis.ui.main_window import MainWindow  # noqa: E402

plants, out = (Path(a).resolve() for a in sys.argv[1:])
out.mkdir(parents=True, exist_ok=True)
app = App(sys.argv[:1])
prepare(app)
storage = Storage(Path(tempfile.mkdtemp()))
storage.write("settings", {"database": str(plants)})
window = MainWindow(storage)
window.show()
window.resize(1440, 900)


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def settle():
    wait(500)
    while window.plans.busy:
        wait(20)
    wait(300)


def picture(widget, name):
    widget.grab().save(str(out / f"{name}.png"))
    print(name, widget.width(), widget.height())


def picture_of(opener, name):
    def take():
        dialog = QApplication.activeModalWidget() or next(w for w in app.topLevelWidgets() if w.isVisible() and w.isWindow() and w is not window)
        picture(dialog, name)
        dialog.close()
    QTimer.singleShot(900, take)
    opener()
    wait(1100)


settle()
if not list(window.workspace.documents):
    window.new_project()
settle()
document, db = window.workspace.document, window.plans.planner.db
document.rename(document.project.id, "My Garden")
document.set_location(43.07, -89.40, db)
document.set_size(40, 30)
window.actions_by_name["new_design"].trigger()
settle()
bed = window.workspace.node.id
document.rename(bed, "Sunny Bed")
document.set_corners(bed, ((-8, -4), (8, -4), (8, 4), (-8, 4)))
document.set_property(bed, "max_height_ft", 4.0)
document.set_macro(bed, "count little bluestem 5\nweight butterfly milkweed 2x\nweight purple prairie clover 1x\n"
                        "weight prairie blazing star 1x\nweight stiff goldenrod 1x\nweight smooth blue aster 1x\nexclud sedge")
if not window.canvas.flowers:
    window.canvas.toggle("flowers")
window.canvas.fit_selected()
settle()
picture(window, "window")
window.canvas_panel.show_viewer(True)
settle()
picture(window, "movie")
window.canvas_panel.show_viewer(False)
for name in ("help", "file", "project", "edit", "view"):
    menu = next((a.menu() for a in window.menuBar().actions() if a.menu() and a.text().replace("&", "").lower() == name), None)
    if menu:
        menu.popup(window.mapToGlobal(window.rect().center()))
        wait(250)
        picture(menu, f"menu-{name}")
        menu.close()
picture_of(window.show_settings, "preferences")
picture_of(window.add_plant, "add-plant")
document.path or window.workspace.documents.clear()
window.close()
