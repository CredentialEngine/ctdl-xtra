# Q: Review lists ("records of interest", a review queue) in the Golden Dataset Studio

This is phase 1 of QRSPI (questions, research, structure, plan, implement) for a way to **hand a person a set of
rows to look at** in the Studio: an engineer or an AI agent builds the set, a reviewer works through it in the Rules
tab, and the answers come back to whoever asked.

- Original prompt: [`prompt.md`](prompt.md)
- Part 1 is for the owner: each question has a **Default**, and research works from the defaults until they are
  answered, so only the wrong ones need an answer. Part 2 is what research answers on its own.
- Pictures marked **Today** come from the Studio's code; pictures marked **Proposal** are mockups with invented
  example data (no real catalog values, names or comments). Mockup source: [`mockups/review-list.html`](mockups/review-list.html).
- Written 2026-12-18. Nothing here is built.

---

## Five facts the questions rest on

1. **A row is the unit people point at today.** The Rules tab shows one rule's rows; a row is one place the rule
   matched (its `occurrence_key`: the page, `@`, the block's CSS path). A link to one row:

   ```
   #/c/<catalog>/<class>/rules/<rule id>?row=<occurrence_key>
   ```

   The server finds that row even when it is far down the rule's order and opens the rule's rows with it selected
   (`focus_index`, `server/routes_review.py`). If the row no longer exists, the tab says so and shows its page.
   `?row=` also accepts a course code.

2. **Today a set of rows is a list of those links.** Someone who wants 40 rows looked at writes 40 links in a
   Markdown file or a chat message. Each link is about 600 characters (the CSS path, percent-encoded). The reviewer
   clicks one, answers, comes back, finds the next, and keeps their own tally of which ones are done. Nothing
   tells the person who asked that the answers are in; they have to go and look.

3. **Answers already have a home.** A row's buttons write annotations: a verdict (`correct`, `wrong` with the
   expected value, `missing`, `question`) or a comment, with who, when, their role (SME, engineer, AI) and the rule
   version seen (`web/src/api/types.ts`, `review.py`). A review list would not need a new kind of answer to be
   useful; it needs a way to say **which rows** and **why**, and to report which of them have been answered.

4. **The Rules tab already orders and samples rows.** Its Sample drawer has *Review order* (rows someone asked
   about first, then rows with signals), *Autostratify* (a few rows from each stratum), *Shuffle* and *Manual
   select* (filter by strata). Those work inside **one rule of one catalog**. A review list crosses rules and
   catalogs: the first real one covers 9 properties on 24 catalogs.

5. **The first real use.** An agent compared an AI judge's values with the rules' values on the research catalogs
   (Course class) and drew a random sample of 40 rows where they disagree, stratified by property. An AI reviewer
   then read each one: the judge looked right in most, the rules in a few, and **4 are unsure** and need a person.
   Each item has: catalog, property (rule), occurrence key, page, the judge's value, the rule's value, the AI
   reviewer's verdict and one-line reason, and the block's text. The data stays in the private knowledge repo; only
   its shape is used here.

---

## Part 1: questions for the owner

### 1. What do we call it?

The prompt says "records of interest" and "review queue". The Studio already uses **queue** for AI runs waiting to
start ("AI runs: 2 working, 1 waiting", the queue in the AI runs panel), so "review queue" would put two queues in
one app. "Records" in the Studio means the Records tab (one course with all its values), while these items are rows
of one rule.

- **(a) Review list.** Plain, says what it is; a list can be ordered or shuffled.
- **(b) Review queue.** The prompt's word; clashes with the AI runs queue.
- **(c) Records of interest.** Accurate for people, but these are rows, not records, and it's long for a button.
- **Default: (a) "review list"** in the UI, CLI and API. Research keeps "review queue" as a search term in the docs.

### 2. What is one item?

- **(a) One row of one rule** (catalog, class, rule, occurrence key): exactly what today's links point at. A
  disagreement, a spot check of a property, an AI "unsure" are all rows.
- **(b) One record** (all of a course's values in the Records tab). Better for "is this course right overall",
  heavier to review.
- **(c) One page** (for page rules and record locators: "is this a course page?").
- **Default: (a) rows**, with research checking how often the other two come up in the use cases (part 2, R10).
  Page-rule and locator rows are already rows of a rule, so (c) is mostly covered.

### 3. What does the reviewer see about why an item is there?

Each item can carry its reason: a question for the whole list ("The AI judge and the rule give different values.
Which one is right?") and, per item, labelled values to compare (Judge, Rule) and an optional note.

**Proposal**: a slim bar under the top bar for the list, and a box above the selected row that says why it's listed.
Everything else is today's Rules tab, unchanged.

![Proposal: the review list bar over the Rules tab, with the reason box above the selected row](images/proposal-list-bar.png)

- **Default:** a list-level question plus up to three labelled values per item, shown in one bordered box above the
  row (no fill, matching the Studio's style). No other new UI on the row.

### 4. Does the reviewer see the AI's own verdict before answering?

In the first use, an AI reviewer already said which side it thinks is right for 36 of 40 items. Showing that verdict
saves time but anchors the person: they tend to agree with what they see, and we lose an independent check of the
AI reviewer.

- **(a) Blind:** show the values and the question, not the AI verdict, until the person answers; then show it
  ("The AI reviewer said: judge right").
- **(b) Shown:** the AI verdict and reason sit in the box from the start.
- **(c) Per list:** whoever builds the list chooses.
- **Default: (c), with blind as the default for lists built from a sample.** A list made to measure agreement must
  be blind; a list of "please fix these" doesn't need to be.

### 5. How are items ordered, and how is a sample built? (owner's note)

A list built from a sample should be **stratified** so each property, catalog and AI verdict gets its share, and the
reviewer should not see items in an order that biases them: all the "judge right" items first, or one catalog's
items in a run, teaches the reviewer what to expect next.

- **Building:** the CLI takes the candidate rows plus `--stratify property,catalog,verdict` and a size, draws a
  stratified random sample with a fixed seed, and records the strata, the seed and the population counts in the list
  (so a result can be weighted back to the population and reproduced).
- **Ordering:** **(a)** shuffled once with the list's seed, the same order for everyone; **(b)** shuffled per
  reviewer (each person their own seed, which spreads fatigue effects when two people review the same list);
  **(c)** the builder's order (for "fix these in this order" lists).
- **Default: build-time stratification as above; order (a) for sampled lists, (c) when the builder gives an order.**
  The reviewer can't sort the list in a way that groups by verdict while it's blind (question 4). Research checks
  that the Studio's existing strata code (`strata.py`, Autostratify) can be reused instead of a second sampler.
- Sub-question: should **unsure items go first** (they're the ones a person must answer), or be shuffled in like the
  rest? **Default: shuffled in** for a blind list, so the reviewer can't tell which ones the AI found hard; first in a
  "please decide" list.

### 6. How does a person answer?

- **(a) Today's row buttons only** (correct, wrong with expected value, question, comment). An item counts as
  answered when it has a new annotation from a person after the list was made. Answers flow into the golden data
  the normal way.
- **(b) A list-specific answer**, like "judge right / rule right / both wrong / unsure", stored with the list.
  Closer to the question asked, but it doesn't change the row, so someone must turn it into a row answer later.
- **Default: (a).** In the disagreement case "the rule is correct" is ✓ on the row and "the judge is right" is ✕ with
  the judge's value as the expected value, so the list's question maps onto today's answers. Research checks every
  use case maps this way (R10) before we settle it.

### 7. Where does a list live in the UI?

The Studio's rule is that new UI needs a strong reason, stays light, and reuses existing parts.

- **(a) A link opens it.** Whoever made the list sends one short link (`#/review/<list id>`); it opens the first
  unanswered item in the Rules tab with the slim bar on top (picture above). "All 40 items" opens a side panel with
  the items as a table (below), the same kind of panel as the AI runs panel. No new tab, no new menu entry.
- **(b) Also a "Review lists" entry** on the home page, listing open lists with their progress.
- **(c) A new top-level tab.**
- **Default: (a) now, (b) only once there's more than a handful of lists.**

**Proposal**: the items panel. Answer states use today's words; filters are the panel's only controls.

![Proposal: the review list's items panel, with filters and each item's answer](images/proposal-list-panel.png)

### 8. Who makes lists, and how?

- **Default: the CLI and the API only** (`golden-datasets review-list add --from items.csv`, and a POST the agents can
  call), no "make a list" UI. Engineers and agents are the ones who make lists today; a reviewer who wants to share
  rows can still share links. The CSV needs only catalog, class, rule, occurrence key; the rest (labelled values,
  note, strata) is optional columns.

### 9. Who answers, and does it matter who?

- **(a) Anyone signed in;** the panel shows who answered each item.
- **(b) The list names a role** (SME or engineer) and only that role's answers count toward "answered".
- **(c) The list names people.**
- **Default: (b), with SME as the default role**, because golden data counts SME answers, and a list built to settle
  conventions (should a course-family sentence be part of the description?) needs the person whose answer is truth.
  (b) also lets the same list be reviewed by an engineer and an SME and compared.

### 10. How does the person who asked get the answers back?

- **Default:** `golden-datasets review-list results <list id>` prints each item with its answers (who, role, verdict,
  expected value, comment, time) as JSON or CSV, plus counts per stratum. The agent or engineer polls it, or is told
  by the list's link in Slack that it's done (a "done" notice is not in scope). Answers made outside the list on the
  same rows also count (a row is a row).

### 11. What if the rule changes after the list is made?

The 40 disagreements were found against one version of the rules; a later publish may change the rule's value on a
row, or the row may disappear.

- **Default:** each item keeps the rule version and value it was listed with. When the current value differs, the
  box says "The rule's value changed since this was listed: was `101`, now `HIST 101`", and the item stays in the
  list. A missing row says so (today's "row isn't here" message) and the item can be skipped. Nothing is dropped
  silently.

### 12. Research catalogs and human-reviewed catalogs

- The first list is on **research catalogs**, which the Studio hides unless the viewer turns on "Research catalogs".
  **Default:** opening a list that has research items shows them, with a one-line note that they're research
  catalogs; it does not switch the toggle on for the rest of the app.
- A list may point at rows on the original **human-reviewed catalogs**. A person answering there writes ordinary
  annotations, which is fine. **Default:** a list never changes rules or publishes anything; agents may *list* rows
  on human-reviewed catalogs but never answer them.

### 13. Telemetry: what do we want to learn, and is it in scope?

The Studio sends OpenTelemetry spans today: one `page_view` per route, and API calls, each with the page, catalog
and rule (`web/src/telemetry/`). Selecting a row in the Rules tab changes `?row=` without a new route, so **today's
telemetry can't see row-to-row movement**: how long a reviewer spends on a row, whether they open the HTML view,
whether they come back to a row.

Questions we'd like the telemetry to answer, once lists exist: time per item; items skipped and returned to; how
often reviewers open the page view or the panel; whether order (question 5) changes answers or speed.

- **Default:** this work changes no telemetry code. Research reads the existing telemetry read-only to measure how
  reviewers move through the Rules tab today (a baseline), and writes the questions above as a hand-off to the
  separate telemetry workstream, which decides whether to add row-level spans and a list id attribute.

### 14. The first list

- **Default:** load all 40 disagreements as one list, blind (question 4), shuffled once (question 5), SME role
  (question 9), so the result both settles the 4 unsure items and measures how often a person agrees with the AI
  reviewer on the other 36. The items file is built from the private sample on a laptop and loaded straight into the
  Studio; it never enters this repo.
- Alternative: a 4-item list of only the unsure ones (fast, but measures nothing about the AI reviewer).

---

## Part 2: what research answers on its own

### R1. Addressing rows

- **R1.1** How stable is an `occurrence_key` across a re-crawl, a new rule run, and a record locator change? Which
  of these makes a listed item point at nothing, or at a different block?
- **R1.2** Does `?row=` with `focus` work for every rule kind (page rules, record locators, property rules, list
  properties with one row per value), and every class?
- **R1.3** Is there a shorter stable id for a row (the row `key` in `routes_review.py`) that a list can store
  instead of the 600-character link?

### R2. Opening an item

- **R2.1** What it costs to open an item on a catalog not yet loaded (the first list spans 24 catalogs). Lessons
  from the November memory incident: concurrent snapshot loads must not pile up when a reviewer clicks Next quickly.
- **R2.2** Can the Rules tab's existing selection, page pane and buttons take a "current list item" without
  changing their own code paths (a wrapper), or do they need a hook?
- **R2.3** Keyboard: today `Tab` moves to the next row. What key goes to the next list item, and does it clash?

### R3. Answers and "answered"

- **R3.1** Map each existing annotation type to "answered" for a list item, including `question` (a person said
  they're unsure: answered or not?).
- **R3.2** Reading answers back per row, after a time, by role, from `annotations.jsonl`: is there a function for it
  already (`review.py` row states, Evals lineage), or a new one?
- **R3.3** List properties (one row per value): does an item point at the row or at a value?

### R4. Storage

- **R4.1** Where lists live in the Studio root (`<catalog>/<class>/…` is per catalog; a list crosses catalogs, so
  probably a root-level `review-lists/<id>.json`), and the format: the list's question, builder, created time,
  strata, seed, population counts, items.
- **R4.2** Write path: the Studio's shared-manifest and cache rules for a file written by the server and by the CLI.

### R5. Sampling and order (owner's note)

- **R5.1** What `strata.py` and Autostratify already do (strata, buckets, seeds), and whether a list builder can
  reuse them over rows from many rules and catalogs.
- **R5.2** Proportional versus equal allocation per stratum, with the minimum per stratum the first sample used (at
  least 3 per property); how results get weighted back to the population (report per-stratum counts and intervals).
- **R5.3** Order effects: a short note on what's known about anchoring and order bias in annotation, and what a
  shuffled order guards against, so question 5's default rests on more than intuition.

### R6. Visibility

- **R6.1** The research-catalog flag (`manifest.engineer_only`, the `studio_research` cookie): how a list can show
  research items without changing what the rest of the app reads.
- **R6.2** How the human-reviewed catalogs are marked, so an agent-built list can be refused AI answers there.

### R7. Overlap with what exists

- **R7.1** **Findings** (`findings.py`, the property review drawer) link groups of units across catalogs and have a
  thread. Is a review list a kind of finding, a link from one, or separate?
- **R7.2** **AI run reports** already link rows ("Open in Rules"); **Compare** shows rows that changed between two
  ruleset versions; **Evals** lists mismatches. Could each of these make a list with one button later (out of scope
  now, but the format should allow it)?
- **R7.3** The Rules tab's *Review order* already puts discussed and `question` rows first. Does a list change that
  order for rows on it?

### R8. CLI and API shape

- **R8.1** Command names next to today's (`rule`, `ruleset`, `golden`, `score`, …): `review-list add | show |
  results | close`.
- **R8.2** The input CSV's columns and validation (unknown catalog, rule or row: refuse or keep with a warning).
- **R8.3** API routes and their permissions, following `server/auth.py`.

### R9. Telemetry, read-only

- **R9.1** From the existing spans: how many Rules-tab page views per session, time between API calls for row
  answers (a proxy for time per row), how often reviewers arrive from a pasted deep link (`ce.entry_page`).
- **R9.2** What can't be answered today, written as a short hand-off for the telemetry workstream (question 13).

### R10. The use cases

For each, the source of the rows, the question asked, how an answer maps onto today's row answers, and the size:

- judge-vs-rule disagreements (the first list);
- spot-check samples of a property or a catalog;
- rows an AI run marked unsure;
- regressions after a ruleset publish (rows whose value changed, from Compare);
- Evals mismatches;
- an SME convention question ("does this sentence belong in the description?") across catalogs.

### R11. Privacy in this public repo

- **R11.1** Tests and fixtures use invented rows (the `minicat` test catalog), never rows from the knowledge repo.
- **R11.2** Screenshots in the later phases come from a local Studio on invented data, with no names or comments.

---

## What research will produce

- `02-research.md` with the answers above, each with code references.
- The two proposal pictures redone as real Studio components on invented data (the way earlier specs rendered
  screens from the real components with mocked responses).
- A sample items CSV with invented rows, showing the format.
- The telemetry hand-off note (R9.2), for the separate workstream.
