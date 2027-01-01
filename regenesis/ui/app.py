"""Creates the application and opens the main window."""

import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from regenesis import __version__
from regenesis.core.plants import load_plants
from regenesis.core.settings import read_settings
from regenesis.core.storage import Storage
from regenesis.ui.about import LICENSE, OTHER_LICENSES
from regenesis.ui.main_window import MainWindow
from regenesis.ui.splash import ICON, Splash
from regenesis.ui.style import stylesheet

QUESTION_MS = 300       # how often to look whether an open question has been answered


def prepare(app: QApplication) -> None:
    """Settings that apply to every window."""
    app.setApplicationName("ReGenesis")
    app.setApplicationVersion(__version__)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)       # the design has no dark version
    app.styleHints().setShowShortcutsInContextMenus(True)       # off by default on a Mac
    if sys.platform != "darwin":
        app.setStyle("Fusion")      # the check marks of the Windows 11 style are hard to see here
    app.setStyleSheet(stylesheet())
    if not (sys.platform == "darwin" and getattr(sys, "frozen", False)):       # a Mac app has its own, with a margin
        app.setWindowIcon(QIcon(str(ICON)))


class App(QApplication):
    def __init__(self, argv: list[str]):
        super().__init__(argv)
        self.started = False
        self._to_open: list[Path] = []
        self._last_used: MainWindow | None = None
        self.focusChanged.connect(self._note_window)

    def _note_window(self, old, new) -> None:
        if new and isinstance(new.window(), MainWindow):
            self._last_used = new.window()

    def begin_opening(self) -> None:
        """The app has started, and last time's projects are open."""
        self.started = True
        self._open_next()

    def _open_next(self) -> None:
        """Open the projects that were double-clicked, one by one, but not behind a question that is still open."""
        if not self.started or not self._to_open or not MainWindow.open_windows:
            return
        if self.activeModalWidget():
            QTimer.singleShot(QUESTION_MS, self, self._open_next)
            return
        path, windows = self._to_open.pop(0), MainWindow.open_windows
        window = next((w for w in windows if w.workspace.find(path)), None)
        window = window or (self._last_used if self._last_used in windows else windows[-1])
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
        window.raise_()
        window.activateWindow()
        window.open_project(path)
        QTimer.singleShot(0, self, self._open_next)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.FileOpen:
            # A project was double-clicked in Finder or dropped on the Dock icon. This can come before there is a window.
            if event.file():
                self._to_open.append(Path(event.file()))
                QTimer.singleShot(0, self, self._open_next)
            return True
        # The system wants to quit, for example from the Dock or when the computer shuts down
        if event.type() == QEvent.Type.Quit and MainWindow.open_windows and not MainWindow.open_windows[0].quit():
            event.ignore()
            return True
        return super().event(event)


def start(app: QApplication, storage: Storage | None = None, then: Callable[[], None] = lambda: None) -> None:
    """Open the main window, after the splash page unless that is turned off. Calls then once last time's projects are open."""
    storage = storage or Storage()
    splash = Splash() if read_settings(storage.read("settings", {})).show_splash else None
    if splash:
        splash.show()
        app.processEvents()         # draw it before the work begins
    window = MainWindow(storage)

    def restore():
        window.restore_session()
        then()

    def begin():
        if window in MainWindow.open_windows:       # not if the user quit in the meantime
            window.show()
            QTimer.singleShot(0, window, restore)
        if splash:                  # last, because the app ends when no window is left; its questions are not covered
            splash.close()
            splash.deleteLater()
    if splash:
        splash.finished.connect(begin)
        splash.set_ready()
    else:
        begin()


def run(argv: list[str]) -> int:
    """Run the app. With --self-test, open the window, check it, then close it and report."""
    app = App(argv)
    prepare(app)
    if "--self-test" in argv:
        window = MainWindow()
        window.show()

        def check():
            pictures = not Splash().picture.isNull() and not QIcon(str(ICON)).pixmap(32, 32).isNull()
            ok = window.isVisible() and len(load_plants()) > 0 and pictures and LICENSE.exists() and OTHER_LICENSES.exists()
            print(f"plant database: {window.workspace.databases.default or 'none found'}")
            print(f"self-test: {'passed' if ok else 'FAILED'}", flush=True)
            app.exit(0 if ok else 1)
        QTimer.singleShot(500, check)
    else:
        start(app, then=app.begin_opening)
    return app.exec()
