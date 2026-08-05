"""
Enumerate the ODF Fire MapServer.

Layer 4 (Regulated Use Areas) gave us zone codes — Tillamook is NW-3,
Clatsop NW-2, Santiam CM-1, Elliott CS-2 — but no restriction status. The
zone code is a join key; we need whatever it joins to.

The service lists layer IDs up to 17 but only described nine of them, so
there are layers we haven't seen. This lists everything (layers AND tables),
then dumps fields for anything whose name looks restriction-related.

Usage:
    python odf_layers.py
"""

import requests

HEADERS = {
    'User-Agent': 'Fieldnote camping app (personal project; contact: your-email@example.com)'
}

SERVICE = 'https://gis.odf.oregon.gov/ags1/rest/services/WebMercator/Fire/MapServer'

# Names worth a closer look
INTERESTING = ['restrict', 'regulat', 'closure', 'danger', 'use', 'ifpl', 'season', 'level']


def get_json(url, **params):
    params['f'] = 'json'
    resp = requests.get(url, params=params, headers=HEADERS, timeout=25)
    if resp.status_code != 200:
        return None
    return resp.json()


def dump_fields(kind, lid, name):
    data = get_json(f'{SERVICE}/{lid}')
    if not data or 'error' in data:
        print(f'      ⚠ could not read {kind} {lid}')
        return

    print(f'\n    ── {kind} {lid}: {name}')
    print(f'       type: {data.get("type")}   geometry: {data.get("geometryType", "—")}')

    fields = data.get('fields', [])
    if not fields:
        print('       (no fields)')
        return

    for f in fields:
        fname = f['name']
        if fname.lower().startswith('shape') or fname.lower() in ('objectid', 'objectid_1', 'globalid'):
            continue
        print(f'       {fname:34} {f["type"].replace("esriFieldType",""):12} {f.get("alias","")}')
        domain = f.get('domain')
        if domain and domain.get('codedValues'):
            for cv in domain['codedValues']:
                print(f'           {cv["code"]!r:5} = {cv["name"]}')


def main():
    print('=' * 74)
    print('ODF FIRE MAPSERVER — FULL LAYER/TABLE ENUMERATION')
    print('=' * 74)

    root = get_json(SERVICE)
    if not root:
        print('Could not read service root.')
        return

    layers = root.get('layers', [])
    tables = root.get('tables', [])

    print(f'\nLAYERS ({len(layers)}):')
    for l in layers:
        print(f'  [{l["id"]:>2}] {l["name"]}')

    print(f'\nTABLES ({len(tables)}):')
    if not tables:
        print('  (none)')
    for t in tables:
        print(f'  [{t["id"]:>2}] {t["name"]}')

    # Now dump fields for anything interesting
    print('\n' + '=' * 74)
    print('FIELDS FOR RESTRICTION-LIKE LAYERS/TABLES')
    print('=' * 74)

    for l in layers:
        if any(k in l['name'].lower() for k in INTERESTING):
            dump_fields('layer', l['id'], l['name'])

    for t in tables:
        if any(k in t['name'].lower() for k in INTERESTING):
            dump_fields('table', t['id'], t['name'])

    print('\n' + '=' * 74)
    print('Looking for: something keyed on REG_U_A (NW-3, CM-1, ...) with a')
    print('current restriction level. Paste this back.')
    print('=' * 74)


if __name__ == '__main__':
    main()
