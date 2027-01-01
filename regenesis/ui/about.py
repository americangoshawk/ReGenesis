"""The About window with the licenses, and how data credits are shown."""

from collections.abc import Iterable
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QPixmap
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPlainTextEdit, QTextBrowser, QVBoxLayout, QWidget)

from regenesis import __version__
from regenesis.core.credits import Credit, app_credits
from regenesis.core.database import Database
from regenesis.core.plants import SAMPLE_PLANTS
from regenesis.ui.splash import TAGLINE

# Beside the regenesis folder, both in the source and in the packaged app
LICENSE, OTHER_LICENSES = (Path(__file__).resolve().parents[2] / name for name in ("LICENSE", "THIRD-PARTY-LICENSES.txt"))
SOURCE_PAGE = "https://github.com/americangoshawk/ReGenesis"
RIGHTS = ("Copyright © 2026 Michael Degerstrom. ReGenesis is free software: you may use, share and change it under the "
          "GNU General Public License, version 3. It comes with no warranty.")


def credits_html(credits: Iterable[Credit]) -> str:
    """The texts can come from a database that someone else made, so nothing in them is taken as HTML."""
    parts = []
    for c in credits:
        lines = [f"<b>{escape(c.name)}</b>", *(escape(t) for t in (c.gives, c.terms and f"Terms: {c.terms}", c.citation) if t)]
        if c.link.startswith(("https://", "http://")):
            lines.append(f'<a href="{escape(c.link)}">{escape(c.link)}</a>')
        parts.append(f"<p style='margin:0 0 10px 0'>{'<br>'.join(lines)}</p>")
    return "".join(parts)


class CreditsView(QTextBrowser):
    """Links open in the web browser."""

    def __init__(self, html: str):
        super().__init__(objectName="credits")
        self.setOpenExternalLinks(True)
        self.setAccessibleName("Data credits")
        self.setHtml(html)


class LicenseWindow(QDialog):
    def __init__(self, title: str, file: Path, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("page")
        self.setWindowTitle(title)
        self.resize(720, 600)
        try:
            text = file.read_text(encoding="utf-8")
        except OSError:
            text = f"The file {file.name} is missing from this copy of ReGenesis."
        self.text = QPlainTextEdit(text, readOnly=True)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.text.setAccessibleName(title)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(10)
        column.addWidget(self.text, 1)
        column.addWidget(close)


class AboutWindow(QDialog):
    def __init__(self, db: Database | None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("page")
        self.setWindowTitle("About ReGenesis")
        self.resize(520, 560)
        icon = QLabel()
        picture = QPixmap(str(SAMPLE_PLANTS.parent / "app-icon.png")).scaled(
            128, 128, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        picture.setDevicePixelRatio(2)
        icon.setPixmap(picture)
        text = QLabel(f"<b style='font-size:17px'>ReGenesis {__version__}</b><br>{escape(TAGLINE)}.")
        top = QHBoxLayout()
        top.setSpacing(14)
        top.addWidget(icon)
        top.addWidget(text, 1)
        html = f"<h4>Plant data in ReGenesis</h4>{credits_html(app_credits())}"
        if db:
            html += f"<h4>The plant database in use</h4>{credits_html(db.credits) or '<p>It does not name its sources.</p>'}"
        self.credits = CreditsView(html)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        self.license = close.addButton("License", QDialogButtonBox.ButtonRole.ActionRole)
        self.license.setToolTip("Read the license of ReGenesis")
        self.license.clicked.connect(lambda: LicenseWindow("License of ReGenesis", LICENSE, self).exec())
        self.others = close.addButton("Other Software", QDialogButtonBox.ButtonRole.ActionRole)
        self.others.setToolTip("Read the licenses of the software that ReGenesis is built with")
        self.others.clicked.connect(lambda: LicenseWindow("Other Software in ReGenesis", OTHER_LICENSES, self).exec())
        for button in close.buttons():
            button.setAutoDefault(False)
        rights = QLabel(RIGHTS, objectName="subLabel")
        rights.setWordWrap(True)
        self.source = QLabel(f'Source code: <a href="{SOURCE_PAGE}">{SOURCE_PAGE}</a>')
        self.source.setOpenExternalLinks(True)
        self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)      # so that it can be copied too
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 12)
        column.setSpacing(10)
        column.addLayout(top)
        column.addWidget(rights)
        column.addWidget(self.source)
        column.addWidget(self.credits, 1)
        column.addWidget(close)
