#!/usr/bin/env python3
"""
build_jurisdictions.py
Builds jurisdictions.json for ReGenesis from two Census Bureau source files.

SOURCE FILES REQUIRED (download manually before running - see README.md):
    county_adjacency.txt        US Census county adjacency file
    county_centroids.csv        US Census county centroid file (Gazetteer)

OUTPUT:
    databases/jurisdictions.json

USAGE:
    python3 build_jurisdictions.py

    To build for specific states only (faster for testing):
    python3 build_jurisdictions.py --states MN WI
"""

import json
import csv
import os
import argparse
import re

# ── Paths ─────────────────────────────────────────────────────────────────────
BUILD_DIR    = os.path.dirname(os.path.abspath(__file__))
ADJACENCY_FILE  = os.path.join(BUILD_DIR, 'county_adjacency.txt')
CENTROIDS_FILE  = os.path.join(BUILD_DIR, 'county_centroids.csv')
OUTPUT_FILE  = os.path.join(BUILD_DIR, '..', '..', 'jurisdictions.json')

# ── FIPS → state abbreviation map ────────────────────────────────────────────
FIPS_TO_STATE = {
    '01':'AL','02':'AK','04':'AZ','05':'AR','06':'CA','08':'CO','09':'CT',
    '10':'DE','11':'DC','12':'FL','13':'GA','15':'HI','16':'ID','17':'IL',
    '18':'IN','19':'IA','20':'KS','21':'KY','22':'LA','23':'ME','24':'MD',
    '25':'MA','26':'MI','27':'MN','28':'MS','29':'MO','30':'MT','31':'NE',
    '32':'NV','33':'NH','34':'NJ','35':'NM','36':'NY','37':'NC','38':'ND',
    '39':'OH','40':'OK','41':'OR','42':'PA','44':'RI','45':'SC','46':'SD',
    '47':'TN','48':'TX','49':'UT','50':'VT','51':'VA','53':'WA','54':'WV',
    '55':'WI','56':'WY','72':'PR'
}

def make_key(state_abbr, county_name):
    """Create jurisdiction key e.g. MN_Olmsted"""
    # Clean county name: remove ' County', ' Parish', ' Borough' etc for key
    name = county_name.strip()
    name = re.sub(r'\s+(County|Parish|Borough|Census Area|Municipality|city|City and Borough)$', '', name, flags=re.IGNORECASE)
    name = name.strip()
    key = f"{state_abbr}_{name}"
    # A city that shares its county's name (e.g. St. Louis, MO) keeps "city" in its key,
    # so that it does not replace the county.
    if county_name.strip().endswith(' city') and key in COUNTY_KEYS:
        key += ' city'
    return key

COUNTY_KEYS = set()  # filled in main(): keys of everything that is not a city

def division_type(county_name, state_abbr):
    """Determine division type from county name suffix."""
    name = county_name.strip()
    if re.search(r'\bParish\b', name, re.IGNORECASE):
        return 'parish'
    if re.search(r'\bBorough\b', name, re.IGNORECASE):
        return 'borough'
    if re.search(r'\bCensus Area\b', name, re.IGNORECASE):
        return 'census_area'
    if re.search(r'\bMunicipality\b', name, re.IGNORECASE):
        return 'municipality'
    if re.search(r'\bCity and Borough\b', name, re.IGNORECASE):
        return 'city_and_borough'
    return 'county'

def clean_display_name(county_name):
    """Remove type suffix for display name."""
    name = county_name.strip()
    name = re.sub(r'\s+(County|Parish|Borough|Census Area|Municipality|City and Borough)$', '', name, flags=re.IGNORECASE)
    return name.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--states', nargs='+', help='Limit to specific state abbreviations e.g. MN WI')
    args = parser.parse_args()
    filter_states = set(args.states) if args.states else None

    # ── Step 1: Load centroids ────────────────────────────────────────────────
    print("Loading centroids...")
    centroids = {}  # fips -> {lat, lng, name, state_abbr}
    with open(CENTROIDS_FILE, encoding='utf-8-sig') as f:
        reader = csv.DictReader(f, delimiter='\t')
        # Strip whitespace from field names
        reader.fieldnames = [h.strip() for h in reader.fieldnames]
        for row in reader:
            # Gazetteer columns: USPS, GEOID, ANSICODE, NAME, ALAND, AWATER, ALAND_SQMI, AWATER_SQMI, INTPTLAT, INTPTLONG
            state_abbr = row.get('USPS', '').strip()
            fips = row.get('GEOID', '').strip()
            name = row.get('NAME', '').strip()
            lat  = row.get('INTPTLAT', '').strip()
            lng  = row.get('INTPTLONG', '').strip()
            if filter_states and state_abbr not in filter_states:
                continue
            if fips and lat and lng:
                centroids[fips] = {
                    'state_abbr': state_abbr,
                    'name': name,
                    'lat': float(lat),
                    'lng': float(lng),
                }
    COUNTY_KEYS.update(make_key(c['state_abbr'], c['name']) for c in centroids.values()
                       if not c['name'].endswith(' city'))
    print(f"  Loaded {len(centroids)} centroids")

    # ── Step 2: Parse adjacency file ──────────────────────────────────────────
    # Format: tab-delimited, first column is "County Name, ST" + FIPS for the
    # county itself, subsequent rows (with empty first col) are neighbors.
    print("Parsing adjacency file...")
    adjacency = {}  # fips -> list of neighbor fips

    current_fips = None
    with open(ADJACENCY_FILE, encoding='latin-1') as f:
        for line in f:
            parts = line.rstrip('\n').split('\t')
            # Line has 4 parts: county_name, fips, neighbor_name, neighbor_fips
            if len(parts) < 4:
                continue
            own_name, own_fips, nbr_name, nbr_fips = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()

            if own_fips:  # New county block
                current_fips = own_fips
                if current_fips not in adjacency:
                    adjacency[current_fips] = []

            if current_fips and nbr_fips and nbr_fips != current_fips:
                adjacency[current_fips].append(nbr_fips)

    print(f"  Loaded adjacency for {len(adjacency)} counties")

    # ── Step 3: Build jurisdictions dict ──────────────────────────────────────
    print("Building jurisdictions.json...")
    jurisdictions = {}

    for fips, info in centroids.items():
        state_abbr = info['state_abbr']
        raw_name   = info['name']
        display    = clean_display_name(raw_name)
        key        = make_key(state_abbr, raw_name)
        div_type   = division_type(raw_name, state_abbr)

        # Resolve neighbor FIPS to jurisdiction keys
        neighbor_fips = adjacency.get(fips, [])
        neighbor_keys = []
        for nfips in neighbor_fips:
            if nfips in centroids:
                n = centroids[nfips]
                neighbor_keys.append(make_key(n['state_abbr'], n['name']))
            else:
                # Neighbor may be filtered out (different state) — use FIPS state lookup
                nstate = FIPS_TO_STATE.get(nfips[:2], '')
                if nstate:
                    # We don't have the name, store as FIPS placeholder
                    neighbor_keys.append(f"FIPS_{nfips}")

        jurisdictions[key] = {
            'name':           display,
            'state_province': state_abbr,
            'country':        'US',
            'division_type':  div_type,
            'fips':           fips,
            'centroid_lat':   round(info['lat'], 4),
            'centroid_lng':   round(info['lng'], 4),
            'adjacent':       neighbor_keys,
        }

    # ── Step 4: Write output ──────────────────────────────────────────────────
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(jurisdictions, f, indent=2)

    print(f"\nDone! {len(jurisdictions)} jurisdictions written to:")
    print(f"  {OUTPUT_FILE}")

    # Quick sanity check
    if 'MN_Olmsted' in jurisdictions:
        print(f"\nSanity check — MN_Olmsted:")
        print(json.dumps(jurisdictions['MN_Olmsted'], indent=4))


if __name__ == '__main__':
    main()
