#!/usr/bin/env python3
"""
fetch_usda_growing.py
---------------------
Downloads the growing info ("characteristics") of plants from USDA PLANTS (plants.usda.gov), for every plant in
databases/OpenStarter/sources/usda_counties.json.gz, and packs it into sources/usda_growing.json.gz.

It asks for one plant at a time in two lines, with pauses, so about 1,900 plants take a quarter of an hour. Answers are
kept in sources/usda_growing_pages/, so after an interruption it goes on where it stopped.

Usage:
    python3 fetch_usda_growing.py
"""

import gzip
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from build_open_database import SOURCES

API = "https://plantsservices.sc.egov.usda.gov/api/PlantCharacteristics"
PROFILES, PAGES = SOURCES / "usda_pages", SOURCES / "usda_growing_pages"
PAUSE, TRIES = .2, 3


def profile(symbol):
    return json.loads((PROFILES / f"{symbol}.json").read_text(encoding="utf-8"))


def fetch(symbol):
    """Why it failed, or None."""
    page = PAGES / f"{symbol}.json"
    if page.exists():
        return None
    for attempt in range(TRIES):
        try:
            request = urllib.request.Request(f"{API}/{profile(symbol)['Id']}", headers={"User-Agent": "generic-client"})
            with urllib.request.urlopen(request, timeout=25) as answer:
                rows = json.loads(answer.read().decode("utf-8", "replace"))
            page.write_text(json.dumps(rows), encoding="utf-8")
            time.sleep(PAUSE)
            return None
        except (OSError, ValueError, KeyError) as error:
            reason = f"{symbol}: {error!r}"
            time.sleep(5 * (attempt + 1))
    return reason


def pack(symbol):
    """Name, habits, life span and characteristics of the plant itself, not of its cultivars."""
    about = profile(symbol)
    rows = json.loads((PAGES / f"{symbol}.json").read_text(encoding="utf-8"))
    return {"name": about["ScientificName"], "habits": about.get("GrowthHabits") or [], "life": about.get("Durations") or [],
            **{r["PlantCharacteristicName"]: r["PlantCharacteristicValue"] for r in rows if not r["CultivarName"] and not r["SynonymName"]}}


def main():
    PAGES.mkdir(parents=True, exist_ok=True)
    with gzip.open(SOURCES / "usda_counties.json.gz", "rt", encoding="utf-8") as f:
        symbols = sorted(json.load(f))
    with ThreadPoolExecutor(2) as pool:
        failed = [r for r in pool.map(fetch, symbols) if r]
    done = {s: pack(s) for s in symbols if (PAGES / f"{s}.json").exists()}
    with gzip.open(SOURCES / "usda_growing.json.gz", "wt", encoding="utf-8") as f:
        json.dump(done, f)
    print(f"{len(done)} of {len(symbols)} plants. Failed: {failed or 'none'}")


if __name__ == "__main__":
    main()
