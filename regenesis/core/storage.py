"""Small files kept on the user's computer, in ~/.regenesis/."""

import json
import os
from datetime import datetime
from pathlib import Path


class Storage:
    """Reads and writes the user's own files. A missing or damaged file counts as empty."""

    def __init__(self, folder: Path | None = None):
        self.folder = Path(folder or os.environ.get("REGENESIS_HOME") or Path.home() / ".regenesis")

    def read(self, name: str, default):
        try:
            data = json.loads((self.folder / f"{name}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default
        return data if isinstance(data, type(default)) else default

    def write(self, name: str, data) -> None:
        """Losing a setting is better than stopping the user, so problems are ignored."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            temporary = self.folder / f".{name}.tmp"
            temporary.write_text(json.dumps(data, indent=1), encoding="utf-8")
            os.replace(temporary, self.folder / f"{name}.json")
        except OSError:
            pass

    # Recently opened projects, newest first

    def recent_projects(self) -> list[Path]:
        entries = self.read("recent_projects", [])
        return [Path(e["path"]) for e in entries if isinstance(e, dict) and isinstance(e.get("path"), str)]

    def add_recent_project(self, path: Path, most: int = 10) -> None:
        path = Path(path).resolve()
        entries = [e for e in self.read("recent_projects", []) if isinstance(e, dict) and e.get("path") != str(path)]
        now = datetime.now().isoformat(timespec="seconds")
        self.write("recent_projects", [{"path": str(path), "last_opened": now}, *entries][:most])

    def clear_recent_projects(self) -> None:
        self.write("recent_projects", [])
