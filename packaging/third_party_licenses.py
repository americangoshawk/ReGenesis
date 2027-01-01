"""Writes THIRD-PARTY-LICENSES.txt: the licenses of the software that is packed inside the ReGenesis app.

Run it again when the version of PySide6 or Python changes, with the new version's source:
    mkdir qtsrc && cd qtsrc
    for r in qtbase qtsvg qtimageformats; do git clone --depth 1 -b v6.12.1 https://github.com/qt/$r; done
    curl -O https://www.gnu.org/licenses/lgpl-3.0.txt
    cd .. && .venv/bin/python packaging/third_party_licenses.py qtsrc

Qt says in its qt_attribution.json files whose work it includes. Parts for tests, building, Android and web pages are left out.
"""

import json
import re
import sys
from importlib.metadata import distribution, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOS = ("qtbase", "qtsvg", "qtimageformats")
NOT_SHIPPED = ("tests/", "util/", "cmake/", "src/testlib/", "src/testinternal/", "src/3rdparty/android/", "src/3rdparty/gradle/",
               "src/3rdparty/wasm/", "src/3rdparty/sqlite/")
LINE = "=" * 100


def listed(value) -> list[str]:
    return [value] if isinstance(value, str) else list(value or ())


def qt_parts(source: Path):
    """Name, copyright, license name and license text of everything inside Qt."""
    for repo in REPOS:
        for file in sorted((source / repo).rglob("qt_attribution.json")):
            if file.relative_to(source / repo).as_posix().startswith(NOT_SHIPPED):
                continue
            entries = json.loads(file.read_text(encoding="utf-8"), strict=False)
            for e in entries if isinstance(entries, list) else [entries]:
                paths = [file.parent / f for f in listed(e.get("LicenseFile") or e.get("LicenseFiles"))]
                if not paths:       # only the name of the license is given
                    names = re.split(r" (?:OR|AND) ", e["LicenseId"])
                    paths = [source / repo / "LICENSES" / f"{name}.txt" for name in names]
                text = "\n\n".join(p.read_text(encoding="utf-8", errors="replace").strip() for p in paths)
                yield (f"{e['Name']} {e.get('Version', '')}".strip(), "\n".join(listed(e.get("Copyright"))).strip(),
                       e.get("License") or e["LicenseId"], text)


def python_parts(folder: Path) -> str:
    """The software inside Python, from its manual. OpenSSL is not packed into the app: see regenesis.spec."""
    text = next(folder.glob("**/_sources/license.rst.txt")).read_text(encoding="utf-8")
    text = text[text.index("Licenses and Acknowledgements for Incorporated Software"):]
    start = re.search(r"^OpenSSL\n-+\n", text, re.M).start()
    end = re.search(r"^expat\n-+\n", text, re.M).start()
    return (text[:start] + text[end:]).strip()


def main(source: Path) -> None:
    qt, python = version("PySide6-Essentials"), Path(sys.base_prefix)
    library = python / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}"
    number = sys.version.split()[0]
    parts = [f"""SOFTWARE INSIDE THE REGENESIS APP

ReGenesis itself is under the GNU General Public License, version 3: see the file LICENSE.
The packaged app also has the software below, by others, unchanged and under its own licenses.

1. Qt {qt} and Qt for Python (PySide6, Shiboken6) {qt}
   Copyright (C) The Qt Company Ltd. and other contributors. Used under the GNU Lesser General Public License, version 3.
   Source code: https://download.qt.io/official_releases/qt/{qt.rsplit('.', 1)[0]}/{qt}/
                https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-{qt}-src/
   They are separate files inside the app, so you can replace them with your own versions.
2. Python {number}
   Copyright (c) Python Software Foundation. Python Software Foundation License.
   Source code: https://www.python.org/downloads/source/
   On Windows the app has a later Python 3.11. Its license, with those of the parts that only Windows has, such as Microsoft's
   runtime files, is in the folder python-license.
3. The PyInstaller {version('pyinstaller')} bootloader and run-time hooks
   Copyright (c) PyInstaller Development Team. GNU General Public License, version 2 or later, with an exception that
   allows packing them into any program; the hooks are under the Apache License 2.0.
   Source code: https://github.com/pyinstaller/pyinstaller

The full texts follow, in that order, with the software that Qt and Python include."""]

    def add(title: str, text: str) -> None:
        parts.append(f"{LINE}\n{title}\n{LINE}\n\n{text.strip()}")

    add("Qt and Qt for Python: GNU Lesser General Public License, version 3 (it adds to the GPL, version 3, in LICENSE)",
        (source / "lgpl-3.0.txt").read_text(encoding="utf-8"))
    same: dict[str, list[str]] = {}
    for name, copyright, license, text in qt_parts(source):
        same.setdefault(text, []).append(f"{name}\n{license}\n{copyright}".strip())
    for text, users in same.items():
        add("Inside Qt: " + "\n\n".join(dict.fromkeys(users)), text)
    add(f"Python {number}", (library / "LICENSE.txt").read_text(encoding="utf-8"))
    add("Inside Python", python_parts(python) + "\n\nliblzma (XZ Utils) is in the public domain.")
    copying = next(f for f in distribution("pyinstaller").files if f.name == "COPYING.txt")
    text = copying.locate().read_text(encoding="utf-8")
    add("PyInstaller", text[:text.index("About the PyInstaller Development Team")])
    add("PyInstaller run-time hooks: Apache License 2.0", (source / "qtbase/LICENSES/Apache-2.0.txt").read_text(encoding="utf-8"))
    text = "\n\n\n".join(parts) + "\n"
    (ROOT / "THIRD-PARTY-LICENSES.txt").write_text("\n".join(line.rstrip() for line in text.splitlines()) + "\n", encoding="utf-8")
    print(len(same), "license texts inside Qt,", len(text) // 1000, "KB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
