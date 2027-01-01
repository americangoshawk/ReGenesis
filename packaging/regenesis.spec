# PyInstaller recipe. From the repo folder:
#   .venv/bin/pyinstaller --noconfirm packaging/regenesis.spec
# Result: dist/ReGenesis.app on a Mac, dist/ReGenesis/ elsewhere.
# For a download, put the starter database inside: REGENESIS_PACK=<its folder> before the command.
import json
import os
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from regenesis import __version__

# The sources of the starter database. Any other plant data stays out of a download.
MAY_BE_SHARED = {"USDA PLANTS Database", "PhenoVision, by Phenobase", "World Checklist of Vascular Plants, Royal Botanic Gardens, Kew",
                 "U.S. Census Bureau", "Flower color and height corrections"}

datas = [(str(ROOT / "regenesis" / "data"), "regenesis/data"), (str(ROOT / "LICENSE"), "."),
         (str(ROOT / "THIRD-PARTY-LICENSES.txt"), ".")]
if folder := os.environ.get("REGENESIS_PACK"):
    # For a download: a Mac may run it from a temporary place, where it could not find a folder beside it
    plants = (ROOT / folder).resolve()
    names = {s["name"] for s in json.loads((plants / "sources.json").read_text(encoding="utf-8"))["sources"]}
    if not names or names - MAY_BE_SHARED:
        sys.exit(f"{plants} cannot be packed. Not known to be free to share: {', '.join(names - MAY_BE_SHARED) or 'it names no sources'}")
    datas += [(str(plants / f"{name}.json"), "databases")
              for name in ("plant_properties", "sources", "jurisdictions", "county_boundaries")]
    datas += [(str(plants / "plant_locations" / "*.json"), "databases/plant_locations")]
if sys.platform == "win32":     # also covers what is only in Python for Windows, such as Microsoft's runtime files
    datas.append((str(Path(sys.base_prefix) / "LICENSE.txt"), "python-license"))
a = Analysis(
    [str(ROOT / "regenesis" / "__main__.py")],
    pathex=[str(ROOT)],
    datas=datas,
    # ssl and _hashlib would bring in OpenSSL. ReGenesis does not need it, and the license of version 1.1 conflicts with the GPL.
    excludes=["PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork", "tkinter", "ssl", "_ssl", "_hashlib"],
)
# A spare graphics driver, which ReGenesis does not use, and files that Windows 10 and later have themselves
a.binaries = [b for b in a.binaries if not Path(b[0]).name.lower().startswith(("opengl32sw", "api-ms-win-", "ucrtbase"))]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="ReGenesis", console=False,
          icon=str(ROOT / "packaging" / ("icon.icns" if sys.platform == "darwin" else "icon.ico")))
files = COLLECT(exe, a.binaries, a.datas, name="ReGenesis")
if sys.platform == "darwin":
    # Makes Finder open .rgp files with ReGenesis. The name org.regenesis.project must not change after a release.
    projects = {
        "UTExportedTypeDeclarations": [{
            "UTTypeIdentifier": "org.regenesis.project", "UTTypeDescription": "ReGenesis Project",
            "UTTypeConformsTo": ["public.data", "public.content"],
            "UTTypeTagSpecification": {"public.filename-extension": ["rgp"]}}],
        "CFBundleDocumentTypes": [{
            "CFBundleTypeName": "ReGenesis Project", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner",
            "LSItemContentTypes": ["org.regenesis.project"]}]}
    app = BUNDLE(files, name="ReGenesis.app", bundle_identifier="org.regenesis.app",
                 icon=str(ROOT / "packaging" / "icon.icns"),
                 version=__version__, info_plist={"NSHighResolutionCapable": True, "LSMinimumSystemVersion": "14.4", **projects})
