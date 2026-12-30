#!/usr/bin/env python3
"""
build_open_database.py
----------------------
Builds a plant database from open sources only, for a public release:
  USDA PLANTS   growing info and county records. Free for any use; asks to be cited.
  Kew's WCVP    accepted names, families and the states where a plant is native. CC BY.
  US Census     counties, their neighbors and outlines (made by the scripts in jurisdictions/).
If databases/plant_properties.json exists, a plant that is also in it keeps its plant_id, so that projects can move
between the two databases.

Reads   databases/OpenStarter/sources/usda_plant_traits.tar.gz    from https://zenodo.org/records/20646743
        databases/OpenStarter/sources/usda_counties.json.gz       from fetch_usda_counties.py
Writes  the rest of databases/OpenStarter/

Usage:
    python3 build_open_database.py            # dry run: show counts only
    python3 build_open_database.py --write
"""

import argparse
import gzip
import json
import re
import shutil
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

DATABASES = Path(__file__).resolve().parent.parent
OUT = DATABASES / "OpenStarter"
SOURCES = OUT / "sources"
WCVP = DATABASES / "POWO_wcvp"
MAIN = DATABASES / "plant_properties.json"
USDA_DATE, WCVP_DATE = "2026-06", "2026-01"

TERMS = {"TO_0000207": "height", "ShadeTolerance": "shade", "MoistureUse": "use", "BloomPeriod": "bloom",
         "TO_0000276": "drought", "AnaerobicSoilTolerance": "wet", "TO_0000537": "color", "PlantHabit": "habit",
         "TO_0002725": "life", "SoilRequirements": "soil"}
LEVELS = {"PATO_0002393": "high", "PATO_0000461": "medium", "PATO_0002394": "low", "260413007": "none"}
COLORS = {"PATO_0000324": "Yellow", "PATO_0000323": "White", "PATO_0000320": "Green", "PATO_0000951": "Purple",
          "PATO_0000322": "Red", "PATO_0000318": "Blue", "PATO_0000953": "Orange"}       # brown is left out
SEASONS = {"Thesaurus.owl#C94730": ("December", "February"), "lateWinter": ("February", "March"),
           "earlySpring": ("March", "April"), "midSpring": ("April", "May"), "lateSpring": ("May", "June"),
           "Thesaurus.owl#C94731": ("April", "June"), "earlySummer": ("June", "July"), "midSummer": ("July", "July"),
           "Thesaurus.owl#C94732": ("June", "August"), "lateSummer": ("August", "September"),
           "Thesaurus.owl#C94733": ("September", "October")}
MOISTURE = ("Dry", "Medium-Dry", "Medium", "Medium-Wet", "Wet")
SPREADS = {"flower": (.55, 1, 3), "grass": (.65, 1, 3), "shrub": (.8, 2, 12), "tree": (.5, 8, 40)}   # part of height, least, most

# Typical flower shape of a family, and of genera that differ from it. A general rule, not checked plant by plant.
FORMS = {"Asteraceae": "composite ray", "Apiaceae": "umbel tight", "Araliaceae": "umbel round", "Apocynaceae": "umbel round",
         "Amaryllidaceae": "umbel round", "Adoxaceae": "umbel tight", "Cornaceae": "umbel tight", "Lamiaceae": "spike bilateral",
         "Plantaginaceae": "spike bilateral", "Scrophulariaceae": "spike bilateral", "Orobanchaceae": "spike bilateral",
         "Verbenaceae": "spike dense", "Campanulaceae": "solitary cup", "Fabaceae": "pea clustered", "Rosaceae": "solitary rounded_5",
         "Ranunculaceae": "solitary rounded_5", "Liliaceae": "solitary pointed_6", "Asparagaceae": "spike regular",
         "Melanthiaceae": "solitary rounded_3", "Iridaceae": "solitary rounded_3", "Alismataceae": "solitary rounded_3",
         "Commelinaceae": "solitary rounded_3", "Onagraceae": "solitary rounded_4", "Papaveraceae": "solitary rounded_4",
         "Brassicaceae": "solitary rounded_4", "Rubiaceae": "solitary rounded_4", "Violaceae": "solitary irregular",
         "Balsaminaceae": "solitary irregular", "Orchidaceae": "solitary irregular", "Ericaceae": "solitary cup",
         "Caprifoliaceae": "solitary tubular", "Bignoniaceae": "solitary tubular", "Convolvulaceae": "solitary tubular",
         "Gentianaceae": "solitary tubular", "Polemoniaceae": "solitary rounded_5", "Magnoliaceae": "solitary cup",
         "Cactaceae": "solitary cup", "Nymphaeaceae": "solitary cup", "Polygonaceae": "spike dense", "Euphorbiaceae": "umbel open",
         "Saxifragaceae": "spike regular", "Hydrangeaceae": "umbel tight", "Anacardiaceae": "panicle loose",
         "Rhamnaceae": "panicle loose", "Oleaceae": "panicle loose", "Amaranthaceae": "spike dense", "Urticaceae": "grass nodding",
         **dict.fromkeys(("Poaceae", "Cyperaceae", "Juncaceae"), "grass feathery"),
         **dict.fromkeys(("Typhaceae", "Fagaceae", "Betulaceae", "Juglandaceae", "Salicaceae", "Myricaceae", "Ulmaceae",
                          "Platanaceae", "Moraceae", "Cannabaceae"), "grass nodding")}
GENERA = {"Solidago": "panicle loose", "Artemisia": "panicle loose", "Eupatorium": "composite discoid", "Eutrochium": "composite discoid",
          "Vernonia": "composite discoid", "Cirsium": "composite discoid", "Liatris": "spike dense", "Echinacea": "composite reflexed",
          "Ratibida": "composite reflexed", "Achillea": "umbel tight", "Monarda": "umbel round", "Lobelia": "spike bilateral",
          "Aquilegia": "solitary tubular", "Delphinium": "spike bilateral", "Thalictrum": "panicle loose", "Actaea": "spike dense",
          "Spiraea": "spike dense", "Aruncus": "panicle loose", "Trillium": "solitary rounded_3", "Baptisia": "pea standard",
          "Lupinus": "pea clustered", "Eriogonum": "umbel round", "Ceanothus": "umbel tight", "Camassia": "spike regular",
          "Yucca": "spike regular", "Chamaenerion": "spike regular", "Eryngium": "umbel round"}
NO_FLOWERS = {"Pinaceae", "Cupressaceae", "Taxaceae", "Ephedraceae", "Equisetaceae", "Polypodiaceae", "Dryopteridaceae",
              "Athyriaceae", "Onocleaceae", "Osmundaceae", "Pteridaceae", "Dennstaedtiaceae", "Thelypteridaceae", "Aspleniaceae",
              "Blechnaceae", "Lycopodiaceae", "Selaginellaceae", "Ophioglossaceae", "Cystopteridaceae", "Woodsiaceae"}
NO_COUNTIES = {"CT", "MD"}     # USDA has few or no county records there, so a plant native to the state counts everywhere in it
AREAS = {"RI": "Rhode I.", "DC": "District of Columbia"}      # Kew's names where they differ
STATES = dict(x.split(":") for x in (
    "AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,CT:Connecticut,DE:Delaware,FL:Florida,GA:Georgia,"
    "HI:Hawaii,ID:Idaho,IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,MD:Maryland,MA:Massachusetts,"
    "MI:Michigan,MN:Minnesota,MS:Mississippi,MO:Missouri,MT:Montana,NE:Nebraska,NV:Nevada,NH:New Hampshire,NJ:New Jersey,"
    "NM:New Mexico,NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,OK:Oklahoma,OR:Oregon,PA:Pennsylvania,RI:Rhode Island,"
    "SC:South Carolina,SD:South Dakota,TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VA:Virginia,WA:Washington,WV:West Virginia,"
    "WI:Wisconsin,WY:Wyoming,DC:District of Columbia").split(","))


def plain_name(text):
    """The name without its authors. None if it is not a species or a variety of one."""
    words = text.replace("×", "x ").split()
    if len(words) < 2 or not re.match(r"^[a-z][a-z-]+$", words[1]):
        return None
    name = " ".join(words[:2])
    for mark, use in (("ssp.", "subsp."), ("subsp.", "subsp."), ("var.", "var.")):
        if mark in words and words.index(mark) + 1 < len(words):
            return f"{name} {use} {words[words.index(mark) + 1]}"
    return name


def read_traits():
    """USDA symbol -> name and growing info, for plants that have sun, moisture, height and bloom time."""
    with tarfile.open(SOURCES / "usda_plant_traits.tar.gz") as tar:
        def rows(name):
            file = tar.extractfile(f"./{name}")
            next(file)
            return (line.decode("utf-8", "replace").rstrip("\n").split("\t") for line in file)
        names = {r[0]: plain_name(r[2]) for r in rows("taxon.tab")}
        plant_of = {r[0]: r[1] for r in rows("occurrence_specific.tab")}
        info = defaultdict(lambda: defaultdict(list))
        for r in rows("measurement_or_fact_specific.tab"):
            if len(r) > 6 and (field := TERMS.get(r[5].rsplit("/", 1)[-1])):
                info[plant_of.get(r[1])][field].append(r[6].rsplit("/", 1)[-1])
    return {s: {"name": names[s], **f} for s, f in info.items()
            if names.get(s) and f.get("height") and f.get("shade") and f.get("bloom") and (f.get("drought") or f.get("use"))}


def other_spellings(name):
    """Where else to look if Kew lacks a name: the species of a variety, and "gerardi" for "gerardii"."""
    species = " ".join(name.split()[:2])
    return [n for n in (species, species[:-1] if species.endswith("ii") else species + "i" if species.endswith("i") else species)
            if n != name]


def read_kew(names):
    """Name -> Kew's ID of the accepted plant, and that ID -> accepted name and family."""
    found, accepted = defaultdict(list), {}
    wanted = set(names).union(*map(other_spellings, names))
    with open(WCVP / "wcvp_names.csv", encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("|")
        own, name, status, target, family = (head.index(h) for h in
                                             ("plant_name_id", "taxon_name", "taxon_status", "accepted_plant_name_id", "family"))
        for line in f:
            c = line.rstrip("\n").split("|")
            if c[status] == "Accepted":
                accepted[c[own]] = (c[name], c[family])
            if c[name] in wanted:
                found[c[name]].append((c[status], c[target].strip() or c[own]))

    def settle(n):
        # A name can have been given to several plants. The accepted use counts, then the valid older one.
        for rank in ("Accepted", "Synonym"):
            if best := {i for s, i in found[n] if s == rank}:
                return best.pop() if len(best) == 1 else None
    ids = {n: next((i for m in (n, *(() if found[n] else other_spellings(n))) if (i := settle(m)) in accepted), None) for n in names}
    return {n: i for n, i in ids.items() if i}, accepted


def read_native_states(kew_ids):
    native = defaultdict(set)
    with open(WCVP / "wcvp_distribution.csv", encoding="utf-8") as f:
        next(f)
        for line in f:
            c = line.rstrip("\n").split("|")
            if c[1] in kew_ids and c[8] == c[9] == "0":
                native[c[1]].add(c[7])
    return native


def moisture(info):
    low = {"high": 0, "medium": 1, "low": 2, "none": 3}.get(LEVELS.get(info.get("drought", [""])[0]), 2)
    high = {"high": 4, "medium": 4, "low": 3, "none": 2}.get(LEVELS.get(info.get("wet", [""])[0]), 3)
    return list(MOISTURE[min(low, high):max(low, high) + 1])


def sun(info):
    shade, drought = LEVELS.get(info["shade"][0]), LEVELS.get(info.get("drought", [""])[0])
    if shade == "high":
        return (["full sun"] if drought in ("high", "medium") else []) + ["part shade", "shade"]
    return ["full sun", "part shade"] if shade == "medium" else ["full sun"]


def height_ft(info):
    """The largest height. Some wildflowers are said to be 20 ft tall or so: those are inches."""
    height, habits = max(map(float, info["height"])), set(info.get("habit", ()))
    return round(height / 12 if 12 < height <= 60 and habits <= {"forbHerb", "subshrub"} else height, 1)


def kind(info):
    habits = set(info.get("habit", ()))
    return "grass" if "graminoid" in habits else "tree" if ("tree" in habits and height_ft(info) > 15) or height_ft(info) > 40 else (
        "flower" if "forbHerb" in habits else "shrub")


def title(name):
    """"black-eyed Susan" -> "Black-eyed Susan"."""
    return " ".join(w[:1].upper() + w[1:] for w in name.split())


def entry(plant_id, symbol, info, profile, accepted, family, other):
    height = height_ft(info)
    part, least, most = SPREADS[kind(info)]
    spread = round(min(most, max(least, height * part)) * 2) / 2
    genus = accepted.split()[0]
    form = "none none" if family in NO_FLOWERS else GENERA.get(genus) or FORMS.get(family, "solitary rounded_5")
    base, variant = form.split()
    colors = [COLORS[c] for c in info.get("color", ()) if c in COLORS]
    when = [SEASONS[b] for b in info["bloom"] if b in SEASONS]
    names = [title(n) for n in dict.fromkeys(filter(None, [profile.get("CommonName"), *(profile.get("OtherCommonNames") or ())]))]
    life = next((x for x in ("perennial", "biennial", "annual") if x in info.get("life", ())), "")
    return {"plant_id": plant_id, "scientific_name": info["name"], "accepted_name": accepted, "accepted_genus": genus,
            "synonyms": sorted({n for n in other if n not in (info["name"], accepted)}), "common_names": names, "genus": genus,
            "family": family, "life_cycle": life, "sun": sun(info), "soil_moisture": moisture(info), "height_min_ft": height,
            "height_max_ft": height, "spread_min_ft": spread, "spread_max_ft": spread, "spread_estimated": True,
            "bloom_start": when[0][0] if when else None, "bloom_end": when[-1][1] if when else None,
            "bloom_color": colors, "bloom_color_main": colors[0] if colors and base not in ("grass", "none") else None,
            "bloom_form_base": base, "bloom_form_variant": variant, "usda_symbol": symbol,
            "web_page": f"https://plants.usda.gov/plant-profile/{symbol}", "schema_version": "0.4",
            "data_sources": {"USDA_PLANTS": USDA_DATE, "Kew_WCVP": WCVP_DATE}}


# What sources.json says, which the app shows. A new source must be added here before its data is used.
CREDITS = [
    {"name": "USDA PLANTS Database", "gives": "Growing info, common names, web pages and county records",
     "terms": "Not copyrighted, free for any use", "link": "https://plants.usda.gov",
     "citation": "USDA, NRCS. 2026. The PLANTS Database (https://plants.usda.gov). National Plant Data Team, Greensboro, NC USA."},
    {"name": "Encyclopedia of Life", "gives": "The file that USDA's growing info was taken from",
     "terms": "The data is USDA's", "link": "https://doi.org/10.5281/zenodo.20646743",
     "citation": "Encyclopedia of Life. 2026. USDA PLANTS structured data DwCA. Zenodo."},
    {"name": "World Checklist of Vascular Plants, Royal Botanic Gardens, Kew", "gives": "Accepted names, families and native states",
     "terms": "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). ReGenesis selected and combined the data",
     "link": "https://doi.org/10.34885/rvc3-4d77",
     "citation": "Govaerts R (ed.). 2026. WCVP: World Checklist of Vascular Plants, version 15. Facilitated by the Royal Botanic "
                 "Gardens, Kew. Accessed 06 Jan 2026."},
    {"name": "U.S. Census Bureau", "gives": "Counties, their neighbors and outlines", "terms": "Public domain",
     "link": "https://www.census.gov/geographies/mapping-files.html"}]


def main():
    ap = argparse.ArgumentParser(description="Build the open plant database.")
    ap.add_argument("--write", action="store_true", help="write output (default: dry run)")
    args = ap.parse_args()

    traits = read_traits()
    with gzip.open(SOURCES / "usda_counties.json.gz", "rt", encoding="utf-8") as f:
        usda = json.load(f)
    ours = json.loads(MAIN.read_text(encoding="utf-8")).values() if MAIN.exists() else ()
    ids, accepted = read_kew({t["name"] for t in traits.values()} | {p["accepted_name"] for p in ours})
    known = {ids[p["accepted_name"]]: p for p in ours if p["accepted_name"] in ids}
    native = read_native_states(set(ids.values()))
    places = json.loads((DATABASES / "jurisdictions.json").read_text(encoding="utf-8"))
    by_fips, by_state = {str(p["fips"]).zfill(5): key for key, p in places.items()}, defaultdict(set)
    for key, place in places.items():
        by_state[place["state_province"]].add(key)

    same = defaultdict(list)        # USDA may list a plant and its varieties; Kew may join them
    skipped = Counter()
    for symbol, info in traits.items():
        if info["name"] not in ids:
            skipped["name unclear in Kew's list"] += 1
        elif symbol not in usda:
            skipped["no USDA county file"] += 1
        else:
            same[ids[info["name"]]].append(symbol)

    plants, ranges, unplaced, unknown = {}, defaultdict(dict), Counter(), Counter()
    for kew, symbols in same.items():
        name, family = accepted[kew]
        symbol = min(symbols, key=lambda s: (traits[s]["name"] != name, len(traits[s]["name"]), s))
        counties, states = set(), set()
        for s in symbols:
            states |= set(usda[s]["states"])
            for fips in usda[s]["counties"]:
                if fips in by_fips:
                    counties.add(by_fips[fips])
                else:
                    unknown[fips[:2]] += 1
        found = {}
        for state, area in STATES.items():
            if AREAS.get(state, area) in native[kew]:
                here = counties & by_state[state]
                if state in NO_COUNTIES and (here or area in states):
                    here = by_state[state]
                elif not here and area in states:
                    unplaced[state] += 1        # recorded in the state, but nobody noted where; left out there
                if here:
                    found[state] = sorted(here)
        if not found:
            skipped["not native in the 50 states, or no records there"] += 1
            continue
        old = known.get(kew)
        plant_id = old["plant_id"] if old else f"USDA-{symbol}"
        other = [traits[s]["name"] for s in symbols] + ([old["scientific_name"]] if old else [])
        plant = entry(plant_id, symbol, traits[symbol], usda[symbol], name, family, other)
        if old and old.get("water_depths"):
            plant["water_depths"] = old["water_depths"]        # set by assign_water_depths.py from published guides
        if height_ft(traits[symbol]) * 6 < max(map(float, traits[symbol]["height"])):
            print(f"  height of {plant['common_names'][0]} read as inches: {max(map(float, traits[symbol]['height'])):g}")
        plants[name.lower().replace(" ", "_").replace(".", "")] = plant
        for state, keys in found.items():
            ranges[state][plant_id] = {"scientific_name": plant["scientific_name"], "native_jurisdictions": keys,
                                       "source": "USDA PLANTS county records, in states where Kew's WCVP lists it as native",
                                       "last_updated": USDA_DATE}

    print(f"{len(traits)} plants with full growing info, {len(plants)} in the database; left out: {dict(skipped)}")
    print(f"{sum(p['plant_id'].startswith('RG-') for p in plants.values())} are also in our main database")
    print("without a common name:", sum(not p["common_names"] for p in plants.values()))
    print("left out for lack of a county, plants by state:", unplaced.most_common(12))
    print("unknown county codes by state:", unknown.most_common(8))
    print("fewest plants:", sorted((len(ranges[s]), s) for s in STATES)[:8])
    if not args.write:
        print("Dry run. Use --write to write the files.")
        return
    (OUT / "plant_locations").mkdir(parents=True, exist_ok=True)
    (OUT / "plant_properties.json").write_text(json.dumps(dict(sorted(plants.items())), indent=1, ensure_ascii=False), encoding="utf-8")
    for state, found in ranges.items():
        (OUT / "plant_locations" / f"{state}_locations.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    for name in ("jurisdictions.json", "county_boundaries.json"):
        shutil.copy(DATABASES / name, OUT / name)
    (OUT / "sources.json").write_text(json.dumps({"sources": CREDITS}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Written to {OUT}")


if __name__ == "__main__":
    main()
