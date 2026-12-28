#!/usr/bin/env python3
"""Rebuild the plain HTML company lists, the home page links and the sitemap from companies.json.

Writes docs/companies/, docs/sitemap.xml and the marked parts of docs/index.html.
Run after changing the dataset. Use --check to only report whether they are current.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from html import escape

from build_readme import is_early
from common import ROOT, fold, load_companies, slug
from urllib.parse import urlencode

DOCS = ROOT / 'docs'
SITE = 'https://masoudjafaripour.github.io/awesome-ai-ml-startups-canada/'
REPO = 'https://github.com/Masoudjafaripour/awesome-ai-ml-startups-canada'
MIN_PAGE = 10  # a place or field needs this many companies to get its own page
MAX_SHARE = 0.8  # skip a province page that would nearly repeat one city's page
PROVINCES = {
    'AB': 'Alberta', 'BC': 'British Columbia', 'MB': 'Manitoba', 'NB': 'New Brunswick',
    'NL': 'Newfoundland and Labrador', 'NS': 'Nova Scotia', 'NT': 'Northwest Territories', 'NU': 'Nunavut',
    'ON': 'Ontario', 'PE': 'Prince Edward Island', 'QC': 'Quebec', 'SK': 'Saskatchewan', 'YT': 'Yukon',
}
FIELD_TITLES = {
    'Enterprise AI': 'Enterprise AI companies', 'Healthcare & Bio': 'Healthcare and biotech AI companies',
    'Fintech': 'AI fintech companies', 'Industrial AI': 'Industrial AI companies',
    'LLMs & Agents': 'LLM and AI agent companies', 'Media & Creative': 'Media and creative AI companies',
    'Robotics': 'Robotics and AI companies', 'Computer Vision': 'Computer vision companies',
    'Climate & Energy': 'Climate and energy AI companies', 'Mobility & Transport': 'Mobility and transport AI companies',
    'Cybersecurity': 'AI cybersecurity companies', 'AgTech': 'AgTech AI companies',
    'Geospatial': 'Geospatial AI companies', 'ML Infrastructure': 'Machine learning infrastructure companies',
}


def by_name(rows):
    return sorted(rows, key=lambda c: fold(c['name']))


def top(rows, key, count=4):
    ranked = sorted(Counter(c[key] for c in rows).items(), key=lambda item: (-item[1], fold(item[0])))[:count]
    names = [f'{name} ({n})' for name, n in ranked]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


def plan(rows):
    """The place and field pages to write: dicts with kind, slug, label, title, intro, rows and map query."""
    cities, provinces, fields = defaultdict(list), defaultdict(list), defaultdict(list)
    for c in by_name(rows):
        cities[c['city'], c['province']].append(c)
        provinces[c['province']].append(c)
        fields[c['category']].append(c)
    pages = []

    def add(kind, label, title, group, intro, query):
        pages.append({'kind': kind, 'slug': slug(label), 'label': label, 'title': title, 'rows': group,
                      'intro': intro, 'query': query})

    for (city, code), group in cities.items():
        if len(group) >= MIN_PAGE:
            add('city', city, f'AI companies and startups in {city}', group,
                f'{len(group)} companies in {city}, {PROVINCES[code]}, that build or use AI and machine learning. '
                f'The most common fields are {top(group, "category")}.', {'province': code, 'city': city})
    for code, group in provinces.items():
        if len(group) >= MIN_PAGE and max(Counter(c['city'] for c in group).values()) <= MAX_SHARE * len(group):
            add('province', PROVINCES[code], f'AI companies and startups in {PROVINCES[code]}', group,
                f'{len(group)} companies in {PROVINCES[code]} that build or use AI and machine learning. '
                f'Most are in {top(group, "city")}.', {'province': code})
    for field, group in fields.items():
        if len(group) >= MIN_PAGE:
            title = FIELD_TITLES.get(field, f'{field} companies')
            add('field', field, f'{title} in Canada', group,
                f'{len(group)} companies working in Canada. Most are in {top(group, "city")}.', {'category': field})
    pages.sort(key=lambda p: (-len(p['rows']), p['slug']))
    slugs = [p['slug'] for p in pages]
    if len(set(slugs)) != len(slugs):
        raise SystemExit('Two pages would share an address: ' + ', '.join(sorted(slugs)))
    return pages


def item(c, where=True, long=True):
    href = c['website'] or c['evidence'][0]['url']
    facts = ([f'{c["city"]}, {c["province"]}'] if where else []) + [c['category']]
    star = f' <span class="hq-mark" title="Headquarters: {escape(c["hq"])}">*</span>' if c.get('hq') else ''
    text = (c.get('about') if long else None) or c['description']
    return (f'<li id="{escape(c["id"])}"><h3><a href="{escape(href)}">{escape(c["name"])}</a>{star}</h3>'
            f'<p class="list-facts">{escape(" · ".join(facts))}</p><p>{escape(text)}</p></li>')


def hq_note(rows):
    return '    <p class="hq-note">* Headquartered outside Canada</p>\n' if any(c.get('hq') for c in rows) else ''


def links(pages, prefix):
    out = []
    for kind, heading in (('city', 'By city'), ('province', 'By province'), ('field', 'By field')):
        entries = ''.join(f'<li><a href="{prefix}{p["slug"]}/">{escape(p["label"])}</a> {len(p["rows"])}</li>'
                          for p in pages if p['kind'] == kind)
        if entries:
            out.append(f'<div><h3>{heading}</h3><ul>{entries}</ul></div>')
    return '\n'.join(out)


def document(path, title, intro, body, root):
    url = SITE + path
    trail = [('Canadian AI Atlas', SITE), ('All companies', SITE + 'companies/')]
    if path != 'companies/':
        trail.append((title, url))
    data = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': name, 'item': link} for i, (name, link) in enumerate(trail, 1)]}
    ld = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    crumbs = f'<a href="{root}">Map</a>' + (f' / <a href="{root}companies/">All companies</a>' if len(trail) > 2 else '')
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)} | Canadian AI Atlas</title>
  <meta name="description" content="{escape(intro)}" />
  <link rel="canonical" href="{url}" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{escape(title)}" />
  <meta property="og:description" content="{escape(intro)}" />
  <meta property="og:url" content="{url}" />
  <meta property="og:image" content="{SITE}images/moraine-lake-1100.jpg" />
  <meta name="theme-color" content="#fbf6ec" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Libre+Caslon+Condensed:wght@400;500;600&amp;family=Libre+Franklin:wght@400;500;600&amp;display=swap" rel="stylesheet" />
  <link rel="icon" href="{root}favicon.svg" type="image/svg+xml" />
  <link rel="stylesheet" href="{root}styles.css" />
  <script type="application/ld+json">{ld}</script>
</head>
<body>
  <header class="header wrap"><a href="{root}" class="brand"><svg viewBox="0 0 44 30" aria-hidden="true"><path d="M2 28 16 6l7 11 5-7 14 18Z" /><path d="m11 14 5 4 4-5" /></svg><span>Canadian AI Atlas</span></a><nav class="nav"><a href="{root}#explore">Map and directory</a><a href="{root}#method">How we check</a></nav></header>
  <main class="list-page wrap">
    <p class="crumbs">{crumbs}</p>
    <h1>{escape(title)}</h1>
    <p class="list-intro">{escape(intro)}</p>
{body}
  </main>
  <footer class="footer wrap"><p><strong>Canadian AI Atlas</strong><br />Independent, and not affiliated with the companies listed. Details may change.</p><div class="footer-links"><a href="{root}companies/">All companies</a><a href="{REPO}">GitHub</a></div></footer>
</body>
</html>
'''


def replace_part(text, name, content):
    start, end = f'<!-- {name}:start -->', f'<!-- {name}:end -->'
    before, rest = text.split(start)
    _, after = rest.split(end)
    return f'{before}{start}\n{content}\n{end}{after}'


def render(everything, home):
    """Every generated file as {path relative to docs: text}."""
    rows = by_name(c for c in everything if not is_early(c))
    pages = plan(rows)
    communities = len({(c['city'], c['province']) for c in rows})
    files, dates = {}, {}
    for p in pages:
        path = f'companies/{p["slug"]}/'
        others = [q for q in pages if q['kind'] == p['kind'] and q is not p]
        body = (f'    <p><a class="btn btn-primary" href="../../?{escape(urlencode(p["query"]))}">See them on the map</a></p>\n' + hq_note(p['rows']) +
                '    <ul class="company-list">\n' + '\n'.join(item(c, where=p['kind'] != 'city') for c in p['rows']) + '\n    </ul>\n'
                '    <h2>More lists</h2>\n    <div class="browse-links">' + links(others, '../') + '</div>')
        files[path + 'index.html'] = document(path, p['title'], p['intro'], body, '../../')
        dates[path] = max(c['last_checked'] for c in p['rows'])
    letters = defaultdict(list)
    for c in rows:
        first = fold(c['name'])[0]
        letters[first.upper() if first.isalpha() else '0–9'].append(c)
    body = ('    <div class="browse-links">' + links(pages, './') + '</div>\n' + hq_note(rows) + '\n'.join(
        f'    <h2>{letter}</h2>\n    <ul class="company-list">\n' + '\n'.join(item(c, long=False) for c in group) + '\n    </ul>'
        for letter, group in letters.items()))
    intro = (f'An A to Z list of {len(rows)} AI and ML companies and startups in {communities} Canadian communities, '
             'with what each one does.')
    files['companies/index.html'] = document('companies/', 'AI and machine learning companies in Canada', intro, body, '../')
    latest = max(c['last_checked'] for c in rows)
    dates['companies/'] = dates[''] = latest
    files['sitemap.xml'] = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            + ''.join(f'  <url><loc>{SITE}{path}</loc><lastmod>{dates[path]}</lastmod></url>\n' for path in sorted(dates))
                            + '</urlset>\n')
    home = replace_part(home, 'browse', links(pages, './companies/'))
    home = re.sub(r'(id="companyStat">)\d+', rf'\g<1>{len(rows)}', home)
    home = re.sub(r'(id="cityStat">)\d+', rf'\g<1>{communities}', home)
    files['index.html'] = home
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='Exit 1 if any generated page is out of date')
    args = ap.parse_args()
    files = render(load_companies(), (DOCS / 'index.html').read_text(encoding='utf-8'))
    extra = [p for p in (DOCS / 'companies').glob('*/index.html') if p.relative_to(DOCS).as_posix() not in files]
    stale = [name for name, text in files.items()
             if not (DOCS / name).exists() or (DOCS / name).read_text(encoding='utf-8') != text]
    if args.check:
        sys.exit('Pages are out of date. Run: python3 scripts/build_pages.py' if stale or extra else 0)
    for name in stale:
        (DOCS / name).parent.mkdir(parents=True, exist_ok=True)
        (DOCS / name).write_text(files[name], encoding='utf-8')
    for page in extra:
        page.unlink()
        page.parent.rmdir()
    print(f'{len(stale)} pages updated, {len(extra)} removed')


if __name__ == '__main__':
    main()
