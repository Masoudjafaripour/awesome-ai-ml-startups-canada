"""Browser tests. Skipped unless Playwright is installed (pip install playwright).

Set ATLAS_BROWSER_CHANNEL=chrome to use an installed Chrome.
"""
import functools
import http.server
import os
import threading
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

DOCS = Path(__file__).resolve().parents[1] / 'docs'


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    # The default queue of 5 drops connections when the page requests many logos at once.
    request_queue_size = 128


@unittest.skipUnless(sync_playwright, 'Playwright is not installed')
class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server(('127.0.0.1', 0), functools.partial(Quiet, directory=str(DOCS)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}/'
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(channel=os.getenv('ATLAS_BROWSER_CHANNEL') or None)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def open(self, query='', width=1280):
        page = self.browser.new_page(viewport={'width': width, 'height': 850})
        page.set_default_timeout(8000)
        self.addCleanup(page.close)
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        # External fonts are optional; block them so tests do not depend on the network.
        page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(self.base) else r.abort())
        page.goto(self.base + query)
        page.wait_for_selector('.company-card')
        # Outlines are hidden on city street maps, so wait for the data, not the shapes.
        page.wait_for_function('state.regions')
        return page

    def count(self, page):
        return int(page.inner_text('#resultCount'))

    def test_loads_and_map_totals_match(self):
        page = self.open()
        pins = [int(t) for t in page.locator('.atlas-pin').all_inner_texts()]
        self.assertEqual(sum(pins), self.count(page))
        self.assertEqual(page.locator('#map path.leaflet-interactive').count(), 13)
        self.assertEqual(page.evaluate("getComputedStyle(document.querySelector('#map')).overflow"), 'hidden')
        self.assertEqual(self.errors, [])

    def test_no_sideways_scroll_on_phones(self):
        for width in (320, 375, 768):
            with self.subTest(width):
                page = self.open(width=width)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                button = page.locator('#suggestBtn').bounding_box()
                self.assertLessEqual(button['x'] + button['width'], width)

    def test_search_filters_and_reset(self):
        page = self.open()
        total = self.count(page)
        page.fill('#search', 'montreal')
        self.assertGreater(self.count(page), 0)
        page.fill('#search', 'zzzz')
        self.assertIn('No matches', page.inner_text('#cards'))
        page.click('#resetBtn')
        self.assertEqual(self.count(page), total)
        page.select_option('#provinceSelect', 'NU')
        self.assertEqual(self.count(page), 1)
        self.assertIn('province=NU', page.url)

    def test_header_search_filters_the_list(self):
        page = self.open()
        page.fill('#heroQuery', 'edmonton')
        page.click('#heroSearch button')
        self.assertEqual(page.input_value('#search'), 'edmonton')
        self.assertIn('Edmonton', page.locator('.company-card').first.inner_text())
        broken = page.evaluate("[...document.querySelectorAll('.logo img')].filter(i => i.complete && !i.naturalWidth).length")
        self.assertEqual(broken, 0)

    def test_show_more_ends_with_every_company(self):
        page = self.open()
        for _ in range(100):
            if not page.locator('#loadMore').is_visible():
                break
            page.click('#loadMore')
        self.assertFalse(page.locator('#loadMore').is_visible())
        self.assertEqual(page.locator('.company-card').count(), self.count(page))

    def map_scale(self, page):
        """On-screen width of Alberta, which grows as the map zooms in."""
        page.wait_for_timeout(300)
        return page.locator('#map path.leaflet-interactive').first.evaluate('e => e.getBBox().width')

    def test_map_returns_to_canada_when_filters_change(self):
        page = self.open()
        home = self.map_scale(page)
        page.click('.leaflet-control-zoom-in')
        page.wait_for_timeout(400)
        self.assertNotAlmostEqual(self.map_scale(page), home, delta=1)
        previous = None
        for topic in ('LLM', 'Robotics'):
            page.click(f'[data-topic="{topic}"]')
            self.assertAlmostEqual(self.map_scale(page), home, delta=1)
            names = page.locator('.company-card h4').all_inner_texts()
            self.assertNotEqual(names, previous)
            self.assertIn(str(self.count(page)), page.inner_text('#matchCount'))
            previous = names

    def test_search_button_shows_results(self):
        page = self.open()
        page.fill('#search', 'robotics')
        page.click('#searchBtn')
        page.wait_for_function("Math.abs(document.querySelector('#results').getBoundingClientRect().top) < 60")

    def test_size_is_shown_and_sortable(self):
        page = self.open()
        self.assertEqual(page.locator('.size').count(), page.locator('.company-card').count())
        page.select_option('#sortSelect', 'size')
        self.assertIn('1,000+ people', page.locator('.size').first.inner_text())

    def test_province_is_shown_whole_and_city_zooms_a_little(self):
        page = self.open()
        page.wait_for_selector('.leaflet-overlay-pane path')
        area = '''() => { const p = [...document.querySelectorAll('.leaflet-overlay-pane path')]
            .find(e => e.getAttribute('fill') === '#f0b98d').getBoundingClientRect();
            const m = document.querySelector('#map').getBoundingClientRect();
            return {whole: p.top >= m.top && p.bottom <= m.bottom && p.left >= m.left && p.right <= m.right, width: p.width}; }'''
        for code in ('AB', 'ON', 'NU', 'PE'):
            page.select_option('#provinceSelect', code)
            self.assertTrue(page.evaluate(area)['whole'], code)
        page.select_option('#provinceSelect', 'AB')
        zoom = 'state.map.getZoom()'
        province = page.evaluate(zoom)
        page.select_option('#citySelect', 'Edmonton')
        self.assertGreaterEqual(page.evaluate(zoom), 10)
        page.select_option('#citySelect', '')
        self.assertEqual(page.evaluate(zoom), province)
        page.select_option('#provinceSelect', 'PE')
        island = page.evaluate(zoom)
        page.select_option('#citySelect', 'Charlottetown')
        self.assertGreater(page.evaluate(zoom), island)
        direct = self.open('?province=AB')
        direct.wait_for_function(f'{zoom} === {province}')

    def test_hidden_keyword_is_searchable(self):
        page = self.open('?q=VLM')
        self.assertIn('OnDeck', page.locator('.company-card').all_inner_texts().__str__())
        self.assertEqual(page.locator('[data-topic=VLM]').count(), 0)

    def test_city_shows_streets_and_a_pin_per_company(self):
        page = self.open()
        streets = 'state.map.hasLayer(state.streets)'
        self.assertFalse(page.evaluate(streets))
        page.select_option('#provinceSelect', 'NL')
        page.select_option('#citySelect', "St. John's")
        self.assertTrue(page.evaluate(streets))
        self.assertIn('OpenStreetMap', page.inner_text('.leaflet-control-attribution'))
        # Every company in the city is on the map: alone, in a group, or named below it.
        shown = page.evaluate('''() => [...document.querySelectorAll('.leaflet-marker-icon')]
            .reduce((n, e) => n + (e.querySelector('.company-pin') ? 1 : Number(e.textContent)), 0)''')
        self.assertEqual(shown + page.locator('#mapCaption button').count(), self.count(page))
        page.locator('.leaflet-marker-icon:has(.company-pin)').first.evaluate('e => e.click()')
        name = page.locator('.pin-list button').first.inner_text()
        page.locator('.pin-list button').first.click()
        self.assertEqual(page.inner_text('#companyDetail h2'), name)
        page.click('#closeCompany')
        page.select_option('#citySelect', '')
        self.assertFalse(page.evaluate(streets))
        # Small groups are separate pins, never a number.
        for query in ('?city=Edmonton&topic=Agents', '?city=Edmonton&topic=Computer%20vision', '?city=Vancouver&topic=Agents'):
            small = self.open(query)
            self.assertEqual(small.locator('.atlas-pin').count(), 0, query)
            self.assertTrue(small.evaluate('''() => { const m = document.querySelector('#map').getBoundingClientRect();
                return [...document.querySelectorAll('.company-pin')].every(e => { const p = e.getBoundingClientRect();
                    return p.left >= m.left && p.right <= m.right && p.top >= m.top && p.bottom <= m.bottom; }); }'''), query)
            self.assertEqual(small.locator('.company-pin:not(.unplaced)').count() + small.locator('#mapCaption button').count(), self.count(small))
        toronto = self.open('?province=ON&city=Toronto')
        unplaced = toronto.evaluate('state.filtered.filter(c => !c.location).map(nameText)')
        self.assertEqual(toronto.locator('#mapCaption button').all_inner_texts(), unplaced)
        self.assertEqual(self.errors, [])

    def test_national_map_names_places_and_fit_button_restores_view(self):
        page = self.open()
        labels = page.locator('.map-label').all_inner_texts()
        for name in ('Alberta', 'Ontario', 'Nunavut', 'Toronto', 'Montréal', 'Vancouver', 'Calgary'):
            self.assertIn(name, labels)
        view = '[state.map.getZoom(), state.map.getCenter().lat.toFixed(1), state.map.getCenter().lng.toFixed(1)]'
        for query in ('', '?province=AB', '?city=Edmonton'):
            page = self.open(query)
            before = page.evaluate(view)
            page.click('.leaflet-control-zoom-in')
            page.wait_for_timeout(400)
            page.evaluate('state.map.panBy([200, 100], {animate: false})')
            self.assertNotEqual(page.evaluate(view), before, query)
            page.click('#fitBtn')
            self.assertEqual(page.evaluate(view), before, query)
        self.assertEqual(page.locator('.map-label').count(), 0)
        self.assertEqual(self.errors, [])

    def test_finance_filters(self):
        page = self.open()
        page.click('[data-topic="Finance"]')
        broad = self.count(page)
        found = {}
        for topic in ('Trading & investing', 'Credit & lending', 'Fraud detection', 'Insurance'):
            # Not shown as buttons, but still reachable from a link or the search box.
            found[topic] = self.count(self.open(f'?topic={topic.replace(" ", "%20").replace("&", "%26")}'))
            self.assertGreater(found[topic], 3, topic)
        self.assertGreaterEqual(broad, max(found.values()))
        self.assertEqual(self.count(self.open('?topic=Image%20generation')) > 0, True)

    def test_estimated_size_is_labelled(self):
        page = self.open('?q=Acerta')
        self.assertEqual(page.locator('.size').first.inner_text(), '11–50 people (est.)')

    def test_marker_filters_to_city(self):
        page = self.open('?province=YT')
        page.select_option('#provinceSelect', '')
        page.locator('.leaflet-marker-icon[aria-label^="Whitehorse"]').click()
        self.assertEqual(page.input_value('#citySelect'), 'Whitehorse')

    def test_unknown_url_filters_are_ignored(self):
        self.assertEqual(self.count(self.open('?province=ZZ&category=Nope')), self.count(self.open()))

    def test_saving_keeps_focus_and_persists(self):
        page = self.open()
        page.locator('[data-fave]').first.focus()
        page.keyboard.press('Enter')
        self.assertTrue(page.evaluate("document.activeElement.matches('[data-fave].active')"))
        page.click('#savedBtn')
        self.assertEqual(self.count(page), 1)
        page.reload()
        page.wait_for_selector('.favorite.active')

    def test_technical_terms_are_searchable(self):
        page = self.open()
        for term, company in (('image generation', 'ideogram'), ('text-to-video', 'viggle'), ('finetuning', 'cohere'),
                              ('post-training', 'cohere'), ('knowledge distillation', 'cohere'), ('quantization', 'taalas')):
            page.fill('#search', term)
            page.wait_for_function('t => location.search.includes(new URLSearchParams({q: t}).toString())', arg=term)
            self.assertIn(company, page.evaluate('state.filtered.map(c => c.id)'), term)
        self.assertGreater(page.locator('#searchTerms option').count(), 100)

    def test_open_company_is_in_the_address(self):
        page = self.open('?city=Toronto&company=waabi')
        query = lambda: page.evaluate('location.search')
        self.assertIn('company=waabi', query())
        for close in (lambda: page.click('#closeCompany'), lambda: page.keyboard.press('Escape'),
                      lambda: page.evaluate("document.querySelector('#companyDialog').click()")):
            page.evaluate("showCompany('waabi')")
            self.assertIn('company=waabi', query())
            close()
            page.wait_for_function("!location.search.includes('company')")
            self.assertIn('city=Toronto', query())
        self.assertFalse(self.open('?company=nope').evaluate("document.querySelector('#companyDialog').open"))

    def test_details_show_people_and_ai_team(self):
        page = self.open('?company=sportlogiq')
        self.assertIn('13 AI researchers', page.inner_text('.detail-people'))
        page.evaluate("document.querySelector('#companyDialog').close()")
        page.evaluate("showCompany('waabi')")
        self.assertIn('Not found', page.inner_text('.detail-people'))

    def test_details_show_longer_text_and_main_topics(self):
        page = self.open('?company=daisy-intelligence')
        self.assertIn('What they do', page.inner_text('#companyDetail'))
        self.assertGreater(len(page.inner_text('.detail-about')), 100)
        missing = page.evaluate('state.companies.find(c => !c.about).id')
        page.evaluate('id => showCompany(id)', missing)
        self.assertEqual(page.locator('.detail-about').count(), 0)
        page.evaluate("showCompany('cohere')")
        self.assertLessEqual(page.locator('#companyDetail .detail-chips span').count(), 8)

    def test_early_listings_are_separate_but_reachable(self):
        page = self.open()
        early = page.evaluate('state.companies.filter(AtlasCore.isEarly).length')
        before = self.count(page)
        self.assertEqual(before, page.evaluate('state.companies.length') - early)
        page.click('#earlyBtn')
        self.assertEqual(self.count(page), before + early)
        self.assertIn('early=1', page.evaluate('location.search'))
        page.click('#earlyBtn')
        self.assertEqual(self.count(page), before)
        page = self.open('?company=chick-pick')
        self.assertIn('Chick Pick', page.inner_text('#companyDetail'))

    def test_city_view_keeps_suburban_pins_in_view(self):
        for query in ('?province=BC&city=Surrey', '?province=ON&city=Ottawa'):
            page = self.open(query)
            outside = page.evaluate('''() => { const b = state.map.getBounds();
                return state.filtered.filter(x => x.location && !b.contains([x.location.lat, x.location.lng])).map(x => x.name); }''')
            self.assertEqual(outside, [], query)

    def test_star_marks_foreign_headquarters(self):
        page = self.open('?city=Vancouver&q=wayve')
        self.assertEqual(page.inner_text('.company-card h4'), 'Wayve *')
        self.assertEqual(page.locator('#map .pin-star').count(), 1)
        page.click('[data-details="wayve"]')
        self.assertIn('Headquarters: London, UK', page.inner_text('#companyDetail'))
        self.assertTrue(page.locator('.explore .hq-note').is_visible())
        local = self.open('?city=Vancouver&q=sanctuary')
        self.assertEqual(local.locator('.hq-mark, .pin-star').count(), 0)
        self.assertEqual(self.errors, [])

    def test_every_company_is_on_the_map(self):
        page = self.open()
        missing = page.evaluate('''() => { const shown = () => [...document.querySelectorAll('#map .atlas-pin, #map .company-pin')]
                .reduce((n, e) => n + (e.matches('.atlas-pin, .unplaced') ? Number(e.textContent) : 1), 0);
            const bad = shown() === state.filtered.length ? [] : ['Canada'];
            const places = new Map(state.companies.map(c => [c.province + c.city, c]));
            for (const c of places.values()) { setPlace(c.province, c.city);
                if (state.map.getZoom() < STREET_ZOOM || shown() !== state.filtered.length) bad.push(c.city); }
            return bad; }''')
        self.assertEqual(missing, [])

    def test_details_link_and_suggestion(self):
        page = self.open('?company=waabi')
        self.assertIn('supports', page.inner_text('#companyDetail'))
        page.click('#closeCompany')
        page.click('#suggestBtn')
        page.fill('#suggestForm [name=name]', 'Test & Co')
        page.fill('#suggestForm [name=city]', 'Regina')
        page.fill('#suggestForm [name=source]', 'https://a.test')
        page.fill('#suggestForm [name=description]', 'ML')
        page.click('#suggestForm [type=submit]')
        page.wait_for_selector('#suggestIssue', state='visible')
        self.assertIn('Test+%26+Co', page.get_attribute('#suggestIssue', 'href'))


if __name__ == '__main__':
    unittest.main()
