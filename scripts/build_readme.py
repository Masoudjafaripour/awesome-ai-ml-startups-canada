#!/usr/bin/env python3
"""Rebuild the company lists in README.md from docs/data/companies.json.

Run after changing the dataset. Use --check to only report whether README.md is current.
"""
import argparse
import re
import sys
from collections import defaultdict

from common import ROOT, fold, load_companies

README = ROOT / 'README.md'
START, END = '<!-- companies:start -->', '<!-- companies:end -->'
MAIN_CITY = 4  # cities with at least this many companies get their own section


def anchor(heading):
    """The link GitHub generates for a heading."""
    return re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-')


def cell(text):
    return text.replace('|', '\\|')


def link(c):
    star = ' \\*' if c.get('hq') else ''
    return f'[{cell(c["name"])}]({c["website"] or c["evidence"][0]["url"]}){star}'


def is_early(c):
    """Known only from a government record, as in docs/core.js."""
    return not c.get('website') and all(e['type'] == 'government listing' for e in c['evidence'])


def render(everything):
    early = sorted((c for c in everything if is_early(c)), key=lambda c: fold(c['name']))
    rows = [c for c in everything if not is_early(c)]
    cities = defaultdict(list)
    for c in sorted(rows, key=lambda c: fold(c['name'])):
        cities[c['city'], c['province']].append(c)
    ranked = sorted(cities.items(), key=lambda item: (-len(item[1]), fold(item[0][0])))
    main = [(place, group) for place, group in ranked if len(group) >= MAIN_CITY]
    small = sorted((item for item in ranked if len(item[1]) < MAIN_CITY), key=lambda item: (item[0][1], fold(item[0][0])))
    regions = len({c['province'] for c in rows})
    out = [f'**{len(rows)} companies in {len(cities)} cities and communities, across {regions} provinces and territories.**', '']
    if any(c.get('hq') for c in rows):
        out += ['\\* Has an office in Canada, with headquarters in another country.', '']
    jumps = [f'[{city}](#{anchor(city)}) ({len(group)})' for (city, _), group in main]
    if small:
        jumps.append(f'[More communities](#more-communities) ({sum(len(g) for _, g in small)})')
    if early:
        jumps.append(f'[Early listings](#early-listings) ({len(early)})')
    out += [' · '.join(jumps), '']
    for (city, _), group in main:
        out += [f'### {city}', '', '| Company | Field | What it does |', '|---|---|---|']
        out += [f'| {link(c)} | {c["category"]} | {cell(c["description"])} |' for c in group] + ['']
    if small:
        out += ['### More communities', '', '| City | Company | Field | What it does |', '|---|---|---|---|']
        out += [f'| {city}, {province} | {link(c)} | {c["category"]} | {cell(c["description"])} |'
                for (city, province), group in small for c in group] + ['']
    if early:
        out += ['### Early listings', '', 'Known only from a government record, with no website found yet.', '',
                '| City | Company | Field | What it does |', '|---|---|---|---|']
        out += [f'| {c["city"]}, {c["province"]} | {link(c)} | {c["category"]} | {cell(c["description"])} |' for c in early] + ['']
    return '\n'.join(out)


def build(text, rows):
    before, rest = text.split(START)
    _, after = rest.split(END)
    return f'{before}{START}\n{render(rows)}{END}{after}'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='Exit 1 if README.md is out of date')
    args = ap.parse_args()
    current = README.read_text(encoding='utf-8')
    updated = build(current, load_companies())
    if args.check:
        sys.exit('README.md is out of date. Run: python3 scripts/build_readme.py' if updated != current else 0)
    README.write_text(updated, encoding='utf-8')
    print('README.md updated')


if __name__ == '__main__':
    main()
