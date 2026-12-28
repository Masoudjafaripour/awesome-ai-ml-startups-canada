#!/usr/bin/env python3
"""Validate provenance, identity, geography and schema of the published dataset."""
import math
import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter

from common import COMPANIES, host, name_key, slug, valid_url

PROVINCES = {'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'}
CATEGORIES = {'LLMs & Agents', 'Robotics', 'Computer Vision', 'ML Infrastructure', 'Healthcare & Bio',
              'Climate & Energy', 'Enterprise AI', 'Fintech', 'Geospatial', 'AgTech', 'Media & Creative',
              'Mobility & Transport', 'Cybersecurity', 'Industrial AI'}
SOURCE_TYPES = {'government listing', 'official company website', 'municipal business directory', 'news report'}
SUPPORTS = {'identity', 'location', 'ai_activity'}
REQUIRED = ('id', 'name', 'city', 'province', 'country', 'lat', 'lng', 'category', 'tags',
            'description', 'evidence', 'last_checked')
OPTIONAL = ('topics', 'about', 'keywords', 'location', 'hq', 'legal_name', 'municipality', 'website', 'careers', 'github', 'logo', 'size', 'ai_team', 'status', 'review_note')
SIZES = ('1–10', '11–50', '51–200', '201–500', '501–1,000', '1,000+')
PLACEHOLDER_HOSTS = ('example.com', 'example.org', 'example.net')
STALE_DAYS = 365


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_placeholder(url):
    name = host(url)
    return name.endswith('.example') or any(name == h or name.endswith('.' + h) for h in PLACEHOLDER_HOSTS)


def check_date(value, label, today):
    try:
        parsed = dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return [f'invalid {label} date']
    return [f'{label} is in the future'] if parsed > today else []


def check_evidence(items, today):
    if not isinstance(items, list) or not items:
        return ['no evidence']
    problems, supported = [], set()
    for item in items:
        if not isinstance(item, dict):
            problems.append('evidence must be objects')
            continue
        url = item.get('url')
        if not valid_url(url):
            problems.append('invalid evidence link')
        elif is_placeholder(url):
            problems.append('placeholder evidence link')
        if item.get('type') not in SOURCE_TYPES:
            problems.append(f'unknown evidence type {item.get("type")!r}')
        problems += check_date(item.get('checked_on'), 'checked_on', today)
        claims = item.get('supports')
        if (not isinstance(claims, list) or not claims
                or not all(isinstance(c, str) and c in SUPPORTS for c in claims)):
            problems.append(f'evidence supports must list any of {sorted(SUPPORTS)}')
        else:
            supported.update(claims)
    return problems + [f'no evidence supports {claim}' for claim in sorted(SUPPORTS - supported)]


def check_size(size, today):
    if size is None:
        return []
    if not isinstance(size, dict) or set(size) != {'range', 'url', 'type', 'checked_on'}:
        return ['size needs range, url, type and checked_on']
    problems = [] if size['range'] in SIZES else [f'size range must be one of {SIZES}']
    if not valid_url(size['url']):
        problems.append('invalid size link')
    return problems + check_date(size['checked_on'], 'size checked_on', today)


def check_ai_team(team, today):
    """Published AI/ML headcount: a number as stated, who it counts, and the page saying so."""
    if team is None:
        return []
    if not isinstance(team, dict) or set(team) != {'count', 'role', 'url', 'checked_on'}:
        return ['ai_team needs count, role, url and checked_on']
    problems = []
    if not isinstance(team['count'], str) or not re.fullmatch(r'(about )?[1-9][\d,]*\+?', team['count']):
        problems.append('ai_team count must be a number such as "13", "200+" or "about 200"')
    if not isinstance(team['role'], str) or not team['role'].strip():
        problems.append('ai_team role must say who is counted')
    if not valid_url(team['url']):
        problems.append('invalid ai_team link')
    return problems + check_date(team['checked_on'], 'ai_team checked_on', today)


def check_location(c):
    """Street-map position: near the company's city, with the page it came from."""
    spot = c.get('location')
    if spot is None:
        return []
    if not isinstance(spot, dict) or set(spot) != {'lat', 'lng', 'precision', 'url'}:
        return ['location needs lat, lng, precision and url']
    problems = [] if spot['precision'] in ('postal code', 'area') else ['unknown location precision']
    if not valid_url(spot['url']):
        problems.append('invalid location link')
    if not all(is_number(v) for v in (spot['lat'], spot['lng'], c.get('lat'), c.get('lng'))):
        return problems + ['location must be numbers']
    north = (spot['lat'] - c['lat']) * 111
    east = (spot['lng'] - c['lng']) * 111 * math.cos(math.radians(c['lat']))
    if math.hypot(north, east) > 31:
        problems.append('location is more than 30 km from its city')
    return problems


def check_row(c, today):
    problems = [f'missing {key}' for key in REQUIRED if c.get(key) in (None, '', [])]
    problems += [f'unknown field {key}' for key in c if key not in REQUIRED + OPTIONAL]
    for key in ('id', 'name', 'city', 'description', 'about', 'legal_name', 'municipality', 'hq', 'review_note'):
        if c.get(key) is not None and not isinstance(c[key], str):
            problems.append(f'{key} must be text')
    if isinstance(c.get('id'), str) and c['id'] != slug(c['id']):
        problems.append('id is not a slug')
    if c.get('province') not in PROVINCES:
        problems.append('invalid province')
    if c.get('country') != 'CA':
        problems.append('country must be CA')
    if isinstance(c.get('hq'), str) and (not c['hq'].strip() or re.search(r'\bCanada\b', c['hq'])):
        problems.append('hq is only for a headquarters outside Canada, such as "London, UK"')
    if c.get('category') not in CATEGORIES:
        problems.append('unknown category')
    lat, lng = c.get('lat'), c.get('lng')
    if not (is_number(lat) and is_number(lng) and 41 <= lat <= 84 and -142 <= lng <= -52):
        problems.append('coordinates outside Canada')
    tags = c.get('tags')
    if not isinstance(tags, list) or not all(isinstance(t, str) and t for t in tags):
        problems.append('invalid tags')
    keywords = c.get('keywords') or {}
    if not isinstance(keywords, dict) or not all(k and isinstance(u, str) and valid_url(u) for k, u in keywords.items()):
        problems.append('keywords must map each keyword to a source link')
    topics = c.get('topics') or []
    if not isinstance(topics, list) or len(topics) > 8 or not set(topics) <= set(tags or []) | set(keywords):
        problems.append('topics must be up to 8 of the tags and keywords')
    if isinstance(c.get('description'), str) and len(c['description']) > 240:
        problems.append('description longer than 240 characters')
    if isinstance(c.get('about'), str) and len(c['about']) > 600:
        problems.append('about longer than 600 characters')
    for key in ('website', 'careers', 'github'):
        if c.get(key) and not valid_url(c[key]):
            problems.append(f'malformed {key}')
        elif c.get(key) and is_placeholder(c[key]):
            problems.append(f'placeholder {key}')
    if c.get('logo') and (c['logo'] != f'logos/{c.get("id")}.png' or not (COMPANIES.parents[1] / c['logo']).is_file()):
        problems.append('logo must be an existing file named logos/<id>.png')
    problems += check_size(c.get('size'), today) + check_ai_team(c.get('ai_team'), today) + check_location(c)
    return problems + check_evidence(c.get('evidence'), today) + check_date(c.get('last_checked'), 'last_checked', today)


def validate(rows, today=None):
    """Return a list of problems; an empty list means the dataset may be published."""
    today = today or dt.date.today()
    if not isinstance(rows, list):
        return ['Dataset must be a list']
    problems, ids, names, hosts, centres = [], {}, {}, {}, {}
    for i, c in enumerate(rows, 1):
        if not isinstance(c, dict):
            problems.append(f'Row {i}: must be an object')
            continue
        prefix = f'Row {i} ({c.get("name", "unknown")})'
        found = check_row(c, today)

        def claim(seen, key, label):
            if key and seen.setdefault(key, i) != i:
                found.append(f'duplicate {label} (also row {seen[key]})')

        claim(ids, str(c.get('id') or ''), 'ID')
        for key in {name_key(n) for n in (c.get('name'), c.get('legal_name')) if isinstance(n, str)}:
            claim(names, key, 'name')
        if valid_url(c.get('website')):
            claim(hosts, host(c['website']), 'website')
        place, centre = (str(c.get('city')), str(c.get('province'))), (c.get('lat'), c.get('lng'))
        if centres.setdefault(place, centre) != centre:
            found.append('coordinates differ from another record in the same city')
        problems += [f'{prefix}: {problem}' for problem in found]
    return problems


def warnings(rows, today=None):
    """Conditions a maintainer should review but that do not block publishing."""
    today = today or dt.date.today()
    notes = []
    for c in rows:
        age = (today - dt.date.fromisoformat(c['last_checked'])).days
        if age > STALE_DAYS:
            notes.append(f'{c["name"]}: last checked {age} days ago')
        if c.get('review_note'):
            notes.append(f'{c["name"]}: {c["review_note"]}')
    return notes


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--quiet', action='store_true', help='Hide non-blocking review warnings')
    args = ap.parse_args()
    rows = json.loads(COMPANIES.read_text(encoding='utf-8'))
    problems = validate(rows)
    for problem in problems:
        print('ERROR:', problem, file=sys.stderr)
    if problems:
        sys.exit(1)
    if not args.quiet:
        for note in warnings(rows):
            print('REVIEW:', note)
    by_province = Counter(c['province'] for c in rows)
    cities = {(c['city'], c['province']) for c in rows}
    print(f'PASS: {len(rows)} entries | {len(cities)} cities and communities | {len(by_province)} regions')
    print('Coverage:', ', '.join(f'{k}:{by_province[k]}' for k in sorted(by_province)))


if __name__ == '__main__':
    main()
