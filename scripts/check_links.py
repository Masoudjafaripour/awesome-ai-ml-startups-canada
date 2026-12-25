#!/usr/bin/env python3
"""Check every published link. Exits 1 only for links that are definitely broken.

Many sites refuse automated requests, so refusals and timeouts are reported as
UNCONFIRMED for a person to open, not treated as failures.
"""
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from common import load_companies

BROKEN = {404, 410}


def links(rows):
    found = {}
    for c in rows:
        for url in [c.get('website'), c.get('careers'), c.get('github')] + [e['url'] for e in c['evidence']]:
            if url:
                found.setdefault(url, []).append(c['name'])
    return found


def check(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'CanadianAIAtlas/0.2 link check'})
    try:
        with urllib.request.urlopen(request, timeout=10):
            return 'OK', ''
    except urllib.error.HTTPError as error:
        return ('BROKEN' if error.code in BROKEN else 'UNCONFIRMED'), f'HTTP {error.code}'
    except (OSError, ValueError) as error:
        return 'UNCONFIRMED', str(error)


def main():
    found = links(load_companies())
    with ThreadPoolExecutor(8) as pool:
        results = list(zip(found, pool.map(check, found)))
    for url, (status, detail) in results:
        if status != 'OK':
            names = found[url]
            print(f'{status}: {url} ({detail}) used by {names[0]}' + (f' +{len(names) - 1}' if len(names) > 1 else ''))
    statuses = [status for _, (status, _) in results]
    print(', '.join(f'{statuses.count(s)} {s.lower()}' for s in ('OK', 'UNCONFIRMED', 'BROKEN')))
    sys.exit(1 if 'BROKEN' in statuses else 0)


if __name__ == '__main__':
    main()
