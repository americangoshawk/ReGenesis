"""Projects that are double-clicked in Finder."""
import json

import pytest
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from test_ui_properties import wait_for
from test_ui_windows import user  # noqa: F401

from regenesis.core.storage import Storage
from regenesis.ui import splash
from regenesis.ui.app import start
from regenesis.ui.main_window import MainWindow


@pytest.fixture(autouse=True)
def running(app):
    app.started = True
    yield
    app.started, app._last_used = False, None
    app._to_open.clear()


def double_click(app, path):
    app.sendEvent(app, QFileOpenEvent(QUrl.fromLocalFile(str(path))))


def names(window):
    return [d.path.name for d in window.workspace.documents]


@pytest.fixture
def saved(user):  # noqa: F811
    """Two saved projects that are not open."""
    paths = [user.save("One.rgp"), user.save("Two two.rgp")]
    user.window.workspace.close(user.doc)
    return paths


def test_two_at_once(app, user, saved):  # noqa: F811
    for path in saved:
        double_click(app, path)
    wait_for(lambda: len(user.window.workspace.documents) == 2)
    assert names(user.window) == ["One.rgp", "Two two.rgp"] and user.window.workspace.document.path == saved[1]
    recent = json.loads((user.window.storage.folder / "recent_projects.json").read_text())
    assert "One.rgp" in str(recent)
    double_click(app, saved[0])                                 # open already: only selected
    wait_for(lambda: user.window.workspace.document.path == saved[0])
    assert len(user.window.workspace.documents) == 2


def test_the_window_it_goes_to(app, user, saved):  # noqa: F811
    user.window.open_project(saved[0])
    other = user.window.new_window()
    other.ask_read_only = lambda name, lock: False
    other.activateWindow()
    wait_for(lambda: app._last_used is other)
    user.window.showMinimized()
    double_click(app, saved[0])                                 # to the window that has it, not read-only in the other one
    wait_for(lambda: not user.window.isMinimized())
    assert not other.workspace.documents
    wait_for(lambda: app._last_used is user.window)
    double_click(app, saved[1])                                 # otherwise to the window used last
    wait_for(lambda: len(user.window.workspace.documents) == 2)
    assert not other.workspace.documents
    other.activateWindow()
    wait_for(lambda: app._last_used is other)
    other.close()                                               # that window is gone
    user.window.workspace.close(user.window.workspace.find(saved[1]))
    double_click(app, saved[1])
    wait_for(lambda: len(user.window.workspace.documents) == 2)


def test_not_behind_a_question(app, user, saved):  # noqa: F811
    seen = []

    def during():
        double_click(app, saved[0])
        QTest.qWait(500)
        seen.append(names(user.window))
        QApplication.activeModalWidget().reject()
    QTimer.singleShot(0, during)
    QMessageBox(QMessageBox.Icon.Question, "", "Sure?", parent=user.window).exec()
    assert seen == [[]]
    wait_for(lambda: names(user.window) == ["One.rgp"])


def test_a_file_that_cannot_be_opened(app, user, saved):  # noqa: F811
    bad = user.folder / "Bad.rgp"
    bad.write_text("not a project")
    for path in (user.folder / "Gone.rgp", bad, saved[0]):
        double_click(app, path)
    wait_for(lambda: names(user.window) == ["One.rgp"])         # the others do not stop it
    assert len(user.told) == 2


def test_a_double_click_that_starts_the_app(app, tmp_path, user, saved, monkeypatch):  # noqa: F811
    monkeypatch.setattr(splash, "SHOW_MS", 60_000)
    app.started = False
    home = Storage(tmp_path / "other home")
    home.write("session", [{"projects": [str(saved[0])], "selected": str(saved[0])}])
    assert user.window.quit()
    start(app, home, then=app.begin_opening)
    window, = MainWindow.open_windows
    double_click(app, saved[1])
    QTest.qWait(100)
    assert not window.workspace.documents                       # the splash page is still there
    page = next(w for w in QApplication.topLevelWidgets() if isinstance(w, splash.Splash) and w.isVisible())
    QTest.mouseClick(page, Qt.MouseButton.LeftButton)
    wait_for(lambda: len(window.workspace.documents) == 2)
    assert names(window) == ["One.rgp", "Two two.rgp"]          # last time's first, and the new one selected
    assert window.workspace.document.path == saved[1]
