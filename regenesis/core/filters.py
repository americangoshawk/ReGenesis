"""Stage 3: which plants suit a design's sun, soil, water and height settings."""

from dataclasses import dataclass

from regenesis.core.plants import Plant

SUN = ("full sun", "part shade", "shade")
SOIL_MOISTURE = ("Wet", "Medium-Wet", "Medium", "Medium-Dry", "Dry")
SOIL_TYPE = ("sandy", "loam", "clay")
WATER_DEPTHS = ("Shoreline", "Shallow", "Deep")     # up to 6 in, 6 to 18 in, and more than 18 in
ANY_DEPTH = "Any depth"


@dataclass(frozen=True)
class Conditions:
    """A design's settings. None means not set, so that setting does not filter."""
    sun: str | None = None
    soil_moisture: str | None = None
    soil_type: str | None = None
    min_height_ft: float | None = None
    max_height_ft: float | None = None        # None also means "no limit"
    water: str | None = None                  # for a design in water, its depth or ANY_DEPTH

    def __post_init__(self):
        for value, allowed in ((self.sun, SUN), (self.soil_moisture, SOIL_MOISTURE),
                               (self.soil_type, SOIL_TYPE), (self.water, (ANY_DEPTH, *WATER_DEPTHS))):
            if value is not None and value not in allowed:
                raise ValueError(f"{value!r} is not one of {', '.join(allowed)}")


def reasons_unsuitable(plant: Plant, wanted: Conditions) -> list[str]:
    """Why the plant fails, in words for the user. Empty if it suits."""
    reasons = []
    if wanted.sun and wanted.sun not in plant.sun:
        reasons.append(f"needs {_either(plant.sun, SUN)}")
    if wanted.water and not plant.water_depths:
        reasons.append("does not grow in water")
    elif wanted.water in WATER_DEPTHS and wanted.water not in plant.water_depths:
        reasons.append(f"needs {_either(plant.water_depths, WATER_DEPTHS)} water")
    if wanted.soil_moisture and wanted.soil_moisture not in plant.soil_moisture:
        reasons.append(f"needs {_either(plant.soil_moisture, SOIL_MOISTURE)} soil")
    if wanted.soil_type and plant.soil_type and wanted.soil_type not in plant.soil_type:
        reasons.append(f"needs {_either(plant.soil_type, SOIL_TYPE)} soil")
    if (wanted.min_height_ft is not None and plant.height_max_ft is not None
            and plant.height_max_ft < wanted.min_height_ft):
        reasons.append("too short")
    if (wanted.max_height_ft is not None and plant.height_min_ft is not None
            and plant.height_min_ft > wanted.max_height_ft):
        reasons.append("too tall")
    return reasons


def suits(plant: Plant, wanted: Conditions) -> bool:
    return not reasons_unsuitable(plant, wanted)


def _either(values: frozenset[str], order: tuple[str, ...]) -> str:
    known = [v for v in order if v in values]
    if not known:
        return "conditions that are not recorded"
    return known[0] if len(known) == 1 else ", ".join(known[:-1]) + " or " + known[-1]
