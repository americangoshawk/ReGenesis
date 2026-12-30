"""The license files are complete and match what is packed into the app."""
import hashlib
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OTHERS = (ROOT / "THIRD-PARTY-LICENSES.txt").read_text(encoding="utf-8")


def test_the_license_is_the_official_text():
    text = (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(text).hexdigest() == "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"


def test_other_software_is_listed():
    """If the version is wrong, run packaging/third_party_licenses.py again."""
    assert f"Qt {version('PySide6-Essentials')} and Qt for Python" in OTHERS
    for name in ("GNU LESSER GENERAL PUBLIC LICENSE", "PYTHON SOFTWARE FOUNDATION LICENSE", "Bootloader Exception", "HarfBuzz", "Freetype 2",
                 "LibPNG", "LibJPEG", "PCRE2", "libwebp", "libtiff", "expat", "libmpdec", "Apache License"):
        assert name in OTHERS, name


def test_openssl_stays_out_of_the_app():
    recipe = (ROOT / "packaging" / "regenesis.spec").read_text(encoding="utf-8")
    assert all(f'"{name}"' in recipe for name in ("ssl", "_ssl", "_hashlib"))
