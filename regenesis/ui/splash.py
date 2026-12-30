"""The splash page, shown while the app starts."""

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from regenesis import __version__

DATA = Path(__file__).resolve().parent.parent / "data"
SPLASH, ICON = DATA / "splash.jpg", DATA / "app-icon.png"
TAGLINE = "Design native plantings for wildlife"
WIDTH, HEIGHT = 720, 480
SHOW_MS = 1500                  # at least this long, so that it does not just flash by
GREEN, GRAY = "#1f3a1d", "#2b2b2b"


class Splash(QWidget):
    finished = Signal()         # once: it was shown long enough after the app was ready, or clicked

    def __init__(self):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(WIDTH, HEIGHT)
        self.setAccessibleName(f"ReGenesis {__version__}. {TAGLINE}. Starting.")
        self.picture = QPixmap(str(SPLASH))
        self.ready = self.clicked = self._done = False
        self._clock = QElapsedTimer()
        self._clock.start()
        if screen := QGuiApplication.primaryScreen():
            self.move(screen.availableGeometry().center() - self.rect().center())

    def set_ready(self) -> None:
        """The app is ready to be used."""
        self.ready = True
        QTimer.singleShot(0 if self.clicked else max(0, SHOW_MS - self._clock.elapsed()), self, self._finish)

    def mousePressEvent(self, event) -> None:
        self.clicked = True
        if self.ready:
            self._finish()

    def _finish(self) -> None:
        if not self._done:
            self._done = True
            self.finished.emit()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#a9b46a"))        # in case the picture is missing
        painter.drawPixmap(self.rect(), self.picture)
        for y, text, size, color, weight in ((74, "ReGenesis", 62, GREEN, QFont.Weight.Bold),
                                             (150, TAGLINE, 19, GREEN, QFont.Weight.Medium),
                                             (422, "Loading plants...", 12, GRAY, QFont.Weight.Medium),
                                             (440, f"Version {__version__}", 12, GRAY, QFont.Weight.Medium)):
            font = QFont(self.font())
            font.setPixelSize(size)
            font.setWeight(weight)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(QRectF(44, y, WIDTH - 44, size * 1.3), Qt.AlignmentFlag.AlignVCenter, text)
