# Canadian AI Atlas 🇨🇦

**An independent, source-backed explorer of AI companies across Canada.**

> **Status (December 24, 2026):** functional MVP with **130 sourced organizations in 30 cities and communities across all 13 Canadian provinces and territories**. This is a *starter dataset*, not an exhaustive census of the Canadian AI industry. Entries include startups, scaleups, and AI-focused teams; inclusion is not an endorsement or a claim that an employer is hiring.

### Features

- Responsive directory with search, province/territory + city + AI specialization filters
- Interactive map (Leaflet + Natural Earth province outlines, both served from this repository); click a province or marker to filter. Counts are per city, not exact offices
- Company detail panels showing each source, its check date, and whether it supports identity, location or AI activity
- Accent-insensitive search, and shareable links for filters and companies (`?province=QC`, `?company=waabi`)
- Saved favorites in your own browser; CSV export of filtered results
- Structured suggestion form that produces reviewable JSON, with no backend or silent publishing
- Reproducible geography / web-discovery pipeline using GeoNames + optional Brave Search API
- Python validation and manual-review-only publishing; no dependency or build step for the site
- GitHub Pages ready

## Run locally

```bash
# From the repository root:
python3 -m http.server 8000 -d docs
# Open http://localhost:8000/
```

Requires only a modern browser. No map tiles, API key or CDN scripts are used; only the web fonts load from Google, with system fonts as the fallback. **Do not double-click `index.html`** because browsers restrict `fetch()` on `file://` URLs.

## Deploy to GitHub Pages

1. Push this repository to GitHub.
2. Go to **Settings → Pages → Build and deployment → Deploy from a branch**.
3. Choose **main**, **/docs**, and **Save**.
4. GitHub will publish the site at `https://YOUR-USERNAME.github.io/awesome-ai-ml-startups-canada/`.

No bundler, build, paid hosting, API key, or backend is needed for the static website.

## Discover candidates from *all* Canadian cities and settlements

The map only shows companies supported by sources. The discovery pipeline can search **every populated place in GeoNames' Canada gazetteer**, not a fixed list of major tech hubs. This does **not** mean every town already has a verified organization. The GeoNames gazetteer (CC BY 4.0; [source](https://www.geonames.org/export/)) is downloaded on request and cached as `data/canadian_places.csv` (not shipped in this starter archive).

```bash
# Plan searches for cities already in the dataset (offline)
python3 scripts/discover.py

# Plan nationwide searches: places with 1,000+ people, largest first, all regions interleaved (offline)
python3 scripts/discover.py --all-cities --max-queries 100

# Run them with Brave Search (optional, billed by your API plan)
export BRAVE_SEARCH_API_KEY='YOUR_KEY'
python3 scripts/discover.py --all-cities --max-queries 40 --live
```

- **Resumable:** completed searches are saved in `data/discovery_state.json`. Repeat the same command to continue; failed searches are tried again.
- **Bounded:** `--max-queries` caps searches per run. A search can use up to three API requests if the service is rate limiting or failing.
- **Scope:** as of December 2026, GeoNames gives about 3,050 places with 1,000+ people, which makes about 13,700 searches. `--min-population 0` includes all 21,000+ places; most have no recorded population. `--province QC` limits a run to one region.
- **Bilingual:** Quebec and New Brunswick also get French searches.
- **Triage:** results go to `data/candidates.jsonl`, deduplicated by URL and marked `new`, `aggregator` (LinkedIn, Crunchbase and similar) or `already_listed`. **These are leads for human review, not facts.**

**Add a reviewed organization:** copy `data/reviewed_example.json`, fill it in from sources you have opened, then run:

```bash
python3 scripts/add_company.py data/your_company.json --dry-run
python3 scripts/add_company.py data/your_company.json
```

Nothing is written unless the whole dataset still validates. Duplicates are detected by name, legal name and website.

## Tests

```bash
python3 scripts/validate_data.py                           # published data; also lists records needing another look
python3 -m unittest tests.test_data tests.test_discover    # no dependencies
node --test tests/core.test.js                             # search, CSV and map grouping
pip install playwright && playwright install chromium
python3 -m unittest tests.test_site                        # real browser
python3 scripts/check_links.py                             # needs internet
```

## Dataset schema

`docs/data/companies.json` is the source of truth. Each record has a name, stable slug ID, province, city, approximate city-centre coordinates, category, tags, a one-sentence description and `evidence: [{url, type, checked_on, supports}]`.

- `supports` lists what that page shows: `identity`, `location`, `ai_activity`. Every record needs all three covered.
- Optional: `legal_name` (as written in the source), `municipality` (for communities such as Scarborough or Dartmouth), `website`, `careers`, `github`, and `review_note` for known uncertainty.

**Evidence does not prove that a company is still hiring, still independent, or headquartered at its previously reported location.** Some initial websites are omitted because the exact URL was not verified; the source link is always available. Category/tag labels are editorial classifications, not official company statements.

### Sources

- Company websites: 74 organizations were added after their own site was checked for both a Canadian location and AI work. The links are in each record.
- [canadian-ai-companies](https://github.com/xiaoganghan/canadian-ai-companies) and [awesome-machine-learning-startups](https://github.com/gmberton/awesome-machine-learning-startups) were read for company names to look up. Their descriptions, figures, logos and code were not used.

- [Government of Canada — AI Compute Access Fund 44 SME recipients (Nov 26, 2026)](https://www.canada.ca/en/innovation-science-economic-development/news/2026/11/backgrounder-government-of-canada-supports-44-canadian-companies-using-ai-to-transform-industries-and-create-jobs.html) — 44 sourced company descriptions/cities, independently rephrased for this project. It gives the recipient's location, which is not proof of a headquarters.
- [AltaML](https://altaml.com/about), [Cohere](https://cohere.com/about), [Sanctuary AI](https://sanctuary.ai/about-us/), [Inverted AI](https://www.inverted.ai/company), [Waabi](https://waabi.ai/), [TetraGen Robotics](https://www.tetragen.ai/contact), [Picketa](https://www.picketa.com/contact-us), [Solink](https://solink.com/resources/solink-strengthens-ai-leadership-with-ottawa-expansion/) — official organization pages. Waabi, Inverted AI and Picketa also cite news coverage for facts their own pages do not state.
- [Tracktile](https://tracktile.io/blog/tracktile-seed-funding) and [BetaKit](https://betakit.com/tracktile-banks-on-maritime-hospitality-to-scale-its-operations-software-for-messy-manufacturing/) (PEI), [Fireweed AI](https://www.fireweedai.ca/about) (YT), [Town of Inuvik](https://www.inuvik.ca/business-directory/) (NT), [CBC North](https://www.cbc.ca/news/canada/north/inuit-innovators-ai-inuktitut-1.7618536) (NU) — focused northern and PEI coverage.

## Responsible use

- Avoid scraping prohibited sites and bulk-copying proprietary directories. Use company-owned sources, government listings, licensed datasets, search APIs, or explicit permission.
- Maintain provenance and checked dates. Prefer an official page for HQ, product, and careers links. Mark uncertainty rather than hallucinating details.
- Review every candidate for duplicate names, acquisitions, relocations, and AI specificity.
- Job openings, valuation, employee count, funding and GitHub stars are **not** currently included, because they have not been systematically verified.
- Coordinate and map-marker locations are approximate city centres, not company office addresses.
- For a public launch, consider a documented correction/removal policy and time-boxed refresh workflow.

## Layout

```text
docs/                    GitHub Pages static site
  app.js                 Filtering, map, bookmarks, export, suggestions
  core.js                Pure helpers shared with the tests
  data/companies.json    Published dataset (source of truth)
  data/canada.geojson    Province outlines from Natural Earth 1:50m
  vendor/leaflet/        Leaflet 1.9.4
scripts/
  validate_data.py       Schema, evidence, geography and duplicate checks
  add_company.py         Publish one reviewed company
  discover.py            GeoNames + optional Brave Search candidates
  check_links.py         Find broken links
  common.py              Shared normalization and file helpers
  seed_data.py           Historical first import; never touches published data
tests/                   Python, JavaScript and browser tests
.github/workflows/       Tests on each push; monthly link check
```

## License & attribution

Code and original presentation: [MIT License](LICENSE). Public directory records contain original short summaries and factual fields alongside their evidence URLs; follow original sources' rights and restrictions if using source contents independently. Optional [GeoNames data](https://www.geonames.org/) is CC BY 4.0 and must be attributed. Province outlines are from [Natural Earth](https://www.naturalearthdata.com/) (public domain). The header photo is [Moraine Lake sunrise](https://commons.wikimedia.org/wiki/File:Moraine_Lake_sunrise.jpg) by Jakub Fryš, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), resized; it keeps that licence and is not covered by MIT. Company logos in `docs/logos/` come from each company's own website, identify that company only, and belong to their owners. Leaflet is [BSD-2-Clause](docs/vendor/leaflet/LICENSE).

Contributions welcome: correct outdated data or submit an organization with a verifiable Canadian location and demonstrated AI activity. See [CONTRIBUTING.md](CONTRIBUTING.md).
