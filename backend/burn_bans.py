"""
USFS fire restriction lookup.

Scrapes a national forest's alerts index, follows EVERY fire-related alert,
and extracts the structured Alert Start Date / Alert End Date / Order Number
fields to determine whether a seasonal fire restriction is in force TODAY.

Design note — the failure modes matter more than the happy path. An app that
says "no restrictions" when a ban is active is worse than one that says "I
couldn't check." So this module distinguishes:

    'restricted'  — a seasonal order is in force today
    'expired'     — found seasonal order(s), all in the past
    'upcoming'    — a seasonal order exists but its start date is in the future
    'none_found'  — index loaded fine, no fire alerts listed
    'unknown'     — fetch or parse failed; we genuinely cannot say

Callers must treat 'unknown' as "don't know", never as "no ban".

Two hard-won details, both found by testing against all 10 Region 6 forests:

1. NEVER trust only the first matching link. Willamette's first hit was
   "Special Wilderness Permit, Camping and Fire Restrictions" — a 5-year
   wilderness rule, not a campfire ban — which masked the real seasonal
   order sitting further down the page.

2. Duration is the reliable discriminator between a seasonal fire ban and a
   long-term rule that merely has "fire restrictions" in its title. Real
   seasonal orders run months (Mt Hood 4, Deschutes 6.5, Siuslaw 5); the
   wilderness order ran 5 years. Keyword cleverness is fragile; a date span
   is not.

The alerts INDEX url is stable. The alert DETAIL url is not — its slug is
derived from the order's start date and changes yearly, which is why we
always start from the index and follow links.
"""

import time
from datetime import date, datetime

import requests
from bs4 import BeautifulSoup

HEADERS = {
    'User-Agent': 'Fieldnote camping app (personal project; contact: your-email@example.com)'
}

BASE = 'https://www.fs.usda.gov'

# Link text suggesting a fire restriction. Deliberately excludes fireworks —
# those are prohibited year-round and are not a seasonal burn ban signal.
FIRE_KEYWORDS = [
    'fire restriction',
    'campfire',
    'fire ban',
    'public use restriction',
    'burn ban',
]

LABEL_START = 'alert start date:'
LABEL_END = 'alert end date:'
LABEL_ORDER = 'order number:'

# Strings that mean "no value published" rather than a real date. Confirmed
# on the live pages: Umpqua, Ochoco, and Olympic all use 'N/A' for the end
# date of open-ended orders.
NULL_VALUES = {'n/a', 'na', 'n.a.', 'none', 'tbd', 'not applicable', '-', '--', '—'}

# A seasonal fire order runs months, not years. Anything longer is a
# standing rule (wilderness permits, permanent closures) that happens to
# mention fire. 400 days leaves room for a long season plus slop.
MAX_SEASONAL_DAYS = 400

REQUEST_TIMEOUT = 20
POLITE_DELAY = 1.0
MAX_ALERTS_TO_FOLLOW = 6  # don't hammer a forest with a long alert list


def _get(url):
    resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    if resp.status_code != 200:
        return None
    return resp


def _text_lines(html):
    soup = BeautifulSoup(html, 'html.parser')
    for tag in soup(['script', 'style']):
        tag.decompose()
    text = soup.get_text('\n', strip=True)
    return [ln.strip() for ln in text.split('\n') if ln.strip()]


def _normalize(value):
    """Return None for sentinel strings that mean 'no value'.

    Umpqua, Ochoco, and Olympic all publish 'Alert End Date: N/A' for
    open-ended orders. Without this, 'N/A' reaches _parse_date, fails, and
    gets flagged 'unparsed' — reporting 'unknown' for a forest whose order
    is simply in force until rescinded.
    """
    if value is None:
        return None
    if value.strip().lower() in NULL_VALUES:
        return None
    return value


def _value_after(lines, label):
    """Return the line following the one matching `label`, or None.

    USFS alert pages render these as a label line then a value line:
        Alert Start Date:
        July 1, 2026

    Open-ended orders publish a sentinel instead of a date:
        Alert End Date:
        N/A

    We normalize those sentinels to None so they read as 'no end date'
    rather than 'unreadable end date' — two very different things.
    """
    for i, line in enumerate(lines):
        if line.lower().startswith(label):
            inline = line[len(label):].strip()
            if inline:
                return _normalize(inline)
            if i + 1 < len(lines):
                candidate = lines[i + 1].strip()
                if candidate.endswith(':'):
                    return None  # empty field — next line is another label
                return _normalize(candidate)
    return None


def _parse_date(value):
    """Parse 'July 1, 2026' -> date(2026, 7, 1). None if unparseable."""
    if not value:
        return None
    for fmt in ('%B %d, %Y', '%b %d, %Y', '%m/%d/%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _extract_stage(*texts):
    """Find 'Stage 1' / 'Stage 2' across any of the given strings.

    Gifford Pinchot tucks the stage into the ORDER NUMBER field
    ('# 06-03-00-26-02 Stage 2 Fire Restrictions'), not the title — so we
    check every field we've got.
    """
    for t in texts:
        if not t:
            continue
        lowered = t.lower()
        if 'stage 3' in lowered:
            return 3
        if 'stage 2' in lowered:
            return 2
        if 'stage 1' in lowered:
            return 1
    return None


def find_fire_alerts(forest_slug):
    """Return (hits, index_url) for fire-related links on the alerts index.

    Raises on network failure so callers report 'unknown' rather than an
    empty list, which would read as "no restrictions".
    """
    index_url = f'{BASE}/r06/{forest_slug}/alerts'
    resp = _get(index_url)
    if resp is None:
        raise RuntimeError(f'alerts index returned non-200: {index_url}')

    soup = BeautifulSoup(resp.content, 'html.parser')
    hits = []
    seen = set()

    for link in soup.find_all('a', href=True):
        text = link.get_text(strip=True)
        if not text:
            continue
        if not any(kw in text.lower() for kw in FIRE_KEYWORDS):
            continue

        href = link['href']
        if href.startswith('/'):
            href = BASE + href
        if href in seen:
            continue
        seen.add(href)
        hits.append({'text': text, 'url': href})

    return hits, index_url


def parse_alert(url, title=None):
    """Pull structured fields off one alert detail page."""
    resp = _get(url)
    if resp is None:
        raise RuntimeError(f'alert page returned non-200: {url}')

    lines = _text_lines(resp.content)

    start_raw = _value_after(lines, LABEL_START)
    end_raw = _value_after(lines, LABEL_END)
    order = _value_after(lines, LABEL_ORDER)

    start = _parse_date(start_raw)
    end = _parse_date(end_raw)

    # Distinguish "no end date published" from "end date we couldn't read".
    if end_raw is None:
        end_state = 'absent'      # field not present — runs until rescinded
    elif end is None:
        end_state = 'unparsed'    # field present but we failed on it
    else:
        end_state = 'parsed'

    return {
        'title': title,
        'start_raw': start_raw,
        'end_raw': end_raw,
        'start': start,
        'end': end,
        'end_state': end_state,
        'order_number': order,
        'stage': _extract_stage(title, order),
        'url': url,
    }


def classify(alert):
    """seasonal | long_term | open_ended | undated"""
    start, end = alert['start'], alert['end']

    if start and end:
        span = (end - start).days
        return 'long_term' if span > MAX_SEASONAL_DAYS else 'seasonal'

    if start and alert['end_state'] == 'absent':
        return 'open_ended'  # in force until rescinded — treat as seasonal-ish

    return 'undated'


def _is_active(alert, today):
    start, end = alert['start'], alert['end']
    if start and today < start:
        return False
    if end and today > end:
        return False
    return True


def _is_upcoming(alert, today):
    """A seasonal order that hasn't started yet — valid, just future-dated."""
    start = alert['start']
    return start is not None and today < start


def check_fire_restrictions(forest_slug, today=None):
    """Determine seasonal fire restriction status for a forest.

    Follows every fire-related alert, discards long-term standing rules, and
    reports the active seasonal order if there is one.
    """
    today = today or date.today()
    checked_at = datetime.now().isoformat(timespec='seconds')

    def base(status, detail, **extra):
        out = {
            'status': status,
            'detail': detail,
            'checked_at': checked_at,
            'forest_slug': forest_slug,
        }
        out.update(extra)
        return out

    try:
        hits, index_url = find_fire_alerts(forest_slug)
    except Exception as e:
        return base('unknown', f'Could not read the alerts page ({e})',
                    source_url=f'{BASE}/r06/{forest_slug}/alerts')

    if not hits:
        return base('none_found', 'No fire restriction alerts listed',
                    source_url=index_url)

    # Follow EVERY hit, not just the first. This is the fix for Willamette,
    # where the first match was a 5-year wilderness order that masked the
    # real seasonal ban further down.
    parsed = []
    parse_errors = []

    for hit in hits[:MAX_ALERTS_TO_FOLLOW]:
        time.sleep(POLITE_DELAY)
        try:
            alert = parse_alert(hit['url'], title=hit['text'])
            alert['kind'] = classify(alert)
            parsed.append(alert)
        except Exception as e:
            parse_errors.append(f'{hit["text"]}: {e}')

    if not parsed:
        return base('unknown',
                    f'Found {len(hits)} fire alert(s) but none could be read',
                    source_url=index_url,
                    errors=parse_errors)

    # Long-term standing rules are not seasonal burn bans. Set them aside —
    # but keep them for reporting, since they're not nothing.
    seasonal = [a for a in parsed if a['kind'] in ('seasonal', 'open_ended')]
    long_term = [a for a in parsed if a['kind'] == 'long_term']
    undated = [a for a in parsed if a['kind'] == 'undated']

    active = [a for a in seasonal if _is_active(a, today)]

    if active:
        # If several are active, report the most restrictive stage.
        active.sort(key=lambda a: (a['stage'] or 0), reverse=True)
        best = active[0]
        return base(
            'restricted',
            best['title'],
            stage=best['stage'],
            order_number=best['order_number'],
            start=best['start'].isoformat() if best['start'] else None,
            end=best['end'].isoformat() if best['end'] else None,
            end_state=best['end_state'],
            source_url=best['url'],
            other_active=len(active) - 1,
            long_term_orders=[a['title'] for a in long_term],
        )

    # Nothing seasonal is active. But if we only ever saw undated alerts we
    # couldn't date, we don't actually know — say so.
    if not seasonal and undated:
        return base('unknown',
                    f'Found {len(undated)} fire alert(s) with unreadable dates',
                    source_url=undated[0]['url'],
                    titles=[a['title'] for a in undated])

    # Nothing active today — but is a seasonal order about to start? An order
    # beginning in two days is trip-planning info, not "expired." (Fremont-
    # Winema: a Stage 2 order starting Aug 6 was reporting as expired.)
    upcoming = [a for a in seasonal if _is_upcoming(a, today)]
    if upcoming:
        upcoming.sort(key=lambda a: a['start'])
        nxt = upcoming[0]
        return base(
            'upcoming',
            f"{nxt['title']} begins {nxt['start'].strftime('%b %-d')}",
            stage=nxt.get('stage'),
            order_number=nxt.get('order_number'),
            start=nxt['start'].isoformat(),
            end=nxt['end'].isoformat() if nxt.get('end') else None,
            source_url=nxt['url'],
        )

    return base('expired',
                'No seasonal fire order active today',
                source_url=index_url,
                long_term_orders=[a['title'] for a in long_term])


if __name__ == '__main__':
    import json
    import sys

    slug = sys.argv[1] if len(sys.argv) > 1 else 'mthood'
    print(f'Checking fire restrictions for: {slug}\n')
    print(json.dumps(check_fire_restrictions(slug), indent=2))