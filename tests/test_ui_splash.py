"""The splash page and the app's icon."""
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_ui_properties import wait_for

from regenesis.core.storage import Storage
from regenesis.ui import splash as module
from regenesis.ui.app import start
from regenesis.ui.main_window import MainWindow
from regenesis.ui.splash import ICON, SPLASH, Splash


@pytest.fixture
def begin(app, tmp_path):
    def go(**settings):
        (tmp_path / "settings.json").write_text(json.dumps(settings))
        start(app, Storage(tmp_path))
        return MainWindow.open_windows[-1], next((w for w in QApplication.topLevelWidgets()
                                                  if isinstance(w, Splash) and w.isVisible()), None)
    before = list(MainWindow.open_windows)
    yield go
    for window in [w for w in MainWindow.open_windows if w not in before]:
        window.close()


def test_splash_then_window(begin, monkeypatch):
    monkeypatch.setattr(module, "SHOW_MS", 60_000)
    window, splash = begin()
    QTest.qWait(50)
    assert splash.isVisible() and not window.isVisible()
    QTest.mouseClick(splash, Qt.MouseButton.LeftButton)
    assert window.isVisible()
    wait_for(lambda: not any(isinstance(w, Splash) for w in QApplication.topLevelWidgets()))


def test_splash_closes_by_itself(begin, monkeypatch):
    monkeypatch.setattr(module, "SHOW_MS", 1)
    window, _ = begin()
    wait_for(window.isVisible)


def test_splash_stays_long_enough(app, monkeypatch):
    monkeypatch.setattr(module, "SHOW_MS", 300)
    splash, done = Splash(), []
    splash.finished.connect(lambda: done.append(splash._clock.elapsed()))
    splash.set_ready()
    wait_for(lambda: done)
    QTest.mouseClick(splash, Qt.MouseButton.LeftButton)
    assert len(done) == 1 and done[0] >= 280         # timers may be 5% early


def test_clicking_before_the_app_is_ready(app, monkeypatch):
    monkeypatch.setattr(module, "SHOW_MS", 60_000)
    splash, done = Splash(), []
    splash.finished.connect(lambda: done.append(1))
    QTest.mouseClick(splash, Qt.MouseButton.LeftButton)
    assert not done
    splash.set_ready()
    wait_for(lambda: done)


def test_splash_turned_off(begin):
    window, splash = begin(show_splash=False)
    assert window.isVisible() and splash is None


def test_quitting_during_the_splash(begin, monkeypatch):
    monkeypatch.setattr(module, "SHOW_MS", 60_000)
    window, splash = begin()
    assert window.quit()
    QTest.mouseClick(splash, Qt.MouseButton.LeftButton)
    assert not window.isVisible() and not splash.isVisible()


def test_pictures():
    picture, icon = QImage(str(SPLASH)), QImage(str(ICON))
    assert (picture.width(), picture.height()) == (1440, 960)
    side = icon.width()
    assert side == icon.height() == 512
    assert all(icon.pixelColor(x, y).alpha() == 0 for x in (0, side - 1) for y in (0, side - 1))
    # no holes inside, and a straight, full edge
    assert all(icon.pixelColor(x, y).alpha() == 255 for x in range(130, 380, 5) for y in range(2, side - 2, 5))
    assert all(icon.pixelColor(x, y).alpha() == 255 for x in range(2, side - 2, 5) for y in range(130, 380, 5))
