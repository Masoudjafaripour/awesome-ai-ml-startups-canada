#!/usr/bin/env python3
"""Nationwide AI-company candidate discovery (standard library only).

1. Load Canadian populated places from the GeoNames CA gazetteer (CC BY 4.0),
   or use currently listed cities for a quicker test.
2. Plan city x topic searches, largest places first and interleaved across regions.
3. Optionally query the Brave Search API and save *candidates* for human review.

Completed live queries are recorded in data/discovery_state.json, so repeating the same
command continues where the last run stopped. Nothing is published automatically.
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict

from common import ROOT, canonical_url, fold, host, load_companies, valid_url, write_json

OUT = ROOT / 'data'
PLACES = OUT / 'canadian_places.csv'
PLAN = OUT / 'search_plan.csv'
STATE = OUT / 'discovery_state.json'
CANDIDATES = OUT / 'candidates.jsonl'
URL = 'https://download.geonames.org/export/dump/CA.zip'
ADMIN = 'https://download.geonames.org/export/dump/admin1CodesASCII.txt'
SEARCH = 'https://api.search.brave.com/res/v1/web/search?'
REGIONS = {
    'AB': 'Alberta', 'BC': 'British Columbia', 'MB': 'Manitoba', 'NB': 'New Brunswick',
    'NL': 'Newfoundland and Labrador', 'NS': 'Nova Scotia', 'NT': 'Northwest Territories',
    'NU': 'Nunavut', 'ON': 'Ontario', 'PE': 'Prince Edward Island', 'QC': 'Quebec',
    'SK': 'Saskatchewan', 'YT': 'Yukon',
}
REGION_CODES = {name: code for code, name in REGIONS.items()}
TOPICS = ['AI startup', 'machine learning company', 'computer vision robotics', 'LLM AI agents']
FRENCH_TOPICS = ['entreprise intelligence artificielle', 'startup apprentissage automatique']
FRENCH_REGIONS = {'QC', 'NB'}
PLACE_FIELDS = ['city', 'province', 'lat', 'lng', 'population', 'feature']
GONE = {'PPLH', 'PPLQ', 'PPLW', 'PPLCH'}  # historical, abandoned or destroyed places
# Sites that describe many companies. Useful as leads, never a company's own website.
AGGREGATORS = {
    'linkedin.com', 'crunchbase.com', 'indeed.com', 'glassdoor.com', 'glassdoor.ca', 'facebook.com', 'instagram.com',
    'x.com', 'twitter.com', 'youtube.com', 'reddit.com', 'wikipedia.org', 'medium.com', 'clutch.co', 'f6s.com',
    'pitchbook.com', 'tracxn.com', 'zoominfo.com', 'cbinsights.com', 'wellfound.com', 'builtin.com', 'yelp.com',
    'yelp.ca', 'goodfirms.co', 'eventbrite.com', 'eventbrite.ca', 'jobbank.gc.ca',
}


class FatalSearchError(Exception):
    """The API rejected us in a way that repeating the call cannot fix."""


def get(url, headers=None):
    request = urllib.request.Request(url, headers={'User-Agent': 'CanadianAIAtlas/0.2', **(headers or {})})
    with urllib.request.urlopen(request, timeout=35) as response:
        return response.read()


def parse_places(admin_text, gazetteer_lines):
    """Turn raw GeoNames files into one row per distinct, still-existing place."""
    admin = {}
    for row in admin_text.splitlines():
        cols = row.split('\t')
        if len(cols) >= 3 and cols[0].startswith('CA.'):
            code = REGION_CODES.get(cols[2]) or REGION_CODES.get(cols[1])
            if code:
                admin[cols[0].split('.')[-1]] = code
    places = {}
    for line in gazetteer_lines:
        cols = line.rstrip('\n').split('\t')
        if len(cols) < 15 or cols[6] != 'P' or cols[7] in GONE:
            continue
        province = admin.get(cols[10])
        if not province or not cols[1]:
            continue
        entry = {'city': cols[1], 'province': province, 'lat': cols[4], 'lng': cols[5],
                 'population': cols[14] or '0', 'feature': cols[7]}
        key = (fold(cols[1]), province)
        if key not in places or int(entry['population']) > int(places[key]['population']):
            places[key] = entry
    return sorted(places.values(), key=lambda p: (p['province'], fold(p['city'])))


def geonames(refresh=False):
    if PLACES.exists() and not refresh:
        with PLACES.open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            if reader.fieldnames == PLACE_FIELDS:
                return list(reader)
    print('Downloading GeoNames CA gazetteer and administrative codes (CC BY 4.0) ...')
    admin = get(ADMIN).decode('utf-8-sig')
    with zipfile.ZipFile(io.BytesIO(get(URL))) as archive, archive.open('CA.txt') as f:
        rows = parse_places(admin, io.TextIOWrapper(f, encoding='utf-8'))
    if not rows:
        raise RuntimeError('GeoNames returned no usable populated places')
    OUT.mkdir(parents=True, exist_ok=True)
    with PLACES.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=PLACE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f'Cached {len(rows)} distinct Canadian populated places to {PLACES}')
    return rows


def seeded_places():
    counts = Counter((c['city'], c['province']) for c in load_companies())
    return [{'city': city, 'province': province, 'population': n} for (city, province), n in counts.items()]


def order_places(places):
    """Largest first within a region, then one place per region in turn."""
    regions = defaultdict(list)
    for place in places:
        regions[place['province']].append(place)
    ranked = []
    for code, group in regions.items():
        group.sort(key=lambda p: (-int(p['population']), fold(p['city'])))
        ranked += [(rank, code, p) for rank, p in enumerate(group)]
    ranked.sort(key=lambda item: item[:2])
    return [p for _, _, p in ranked]


def build_queries(places):
    """All searches in priority order as (city, province, topic, query) tuples."""
    queries = []
    for place in order_places(places):
        city, province = place['city'], place['province']
        topics = TOPICS + (FRENCH_TOPICS if province in FRENCH_REGIONS else [])
        queries += [(city, province, topic, f'"{city}" "{REGIONS[province]}" {topic}') for topic in topics]
    return queries


def fetch_search(query, key, attempts=3, sleep=time.sleep):
    """Search once, retrying rate limits and server errors with exponential backoff."""
    url = SEARCH + urllib.parse.urlencode({'q': query, 'count': '10', 'country': 'CA'})
    for attempt in range(1, attempts + 1):
        try:
            return json.loads(get(url, {'Accept': 'application/json', 'X-Subscription-Token': key}))
        except urllib.error.HTTPError as error:
            if error.code in (400, 401, 402, 403, 422):
                raise FatalSearchError(f'HTTP {error.code}: check the API key, plan and request') from error
            if attempt == attempts or (error.code != 429 and error.code < 500):
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == attempts:
                raise
        sleep(2 ** attempt)


def matches_host(name, hosts):
    """True for an exact host or any of its subdomains."""
    return any(name == h or name.endswith('.' + h) for h in hosts)


def triage(url, listed_hosts):
    name = host(url)
    if matches_host(name, listed_hosts):
        return 'already_listed'
    return 'aggregator' if matches_host(name, AGGREGATORS) else 'new'


def make_candidates(data, record, seen, listed_hosts, now):
    """Convert one API response to candidate rows, skipping URLs already collected."""
    city, province, topic, query = record
    rows = []
    for hit in (data.get('web') or {}).get('results') or []:
        url = hit.get('url') or ''
        if not valid_url(url) or canonical_url(url) in seen:
            continue
        seen.add(canonical_url(url))
        rows.append({'domain': host(url), 'triage': triage(url, listed_hosts), 'title': hit.get('title', ''),
                     'url': url, 'snippet': hit.get('description', ''), 'city': city, 'province': province,
                     'topic': topic, 'query': query, 'found_at': now, 'review_status': 'unreviewed'})
    return rows


def load_state():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'completed': {}}


def load_seen():
    if not CANDIDATES.exists():
        return set()
    with CANDIDATES.open(encoding='utf-8') as f:
        urls = [json.loads(line).get('url', '') for line in f if line.strip()]
    return {canonical_url(u) for u in urls if valid_url(u)}


def run_live(batch, key, delay):
    state, seen = load_state(), load_seen()
    listed = {host(c['website']) for c in load_companies() if c.get('website')}
    added = failed = 0
    OUT.mkdir(parents=True, exist_ok=True)
    with CANDIDATES.open('a', encoding='utf-8') as f:
        for i, record in enumerate(batch, 1):
            query = record[3]
            now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
            try:
                rows = make_candidates(fetch_search(query, key), record, seen, listed, now)
            except FatalSearchError as error:
                sys.exit(f'Stopped at query {i}: {error}. Completed queries are saved.')
            except (OSError, ValueError) as error:
                failed += 1
                print(f'[{i}/{len(batch)}] FAILED, will retry next run: {query}: {error}')
            else:
                f.writelines(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
                f.flush()
                state['completed'][query] = now
                write_json(STATE, state)
                added += len(rows)
                print(f'[{i}/{len(batch)}] +{len(rows)} {query}')
            if i < len(batch):
                time.sleep(max(0, delay))
    print(f'{added} new candidate URLs, {failed} failed queries. Review {CANDIDATES} against official sources.')
    if failed:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--all-cities', action='store_true', help='Use GeoNames places, not just listed cities')
    ap.add_argument('--min-population', type=int, default=1000,
                    help='With --all-cities, skip smaller places (default 1000; 0 includes every place)')
    ap.add_argument('--refresh-places', action='store_true', help='Refresh the downloaded GeoNames CSV')
    ap.add_argument('--max-queries', type=int, default=40, help='Query budget (default 40)')
    ap.add_argument('--offset', type=int, default=0, help='Skip this many remaining searches')
    ap.add_argument('--province', choices=sorted(REGIONS), help='Limit to one province or territory')
    ap.add_argument('--live', action='store_true', help='Call Brave Search; requires BRAVE_SEARCH_API_KEY')
    ap.add_argument('--delay', type=float, default=1.0, help='Seconds between live API calls')
    args = ap.parse_args()
    if args.max_queries < 1:
        ap.error('--max-queries must be positive')
    if args.offset < 0 or args.min_population < 0:
        ap.error('--offset and --min-population cannot be negative')
    key = os.getenv('BRAVE_SEARCH_API_KEY')
    if args.live and not key:
        ap.error('BRAVE_SEARCH_API_KEY missing (not needed for offline mode)')

    if args.all_cities:
        places = [p for p in geonames(args.refresh_places) if int(p['population']) >= args.min_population]
    else:
        places = seeded_places()
    if args.province:
        places = [p for p in places if p['province'] == args.province]
    queries = build_queries(places)
    done = load_state()['completed']
    remaining = [q for q in queries if q[3] not in done]
    batch = remaining[args.offset:args.offset + args.max_queries]
    OUT.mkdir(parents=True, exist_ok=True)
    with PLAN.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['city', 'province', 'topic', 'query'])
        writer.writerows(batch)
    print(f'{len(places)} places | {len(queries)} searches | {len(queries) - len(remaining)} already done')
    print(f'Wrote the next {len(batch)} searches to {PLAN}')
    if args.live:
        run_live(batch, key, args.delay)
    else:
        print('OFFLINE MODE: no API calls made. Add --live to collect candidates for human review.')


if __name__ == '__main__':
    main()
