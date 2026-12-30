#!/usr/bin/env python3
"""
build_county_boundaries.py
--------------------------
Builds databases/county_boundaries.json, used to find which county a location is in.

Source: U.S. Census Bureau cartographic boundary file, 1:5,000,000 (public domain):
https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_county_5m.zip
Download it to this folder first.

Output: {jurisdiction key: [ring, ...]}, each ring a flat list [lng, lat, lng, lat, ...]
rounded to 4 decimals (about 11 m). A point is in the county if it is inside an odd
number of its rings, so holes need no special handling.

Usage:
    python3 build_county_boundaries.py             # build and check
    python3 build_county_boundaries.py 44.02 -92.47   # look up a location
"""

import json
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent.parent))
from regenesis.core.counties import Boundaries  # noqa: E402

SOURCE = HERE / "cb_2024_us_county_5m.zip"
JURISDICTIONS = HERE.parent.parent / "jurisdictions.json"
OUTPUT = HERE.parent.parent / "county_boundaries.json"


def read_shapefile(path):
    """Return {county FIPS: [ring, ...]}, each ring a list of (lng, lat)."""
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".shp"))[:-4]
        shp, dbf = z.read(name + ".shp"), z.read(name + ".dbf")
    count, head, size = struct.unpack("<IHH", dbf[4:12])
    fields, pos, at = {}, 32, 1
    while dbf[pos] != 0x0D:
        fields[dbf[pos:pos + 11].split(b"\0")[0].decode()] = (at, dbf[pos + 16])
        at += dbf[pos + 16]
        pos += 32
    a, n = fields["GEOID"]
    fips = [dbf[head + i * size + a:head + i * size + a + n].decode().strip() for i in range(count)]
    out, pos = {}, 100
    for f in fips:
        length = struct.unpack(">I", shp[pos + 4:pos + 8])[0] * 2
        rec = shp[pos + 8:pos + 8 + length]
        parts, points = struct.unpack("<II", rec[36:44])
        starts = list(struct.unpack(f"<{parts}I", rec[44:44 + 4 * parts])) + [points]
        xy = struct.unpack(f"<{2 * points}d", rec[44 + 4 * parts:44 + 4 * parts + 16 * points])
        out[f] = [list(zip(xy[2 * s:2 * e:2], xy[2 * s + 1:2 * e:2])) for s, e in zip(starts, starts[1:])]
        pos += 8 + length
    return out


def main():
    if len(sys.argv) == 3:
        print(Boundaries(json.loads(OUTPUT.read_text())).find(float(sys.argv[1]), float(sys.argv[2])))
        return
    jur = json.loads(JURISDICTIONS.read_text(encoding="utf-8"))
    key_of = {j["fips"]: k for k, j in jur.items()}
    shapes = read_shapefile(SOURCE)
    out = {}
    for f in sorted(set(shapes) & set(key_of), key=key_of.get):
        rings = []
        for ring in shapes[f]:
            flat, last = [], None
            for x, y in ring[:-1]:               # the last point repeats the first
                pt = (round(x, 4), round(y, 4))
                if pt != last:
                    flat += pt
                last = pt
            if len(flat) >= 6:
                rings.append(flat)
        out[key_of[f]] = rings
    OUTPUT.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(out)} counties, {OUTPUT.stat().st_size / 1e6:.1f} MB")
    print("in the Census file but not jurisdictions.json:", sorted(set(shapes) - set(key_of)) or "none")
    print("in jurisdictions.json but without a boundary:", [k for k in jur if k not in out] or "none")
    c = Boundaries(out)
    wrong = [(k, got) for k, j in jur.items() if (got := c.find(j["centroid_lat"], j["centroid_lng"])) != k]
    print(f"county centers found in their own county: {len(jur) - len(wrong)} of {len(jur)}; others: {wrong}")


if __name__ == "__main__":
    main()
