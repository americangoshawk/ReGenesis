"""Makes the app's icon, which icon_drawing.py draws, and its splash picture, from artwork/splash.png. Run it after a change:
    .venv/bin/python packaging/make_images.py
The .icns file for Macs can only be made on a Mac; elsewhere the existing one is kept."""

import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from icon_drawing import VERSIONS, draw_icon
from PySide6.QtCore import QBuffer, Qt
from PySide6.QtGui import QGuiApplication, QImage

ROOT = Path(__file__).resolve().parent.parent
DATA, PACKAGING = ROOT / "regenesis" / "data", ROOT / "packaging"
ICON = "aster"                          # or "rose"
MAC_SHARE = 824 / 1024                  # Mac icons leave a margin
SPLASH = (1440, 960)                    # twice the size on the screen, for sharp displays


def scaled(image: QImage, width: int, height: int) -> QImage:
    return image.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def png(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def ico(images: list[QImage]) -> bytes:
    """A Windows icon file with several sizes."""
    head, body, start = struct.pack("<3H", 0, 1, len(images)), b"", 6 + 16 * len(images)
    for image in images:
        data = png(image)
        head += struct.pack("<4B2H2I", image.width() % 256, image.height() % 256, 0, 0, 1, 32, len(data), start + len(body))
        body += data
    return head + body


def main() -> None:
    app = QGuiApplication([])  # noqa: F841
    for version in VERSIONS:            # to look at; the app does not use these
        draw_icon(version, 1024).save(str(ROOT / "artwork" / f"app-icon-{version}.png"))
    draw_icon(ICON, 512).save(str(DATA / "app-icon.png"))
    (PACKAGING / "icon.ico").write_bytes(ico([draw_icon(ICON, s) for s in (16, 24, 32, 48, 64, 128, 256)]))
    splash = scaled(QImage(str(ROOT / "artwork" / "splash.png")), *SPLASH)
    splash.save(str(DATA / "splash.jpg"), quality=90)
    if shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as folder:
            icons = Path(folder) / "icon.iconset"
            icons.mkdir()
            for size in (16, 32, 128, 256, 512):
                for times, mark in ((1, ""), (2, "@2x")):
                    draw_icon(ICON, size * times, MAC_SHARE).save(str(icons / f"icon_{size}x{size}{mark}.png"))
            subprocess.run(["iconutil", "-c", "icns", str(icons), "-o", str(PACKAGING / "icon.icns")], check=True)


if __name__ == "__main__":
    main()
