# Owner's answers, pass 2 (on the decisions in `02-research.md` part B), 2026-12-18

| # | Decision | Answer | What the spec does |
|---|---|---|---|
| 1 | How a reviewer says "not sure" | A plain comment is fine | No new verdict. An item with only a comment shows as **Commented** and still counts as to answer |
| 2 | Full shuffle or by catalog | **Shuffle within a catalog**; a filter to one catalog is fine | Catalogs come as blocks in a random order, items inside each block in random order. The items panel can filter to one catalog |
| 3 | Property as the only design stratum | Yes | When an inbox is built from a sample, the sample is split by property (each property gets its share of the 40, at least 3); catalog and verdict are counted, not split by |
| 4 | One-click "Use this value" | Not clearly answered (the spoken answer was cut off) | **Kept in the spec, marked open**: one button per labelled value writes the ✕ with that text. Easy to drop |
| 5 | Unsure items first | No new ranking. Commented rows already show first | No unsure-first block. An AI-unsure item gets an ordinary AI comment on its row (the existing way AI notes reach a row), so the Rules tab's review order already lifts it |
| 6 | Blind slice | Not needed | Dropped; no field for it |
| 7 | Guard against AI verdicts on golden catalogs | There is no "golden catalog"; the inbox applies to every catalog. Tonight's work should not touch catalogs that have golden datasets | No server guard. The CLI names any item on a catalog that has a golden dataset when the inbox is made, so the builder can leave it out. Agents never answer items (there is no answer command) |
