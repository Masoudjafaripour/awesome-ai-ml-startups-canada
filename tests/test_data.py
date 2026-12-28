import copy
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import add_company
import build_pages
import build_readme
import common
from validate_data import validate, warnings

TODAY = dt.date(2026, 12, 24)


def record(**changes):
    row = {
        'id': 'northern-ai', 'name': 'Northern AI', 'city': 'Yellowknife', 'province': 'NT', 'country': 'CA',
        'lat': 62.45, 'lng': -114.37, 'category': 'Enterprise AI', 'tags': ['ML'], 'description': 'Builds ML tools.',
        'website': 'https://northern.test/', 'last_checked': '2026-12-01',
        'evidence': [{'url': 'https://northern.test/about', 'type': 'official company website',
                      'checked_on': '2026-12-01', 'supports': ['identity', 'location', 'ai_activity']}],
    }
    row.update(changes)
    return row


class Validation(unittest.TestCase):
    def assertProblem(self, rows, text):
        problems = validate(rows, TODAY)
        self.assertTrue(any(text in p for p in problems), f'{text!r} not in {problems}')

    def test_valid_record(self):
        self.assertEqual(validate([record()], TODAY), [])

    def test_star_marks_foreign_headquarters(self):
        self.assertEqual(validate([record(hq='London, UK')], TODAY), [])
        self.assertTrue(build_readme.link(record(hq='London, UK')).endswith(') \\*'))
        self.assertNotIn('*', build_readme.link(record()))
        self.assertIn('Headquarters: London, UK', build_pages.item(record(hq='London, UK')))
        self.assertNotIn('*', build_pages.item(record()))

    def test_published_dataset(self):
        self.assertEqual(validate(common.load_companies()), [])

    def test_bad_values_are_reported_not_raised(self):
        cases = {
            'missing lat': {'lat': None}, 'coordinates outside Canada': {'lat': 40.7, 'lng': -74.0},
            'invalid province': {'province': 'XX'}, 'invalid tags': {'tags': 'ML'},
            'invalid last_checked date': {'last_checked': None}, 'last_checked is in the future': {'last_checked': '2027-01-01'},
            'placeholder website': {'website': 'https://example.com'}, 'malformed website': {'website': 'javascript:alert(1)'},
            'size range': {'size': {'range': 'big', 'url': 'https://a.test', 'type': 'x', 'checked_on': '2026-12-01'}},
            'keywords must': {'keywords': {'VLM': 'not a link'}},
            'size needs': {'size': '11–50'},
            'topics must be': {'topics': ['Not a tag']},
            'about longer': {'about': 'a' * 601},
            'ai_team needs': {'ai_team': '13'},
            'ai_team count': {'ai_team': {'count': 'many', 'role': 'AI researchers', 'url': 'https://a.test', 'checked_on': '2026-12-01'}},
            'more than 30 km': {'location': {'lat': 60.0, 'lng': -114.37, 'precision': 'area', 'url': 'https://a.test'}},
            'location needs': {'location': 'downtown'},
            'logo must be': {'logo': 'logos/missing.png'},
            'hq is only for': {'hq': 'Toronto, Canada'}, 'hq must be text': {'hq': 5},
            'unknown field': {'websit': 'x'}, 'no evidence': {'evidence': []}, 'id is not a slug': {'id': 'Northern AI'},
        }
        for text, change in cases.items():
            with self.subTest(text):
                self.assertProblem([record(**change)], text)
        self.assertProblem(['text'], 'must be an object')

    def test_every_claim_needs_evidence(self):
        row = record()
        row['evidence'][0]['supports'] = ['identity', 'ai_activity']
        self.assertProblem([row], 'no evidence supports location')

    def test_duplicates(self):
        other = dict(id='other', name='Other', website='https://other.test')
        self.assertEqual(validate([record(), record(**other)], TODAY), [])
        self.assertProblem([record(), record(**{**other, 'name': 'Northern A.I. Inc.'})], 'duplicate name')
        self.assertProblem([record(), record(**other, legal_name='Northern AI Ltd.')], 'duplicate name')
        self.assertProblem([record(), record(**{**other, 'website': 'http://www.northern.test/en'})], 'duplicate website')
        self.assertProblem([record(), record(**other, lat=62.0)], 'coordinates differ')

    def test_stale_records_warn(self):
        self.assertIn('last checked', warnings([record(last_checked='2025-01-01')], TODAY)[0])


class Identity(unittest.TestCase):
    def test_name_key(self):
        self.assertEqual(common.name_key('Montréal IA Inc.'), common.name_key('Montreal IA'))
        self.assertNotEqual(common.name_key('Element AI'), common.name_key('Element'))

    def test_canonical_url(self):
        self.assertEqual(common.canonical_url('https://www.a.ca/x/?utm_source=q&b=1#top'), 'a.ca/x?b=1')


class Readme(unittest.TestCase):
    def test_anchor_matches_github(self):
        self.assertEqual(build_readme.anchor("St. John's"), 'st-johns')
        self.assertEqual(build_readme.anchor('Québec City'), 'québec-city')

    def test_lists_every_company_once(self):
        rows = common.load_companies()
        text = build_readme.render(rows)
        for c in rows:
            self.assertEqual(text.count(f'| {build_readme.link(c)} |'), 1, c['name'])

    def test_rebuilding_is_stable(self):
        text = f'a\n{build_readme.START}\nold\n{build_readme.END}\nb'
        once = build_readme.build(text, [record()])
        self.assertEqual(build_readme.build(once, [record()]), once)
        self.assertNotIn('old', once)


class AddCompany(unittest.TestCase):
    def run_cli(self, candidate):
        with tempfile.TemporaryDirectory() as folder:
            data, review = Path(folder, 'companies.json'), Path(folder, 'review.json')
            data.write_text(json.dumps([record()]))
            review.write_text(json.dumps(candidate))
            with mock.patch.object(common, 'COMPANIES', data), mock.patch('builtins.print'), \
                    mock.patch.object(sys, 'argv', ['add_company.py', str(review)]):
                try:
                    add_company.main()
                except SystemExit as error:
                    return json.loads(data.read_text()), str(error)
            return json.loads(data.read_text()), None

    def candidate(self, **changes):
        row = copy.deepcopy(record(id=None, name='Aurora ML', website='https://aurora.test'))
        row.update(changes)
        return {k: v for k, v in row.items() if v is not None and k not in ('country', 'last_checked')}

    def test_publishes_sorted(self):
        rows, error = self.run_cli(self.candidate())
        self.assertIsNone(error)
        self.assertEqual([r['id'] for r in rows], ['aurora-ml', 'northern-ai'])

    def test_rejections_leave_data_untouched(self):
        for change in ({'website': 'https://northern.test'}, {'evidence': None}, {'typo': 1}):
            with self.subTest(change):
                rows, error = self.run_cli(self.candidate(**change))
                self.assertTrue(error)
                self.assertEqual(len(rows), 1)

    def test_example_is_rejected(self):
        rows, error = self.run_cli(json.loads((common.ROOT / 'data/reviewed_example.json').read_text()))
        self.assertIn('placeholder', error)


class Pages(unittest.TestCase):
    HOME = '<b id="companyStat">0</b><b id="cityStat">0</b><!-- browse:start --><!-- browse:end -->'

    def rows(self, count):
        return [record(id=f'co-{i}', name=f'Co {i} <&>', city='Toronto', province='ON') for i in range(count)]

    def test_page_only_with_enough_companies(self):
        few = build_pages.render(self.rows(build_pages.MIN_PAGE - 1), self.HOME)
        self.assertEqual(set(few), {'index.html', 'companies/index.html', 'sitemap.xml'})
        files = build_pages.render(self.rows(build_pages.MIN_PAGE), self.HOME)
        self.assertIn('companies/toronto/index.html', files)
        self.assertNotIn('companies/ontario/index.html', files)  # would repeat Toronto
        self.assertIn('Co 1 &lt;&amp;&gt;', files['companies/toronto/index.html'])
        self.assertIn('/companies/toronto/</loc>', files['sitemap.xml'])
        self.assertIn('id="companyStat">10<', files['index.html'])

    def test_full_list_has_every_company_once(self):
        rows = [c for c in common.load_companies() if not build_readme.is_early(c)]
        page = build_pages.render(rows, self.HOME)['companies/index.html']
        for c in rows:
            self.assertEqual(page.count(f'<li id="{c["id"]}">'), 1, c['id'])


if __name__ == '__main__':
    unittest.main()
