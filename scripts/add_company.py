#!/usr/bin/env python3
"""Merge one human-reviewed company JSON file into the published dataset.

See data/reviewed_example.json for the format. Nothing is written unless the whole
dataset still validates, including duplicate name, legal name and website checks.
Example: python3 scripts/add_company.py data/my_company.json
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import common
from validate_data import OPTIONAL, REQUIRED, validate

FIELDS = ('id', 'name', 'legal_name', 'city', 'municipality', 'province', 'country', 'lat', 'lng', 'location', 'hq', 'category',
          'tags', 'topics', 'keywords', 'description', 'about', 'size', 'ai_team', 'website', 'careers', 'github', 'logo', 'evidence', 'status', 'last_checked', 'review_note')
assert set(FIELDS) == set(REQUIRED + OPTIONAL)


def build(candidate, today=None):
    """Return a published-format record from a reviewed file. Raises ValueError."""
    today = (today or date.today()).isoformat()
    if not isinstance(candidate, dict):
        raise ValueError('The file must contain one JSON object')
    needed = ('name', 'city', 'province', 'category', 'description', 'tags', 'evidence', 'lat', 'lng')
    missing = [k for k in needed if candidate.get(k) in (None, '', [])]
    if missing:
        raise ValueError('Missing reviewed fields: ' + ', '.join(missing))
    unknown = sorted(set(candidate) - set(FIELDS))
    if unknown:
        raise ValueError('Unknown fields: ' + ', '.join(unknown))
    item = {key: candidate.get(key) for key in FIELDS}
    item['id'] = item['id'] or common.slug(candidate['name'])
    item['country'] = 'CA'
    item['status'] = 'listed'
    item['last_checked'] = item['last_checked'] or today
    if isinstance(item['evidence'], list):
        item['evidence'] = [{'checked_on': today, **e} if isinstance(e, dict) else e for e in item['evidence']]
    return item


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file', type=Path)
    ap.add_argument('--dry-run', action='store_true', help='Validate without publishing')
    args = ap.parse_args()
    try:
        item = build(json.loads(args.file.read_text(encoding='utf-8')))
    except (OSError, ValueError) as error:
        sys.exit(f'Cannot use {args.file}: {error}')
    rows = common.load_companies() + [item]
    problems = validate(rows)
    if problems:
        sys.exit('Not published:\n' + '\n'.join(problems))
    if args.dry_run:
        print('Valid:', item['name'])
        return
    rows.sort(key=lambda c: c['name'].casefold())
    common.write_json(common.COMPANIES, rows)
    print('Published', item['name'], 'to', common.COMPANIES)
    print('Now run: python3 scripts/build_readme.py && python3 scripts/build_pages.py')


if __name__ == '__main__':
    main()
