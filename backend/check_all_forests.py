"""
Check fire restrictions across ALL 16 national forests (original 10 + the 6
eastern forests added in migration 002). We validated the parser against the
first ten but never re-ran it after expanding — Fremont-Winema exposed that
gap. This surfaces every forest the parser mishandles, so we fix against the
full spread of reality instead of one example.
"""

import time
from burn_bans import check_fire_restrictions

FORESTS = [
    ('Mount Hood NF', 'mthood'),
    ('Willamette NF', 'willamette'),
    ('Deschutes NF', 'deschutes'),
    ('Siuslaw NF', 'siuslaw'),
    ('Umpqua NF', 'umpqua'),
    ('Ochoco NF', 'ochoco'),
    ('Rogue River-Siskiyou NF', 'rogue-siskiyou'),
    ('Gifford Pinchot NF', 'giffordpinchot'),
    ('Olympic NF', 'olympic'),
    ('Mount Baker-Snoqualmie NF', 'mbs'),
    # the six added in migration 002
    ('Umatilla NF', 'umatilla'),
    ('Fremont-Winema NF', 'fremont-winema'),
    ('Wallowa-Whitman NF', 'wallowa-whitman'),
    ('Malheur NF', 'malheur'),
    ('Okanogan-Wenatchee NF', 'okanogan-wenatchee'),
    ('Colville NF', 'colville'),
]

SYMBOL = {'restricted': 'FIRE', 'expired': ' -- ', 'none_found': ' oo ', 'unknown': ' ?? '}

def main():
    print('=' * 74)
    print('FIRE RESTRICTION CHECK — all 16 national forests')
    print('=' * 74)
    counts = {}
    for name, slug in FORESTS:
        r = check_fire_restrictions(slug)
        counts[r['status']] = counts.get(r['status'], 0) + 1
        mark = SYMBOL.get(r['status'], '????')
        stage = f"  [Stage {r.get('stage')}]" if r.get('stage') else ''
        print(f"\n[{mark}] {name}  ({slug}){stage}")
        print(f"      status: {r['status']}")
        print(f"      detail: {r.get('detail','-')}")
        if r.get('start') or r.get('end'):
            print(f"      window: {r.get('start')} -> {r.get('end')}")
        time.sleep(1)
    print('\n' + '=' * 74)
    print('SUMMARY')
    for s, n in sorted(counts.items()):
        print(f"  {SYMBOL.get(s,'?')} {s:12} {n}")
    print('=' * 74)

if __name__ == '__main__':
    main()