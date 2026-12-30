"""The user's settings, kept in ~/.regenesis/settings.json. See SPEC, "Preferences Dialog"."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields

from regenesis.core.placement import LAYOUTS
from regenesis.core.plants import NAME_DISPLAYS
from regenesis.core.project import DEFAULT_PROPERTIES, check_color, check_property
from regenesis.core.quantities import DEFAULT_SPREAD_FT

FONT_SIZES = {"Small": .88, "Medium": .94, "Default": 1.0, "Large": 1.15, "Extra Large": 1.3}
GRIDS = (1, 2, 5, 10, 20)               # in the project's units
AUTOSAVE_MINUTES = (0, 1, 2, 5, 10, 15)     # 0 is off
OUTLINES = {"project": ("#0d47a1", 4), "region": ("#2e7d32", 3), "design": ("#757575", 2)}      # color, pixels
DATE_FORMATS = {"MM/DD/YYYY": "%m/%d/%Y", "DD/MM/YYYY": "%d/%m/%Y"}
SPREADS = (.1, 100.0)


@dataclass(frozen=True)
class Settings:
    font_size: str = "Default"
    metric: bool = False                    # for new projects, as are the location and the defaults
    grid: int = 5
    date_format: str | None = None          # None is the way of the computer
    outlines: Mapping[str, tuple[str, int]] = field(default_factory=lambda: dict(OUTLINES))
    lat: float | None = None
    lng: float | None = None
    defaults: Mapping[str, object] = field(default_factory=lambda: dict(DEFAULT_PROPERTIES))
    default_spread_ft: float = DEFAULT_SPREAD_FT
    name_display: str = "Scientific/Common"
    official_names: bool = False
    double_click: bool = False              # a double-click turns a plant on or off, instead of opening its menu
    packing_attempts: int = LAYOUTS
    save_folder: str | None = None
    autosave_minutes: int = 10
    recent_projects_max: int = 10
    reopen_projects: bool = True            # when the app starts
    show_splash: bool = True                # the picture shown while the app starts
    shortcuts: Mapping[str, str] = field(default_factory=dict)      # command -> keys, or "" for none; only those changed

    def __post_init__(self):
        """Raises ValueError or TypeError if a value is not allowed."""
        for name in ("metric", "official_names", "double_click", "reopen_projects", "show_splash"):
            _check(isinstance(getattr(self, name), bool), name)
        _check(self.font_size in FONT_SIZES, "font_size")
        _check(self.grid in GRIDS, "grid")
        _check(self.date_format is None or self.date_format in DATE_FORMATS, "date_format")
        _check(self.name_display in NAME_DISPLAYS, "name_display")
        _check(self.autosave_minutes in AUTOSAVE_MINUTES, "autosave_minutes")
        _check(_whole(self.packing_attempts, 1, 50), "packing_attempts")
        _check(_whole(self.recent_projects_max, 1, 50), "recent_projects_max")
        _check(_number(self.default_spread_ft, *SPREADS), "default_spread_ft")
        _check(self.lat is None or _number(self.lat, -90, 90), "lat")
        _check(self.lng is None or _number(self.lng, -180, 180), "lng")
        _check(self.save_folder is None or isinstance(self.save_folder, str), "save_folder")
        _check(self.outlines.keys() == OUTLINES.keys(), "outlines")
        for color, width in self.outlines.values():
            check_color(color)
            _check(_whole(width, 1, 5), "outlines")
        _check(self.defaults.keys() == DEFAULT_PROPERTIES.keys(), "defaults")
        for name, value in self.defaults.items():
            check_property(name, value)
        _check(all(isinstance(k, str) and isinstance(v, str) for k, v in self.shortcuts.items()), "shortcuts")

    def data(self) -> dict:
        """As kept in the file."""
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        data["outlines"] = {kind: list(look) for kind, look in self.outlines.items()}
        return data | {"defaults": dict(self.defaults), "shortcuts": dict(self.shortcuts)}


def read_settings(data: Mapping) -> Settings:
    """Settings from the file. Any that are missing or make no sense get their standard value."""
    good: dict[str, object] = {}
    for f in fields(Settings):
        if f.name in data:
            value = data[f.name]
            try:
                if f.name == "outlines":
                    value = OUTLINES | {kind: (check_color(color), width) for kind, (color, width) in value.items()}
                elif f.name == "defaults":
                    value = DEFAULT_PROPERTIES | value
                Settings(**{f.name: value})
            except (TypeError, ValueError, AttributeError):
                continue
            good[f.name] = value
    return Settings(**good)


def read_names(data: Mapping) -> dict[str, dict[str, str]]:
    """The names the user chose, by plant ID: "common", "scientific" or both."""
    names = {}
    for plant_id, chosen in data.items():
        if isinstance(chosen, dict):
            good = {kind: tidy_name(chosen[kind]) for kind in ("common", "scientific") if isinstance(chosen.get(kind), str)}
            if good := {kind: name for kind, name in good.items() if name}:
                names[plant_id] = good
    return names


def tidy_name(name: str) -> str:
    return re.sub(r"\s+", " ", name).strip()[:80]


def _check(good: bool, name: str) -> None:
    if not good:
        raise ValueError(f"{name} is not valid")


def _number(value, low: float, high: float) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high


def _whole(value, low: int, high: int) -> bool:
    return isinstance(value, int) and _number(value, low, high)
