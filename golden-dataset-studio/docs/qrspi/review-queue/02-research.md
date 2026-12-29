# R: Research for the review inbox

Phase 2 of QRSPI for the **review inbox**: an engineer or an AI agent hands a person a set of Rules-tab rows; the
person works through them in order, answers with the row buttons, and the builder reads the answers back.

- Questions: [`01-questions.md`](01-questions.md). Owner's answers: [`answers-pass1.md`](answers-pass1.md) (name =
  review inbox; one item = one row of one rule; the AI reviewer's verdict is **shown**; stratified build and one
  shuffled order; minimal UI; telemetry read-only).
- Every claim cites code as `path:line` under `golden-dataset-studio/` (`src/golden_datasets/…`, `web/src/…`). Method
  claims cite their sources. Nothing was changed in the code, and nothing was run against the Studio's live storage;
  checks ran on the `tests/minicat.py` test catalog.
- Written 2026-12-18.

## The short version

1. **The Studio already does most of it.** A link with `?row=` opens any row of any rule, even far down the list
   (`routes_review.py:285-308`). Answers are ordinary annotations, and the Rules tab ignores query parameters it
   doesn't know, so `?inbox=<id>&item=<n>` can be added to today's links without touching the Rules tab
   (`useRulesTab.ts:132-150`).
2. **What is new is small:** an inbox file at the Studio root (like findings), a slim bar beside the AI-run bar,
   an items panel, a `review-inbox` CLI, and a function that reads answers from the annotation logs (no catalog
   loads).
3. **Four findings change the defaults in the questions**, and need the owner (part B at the end):
   - "Unsure" has no button today. The row's `question` verdict means **"a question for the institution"**
     (`rules/parts.tsx:146-152`), not "I'm not sure".
   - A fully shuffled order across 24 catalogs makes the Studio reload a catalog on almost every Next (5 to 12 s
     each for a big catalog), because it keeps only a few catalogs in memory (`review.py:88-111`).
   - Stratifying 40 items by property × catalog × verdict gives about 800 cells, almost all empty. Research
     recommends **property as the stratum**, with catalog and verdict spread evenly inside it and reported.
   - On a catalog that has a golden dataset, **every** row verdict, from anyone, rewrites that page in the latest
     golden dataset (`routes_review.py:1135-1146`). The rule "agents never answer on human-reviewed catalogs" has
     no guard today, and the Studio has no per-person login to build one on (one shared password, `server/auth.py`).
4. **Telemetry** (read-only): reviewers today mostly stay on one rule in one catalog, a few seconds per answered row,
   and up to two thirds of the loads that open on the Rules tab carry a `?row=` link. Row-to-row movement is invisible to today's
   spans; a hand-off note for the telemetry workstream says what to add (R9).

---

## Part A: answers to R1-R11

### R1. Addressing rows

**R1.1 How stable is a row's address?** An `occurrence_key` is `page_stem@css_path` (`engine.py:161`): the page stem
is a slug plus a hash of the URL (`xtra-cli/src/common/keys.py:61`), and the CSS path is the block's position in the
page (`nth-of-type`, `engine.py:564-582`).

| What happens | A stored item |
|---|---|
| New rule run or ruleset publish, same record locator | Still points at the same row (`extract.py:398-405` asserts the keys don't change) |
| A property rule changes | Same row; only its value changes. Older answers carry forward (`review.py:530`) |
| Re-crawl, same HTML | Same row |
| Re-crawl where the HTML above the block changed, or the URL moved | Points at nothing (or, rarely, at a neighbouring block) |
| The record locator changes | Points at nothing by key. The Studio re-attaches old annotations by record id and page (`review.py:1076-1141`) |
| A page rule stops matching the page | Points at nothing |

So: an item should store **the record id (`record_external_identifier`) and the page stem** next to the key. Then a
moved row is found by its fallback, and a changed row is detected and shown ("the row isn't here" note that exists
today) instead of opening the wrong block.

**R1.2 Does `?row=` work everywhere?** The server looks the value up as the row key, then the occurrence key, then
the record id (case- and space-insensitive), then the page stem (`routes_review.py:679-690`). Checked on the test
catalog:

| Rule kind | One row per | What `?row=` needs |
|---|---|---|
| Property rule | course | the occurrence key, or the course code |
| Property rule with a list (several values) | course; the values are inside the row | same; a single value can't be selected by link |
| Record locator | block | the occurrence key |
| Page rule | page | **the page stem** (a page row has no occurrence key) |

Links must not carry `by`, `v` or Sample filters, or the row can be hidden by the filter and the tab says so. Every
class works the same way; the class is in the path.

**R1.3 A shorter id?** None exists: a row's `key` *is* the occurrence key (`review.py:1014-1057`). Links carry the
inbox id and item number; the long key stays in the inbox file.

### R2. Opening an item

**R2.1 Cost of opening an item on another catalog.** Opening a catalog's Rules tab cold loads its latest extraction
and the one before it (`review.py:115-178`): 5 to 12 s for a big catalog (`review.py:88-96`). Loads are serialised
by one lock, and old catalogs are evicted before a new one loads (`review.py:111, 133-140, 222-250`), which is the
fix for the November out-of-memory incident. Opening items one at a time is no worse than a person clicking
between catalogs, so **no new guard is needed**. Order matters, though: the loader keeps the two most recent
catalogs and up to six small ones, so a shuffled order across 24 catalogs pays a reload on most clicks (part B,
decision 2). If the research catalogs are small (under 12,000 rows each), up to six stay loaded at once, which softens this; their sizes are measured in the
plan phase.

The items panel and the read-back must **not** load catalogs: they show what the inbox file holds plus answers from
the annotation logs (R3.2).

**R2.2 Can the Rules tab take the "current item" without changes?** Yes. The route keeps every query parameter
(`router.ts:25-36`) and the Rules tab reads only its own (`useRulesTab.ts:132-150`). The bar sits in the header next
to today's AI-run bar (`App.tsx:69-74`, model: `agent/RunBar.tsx`), and the items panel is an overlay like the AI
runs panel (`App.tsx:102-114`). Two small hooks:

- After a ✓ or ✕, the Rules tab moves to the **next row of the rule** (`useRulesTab.ts:339-343`). In an inbox that
  should be the **next item**: a 3-line change where `advance` is made.
- Clicking another rule in the sidebar drops `inbox` and `item` from the address (`RulesTab.tsx:45`), so the bar
  disappears. That's acceptable (the reviewer left the inbox); the browser's Back returns.

**R2.3 Keys.** Taken: Tab / Shift+Tab, 1 2 3, A W C, H, Enter, Esc (`rules/logic.ts:563-571`). Free: `]` and `[`,
N and P, Left and Right. Recommended: **`]` next item, `[` previous item**, through the same guard as the other keys
(not inside text fields, not with modifiers), shown in the footer hints only while an inbox is open.

### R3. Answers

**R3.1 What counts as answered.** Annotation types are verdict, comment, approve, reopen, reset; verdicts are
`correct`, `wrong`, `missing`, `question` (`log.py:23-27`). The comment box's checkbox turns a comment into a
`question` verdict: **"Question for the institution: only the college can answer this"** (`rules/parts.tsx:146-152`,
shown as "Waiting for the institution's answer", `rules/logic.ts:160-166`). So:

| The reviewer does | Item state |
|---|---|
| ✓ | Answered: rule correct |
| ✕ with the right text | Answered: rule wrong, with the value |
| bare ✕ | Answered: rule wrong, no value |
| comment with the institution box | Answered: for the institution |
| plain comment only | **Commented, not answered** (shown as such, not as done) |
| nothing, or an answer taken back | To answer |

Only events from people count: AI events (`author_role: "ai"`) are left out, as the AI-run code already does
(`agent_runs.py:1107`). A taken-back answer (✓ pressed twice) is a superseding event, so the state comes from the
live events, not "any verdict ever" (`review.py:558`).

**R3.2 Reading answers back.** The annotation log is per catalog and class, read incrementally (only new bytes;
`log.py:41-91`), and needs no catalog load: the home page already reads 24+ logs this way, 8 at a time
(`review.py:291-318`). There's no function today that gives "answers on these rows after time T, by role"; the
closest is `agent_runs._annotation_lines` (one rule, after a time, not AI). The new reader reuses `cleared_by_resets`
(`review.py:1203`) and `profiles.role_of` (`profiles.py:36-38`), and uses the record id and page stem as fallback
when a key changed.

**R3.3 Lists.** An item points at the **row** (the course's list). Its values are answered one by one as item
events (`target.item`, matched by value text, `review.py:546-570`). Proposed: a list item is answered when every
value has a verdict, or any value has a ✕ or comment. None of the first inbox's 9 properties is a list.

**R3.4 "The judge is right" as an answer.** A ✕ stores `expected = {text, css_path, char_start, char_end, quote,
segments}` (`rules/logic.ts:310-323`); the server doesn't require the location (`log.py:144-150`). The reviewer's
way to say "the judge is right" today is: ✕, highlight the judge's text on the page, Enter. That's three steps for
the most common answer in the first inbox (the AI reviewer said "judge right" on most items). A one-click
"Use the judge's value" in the reason box would write the same ✕ with the judge's text; the page shows the text but
can draw no outline unless the builder also stored where it is on the page. This is a UI addition, so it is part B,
decision 4.

### R4. Storage

There's precedent for Studio files that cross catalogs: findings live at `properties/<class>/<property>/`
(`findings.py:1-13, 219-233`) and profiles at `profiles.json` (`profiles.py:11`), both outside the manifest, read
fresh on every request.

Proposed: `review-inboxes/<id>/inbox.json` (written once, refused if the id exists) and
`review-inboxes/<id>/events.jsonl` (append-only: closed, reopened), with a path helper in `layout.py` and a line in
the README's storage section. No manifest entry, so a CLI write needs nothing from the server and any server sees it
on the next read. Answers are annotations, which other processes already see within 2 s (`log.py:21`). Size: about
1 KB per item with the long keys, so 40 items are about 40 KB.

### R5. Sampling and order

Source report: method sources are cited inline; numbers in the Wilson table are arithmetic from the formula.

**R5.1 Reuse.** `strata.py` orders rows of **one rule** into a spread sample for the Rules tab (`review.py:712-722`).
`facets.py` is more general: seeded shuffle (`sample_order`, `facets.py:153`; each row is ranked by `sha1(seed:key)`,
`facets.py:236, 266`, so the order is stable when rows are added) and Autostratify, which already runs over several
rules in Compare (`facets.py:70-74`, `routes_compare.py:107`). But Autostratify deals out rows "3 per combination",
it is not a sample: it has no size, no population counts and no sampling probabilities (`facets.py:214-233`).
**Recommendation:** a small separate `draw_sample()` (about 30 lines) that reuses `facets.shuffle` and the seeded
ranking, and records what's needed to reweight.

**R5.2 Allocation.** Terms: a **stratum** is a group the sample is split by (here, a property); **proportional**
allocation gives each stratum its share of the population; a **floor** guarantees a minimum per stratum. Standard
survey software supports proportional allocation with a minimum per stratum
([SAS SURVEYSELECT](https://support.sas.com/documentation/cdl/en/statug/66103/HTML/default/statug_surveyselect_details21.htm));
proportional usually performs close to the optimal (Neyman) allocation when strata vary alike
([US Census Bureau working paper](https://www.census.gov/content/dam/Census/library/working-papers/2009/adrm/rrs2009-08.pdf)).
No source sets a standard floor; 3 is our own choice (the first sample used it).

- 9 properties × about 30 catalogs × 3 verdicts is about 800 cells for 40 items, so most would be empty. Use
  **property as the stratum** (proportional, floor 3, a stratum of 3 or fewer taken whole), and inside each property
  draw with a **round-robin over catalogs** (as `strata.subject_queue` does, `strata.py:138-143`) so catalogs and
  verdicts spread out. Report catalog and verdict as breakdowns, not design strata.
- **Weighting back:** each sampled item stands for `N_h / n_h` rows of its stratum (population count over sample
  count); the population share is the weighted average of the strata
  ([Horvitz-Thompson](https://en.wikipedia.org/wiki/Horvitz%E2%80%93Thompson_estimator)).
- **Report** per stratum: population, checked, counts by answer, share with a 95% **Wilson interval** (a range for a
  proportion that stays honest at small counts, unlike the plain ± formula;
  [Brown, Cai, DasGupta 2001](https://projecteuclid.org/download/pdf_1/euclid.ss/1009213286)). At these sizes the
  ranges are wide: 0 of 3 is 0% to 56%; 36 of 40 is 77% to 96%. A stratum of 3 can say "we looked at 3 and saw k",
  not a rate; the report says so in words.
- **Fields to record:** seed, sampler version, drawn at; how the population was defined (rules, catalogs, runs, the
  disagreement filter) and a hash of its row keys; strata, allocation, floor; per stratum N_h, n_h; per item its
  stratum, catalog, AI verdict, weight, position; and what was shown to the reviewer.

**R5.3 Order and anchoring.** People who correct a machine's output tend to anchor on it. The best-controlled recent
study (2,784 people correcting AI pre-filled tables) found people accept more wrong AI suggestions when rejecting
takes effort, and caught only 31% of errors that needed knowing the rules, against 82% of spelling-type errors
([Beck et al. 2025](https://arxiv.org/html/2509.08514v1)). That's our case: "is the rule or the judge right" is a
rules question. Order matters too: judges' thresholds shift with what they just saw ("threshold priming",
[Scholer et al., SIGIR 2013](https://research-repository.rmit.edu.au/articles/conference_contribution/The_effect_of_threshold_priming_and_need_for_cognition_on_relevance_calibration_and_assessment/27384216)).
Fatigue at 40 items is likely small ([Beck et al.](https://arxiv.org/html/2509.08514v1): time per item didn't
predict accuracy).

With the AI verdict shown (the owner's choice), the cheap guards left:

1. One saved shuffled order per inbox, the same for everyone.
2. No long runs: if the shuffle puts more than 3 of the same verdict or catalog in a row, re-draw.
3. Disagreeing costs no more than agreeing: one click either way (ties to R3.4).
4. The AI verdict as a plain label, not a pre-selected answer.
5. Record in the inbox what was shown, so later analysis can account for it.
6. Optional: a small blind slice (5 to 8 of 40, chosen at random and recorded) to measure anchoring on our own task.
   Offered, not assumed, since the owner chose "not blind".

**Unsure items first?** Now that verdicts are shown, the reason for hiding them among the others is gone. Unsure
items have no AI answer to anchor on and are the ones that most need a person. Recommendation: **unsure items first,
as a short block**, then the rest shuffled.

### R6. Visibility

**R6.1 Research catalogs.** The `engineer_only` flag and the `studio_research` cookie only hide research catalogs
from **lists** (catalog picker, home table, AI-run queue, warm-up; `server/state.py:133-162`, `manifest.py:139-149`).
No per-catalog route checks it: a link to a research catalog's Rules tab works without the cookie. So an inbox opens
its items as they are, never through the "catalogs in this view" list, and shows a one-line "research catalog" note
from the manifest. `Studio.research_view_for(catalog)` (`server/state.py:154-162`) is the precedent.

**R6.2 Human-reviewed catalogs.** There is no flag. The signals are: a golden dataset exists for the catalog and
class (`manifest.py:15-18`), SME verdicts on rows (`review.py:291-334`), and not being a research catalog. Two facts
matter for "agents may list but never answer here":

- Any verdict on a row of a catalog with a golden dataset rewrites that page in the latest golden dataset,
  whatever the role (`routes_review.py:1135-1146`, `golden.py:165-180`).
- `author_role` is whatever the request says (`routes_review.py:1069`); the server has one shared password and no
  per-person identity (`server/auth.py:25-30, 88-96`). Agents don't use the API at all: they run the CLI against the
  Studio's storage.

So the guard can only be: the `review-inbox` CLI has **no answer command**, the inbox records `answerable_by`
(default SME) and marks items on catalogs with a golden dataset, and "answered" counts a person by their
**profile** role (`profiles.role_of`), never by the role the event claims. A server-side refusal of AI-role verdicts
on golden catalogs would be a change to the generic annotation route, outside this feature; noted for the owner.

### R7. Overlap

- **Findings** (`findings.py`) are per class and property, link **groups** of units counted live from scores, and
  are open or fixed. An inbox is a fixed list of rows across properties and classes, and is done when answered.
  **Keep them separate**; an inbox can name a finding as its source, and a "make an inbox from this group" button
  later reads the score's values (`scores.py:1286-1304`), not the group's first few examples.
- **Other lists that could make an inbox with one button later:**

  | Source | Has per row | Missing |
  |---|---|---|
  | AI run report (`routes_agent.py:345-377`) | rule, course, page stem, occurrence key, value | catalog and class (from the run), the run's ask as the label |
  | Compare (`routes_compare.py:116-157`) | rule, row key, record id, page, before and after values | `occurrence_key` (in the row, not passed through `scorecard._brief`, `scorecard.py:278-285`); rows that vanished or are new have no pair |
  | Evals (`scores.py:1286-1304`) | rule, occurrence key, value index, golden and extracted values, outcome | values without lineage (xtra found a value with no Studio row) can't be items |

  So the item format needs: catalog, class, rule, row (key), optional value index, record id, page stem, up to three
  labelled values, an optional per-item verdict and reason, strata, and the rule version seen; and per inbox a
  `source` (run, compare, evals, manual).
- **Review order** (`review.py:688-705`) puts rows with a comment first for everyone. If the AI reviewer's verdicts
  were written as annotations, all 40 rows would jump to the top of their rules for every reviewer. **Keep the AI
  verdict and reason in the inbox file**, not in the annotation log.

### R8. CLI and API

Commands follow the noun-verb style (`cli.py:185-204`, like `findings list|seed`), in a new `review_inbox.py`:

```
golden-datasets review-inbox add      --from items.csv --question "…" [--title …] [--answerable-by sme|engineer]
                                       [--order shuffle|given] [--seed N] [--source …] [--by NAME] [--dry-run]
golden-datasets review-inbox show     ID          # progress and items
golden-datasets review-inbox results  ID [--format json|csv]
golden-datasets review-inbox close    ID [--note …]
golden-datasets review-inbox list     [--open]
```

- `add` checks each row against the catalog's latest extraction, one catalog at a time, and refuses the whole file
  on any unknown catalog, class, rule or row, listing every problem at once (the style of `loop.py:549`).
  `--allow-unknown` keeps them, marked. Duplicates are refused. It prints the inbox id and the link.
- The API mirrors it (`POST/GET /api/review-inboxes`, `…/{id}`, `…/{id}/items`, `…/{id}/results`, `…/{id}/close`,
  a new `server/routes_inbox.py` registered in `server/app.py:22-34`). Answers keep using the existing
  `POST /catalogs/{catalog}/annotations`. One shared function creates inboxes for both.
- **There is no API key for the Studio.** Agents run the CLI against storage (`storage.py:14-17`); a script calling
  the API would have to sign in with the shared password. So for agents, **the CLI is the interface**; the API is
  for the web app and scripts. Adding keys is a separate decision.

### R9. Telemetry (read-only)

Full note, with method and limits: [`telemetry-baseline.md`](telemetry-baseline.md). Read-only queries of the
Studio's telemetry, 2026-11-24 to 2026-12-18 (166 browser sessions), aggregates only.

**R9.1 How reviewers move through the Rules tab today:**

| Measure | Value | Caveat |
|---|---|---|
| Sessions with a Rules-tab view / with at least one answer | 138 / 42 of 166 | |
| Time between two answers in one session | median 6.6 s, 90th percentile 45.6 s; 38% under 5 s | an upper bound per row (includes pauses and rows looked at but not answered) |
| Browser loads that start on the Rules tab | 53%; 69% of those carry `?row=` | a pasted link, a bookmark and a refresh look the same |
| Sessions that switch rule / switch catalog | 45% / 27% | consecutive answers change rule or catalog only 4% of the time |

What this says for the inbox: people mostly **work down one rule in one catalog**, quickly (a few seconds per row
when they're answering), and **deep links with `?row=` are already the common way in**. An inbox changes both: it
moves between rules and catalogs on almost every item. That is the case today's telemetry can't see.

**R9.2 What can't be answered today**, and the hand-off for the telemetry workstream (in the note, section 3):
selecting a row writes `?row=` without a new page view and emits nothing, so skips, returns, time on rows that
aren't answered, opening the page view, and position in a list are invisible. Some Rules-tab page views also restart
on later reads, so "views per session" is inflated. The note suggests a `row_select` span, `ce.inbox.id` and
`ce.inbox.item` on browser spans, the row key on the answer span, a page-pane event, and page views only on route
change. **This work changes no telemetry code**; the note is for the separate telemetry workstream to decide.

### R10. The use cases

| Use | Rows come from | Question | Answer on the row | What doesn't fit one row |
|---|---|---|---|---|
| Judge vs rule disagreements | an agent's sample (the first inbox) | Which is right? | rule right ✓; judge right ✕ with the judge's text; both wrong ✕ with the right text | "both acceptable" (✓ plus a comment) |
| Spot check of a property or catalog | the Sample drawer's rows, or `strata` | Is this value right? | ✓ / ✕ | none |
| Rows an AI run was unsure about | AI comments on rows (`agent_runs.py:451-463`), the run report's rows | the run's ask | ✓ / ✕ on the same row | a run's decision about a rule's approach, or about a group of courses: a comment on the rule or a finding |
| Regressions after a publish | Compare (`routes_compare.py:123-157`) | Before and After differ: is After right? | ✓; ✕ with the old value | rows that vanished or are new |
| Evals mismatches | a score's values (`scores.py:1286-1304`) | Golden and extracted differ: which is right? | golden right ✓; extract right ✕ with its text | values with no Studio row; xtra's own fixes |
| An SME convention across catalogs | the same rule's rows in many catalogs | Does this sentence belong? | ✓; ✕ with the sentence in or out | the convention itself is a rule, not a row: the results feed a rule change or a finding |

Every use maps onto today's row answers except two kinds: questions about **a whole rule or convention**, which
belong in a comment on the rule or a finding, and **rows that no longer exist**. Neither breaks the item = row
decision.

### R11. Privacy in this public repo

- Tests use the `tests/minicat.py` catalog, built from a public catalog's pages already in the repo. Its helper
  `mark()` defaults the author to a real person's name (`tests/minicat.py:116`); new inbox tests pass neutral authors
  ("SME A", "Engineer B").
- The first inbox's items file is built from the private sample on a laptop and loaded straight into the Studio's
  storage with the CLI; it is never written under this repo. `.gitignore` gets no entry for it because it is never
  in the working tree.
- Screenshots in later phases come from a local Studio on the test catalog, with neutral names and no comments.
- The example items file in this folder ([`examples/inbox-items.csv`](examples/inbox-items.csv)) uses the test
  catalog and invented judge values.

---

## Part B: decisions for the owner

The mockup, updated for the pass 1 answers (a static HTML page with invented data,
[`mockups/review-list.html`](mockups/review-list.html), not the real Studio). The reason box shows the AI reviewer's
verdict and the one-click "Use this value" button (decision 4). An item the reviewer only commented on shows as
"Commented", not answered (decision 1).

![Mockup: the inbox bar above the Rules tab, with the reason box showing the AI reviewer's verdict](images/proposal-list-bar.png)

![Mockup: the items panel, with an AI reviewer column and a Commented state](images/proposal-list-panel.png)

Each has a recommendation; research continues on it unless told otherwise.

1. **How does a reviewer say "I'm not sure"?** The row's question box means "a question for the institution", so it
   is the wrong word for this.
   - (a) A plain comment. The item shows as "Commented, not answered" and stays in the inbox's to-do count.
   - (b) A new verdict, `unsure`, on every row (a change to the annotation format and the row's buttons).
   - **Recommended: (a).** No change to the rows, and an unsure item rightly stays open.
2. **Order versus speed.** A full shuffle across 24 catalogs means a catalog reload (5 to 12 s on a big catalog) on
   most Next clicks.
   - (a) Full shuffle, accept the waits.
   - (b) Shuffle catalogs as blocks: a random catalog order, and the items inside each catalog in random order.
     Reloads drop from about one per item to one per catalog. Strata still interleave inside a catalog, but a
     catalog's items come together.
   - (c) Full shuffle, and the bar loads the next item's catalog in the background while the reviewer reads.
   - **Recommended: (a) for the first inbox** (if the research catalogs are small the waits are short; the plan measures the real
     wait in the plan), with (c) as the fix if the wait shows.
3. **Strata.** Property as the design stratum (proportional, floor 3), with catalog and verdict spread inside it and
   reported as breakdowns, instead of all three as design strata. **Recommended: yes.**
4. **A one-click "Use the judge's value".** In the reason box, one button per labelled value ("Use this value")
   writes the ✕ with that text, so agreeing with the judge costs one click, the same as agreeing with the rule (✓).
   It is the one new control on the row. Without it, the reviewer highlights the text on the page (three steps).
   **Recommended: add it**: anchoring research says unequal effort pushes people toward the cheaper answer.
5. **Unsure items first** (R5.3). **Recommended: yes**, as a short block before the shuffled rest.
6. **Blind slice.** Hide the AI verdict on 5 to 8 random items, to measure how much the shown verdict sways answers.
   **Recommended: no for the first inbox**; keep the field so a later inbox can.
7. **Golden catalogs.** Answers by anyone on a catalog with a golden dataset rewrite golden files. The inbox only
   counts SME answers and has no answer command for agents, but nothing on the server stops an AI-role verdict.
   **Recommended:** accept for now (the first inbox is on research catalogs, which have no golden dataset), and open
   a separate issue for a server-side guard.

## What the next phase (S) will hold

The inbox file format with one invented example, the bar and panel as real Studio components on the test catalog
(screenshots), the CLI's help text, and the read-back's output for an invented inbox.
