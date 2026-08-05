"""
Fire rules per region — scraped where that's reliable, link-out where it isn't.

WHY THE ASYMMETRY:

The 10 national forests all publish alerts at /r06/{slug}/alerts in one
consistent format, so a single parser covers all ten. Good ratio, and
burn_bans.py is validated against every one of them.

The 6 state forests have no equivalent. Oregon's ODF map is a router, not a
data source: it tells you which district you're in and hands you a PDF. Four
forests would need four-plus scrapers, one of them a PDF parser, each
breaking independently. Worse, Oregon land ownership is a checkerboard — a
single representative coordinate can land on BLM or private land and give a
confidently wrong answer about who governs fires there. Weather varies
smoothly across space; jurisdiction does not.

So: scrape where one parser covers ten forests, link out where six forests
would need six parsers and still be wrong. The app never claims to know what
it can't.

NOT a filter. Eight of ten forests have active bans right now — a "no burn
ban" checkbox would return zero results all summer. A ban isn't a reason not
to go, it's a thing to know before you go. It's a badge.
"""

import time
from datetime import date

from burn_bans import check_fire_restrictions

# Confirmed live by discover_slugs.py — all ten resolved on first candidate.
USFS_SLUGS = {
    'Mount Hood National Forest': 'mthood',
    'Willamette National Forest': 'willamette',
    'Deschutes National Forest': 'deschutes',
    'Siuslaw National Forest': 'siuslaw',
    'Umpqua National Forest': 'umpqua',
    'Ochoco National Forest': 'ochoco',
    'Rogue River-Siskiyou National Forest': 'rogue-siskiyou',
    'Gifford Pinchot National Forest': 'giffordpinchot',
    'Olympic National Forest': 'olympic',
    'Mount Baker-Snoqualmie National Forest': 'mbs',
}

# ODF's public fire restrictions map. Click your spot, get the district and
# its restrictions PDF. Confirmed working.
ODF_MAP = 'https://gisapps.odf.oregon.gov/firerestrictions/PFR.html'

# WA DNR burn restrictions. Their Commissioner Order bans are binary and
# cover DNR regions (Olympic, Northeast, etc.), not the whole state.
WA_DNR = 'https://dnr.wa.gov/wildfire-resources/outdoor-burning/burn-restrictions'

# Regulated-use zone codes, from the ODF layer-4 point query. Boundaries are
# effectively static, so these are safe to hardcode — and they let the
# link-out name the district instead of being generic.
STATE_FORESTS = {
    'Tillamook State Forest': {'url': ODF_MAP, 'zone': 'NW-3', 'agency': 'ODF'},
    'Clatsop State Forest': {'url': ODF_MAP, 'zone': 'NW-2', 'agency': 'ODF'},
    'Santiam State Forest': {'url': ODF_MAP, 'zone': 'CM-1', 'agency': 'ODF'},
    'Elliott State Forest': {'url': ODF_MAP, 'zone': 'CS-2', 'agency': 'ODF'},
    'Capitol Forest': {'url': WA_DNR, 'zone': None, 'agency': 'WA DNR'},
    'Tahuya State Forest': {'url': WA_DNR, 'zone': None, 'agency': 'WA DNR'},
}

# Burn ban status changes maybe twice a season, so caching for hours is both
# a large speedup and completely correct. Without it, one search would fire
# ~30 requests and take half a minute.
_cache = {}
CACHE_TTL = 6 * 60 * 60  # 6 hours


def _cached(slug):
    hit = _cache.get(slug)
    if hit and (time.time() - hit['at']) < CACHE_TTL:
        return hit['result']
    return None


def _store(slug, result):
    _cache[slug] = {'at': time.time(), 'result': result}


def get_fire_rules(region_name, slug=None):
    """Return display-ready fire rules for a region.

    `slug` should come from the region's database row (the slug column added
    in migration 002). The USFS_SLUGS name map below is kept only as a
    fallback for callers that don't pass one.

    Shape:
        source   — 'usfs' | 'link' | 'none'
        status   — restricted | upcoming | expired | none_found | unknown  (usfs only)
        headline — short string for the badge
        detail   — longer text, may be None
        url      — where a human verifies
        stage    — 1/2/3 or None
        window   — 'Jul 1 – Oct 31' style, or None
        checked_at
    """
    # --- state forests: honest handoff -----------------------------------
    if region_name in STATE_FORESTS:
        s = STATE_FORESTS[region_name]
        zone = f' ({s["zone"]})' if s['zone'] else ''
        return {
            'source': 'link',
            'headline': f'Check {s["agency"]} restrictions{zone}',
            'detail': f'{s["agency"]} publishes fire rules by district, '
                      f'not per forest — check your specific spot.',
            'url': s['url'],
        }

    # --- national forests: the real thing --------------------------------
    slug = slug or USFS_SLUGS.get(region_name)
    if not slug:
        return {'source': 'none', 'headline': 'No fire rule source', 'url': None}

    cached = _cached(slug)
    if cached:
        return cached

    raw = check_fire_restrictions(slug)
    result = _format(raw)
    _store(slug, result)
    return result


def _fmt_date(iso):
    if not iso:
        return None
    try:
        d = date.fromisoformat(iso)
        return d.strftime('%b %-d')
    except Exception:
        return iso


def _format(raw):
    """Turn a burn_bans result into something a card can render."""
    status = raw['status']
    out = {
        'source': 'usfs',
        'status': status,
        'url': raw.get('source_url'),
        'checked_at': raw.get('checked_at'),
        'stage': raw.get('stage'),
        'detail': raw.get('detail'),
        'window': None,
    }

    start = _fmt_date(raw.get('start'))
    end = _fmt_date(raw.get('end'))
    if start:
        if end:
            out['window'] = f'{start} – {end}'
        elif raw.get('end_state') == 'absent':
            out['window'] = f'from {start}, until rescinded'
        else:
            out['window'] = f'from {start}'

    if status == 'restricted':
        stage = raw.get('stage')
        out['headline'] = f'Campfire ban · Stage {stage}' if stage else 'Campfire ban'
    elif status == 'expired':
        out['headline'] = 'No active fire order'
    elif status == 'none_found':
        out['headline'] = 'No restrictions listed'
    elif status == 'upcoming':
        stage = raw.get('stage')
        base_h = f'Campfire ban begins {start}' if start else 'Campfire ban upcoming'
        out['headline'] = f'{base_h} · Stage {stage}' if stage else base_h
    else:
        out['headline'] = "Couldn't check restrictions"

    return out