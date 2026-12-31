#!/usr/bin/env python3
"""
fetch_bloom_months.py
---------------------
Counts when plants were seen in flower in and near the United States, from PhenoVision: flowers that a computer found in
the dated photos of iNaturalist (Phenobase, 2025, CC BY 4.0, https://zenodo.org/records/15306421).

The file has 12.9 GB. It is read in pieces and not kept; only the counts are, in
databases/OpenStarter/sources/bloom_counts.json.gz:
    species -> "latitude,longitude" of the corner of an area of 4 by 4 degrees -> quarter of a month (0 to 47) -> observations
It takes about an hour. Each piece's counts are kept in sources/bloom_parts/, so it goes on where it stopped.

Usage:
    python3 fetch_bloom_months.py
"""

import csv
import gzip
import json
import time
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://zenodo.org/records/15306421/files/annotations_all_w_headers_9cf8ad8.csv?download=1"
SIZE, PIECE, TAIL, LINES, TRIES = 12_870_774_006, 32_000_000, 10_000, 6, 5
SOURCES = Path(__file__).resolve().parent.parent / "OpenStarter" / "sources"
PARTS = SOURCES / "bloom_parts"
DATE, DAY, LAT, LNG, SPECIES, TRAIT, OBSERVATION = 2, 3, 5, 6, 11, 14, 17
AREAS = ((24, 50, -125, -66), (51, 72, -180, -129), (18, 23, -161, -154))       # south, north, west, east


def read(start, end):
    request = urllib.request.Request(URL, headers={"User-Agent": "generic-client", "Range": f"bytes={start}-{end - 1}"})
    with urllib.request.urlopen(request, timeout=90) as answer:
        if answer.status != 206:
            raise OSError(f"answer {answer.status} instead of a part of the file")
        return answer.read()


def lines_of(data, first, length):
    """The lines that start in this piece. The last one may end in the next, so some of that was read too."""
    at = 0 if first else data.find(b"\n") + 1 or len(data)
    while at <= length and at < len(data):
        end = data.find(b"\n", at)
        yield data[at:end if end >= 0 else len(data)].decode("utf-8", "replace")
        if end < 0:
            return
        at = end + 1


def count(lines):
    """[species, area, quarter of a month] -> observations, each counted once however many photos it has."""
    seen, found, rows = set(), Counter(), 0
    for row in csv.reader(line for line in lines if line):
        rows += 1
        if len(row) <= OBSERVATION or row[TRAIT] != "flower" or row[OBSERVATION] in seen:
            continue
        try:
            lat, lng = float(row[LAT]), float(row[LNG])
            _, month, day = map(int, row[DATE].split("-"))
        except ValueError:
            continue
        if any(s < lat < n and w < lng < e for s, n, w, e in AREAS):
            seen.add(row[OBSERVATION])
            found[f"{row[SPECIES]}|{lat // 4 * 4:g},{lng // 4 * 4:g}|{(month - 1) * 4 + min((day - 1) // 8, 3)}"] += 1
    return rows, found


def fetch(number):
    part = PARTS / f"{number}.json"
    if part.exists():
        return None
    start = number * PIECE
    length = min(PIECE, SIZE - start)
    for attempt in range(TRIES):
        try:
            data = read(start, min(start + length + TAIL, SIZE))
            rows, found = count(lines_of(data, number == 0, length))
            part.with_suffix(".tmp").write_text(json.dumps({"rows": rows, "found": found}), encoding="utf-8")
            part.with_suffix(".tmp").rename(part)
            return None
        except (OSError, ValueError) as error:
            reason = f"piece {number}: {error!r}"
            time.sleep(10 * (attempt + 1))
    return reason


def main():
    PARTS.mkdir(parents=True, exist_ok=True)
    numbers = range(-(-SIZE // PIECE))
    with ThreadPoolExecutor(LINES) as pool:
        failed = [r for r in pool.map(fetch, numbers) if r]
    if failed:
        raise SystemExit(f"Run it again. Failed: {failed}")
    total, rows = defaultdict(lambda: defaultdict(Counter)), 0
    for number in numbers:
        part = json.loads((PARTS / f"{number}.json").read_text(encoding="utf-8"))
        rows += part["rows"]
        for key, n in part["found"].items():
            species, area, quarter = key.split("|")
            total[species][area][quarter] += n
    with gzip.open(SOURCES / "bloom_counts.json.gz", "wt", encoding="utf-8") as f:
        json.dump(total, f, sort_keys=True)
    print(f"{rows:,} rows read, {sum(n for a in total.values() for q in a.values() for n in q.values()):,} observations "
          f"of {len(total):,} species in flower")


if __name__ == "__main__":
    main()
