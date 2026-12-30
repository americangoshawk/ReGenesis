# PyInstaller recipe. From the repo folder:
#   .venv/bin/pyinstaller --noconfirm packaging/regenesis.spec
# Result: dist/ReGenesis.app on a Mac, dist/ReGenesis/ elsewhere.
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from regenesis import __version__

datas = [(str(ROOT / "regenesis" / "data"), "regenesis/data"), (str(ROOT / "LICENSE"), "."),
         (str(ROOT / "THIRD-PARTY-LICENSES.txt"), ".")]
a = Analysis(
    [str(ROOT / "regenesis" / "__main__.py")],
    pathex=[str(ROOT)],
    datas=datas,
    # ssl and _hashlib would bring in OpenSSL. ReGenesis does not need it, and the license of version 1.1 conflicts with the GPL.
    excludes=["PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork", "tkinter", "ssl", "_ssl", "_hashlib"],
)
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
                 version=__version__, info_plist={"NSHighResolutionCapable": True, **projects})
