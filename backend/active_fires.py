"""
Active wildfire lookup, per region.

Queries the NIFC/IRWIN current-incidents service for fires within a radius of
a region's coordinates. This is the highest-stakes signal in the app — an
active fire near where you're headed matters more than the weather — so the
design goal is to grade significance, not just report presence.

WHY GRADING MATTERS:

Within 40 km of the app's forests, real data shows fires ranging from
0.01 acres (a spot that flared and died) to 29,000 acres, 57% contained,
with injuries. Both are "a fire within 40 km." Treating them the same would
be worse than useless — it would cry wolf at every trailhead and bury the
one warning that matters.

So each fire gets a significance level from its size and containment, and the
region's signal reflects the WORST nearby fire, with a count of the rest.

    'major'    — large and/or poorly contained; genuinely reconsider
    'notable'  — mid-size or active; be aware, check before going
    'minor'    — small starts; noted, not alarming
    'none'     — nothing within the radius
    'unknown'  — the query failed; we don't know (never a false all-clear)

NIFC caveat, stated plainly: this service is operational data, not monitored
24/7, and perimeters/acreage lag real conditions. It's a heads-up to go check
official sources, not a substitute for them.
"""

import time
from datetime import datetime, timezone

import requests

HEADERS = {
    'User-Agent': 'Fieldnote camping app (personal project; contact: your-email@example.com)'
}

INCIDENTS = ('https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services'
             '/USA_Wildfires_v1/FeatureServer/0/query')

DEFAULT_RADIUS_MILES = 25   # ~40 km; the app reports and thinks in miles
REQUEST_TIMEOUT = 20

# Cache: fire data changes through the day but not minute-to-minute. 30 min
# keeps searches fast without going stale on a fast-moving incident.
_cache = {}
CACHE_TTL = 30 * 60


def _epoch_ms_to_date(ms):
    if ms is None:
        return None
    try:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date()
    except Exception:
        return None


def _significance(acres, contained):
    """Grade one fire from size and containment.

    Containment matters as much as size: a 5,000-acre fire at 95% contained is
    winding down, while 500 acres at 0% is actively spreading.
    """
    acres = acres or 0
    pct = contained if contained is not None else 0

    if acres >= 1000 and pct < 90:
        return 'major'
    if acres >= 5000:                      # big, even if mostly contained
        return 'major'
    if acres >= 100 and pct < 80:
        return 'notable'
    if acres >= 10:
        return 'notable'
    return 'minor'


# Rank order for picking the worst fire near a region.
_RANK = {'minor': 1, 'notable': 2, 'major': 3}


def _summarize_fire(attrs):
    name = attrs.get('IncidentName') or '(unnamed fire)'
    acres = attrs.get('DailyAcres') or attrs.get('CalculatedAcres') or attrs.get('DiscoveryAcres')
    contained = attrs.get('PercentContained')
    cause = attrs.get('FireCause')
    discovered = _epoch_ms_to_date(attrs.get('FireDiscoveryDateTime'))

    return {
        'name': name.strip().title() if isinstance(name, str) else name,
        'acres': round(acres) if acres else None,
        'contained': contained,
        'cause': cause,
        'discovered': discovered.isoformat() if discovered else None,
        'level': _significance(acres, contained),
    }


def _query(lat, lon, radius_miles):
    params = {
        'geometry': f'{lon},{lat}',
        'geometryType': 'esriGeometryPoint',
        'distance': radius_miles,
        'units': 'esriSRUnit_StatuteMile',
        'spatialRel': 'esriSpatialRelIntersects',
        'inSR': '4326',
        'outFields': ('IncidentName,DailyAcres,CalculatedAcres,DiscoveryAcres,'
                      'PercentContained,FireCause,FireDiscoveryDateTime,'
                      'IncidentTypeCategory'),
        'returnGeometry': 'false',
        'f': 'json',
    }
    resp = requests.get(INCIDENTS, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    if resp.status_code != 200:
        raise RuntimeError(f'incident query returned {resp.status_code}')
    data = resp.json()
    if 'error' in data:
        raise RuntimeError(str(data['error']))
    return data.get('features', [])


def get_active_fires(lat, lon, radius_miles=DEFAULT_RADIUS_MILES):
    """Return a graded wildfire signal for a point.

    Shape:
        status    — major | notable | minor | none | unknown
        headline  — short badge string
        count     — number of fires within the radius
        worst     — summary dict of the most significant fire (or None)
        fires     — all fire summaries, worst first
        radius_km
        checked_at
    """
    key = (round(lat, 3), round(lon, 3), radius_miles)
    hit = _cache.get(key)
    if hit and (time.time() - hit['at']) < CACHE_TTL:
        return hit['result']

    checked_at = datetime.now().isoformat(timespec='seconds')

    try:
        feats = _query(lat, lon, radius_miles)
    except Exception as e:
        result = {
            'status': 'unknown',
            'headline': "Couldn't check for active fires",
            'count': 0,
            'worst': None,
            'fires': [],
            'radius_miles': radius_miles,
            'checked_at': checked_at,
            'error': str(e),
        }
        _cache[key] = {'at': time.time(), 'result': result}
        return result

    # Only real wildfires (WF). Skip prescribed burns (RX) and other kinds.
    fires = [
        _summarize_fire(f['attributes'])
        for f in feats
        if f.get('attributes', {}).get('IncidentTypeCategory') == 'WF'
    ]
    fires.sort(key=lambda x: (_RANK[x['level']], x['acres'] or 0), reverse=True)

    if not fires:
        result = {
            'status': 'none',
            'headline': f'No active fires within {radius_miles} mi',
            'count': 0,
            'worst': None,
            'fires': [],
            'radius_miles': radius_miles,
            'checked_at': checked_at,
        }
    else:
        worst = fires[0]
        status = worst['level']
        result = {
            'status': status,
            'headline': _headline(status, worst, len(fires), radius_miles),
            'count': len(fires),
            'worst': worst,
            'fires': fires,
            'radius_miles': radius_miles,
            'checked_at': checked_at,
        }

    _cache[key] = {'at': time.time(), 'result': result}
    return result


def _headline(status, worst, count, radius_miles):
    acres = worst['acres']
    pct = worst['contained']
    size = f'{acres:,} ac' if acres else 'small'
    cont = f', {pct}% contained' if pct is not None else ''
    others = f' (+{count - 1} more)' if count > 1 else ''

    if status == 'major':
        return f'Active fire: {worst["name"]} — {size}{cont}{others}'
    if status == 'notable':
        return f'Fire nearby: {worst["name"]} — {size}{cont}{others}'
    return f'Small fire(s) within {radius_miles} mi{others}'


if __name__ == '__main__':
    import json
    import sys

    # Mt Hood by default; pass "lat lon" to test elsewhere.
    if len(sys.argv) >= 3:
        lat, lon = float(sys.argv[1]), float(sys.argv[2])
    else:
        lat, lon = 45.227, -121.839

    print(json.dumps(get_active_fires(lat, lon), indent=2))