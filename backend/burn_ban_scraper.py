"""
Exploratory scraper for USFS fire restriction alerts.

This is a LOOK-FIRST script, not a finished parser. Its job is to fetch a
forest's alerts index and show us what's actually in the HTML, so we can
write a real parser against reality instead of guessing.

Run it, read the output, and we'll adapt from there.

Usage:
    python burn_ban_scraper.py
"""

import time
import requests
from bs4 import BeautifulSoup

# Identify ourselves honestly. Scraping etiquette 101: a real User-Agent so
# the site owner can see who's hitting them and why.
HEADERS = {
    'User-Agent': 'Fieldnote camping app (personal project; contact: your-email@example.com)'
}

# The stable URL. NOT the alert detail page — that slug changes every year
# based on when restrictions start (2025: .../fire-restrictions,
# 2026: .../fire-restrictions-effect-july-1). The index is the durable entry.
ALERTS_INDEX = 'https://www.fs.usda.gov/r06/mthood/alerts'

# Words that suggest a link is about fire restrictions rather than a road
# closure or a timber sale.
FIRE_KEYWORDS = ['fire restriction', 'campfire', 'fire ban', 'public use restriction', 'burn']


def fetch(url):
    """Fetch a URL politely. Returns the response or None."""
    print(f'\n→ Fetching: {url}')
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        print(f'  Status: {resp.status_code}')
        print(f'  Size:   {len(resp.content):,} bytes')
        if resp.status_code != 200:
            print('  ⚠ Non-200 status — stopping here.')
            return None
        return resp
    except Exception as e:
        print(f'  ⚠ Request failed: {e}')
        return None


def explore_index():
    """Fetch the alerts index and report every link that looks fire-related."""
    resp = fetch(ALERTS_INDEX)
    if not resp:
        return []

    soup = BeautifulSoup(resp.content, 'html.parser')

    all_links = soup.find_all('a', href=True)
    print(f'\n  Total links on page: {len(all_links)}')

    # Find links whose visible text mentions fire restrictions.
    hits = []
    seen = set()

    for link in all_links:
        text = link.get_text(strip=True)
        href = link['href']

        if not text:
            continue

        lowered = text.lower()
        if any(kw in lowered for kw in FIRE_KEYWORDS):
            # Normalize relative URLs to absolute.
            if href.startswith('/'):
                href = 'https://www.fs.usda.gov' + href

            if href in seen:
                continue
            seen.add(href)
            hits.append({'text': text, 'href': href})

    print(f'\n  === FIRE-RELATED LINKS FOUND: {len(hits)} ===')
    for h in hits:
        print(f'\n    text: {h["text"]}')
        print(f'    href: {h["href"]}')

    if not hits:
        print('\n    (none matched — printing first 25 link texts so we can')
        print('     see what the page actually looks like:)')
        for link in all_links[:25]:
            t = link.get_text(strip=True)
            if t:
                print(f'      - {t[:80]}')

    return hits


def explore_detail(url):
    """Fetch one alert detail page and hunt for the structured date fields."""
    resp = fetch(url)
    if not resp:
        return

    soup = BeautifulSoup(resp.content, 'html.parser')

    # Strip scripts/styles so the text dump is readable.
    for tag in soup(['script', 'style']):
        tag.decompose()

    text = soup.get_text('\n', strip=True)
    lines = [ln for ln in text.split('\n') if ln.strip()]

    # The fields we care about, seen on the 2026 alert page:
    #   Alert Start Date / Alert End Date / Order Number
    print('\n  === LINES MENTIONING DATES / ORDER ===')
    targets = ['start date', 'end date', 'order number', 'effective', 'through', 'rescinded']
    found_any = False

    for i, line in enumerate(lines):
        if any(t in line.lower() for t in targets):
            found_any = True
            print(f'\n    [{i}] {line[:200]}')
            # Print the next line too — these fields are often split across
            # a label element and a value element.
            if i + 1 < len(lines):
                print(f'    [{i+1}] {lines[i+1][:200]}')

    if not found_any:
        print('    (no date-ish lines found — dumping first 40 lines:)')
        for i, line in enumerate(lines[:40]):
            print(f'    [{i}] {line[:120]}')


def main():
    print('=' * 70)
    print('EXPLORATORY SCRAPE — Mt Hood National Forest alerts')
    print('=' * 70)

    hits = explore_index()

    if hits:
        # Follow only the first hit. One request, not a crawl.
        print('\n' + '=' * 70)
        print(f'FOLLOWING FIRST HIT: {hits[0]["text"]}')
        print('=' * 70)
        time.sleep(1)  # be polite — pause between requests
        explore_detail(hits[0]['href'])

    print('\n' + '=' * 70)
    print('Done. Paste this output back and we\'ll write the real parser.')
    print('=' * 70)


if __name__ == '__main__':
    main()
