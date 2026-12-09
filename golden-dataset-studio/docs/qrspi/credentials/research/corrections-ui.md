# Research: how an SME corrects what the rules got wrong (Credential, and every class after it)

Written 2026-12-07 for the Credential QRSPI. Read-only research: no code changed and no Studio server was run. It
covers what the Studio offers today for corrections, the kinds of correction Credential will need, a typed editor
for each kind of value, and three design options.

**Background for a new reader.**

- **The Golden Dataset Studio** is the labelling tool. An SME (Jared Diener at Credential Engine, not a developer)
  reviews what rules pulled out of college catalog pages. He approves or corrects each value, and that produces a
  golden dataset per CTDL class.
- **Rules come in three kinds:**
  - a **page rule** decides "this page holds a Credential";
  - a **record locator** picks the chunk of the page for each credential;
  - **property rules** read the values inside that chunk.
- **Credential is the third class,** after Course and LearningProgram. Its Phase 1 properties are External
  Identifier, Name, Credential Type, Description, Life Cycle Status Type, Language, In Catalog and Subject Webpage.
- **Credential Type is one of 48 CTDL classes.** The tree is in [`ctdl.md`](ctdl.md) §1. It falls back to the most
  generic subtype the page's words support, is never blank and never plain `ceterms:Credential`, and is decided from
  the credential's name only.
- **One page can hold several credentials and a LearningProgram record.** Each has its own record locator.

**The question (Eric).** When a rule goes wrong, Jared must be able to fix it conveniently. Take a value labelled
*Badge* when it is really a *Master of Accountancy*: he should pick the right class from a list and propose it. Typed
properties deserve typed editors. Free text plus a comment must always stay available. Later properties
(prerequisites) will need AND/OR logic.

**Evidence used.**

- The code under `src/golden_datasets/` and `web/src/` (line references below).
- This folder's sweep of all six catalogs: [`inventory.md`](inventory.md), `pages.csv` and [`tables.md`](tables.md).
- Every human annotation written so far, read from the local cache of the live root
  (`~/.cache/golden-datasets/8abf1653948e362f/*/*/annotations.jsonl`). This shows what Jared actually does today when
  a value is wrong.

---

## 0. The answer in brief

1. **Today the only structured correction is "select the right text on the page".** Everything else goes in a
   free-text note. Jared has marked 101 values wrong. Only **7** carry a structured answer. For **37** he typed the
   right value into the note ("The value for ceterms:inLanguage should be "Spanish."", "The correct value is: ECEG5990V
   (without a space…)"). **29** say the value belongs to *another property*, such as In Catalog rather than Subject
   Webpage. Nothing reads those notes as data, so his Spanish correction was published as no golden value at all
   (§1.6).
2. **Credential makes this worse.** Its key value, Credential Type, is a CTDL class id that **never appears on the
   page**. Selecting "M.Acc." can't express `ceterms:MasterDegree`. About **330 of the 1,451** program pages that name
   an award use a form whose class is a judgement call (B.B.A., Pharm.D., "Graduate Certificate", "Certificate of
   Proficiency", Marshall's 50 "Graduate Degree" pages).
3. **The largest Credential correction will not be about a value at all.** It will be "this page is not a
   credential". About **570 of the 2,025** program pages are minors, emphases, concentrations or tracks (Marshall 268,
   UALR 120, WVU 178 under `/minors/`). Those are LearningPrograms but not credentials. A page rule copied from
   LearningProgram claims every one of them.
4. **Recommendation: Option A (typed ✕), with record actions in the page viewer** (§4).
   - ✕ keeps its place.
   - Its expansion shows an editor for the property's type: a tree picker for Credential Type, chips for a
     vocabulary, a URL box with one-click choices, or a span selection for text.
   - The existing "Why wrong?" flags become a short list of reasons, chosen per rule kind.
   - The note stays.
   - Record-level fixes live where the record is drawn, on the page: not a credential, split, merge, grow or shrink
     the box, and add a missed credential.
   - Only two new visible pieces are needed: the picker and a handful of reason flags. Everything else reuses the
     highlight bar, the ✕ expansion and the record boxes the Studio already draws.

---

## 1. What the Studio offers today

### 1.1 The annotation log is the only write path

People only ever append to the log `<catalog>/golden-dataset-studio/annotations.jsonl`. An edit is a new event whose
`supersedes` names the old one (`src/golden_datasets/log.py:1-8`).

| Piece | Allowed values | Where |
|---|---|---|
| Event types | `verdict`, `comment`, `approve`, `reopen`, `reset` | `log.py:20` |
| Verdicts | `correct`, `wrong`, `missing`, `question` (a question only the institution can answer) | `log.py:21` |
| Targets | `match` (one value), `occurrence` (one record the locator found), `page` (one page a page rule claimed), `rule`, `ruleset` | `log.py:22` |
| `missing` | only on `occurrence` (a record the locator missed), `page` (a page the page rule missed) and a list's items | `log.py:120-124` |
| Topics, for comments on a whole rule | `new-rule`, `approach`, `question-rule`, `other` | `log.py:24` |
| `reasons` on a ✕ | **one** value: `not_on_page` | `log.py:28`, `web/src/rules/claims.ts:23-25` |
| `expected` (the right answer) | `{text, css_path, char_start, char_end, segments[{…, polarity in/out}], objects[]}` | `query.py:33-36`, `log.py:31` |
| `anchor` on a comment | `{css_path, char_start, char_end, text}`, the page text the comment is pinned to | `log.py:142-145` |

The server fills in the target (rule version seen, record, page and value seen), validates the event and appends it
(`server/routes_review.py:910` `add_annotation`). It refuses to approve a rule that still has open ✕ or missing rows
(`routes_review.py:1057`).

### 1.2 What a reviewer can do, per rule kind

| Rule kind | ✓ | ✕ | What a ✕ can carry | "Missed" |
|---|---|---|---|---|
| **Page rule** (one row per page) | the page belongs | it doesn't | an optional selection "that shows why", plus a note (`web/src/rules/parts.tsx:172-177`) | **Add a page this rule missed**: search the crawl's pages and pick one (`MissedPanel.tsx:26`) |
| **Record locator** (one row per record) | the record is right | it's wrong | the same: an optional selection and a note | **Add a course this rule missed**: click the block on the page (`MissedPanel.tsx:12`) |
| **Property, one value** | the value is right | it's wrong | **the right text, selected on the page**, in one or more pieces (✓ In answer / ✕ Not in answer); the **Not on the page** flag; a note | – |
| **Property, list** | per item | per item | the same per item | **+ Add** an item by selecting it |
| **Property, list of objects** (Estimated Duration) | per object | per object | the selection labelled by field name (`description`, `timeRequired`) in the highlight bar (`answerBar.tsx:24-34`) | **+ Add a duration** |

Keys (`web/src/rules/logic.ts:512-521`):

| Key | Action |
|---|---|
| `Tab` / `Shift+Tab` | next / previous row |
| `1` or `A` | ✓ |
| `2` or `W` | ✕ |
| `3` or `C` | comment |
| `H` | select text |
| `Enter` | save |
| `Esc` | cancel |

### 1.3 The page viewer

The right pane shows the saved page. On it:

- the found value is highlighted;
- found records are boxes with a border and a transparent fill, and the current one is filled (sme-fixes §3);
- the answer's pieces are outlined: green for `in`, red dashed for `out`;
- pinned comments show as numbered bubbles.

Selecting text pops the **highlight bar** above the selection (`web/src/pagepane/HighlightBar.tsx`). It holds **💬**
(a comment pinned to this text), **✓ In answer** and **✕ Not in answer**. For a list of objects it holds the field
names instead. The ✕ expansion, with "Select the right text on the page →", the **Why wrong?** box ("Not on the
page") and the note, is drawn in `sme-fixes/screens/07-why-wrong.png`. The bar itself is in
`sme-fixes/screens/01-highlight-bar.png`.

### 1.4 What a correction becomes

A verdict on a value immediately rewrites that page's file in the latest golden dataset
(`routes_review.py:1089-1110` `_publish_after`, `_publish_page`). What gets published is decided in
`golden_answers.py:1-17`:

1. **The reviewer's answer.** A ✕ with an expected value publishes the `in` pieces joined in page order, minus the
   `out` pieces, as `approval: human` (`golden_answers.py:72-96`).
2. **Absent.** A ✕ with reason `not_on_page`, a ✓ on "nothing found", or a ✓ on a rule's "not on the page" claim
   publishes `{"value": null, "absent": true}`.
3. **Otherwise the rule's value.**

**A typed value is already almost possible on the server.** When there is no `out` piece, `answer_text` takes
`expected.text` as it is (`golden_answers.py:89-92`), and `_location` returns `None` when no piece has a `css_path`
(`:121-125`). So an event with `expected: {"text": "ceterms:MasterDegree"}` would publish that class id today. The
gap is the UI: no screen can create such an event. The AI-run report is the one exception. Its ✓ saves the value
Claude worked out (`inferred.json`) as the expected value of an open ✕ (`web/src/agent/Report.tsx:543`,
`loop.py:537`).

### 1.5 How corrections reach the rules

| Path | What it carries |
|---|---|
| **Copy prompt / AI run** (`prompt.py:1-10`, `:240` `_open_lines`; `loop.py:963` `rule_annotations`) | Each rule's open ✕ and comments as tables, the values marked ✓ (which must not change), and questions for the institution listed apart. Claude rewrites the rule and publishes a new ruleset version. |
| **Carry-forward** (`review.py:1-20`) | Old verdicts re-apply to the new version's values: *fixed* when a ✕ row now equals the expected text, *still wrong* when it doesn't, *changed since correct* when a ✓ value moved. |
| **Findings** (`findings.py:1-15`, Evals tab) | Per class and property, across catalogs: Seth's diagnosis (code, title, kind `mismatch`/`missing`, whose error `silver`/`extractor`/`baseline`/`normalization`, cause, fix, assessment), linked to groups of mismatches. Written by people, not derived from annotations. |
| **Rule comments** (`Discussion.tsx`) | Topic `new-rule` / `approach` / `question-rule` / `other` on a rule or the ruleset. |

**Nothing between a note and a rule fix is structured.** Claude reads Jared's note and must guess two things:

- what he meant: is it a value, a different property, or a formatting fix?
- whether it applies to one row or to every row like it.

### 1.6 What Jared actually does when a value is wrong

All human verdicts in the six catalogs' logs (AI comments excluded):

| | Count |
|---|---|
| ✓ on values / records / pages | 4,639 / 1,383 / 335 |
| ✕ on values | **101** |
| … with a structured answer (`expected`) | **7** |
| … with a note | 87 |
| ✕ on pages / questions on pages | 34 / 38 |

The 101 ✕ notes on values, read one by one:

| What the note says | Count | Real example |
|---|---|---|
| **The right value, typed in the note** | 37 | CCSF SPAN22A Language: "The description for this course says that it is taught in Spanish. Thus, the value for ceterms:inLanguage should be "Spanish."" · UALR: "The correct value is: ECEG5990V (without a space…)" · Marshall: "The value for this property is 5." |
| **The value belongs to another property** | 29 | 19 × "When a resource is in a clearly defined catalog, use ceterms:inCatalog instead of ceterms:subjectWebpage" (the same sentence pasted on row after row). "Prerequisite should be a separate property." "The values for credit hours go in the subsidiary properties for Value Profile". |
| **Span too small or badly shaped** | 6 | UARK: "This value only captures the first paragraph of the description. The next paragraph should be included." |
| Other (a rule to follow, a URL fallback, a question) | 15 | UARK: "If the resource does not have a defined identifier on the page, use the unique identifier from the page URL. For this course, the value would be: 109497" |
| No note | 14 | |

The SPAN22A case shows the cost. Jared's ✕ has `expected: null`, so nothing could be published from it: the row
published no golden value until the rule changed. A later rule version read "Spanish", and his ✓ on it
(`an-74717d7ccc60`) superseded the ✕. That only worked because the value happened to be fixable by a rule within
minutes.

**Three lessons for the design:**

1. Jared already thinks in typed values ("5", "Spanish", "TRUE", a URL), and he types them into a note because
   nothing else accepts them.
2. "Wrong property" is a correction in its own right, and he needs to say it once, not on 19 rows.
3. He writes the *rule* ("if there is no identifier on the page, use the one in the URL"), not only the value. The
   UI should let him say "this applies to every row like this one".

---

## 2. A taxonomy of corrections

Each kind below is general to any class, with what it looks like for Credential. "How often" uses the sweep's counts
(`inventory.md`, `tables.md`, `pages.csv`). "Must record" is the structured part. A free-text note is always allowed
on top and is never required unless the reason is "Other".

| # | Kind | Credential example | How often (evidence) | The SME needs to say | The system must record | Feeds which fix |
|---|---|---|---|---|---|---|
| **C1** | **Wrong value** | Name "Accountancy" when the page title is "Accountancy, M.Acc." | Common for text properties. 37 of 101 ✕ notes. | The right value | `expected.value` (typed) + optional `expected.segments` (evidence on the page) | the property rule |
| **C2** | **Wrong subtype: wrong branch** | *Digital Badge* for "Master of Accountancy" | Uncommon if Credential Type is read from the name, but it is the costliest mistake | The right class | `expected.value = ceterms:MasterDegree`; the reason `wrong_class_value` | the map from award words to classes, or the regex |
| **C3** | **Subtype too generic / too specific** | *Degree* for "B.S." (should be Bachelor of Science Degree); *Proficiency Certificate* for UALR "Certificate of Proficiency" (a false friend: the CTDL class means "skills assessed without regard for how learned"; by the name-only rule it is plain *Certificate*) | **The main Credential Type correction.** About 330 of the 1,451 award-naming program pages use a form whose class is a judgement call: Marshall "Graduate Degree" 50, "Graduate Certificate" 51 (Marshall + UALR; the Registry types UALR's as Post-Baccalaureate), "Certificate of Proficiency" 31, B.B.A. 24, Pharm.D. 14, M.B.A. 12, the B.S.x family (B.S.B., B.S.J., B.S.Agr., B.S.E.E., …) about 30, CCSF "Certificate of Accomplishment/Competency" 49 | "One level up" or "one level down", or a different sibling | `expected.value` + the reason `too_generic` or `too_specific` (derivable from the tree, so not a separate click) | the map; the AI-run prompt's fallback guidance |
| **C4** | **Value missing** (the rule found nothing, and the page has it) | No Credential Type on a WVU minor or certificate page named by field only ("The Principalship") | WVU: 234 of 605 program pages have no award form in the name. For 43 under a certificate folder, the subtype is only in the URL. | The value, and **where it comes from**: page text, URL, breadcrumb, or nowhere | `expected.value` + `expected.source` (`page` with segments \| `url` \| `inferred`) | the property rule (a URL rule is a different rule type) |
| **C5** | **Wrong span / record boundary** | The locator box takes the whole department page, which holds an M.A. and an M.F.A.; a Description stops after the first paragraph | Description: 6 of the 101 notes ("only the first paragraph"). Boundaries matter on multi-credential pages (C6). | "This box should be the parent / child / next element", or "these pieces" | Locator: `expected.segments` as element paths, `reason: boundary_too_big/too_small`. Value: `in`/`out` segments (exist today). | the record locator (`scope`, `repeat`) or the property's selector |
| **C6a** | **Two credentials merged into one record** | "Neuroscience, M.S., Ph.D." gives one record; WVU's English department page has M.A. English, M.A. Professional Writing and M.F.A. Creative Writing as tabs | Real shapes on about 50 pages: WVU 26 department pages with a tab per degree and about 12 "X, M.S., Ph.D." names; UALR combined awards ("Philosophy, B.A. and J.D."); Marshall "Dual Degree: M.D. and M.S."; AVC Respiratory Care A.S. + B.S. The sweep's 256 multi-credential pages include repeated headings (noise). | "This is N credentials"; then each one's chunk, or, when they share a chunk, just its name and type | `verdict: wrong` on the occurrence, `reason: merged`, `expected.records[]` (each: name text, type, optional segments) | the locator needs a `repeat`, or one record per award form in the name |
| **C6b** | **One credential split into two records** | The locator repeats on `h2`, so "Plan of Study – M.S." and "Program Requirements – M.S." become two records | Expected wherever a `repeat` is added: program pages repeat their own award in several headings | "These records are the same credential" | `reason: duplicate_of` + the other occurrence key | the locator's `repeat` / `repeat_filter` |
| **C7** | **Not a credential** (the page or chunk was wrongly claimed) | "Accounting Minor", "Area of Emphasis", "Track"; "Licensure" programs; a third-party exam the course prepares for (CompTIA A+); a Dean's List e-badge; a definitions page ("Associate Degree and Certificate Requirements") | **The largest Credential correction by volume.** About 570 of 2,025 program pages are minors, emphases, concentrations or tracks (Marshall 268, UALR 120, WVU 178 under `/minors/`, CCSF 5). Both catalogs that say so put these on the transcript, not the diploma (`inventory.md` §3.3). | Not a credential, and **what it is instead** (a pick list) | `verdict: wrong` on the page or occurrence, `reason: not_credential`, `kind_instead ∈ {minor, emphasis, concentration, track, option, third_party, mention, definition_page, other}` | the page rule (`forbids`, URL exclusions) or the locator's `repeat_filter`; one reason typically fixes hundreds of rows at once |
| **C8** | **Credential missed entirely** (no rule claimed the page or chunk) | UARK's 33 course pages that are certificates; AVC EMT "certificate of completion"; the 4 WVU minors with no `sc_courselist`; CCSF Motorcycle Technician A.S. (saved almost empty) | 165 non-program candidate pages, of which roughly 60 are credentials with no program page (UARK 33, AVC about 15 course pages, CCSF about 6). The rest repeat a credential that already has its own page. | "There's a credential here": the page, its chunk, name and type | `verdict: missing` on page (exists) / occurrence (exists) + **typed fields** of the new record (`expected.records[]`) | the page rule or locator. The "UI hides what its filters drop" problem (answers pass 2, ask 4) is how this gets *found*; this doc covers only how it is *recorded*. |
| **C9** | **Wrong class** | A page labelled Credential that is only a LearningProgram (a minor: C7 with `kind_instead: minor`); a UARK course page that is also a Credential (C8) | Same population as C7 and C8. Under answers-pass2 Q6, an award page gets **both** labels, so "wrong class" is nearly always "remove one of the two" or "add the other". | Which classes this chunk is | Expressed as C7 or C8 on the right class's rule. `class_instead` is kept only for the rare true swap (a Course page that is a Credential and not a Course). | the page rules of both classes |
| **C10** | **Value should be inferred / a default** | Language "English" when nothing is printed; Life Cycle "Active"; In Catalog = the catalog home | Language and Life Cycle are almost never printed. A grep of all six crawls found 3 pages with a status-like phrase, all false hits ("the student will be discontinued"); UALR's Reading Ph.D. "not currently accepting" is the one real one. LearningProgram decided "no default Active: a value only where the page states it" (UALR lifecycle rule, `why`, Ask 8). | "Use the default" or "derive it from X" | `expected.value` + `expected.source = inferred` + `basis` ∈ {`default`, `url`, `other_property`} | constant / source_url rules (`model.py:85-87`) or the scorer's "implied" handling (commit a2c504d) |
| **C11** | **Property not printed** | No description on a CCSF certificate page | Exists today: `not_on_page` (sme-fixes §6) | "Not on the page" | `reasons: [not_on_page]` (exists) | `absent_if` on the rule |
| **C12** | **Value belongs to another property** (new; found in Jared's notes) | The page URL put in Subject Webpage when it belongs in In Catalog; "Prerequisite:" text inside Description | 29 of 101 ✕ notes | Which property it belongs to | `reason: wrong_property`, `moved_to: <ctdl property>` | both properties' rules. It can also publish the value under the right property as a golden value. |
| **C13** | **Right words, wrong form** (normalization) | "ECEG 5990V" → "ECEG5990V"; "Three" → 3; lost paragraph breaks | A few notes. For Credential: External Identifier normalisation, `{type}-{normalized name}`. | The normalised value | `expected.value` + `reason: format` | transforms on the rule, or the scorer's normalisation (whose error = `normalization`) |
| **C14** | **Unclear / needs a decision** (new) | Is "Social Service and Attendance, Certificate/Licensure" a Certificate or a License? Is Marshall's Dean's List e-badge a credential (open item 2b)? | Rare, but answers-pass2 Q4 names it as a gap: "the UI has no place today to surface unclear" | "I don't know", or "a person must decide this" | `verdict: question` with `asks: credential_engine` (today `question` means "for the institution"), with or without a tentative value | nothing; it goes to a decision list |

**Two scopes, for every kind.** Jared's 19 pasted In Catalog notes show that a correction often applies to *every row
like this one*. Each correction should record `scope ∈ {row, rule}`. A `rule`-scoped correction is published like
today's rule comment (topic `approach`), with this row attached as its example. The prompt then gets one instruction
instead of 19 copies.

---

## 3. Typed editors

### 3.1 Principles

1. **The editor follows the property's value type,** which is already in the properties sheet (`Value Type`,
   `Controlled Vocabulary` and `Multiple Values` in `credential-properties-2026-12-07.csv`). No per-class UI code: a
   new class with a vocabulary property gets chips for free.
2. **Typing a value and pointing at the page are two separate things.** A typed property has a **value** (the class
   id, the vocabulary term, the number) and optional **evidence** (the words on the page that justify it). Selecting
   "M.Acc." on the page sets the evidence and *suggests* a value. It never makes the words themselves the value.
3. **Every editor has "Other…" and a note.** "Other…" accepts free text and makes the note required. The free text is
   kept as `expected.value_text` and flagged for review. This honours "free text plus a comment must always remain
   available".
4. **No new panel.** Editors open inside today's ✕ expansion (left) or in today's highlight bar (page). Borders, not
   fills. Every control has a tooltip.

### 3.2 Where each editor lives

| Value type | Credential properties | Editor | Lives in | Keys |
|---|---|---|---|---|
| CTDL class from a tree | Credential Type | **Tree picker** (§3.3) | ✕ expansion; opened from the bar by selecting award words | `2`, then type to filter, `↑↓`, `←` parent, `→` children, `Enter` |
| Controlled vocabulary, single | Life Cycle Status Type | **Chips** (§3.4) | ✕ expansion | `2`, then the chip's first letter, `Enter` |
| Language, multiple | Language | **Language combobox** (§3.5) | ✕ expansion | `2`, type a name, `Enter` adds, `Backspace` removes |
| URL | In Catalog, Subject Webpage | **URL box with one-click choices** (§3.6) | ✕ expansion | `2`, `↑↓` through the choices, `Enter` |
| Text from the page | Name, Description | **Span select** (today's ✓ In answer / ✕ Not in answer) + whole-block and paragraph helpers (§3.7) | page bar | `H`, drag, `Enter` |
| Identifier | External Identifier | Span select, **plus** "from URL" and "generated" choices (§3.7) | page bar + ✕ expansion | as above |
| Record chunk | the record locator | **Record box actions** (§3.8) | page viewer, on the box | `Alt+↑` / `Alt+↓` grow / shrink, `S` split, `N` not a credential |
| Number + unit (later: Credit Value) | – | **Number + unit** (§3.9) | ✕ expansion | `2`, type `3` or `3-6`, `Tab` to the unit |
| Boolean (Is Non-Credit) | – | **Three-way switch** True / False / Not stated (§3.9) | ✕ expansion | `2`, then `T` / `F` / `N` |
| Condition (later: prerequisites) | – | **Logic builder** (§3.10) | ✕ expansion + page bar | §3.10 |

### 3.3 Credential Type: the tree picker

**What it must do.** Show the CTDL tree so Jared sees how generic his choice is, filter as he types, and suggest
from the award words printed on the page. It must also make "one level up" and "one level down" a single key,
because C3 is the common case.

**On ✕ for Credential Type** (or `2`), the expansion opens with the search box focused:

```
 ACCT-MACC  ┌ CREDENTIAL TYPE ──────────────────────────────────┐  ✓  [✕]  💬
            │ Digital Badge                                       │
            └─────────────────────────────────────────────────────┘
            ┌─────────────────────────────────────────────────────────┐
            │ From the name  "Accountancy, M.Acc."                     │
            │   M.Acc. → no Master of Accountancy class in CTDL        │
            │   ▸ Master's Degree                    suggested    ⏎    │
            ├─────────────────────────────────────────────────────────┤
            │ 🔍 mast_                                                 │
            │   Degree                                                 │
            │   └ Master's Degree                     ◀ suggested      │
            │      ├ Master of Arts Degree            unstable         │
            │      └ Master of Science Degree         unstable         │
            │   Certificate                                            │
            │   └ Work-Based Learning Certificate                      │
            │      └ Master Trade Certificate                          │
            │                                    ← parent  → children  │
            ├─────────────────────────────────────────────────────────┤
            │ Why wrong?  ( ) wrong branch  (•) too generic/specific   │
            │             [ ] Not on the page  [ ] Unclear: ask       │
            │ Note for whoever fixes the rule (optional) ____________  │
            │ ( ) only this row   ( ) every row like this              │
            │                 [ Save · Master's Degree  ⏎ ]  Cancel    │
            └─────────────────────────────────────────────────────────┘
```

- **The suggestion** comes from the award form in the record's name, using the same lexicon as the sweep
  (`scripts/awards_lexicon.csv`) mapped to a class. It shows the *words* it read ("M.Acc."), so Jared can see why it
  was suggested. With no award form in the name, the suggestion line says so: "No award named; the URL says
  `/certificates/`".
- **The tree** shows only the branches that match the filter, with their ancestors, so "mast" shows *Master's
  Degree* under *Degree* and *Master Trade Certificate* under its certificate branch. That keeps a false friend from
  being picked by name alone.
- **The current value** (*Digital Badge*) is struck through in the value box above.
- **Tooltips:** hovering a class shows its CTDL definition (`ctdl.md` §1) and its status ("unstable: still published
  and used in the Registry").
- **`←` / `→`** move up to the parent or down into the children. "Too generic" / "too specific" is then derived by
  comparing the chosen class with the rule's value in the tree, so Jared never ticks it himself. The radio is
  pre-set and only shown so he can change it.
- **Plain `Credential` is never offered,** and blank isn't either: Q4 says "never blank, never plain Credential".
  The *Unclear: ask* flag (C14) is the way out when he can't decide.
- **From the page.** Selecting the award words in the page viewer ("M.Acc.") shows a bar button **Type from these
  words**. It opens the same picker with that selection as the evidence and its suggestion on top.
- **What is saved:**

  ```json
  {"type": "verdict", "verdict": "wrong",
   "target": {"kind": "match", "rule_id": "credential-type", "occurrence_key": "…"},
   "expected": {"value": "ceterms:MasterDegree",
                "segments": [{"text": "M.Acc.", "css_path": "…", "char_start": 13, "char_end": 19}]},
   "reasons": ["too_generic"], "scope": "row", "note": null}
  ```

  The golden value is `ceterms:MasterDegree`, and its location is the evidence. Scoring compares class ids. A scorer
  *could* later count "a parent of the right class" as partial, since the tree makes that measurable. That is a
  separate decision for Evals.

### 3.4 Controlled vocabulary: chips

Life Cycle Status Type has six terms. A list would hide them, so the expansion shows all six as bordered chips:

```
  LIFE CYCLE STATUS  (nothing found · the rule made no claim)        ✓ [✕] 💬
  ┌──────────────────────────────────────────────────────────────────────┐
  │ [Active] [Ceased] [Ceasing] [Developing] [Suspended] [Teach Out]      │
  │  Evidence: "is not currently accepting new applicants"   (selected)   │
  │  Why wrong?  [ ] Not on the page   [ ] Use the default (Active)       │
  │                                        [ Save · Suspended ⏎ ] Cancel  │
  └──────────────────────────────────────────────────────────────────────┘
```

- **Typing a term's first letter** picks it. "Ceased" and "Ceasing" share a letter, so a second `C` cycles between
  them.
- **Tooltips** give each term's CTDL definition.
- **"Use the default"** records C10 (`source: inferred, basis: default`). It is shown only where the class's rules
  allow a default, so for Credential it follows the LearningProgram decision (Ask 8: no default `Active`).

### 3.5 Language

This is a combobox over language names, with English and Spanish listed first (the only two the catalogs name). It
is multi-valued, because the sheet says "Multiple". Each chosen language is a bordered chip with an ×. The evidence
is a selection on the page ("Course taught in Spanish"). This is exactly the SPAN22A correction from §1.6, made as
data instead of a note.

### 3.6 URL properties

```
  IN CATALOG                                                        ✓ [✕] 💬
  ┌──────────────────────────────────────────────────────────────────────┐
  │ ( ) This page    https://catalog.ualr.edu/preview_program.php?…       │
  │ (•) Catalog home https://catalog.ualr.edu/index.php?catoid=43         │
  │ ( ) Other…       https://______________________                       │
  │ [ ] This value belongs to: [Subject Webpage ▾]   (wrong property)     │
  │                                    [ Save ⏎ ] Cancel                   │
  └──────────────────────────────────────────────────────────────────────┘
```

- **The choices** come from the row itself: the page URL, the catalog home from the catalog's settings, and links in
  the record's chunk.
- **"Other…"** checks that the text is an `https://` URL.
- **"This value belongs to"** is C12, the In Catalog vs Subject Webpage correction Jared wrote out 19 times.

### 3.7 Text values: span select, made a little faster

The highlight bar stays as it is (💬 · ✓ In answer · ✕ Not in answer). Two helpers cover the "only the first
paragraph" notes:

- **Whole block.** A selection inside one block offers *Extend to the whole block*, the nearest `p`/`div`/`section`.
  This follows the "keep full text blocks" rule.
- **Add the next paragraph.** After a piece is added, a small `+¶` adds the following sibling block as another `in`
  piece.

External Identifier adds two choices in the expansion, *From the URL* (`?poid=1234`, `/course/109497`) and *Generated
from the name*. These cover the UARK notes ("use the unique identifier from the page URL").

### 3.8 Record boundaries, merges, splits and missing records: on the page

Records are already boxes on the page (border, transparent fill; the current one filled). The corrections belong on
those boxes, not in the left list. A small handle row appears **on the selected box's top border**, so it only shows
while working on a record:

```
  ┌ page ───────────────────────────────────────────────────────────────┐
  │  English  (department page)                                          │
  │ ┌─[ M.A. in English ]─────── ↑ grow  ↓ shrink  ✂ split  ⊘ not a credential ┐
  │ │  Master of Arts in English  …program requirements…                 │ │
  │ │ ┌─[ + M.A. in Professional Writing and Editing ]─ (dashed: proposed) │ │
  │ │ │  …                                                               │ │
  │ │ └──────────────────────────────────────────────────────────────────┘ │
  │ │ ┌─[ + M.F.A. in Creative Writing ]─ (dashed: proposed) ─────────────┐ │
  │ │ └──────────────────────────────────────────────────────────────────┘ │
  │ └────────────────────────────────────────────────────────────────────┘ │
  └──────────────────────────────────────────────────────────────────────┘
```

| Action | What it does | What is saved |
|---|---|---|
| **↑ grow / ↓ shrink** (`Alt+↑` / `Alt+↓`) | Moves the box to the parent or first child element, the way a locator thinks: elements, not pixels | `verdict: wrong` on the occurrence, `reason: boundary_too_small/too_big`, `expected.segments` = the element's path |
| **✂ split** (`S`) | Turns the box into a list. Jared then selects each credential's heading or tab on the page, and each selection becomes a dashed proposed box with a name and a type picker. When the credentials share one chunk ("Neuroscience, M.S., Ph.D."), he just adds the names and types. | `reason: merged`, `expected.records: [{name: {text, segment}, type: "ceterms:…", segments?}]` |
| **Same as…** (from the second box's menu) | Marks two boxes as one credential (C6b) | `reason: duplicate_of`, `other: <occurrence key>` |
| **⊘ not a credential** (`N`) | A short pick list: Minor · Emphasis · Concentration · Track · Option · Prepares for a third-party credential · Only mentions a credential · Defines award types · Other… | `reason: not_credential`, `kind_instead` |
| **+ Add a credential this rule missed** (exists as "Add a course this rule missed") | Selecting text on a page with no box offers *New credential here*. It creates a dashed box with a name taken from the selection and the type picker. | `verdict: missing` (exists) + `expected.records[0]` with typed fields |

**⊘ works on a page row too** (the page rule), with the same pick list. That is where the ~570 minors and emphases
get rejected. Because one reason covers a whole pattern, the ✕ offers *every row like this*. The page rule's next
version then gets one instruction ("forbid `/minors/`, names ending in Minor, Emphasis, Track") instead of 570 ✕.

### 3.9 Numbers and booleans (later classes and properties)

```
  CREDIT VALUE  [ 3 ]–[   ]  [credit hours ▾]   "Three" → 3     ✓ [✕] 💬
  IS NON-CREDIT  ( True ) ( False ) (•Not stated)                ✓ [✕] 💬
```

- **Numbers.** A range is two boxes, filled in from typing `3-6`. Words become numbers ("Three" → 3) with the
  conversion shown, the way Jared's "the value is "three"" note asked for. The unit list is the CTDL credit unit
  vocabulary.
- **Booleans.** *Not stated* is a third state, not False. It records `absent`.

### 3.10 Conditions: a logic builder for prerequisites (sketch)

A prerequisite like "Completion of ATH 100 and completion of or concurrent enrollment in ATH 103" is a tree, not a
string. Per the "keep full text blocks" decision, the **description keeps the whole sentence**. The builder corrects
the *structured* part: the target learning opportunities and how they combine.

```
  PREREQUISITE: TARGETS                                          ✓ [✕] 💬
  ┌──────────────────────────────────────────────────────────────────────┐
  │ ALL of  ▾                                                             │
  │ ├ [ATH 100]                         ← from page        ×              │
  │ └ ANY of  ▾                                                           │
  │    ├ [ATH 103]  completed           ← from page        ×              │
  │    └ [ATH 103]  concurrent          ← from page        ×              │
  │ + course   + ALL group   + ANY group   + free condition…              │
  │ Reads: ATH 100 and (ATH 103 completed or ATH 103 concurrent)          │
  │                                         [ Save ⏎ ] Cancel             │
  └──────────────────────────────────────────────────────────────────────┘
```

- **Leaves** are course codes taken by selecting them on the page (the bar gets **Add as prerequisite**). They are
  bordered chips, and each can carry a qualifier (completed / concurrent / minimum grade).
- **Groups** are ALL or ANY. Clicking `▾` toggles between them. `&` and `|` wrap the focused item in a new group.
- **The "Reads:" line** says the expression back in words, so Jared checks the meaning rather than the tree.
- **A free condition** ("consent of instructor") is a text leaf, so nothing forces an awkward fit.
- **What is saved:** `expected.value = {"op":"and","items":[{"course":"ATH 100"},{"op":"or","items":[…]}]}`, with each
  leaf's segment.

This is the one editor that is clearly new UI. It should wait until a prerequisite property is actually in scope.

### 3.11 "Propose a correction" vs "approve"

| Action | Who | Effect |
|---|---|---|
| **✓** on a value | anyone | An SME's ✓ makes the rule's value a golden value. An engineer's ✓ is "engineer-checked, waiting for an expert" (today, `review.py:16-20`). |
| **✕ + typed value** | SME | **A correction.** The SME's value is the golden value now (`approval: human`), and the row stays ✕ against the rule until a rule version produces that value (it then shows *fixed*). This is today's behaviour, with a typed value in place of selected text. |
| **✕ + typed value** | engineer or Claude | **A proposal.** It is shown on the row as "Proposed: Master's Degree (Claude, AI run Dec 9)" with the expert's **Confirm** button, the same pattern as today's engineer-check Confirm and the AI report's ✓ that saves an inferred value. The value is not golden until an SME confirms it. |
| **Approve rule** | SME | Publishes every value the rule found to the silver (rule-matched) dataset. It is blocked while any row is open ✕ (`routes_review.py:1057`). |

So for Jared "propose" and "correct" are the same act. The word "propose" fits what Claude does in the exhaustive
labelling pass (answers-pass2 Q5: Claude labels every credential, then SME approval). Claude's labels arrive as
proposals, each with its evidence and an *unclear* flag when it couldn't decide, and Jared confirms or changes them.
That also answers the Q4 gap: "unclear" becomes a filter ("Annotated by: Claude · unclear") rather than a new screen.

---

## 4. Three design options

All three keep today's layout: rules on the left, rows in the middle, the page on the right, the key strip at the
bottom. They differ in where a correction starts and how much structure it asks for.

### Option A: Typed ✕ (recommended)

**Idea.** ✕ stays the entry point. Its expansion swaps "Select the right text on the page →" for the property's
typed editor (§3), and "Why wrong?" grows from one flag to a few reasons chosen by rule kind. Record-level
corrections live on the record boxes in the page viewer (§3.8).

```
 ┌ rules ─────────┐┌ rows ─────────────────────────────────────┐┌ page ──────────────────────┐
 │ PAGE RULES     ││ ACCT-MACC                                  ││ Accountancy, M.Acc.          │
 │  Credential pg ││ ┌ CREDENTIAL TYPE ───────────┐ ✓ [✕] 💬    ││ ┌─[ record ]── ↑ ↓ ✂ ⊘ ─────┐│
 │ RECORD LOCATOR ││ │ ~~Digital Badge~~           │             ││ │ Master of Accountancy      ││
 │  One per page  ││ └─────────────────────────────┘             ││ │ ⟦M.Acc.⟧ ← evidence         ││
 │ PHASE 1        ││ ┌ tree picker (§3.3) ────────────────────┐  ││ │                            ││
 │ ▸Credential Ty ││ │ ▸ Master's Degree   suggested ⏎        │  ││ └────────────────────────────┘│
 │  Name          ││ │ Why wrong? (•)too generic ( )branch    │  ││                              │
 │  Life Cycle    ││ │ note… ( )this row ( )every row like it │  ││                              │
 └────────────────┘└───────────────────────────────────────────┘└──────────────────────────────┘
  Tab next · 1 correct · 2 wrong · 3 comment · H select · Enter save · Esc cancel
```

| For | Against |
|---|---|
| Nothing new to learn. ✕ already means "and here is the right answer". | The reason list must be curated per rule kind, or it turns into a form. |
| New UI is small: a picker, chips, and two or three reason flags. All of it sits inside today's ✕ box (borders, no fills). | Corrections are recorded one row at a time. "Every row like this" helps, but there is no bulk ✕ across rows. |
| The server change is small. `expected.value`, `reasons` and `scope` extend the existing event, and `golden_answers.answer_text` already publishes a text with no location (§1.4). | |
| It works the same for every class, driven by the sheet's Value Type. | |

### Option B: Reason first (a correction menu on ✕ or 💬)

**Idea.** ✕ (or 💬) first asks **what kind of problem** it is, from a pick list that depends on rule kind and class.
Each reason then opens its editor.

```
  [✕] ─▶ ┌ What's wrong with this Credential Type? ─────────────┐
         │ 1 Wrong type            → tree picker                  │
         │ 2 Type too generic      → picker, opened at children   │
         │ 3 Type too specific     → picker, opened at parent     │
         │ 4 Not on the page                                      │
         │ 5 Belongs to another property → property list          │
         │ 6 Unclear: needs a decision                            │
         │ 7 Other… (note required)                               │
         └────────────────────────────────────────────────────────┘
```

| For | Against |
|---|---|
| Every correction has a reason, which is the best input for rule fixes and for findings (whose error, cause). | One more step on every ✕, including the common "here's the value" case. Jared corrected 101 values; most would just pick "Wrong value". |
| It is easy to add pick lists per class, as Eric suggested ("the comment button offers pick lists depending on rule type and class"). | Reasons like too generic / too specific can be derived from the value. Asking for them is redundant. |
| | It is a menu Jared has to read each time. It is fast with digits, but still a menu. |

### Option C: Record card (form-first)

**Idea.** For Credential, review one **record** at a time, as the Records tab does today, rather than one rule at a
time. Each credential on the page is a card with all eight properties as typed fields, edited in place. The page
viewer shows every record's box, so split, merge, add and not-a-credential are done there.

```
 ┌ records on this page ─────────────────────┐┌ page ──────────────────────────────┐
 │ English (department page)  3 credentials   ││ ┌─[1 M.A. English ]───────────────┐ │
 │ ┌ 1 ─────────────────────────────────────┐ ││ └─────────────────────────────────┘ │
 │ │ Name   M.A. in English          ✓ ✕    │ ││ ┌─[2 M.A. Prof. Writing ]──────────┐ │
 │ │ Type   [Master of Arts Degree ▾] ✓ ✕   │ ││ └──────────────────────────────────┘ │
 │ │ Status [Active][Ceased]…         ✓ ✕   │ ││ ┌─[3 M.F.A. Creative Writing ]─────┐ │
 │ │ …                                      │ ││ └──────────────────────────────────┘ │
 │ └────────────────────────────────────────┘ ││  + New credential here (select text) │
 │ ┌ 2 …  ┐ ┌ 3 … ┐   ⊘ not a credential      ││                                      │
 └────────────────────────────────────────────┘└──────────────────────────────────────┘
```

| For | Against |
|---|---|
| It matches how Claude's exhaustive pass labels (one credential at a time, all properties) and how an SME thinks about a page holding several awards. | It breaks the Studio's main loop, *one rule across many rows*, which is how rules get fixed and approved. Rule status and Approve still live per rule. |
| Splits, merges and missed credentials are natural here. | More new UI: a card form per record. That needs a strong justification under the minimalism rule. |
| | Records already exist as a tab; this would make that tab editable with typed fields, overlapping with the Rules tab. |

### Recommendation

**A, plus B's reasons, folded in where they cost nothing, plus C's on-page record actions.**

- **Per value: Option A.** The typed editor appears on ✕. Reasons are derived when possible (too generic / too
  specific / wrong branch come from the tree), and ticked only when they can't be derived: Not on the page, Wrong
  property, Unclear, Other.
- **Per record and per page: on the record boxes in the viewer** (§3.8): ↑ ↓ ✂ ⊘ and *New credential here*. These
  are the only Credential corrections that aren't about a value, and the page is where the record is visible. ⊘ also
  sits on page-rule rows, with *every row like this*, because "not a credential (minor)" is the correction that
  will come in hundreds.
- **Proposals:** Claude's labels and engineers' corrections show as *Proposed: X* with the expert's Confirm, reusing
  today's pattern.
- **Not now:** Option C's card form and the logic builder. Records stays read-only until Credential review shows a
  need. The logic builder waits for a prerequisite property.

**Schema change (one place, `log.py`, plus `query.py` `ANNOTATION_COLUMNS` and readers):**

| Field | Change |
|---|---|
| `expected.value` | the typed golden value (string, number, list or JSON condition); preferred over the joined `text` by `golden_answers.answer_text` |
| `expected.source` | `page` \| `url` \| `inferred` (+ `basis`) |
| `expected.records[]` | for merged and missed credentials |
| `reasons` | grows from `{not_on_page}` to `{not_on_page, too_generic, too_specific, wrong_branch, boundary_too_big, boundary_too_small, merged, duplicate_of, not_credential, wrong_property, format, unclear}`, with `kind_instead`, `moved_to` and `other` as companions |
| `scope` | `row` \| `rule` |

All of it is optional, so old events read the same.

**How this feeds rule fixes and scoring.**

- **The prompt** (`prompt.py` `_open_lines`) groups a rule's open corrections by reason. Rule-scoped corrections go
  first, as instructions. Typed values go in as "expected value, evidence".
- **The golden dataset** gets typed values, with their evidence as `location`.
- **Evals' "Where it's wrong" groups** can be keyed by reason. A finding's *whose error* then has a first guess:
  `format` → normalization, `wrong_property` → extractor.

---

## 5. Open questions for Eric

1. **Reasons: derived or asked?** The recommendation derives too generic / too specific / wrong branch from the tree
   and asks only for the rest. Is that right, or should every ✕ carry an explicit reason (Option B) so findings get
   one for free?
2. **"Every row like this"**: is a rule-scoped correction a comment (today's rule discussion, topic `approach`) or a
   new kind of event the prompt treats as a rule to follow?
3. **Not a credential, in bulk.** About 570 minors and emphases will reach the Credential page rule if it starts as a
   copy of the LearningProgram one. Should the first Credential page rule exclude them up front (from the sweep's
   evidence), so Jared never sees them, or should he reject them once with *every row like this*?
4. **Claude's labels as proposals.** In the exhaustive pass, should Claude's Credential Type be a proposal Jared must
   confirm row by row, or a rule-matched value he approves per rule as today?
5. **Partial credit in scoring.** Should a parent class of the right class (Degree for Master's Degree) score as
   partial in Evals? The tree makes it measurable, but it changes the xtra scorer.
