# Research: what the code does today for Competency Framework and Competency

Code research for adding **Competency Framework** (`ceasn:CompetencyFramework`) and its competencies
(`ceasn:Competency`) to the Golden Dataset Studio. It answers sections A9 and A10 of
[`../01-questions.md`](../01-questions.md). Read-only: no code changed, no server started, nothing called on Azure or
Google. Written 2026-12-09 against branch `competency-frameworks-flo-ee670992` (main at `20c7bec`, which includes
PR #573, Credential).

Every file reference is `path:line` from the repository root. Two short scripts ran the Studio's own engine on a saved
page and on a small test page; they live outside the repository and change nothing.

## The design this checks against

One class-menu entry, **Competency Framework**. Each record is one framework: Name, Description, In Language,
Publisher, and the list of its competencies. Each competency is one item of that list (its Competency Text). On export
each item becomes its own Competency record whose Is Part Of points at the framework's identifier. The framework's
Name is read by the framework class's own rule from its parent's heading (the classes extract separately). CTIDs are
not labelled. Identifiers:

| Record | Identifier |
|---|---|
| Competency Framework | `competencyframework-<course code if the page prints one, else the parent's normalized name>` |
| Competency | `competency-<hash of (framework identifier + normalized competency text)>` |
| Competency's Is Part Of | the framework's identifier |

In Language is a constant (English); Publisher a constant per catalog (the institution); Description may come from a
template. A framework may belong to more than one parent record. Approval is per whole framework. The Studio is an
add-on to xtra-cli and must not fork it.

## The running example

AVC's program page "Administration of Justice AA" prints a **Program Outcomes** accordion. The saved HTML
(`avc-elumenapp-com-catalog-2026-27-program-administration-of-justice-aa-fall-2026-25fef01d2e.html`, crawl
`2026-10-12T20-59-13Z`) is:

```html
<div class="accordionheader" id="accordion-recommendedsequence">        <!-- the id says "recommended sequence" -->
  <h4 class="accordionheader-x-text">Program Outcomes</h4>
  <div class="accordionheader-x-nested ...">
    <h3 class="u-text-bold PSLO-font-size">Administration of Justice AA</h3>
    <table class="table u-margin-bottom4x"><tbody>
      <tr><th scope="row"><h3 class="PSLOtable-font-size">1. Properly interpret industry standards related to an
          individual's rights against illegal searches and seizures, self-incrimination, legal representation, and due
          process of the law.</h3></th></tr>
      <tr><th scope="row"><h3 class="PSLOtable-font-size">2. Analyze and evaluate crime scenes, identify unique
          criminal components, then properly collect, preserve, and document evidence.</h3></th></tr>
      <tr><th scope="row"><h3 class="PSLOtable-font-size">3. Identify and apply the individual components of the
          criminal justice system to a newly arrested offender.</h3></th></tr>
```

The intended golden record:

| Property | Value |
|---|---|
| External Identifier | `competencyframework-administration-of-justice-aa` |
| Name | Administration of Justice AA |
| Description | (template) These are the competencies associated with Administration of Justice AA |
| In Language | English |
| Publisher | Antelope Valley College |
| Competency Text (list) | 1. "Properly interpret industry standards related to …" 2. "Analyze and evaluate crime scenes, …" 3. "Identify and apply the individual components …" |

and, on export, three Competency records such as `competency-<hash>` with Competency Text "Analyze and evaluate crime
scenes, …" and Is Part Of `competencyframework-administration-of-justice-aa`.

---

## 1. xtra-cli today

**Short answer: xtra-cli finds pages that carry a competency list, but extracts nothing from them, and its scorer
has no competency-specific logic.** The names `Competency` and `CompetencyFramework` live in two places: discovery's
page label, and an older golden-set toolkit in `src/lib/` that the `xtra` command doesn't run.

### Discovery: a page label, no items kept

- `xtra-cli/src/implementations/discover_rules.py:119` defines the label `Competency`. The lead-in rules are at
  `discover_rules.py:322-372`: a heading line ("Student Learning Outcomes", "Program Competencies", "Learning
  Outcomes:") or a sentence ending in a colon ("Upon completion of this program students will be able to:"). The
  exclusions (mission, vision, ABET "educational objectives", admission, technical standards, policy) are at
  `discover_rules.py:373-380`. A list needs at least `MIN_OUTCOME_ITEMS = 2` items (`discover_rules.py:81`).
- `xtra-cli/src/implementations/discover_page.py:112-147` (`outcome_list`) does find the lead-in **and the items**,
  and its docstring says "Extraction needs the items, because each one is a competency". But the only caller,
  `outcome_list_evidence` (`discover_page.py:150-155`), keeps the lead-in and throws the items away.
- `discover_page.py:887-891` adds `Competency` next to whatever other label the page has, so an AVC program page is
  `Credential` + `Competency` (`page_type` "Multiple"). The README says the same (`xtra-cli/README.md:642`,
  `README.md:725-732`).
- `discover_rules.py:1293-1307` maps labels to entity types (`Competency` → "Competency") with the comment that "the
  competency list on it is published against that credential rather than on its own". Nothing in `src/` reads this
  table; it is a statement of intent only.

### Extract: Course only

- `xtra-cli/src/xtra/catalog/extract.py:70`: `CLASSES = {c.term: c for c in (COURSE,)}`. The only class `xtra
  catalog extract` reads is `ceterms:Course`.
- `xtra-cli/src/implementations/extract/ceasn/__init__.py:1-8`: the `ceasn` extractor folder is an empty placeholder
  ("this is a placeholder for the ceasn modules"). There is no `ceasn_name.py`, `ceasn_competencyText.py`, and so on.
- What extract writes is one file per property per resource: `extraction_report/<prefix>/<property>/<resource_id>.json`,
  each `{type, resource_id, ctdl_property, value, source_url, …}` (`xtra-cli/src/implementations/extract_run.py:236-261`).
  A resource id used twice gets `-2`, `-3` (`extract_run.py:229-233`).

### Record ids like `<stem>--competency`

Today's extract never writes them. The scorer's adapter turns extraction files into records named `<stem>` for a
page's first resource and `<stem>--resource-NNN` for the rest (`xtra-cli/src/implementations/score_extraction_transform.py:122`).
The only `--competencyframework` record id in the repository is a test fixture
(`xtra-cli/tests/implementations/test_score_extraction_match.py:383-403`), which checks that a page's second
baseline entity pairs with its second record.

### Mapping, export and `record.schema.json`: the older golden-set toolkit

`xtra-cli/src/lib/` is the "extraction engine" folder that `implementations/engine.py:1-15` puts on `sys.path`; it is
excluded from the package (`xtra-cli/pyproject.toml:54-57`) and its golden-pack commands (`lib/cli.py`, `lib/build.py`)
are not part of the `xtra` CLI (`pyproject.toml:27-29`). It knows both classes:

| File | What it says |
|---|---|
| `xtra-cli/src/lib/mapping.py:8-15`, `:26-27` | `CompetencyFramework` → `ceasn:CompetencyFramework`, `Competency` → `ceasn:Competency`; field `competency_framework_name` → `ceasn:name`, `competency_text` → `ceasn:competencyText` |
| `xtra-cli/src/lib/inventory.py:50-55` | `competency_framework_name` is allowed only on a CompetencyFramework, `competency_text` only on a Competency |
| `xtra-cli/src/lib/export_xtra.py:13-28`, `:86-89` | exports folders `competencies/`, `competency_frameworks/`; a Competency exports `{"text": …}`, a framework `{"competency_framework": <name>}` |
| `xtra-cli/src/lib/record.schema.json:5` | "A Competency record represents exactly one competency." Entity types at `:30`, `:236`, `:477` |
| `xtra-cli/src/lib/record.schema.json:528-550` | relations are separate **Link** records (`predicate`, `subject_ref`, `object_ref`, `link_kind: inter_record`) |
| `xtra-cli/src/lib/build.py:127-128` | a framework record is "Printed framework/outcomes heading only. Individual outcome statements are out of scope for this record"; a Competency is "One atomic printed outcome" |
| `xtra-cli/src/lib/HUMAN_REVIEW.md:22` | "Every atomic competency in scope has its own record and preserved order." |

So xtra-cli's own earlier thinking matches the export side of our design (one Competency per record, framework holds
only its name, relations as separate links). It does **not** match the Studio's review side (competencies as a list
inside the framework). That is fine as long as the list is turned into records on export (section 4).

### The scorer: generic, and it pairs records by position

`xtra-cli/src/implementations/score_extraction_match.py` scores any `ctdl_property`, `ceasn:` included; nothing in
it is specific to competencies. Two behaviours matter:

1. **Records on a page pair by position.** `match_page` (`score_extraction_match.py:604-620`) pairs the golden
   file's first entity with the page's own record and the rest "in record id order"; `_record_keys_by_stem` and
   `_page_order` (`:907-937`) sort `<stem>`, then `<stem>--resource-001`, … An entity with no record left is all
   missing.
2. **Values inside one record pair by similarity.** `match_entity` (`:426-537`): per property, exact pairs first, then
   the rest greedily by similarity, one to one; similarity at or above `PARTIAL_THRESHOLD = 0.8` (`:79`) is `partial`.
   A list value in an extraction file is read item by item (`extracted_claims`, `:161-188`, line 181). Unpaired golden
   items are `missing`, unpaired extracted items `extra`.

**Does it score competencies today?** No, because xtra writes nothing for them. The Studio would show every
Competency Framework column as "xtra doesn't extract": `golden_datasets/scores.py:551-562` (`xtra_terms`) asks xtra's
extractors which properties they read for the class's CTDL type, and none read `ceasn:CompetencyFramework`.

**How would golden competencies be matched to extracted ones?** Two options, and the scorer already favours one:

| | A. Competencies as a list on the framework record (golden and extract) | B. Each competency its own record |
|---|---|---|
| How they pair | framework records pair by page (position today, by ID once #554 lands); inside a framework, Competency Text items pair by similarity (`match_entity`) | by position among the page's records today; by ID `competency-<hash>` under #554 |
| One competency missed by the extractor | that item is `missing`, the rest still match | today: every later record shifts by one and mismatches; with the ID join: one `missing` |
| A one-character difference ("individual's" vs "individual’s") | `partial` (similarity ≥ 0.8), and partial mode measures how close | the hash differs: one `missing` + one `extra`, no partial |
| Numbers it gives | per framework: competency recall (`found`), precision (`right`), text exactness (exact vs partial) | the same counts, but text exactness is lost |
| Needs in xtra-cli (main, own PR) | a CompetencyFramework class and `ceasn:name`, `ceasn:competencyText` extractors writing a list value | the same, plus Competency resources and Is Part Of |

**Recommendation from the code:** score with A (it is what the scorer already does well, and it needs no new xtra
scoring code), and produce B's separate Competency records as the export for the transform and Registry side. The
hash identifiers then join a published competency to its later re-extraction, not golden to extracted.

The one-file-per-record layout with an ID join (issue #554, "`0_index.json`") is **a plan, not code**: no commit on any
branch mentions `0_index`, and `golden-dataset-studio/src/golden_datasets/golden.py:23-26` still writes one JSON per
page whose records xtra pairs by position.

### A9.3: "publish the list against the credential"

The table in `discover_rules.py:1293-1307` says a page's competency list is published against its credential. That is
a comment about intent, not behaviour (nothing reads the table), so the Studio's class separation does not conflict
with any running xtra-cli code. When xtra-cli gains competency extraction, the PR to main should decide this; option A
above fits either reading, because the framework is its own record either way.

---

## 2. Studio engine: a framework block with a list inside

**Short answer: yes for the common shapes, today, with no code change.** I ran the Studio's engine
(`golden_datasets.engine.run_page`) on the saved AVC page with these draft rules:

| Rule | Definition |
|---|---|
| page rule | `url_regex: /program/` |
| record locator | `repeat: "#accordion-recommendedsequence"` (one block per page) |
| Name | `css`, `input: {from: page}`, `selector: "header.header h2"`, `collapse_ws` |
| External Identifier | the same, plus `generated_id:competencyframework` |
| In Language / Publisher | `constant` "English" / "Antelope Valley College" |
| Competency Text | `css+regex`, `selector: "h3.PSLOtable-font-size"`, `multiple: {split: elements}`, `regex: "^\\s*\\d+[.)]\\s*(.+)$"`, `collapse_ws` |

Result: one occurrence with `record_external_identifier` `competencyframework-administration-of-justice-aa`; Name
"Administration of Justice AA"; three Competency Text items, each with **the number stripped** and its own css path
and character offsets (`char_start` 3, so the highlight starts after "1. "). The lead-in is excluded because it isn't
in a selected element.

What does it, in `golden-dataset-studio/src/golden_datasets/engine.py`:

| Need | How | Where |
|---|---|---|
| A block per framework | record locator `scope` / `repeat` / `repeat_filter` | `engine.py:486-505` |
| One item per `<li>` (or table row, or `<h3>`) | `multiple: {split: "elements"}` selects every match under the block | `engine.py:325-331` |
| One item per line ("each new line is a competency") | `multiple: {split: "separator", separator: "newline"}` | `engine.py:404-405`, `:427-434` |
| Items by pattern | `multiple: {split: "regex", regex: …}` | `engine.py:399-400`, `:409-415` |
| Numbering stripped | a `regex` with a group, applied to each element's text | `engine.py:418-424`, `:437-444` |
| Lead-in excluded | not selected (elements), or dropped by `multiple.keep` (a regex each item must match, e.g. `^(?!.*:$)`) | `engine.py:295-297` |
| Name read from the parent's heading, outside the block | `input: {from: "page"}` | `engine.py:136-143` |

On a test page with "Students will be able to:<br>Analyze form.<br>Write a critique." and the line split plus
`keep: "^(?!.*:$)"`, the engine gave the two statements and dropped the lead-in.

### Sub-points kept inside the parent item

Works, with two catches. On a test list `<ol><li>1. Analyze form: <ul><li>a. line and shape</li><li>b. light and
shadow</li></ul></li><li>2. Write a critique.</li></ol>`:

| Selector, regex | Items |
|---|---|
| `li`, none | 4 items: the parent (with its sub-points) **and** each sub-point again |
| `ol > li`, none | "1. Analyze form: a. line and shapeb. light and shadow", "2. Write a critique." |
| `ol > li`, `(?s)^\s*\d+[.)]\s*(.+)$` | "Analyze form: a. line and shapeb. light and shadow", "Write a critique." |
| `ol > li`, `^\s*\d+[.)]?\s*(.+)$` (no `(?s)`) | "Analyze form:" (the regex stops at the line break and cuts the sub-points) |

1. **"shapeb."**: an element's text joins its children's text with nothing in between (`engine.py:592-634`,
   `text_of`), so `</li><li>` with no whitespace between them glues words. Catalog HTML usually has a newline there
   (none of the WVU or CCSF lists I checked nest at all), but it can happen.
2. **No "top level only" selector.** Selectors run with `descendant::` from the block (`engine.py:686-689`), so a rule
   can't say "the `li` directly under this block". `div.o > ol > li` with the locator on `div.o` finds nothing (the
   block itself isn't a candidate). `ol > li` works until a list nests the same list type (`ol` inside `ol`).

### What's missing in the engine

| Gap | Example | Size |
|---|---|---|
| **A locator that splits by heading** (a heading and the siblings after it, up to the next heading) | WVU's Learning Outcomes tab holds several programs in one container: `<h3>Sport, Exercise and Performance Psychology Ph.D.</h3><p>…able to:</p><ul>…</ul><ul>…</ul>` then the next `<h3>`. Of the 355 WVU Learning Outcomes tabs in the crawl, 39 hold two or more lists and 7 hold two or more `<h3>` program headings (several lists under one heading are usually one framework split into several `<ul>`s). CCSF puts `<b>Learning Outcomes:</b><ol>…</ol>` and the admission `<ol>` as siblings in one parent. Locators today only select elements, never a run of siblings. | new engine option, ~60-100 lines + tests |
| Anchor a selector at the block itself (`:scope >`), or a `top_level` flag | sub-points nested in the same list type | ~20 lines |
| A separator between block children in `text_of` | "shapeb." above | small, but it changes every value's text and offsets for every class, so behind a rule option |
| A text template | Description "These are the competencies associated with {Name}" | ~5 lines: a `template:` transform beside `generated_id:` (`engine.py:545-552`) |

Two more things are **not** engine gaps: CCSF's list can be read today with `selector: "b.program-outcomes-summary-header-wrapper + ol > li"` (an adjacent-sibling selector, which cssselect supports), and a page with several frameworks in separate wrapping elements (Marshall's course A-Z blocks) is a plain `repeat`.

---

## 3. Values not read from the page

| Property | What it takes | Today? |
|---|---|---|
| In Language "English" | `rule_type: constant` (`engine.py:266-272`), as Credential's Language rule does (`docs/qrspi/credentials/build/make_rules.py:66-68`) | yes |
| Publisher "Antelope Valley College" | `constant`, one value per catalog's ruleset (Credential's In Catalog is the same pattern, `make_rules.py:69-71`) | yes |
| External Identifier | `generated_id:competencyframework` (`engine.py:555-559`), with `fallback` for "code if printed, else name" (`engine.py:231-247`) | yes (section 4) |
| Description from a template | a property rule reading the Name rule's output (`input: {from: rule, rule: competencyframework-name}`, `engine.py:186-187`, `:317-322`) plus a `template:` transform | **needs the ~5-line transform**. A printed lead-in ("Following the completion of this program, graduates will be able to:") works today with a plain css rule |
| Is Part Of | not a rule: the framework's identifier, written onto each exported Competency record | **export code** (section 4, section 8) |
| Learning Type | the Studio's own constant column, added by `properties.learning_type` (`properties.py:236-243`) for classes with `learning_type=True` | set `learning_type=False`, as Credential does (`classes.py:74-75`) |

A constant is "found" with no location (`engine.py:269`), so it carries `location: null` into the golden file and the
scorer counts it as `implied` (`score_extraction_match.py:47-52`), the same as Credential's Language today.

---

## 4. Record key and External Identifier

### How a record's key is made

- `classes.CtdlClass.id_prefix` (`classes.py:40`) documents the prefix of a generated External Identifier; the value
  itself comes from the rule's transform, `generated_id:<kind>` (`engine.py:550-559`): lower case, characters other
  than `a-z 0-9 . -` and spaces removed, spaces to dashes, at most 100 characters.
- The engine reads each occurrence's key with the locator's **key rule**: its `ceterms:identifier` rule, else its
  `ceterms:codedNotation` rule (`model.py:229-239`), and stores it as `record_external_identifier` on the occurrence
  (`engine.py:96-103`, `:160-163`). `model.record_key` (`model.py:211-216`) trims it to 100 characters, or, from a
  code rule, removes spaces and upper-cases it.
- The golden file's `golden_record_id` is that key (`golden.py:653-660`). An occurrence with no key is left out of
  the golden dataset (`golden.py:505-508`).

### Framework key: prefer a course code

Works today with `fallback`. The External Identifier rule reads the printed code and the fallback reads the name:

```json
{"rule_type": "css+regex", "selector": "h1", "regex": "^([A-Z]{2,5} ?\\d{3}[A-Z]?)\\b",
 "transforms": ["collapse_ws", "generated_id:competencyframework"],
 "fallback": {"rule_type": "css", "selector": "h1", "transforms": ["collapse_ws", "generated_id:competencyframework"]}}
```

"ABDY 112 - Body Repair" gives `competencyframework-abdy-112`; "Administration of Justice AA" (no code) gives
`competencyframework-administration-of-justice-aa`. The rule must be on path `ceterms:identifier`, because that is
what `key_rule_for` looks for (`model.py:235`).

Two differences from the normalization Eric described ("lower-casing and removing spaces and dashes"): `generated_id`
**keeps** dashes (it turns spaces into them) and keeps dots, so "Accountancy, M.Acc." becomes
`competencyframework-accountancy-m.acc.`. And the 100-character cap leaves 80 characters for the name, so two long
WVU names that differ only at the end would collide. Both are a choice to settle, not a blocker.

### Competency key: a hash of framework id + text

Not as a Studio record key, and it doesn't need to be one: in the settled design a competency is an item of a list
on the framework record, and items have no key of their own. The engine has no hash transform. The key belongs in
the export step that turns items into Competency records (`sha256(framework_id + normalize(text))`, cut to a fixed
length; `model.sha` at `model.py:168-169` already hashes canonical JSON).

The review already identifies list items by their text: a verdict on an item is kept against the item's whitespace-
normalized value (`review.py:543-561`, `norm` at `review.py:1384-1385`). So "an SME fixes a typo and the ID changes"
already happens in the review: a corrected item is a new item. The hash ID simply makes that visible on export.

### How golden record files join by ID

Today they don't. The golden file is one JSON per page, `[{golden_record_id, approval, fields: [...]}]`
(`golden.py:12-21`), and xtra pairs its records by position (section 1). The one-file-per-record layout with
`0_index.json` and a join on `(page, normalized ID)` (issue #554) is planned in a separate workstream and has no code
in the repository yet. Until it lands:

- a page with **one** framework (AVC, CCSF program pages, most WVU tabs) pairs correctly by position;
- a page with several frameworks pairs correctly only if xtra writes them in the same page order the Studio does
  (`golden.py:586-589` orders by the locator's index);
- separate Competency records in the golden file would pair by position, which is why section 1 recommends keeping
  them as a list for scoring.

`golden_record_ids` also gives two records with the same key and different names on the same catalog `<key>~1`,
`<key>~2` (`golden.py:653-697`), but only through the class's **Name rule**, which `review.py:974-975` finds by path
`ceterms:name`. A framework's Name is `ceasn:name`, so that check, and the Records tab heading
(`golden-dataset-studio/web/src/records/logic.ts:47-50`), see no name. Small fix (section 8).

---

## 5. `properties sync` and the renamed tabs

**From Google: broken for every class.** `sheet_rows` looks the tab up by `CtdlClass.sheet_tab` exactly
(`properties.py:411-421`), and the classes still say "Course Properties", "Learning Program Properties", "Credential
Properties" (`classes.py:71-75`). With the tabs now named "Course", "Learning Program", "Credential", sync from the
sheet (or from an xlsx export, `--from book.xlsx`) stops with "the workbook has no 'Course Properties' tab". The tests
still build an xlsx with the old names (`tests/test_properties.py:174-177`, `tests/test_property_lists.py:34`), so
they pass. **From a CSV export of one tab** (`--from tab.csv`, `cli.py:145-153`) sync works, because the file isn't
looked up by name; that is how Credential's file was made (`docs/qrspi/credentials/build/make_properties.py`). The fix is one
line per class (the new tab names) or a lookup that accepts both.

**The two Competency tabs, parsed with today's code** (`properties.from_sheet`, run in memory on the saved CSVs
`competency-framework-properties-2026-12-09.csv` and `competency-properties-2026-12-09.csv`, with a temporary class
entry):

| Rule id | Path | Label | List | Required | Record key |
|---|---|---|---|---|---|
| `competencyframework-description` | `ceasn:description` | Description | no | no | no |
| `competencyframework-in-language` | `ceasn:inLanguage` | In Language | yes | no | no |
| `competencyframework-name` | `ceasn:name` | Name | no | no | no |
| `competencyframework-publisher` | `ceasn:publisher` | Publisher | no | no | no |
| `competencyframework-ctid` | `ceterms:ctid` | CTID | yes (blank cell read as Multiple) | no | no |
| `competency-competency-text` | `ceasn:competencyText` | Competency Text | **no** (Single on its tab) | no | no |
| `competency-is-part-of` | `ceasn:isPartOf` | Is Part Of | yes | no | no |
| `competency-ctid` | `ceterms:ctid` | CTID | no | no | no |

What that means for one Competency Framework class:

- **No record key.** `record_key` is true only for path `ceterms:identifier` (`properties.py:43`, `:301`), and neither
  tab has that row. Without it, `record_locator` can't find the class's locator from its key rule
  (`properties.py:182-196`; a locator named `locator-competencyframework-page` still works), and `properties apply`
  drafts no External Identifier rule (`properties.py:169-179`).
- **Nothing is required.** Required comes from `CtdlClass.required` (`properties.py:370-373`), whose defaults are all
  `ceterms:` paths (`classes.py:27-28`); none matches a `ceasn:` path.
- **Competency Text must become a list on the framework**, and it lives on the other tab.
- Rule ids come out readable (`competencyframework-name`, `-description`), because ids for paths not in `KEPT_IDS`
  are built from the term (`properties.py:578-585`); In Language becomes `-in-language`, not `-language`.

So, like Credential, the file is best built by a small script from the two tabs: the framework rows, plus Competency
Text (list), plus an External Identifier row (record key), minus the CTIDs and Is Part Of, with the class's own
required list. One catch: a later `properties sync` from the Competency Framework tab alone would mark every row the
script added as `removed` (`properties.py:225-233`, `:320-327`). Credential has the same problem with its added Subject
Webpage row.

---

## 6. A framework linked to more than one parent

Nothing forbids it, and nothing supports it as a reference yet.

- **Classes are separate extractions.** Each class has its own rulesets, extractions and golden tree
  (`golden.py:899-902`, `class_prefix`: `credential/<catalog>/…`), and `Ctx` carries one class. A page can be
  claimed by several classes at once: the AVC program page is already a LearningProgram page and a Credential page,
  each with its own locator. Adding a framework locator on the same page is the same thing again.
- **One record belongs to one class.** An occurrence has one page rule and one locator (`model.py:98-102`), and a rule
  belongs to the class its id names (`classes.py:90-94`, `of_rule`). That's what we want: the framework is its own
  record.
- **No property type is a reference.** Values are strings (or the Estimated Duration objects); nothing checks that a
  value names another record. A parent link could be a plain multi-valued Studio column, for example
  `program-administration-of-justice-aa` and `credential-administration-of-justice-aa`, both generated from the same
  heading with `generated_id:program` and `generated_id:credential`. But the sheet has no such property (CTDL puts the
  link on the parent: a course's `ceterms:teaches`), so it would be a Studio-only column.
- **The names already line up.** Because the framework, the program and the credential on an AVC page all generate
  their ids from the same heading, they share the tail `-administration-of-justice-aa`. A course's own key is its code
  (`ABDY112`, `model.py:205-208`), so a course's framework should use the code too, as the design says.
- One check is class-blind: `of_rule` matches a slug inside a rule id (`-<slug>-`). With only a
  `competencyframework` slug that's harmless; a second slug `competency` would also match
  `locator-competencyframework-…`-style ids depending on order. Another reason to keep one class.

---

## 7. Scoring and review for list values

### Scoring a list

A list property publishes one golden field per item, all with the same `ctdl_property` (`golden.py:592-605`,
`golden_answers.py:154-163`). The Studio calls xtra's scorer in process (`scores.py:314-321`), so each item is one
unit, paired one to one by similarity inside its record, and `values.parquet` gets one row per golden item and per
extra (`scores.py:323-404`). For a framework this already gives competency recall (`found`), precision (`right`, with
extra items counted) and exact versus partial text. **Framework recall** comes from records: a golden framework with
no extracted record is all missing.

### Review of list items today

- The Rules tab shows a list row one line per item, each with its own ✓ and ✕, plus "Select a missing item on the page"
  (`golden-dataset-studio/web/src/rules/ListItems.tsx:1-40`). The API takes one event per item (`target.item: true`, a
  `value_index`; `server/routes_review.py:1005-1021`).
- The Records tab shows a list as plain lines, no buttons (`web/src/records/RecordsTab.tsx:166-172`).
- Every verdict is one `POST /catalogs/{catalog}/annotations` (`routes_review.py:911-929`), and each one rewrites the
  page's golden file and asks for a score (`routes_review.py:1091-1101`).

### Gaps for competencies

1. **A ✕ on a plain list item doesn't take it out of the golden data, and an added missing item doesn't go in.** Both
   are done only for lists of objects: `rejected_object` returns false unless the rule is a profile
   (`golden_answers.py:166-172`), and `added_objects` reads only `expected.objects` (`golden_answers.py:182-189`). A ✕
   with a corrected text is ignored for any list (`golden_answers.py:72-75`). So today, if an SME ✕s "Program
   Requirements and Completion Time" as not a competency, it stays in the golden file with `approval: rule`. This
   needs fixing before competencies are reviewed (~20-30 lines plus tests).
2. **No whole-framework approval.** "Approve" exists only for a whole rule (event types verdict, comment, approve, reopen, reset: `check.py:160-163`). To
   approve one framework at once (every item of Competency Text, and Name, Description, …) the API needs either
   - a batch endpoint that appends many verdicts and publishes the page once (cheapest: the events stay the same
     kind, so the golden, Annotated-by and score code doesn't change), or
   - a new target kind `record` meaning "every value of this record as shown", checked against the values seen, so a
     later change shows as "changed since correct".
   Either way the server must publish once per framework, not once per item (a 12-item framework would otherwise
   rewrite the page file and queue a score 13 times).
3. **UI**: an "Approve framework" action where a framework is seen whole. The Records tab is the natural place (one
   card per record), but it has no verdict buttons today; the Rules tab shows one property at a time.

---

## 8. Change list estimate

### Works today with configuration only

| What | Where | Size |
|---|---|---|
| Page rule, record locator, Name (parent heading, `input: page`), Competency Text (list, numbering stripped), In Language and Publisher constants, External Identifier (code, else name, by `fallback`), Description from a printed lead-in | rules files per catalog, built like `docs/qrspi/credentials/build/make_rules.py` + `catalogs/*.py` | ~60-100 lines per catalog, docs only |
| `properties/competencyframework.csv` from the two tabs | a build script like `credentials/build/make_properties.py` | ~50 lines |
| A first-pass harness that runs the rules and scores them against research labels | like `credentials/build/try_rules.py` | ~200 lines, docs only |

### Small changes (tens of lines each)

| What | Where | Size |
|---|---|---|
| The class: slug `competencyframework`, prefix `competencyframework-`, `ceasn:CompetencyFramework`, its required list, `learning_type=False`, a `COMPETENCY_SCOPE` for Claude | `classes.py:47-76` | ~30 lines |
| Sheet tab names (all classes) | `classes.py:71-75` or `properties.py:419` (accept both), and the two tests | ~5-10 lines |
| Name rule by `ceasn:name` too (collision check, record heading) | `review.py:974-975`, `web/src/records/logic.ts:47-50` | ~5 lines |
| `template:` transform for Description | `engine.py:545-552` + a test | ~10 lines |
| The class in hard-coded lists, as PR #573 did | `server/routes_review.py:43-53`; web `shell/klass.ts`, `shell/router.ts`, `api/types.ts`, `rules/logic.ts`, `catalogs/menus.tsx` | ~30 lines |
| ✕ and added items on plain lists reach the golden data | `golden_answers.py:154-189` | ~30 lines + tests |

PR #573 (Credential) touched about 20 code files for roughly 250 changed lines outside its docs; the class itself is
about that size.

### New engine, export or UI work

| What | Where | Size |
|---|---|---|
| Export: each Competency Text item → a Competency record (`competency-<hash>`, Is Part Of the framework id) | `golden.py` (a second tree, or a sidecar file per framework), lineage | ~150-250 lines + tests; the format to agree with the transform team |
| Approve a whole framework | API (batch verdicts or a record target, one publish), Records tab action | ~200-350 lines across server and web |
| Locator that splits by heading (WVU multi-program tabs, CCSF siblings) | `engine.py` `locate` + `v2engine` equivalence note + the rule pane's description | ~80-120 lines |
| Top-level-only selection and a block separator in item text | `engine.py` | ~30-60 lines, behind rule options |
| xtra-cli: a CompetencyFramework class and `ceasn:name` / `ceasn:competencyText` extractors (list value) | `xtra-cli` main, its own PR, transform team review | outside the Studio; without it nothing scores |

---

## Surprises

1. **xtra-cli extracts no competencies at all.** Discovery finds the list and its items, then keeps only the lead-in
   (`discover_page.py:150-155`); extract reads Course only (`extract.py:70`); the `ceasn` extractor folder is a
   placeholder. Record ids like `<stem>--competency` appear only in a scorer test.
2. **`properties sync` from the sheet is broken for every class since the tabs were renamed**, and the tests don't
   notice because they build a workbook with the old names.
3. **An SME's ✕ on a list item doesn't change the golden data** unless the list is a list of objects
   (`golden_answers.py:166-172`). For competencies, where removing a non-outcome line is the main correction, this is
   the first thing to fix.
4. **The scorer already does what competency scoring needs**, as long as competencies stay a list on the framework:
   similarity pairing inside a record gives competency recall, precision and partial text. Splitting them into
   separate records for scoring would make every one-character difference a miss plus an extra, and, until #554, a
   single missed competency would shift every later one.
5. **xtra-cli's older golden-set schema already chose the export shape**: one Competency per record, the framework
   holding only its heading, relations as separate Link records (`record.schema.json:5`, `:528-550`; `build.py:127-128`).
6. **AVC's Program Outcomes accordion has the id `accordion-recommendedsequence`**, and the list's own `<h3>` repeats
   the program name ("Administration of Justice AA"), so Name can be read inside the block, not only from the page
   header.
7. **The review already keys list items by their text** (`review.py:543-561`), so the "hash of the text" identifier
   behaves exactly like today's item verdicts: change the text and it's a new item.
8. **`generated_id` keeps dots and dashes** (`competencyframework-accountancy-m.acc.`), which differs from the
   normalization Eric described; and the `discover_rules.py` table that says a competency list "is published against
   that credential" isn't read by any code.
