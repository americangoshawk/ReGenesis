#!/usr/bin/env python3
"""
fetch_usda_counties.py
----------------------
Downloads names and county records from USDA PLANTS (plants.usda.gov) for every plant in
databases/OpenStarter/sources/usda_counties.json.gz, and packs them into that file again.

It asks for one plant at a time in two lines, with pauses, so about 1,900 plants take half an hour. Answers are
kept in databases/OpenStarter/sources/usda_pages/, so after an interruption it goes on where it stopped.

Usage:
    python3 fetch_usda_counties.py
"""

import csv
import gzip
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from build_open_database import SOURCES

API = "https://plantsservices.sc.egov.usda.gov/api/PlantProfile"
PAGES = SOURCES / "usda_pages"
PAUSE, TRIES = .2, 3
KEEP = ("Id", "AcceptedId", "Symbol", "ScientificName", "CommonName", "OtherCommonNames", "NativeStatuses", "Rank",
        "Durations", "GrowthHabits")


def ask(url, body=None):
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                     headers={"User-Agent": "generic-client", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=25) as answer:
        text = answer.read().decode("utf-8", "replace")
    time.sleep(PAUSE)
    return text


def fetch(symbol):
    """Why it failed, or None."""
    page = PAGES / f"{symbol}.json"
    if page.exists():
        return None
    for attempt in range(TRIES):
        try:
            profile = json.loads(ask(f"{API}?symbol={symbol}"))
            records = ask(f"{API}/getDownloadDistributionDocumentation", {"MasterId": profile.get("AcceptedId") or profile["Id"]})
            page.write_text(json.dumps({**{k: profile.get(k) for k in KEEP}, "csv": records}), encoding="utf-8")
            return None
        except (OSError, ValueError, KeyError) as error:
            reason = f"{symbol}: {error!r}"
            time.sleep(5 * (attempt + 1))
    return reason


def pack(symbol):
    """Names, and the U.S. states and counties (as FIPS codes) where it is recorded."""
    page = json.loads((PAGES / f"{symbol}.json").read_text(encoding="utf-8"))
    states, counties = set(), set()
    for row in csv.reader(page["csv"].splitlines()[2:]):
        if len(row) >= 6 and row[1].strip() == "United States":
            states.add(row[2].strip())
            if row[5].strip():
                counties.add(row[3].strip().zfill(2) + row[5].strip().zfill(3))
    return {"CommonName": page["CommonName"], "OtherCommonNames": page["OtherCommonNames"],
            "states": sorted(states), "counties": sorted(counties)}


def main():
    PAGES.mkdir(parents=True, exist_ok=True)
    with gzip.open(SOURCES / "usda_counties.json.gz", "rt", encoding="utf-8") as f:
        symbols = sorted(json.load(f))      # the plants for which USDA has growing info; add symbols there to get more
    with ThreadPoolExecutor(2) as pool:
        failed = [r for r in pool.map(fetch, symbols) if r]
    done = {s: pack(s) for s in symbols if (PAGES / f"{s}.json").exists()}
    with gzip.open(SOURCES / "usda_counties.json.gz", "wt", encoding="utf-8") as f:
        json.dump(done, f)
    print(f"{len(done)} of {len(symbols)} plants. Failed: {failed or 'none'}")


if __name__ == "__main__":
    main()
