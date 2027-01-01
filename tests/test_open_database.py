"""The scripts that build the open plant database: what they work out from the downloaded files."""
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "databases" / "build"))
import build_open_database as build  # noqa: E402
import fetch_bloom_months as blooms  # noqa: E402


@pytest.mark.parametrize(("counts", "expected"), [
    ([0, 0, 0, 0, 0, 30, 180, 73, 2, 0, 0, 0], ("July", "August")),             # June is under a fifth of July
    ([0, 0, 0, 0, 0, 40, 100, 90, 20, 19, 0, 0], ("June", "September")),
    ([0, 0, 0, 100, 60, 0, 0, 0, 0, 90, 0, 0], ("April", "May")),               # a second time in fall is left out
    ([80, 50, 5, 0, 0, 0, 0, 0, 0, 0, 5, 40], ("December", "February")),        # over New Year
    ([9] * 12, ("January", "December")),                                        # always in bloom
    ([0, 0, 0, 0, 3, 6, 0, 0, 0, 0, 0, 0], (None, None)),                       # too few to tell
    ([0] * 12, (None, None)),
])
def test_months_of_bloom(counts, expected):
    assert build.bloom_months(counts) == expected


def growing(tmp_path, monkeypatch, **changes):
    plant = {"habits": ["Forb/herb"], "life": ["Perennial"], "Height, Mature (feet)": "3.0", "Drought Tolerance": "Low"}
    shade = {"ACSA3": "Low", "TSCA": "Low", "SCSC": "High", "BOCU": "High"} | changes
    found = {s: {**plant, "name": f"<i>Exampla {s.lower().strip('0123456789')}</i> L.", "Shade Tolerance": v} for s, v in shade.items()}
    with gzip.open(tmp_path / "usda_growing.json.gz", "wt") as f:
        json.dump(found, f)
    monkeypatch.setattr(build, "SOURCES", tmp_path)
    return build.read_traits()


def test_shade_is_turned_round(tmp_path, monkeypatch):
    """USDA's service says that sugar maple has low shade tolerance and little bluestem high."""
    traits = growing(tmp_path, monkeypatch)
    assert build.sun(traits["ACSA3"]) == ["part shade", "shade"] and build.sun(traits["SCSC"]) == ["full sun"]
    assert traits["SCSC"]["name"] == "Exampla scsc"
    with pytest.raises(SystemExit, match="shade tolerance has changed"):
        growing(tmp_path, monkeypatch, ACSA3="High")


def test_every_line_is_read_once_however_the_file_is_cut():
    lines = [f"{'x' * (i * 7 % 31)}{i}" for i in range(200)]
    data = "\n".join(lines).encode()
    for size in range(40, 130):
        cuts = range(0, len(data), size)
        read = [line for a in cuts for line in blooms.lines_of(data[a:a + size + 50], a == 0, min(size, len(data) - a)) if line]
        assert read == lines


def test_counting_flowers():
    def row(date, lat, lng, trait, observation):
        cells = [""] * 25
        cells[2], cells[5], cells[6], cells[11], cells[14], cells[17] = date, str(lat), str(lng), "Exampla una", trait, observation
        return ",".join(cells)
    rows, found = blooms.count([
        row("2023-07-04", 44.02, -92.47, "flower", "a"), row("2023-07-04", 44.02, -92.47, "flower", "a"),      # two photos
        row("2023-07-31", 44.02, -92.47, "flower", "b"), row("2023-07-04", 44.02, -92.47, "fruit", "c"),
        row("2023-07-04", 51.5, 0, "flower", "d"), row("unknown", 44.02, -92.47, "flower", "e")])
    assert rows == 6 and found == {"Exampla una|44,-96|24": 1, "Exampla una|44,-96|27": 1}


def test_a_download_may_have_every_source():
    """The build for a download stops at a source that is not on its list of those that may be shared."""
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "regenesis.spec").read_text(encoding="utf-8")
    allowed = spec.split("MAY_BE_SHARED = {")[1].split("}")[0]
    assert [c["name"] for c in build.CREDITS if f'"{c["name"]}"' not in allowed] == []
