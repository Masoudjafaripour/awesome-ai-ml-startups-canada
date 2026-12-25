# Contributing companies and corrections

We include AI-focused companies, teams and startups with demonstrated Canadian operations, including Indigenous-led and Northern initiatives. An office address is not required if a credible source places the company in the Canadian city. **Companies are not required to be venture backed, reach a follower threshold, or be currently hiring.**

1. Confirm the company independently; prefer a first-party company page or government source.
2. Check its Canadian city and province. Do **not** assign office addresses or precise coordinates without explicit evidence. Use approximate city centroids for the map.
3. Summarize the product/technology in your own words (one sentence). Tag only evidenced AI fields.
4. Open every source yourself. For each one, set `supports` to only what the page actually states: `identity`, `location`, `ai_activity`. All three must be covered. Leave unknown links unset.
5. Check for renamed, acquired, or duplicate companies. The automated validation cannot discover corporate ownership changes.
6. Add via `python3 scripts/add_company.py data/your_company.json`, then run `python3 scripts/validate_data.py`.
7. Open a pull request or issue explaining any uncertain information. For corrections or removals, cite the current source and update the record.

**Data-usage boundaries:** Do not bulk-import proprietary directory records, ignore robots/terms of service, or copy third-party descriptions verbatim. Search results are *candidates*, not validated facts.
