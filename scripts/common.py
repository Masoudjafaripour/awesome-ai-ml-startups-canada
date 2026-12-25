"""Shared helpers: normalization used for identity checks, and safe file writes."""
import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse

ROOT = Path(__file__).resolve().parents[1]
COMPANIES = ROOT / 'docs/data/companies.json'

LEGAL_SUFFIXES = {'inc', 'incorporated', 'ltd', 'ltee', 'limited', 'corp', 'corporation', 'co', 'llc', 'ulc'}
TRACKING = {'gclid', 'fbclid', 'ref', 'source', 'mc_cid', 'mc_eid'}


def fold(text):
    """Lowercase and strip accents: 'Montréal' -> 'montreal'."""
    text = unicodedata.normalize('NFKD', text or '')
    return ''.join(ch for ch in text if not unicodedata.combining(ch)).casefold()


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', fold(text)).strip('-')


def name_key(name):
    """Identity key ignoring accents, punctuation and trailing legal suffixes."""
    words = re.findall(r'[^\W_]+', fold(name))
    while len(words) > 1 and words[-1] in LEGAL_SUFFIXES:
        words.pop()
    return ''.join(words)


def host(url):
    """Hostname without 'www.', or '' when the URL is unusable."""
    try:
        name = urlparse(url or '').hostname or ''
    except ValueError:
        return ''
    return name[4:] if name.startswith('www.') else name


def valid_url(url):
    try:
        return isinstance(url, str) and urlparse(url).scheme in {'http', 'https'} and bool(host(url))
    except ValueError:
        return False


def canonical_url(url):
    """Comparable URL: no scheme, www, fragment, tracking parameters or trailing slash."""
    parsed = urlparse(url)
    query = [(k, v) for k, v in parse_qsl(parsed.query)
             if k.lower() not in TRACKING and not k.lower().startswith('utm_')]
    return host(url) + parsed.path.rstrip('/') + ('?' + urlencode(sorted(query)) if query else '')


def load_companies():
    return json.loads(COMPANIES.read_text(encoding='utf-8'))


def write_json(path, value):
    """Write through a temporary file so an interrupted run cannot truncate the data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(temporary, path)
