"""The user's settings, the names they chose for plants and their own plants, shared by all windows."""

from collections.abc import Mapping

from PySide6.QtCore import QObject, Signal

from regenesis.core.databases import Databases
from regenesis.core.my_plants import MyPlants, read_own, write_file
from regenesis.core.settings import Settings, read_names, read_settings, tidy_name
from regenesis.core.storage import Storage


class Preferences(QObject):
    changed = Signal()

    def __init__(self, storage: Storage, databases: Databases):
        super().__init__()
        self.storage, self.databases = storage, databases
        self.now: Settings = read_settings(storage.read("settings", {}))
        self.names: dict[str, dict[str, str]] = read_names(storage.read("plant_names", {}))
        self.plants_file = storage.folder / "my_plants.json"
        self.mine, self.plants_problem = read_own(self.plants_file)     # the problem is for the main window to show
        databases.configure(self.now, self.names, self.mine)

    def save(self, settings: Settings, names: Mapping[str, Mapping[str, str]] | None = None) -> None:
        names = self.names if names is None else {p: dict(n) for p, n in names.items()}
        if (settings, names) == (self.now, self.names):
            return
        self.storage.write("settings", {**self.storage.read("settings", {}), **settings.data()})
        self.storage.write("plant_names", names)
        self.now, self.names = settings, names
        self.databases.configure(settings, names, self.mine)
        self.changed.emit()

    def save_plants(self, mine: MyPlants) -> None:
        """Keep the user's own plants and changes. Raises OSError, and then nothing has changed."""
        if mine.key != self.mine.key:
            write_file(self.plants_file, mine)
            self.mine = mine
            self.databases.configure(self.now, self.names, mine)
            self.changed.emit()

    def choose_name(self, plant_id: str, common: str = "", scientific: str = "") -> None:
        """Use these names for a plant. An empty one follows the general settings."""
        chosen = {kind: tidy_name(name) for kind, name in (("common", common), ("scientific", scientific)) if tidy_name(name)}
        others = {p: n for p, n in self.names.items() if p != plant_id}
        self.save(self.now, others | ({plant_id: chosen} if chosen else {}))
