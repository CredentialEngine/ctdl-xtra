# The rule cascade: how it works, where it isn't pub/sub, and what it hides

Research for adding the CTDL class **Credential** to the Golden Dataset Studio (2026-12-07). Read-only: no code was
changed. Paths are relative to `golden-dataset-studio/`; `file:line` points at the code as of commit `2d7351c`.

## Why this matters

A Studio rule run is a cascade: crawled pages → **page rules** → **record locators** → **property rules**. The design
intent for Credential is *pub/sub*: several downstream rules subscribe to one upstream output. Examples:

- a LearningProgram page rule and a Credential page rule both read every crawled page;
- WVU's "Accountancy, M.Acc." page gets a LearningProgram record **and** a Credential record;
- a department page with "Mathematics, B.A." and "Mathematics, B.S." gets two Credential records, each with its own
  subtype and its own place on the page.

The UI shows only what passed each filter. What no rule claimed, or what a rule was unsure about, can't be seen. On
2026-12-04 Jared (SME) reported that the LearningProgram page rules miss UALR's general-education pages, e.g.
<https://catalog.ualr.edu/content.php?catoid=43&navoid=5042>. He found this by luck, not through the Studio. Credential
also needs *positive absence claims*: the Studio should say outright "no Badge credentials found in this catalog", so a
reviewer notices if badges were missed without anyone seeing it.

## Summary

- **Pub/sub holds at the first step only.** Every page rule of every class reads every crawled page, independently.
  Nothing is exclusive and no rule wins over another. After that the cascade is a fixed tree *inside one class's
  ruleset*:
  - A page rule can't read another page rule's output.
  - A rule in one class can't read a rule in another class.
  - Each property rule reads exactly one record locator.
  - A class is the folder a rule lives in. It is not a label on the page.
- **"Label" doesn't exist in the engine.** Page rules carry a `label` field, left over from review-ui-v2, which nothing
  reads. Output rows say "page rule X matched page P" and nothing else. A Credential subtype (Badge, Bachelor's Degree)
  can only be a property value (Credential Type), or one page rule plus one locator per subtype.
- **Several records per page work.** A locator with `repeat` gives one record per repeated block. Several locators
  can read the same page. Some code still assumes **one main record locator per class**, and a golden page's records
  are scored **by position**.
- **Pages no rule claimed are stored but thrown away when read.** The Studio stores a row for every (page, page rule)
  pair, with `matched=false` and a reason such as `url_mismatch`. The in-memory snapshot keeps only matched rows. The
  only way to see unclaimed pages is a "course codes on the page" heuristic. It shows inside the "Add a page this rule
  missed" panel, as an alphabetical list.
- **UALR navoid=5042 is in the crawl.** The LearningProgram page rule rejects it (`url_mismatch`), and the heuristic
  *does* flag it, with 24 codes. It is one of 228 flagged pages, and 141 of those are course pages. On purpose, the
  page rule also leaves out the program-page copy of the same content (`poid=11030`, "General Core Requirements"),
  and only the rule's prose says so.
- **Uncertainty exists only for property values.** A property rule ends in one of four ways: `found`, `absent` (the
  rule claims "not on the page"), or `empty` / `no_match` ("nothing found, no claim"). Page rules and locators answer
  yes or no. Extract-time *signals* are hints about uncertainty, but they only order rows. They are never shown.
  There is no class-level or subtype-level absence claim anywhere.

## 1. How the cascade works in code

### Storage: one ruleset and one rule run per (catalog, class)

| Thing | Path | Code |
|---|---|---|
| Crawl page index, shared by every class | `<catalog>/<crawl>/pages.parquet` | `layout.py:61` |
| Rules, per class | `<catalog>/<class>/rules/<rule_id>/vNNNN.json` | `layout.py:30` |
| Ruleset, per class | `<catalog>/<class>/rulesets/vNNNN.json` | `layout.py:38` |
| Rule run, per class | `<catalog>/<crawl>/<class>/rule-runs/rs-NNNN/{page_labels,occurrences,matches,signals}.parquet` | `layout.py:77-84,118` |

A class is an entry in `classes.py:42-46` (`course`, `learningprogram`). A rule's class is the folder it's in.
`classes.of_rule` (`classes.py:60-64`) only guesses the class from the rule id, for display.

### The three rule kinds (`model.py:24`) and what each one reads

| Kind | Reads | Gives | Code |
|---|---|---|---|
| **page** | Every crawled page: URL (`url_regex`) and the content root (`requires_selector`, `forbids_selector`) | One `page_labels` row **per page per page rule**: `matched` (yes/no) and `reason` ∈ `matched`, `url_mismatch`, `missing_required_element`, `forbidden_element_present` | `engine.py:78-87`, `engine.py:475-483`, schema `model.py:94-97` |
| **locator** | A list `page_rules`. It runs on a page if **any** of them matched (OR). | One `occurrences` row per element found: the whole content root, or each `repeat` element under `scope` that passes `repeat_filter` | `engine.py:89-103`, `engine.py:486-500`, schema `model.py:98-102` |
| **property** | Exactly **one** `locator`, plus optionally one parent property rule (`input.from = rule`). The parent must be on the same locator. A rule can also read the whole page (`input.from = page`) or the URL. | One `matches` row per value (`value_index`), or one row with no value: `empty`, `no_match` or `absent` | `engine.py:171-191`, `model.py:195-202`, `rulesets.py:176-188`, schema `model.py:103-109` |

Dependencies (`model.py:195-202`):

- a page rule depends on nothing;
- a locator depends on its `page_rules`;
- a property rule depends on its `locator` and its optional parent.

`rulesets.validate_ruleset` (`rulesets.py:140-156`) rejects any dependency outside the same ruleset.

### Key details

- **Content root.** Everything below page rules reads the ruleset's `settings.content_root` element (`engine.py:74-76`).
  A page without one gets no records. The run counts these pages (`extract.py:309`, `pages_without_content_root`), and
  nothing shows the count.
- **The `label` field is inert.** UALR's `learningprogram-page` has `"label": "LearningProgram"`. Course's old
  `program-page-with-courses` has `"label": "Course"`. The Studio engine never reads it (`engine.py:475-483`). Only
  the vendored v2 engine, kept for an equivalence test, uses it (`v2engine.py:176-181`).
- **Record identity.** A record is an *occurrence* (`<page_stem>@<css path>`). Its `record_external_identifier` comes
  from the locator's External Identifier rule, else from its Coded Notation rule (`model.py:229-239`, used at
  `engine.py:96,102`). Occurrences with the same identifier on different pages merge into one golden record
  (`golden.py:653-659`). UALR's 1,110 LearningProgram occurrences become 318 records, because each program is saved
  several times under `returnto=` variants. An occurrence with no identifier is skipped when a golden version is
  published (`golden.py:509`). The count goes only to `publication.json`.

### Can one page carry several labels or classes?

- **Several page rules in one class: yes.** Every page rule runs on every page and writes its own row
  (`engine.py:78-87`). UALR's Course ruleset once had `program-page` and `program-page-with-courses`, which both
  matched `preview_program.php` pages.
- **Several classes: yes, independently.** The LearningProgram run and a future Credential run each read the same
  `pages.parquet` with their own page rules. Nothing links the two: no screen shows "this page is claimed by
  LearningProgram and by Credential".

### Can one locator give several records per page?

**Yes.** `repeat` (with optional `scope` and `repeat_filter`) gives one occurrence per element (`engine.py:486-500`).
Course already uses this: `locator-program-requirement` has `repeat: "li.acalog-course"`, one record per course line
on a program page. Several locators can also read the same page rule.

What this means for a department page with "Mathematics, B.A." and "Mathematics, B.S.":

- one locator, `repeat`-ing over each degree's block, gives two records;
- each record's Credential Type would be a property rule on that locator;
- if the two blocks give the same External Identifier, the identifiers clash (the `duplicate-occurrence` signal,
  `signals.py:92-104`);
- when a golden page is scored, its records are paired with the extract's **by position** (`golden.py:717-732`), so
  the order of records on the page matters.

## 2. Is it pub/sub?

**Partly.** The table compares the intended model with the code.

| Intended | In the code | Where |
|---|---|---|
| Several page rules read the same source (all crawled pages) | **Yes.** Every page rule sees every page. Nothing is exclusive and no rule wins over another. | `engine.py:78-87` |
| A LearningProgram page rule and a Credential page rule read the same pages | **Yes, by copying.** Each class has its own ruleset over the same `pages.parquet`. A Credential rule can't *point at* LearningProgram's page rule. It needs its own copy, which must be kept in step by hand. | `layout.py:38,61`; `rulesets.py:154-156` |
| A downstream rule reads another rule's output | **Only along fixed edges:** page rule → locator → property, and property → property on the same locator. A page rule can't read a page rule ("Credential pages = LearningProgram pages that name a degree"). A rule can't read a rule in another class. | `model.py:195-202`; `rulesets.py:176-188` |
| Several locators read one page rule | **Yes.** | `engine.py:89-91` |
| One locator reads several page rules | **Yes, as OR.** But each occurrence records only the **first** of its page rules that matched, in list order. Which rule claimed the page is lost after the first. | `engine.py:91`, `engine.py:160-163` |
| One property rule reads several locators | **No.** A property rule names exactly one `locator`. A Credential read both from a whole page and from a repeated block needs two copies of every property rule. | `rulesets.py:166-167`; `engine.py:114-116` |
| A label (subtype) on a page decides what reads it | **No such concept.** The class comes from the folder, and a page rule's `label` is ignored. Subtype must be a property value, or one page rule plus one locator per subtype. | `engine.py:475-483` |

### Places where the code assumes one main record locator per class

These don't stop the engine. They change what the UI, rule drafting and publishing treat as "the class's records".

1. `properties.record_locator` (`properties.py:180-194`) picks **one** locator per class: `locator-<class>-page`,
   else the External Identifier rule's locator, else (Course only) the first locator.
2. `properties.missing_rules` (`properties.py:167-177`) drafts "no rule yet" property rules **only on that locator**.
   A second Credential locator gets no drafts.
3. The rule list puts property rules on any other locator into one collapsed group, "Other record locators"
   (`server/routes_review.py:54-55`, `461-468`).
4. Golden name collisions (`golden.py:662-672`) and `golden.property_rules` (`golden.py:695-706`) only look at the
   main locator.
5. A property rule's title gets " · program pages" or " · <locator>" when it isn't on the main locator
   (`server/routes_review.py:1251-1258`).
6. A record's display line for a non-Course class is its **page title** (`review.py:1052-1060`). Two Credentials on one
   department page would look the same in lists.

### Other assumptions to know about

- **Scoring pairs records by position on the page** (`golden.py:717-732`). A page whose first record is empty is left
  out of scoring entirely.
- **A locator owns its page's elements.** Two locators that find the same element make two records. Nothing removes
  the duplicate or warns about it, except when their External Identifiers clash on the same page **and** the same
  locator (`signals.py:92-104`, keyed by locator).
- **Signals are built around Course.** The heuristic for missed pages counts *course codes*
  (`settings.signals.course_code_pattern`, `signals.py:22-32`, `222-235`). That is a weak signal for Credential pages.

## 3. What each stage drops, and what the Studio shows

| Stage | What is dropped | Stored? | Shown in the UI or API? |
|---|---|---|---|
| Crawl | Pages never fetched | No | No (outside the Studio) |
| Content root | Pages with no `content_root` element give no records | Count only (`extract.py:309`) | No |
| Page rules | Pages no page rule (of this class) matched | **Yes:** every `page_labels` row with `matched=false` and a `reason` (`engine.py:156-158`) | **Dropped on read.** `Snapshot._index_labels` keeps only matched rows (`review.py:948-954`), and a page rule's rows are its matched pages (`review.py:1038-1047`). Some appear as the `unclassified-page-with-codes` signal (below). |
| Page rule → locator | Pages matched but with no record (the locator found nothing) | No row. The `block-count-mismatch` signal only applies when a `repeat` locator found *at least one* element (`signals.py:233`). | No. The only hint is a page row whose pane shows no outlines. |
| Locator | Blocks the locator missed on a page it did read | The `uncovered-code` signal: course-code text outside every found block (`signals.py:205-210`) | Yes, for Course: marks in the page pane, and "Add a course this rule missed" (`rules/MissedPanel.tsx:12-24`) |
| Occurrence key | Records with no External Identifier | The `no-course-key` signal (`signals.py:96-98`). Skipped at publish (`golden.py:509`). | Count in `publication.json` only |
| Property | A record with no value for a property | **Yes.** One row per record per rule: `empty`, `no_match`, or `absent` with the box where the rule looked (`engine.py:171-191`, `absent.py`) | **Yes.** "Nothing found · the rule made no claim; check the page", or "Not on the page (rule's claim)" (`web/src/rules/claims.ts:8-13`). Properties with no rule yet show a row per record (`review.py:1013-1022`). |

### Confidence and uncertainty

- **Rules give no confidence.** Page rules and locators give yes/no. Property rules give the four statuses above.
  `absent_if` (`absent.py:1-13`) is the only *positive absence claim*, and it works per record per property.
- **Signals** (`signals.py:35-53`) are deterministic reasons to look again, with severities high/medium/low. The
  docstring says they are "never shown to Jared as tags. They order the rows of the Rules tab" (`signals.py:3-4`).
  Nothing in `web/src/rules/*.tsx` renders them.
- No class-level or subtype-level statement such as "0 Badges in this catalog" exists. The class menu shows
  "N rules, M records" per class (`web/src/shell/ClassMenu.tsx:15-19`). Subtypes don't exist yet.

### Is there a screen that lists unclaimed pages?

Only a partial one, and it is hard to find:

- **API.** `GET /catalogs/{c}/unclassified-pages` (`server/routes_review.py:372-381`) returns the pages with the
  `unclassified-page-with-codes` signal. These are pages that **no page rule of the class** matched, but whose text
  holds at least `missed_page_min_codes` (5) course codes (`signals.py:185-193`). They come sorted by title.
  `GET /page-search?q=` (`384-399`) searches titles and URLs.
- **UI.**
  1. Open a page rule.
  2. Select one of its pages.
  3. Click **"Add a page this rule missed"** in the pane banner (`web/src/rules/paneNotes.tsx:65-69`).

  The panel (`web/src/rules/MissedPanel.tsx:26-39,85-91`) then lists "Pages no page rule recognised although they
  name many course codes". It is set up as a way to record a `missing` verdict, not as a review queue.
- No count of unclaimed pages appears anywhere. A page rule's list row shows "*reviewed* / *matched pages* reviewed"
  (`web/src/rules/RuleList.tsx:218-221`), not "matched N of 4,439 pages".

### The UALR general-education page in the data

Source: the Studio's local read cache of the live root,
`~/.cache/golden-datasets/8abf1653948e362f/catalog-ualr-edu/`. It holds LearningProgram ruleset **v1**, published
2026-11-30, and rule run `rs-0001`. The live ruleset may have moved on since. `~/studio-local/learning-programs/root*`
has no UALR LearningProgram data.

| Question | Answer |
|---|---|
| Is the page in the crawl? | **Yes.** `catalog-ualr-edu-content-php-catoid-43-navoid-5042-1fe06a58df`, title "General Core Requirements", HTTP 200, crawl `2026-10-18T21-05-00Z`. 4,439 pages in total. |
| Which page rules see it? | All of them. LearningProgram has one page rule, `learningprogram-page`: `url_regex: /preview_program\.php\?(?!.*\bpoid=11030\b)`, `requires_selector: #acalog-page-title`. Its `page_labels` row: `matched=false, reason=url_mismatch` (`content.php` is not `preview_program.php`). |
| Matched and unmatched overall | 1,110 pages matched and 3,329 didn't (all `url_mismatch`). Unmatched by URL kind: 3,133 `preview_course_nopop.php`, 109 `content.php`, 76 `preview_entity.php`, 3 `help.php`, 3 `index.php`, 3 `misc/catalog_list.php`, 1 `/`, 1 `preview_program.php`. |
| Is it flagged? | **Yes:** `unclassified-page-with-codes`, "no page rule matched, but the page names 24 course codes (ANTH11534, ANTH20103, ARHS10003, ASTR12043…)". UALR's `course_code_pattern` is `\b[A-Z]{2,5} \d{5}\b`. |
| What would Jared see? | The page only in the "Add a page this rule missed" panel. It is one of **228** flagged pages, listed by title: 141 course pages, 62 `content.php`, 24 department pages (`preview_entity.php`), 1 program page. The other 3,101 unmatched pages appear only through the panel's search box. |
| Was it left out on purpose? | Partly. The rule's `why` says General Core Requirements (`poid=11030`, the program-page copy of the same content) "is not a program a student enrols in". Only the rule's prose records that choice. |

The data was there. What failed is that it was shown in the wrong place, in the wrong order, and as a by-product of a
verdict flow.

## 4. Options for making the drops visible

Each option reuses existing parts:

- the Rules tab's row list and page pane (`RuleRows`, `PagePane`);
- the `Tip` tooltip (`web/src/evals/EvalsTab.tsx`);
- `rl-tag`, a small outlined tag (`web/src/rules/RuleList.tsx:194`);
- the `missing` verdict on a page target (`log.py:121-123`).

They can be combined. A and B are cheap. D is what Credential needs before Jared can trust a zero.

### A. An "Unclaimed pages" entry under Page rules

The rule list gets one extra row under **Page rules**: "**Unclaimed pages** · 3,329 of 4,439". It looks like a rule.
Its rows are the unmatched pages, grouped by URL shape (`content.php`, `preview_entity.php`, …) with a count on each
group, and flagged pages first. Selecting a row opens the page in the pane. The SME can say "belongs to
*LearningProgram*" (a `missing` verdict on the page, which exists already) or "not a *class* page" (a new verdict
value, or a `correct` verdict on a synthetic target). With **All classes**, "unclaimed" means unclaimed by *every*
class.

What it takes:

- keep the unmatched `page_labels` rows in `Snapshot._index_labels` (`review.py:948-954`);
- add an `_unclaimed_rows` builder next to `_page_rows` (`review.py:1038`);
- group rows by URL template (`strata.py` already groups rows for sampling);
- add a synthetic id in `_kind_group` (`server/routes_review.py:402-407`);
- add a target kind for the "not a class page" verdict (`log.py:82-123`, `check.py:160-166`).

For the All classes view, read the other classes' `page_labels.parquet`. It is small: 4,439 rows for UALR.

Cost: about one backend module and a few UI branches. No engine change.

### B. A one-line funnel per rule, with each drop clickable

The rule header gets one light line, with a tooltip on each number:

`4,439 pages → 1,110 matched (3,329 not ▸) → 1,110 with a record (0 without ▸) → 318 records`

For a property rule: `318 records → 290 found · 12 not on page · 16 nothing found ▸`.

Each ▸ filters the row list to the dropped items.

What it takes:

- a new `no-record` signal at extract time, for a page matched with zero occurrences (`signals.py:110-117`, next to
  `_block_count_mismatches`);
- `pages_without_content_root` as a list instead of a count (`extract.py:309`);
- the counts in `rule()` (`server/routes_review.py:255-267`, which already returns `fill`);
- a status filter on `rows()`.

Cost: small. It gives every stage a visible "what fell out" number.

### C. An "unsure" outcome, and showing the signals already computed

Two parts:

1. **Render the existing signals.** A small outlined tag with a tooltip on the row ("possible missed page · 24
   course codes"). Today they only sort rows. This means dropping the "never shown as tags" rule
   (`signals.py:3-4`).
2. **Let rules say "unsure".** Add an optional `unsure_if` to page rules and locators, shaped like `absent_if`
   (`absent.py`). For example, a page rule could be unsure when the URL matches but `#acalog-page-title` is missing,
   or a Credential Type rule could be unsure when it falls back to a generic subtype. `label_reason`
   (`engine.py:475-483`) would return `unsure`, stored as a new `reason`. The Studio draws the row with a dashed
   border, as it already does for `absent`, and asks for a verdict.

This also answers Credential's open point "when the subtype is unclear, a human decides". The UI has no place for
"unclear" today.

Cost: medium. It touches the engine, the `page_labels` reason values, review row states, and adds one CSS state.

### D. Positive absence claims per class and subtype, per catalog

A compact coverage strip at the top of the Records tab, or in the class menu. One row per subtype:

| Credential subtype | Records | State |
|---|---|---|
| Bachelor's Degree | 112 | |
| Master's Degree | 64 | |
| Badge | **0** | outlined "none found" tag, with tooltip "No rule found a Badge. The award-word sweep found 'badge' on 3 pages ▸" |

An SME can **confirm** a zero ("checked: no Badges in this catalog"), stored as an annotation on a new target kind
`(catalog, class, subtype)`. An unconfirmed zero stays outlined, so a silent miss can't pass as a real "none". When
a later rule run makes a confirmed zero non-zero, or the reverse, it becomes a history signal like
`vanished-in-version` (`signals.py:48-52`).

What it takes:

- add up the Credential Type property values per record (`Snapshot.matches_by_rule`);
- take the subtype vocabulary from the class's properties file (`properties.py`);
- add an annotation target kind (`log.py`);
- optionally feed the research award-word sweep (`docs/qrspi/credentials/research/scripts/sweep.py` and
  `awards_lexicon.csv`) into the Studio as a page signal, so each zero has evidence next to it.

Cost: medium. It needs subtype to be a property value, which is the cheaper of the two subtype designs in §2.

### Not about visibility, but needed for real pub/sub

For a Credential page rule to *subscribe to* LearningProgram's page rule, instead of copying it, rules would need a
reference across classes. Two ways:

- a catalog-level page-rule set that every class's locators can name (e.g. `page_rules: ["learningprogram:learningprogram-page"]`);
- an `input` on page rules (page rule → page rule).

Both touch `model.dependencies` (`model.py:195-202`), `input_hashes` (`model.py:176-192`, so a change in
LearningProgram's page rule would rerun Credential), ruleset validation (`rulesets.py:151-156`), and incremental
extraction (`extract.py:337-356`). This is a bigger change than A–D, and a decision for Eric.
