#!/usr/bin/env python3
"""
build_wild_plants.py
--------------------
Makes the list that the Add Plant window looks wild plants up in: every species native to at least one of
the 50 states or DC, with its names, family and native states. It has no growing info.
  USDA PLANTS   names and symbols (its complete checklist). Free for any use; asks to be cited.
  Kew's WCVP    accepted names, families and the states where a plant is native. CC BY.

Reads   the checklist, from USDA's website or a copy given with --checklist
Writes  regenesis/data/wild_plants.json, which is part of the app

Usage:
    python3 build_wild_plants.py            # dry run: show counts only
    python3 build_wild_plants.py --write
"""

import argparse
import csv
import io
import json
import re
import urllib.request
from pathlib import Path

from build_open_database import (AREAS, FORMS, GENERA, NO_FLOWERS, STATES, USDA_DATE, WCVP_DATE, plain_name, read_kew,
                                 read_native_states, title)

CHECKLIST = "https://plants.sc.egov.usda.gov/DocumentLibrary/Txt/plantlst.txt"
OUT = Path(__file__).resolve().parent.parent.parent / "regenesis" / "data" / "wild_plants.json"


def species(text):
    """The name without its authors, for a species. None for a variety, a genus or an unnamed hybrid."""
    name = plain_name(text)
    return name if name and "." not in name and not re.search(r"\b(ssp|subsp|var|f)\. ", text) else None


def main():
    ap = argparse.ArgumentParser(description="Build the list of wild plants.")
    ap.add_argument("--write", action="store_true", help="write output (default: dry run)")
    ap.add_argument("--checklist", type=Path, help="a copy of USDA's plantlst.txt")
    args = ap.parse_args()
    if args.checklist:
        text = args.checklist.read_text(encoding="utf-8", errors="replace")
    else:
        request = urllib.request.Request(CHECKLIST, headers={"User-Agent": "generic-client"})
        text = urllib.request.urlopen(request, timeout=60).read().decode("utf-8", "replace")
    usda = {}       # name -> symbol and common name
    for row in csv.DictReader(io.StringIO(text)):
        if not row["Synonym Symbol"] and (name := species(row["Scientific Name with Author"])):
            usda.setdefault(name, (row["Symbol"], title(row["Common Name"] or "")))
    ids, accepted = read_kew(set(usda))
    native = read_native_states(set(ids.values()))
    code = {AREAS.get(short, area): short for short, area in STATES.items()}
    plants = {}
    for name, kew_id in sorted(ids.items(), key=lambda n: accepted[n[1]][0] != n[0]):   # its accepted name first
        states = sorted(code[a] for a in native[kew_id] if a in code)
        official, family = accepted[kew_id]
        if states and official not in plants:
            symbol, common = usda[name]
            plants[official] = [official, "" if name == official else name, common, family, symbol, " ".join(states)]
    families = {p[3] for p in plants.values()}
    data = {"sources": {"USDA PLANTS": USDA_DATE, "Kew WCVP, CC BY": WCVP_DATE},
            "fields": ["scientific", "usda_name", "common", "family", "symbol", "states"],
            "shapes": {k: v for k, v in sorted({**FORMS, **dict.fromkeys(NO_FLOWERS, "none none"), **GENERA}.items())
                       if k in families or k in GENERA},
            "plants": [plants[n] for n in sorted(plants)]}
    out = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('],["', '],\n["')
    print(f"USDA species: {len(usda)}, found at Kew: {len(ids)}, native to a state: {len(plants)}")
    print("without a common name:", sum(not p[2] for p in plants.values()), " size:", f"{len(out.encode()) / 1e6:.1f} MB")
    for name in ("Asclepias syriaca", "Aquilegia canadensis", "Geranium maculatum", "Hypoxis hirsuta"):
        print(plants.get(name))
    if args.write:
        OUT.write_text(out, encoding="utf-8")


if __name__ == "__main__":
    main()
