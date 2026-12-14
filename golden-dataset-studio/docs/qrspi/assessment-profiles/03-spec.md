# Spec: Assessment Profile in the Golden Dataset Studio

The Studio's fifth class, `ceterms:AssessmentProfile`, with **Microsoft Learn** as its one catalog. Built on
[`01-questions.md`](01-questions.md) and [`02-research.md`](02-research.md). Written 2026-12-14.

**Every screenshot here is real.** They come from a prototype: a copy of the Studio in a scratch folder, running on
the 21-page crawl with the first rules in [`build/make_rules.py`](build/make_rules.py). Its code changes are in
[`build/prototype.diff`](build/prototype.diff), now applied with its tests (§7). The PR's two images, with their
golden JSON, are in [`images/`](images/), made by [`build/annotate.py`](build/annotate.py).

---

## 1. What one record is

**One exam.** CTDL's AssessmentProfile is "an assessment for a credential". A Microsoft certification is the
credential (`ceterms:Certification`), and the exam it requires is the assessment.

On Microsoft Learn each exam is printed as an **exam card** under "Schedule exam": `<div data-learn-uid="exam.az-305">`
with the exam's code and title, languages, retirement date and one paragraph on what it measures.
- An **exam page** (`/credentials/certifications/exams/az-305/`) has one card, its own.
- A **certification page** has one card per exam it requires: one for most, three for the Office Specialist
  umbrella certifications.
- The **hub** (`/credentials/`) has none.

**Every card is an occurrence of its exam.** The same exam on two pages is one record, keyed by the exam code, shown
once in the Records tab with "Values from 2 pages". The cards agree word for word (02-research).

In the crawl: 20 pages with cards, 24 cards, **17 exams**.

## 2. Properties

All seven rows of the sheet's tab are Phase 1. Required comes from CTDL's profile
(`src/Profiles/ceterms_AssessmentProfile.json`); External Identifier is required in the Studio as the record key.

| Property | Path | Tier | Multiple | Rule (first pass) | Example (AZ-400) |
|---|---|---|---|---|---|
| External Identifier | `ceterms:identifier` | Required, record key | | the code in the card's title | `AZ-400` |
| Name | `ceterms:name` | Required | | the card's title after "Exam AZ-400:" | Designing and Implementing Microsoft DevOps Solutions |
| Description | `ceterms:description` | Required | | the card's paragraph | This exam measures your ability to accomplish the following technical tasks: design and implement processes … |
| Subject Webpage | `ceterms:subjectWebpage` | Required | | the exam page, from the card's `data-learn-uid` | https://learn.microsoft.com/en-us/credentials/certifications/exams/az-400/ |
| Life Cycle Status Type | `ceterms:lifeCycleStatusType` | Required | | an exam page's Warning: "will retire" → Ceasing, "retired" → Ceased; else Active | Ceasing |
| Language | `ceterms:inLanguage` | Required | ✓ | the card's Languages line, one value per language | English, Japanese, Chinese (Simplified), … (10) |
| In Catalog | `ceterms:inCatalog` | Phase 1 | | none: Microsoft Learn has no catalog page | — |

CTID, Owned By (Microsoft) and a location are also CTDL-required. None is on the sheet's tab or read from a page;
they are added when the records are transformed for the Registry (01-questions A2, C4).

## 3. The catalog

![Real: the home page with Classes set to AssessmentProfile. Microsoft Learn is the one catalog, 24 occurrences per column](screens/p1-home.png)

- **Registered in `catalogs.KNOWN`:** short name `mslearn`, name "Microsoft Learn", institution "Microsoft", logo
  `microsoft-learn.png` (Microsoft Learn's own favicon). `not_sources` lists the other four classes, so their
  columns say "Not a Course source".
- **The row shows "Microsoft",** the institution, as the other rows show theirs. The top bar shows "Microsoft
  Learn".
- **Added with Add a catalog,** or `golden-datasets crawls add learn-microsoft-com-en-us-credentials`.

## 4. The Rules tab

![Real: Rules tab, External Identifier. The class's 9 rules on the left, one row per exam card, the card highlighted in the page](screens/p2-rules.png)

Nine rules, as for every class: one page rule, one record locator, seven properties.

- **Pages with exams** (page rule): a URL under `/credentials/certifications/` with at least one exam card.

![Real: the page rule. 20 pages, certification pages among them, each with its cards outlined](screens/p6-rules-page.png)

- **Assessment blocks** (record locator): every `[data-learn-uid^="exam."]`. Its title is the Studio's own, built
  from the definition.
- **Life Cycle Status Type** reads the whole page. When it finds no Warning, the value is the fallback, Active, and
  the pane says the rule "found nothing here and makes no claim". That is the existing wording for a fallback.

![Real: Life Cycle Status Type. AZ-400 reads Ceasing from its exam page's Warning](screens/p4-rules-lifecycle.png)

- **Language** is a list, reviewed item by item, with "+ Add a missing language".

![Real: Language on MB-240. Eight languages, each its own value](screens/p5-rules-language.png)

## 5. The Records tab

One entry per exam, named by its Name, with its code underneath. The search box reads "Find a assessment by name
or identifier" (see §8).

![Real: Records tab, AZ-802, with its card highlighted on its exam page](screens/p3-records.png)

An exam printed on two pages shows both pages' values, each marked "other page", and the page pane has a tab per
page:

![Real: AZ-305, found on its exam page and on the Azure Solutions Architect certification page](screens/p7-records-az305.png)

An exam with no exam page in the crawl is reviewed on the certification page that prints it:

![Real: MO-100, one of three cards on the Office Specialist Associate (Office 2019) page](screens/p8-records-mo100.png)

## 6. Golden data

The same format as every class (`golden.py` `PAGE_FORMAT`): one JSON file per page, holding the records found on it.
Folder: `<golden root>/assessmentprofile/<catalog>/<crawl>/<page stem>/<page stem>.json`.

The examples in [`examples/`](examples/) were written from the prototype's extracted values, before any review:
- [`golden-mslearn-exam-az-400.json`](examples/golden-mslearn-exam-az-400.json): an exam page, one record;
- [`golden-mslearn-exam-az-305.json`](examples/golden-mslearn-exam-az-305.json) and
  [`golden-mslearn-certification-azure-solutions-architect.json`](examples/golden-mslearn-certification-azure-solutions-architect.json):
  one exam, two pages;
- [`golden-mslearn-certification-office-specialist-associate-2019.json`](examples/golden-mslearn-certification-office-specialist-associate-2019.json):
  one page, three records.

AZ-400, shortened:

```json
[{"golden_record_id": "AZ-400", "fields": [
  {"ctdl_property": "ceterms:identifier", "property": "External Identifier", "value": "AZ-400",
   "source_url": "https://learn.microsoft.com/en-us/credentials/certifications/exams/az-400/",
   "location": {"css_path": "article … > h3:nth-of-type(1) > a:nth-of-type(1)", "char_start": 5, "char_end": 11}},
  {"ctdl_property": "ceterms:name", "property": "Name", "value": "Designing and Implementing Microsoft DevOps Solutions", "…": "…"},
  {"ctdl_property": "ceterms:description", "property": "Description", "value": "This exam measures your ability to accomplish …"},
  {"ctdl_property": "ceterms:subjectWebpage", "property": "Subject Webpage", "value": "https://learn.microsoft.com/en-us/credentials/certifications/exams/az-400/"},
  {"ctdl_property": "ceterms:lifeCycleStatusType", "property": "Life Cycle Status Type", "value": "Ceasing"},
  {"ctdl_property": "ceterms:inLanguage", "property": "Language", "value": "English"},
  {"ctdl_property": "ceterms:inLanguage", "property": "Language", "value": "Japanese"}, "… 8 more languages"]}]
```

- **`golden_record_id` is the exam code**, the record's External Identifier (issue #368).
- **Approval:** once a person approves, each field gains `approval`, `approved_by` and `approved_at`, as in
  `competencies/examples/golden-avc-course-weld265.json`.
- **A page with no exam card has no file,** as for every class: `/credentials/` writes nothing.
- **Language is one field per language,** as every multiple-value property is.

## 7. Code changes

From the prototype ([`build/prototype.diff`](build/prototype.diff)), plus the tests:

1. **The class.** `classes.py`:
   - the `assessmentprofile` entry, `id_prefix` `assessment`, `learning_type=False`;
   - `ASSESSMENT_PROFILE_REQUIRED`;
   - `ASSESSMENT_PROFILE_SCOPE`, a draft of four lines: one exam per record, keyed by its code; not practice or
     renewal assessments; each class extracts on its own.
2. **Properties.** `properties/assessmentprofile.csv` from `properties sync`
   ([`build/assessmentprofile.csv`](build/assessmentprofile.csv) is the prototype's).
3. **Names.**
   - `routes_review.py`: "Pages with exams", its subtitle, and the noun "assessment / assessments";
   - `router.ts`, `types.ts`, `klass.ts`, `rules/logic.ts`: the slug and its words.
4. **The catalog.** The `KNOWN` entry and `web/public/logos/microsoft-learn.png`.
5. **Three fixes any non-Course catalog needs** (02-research B8):
   - `crawls add` skips xtra-cli's `pages/skipped/`;
   - the home page counts the class the catalog has rules for, and Open → goes there;
   - the page pane sends `?class=`.
6. **First rules.** [`build/make_rules.py`](build/make_rules.py) → `rules/mslearn.json`, published with `rule
   publish --class assessmentprofile -c mslearn`.
7. **Tests.** The class-list tests (`test_learning_programs.py`, `picker.test.tsx`, `CatalogPicker.test.tsx`,
   `classes.test.tsx`), plus one test for each of the three fixes.

xtra-cli is unchanged. It doesn't extract Assessment Profile, and the Studio works without it, as it does for
Credential.

## 8. Decisions for Seth

Each has the prototype's choice, which this spec assumes.

1. **An exam on two pages.** *Prototype:* every card is an occurrence; the exam is one record found on both pages.
   The alternative is to keep only cards on the exam's own page. That drops MO-100, MO-200 and MO-300 here, and most
   exams in a full crawl (63 of 77 have no exam page).
2. **Name.** *Prototype:* the title without the code ("Designing Microsoft Azure Infrastructure Solutions"), as the
   sheet keeps them apart. The Registry's DP-800 record puts the code in the name.
3. **Language.** *Prototype:* the exam's languages, as Microsoft names them ("Chinese (Simplified)"). The page's
   own `lang` (en-us) is not used.
4. **Life Cycle Status on a certification page.** *Prototype:* Active unless the exam's own page warns. That leaves
   AZ-400 Ceasing on its exam page and Active on the DevOps Engineer page. The alternative is to also read a
   certification page's Warning when it names the exam ("This certification, related exam … will be retired"). That
   gets AZ-400 right, but it also marks 77-726, 77-728 and 77-729 Ceased from "Office Specialist: 2016 Master",
   while their own pages say "Retirement date: none".
5. **Subject Webpage for an exam with no exam page.** *Prototype:* always `…/exams/<code>/`, which is a 404 for
   DP-800. The alternative is the page the card is on, which then differs between an exam's two pages.
6. **The record noun.** *Prototype:* "assessment", the CTDL word, which gives "Find a assessment". "Exam" reads
   better and is Microsoft's word.
7. **Scope.** Applied Skills (37, no code), practice assessments (44) and certifications without an exam card stay
   out.

## 9. Not in this spec

- **A full Microsoft Learn crawl.** Today's is 21 pages, written locally to `~/xtra-cli-output/`, not to Azure. The
  full crawl (about 90 certification and exam pages) is the recipe in
  [`research/microsoft-learn-crawl.md`](research/microsoft-learn-crawl.md).
- **DP-800**, the sheet's sample: its certification page was skipped by the crawl's include pattern. Left out, as
  Seth said (2026-12-14).
- **Owned By, CTID, location:** at transformation, not in the Studio.
