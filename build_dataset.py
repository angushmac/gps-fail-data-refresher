#!/usr/bin/env python3
"""Builds the airfield data files that the GPS FAIL app downloads.

Reads OurAirports CSVs (public domain), applies your hand-verified overlay, and writes
  docs/data/index.json            one entry per country file, with its bounding box
  docs/data/airfields-<CC>.json   schema gps-fail-airfields/1, one per country

Python 3 standard library only.
Usage: build_dataset.py --src DIR --overlay DIR --out DIR [--countries GB,IE,FR,...]
"""
import argparse, csv, json, datetime, os, sys

M2FT = 3.28084
KEEP_TYPES = {'small_airport', 'medium_airport', 'large_airport'}   # no heliports, seaplane bases or closed fields
CATEGORY = {'large_airport': 'airport', 'medium_airport': 'airport', 'small_airport': 'airfield'}
# OurAirports frequency types -> app types. Anything else (ATIS, GND, CLD, ...) is skipped.
FTYPE = {'TWR': 'TWR', 'TOWER': 'TWR', 'APP': 'APP', 'APPROACH': 'APP', 'DEP': 'APP', 'RADAR': 'RAD', 'RAD': 'RAD',
         'AFIS': 'AFIS', 'A/G': 'A/G', 'AG': 'A/G', 'CTAF': 'CTAF', 'UNICOM': 'UNIC', 'UNIC': 'UNIC', 'INFO': 'INFO', 'FSS': 'INFO'}
DEFAULT_COUNTRIES = 'GB,IE,FR,BE,NL,DE,DK,NO,SE,ES,PT,CH,LU,IM,JE,GG'

def airac(d):
    """AIRAC cycle effective on or before date d (28-day cycles; 2501 took effect 2025-01-23)."""
    ref = datetime.date(2025, 1, 23)
    start = ref + datetime.timedelta(days=28 * ((d - ref).days // 28))
    first = start
    while (first - datetime.timedelta(days=28)).year == start.year: first -= datetime.timedelta(days=28)
    n = (start - first).days // 28 + 1
    return '%02d%02d' % (start.year % 100, n), start, start + datetime.timedelta(days=27)

def read(path):
    with open(path, newline='', encoding='utf-8') as f: return list(csv.DictReader(f))

def mhz_ok(s):
    try: v = float(s)
    except ValueError: return False
    return 108 <= v < 137

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True); ap.add_argument('--overlay', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--countries', default=DEFAULT_COUNTRIES); ap.add_argument('--today')
    a = ap.parse_args()
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
    cyc, vfrom, vto = airac(today)
    want = [c.strip().upper() for c in a.countries.split(',') if c.strip()]

    freqs = {}
    fp = os.path.join(a.src, 'airport-frequencies.csv')
    if os.path.exists(fp):
        for r in read(fp):
            t = FTYPE.get((r.get('type') or '').strip().upper()); m = (r.get('frequency_mhz') or '').strip()
            if not t or not mhz_ok(m): continue
            m = '%.3f' % float(m)
            lst = freqs.setdefault(r['airport_ident'], [])
            if not any(x['mhz'] == m and x['type'] == t for x in lst): lst.append({'type': t, 'mhz': m})
    runways = {}
    rp = os.path.join(a.src, 'runways.csv')
    if os.path.exists(rp):
        for r in read(rp):
            if r.get('closed') == '1': continue
            runways.setdefault(r['airport_ident'], []).append(
                {'id': '%s/%s' % (r.get('le_ident', ''), r.get('he_ident', '')), 'length_m': round(float(r['length_ft']) / M2FT) if r.get('length_ft') else None, 'surface': r.get('surface', '')})

    overlay = {}
    for fn in sorted(os.listdir(a.overlay)) if os.path.isdir(a.overlay) else []:
        if fn.endswith('.json'):
            o = json.load(open(os.path.join(a.overlay, fn), encoding='utf-8'))
            for k, v in o.items():
                if not k.startswith('_'): overlay[k.upper()] = v

    by = {c: [] for c in want}; used = set()
    for r in read(os.path.join(a.src, 'airports.csv')):
        c = (r.get('iso_country') or '').upper()
        if c not in by or r.get('type') not in KEEP_TYPES: continue
        try: lat, lon = float(r['latitude_deg']), float(r['longitude_deg'])
        except (ValueError, KeyError): continue
        ident = (r.get('gps_code') or r.get('ident') or '').upper()
        e = {'id': ident, 'name': r['name'], 'lat': round(lat, 5), 'lon': round(lon, 5),
             'elev_ft': int(float(r['elevation_ft'])) if r.get('elevation_ft') else None,
             'category': CATEGORY[r['type']], 'ppr': False,
             'freq': freqs.get(r['ident'], []), 'runways': runways.get(r['ident'], []),
             'verified': '', 'source': 'OurAirports (not AIP-verified)'}
        ov = overlay.get(ident)
        if ov:
            used.add(ident)
            if ov.get('remove'): continue
            for k, v in ov.items():
                if k in ('freq', 'runways', 'name', 'elev_ft', 'ppr', 'category', 'notes', 'lat', 'lon', 'verified', 'source'): e[k] = v
            if ov.get('verified') and 'source' not in ov: e['source'] = 'UK AIP, checked by owner'
        by[c].append(e)
    for k in overlay:
        if k not in used and not overlay[k].get('remove') and 'lat' in overlay[k] and 'lon' in overlay[k]:   # airfields added only by the overlay
            c = (overlay[k].get('country') or want[0]).upper()
            if c in by:
                e = {'id': k, 'name': k, 'ppr': False, 'category': 'airfield', 'freq': [], 'runways': [], 'verified': '', 'source': 'owner overlay'}
                e.update({q: v for q, v in overlay[k].items() if q != 'country'}); by[c].append(e)

    os.makedirs(a.out, exist_ok=True)
    index = {'schema': 'gps-fail-index/1', 'generated': today.isoformat(), 'airac_cycle': cyc, 'files': []}
    for c, lst in by.items():
        if not lst: continue
        lst.sort(key=lambda x: x['id'] or x['name'])
        doc = {'schema': 'gps-fail-airfields/1', 'dataset': 'Auto %s' % c, 'source': 'OurAirports + owner overlay',
               'airac_cycle': cyc, 'valid_from': vfrom.isoformat(), 'valid_to': vto.isoformat(), 'fields': lst}
        fn = 'airfields-%s.json' % c
        with open(os.path.join(a.out, fn), 'w', encoding='utf-8') as f: json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        index['files'].append({'country': c, 'file': fn, 'count': len(lst), 'verified': sum(1 for x in lst if x['verified']),
                               'bbox': [min(x['lat'] for x in lst), min(x['lon'] for x in lst), max(x['lat'] for x in lst), max(x['lon'] for x in lst)]})
    with open(os.path.join(a.out, 'index.json'), 'w', encoding='utf-8') as f: json.dump(index, f, indent=1)
    print('AIRAC %s: %d files, %d airfields' % (cyc, len(index['files']), sum(x['count'] for x in index['files'])))

if __name__ == '__main__': main()
