import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import discover


def place(city, province, population=0):
    return {'city': city, 'province': province, 'population': str(population)}


def geo(name, feature='PPL', admin='10', population='5', kind='P'):
    cols = [''] * 19
    cols[1], cols[4], cols[5], cols[6], cols[7], cols[10], cols[14] = name, '1', '2', kind, feature, admin, population
    return '\t'.join(cols)


def http_error(code):
    return urllib.error.HTTPError('https://x.test', code, 'error', {}, io.BytesIO())


class Planning(unittest.TestCase):
    def test_largest_first_and_regions_interleaved(self):
        places = [place('Abbey', 'ON', 1), place('Toronto', 'ON', 900), place('Iqaluit', 'NU', 7)]
        self.assertEqual([p['city'] for p in discover.order_places(places)], ['Iqaluit', 'Toronto', 'Abbey'])

    def test_french_queries_only_where_relevant(self):
        text = lambda province: ' '.join(q[3] for q in discover.build_queries([place('X', province)]))
        self.assertIn('intelligence artificielle', text('QC'))
        self.assertNotIn('intelligence artificielle', text('AB'))

    def test_parse_places(self):
        lines = [geo('Québec'), geo('Quebec', population='9'), geo('Ghost', 'PPLH'), geo('Lake', kind='H'), geo('US', admin='99')]
        rows = discover.parse_places('CA.10\tQuebec\tQuebec\t1', lines)
        self.assertEqual([(r['city'], r['population']) for r in rows], [('Quebec', '9')])


class Search(unittest.TestCase):
    def test_retries_then_succeeds(self):
        with mock.patch.object(discover, 'get', side_effect=[http_error(429), http_error(503), b'{"web":{}}']) as get:
            self.assertEqual(discover.fetch_search('q', 'k', sleep=lambda s: None), {'web': {}})
        self.assertEqual(get.call_count, 3)

    def test_bad_key_stops_immediately(self):
        with mock.patch.object(discover, 'get', side_effect=http_error(401)) as get:
            with self.assertRaises(discover.FatalSearchError):
                discover.fetch_search('q', 'k', sleep=lambda s: None)
        self.assertEqual(get.call_count, 1)

    def test_triage(self):
        listed = {'cohere.com'}
        for url, expected in {'https://docs.cohere.com/x': 'already_listed', 'https://ca.linkedin.com/c': 'aggregator',
                              'https://notcohere.com': 'new', 'https://netflix.com': 'new'}.items():
            self.assertEqual(discover.triage(url, listed), expected, url)

    def test_live_run_dedupes_and_records_only_successes(self):
        hits = {'web': {'results': [{'url': 'https://www.new.test/?utm_source=a'}, {'url': 'https://new.test'}, {'url': 'bad'}]}}
        batch = [('X', 'AB', 't', 'first'), ('Y', 'AB', 't', 'second'), ('Z', 'AB', 't', 'third')]
        with tempfile.TemporaryDirectory() as folder, mock.patch('builtins.print'), \
                mock.patch.multiple(discover, OUT=Path(folder), STATE=Path(folder, 's.json'), CANDIDATES=Path(folder, 'c.jsonl')), \
                mock.patch.object(discover, 'fetch_search', side_effect=[hits, http_error(500), hits]):
            with self.assertRaises(SystemExit):
                discover.run_live(batch, 'k', 0)
            lines = discover.CANDIDATES.read_text().splitlines()
            self.assertEqual([json.loads(line)['domain'] for line in lines], ['new.test'])
            self.assertEqual(set(discover.load_state()['completed']), {'first', 'third'})


if __name__ == '__main__':
    unittest.main()
