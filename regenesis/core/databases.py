"""Finding the plant database on this computer."""

import os
import sys
from pathlib import Path

from regenesis.core.database import Database
from regenesis.core.my_plants import MyPlants, changes, in_use
from regenesis.core.planner import Planner
from regenesis.core.plants import show_names
from regenesis.core.project import Design, Project
from regenesis.core.settings import Settings
from regenesis.core.storage import Storage

NEEDED = ("jurisdictions.json", "county_boundaries.json", "plant_locations")


def plants_file(folder: Path) -> Path | None:
    """The plant list in a database folder. None if the folder is not a plant database."""
    folder = Path(folder)
    if not all((folder / name).exists() for name in NEEDED):
        return None
    if (folder / "plant_properties.json").is_file():
        return folder / "plant_properties.json"
    # The plant list may be in a folder of its own. One with counties too is another database
    return next((p for p in sorted(folder.glob("*/plant_properties.json")) if not (p.parent / "plant_locations").exists()), None)


class Databases:
    """The default database, which the user can change, and any others that projects name."""

    def __init__(self, storage: Storage):
        self._storage = storage
        self._databases: dict[Path, Database] = {}      # as read from the files
        self._planners: dict[tuple, Planner] = {}
        self._settings, self._names, self.mine = Settings(), {}, MyPlants()

    @property
    def planners(self) -> list[Planner]:
        """Those in use."""
        return list(self._planners.values())

    def configure(self, settings: Settings, names: dict[str, dict[str, str]], mine: MyPlants | None = None) -> None:
        """Use the user's settings, the names they chose for plants, and their own plants."""
        self._settings, self._names, self.mine = settings, names, MyPlants() if mine is None else mine
        self._planners = {}         # new ones, because the old may still be at work in the background

    @property
    def default(self) -> Path | None:
        """The folder the user chose, or else a "databases" folder beside the app or above it."""
        chosen = self._storage.read("settings", {}).get("database")
        if isinstance(chosen, str) and plants_file(chosen):
            return Path(chosen)
        starts = [os.environ.get("REGENESIS_DATABASES"), sys.executable, __file__]
        for start in filter(None, starts):
            for folder in (Path(start), *(p / "databases" for p in Path(start).resolve().parents)):
                if plants_file(folder):
                    return folder
        return None

    def set_default(self, folder: Path) -> None:
        self._storage.write("settings", {**self._storage.read("settings", {}), "database": str(folder)})

    def folder(self, project: Project) -> Path | None:
        """The folder a project uses. None if there is no database there."""
        if project.database is None:
            return self.default
        return Path(project.database) if plants_file(project.database) else None

    def planner(self, project: Project) -> Planner | None:
        folder = self.folder(project)
        borrowed = [part for part in project.borrowed if part.owner != self.mine.owner]
        key = folder, *(part.key for part in borrowed)
        if folder and key not in self._planners:
            if folder not in self._databases:
                self._databases[folder] = Database(folder, plants_file(folder))
            read, use = self._databases[folder], self._settings
            db = read.with_plants(self.mine, borrowed)
            db.plants = show_names(db.plants, self._names, use.official_names, use.name_display)
            self._planners[key] = Planner(db, layouts=use.packing_attempts, default_spread_ft=use.default_spread_ft)
        return self._planners[key] if folder else None

    def own_plants_in(self, project: Project) -> tuple[MyPlants, ...]:
        """The user's plants and changes that a project uses, and those it came with. They are saved in its file."""
        planner = self.planner(project)
        if planner is None:
            return project.borrowed
        used: set[str] = set()
        for design in (n for n, _ in project.walk() if isinstance(n, Design)):
            if selection := planner.selection(project, design):
                used |= selection.chosen | selection.no_longer_match.keys()
        parts = [part for part in project.borrowed if part.owner != self.mine.owner] + [self.mine]
        return tuple(kept for part in parts if (kept := in_use(part, used, planner.db.same)))

    def news(self, project: Project) -> list[tuple[bool, str]]:
        """How the user's own plants in a project differ from when it was last saved. See my_plants.changes."""
        if not (planner := self.planner(project)):
            return []
        before = next((part for part in project.borrowed if part.owner == self.mine.owner), None)
        now = next((part for part in self.own_plants_in(project) if part.owner == self.mine.owner), None)
        if not before and not now:
            return []
        # A plant that was in use may now be missing from "now" only because it no longer has changes
        plants = {p: planner.db.plants[planner.db.same.get(p, p)].title for part in (before, now) if part for p in part.ids
                  if planner.db.same.get(p, p) in planner.db.plants}
        return changes(before or MyPlants(), now or MyPlants(), self.mine, plants)
