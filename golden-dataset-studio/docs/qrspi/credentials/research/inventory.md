# Credential page inventory: every crawled page of the six catalogs

Research for `ceterms:Credential`, step one: find every crawled page that holds or could hold a credential. Nothing
here labels subtypes. Written 2026-12-07.

**What was read (read-only).** The six crawls below, from the local mirror `~/review-ui-v3-data/xtra-cli-output/`,
plus the Studio's published rulesets (a local cache of the live root, `~/.cache/golden-datasets/8abf1653948e362f/`).
UARK wasn't mirrored, so its pages were downloaded from Azure with list and read calls only (see below). Nothing was
written to Azure, and no Studio server was started.

| Catalog | Crawl | Saved pages | Distinct pages |
|---|---|---|---|
| AVC `avc-elumenapp-com-catalog-2026-27-welcome` | 2026-10-12T20-59-13Z | 1,467 | 1,390 |
| CCSF `ccsf-curricunet-com-catalog` | 2026-10-01T16-02-34Z (status *incomplete*) | 521 | 516 |
| Marshall `catalog-marshall-edu` | 2026-10-20T13-18-30Z | 914 | 907 |
| UALR `catalog-ualr-edu` | 2026-10-18T21-05-00Z | 4,439 | 3,599 |
| WVU `catalog-wvu-edu` | 2026-10-20T13-19-46Z | 900 | 779 |
| UARK `training-uark-edu-portal-training` | 2026-10-22T21-04-51Z | 275 | 274 |
| **All** | | **8,516** | **7,465** |

**UARK was fetched.** `az` login has no blob-data role on `ceteststorage`, so `scripts/fetch_uark.py` uses the
a read SAS for the container. It only lists and downloads. It fetched 561 blobs (275 pages with
their `meta.json`, plus `crawl.json`, `failed.jsonl`, `state.json` and `discovery/2026-11-20T16-28-37Z/`) into
`~/review-ui-v3-data/xtra-cli-output/training-uark-edu-portal-training/2026-10-22T21-04-51Z/`. The page count
matches `crawl.json` (`pages_saved: 275`).

**Reproduce.** Run these from `golden-dataset-studio/`. The output is byte-identical between runs.

```
uv run python docs/qrspi/credentials/research/scripts/sweep.py     # pages.csv, award_hits.parquet, summary.json
uv run python docs/qrspi/credentials/research/scripts/analyze.py   # tables.md and the CSVs below
```

| File | What it holds |
|---|---|
| `scripts/awards_lexicon.csv` | The award lexicon: 35 regexes, each with a family, a "specific" flag and a note. Review it here. |
| `scripts/sweep.py` | Page kinds, content extraction, the candidate signals S1–S5, and the Studio page rules it reuses (copied, with their ruleset versions). |
| `scripts/analyze.py` | Tables, the coverage check, and the miss sample. |
| `pages.csv` | One row per distinct page (7,465 rows): catalog, URL, stem, copies, kind, name, `candidate`, `candidate_reasons`, hit counts per family, award forms, named awards in headings, award-statement quotes, "prepares for" quotes, and xtra-cli's discovery labels and AWARD entities. |
| `award_hits.parquet` | Every lexicon match (53,422 rows), with a quote. |
| `rare_hits.csv` | Every Badge, Micro-credential, Certification, License, Apprenticeship and Diploma hit, with URL and quote (3,334 rows). |
| `non_program_candidates.csv` | The 165 candidates that aren't Studio program pages. |
| `multi_credential_pages.csv` | Candidate pages that name two or more credentials. |
| `coverage.csv` | One row per link on each catalog's own program listing, plus each program page that isn't on the listing. |
| `miss-sample.csv` | The seeded random sample of non-candidate pages to check by hand (304 rows; the check columns are empty). |
| `tables.md` | Every generated table, uncut. |

---

## 1. How the Studio finds Course and LearningProgram pages today

### In one paragraph

A class's **ruleset** holds three kinds of rule:

1. **Page rule** (`kind: page`). It answers "is this a Course page?". It's a URL regex plus an optional element the
   page must have (`requires_selector`) or must not have (`forbids_selector`).
2. **Record locator** (`kind: locator`). It answers "where on that page is each record?". On pages that matched its
   page rule, it picks elements: none (the whole page is one record) or every element matching `repeat` (one record
   each).
3. **Property rules.** They read values inside each located element. One of them, External Identifier (or Coded
   Notation), gives the record its key.

Elements with the same key on different pages are the same record. That's the whole mechanism: one page can yield
many records because of `repeat`, and one record can span many pages because of the key.

### Where it happens in the code

| Step | Code |
|---|---|
| Run a ruleset on one page | `src/golden_datasets/engine.py:47` `run_page`: parse, find `settings.content_root`, label, then run each locator |
| Page rules | `engine.py:78` `label_page` tries every `kind: page` rule. `engine.py:475` `label_reason` returns `matched`, `url_mismatch`, `missing_required_element` or `forbidden_element_present`. |
| Record locators | `engine.py:89` `run_locator` runs only if one of the locator's `page_rules` matched. `engine.py:486` `locate`: no `repeat` gives one element (the content root, or `scope`); a `repeat` gives every match, optionally kept by a `repeat_filter` regex. |
| Record key | `model.py:229` `key_rule_for`: the locator's `ceterms:identifier` rule, else its `ceterms:codedNotation` rule. `model.py:211` `record_key`: the value as read, or a code without spaces in upper case. A record with no printed code gets `{type}-{normalized name}` (`engine.py:543` `generated_id`). |
| Same key on several pages = one record | `golden.py:41-45` (docstring) and `golden.py:653` `golden_record_ids`. If one code names different courses on different pages, they become `key~1`, `key~2`, … |
| A class's own locator | `properties.py:180` `record_locator`: `locator-<class>-page` by convention |
| Classes | `classes.py:41-45` registers Course and LearningProgram. Adding Credential means one more `CtdlClass` entry and a `Credential Properties` sheet tab, with no other code. |

### The rules as they are published

| Catalog | Course page rule → locator | LearningProgram page rule → locator |
|---|---|---|
| AVC | URL `/catalog/<yr>/course/<x>` and `#mainContent header.header h3`. One record per page. | URL `/catalog/<yr>/program/<x>` and `#accordion-program-builder-rules`. One per page. |
| CCSF | URL `/catalog/iq/courses/<n>/<x>` and `.course-summary-wrapper`. **`repeat: .course-summary-wrapper`**, so one subject page gives many courses. | URL `/catalog/iq/programs/<area>/<n>/<n>`, minus `general-education/1802-1805`, and `h4:contains("Program Summary")`. One per page. |
| Marshall | URL `/courses-az/<subj>/` and `div.courseblock`. **`repeat: div.courseblock`** | URL `/programs-az/<college>/<x>/…` and *forbids* `#programstextcontainer, #coursestextcontainer`, which removes college and department pages. One per page. |
| UALR | URL `preview_course_nopop.php` and `#course_preview_title`. One per page. | URL `preview_program.php`, minus `poid=11030`, and `#acalog-page-title`. One per page. |
| WVU | No URL test. `div.courseblock`, with **`repeat: div.courseblock`** | No URL test, apart from five excluded department URLs. The page must have `table.sc_courselist`. One per page. |
| UARK | URL `cmd=catalog&course=`, a non-empty `#long_desc`, and no loading placeholder. One per page. | No LearningProgram ruleset. |

**Worked example (Marshall).** `courses-az/acct/` matches `course-page` because its URL and its `div.courseblock`
both pass. Its locator repeats on `div.courseblock`, so each course block on the page is one occurrence. The
`course-coded-notation` rule reads "ACC 215" inside each block, and that code becomes the record key.

**What this means for Credential.**

- **Every LearningProgram locator is "one record per page".** No ruleset has a `repeat` for programs yet, although
  approved item 7 says "a page that lists several programs gives several records".
- **WVU's page rule rests on an element, not the URL.** WVU's program rule is just "has `table.sc_courselist`", and
  its course rule is just "has `div.courseblock`". So WVU college pages that print course blocks are Course pages to
  the Studio, for example `graduate/schoolofmedicine` and `undergraduate/schoolofdentistry`.
- **A Credential ruleset would reuse the same parts.**
  - a page rule (largely the program page rule);
  - a `locator-credential-page`, with a `repeat` wherever a page holds several credentials (§3.4);
  - an External Identifier rule.

### How xtra-cli discovery labels Credential and LearningOpportunity

- **Labels.** `xtra-cli/README.md:631-735` describes four labels:
  - `Course`
  - `Credential` → `ceterms:Credential`
  - `LearningOpportunity` → `ceterms:LearningProgram`
  - `Competency`
- **Credential vs LearningOpportunity.** Both are "the same page shape told apart by one thing: whether the page
  names the award it leads to" (`README.md:667`). That means a page that prints a program's requirements and names
  one award:
  - in its name;
  - in a badge beside the name;
  - in a section heading;
  - after "Degrees Conferred:";
  - or in its first paragraph.
- **What xtra-cli reads.** It reads only the page's own content: `nav`, `aside`, `footer` and breadcrumbs are dropped,
  and it uses `<main>` or the platform's main container.
- **Award regexes.** These are in `src/implementations/discover_rules.py`:
  - `_AWARD_NON_DEGREE` at :475;
  - `CREDENTIAL_AWARD_RE` at :484;
  - `DOTTED_DEGREE_RE` at :497;
  - `LABEL_CREDENTIAL` at :118.
- **AWARD entity.** An `AWARD` entity is written per page (`discover_ner.py`).

What the discovery runs on disk contain (latest run per crawl, joined into `pages.csv` as `xtra_labels`):

| Catalog | Run, format | Credential labels |
|---|---|---|
| CCSF | 2026-10-05, `xtra-discovery-1` | 298 pages (295 program pages + 3 front-matter pages). **38 program pages are `LearningOpportunity`, and every one is a degree:** 15 "AS Degree", 11 "AA-T Degree", 9 "AA Degree", 2 "AS-T Degree", 1 "Registered Nursing – AS Degree". The `AWARD` entity on the Credential pages is mostly just `Certificate` (184 pages), not "Certificate of Achievement". |
| UARK | 2026-11-20, `xtra-discovery-1` | 4 pages (`Course+Credential`), all "…Certification" course pages. |
| AVC | 2026-10-23, `xtra-discovery-1` | 0. That run had only Course and Competency labels. |
| Marshall, UALR, WVU | 2026-10-21, Studio-rule export (`label-program-page` / `label-course-page`) | 0. These are exports of the Studio's own rules, not xtra-cli labelling. |

So xtra-cli's Credential label exists only for CCSF and UARK, and it misses CCSF's AA/AS degrees: undotted `AS`/`AA`
aren't in its regexes on purpose, because they are English words.

---

## 2. The sweep: how each page was read

1. **One page per URL.** Pages are grouped on `final_url` after normalizing:
   - `https`;
   - no trailing slash and no `/index.html`;
   - no `returnto=` parameter (UALR);
   - sorted query.

   This takes 8,516 saved pages down to 7,465. The first stem in sorted order is the copy that's read.
2. **Kind** (first that applies):
   - `login`: UARK's "Log In or Create an Account" wall, 112 pages.
   - `program`: the Studio's own `learningprogram-page` rule.
   - `course`: the Studio's own `course-page` rule.
   - `index`: a listing, by URL or by a name such as "Programs" or "A-Z Index".
   - `people`: faculty or administration directories, whose degree strings are staff credentials.
   - `department`: a catalog-specific URL pattern.
   - `other`: everything else.

   The program and course rules are evaluated with the Studio's own `label_reason`.
3. **The page's own content.** This is the page name (the catalog's title selector, the same one the Studio uses)
   plus the content root (`settings.content_root`: `#mainContent`, `#content-body`, `#contentarea`,
   `td.block_content`, `#content`). Before reading:
   - `nav`, `header`, `footer`, `aside`, ARIA landmarks, breadcrumbs, scripts and **HTML comments** are removed.
     AVC hides a 15 KB program-proposal form in a comment.
   - Block elements become line breaks.
4. **Award strings.** All 35 lexicon regexes run over that text, most specific first. Each match masks its span, so
   "Certificate of Achievement" isn't also counted as "certificate". `specific=1` marks a string that names a kind of
   award (`B.S.`, `Certificate of Achievement`, `Certified Public Accountant`). Bare words (`degree`, `certificate`,
   `badge`) and program parts (`minor`, `emphasis`, `track`, `concentration`) are counted but not specific.
5. **`candidate` = any of these signals.** The signals that fired are in `candidate_reasons`.
   - **S1 program_rule:** a Studio program page.
   - **S2 title_award:** the page name holds a specific award string and isn't a listing name.
   - **S3 heading_award:** a department, other or course page has a *named* award in a heading: an award type with
     its field, such as "Music, B.A.", "M.S. in Geology", "Medical Assisting Certificate" or "Retort Processing
     Certification". These are dropped first:
     - people's names with a degree;
     - documents, such as a birth certificate or a VA certificate of eligibility;
     - rule headings, such as "Summary of AA/AS".
   - **S4 award_statement:** a course or department page says the learner *earns / receives / is awarded / obtains*
     a certificate, certification, badge, micro-credential, credential, licence or diploma. On an `other` page it
     counts only when the statement is about completing the offering. Degree words are left out, because front
     matter says "earn a degree" everywhere.
   - **S5 self_certificate:** a course page calls itself a certificate ("This certificate, the first in a
     three-certificate series") or names a Certificate of Completion.

   `login`, `index` and `people` pages are never candidates. Listings are reported in §4 instead.

**Known noise.** The candidate set leans towards recall, which the hand check in §5 measures.

- Some false positives remain:
  - "Military Science (MS)" and "Master of Business Administration (MBA)" are course-subject pages;
  - Marshall's "Accreditations" page has "M.S. in Dietetics" in a heading;
  - UALR's graduate college pages have a heading "Graduate Certificate".
- Nothing tries to tell a credential the college awards from one a third party awards (state licence, CompTIA).
  `prepares_for` holds the "prepares students for the … exam" quotes for that later step.

---

## 3. Summary tables

### 3.1 Pages, candidates and non-candidates

"cand/all" = candidate pages / all pages of that kind.

| Catalog | Distinct pages | Candidate | Non-candidate | program | department | course | index | other | people | login |
|---|---|---|---|---|---|---|---|---|---|---|
| AVC | 1,390 | **222** | 1,168 | 197/197 | 8/79 | 15/1,062 | 0/14 | 2/32 | 0/6 | – |
| CCSF | 516 | **345** | 171 | 330/330 | – | 9/118 | 0/18 | 6/48 | 0/2 | – |
| Marshall | 907 | **590** | 317 | 575/575 | 5/65 | 4/223 | 0/15 | 6/25 | 0/4 | – |
| UALR | 3,599 | **333** | 3,266 | 318/318 | 6/28 | 4/3,130 | 0/49 | 5/72 | 0/2 | – |
| WVU | 779 | **667** | 112 | 605/605 | 37/79 | 20/27 | 0/20 | 5/46 | 0/2 | – |
| UARK | 274 | **33** | 241 | – | – | 31/118 | 0/31 | 2/13 | – | 0/112 |
| **All** | **7,465** | **2,190** | **5,275** | 2,025 | 56/251 | 83/4,678 | 0/147 | 26/236 | 0/16 | 0/112 |

What made the 165 candidates that aren't program pages (one page can have several reasons):

| Catalog | Not program pages | S2 name | S3 heading | S4 award statement | S5 self-described certificate |
|---|---|---|---|---|---|
| AVC | 25 | 10 | 3 | 13 | 1 |
| CCSF | 15 | 7 | 10 | 2 | 1 |
| Marshall | 15 | 3 | 10 | 3 | 0 |
| UALR | 15 | 2 | 11 | 2 | 0 |
| WVU | 62 | 18 | 43 | 10 | 0 |
| UARK | 33 | 4 | 18 | 3 | 20 |

### 3.2 Award strings per catalog

Pages with at least one hit, per lexicon family (all kinds):

| Catalog | degree | certificate | micro-credential | badge | certification | license | diploma | apprenticeship | program part |
|---|---|---|---|---|---|---|---|---|---|
| AVC | 288 | 259 | 0 | 1 | 88 | 74 | 7 | 10 | 126 |
| CCSF | 290 | 283 | 0 | 0 | 70 | 38 | 13 | 6 | 81 |
| Marshall | 577 | 128 | 2 | 1 | 100 | 82 | 14 | 5 | 537 |
| UALR | 525 | 140 | 0 | 2 | 50 | 68 | 7 | 1 | 466 |
| WVU | 553 | 140 | 3 | 6 | 142 | 68 | 30 | 8 | 527 |
| UARK | 5 | 59 | 0 | 0 | 98 | 31 | 3 | 0 | 33 |

**Award forms in program-page names.** This is the closest count to "one credential per page". The first number is
the program pages whose name holds a credential-type award. The full list is in `tables.md`.

| Catalog | Named / program pages | Top forms in the name |
|---|---|---|
| AVC | 194 / 197 | `Cert` 73, `AS` 37, `AA` 21, `AA-T` 19, `AS-T` 10, `Certificate of Achievement` 3, and about 30 "<Field> Certificate" (e.g. "Real Estate Salesperson Certificate"), `BS` 1. AVC names its certificates "… Cert" and "… Certificate (Noncredit)". |
| CCSF | 327 / 330 | `Certificate of Achievement` 165, `AS` 51, `Certificate of Accomplishment` 30, `AA-T` 25, `AA` 21, `Certificate of Competency` 19, `AS-T` 12, `Certificate of Completion` 3, `Diploma` 1. The 3 without a form are the two untitled pages and "Fundamentals of Technical Support". |
| Marshall | 323 / 575 | `B.S.` 46, `B.A.` 44, `M.S.` 40, `M.A.` 30, `Graduate Certificate` 26, `Pharm.D.` 14, `B.B.A.` 12, `Licensure` 6, `B.F.A.` 5, `M.S.E.` 5, `Ed.S.` 3, … plus program parts: `Emphasis` 152, `Minor` 105. Of the 252 without a credential form, 229 are emphases or minors. |
| UALR | 236 / 318 | `B.A.` 43, `B.S.` 31, `Certificate of Proficiency` 31, `M.S.` 27, `Graduate Certificate` 25, `B.B.A.` 12, `M.A.` 12, `Ph.D.` 10, `Technical Certificate` 8, `M.Ed.` 8, `A.E.T.` 4, `Endorsement` 4, … plus `Minor` 73, `Concentration` 22, `Track` 13, `Emphasis` 12. |
| WVU | 371 / 605 | `B.S.` 60, `Ph.D.` 50, `M.S.` 45, `B.A.` 32, `A.A.` 28, `A.S.` 19, `M.A.` 19, `B.S.B.` 9, `A.A.S.` 8, `M.F.A.` 7, … **Of the 234 without a form, 178 are under `/minors/` and 43 under a certificate folder.** WVU names those pages by field only ("Economics", "The Principalship"), so for WVU the subtype is often only in the URL. |
| UARK | – | No program pages. See §3.5. |

**Top specific forms in all own content** (h = hits, p = pages):

- **AVC:**
  - `Cert` 485h/118p, `AS` 352h/66p, `associate degree` 228h/123p, `AA-T` 203h/42p, `certification` 156h/85p, `AA`
    132h/37p, `AS-T` 119h/28p, `certificate of achievement` 64h/17p, `license` 60h/52p.
  - The `B.A.`/`M.A.`/`Ph.D.` hits are on four pages, and those are mostly faculty directories.
- **CCSF:**
  - `certificate of achievement` 789h/191p, `associate degree` 292h/105p, `AS` 262h/92p, `AA` 147h/79p, `certificate
    of accomplishment` 143h/43p, `certification` 125h/62p, `AA-T` 122h/44p, `certificate of competency` 91h/23p.
  - `B.A.` 295h is all from one page: the faculty list.
- **Marshall:**
  - `graduate degree` 917h/123p, `M.S.` 510h/102p, `B.S.` 509h/110p, `B.A.` 467h/97p, `M.A.` 419h/78p, `Ph.D.`
    383h/24p, `graduate certificate` 257h/50p, `certification` 250h/95p, `licensure` 185h/63p, `Pharm.D.` 175h/37p.
  - "Graduate Degree" is the title of 45 accelerated programs.
- **UALR:** `B.A.` 372h/76p, `M.S.` 351h/85p, `B.S.` 329h/65p, `certificate of proficiency` 289h/62p, `graduate
  certificate` 269h/64p, `licensure` 247h/58p, `Ph.D.` 171h/46p, `technical certificate` 74h/20p.
- **WVU:** `Ph.D.` 2,830h/190p, `PhD` 607h/101p, `M.S.` 569h/179p, `B.S.` 460h/135p, `certification` 384h/109p,
  `BSN` 299h/18p, `master of science` 286h/98p, `M.A.` 246h/77p, `B.A.` 188h/76p.
- **UARK:** `certification` 666h/98p, `Remote Pilot Certificate` 31h/31p (a promo block on every course page),
  `licensed` 19h/16p, `certificate of completion` 12h/9p, `Certified Medical Administrative Assistant` 7h/5p,
  `certificate in the series` 6h/6p.

### 3.3 Is a minor, emphasis or track a credential? Two catalogs say what goes on the diploma

The sweep found the catalogs' own definitions:

- **WVU** (`undergraduate/programs_courses__enrollment` and its graduate and campus copies): "WVU includes major(s)
  on the students' diplomas and transcripts. … **Minors are noted on the transcript but not on students' diplomas.**
  … Areas of emphasis are noted on the transcript but not on the students' diplomas. … Tracks are not included on the
  transcript or on the students' diplomas."
- **Marshall** (`undergraduate/academic-information`): "Areas of emphasis are listed on the transcript but not listed
  on the diploma. … Minors are noted on the transcript but not on students' diplomas. … **A Certificate is noted on
  the student's transcript and a separate diploma is provided for a Certificate.**"

This supports the default in question B5: minors, emphases and tracks are not credentials, and certificates are.

### 3.4 Pages that hold more than one credential

A candidate page counts here if its name holds two or more distinct award forms ("Coaching and Teaching Studies,
Ph.D., Ed.D."), or its headings hold two or more distinct named awards. The full list is in
`multi_credential_pages.csv` (256 pages).

| Catalog | Pages | program | department | course | other |
|---|---|---|---|---|---|
| AVC | 17 | 15 | 1 | 0 | 1 |
| CCSF | 18 | 18 | 0 | 0 | 0 |
| Marshall | 80 | 75 | 1 | 1 | 3 |
| UALR | 56 | 51 | 4 | 0 | 1 |
| WVU | 84 | 48 | 26 | 8 | 2 |
| UARK | 1 | 0 | 0 | 0 | 1 |

The counts include some noise. Program pages often repeat their own award in several headings ("Plan of Study –
M.S.", "Program Requirements – M.S."), and a few name an award only to compare against it. The real
several-credential shapes are:

- **WVU, one page with two or more degrees in its name** (these aren't Studio program pages: no `sc_courselist`):
  - "Coaching and Teaching Studies, Ph.D., Ed.D."
  - "Conducting, M.M., D.M.A."
  - "Performance, M.M., D.M.A."
  - "Biomedical / Chemical / Industrial / Aerospace / Mechanical / Electrical Engineering, M.S.x.E., Ph.D."
  - "Neuroscience, M.S., Ph.D."
- **WVU, department pages with a tab per degree:**
  - `graduate/.../english`: M.A. in English, M.A. in Professional Writing and Editing, M.F.A. in Creative Writing.
  - Similar pages for Economics, Biology, Geology, History, Political Science and others: 26 department pages.
- **UALR, college entity pages that list every award:**
  - `preview_entity.php?ent_oid=2404` lists 20, such as "Accounting, B.B.A.", "American Sign Language Studies, A.S."
    and "Banking Certificate".
  - `ent_oid=2393` lists 18.
  - Every one of those awards also has its own program page.
- **UALR, combined awards:** "Philosophy, B.A. and J.D.", "Electronics & Computer Engineering Technology,
  A.E.T./B.S.", "Accelerated BS to MS Program in Computer Science".
- **Marshall:** "Health Informatics, Dual Degree: M.D. and M.S. in Health Informatics", and the accelerated
  "Graduate Degree" programs.
- **AVC:**
  - "Arts and Humanities – Option III AA", which lists AA-Ts it overlaps with.
  - "Air Conditioning & Refrigeration Specialist AS", which names three AS variants.
  - The Respiratory Care department page: an AVC A.S. and AVC's **Bachelor of Science in Respiratory Care**. AVC's one
    bachelor's degree also has a `-bs` program page.
- **CCSF** has one program per page. Its multi hits are certification names inside a certificate, for example
  "Routing and Switching (Cisco) – Certificate of Achievement" prepares students for "Certified Network Associate".

### 3.5 Credentials found outside program pages

The 165 non-program candidates are listed in `non_program_candidates.csv`. Grouped:

**Credentials with no Studio program page:**

- **UARK, all 33.** UARK has no program pages, and its credentials sit on its course pages:
  - **Certificates (S5, 20 pages).** The pages call themselves certificates: "Introduction to Data Science 1 is the
    first certificate in the series", "Python Programming for Data Science 1–3", and "Pavement Maintenance and
    Rehabilitation Certificate" (four asphalt-emulsion courses that make up one certificate).
  - **Certificates of Completion.** The Child Development and Literacy courses: "acceptance of a University of
    Arkansas Global Campus **Certificate of Completion**".
  - **Certifications** named on the page: "Acidified Foods Certification", "Retort Processing Certification",
    "Complete Better Process Control School Certification", "Positive Behavior Support Certification Training".
  - **The Better Process Control School landing page** (`cmd=better-process-control-school`): "Upon successful
    completion, participants will receive certification documenting completion".
  - **The About page:** "students who successfully complete the course will receive a Certificate of Completion",
    and it explains "Certificate of Completion / Certification Prep / Certification".
  - **Healthcare course pages** ("Clinical Medical Assistant", "Pharmacy Technician", "Phlebotomy Technician"): a
    "National Certification" heading names third-party certifications (CCMA, CPhT, CPT) that the course prepares for.
- **AVC course pages:**
  - "Emergency Medical Technician (EMT)": "Upon successful completion, students receive a certificate of completion
    from Antelope Valley College".
  - Water Treatment courses WDTO 101, 115 and 120: "to receive a certificate of successful completion".
  - "Level 1/2/3 Tutor Certification" (LAC 931–933).
  - "Radio Telephone License" (ELTE 254).
  - "Trauma Certification" (EMT 124).
  - Welding certification and exam courses (WELD 260, 900, 901).
  - "Electricians Journeyman Review" (ELEC 250).
- **CCSF:**
  - **Motorcycle Technician – AS Degree.** The page was crawled almost empty (54 characters), so the Studio program
    rule rejects it.
  - **The four Liberal Arts and Sciences emphasis AA/AS pages** under `general-education/1802-1805`. The Studio rule
    excludes them on purpose; the same degrees also exist as program pages in their areas.
  - Course subject pages naming certifications: "Arrest and Control Certification" (ADMJ), "Contractor License"
    (CNST), "Trauma Certification" (EMTP), "VOCN – Vocational Nursing – Licensed".
- **UALR:** "Mediation Clinic – LAWW 60454": "Students who participate in the Clinic receive a **Certificate of
  Mediation Training**".
- **Marshall:** "Medicine (MED)": "They will have the option to receive POCUS certification at the end of the
  course".
- **WVU:** "Honors in Action" (`undergraduate/honorscollege/honorsinaction`) gives **badges** (see §3.6) and is
  recognized on the diploma.

**Credentials that also have a program page,** repeated on department, college or front-matter pages:

- **Department and college pages:** WVU's 37, UALR's 6, Marshall's 5 and AVC's 8 department candidates. For example,
  AVC Vocational Nursing says "Graduates receive a certificate of achievement from the College", and AVC Accounting
  says "earn the Professional Bookkeeping …".
- **Catalog front matter:**
  - AVC "Associate Degree and Certificate Requirements" (`ascertreq`) defines the award types: Certificate of
    Achievement, Low-Unit Certificates, Local Certificates: Certificate of Proficiency.
  - CCSF "Degree and Certificate Requirements" (`degree-certificate-requirements/1772-1775, 2423`).
  - Marshall "About" (accreditations naming "B.S. in Occupational Safety and Health").
  - These define award types, not individual credentials.

### 3.6 Rare subtypes: every hit

Counts are pages / hits. Every hit, with URL and quote, is in `rare_hits.csv`.

| Catalog | Badge | Micro-credential | Certification | License | Apprenticeship | Diploma |
|---|---|---|---|---|---|---|
| AVC | 1 / 1 | 0 / 0 | 88 / 165 | 74 / 123 | 10 / 17 | 7 / 16 |
| CCSF | 0 / 0 | 0 / 0 | 70 / 161 | 38 / 86 | 6 / 15 | 13 / 39 |
| Marshall | 1 / 2 | 2 / 2 | 100 / 274 | 82 / 293 | 5 / 13 | 14 / 80 |
| UALR | 2 / 2 | 0 / 0 | 50 / 79 | 68 / 302 | 1 / 1 | 7 / 13 |
| WVU | 6 / 16 | 3 / 3 | 142 / 474 | 68 / 196 | 8 / 11 | 30 / 199 |
| UARK | 0 / 0 | 0 / 0 | 98 / 700 | 31 / 45 | 0 / 0 | 3 / 6 |

#### Badge (all 10 pages)

| Page | Quote | Real credential? |
|---|---|---|
| WVU `undergraduate/honorscollege/honorsinaction` (9 hits) | "You will earn badges through Suitable, a student engagement platform … Students will be required to complete a total of five badges. All students must complete the **Career Ready Badge** and then four additional experiential learning badges … in the themes of Research, Global, Internship, Service, and/or Creative" | **Yes:** digital badges, a program of badges |
| WVU `potomacstatecollegeofwvu/enrollmentandregistration` (3) | "Complete a total of five badges (Career Ready Badge and four additional badges in Research, Global, Internship, Serv…" | Yes, the same program |
| WVU `graduate`, `undergraduate`, `potomacstatecollegeofwvu` (1 each) | "…undergraduate minor and graduate certificate courses (DISB) and **micro-credentials/badges**. WVU CED is recognized…" | A mention: WVU Continuing Ed offers them, but no page lists one |
| WVU `undergraduate/undergraduatecertificate/countryroads` | "…self-advocacy and leadership in areas of their own life embody the third badge of the series." | Probably a figure of speech inside a certificate |
| Marshall `undergraduate/academic-information` (2) | "Dean's List … **Electronic badges** will be provided to these students"; the same for the President's List | **Yes:** an honors digital badge, not an offering |
| UALR `content.php?catoid=42&navoid=4891`, `catoid=43&navoid=5046` | "students equipped with radios, flashlights, and identifying caps and badges regularly patrol…" | No (campus safety) |
| AVC `course/emt101` | "AVC EMT ID Badge" (uniform list) | No |

#### Micro-credential (all 5 pages)

| Page | Quote |
|---|---|
| Marshall `graduate/student-resources`, `undergraduate/learning-opportunities-resources` | "…faculty support (the Design Center), and **microcredentials (Marshall Skills Exchange)**. Marshall Online oversees…" |
| WVU `graduate`, `undergraduate`, `potomacstatecollegeofwvu` | "…micro-credentials/badges. WVU CED is recognized, and trusted…" |

Neither catalog lists a single micro-credential. Both only say one exists elsewhere.

#### Apprenticeship (38 pages)

Real apprenticeship credentials or programs:

- **AVC `program/industrial-manufacturing-technician-apprentice-cert-fall-2025`.** A program page: "This
  apprenticeship training program combines on-the-job learning…" The department page adds "in accordance to the
  California Division of Apprenticeship Standards".
- **CCSF `courses/3/20` "APPR – Apprenticeship".** Noncredit courses such as "Plastering Apprentice": "Prerequisite:
  Acceptance into the UA Local 38 apprenticeship program … approved by the Division of Apprenticeship Standards".
  This is related instruction for an outside apprenticeship. There's no CCSF apprenticeship program page.
- **Journeyman:** AVC ELEC 250 "Electricians Journeyman Review" ("preparing for the … state journeyman exam"), and
  the Electrical Technology department page: "eligible to take the California State Electrical Journeyman's exam".

The rest aren't apprenticeship credentials:

- **Marshall:** a definition of DOL-registered apprenticeships in front matter (3 pages × 3), and a course "ART 490
  Apprenticeship".
- **WVU:** "PSYC 480 Psychology Teaching Apprenticeship Capstone", the "Research Apprenticeship Program", "the
  doctoral degree has aspects of an apprenticeship".
- **UALR:** "cognitive apprenticeships".
- **CCSF:** front-matter fee and credit text.
- **AVC:** "Pre-Apprenticeships" as a staff title on `divisions`.

#### Certification (582 pages) and License (361 pages)

Too many to list here; every one is in `rare_hits.csv`. What they are:

- **Third-party certifications a course or program prepares for.** This is most hits:
  - CompTIA A+/Network+/Pentest+, Cisco CCNA/CCENT, CWNA/CWSP, AWS;
  - Certified Public Accountant, Certified Management Accountant, Certified Internal Auditor, Certified Fraud
    Examiner;
  - NBCOT, NCLEX ("National Council Licensure"), Certified Athletic Trainer (BOC), Certified Strength and
    Conditioning Specialist;
  - Pharmacy Technician (CPhT), Certified Clinical Medical Assistant, Certified EKG Technician;
  - FAA Remote Pilot Certificate (UARK), FAA Instrument Certification and Certified Flight Instructor (Marshall
    aviation);
  - AWS/L.A. City welder certifications (AVC).
- **Teacher licensure.** This is most License hits at Marshall, UALR and WVU: "Teacher Licensure", "Initial
  Licensure", "Physical Education Teaching Licensure". **Licensure programs exist as program pages:**
  - Marshall "School Superintendent, Licensure", "Supervisor of Instruction, Licensure", "Social Service and
    Attendance, Certificate/Licensure", "Mathematics, Teacher Certification";
  - UALR "Education Minor and Teacher Licensure", "Political Science with Education Licensure", "National Cyber
    Teaching Academy Certification".

  These are the closest the catalogs come to a CTDL License or Certification offered by the institution itself.
- **Program pages whose name is a licensed occupation:** AVC "Licensed Vocational Nursing Cert" and "Real Estate
  Salesperson Certificate". CCSF "VOCN – Vocational Nursing – Licensed" is a course subject.
- **UARK, where "certification" is everywhere** (98 pages, 700 hits):
  - every course page carries a promo block ("Pharmacy Technician Certification", "Acidified Foods Certification",
    "Retort Processing Certification" appear on 29–64 pages each);
  - the healthcare courses each name a national certification exam.

  The distinct named certifications and licences per catalog are listed in `tables.md`, "Named certifications and
  licences" (a regex-based list, so a few entries are fragments).

#### Diploma (74 pages)

- **High-school diploma, GED, HiSET or IB as an admission requirement:** 194 of the 353 hits.
- **The diploma document:**
  - Marshall's "Diploma Fee – Certificate 15.00 / Associate 50.00 / … / Doctoral 100.00";
  - WVU's "Graduation and Diploma" application;
  - "a single diploma with all majors listed will be issued".
- **Nursing "diploma programs"** as an entry route (RN to BSN).
- **One real diploma credential:** CCSF `programs/general-education/1800/1818` "**CCSF High School Diploma
  Program**" (a program page: "to qualify for the CCSF HS Diploma, a student must have completed…"), and the
  noncredit TRST course page that leads to it ("…City College of San Francisco Diploma"). In CTDL terms this is a
  Secondary School Diploma.

**Bottom line on rare subtypes:**

| Subtype | Instances found |
|---|---|
| Badge | One real badge program (WVU Honors in Action) and one honors badge (Marshall Dean's/President's List) |
| Micro-credential | Mentioned only (Marshall, WVU) |
| Apprenticeship | One AVC apprenticeship certificate; CCSF teaches a union apprenticeship |
| Diploma | One (CCSF HS Diploma) |
| License / Certification offered by the institution | A handful of licensure and teacher-certification programs at Marshall and UALR, and UARK's food-safety certifications |

Everything else is a third-party credential the page prepares for.

---

## 4. Crawl coverage against each catalog's own program listing

For each catalog, its own "all programs" page was found in the crawl, its program entries were read (links, or for
CCSF the rows of a table with no per-program link), and each entry was matched to the crawled pages.

| Catalog | Listing page(s) in the crawl | Entries | Crawled as program page | Crawled as another kind | **Missing from crawl** | Program pages not on the listing |
|---|---|---|---|---|---|---|
| AVC | `catalog/2026-27/allprograms` | 197 | 197 | 0 | **0** | 0 |
| CCSF | `catalog/iq/programs/all-by-department` (a table of Program Title, Program Type) | 331 | 330 | 1 | **0** | 0 |
| Marshall | `undergraduate/programs-az`, `graduate/programs-az` | 559 | 559 | 0 | **0** | 16 |
| UALR | `content.php?catoid=43&navoid=5048` (undergraduate, by degree), `catoid=42&navoid=4919` (graduate) | 313 | 313 | 0 | **0** | 5 |
| WVU | `programs` (Academic Programs) | 614 | 602 | 12 | **0** | 3 |
| UARK | `?cmd=programs`, `?cmd=courses` | 123 | – | 123 (117 course, 6 other) | **0** | – |

**No catalog is missing a listed program, CCSF included.** The CCSF crawl stopped with 437 URLs in its frontier, but
every one of the 331 rows on CCSF's program list is in it. The missing pages must be other kinds, which the frontier
supports (`crawls.md`). Matching CCSF needed care:

- 324 rows matched by title and type, 32 of them fuzzily, because the listing abbreviates titles ("Auto Body
  Repair/Refinishing" vs "Auto Body Repair and Refinishing – AS Degree").
- 7 were matched by hand. These are recorded in `analyze.py` `CCSF_MANUAL` with the reason:
  - 4 have different wording (Basic Fire Academy, Cal-GETC, CCSF HS Diploma, Fundamentals of Technical Support);
  - 2 program pages render with no title ("Computer Programming: C++" and "Auto Hybrid and EV Tech", both named
    "View - CurriQunet META");
  - **Motorcycle Technician (AS)** was saved almost empty, so it's in the crawl but the Studio doesn't count it as a
    program page. That's the one "crawled as another kind".

**Program pages that aren't on the listing:**

- **Marshall (16):**
  - sub-pages of a listed degree: three D.B.A. "Area of Emphasis" pages, five Biomedical Research Ph.D. areas, and
    Clinical Translational Science M.S. areas;
  - "Mathematics, Teacher Certification", "Teaching, M.A.T.", "English Education 5-Adult Teaching Specialization".
- **UALR (5):** the Law catalog (`catoid=44`): "Juris Doctor Law Degree (Full-Time / Part-Time)", "Master of Studies
  in Law" and two curriculum pages. Neither listing covers law.
- **WVU (3):** "Computer Science, M.S.C.S., Ph.D.", "Social Work" and "Pre-Pharmacy".

**Listed by WVU but not Studio program pages (12):**

- minors with no `sc_courselist` table (`minors/english`, `philosophy`, `religious_studies`, and the WVU Tech English
  minor);
- `undergraduatecertificate/globalcompetency`;
- department pages for Animal and Nutritional Science and Biochemistry (two copies);
- college pages (`collegeofbusinessandeconomics`, `schoolofdentistry`, `biomedicalsciencesgraduateprograms`,
  `cocurricularprograms`).

For Credential these need a look: they're credentials whose only page fails the Studio's program rule.

**UARK's listing** is the course catalog. Its 123 entries are 117 course pages plus six landing pages: Acarology,
Better Process Control School, Data Science, Razorback AgCademy, Credit for Prior Learning, and a demo course. The 31
"Browse Our Courses" category, keyword and funding pages are byte-for-byte the same list, because the filters are
applied in the browser.

**Limit of this check.** It finds programs that the catalog lists and the crawl lacks. It can't find a credential
that appears on no listing, such as AVC's course-level certificates of completion. The sample in §5 is what measures
those.

---

## 5. Sampling plan for estimating misses

**Question.** Among the pages the sweep did **not** flag, what share actually holds a credential?

**Design.** For each catalog:

1. Take a simple random sample of its non-candidate pages. Login walls are left out because they have no content.
2. Size it with the zero-failure hypergeometric rule: the smallest n such that, *if* 5% or more of that catalog's
   non-candidate pages held a credential, the sample would contain at least one with probability ≥ 95%.
3. Finding **0** in the sample then gives a **95% upper bound of about 5%** on the miss rate. The finite population
   makes WVU's and CCSF's n smaller than the textbook 59.

The seed is `20261207`, so the sample is reproducible from `analyze.py`.

| Catalog | Non-candidate pages | Sample n | Sample by kind | 95% upper bound with 0 misses found | with 1 | with 2 |
|---|---|---|---|---|---|---|
| AVC | 1,168 | 57 | course 55, department 1, other 1 | 5.0% | 7.9% | 10.4% |
| CCSF | 171 | 48 | course 28, other 10, index 8, people 2 | 4.7% | 8.2% | 11.1% |
| Marshall | 317 | 53 | course 41, department 6, index 4, other 1, people 1 | 4.7% | 7.9% | 10.7% |
| UALR | 3,266 | 58 | course 56, index 2 | 5.0% | 7.8% | 10.4% |
| WVU | 112 | 44 | other 17, department 13, index 10, course 3, people 1 | 4.5% | 8.0% | 11.6% |
| UARK | 129 | 44 | course 28, index 13, other 3 | 4.7% | 8.5% | 11.6% |
| **All** | 5,163 | **304** | | | | |

**How to do the check.**

1. Open each row's `local_html` (or `url`).
2. Fill `holds_credential` (y/n), `credential_names` and `note`.
3. A page "holds a credential" if it names a specific award that a learner can earn from this offering or institution:
   a degree, certificate, certificate of completion, badge, licence or certification program. A prerequisite or a
   third-party exam the course prepares for doesn't count. Record those in `note`.
4. With k misses in a catalog, the bound is `analyze.hyper_upper(k, n, N)`. The table above gives k = 0, 1 and 2.

**Where misses are most likely.** These are the places to read most carefully:

- **AVC and UALR course pages.** Their samples are almost all course pages, because course pages make up nearly all
  of their non-candidates. A course that grants its own certificate without saying "earn" or "receive" is the
  expected miss.
- **UARK course pages** that never say "certificate" (the S5 signal).
- **WVU department and minor pages** without `sc_courselist`.

If the per-catalog bound isn't tight enough for the 90% target, add a stratified top-up of department, other and
UARK course pages rather than enlarging the course-page sample.
