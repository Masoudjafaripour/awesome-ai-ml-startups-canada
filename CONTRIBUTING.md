# Contributing

## What belongs here

Companies and teams that work in Canada and clearly build or apply AI. They don't need venture funding, a minimum size or open jobs.

## Add a company

1. Copy `data/reviewed_example.json` and fill it in from pages you have opened yourself.
2. For each source, set `supports` to only what that page states: `identity`, `location`, `ai_activity`. All three must be covered.
3. Write one sentence in your own words. Use city-centre coordinates for `lat` and `lng`. If the company publishes its address, you can add a `location` (postal code position, `precision` of `postal code` or `area`, and the page's `url`) for the city map. If the head office is outside Canada, set `hq` (such as `London, UK`); the site marks the company with a `*`.
4. Check, publish and update the README:

```bash
python3 scripts/add_company.py data/your_company.json --dry-run
python3 scripts/add_company.py data/your_company.json
python3 scripts/build_readme.py
python3 scripts/build_pages.py
```

5. Open a pull request and mention anything you are unsure about.

For a correction, edit `docs/data/companies.json`, cite the source, and run `build_readme.py` and `build_pages.py`. To ask for a company or logo to be removed, open an issue.

Please don't copy descriptions or import other directories in bulk. Use them only for names to look up.

## Data format

`docs/data/companies.json` is the source of truth. `validate_data.py` lists the allowed categories and source types. Optional fields:

| Field | Use |
|---|---|
| `legal_name` | The name as written in the source |
| `municipality` | The larger city for places such as Scarborough or Dartmouth |
| `website`, `careers`, `github` | Official links only |
| `logo` | `logos/<id>.png`, stored in `docs/logos/` |
| `about` | What the company does in more detail: 2 to 4 sentences in your own words, up to 600 characters. Leave it out if there is no good source |
| `topics` | Up to 8 of the tags and keywords that describe the company's main work, shown in its details. Leave out passing mentions |
| `keywords` | Technical topics, such as VLM or RAG, each with the page that supports it. Searchable only. `find_keywords.py` suggests them from company websites; keep only what describes the company's own work |
| `size` | Employee range with its source and check date. Start `type` with `estimate from` for third-party directories, which shows "est." on the site. Leave it out if unknown or if sources conflict |
| `ai_team` | AI/ML headcount stated by the company or the press: `count` ("13", "200+", "about 200"), `role` (who is counted), `url` and `checked_on`. Never estimate it |
| `review_note` | A known doubt, shown on the site |

## Find new companies

`discover.py` plans searches for Canadian places using [GeoNames](https://www.geonames.org/) (CC BY 4.0), largest first, with every region taking a turn. Without `--live` it only writes a plan.

```bash
python3 scripts/discover.py --all-cities --max-queries 40

export BRAVE_SEARCH_API_KEY='YOUR_KEY'   # billed by your Brave plan
python3 scripts/discover.py --all-cities --max-queries 40 --live
```

- Repeat the same command to continue where it stopped.
- `--max-queries` caps searches per run. A search can use up to three requests if the service is failing.
- `--province QC` limits the region; `--min-population 0` includes every place.
- Results go to `data/candidates.jsonl`. They are leads to check, not facts.

## Run the tests

```bash
python3 scripts/validate_data.py
python3 scripts/build_readme.py --check
python3 scripts/build_pages.py --check
python3 -m unittest tests.test_data tests.test_discover
node --test tests/core.test.js

pip install playwright && playwright install chromium
python3 -m unittest tests.test_site

python3 scripts/check_links.py   # needs internet
```

## Layout

| Path | Contents |
|---|---|
| `docs/` | The website, published with GitHub Pages |
| `docs/data/` | Companies and province outlines |
| `scripts/` | Data, discovery and README tools |
| `tests/` | Python, JavaScript and browser tests |

`scripts/seed_data.py` is a record of the first import and never changes published data.
