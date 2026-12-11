# Spec: Competency Frameworks and Competencies in the Golden Dataset Studio

Draft, 2026-12-10. Issue #571. The longer 2026-12-09 draft is in `archive/03-spec-long-2026-12-10.md`.

| Picture label | Meaning |
|---|---|
| **Real** | The Studio running this branch on a local copy of the catalogs. Nothing written to live storage. |
| **Proposal** | A real screen with new UI drawn on top: dashed purple outline and a **PROPOSAL** tag. |
| `examples/…` | Real prototype output, or made from it by `build/make_option_examples.py`. |

---

## 1. How CTDL stores it

![Diagram of real Registry records: Foothill's Accounting framework, its two competencies, and the AA that requires it](screens/d1-ctdl-layout.png)

| CTDL class | Holds | Points to | From the page? |
|---|---|---|---|
| `ceasn:CompetencyFramework` | name, description, language, publisher | its competencies: `ceasn:hasTopChild` | name |
| `ceasn:Competency` | `ceasn:competencyText` | its framework: `ceasn:isPartOf`, `ceasn:isTopChildOf` | text |
| Credential / Learning Program / Course | — | competencies: `requires › targetCompetency` / `teaches` | — |

Sheet tabs (Jared, all rows **Phase 1**):

| Tab | Rows |
|---|---|
| Competency Framework | Name, Description, In Language, Publisher, CTID |
| Competency | Competency Text, Is Part Of, CTID |

---

## 2. Durations vs competencies

Both are an unknown number of items with fixed fields per item. They differ in what CTDL makes them.

| | A duration | A competency |
|---|---|---|
| CTDL type | `ceterms:DurationProfile`, a profile | `ceasn:Competency`, a top-level class |
| Own identity | none (no CTID, lives inside its course) | own CTID |
| Referenced by other records | never | framework (`hasTopChild`), credentials (`targetCompetency`), courses (`teaches`) |
| Points to a parent | no | `isPartOf` its framework |
| Count per parent | 1–4 per AVC course | median 3–7 per framework, up to dozens |
| Scoring question | "Are this course's durations right?" | "Did we find this competency?" + "Is it in the right framework?" |

**How the Studio shows durations today**

![Real: Rules tab, Estimated Duration: each duration one object with its fields, its own ✓/✕, and "+ Add a duration"](screens/t13-duration-rules.png)

![Real: Records tab, WELD 265: the same four durations as raw JSON lines with one ✓/✕ for all](screens/t12-duration-records.png)

| Tab | Per-item ✓/✕ | Fields shown | Add a missed item |
|---|---|---|---|
| Rules | yes | `description`, `timeRequired` labelled | "+ Add a duration" |
| Records | no: one ✓/✕ for the list | raw JSON | no |

Real golden value, one of WELD 265's four durations (`examples/golden-avc-course-weld265.json`):

```json
{"ctdl_property": "ceterms:estimatedDuration", "property": "Estimated Duration",
 "value": {"ceterms:description": "Total Course Lecture Hours", "ceterms:timeRequired": "36.0"},
 "location": {"ceterms:description": {"css_path": "… div:nth-of-type(3) > div > div", "char_start": 1488, "char_end": 1514},
              "ceterms:timeRequired": {"css_path": "… div:nth-of-type(3) > div > div", "char_start": 1592, "char_end": 1596}}}
```

---

## 3. Three ways to store competencies

| | A. Paired lists (prototype today) | B. Like durations | C. Competency as its own class (**recommended**) |
|---|---|---|---|
| Golden files per page | 1 (framework) | 1 (framework) | 2: framework + competencies |
| A competency is | 2 values matched by position | 1 object field in the framework record | 1 record |
| Competency id | parallel list | field of the object | record key |
| Link to framework | implied by file | implied by file | `ceasn:isPartOf` field |
| Matches CTDL | no | partly | yes |
| Score "found this competency?" | rebuild pairs | match objects inside a framework | record recall, by id join (as every class) |
| Score "right framework?" | not scorable | not scorable | field score on `isPartOf` |
| Precedent | dropped for durations (sme-fixes §5.1) | Estimated Duration | none yet |
| Class menu entries | 1 | 1 | 2 |
| Rules per catalog | 9 | 8 | 7 framework + 5 competency |
| Add a missed competency | list control | "+ Add a competency" (as "+ Add a duration") | "Add a … this rule missed" on the record locator (exists; its panel title says "course" today) |
| Build cost | done | moderate | largest |

### A. Paired lists, today — `examples/option-a-paired-lists/`

```json
{"golden_record_id": "competencyframework-administration-of-justice-aa", "fields": [
  {"ctdl_property": "ceasn:name", "value": "Administration of Justice AA"},
  {"ctdl_property": "ceasn:hasTopChild>ceasn:competencyText", "value": "Properly interpret industry standards …"},
  {"ctdl_property": "ceasn:hasTopChild>ceasn:competencyText", "value": "Analyze and evaluate crime scenes, …"},
  {"ctdl_property": "ceasn:hasTopChild>ceasn:competencyText", "value": "Identify and apply the individual components …"},
  {"ctdl_property": "ceasn:hasTopChild>ceterms:identifier", "value": "competency-properly-interpret-industry-standards-…"},
  {"ctdl_property": "ceasn:hasTopChild>ceterms:identifier", "value": "competency-analyze-and-evaluate-crime-scenes-…"},
  {"ctdl_property": "ceasn:hasTopChild>ceterms:identifier", "value": "competency-identify-and-apply-the-individual-…"},
  {"ctdl_property": "ceasn:description", "value": "These are the competencies associated with Administration of Justice AA"},
  {"ctdl_property": "ceasn:inLanguage", "value": "English"},
  {"ctdl_property": "ceasn:publisher", "value": "Antelope Valley College"}]}
```

### B. Like durations — `examples/option-b-nested/`

```json
{"golden_record_id": "competencyframework-administration-of-justice-aa", "fields": [
  {"ctdl_property": "ceasn:name", "value": "Administration of Justice AA"},
  {"ctdl_property": "ceasn:hasTopChild", "property": "Competency",
   "value": {"ceasn:competencyText": "Properly interpret industry standards …",
             "ceterms:identifier": "competency-properly-interpret-industry-standards-…"},
   "location": {"ceasn:competencyText": {"css_path": "… tr:nth-of-type(1) > th > h3", "char_start": 3, "char_end": 183},
                "ceterms:identifier": null}},
  {"ctdl_property": "ceasn:hasTopChild", "value": {"ceasn:competencyText": "Analyze and evaluate crime scenes, …", "ceterms:identifier": "…"}},
  {"ctdl_property": "ceasn:hasTopChild", "value": {"ceasn:competencyText": "Identify and apply the individual components …", "ceterms:identifier": "…"}},
  {"ctdl_property": "ceasn:description", "value": "These are the competencies associated with Administration of Justice AA"},
  {"ctdl_property": "ceasn:inLanguage", "value": "English"},
  {"ctdl_property": "ceasn:publisher", "value": "Antelope Valley College"}]}
```

### C. Competency as its own class — `examples/option-c-own-class/`

`competencyframework/golden-avc-administration-of-justice-aa.json`:

```json
{"golden_record_id": "competencyframework-administration-of-justice-aa", "fields": [
  {"ctdl_property": "ceterms:identifier", "value": "competencyframework-administration-of-justice-aa"},
  {"ctdl_property": "ceasn:name", "value": "Administration of Justice AA"},
  {"ctdl_property": "ceasn:description", "value": "These are the competencies associated with Administration of Justice AA"},
  {"ctdl_property": "ceasn:inLanguage", "value": "English"},
  {"ctdl_property": "ceasn:publisher", "value": "Antelope Valley College"}]}
```

`competency/golden-avc-administration-of-justice-aa.json` (3 records; the first shown):

```json
{"golden_record_id": "competencyframework-administration-of-justice-aa--competency-properly-interpret-industry-standards-…",
 "fields": [
  {"ctdl_property": "ceterms:identifier",
   "value": "competencyframework-administration-of-justice-aa--competency-properly-interpret-industry-standards-…"},
  {"ctdl_property": "ceasn:competencyText",
   "value": "Properly interpret industry standards related to an individual’s rights against illegal searches and seizures, self-incrimination, legal representation, and due process of the law.",
   "location": {"css_path": "… tr:nth-of-type(1) > th > h3", "char_start": 3, "char_end": 183}},
  {"ctdl_property": "ceasn:isPartOf", "value": "competencyframework-administration-of-justice-aa",
   "location": {"css_path": "… header:nth-of-type(1) > h2:nth-of-type(1)", "char_start": 0, "char_end": 28}}]}
```

How scoring would join them:

| Question | Golden | xtra output | Join |
|---|---|---|---|
| Found this framework? | framework record | `ceasn:CompetencyFramework` node | framework id |
| Found this competency? | competency record | `ceasn:Competency` node | competency id |
| Right framework? | `isPartOf` field | node's `isPartOf` | compare framework ids |
| Right text? | `competencyText` field | node's `competencyText` | text match, as any field |

---

## 4. Properties under C

| Class | Property | Path | Required | From |
|---|---|---|---|---|
| CompetencyFramework | External Identifier (key) | `ceterms:identifier` | ✓ | Name, `generated_id:competencyframework` |
| | Name | `ceasn:name` | ✓ | program heading |
| | Description | `ceasn:description` | | template on Name |
| | In Language | `ceasn:inLanguage` | | constant: English |
| | Publisher | `ceasn:publisher` | | constant: the college |
| Competency | External Identifier (key) | `ceterms:identifier` | ✓ | framework id + `--` + text id |
| | Competency Text | `ceasn:competencyText` | ✓ | each list item |
| | Is Part Of | `ceasn:isPartOf` | ✓ | program heading, `generated_id:competencyframework` |

Left out: CTIDs (minted at transform), `isTopChildOf` (= `isPartOf` for a flat list), `hasTopChild` (derivable from
`isPartOf`).

---

## 5. Identifiers

| | Pattern | Example |
|---|---|---|
| Framework | `competencyframework-` + normalized name | `competencyframework-administration-of-justice-aa` |
| Competency | framework id + `--competency-` + normalized text | `competencyframework-administration-of-justice-aa--competency-identify-and-apply-the-individual-…` |

Normalized = `generated_id` (issue #368): lowercase, letters/digits/dots/dashes, words joined by `-`, cut at 100.

| Why the framework id is in the competency id | Count (sweep, 5,048 competencies) |
|---|---|
| Same text in more than one framework | 680 |

| 100-character cut (D8) | Count |
|---|---|
| Texts longer than the cut | 3,349 |
| Frameworks where two competencies get one id | 2 (AVC Welding AS, Welding Cert) |

| Welding AS text | Id today |
|---|---|
| …metal components or structures using **gas** welding processes. | `competency-demonstrate-proper-techniques-for-repairing-fabricating-or-cutting-metal-components-or-st` |
| …metal components or structures using **arc** welding processes. | the same |

---

## 6. The rules

Page rule → record locator → property rules, per class. Under C the Competency class gets its own page rule and
locator (one record per list item).

![Real: AVC, Competency Text rule on Administration of Justice AA](screens/t2-avc-text.png)

| Catalog | Page rule | Framework locator | Name | Each competency |
|---|---|---|---|---|
| AVC | `/program/` + outcome rows | `#accordion-recommendedsequence` | `header.header h2` | `h3.PSLOtable-font-size`, number dropped |
| CCSF | program URL + "Learning Outcomes" list | `b…:contains('Learning Outcomes') + ol` | title block | `li` |
| WVU | Learning Outcomes / Goals tab with `li` | `#learningoutcomestextcontainer, #learninggoalstextcontainer` | `h1` | `li` |
| Marshall | not written (19 pages) | | | |
| UALR | not written (3 pages) | | | |

| Catalog | Pages | Frameworks (sweep) | Competencies (sweep) | Median | Frameworks (rules) |
|---|---|---|---|---|---|
| AVC | 1,390 | 243 | 791 | 3 | 195 |
| CCSF | 516 | 331 | 1,379 | 4 | 334 |
| Marshall | 907 | 20 | 114 | 5.5 | — |
| UALR | 3,599 | 3 | 20 | 7 | — |
| WVU | 779 | 472 | 2,744 | 5 | 427 |

All frameworks are on program pages. No course page lists outcomes.

![Real: the class menu today, CompetencyFramework as the fourth class](screens/t8-class-menu.png)

| Menu under | Entries |
|---|---|
| A / B | Course, Learning Program, Credential, CompetencyFramework |
| C | … CompetencyFramework, Competency |

---

## 7. Reviewing

![Proposal: Approve framework, and ✓/✕ per competency](screens/m1-approve-framework.png)

![Proposal: + Add a missing competency, and the page pane's prompt](screens/m3-add-missing-competency.png)

![Proposal: the missed outcome selected on the page, ready to save](screens/m3b-add-missing-competency-selected.png)

| Control | Today (Rules tab) | Proposal (Records tab) |
|---|---|---|
| ✓/✕ per item | list rules, durations | each competency |
| Approve all | — | "Approve framework": a ✓ on every value, per value |
| Add a missed item | "+ Select a missing item on the page" / "+ Add a duration" | "+ Add a missing competency" |
| Prompt | "Select the missing item on the page for … : drag across it." | same words |
| Saved as | `missing` verdict | same |

![Real: the Rules tab's add-missing-item prompt today](screens/t11-rules-add-missing-item-today.png)

| Under C | How |
|---|---|
| A framework and its competencies on one screen | Records card for a framework lists its Competency records (joined by `isPartOf`) |
| ✓/✕ on a competency | verdict on that Competency record |
| Approve framework | ✓ on the framework's values and on each of its Competency records |
| Add a missed competency | creates a `missing` Competency record with `isPartOf` = this framework |

Needed in every option: a ✕ or an added item on a list must reach the golden data (`golden_answers.py:166-189`).

---

## 8. Pages with more than one list

![Real: today, 13 outcomes from 3 headings in one framework](screens/t9-avc-automotive-today.png)

![Proposal: one framework per heading](screens/m2-heading-split.png)

| Heading on AVC Automotive Collision Repair & Refinishing Specialist Cert | Lines | Own page? |
|---|---|---|
| Automotive Collision Repair & Refinishing Specialist Cert | 6 | this page |
| Automotive Collision Repair Specialist Cert | 3 | yes |
| Automotive Refinishing Specialist Cert | 4 | yes |

| Catalog | Pages with more than one list |
|---|---|
| AVC | 21 |
| WVU | 33 |

---

## 9. Pages nobody claimed

| Catalog | Claimed | Outcome words, no list | Read by hand | Lists missed |
|---|---|---|---|---|
| AVC | 202 | 54 | 25 | 0 |
| CCSF | 340 | 29 | 25 | 0 |
| Marshall | 26 | 81 | 25 | 0 |
| UALR | 12 | 114 | 25 | 0 |
| WVU | 454 | 37 | 25 | 0 |

---

## 10. Code

| Done in the prototype (uncommitted) | Where |
|---|---|
| CompetencyFramework class, properties, required list | `classes.py`, `properties.py`, `properties/competencyframework.csv` |
| `template:` transform | `engine.py` |
| Class in the hard-coded lists; page-rule subtitle fix | `server/routes_review.py`, `web/src/…` |
| Rules for AVC, CCSF, WVU (option A) | `build/rules/*.json` |

| To do | A | B | C | Size |
|---|---|---|---|---|
| ✕ / added list items reach the golden data | ✓ | ✓ | ✓ | ~30 lines |
| Approve framework | ✓ | ✓ | ✓ (across 2 classes) | ~200-350 lines |
| Records card: objects with fields, ✓/✕ and "+ Add" per item (as the Rules tab) | | ✓ | | ~150 lines, web |
| Generated id as an object field | | ✓ | | ~40 lines |
| Competency class: properties, rules, `isPartOf` | | | ✓ | ~1 day, mostly rules |
| Records card lists another class's records (framework → competencies) | | | ✓ | ~250 lines |
| Locator: split at list headings | ✓ | ✓ | ✓ | ~100 lines |
| Ids: no dots; 100-character cut (D8) | ✓ | ✓ | ✓ | ~10 lines |
| Marshall and UALR rules | ✓ | ✓ | ✓ | rules |
| `properties sync` reads renamed sheet tabs | ✓ | ✓ | ✓ | ~10 lines |

Out of scope: scoring code (follow-up), CTIDs.

---

## 11. Decisions

| # | Question | Options (recommended first) |
|---|---|---|
| **D9** | How are competencies stored? (§3) | **C own class** · B like durations · A paired lists |
| D1 | A page reprints other programs' lists (§8) | **one framework per heading** · all in this page's · only this page's own list |
| D2 | Headings that are course codes or levels ("NS911L", "Level 1") | **page name + heading** · heading alone · one framework for the page |
| D3 | Lists on department pages (UALR Finance; WVU MHA) | **include, named after the degree** · program pages only |
| D4 | Several lists for one program (WVU Pharm.D.: 6) | **one framework per list, name + heading** · one for the page |
| D5 | ABET "Program Educational Objectives" (40 lists) | **leave out** · include |
| D6 | Outcomes written as prose (WVU English M.A.) | **leave out** · split at "(1) … (2)" |
| D7 | Dashes in ids | **keep dashes, as other classes** · no dashes |
| D8 | Texts longer than 100 characters | **cut + 12-hex hash of the full id** · no cut · cut only |
| — | Publisher: sheet's CLI label column is blank | keep as constant · drop |
