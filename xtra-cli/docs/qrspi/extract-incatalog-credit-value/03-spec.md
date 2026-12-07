# Spec: In Catalog and Credit Value extractors

Covers issues [#451](https://github.com/CredentialEngine/ctdl-xtra/issues/451) (In Catalog) and
[#452](https://github.com/CredentialEngine/ctdl-xtra/issues/452) (Credit Value). Written 2026-12-01 from Eric's answers
to [`01-questions.md`](01-questions.md). Proof images are in [`images/`](images/).

## Scope: Seth's four properties

Seth listed these in Slack on 2026-12-01. All four are in PR 2:

| Seth's list | Property path (sheet + golden data) | Extractor file |
|---|---|---|
| `ceterms:creditValue>schema:value` | same | `ceterms_creditValue__schema_value.py` |
| `ceterms:creditValue>schema:minValue` | same | `ceterms_creditValue__schema_minValue.py` |
| `ceterms:creditValue>schema:maxValue` | same | `ceterms_creditValue__schema_maxValue.py` |
| `ceterms:creditValue>schema:creditUnitType` | **`ceterms:creditValue>ceterms:creditUnitType`**: the unit type is a `ceterms:` term, not a `schema:` one | `ceterms_creditValue__ceterms_creditUnitType.py` |

Two PRs from `main`, one after the other. Build in today's layout (`xtra-cli/src/implementations/extract/ceterms/`).
Send Seth the file list, since he's reorganizing these folders.

## Decisions

| # | Question | Answer |
|---|---|---|
| Q1 | Printed text or number? | **Both.** `value` holds the number; `raw_text` keeps the printed text. Scoring compares numbers. **Jared confirmed (12:15), on one condition: fractional values keep their decimal (0.5, 2.5).** |
| Q2 | Shared reader or independent extractors? | One file per property, all calling one shared credit reader. |
| Q3 | AVC: header line or Units box? | Header line (`p.header-x-meta`). Both agree on all 1,062 AVC records. |
| Q4 | Is "3,4 Hours" a range? | **Yes, min/max.** Jared confirmed (12:15): the catalog gives no guidance, so he labeled choices as ranges. |
| Q5 | `creditUnitType` too? | Yes, a fourth extractor. |
| Q6 | Search the rest of the course text when the usual spots are empty? | Yes. Wrong values found later get fixed later. |
| Q7 | PRs | Two: In Catalog first, then Credit Value. |
| Q8 | Wait for Seth's reorganization? | No. Build now on a branch from `main`. |
| Q9 | Score and post results? | Yes, on #451 and #452. |
| — | How exact must the patterns be? | A naive extractor is fine. A candidate value is good, and a miss is acceptable. Keep the patterns simple. |

---

## PR 1: In Catalog (#451)

The work was done and scored on 2026-11-25 but never committed. It's in worktree `some-tasks-open-github-b5412248`,
branch `run-cdtl-evals-reports-b5412248`. Copy it onto a new branch from `main`.

| File | Change |
|---|---|
| `xtra-cli/src/implementations/extract/ceterms/ceterms_inCatalog.py` | new: `value = page.url`, strategy `page_url` |
| `xtra-cli/tests/implementations/extract/ceterms/test_ceterms_inCatalog.py` | new |
| `xtra-cli/src/implementations/score_extraction_match.py` | `PAGE_ADDRESS_PROPERTIES = {"ceterms:inCatalog"}`; `is_implied()` no longer skips them (their golden values have `location: null` because the value is the page's address, not text on it) |
| `xtra-cli/tests/implementations/test_score_extraction_match.py` | tests for the above |
| `xtra-cli/tests/xtra/catalog/test_extract.py` | the extractor list includes inCatalog |
| `golden-dataset-studio/src/golden_datasets/scores.py` | `is_implied()` calls xtra's; `RecordsStore.reports()` prefers per-property reports over an old `extract-report.json` (AVC had both) |

**Behavior.** The value is the address the crawl asked for. At WVU that's `http://…`, while golden has `https://…`, so
those values score partial. Leave it as is and note it on #451.

**Done when**
- `make test` (or `uv run pytest`) passes in `xtra-cli` and `golden-dataset-studio`.
- Extraction is re-run on the five catalogs with the 2026-11-20 discovery runs, and re-scored.
- The table on #451 matches 25 Nov: golden 69/69 exact. The silver row and its WVU footnote are updated
  (WVU's 30 approved values sit outside its golden sample).

---

## PR 2: Credit Value (#452)

### Files

| File | What |
|---|---|
| `src/implementations/extract_credit.py` | **new, the shared reader.** `course_credits(occurrence, page) -> CreditReading \| None`. `CreditReading` has `printed` (the credit text, e.g. `"1-4 Credit hours"`), `value`, `min`, `max` (numbers or None), `unit` (the unit word as printed) and `strategy`. |
| `src/implementations/extract_platform.py` | `CREDIT_SELECTORS`: the credit element each platform prints, next to the existing `COURSE_BLOCK_SELECTORS` |
| `extract/ceterms/ceterms_creditValue__schema_value.py` | `PROPERTY = "ceterms:creditValue>schema:value"` → `reading.value` |
| `extract/ceterms/ceterms_creditValue__schema_minValue.py` | → `reading.min` |
| `extract/ceterms/ceterms_creditValue__schema_maxValue.py` | → `reading.max` |
| `extract/ceterms/ceterms_creditValue__ceterms_creditUnitType.py` | → `reading.unit` |
| `src/implementations/extract_run.py` | `resource_value()` also writes `raw_text` (the Reading already has it). This is additive, and every property gets it. |
| `src/implementations/score_extraction_match.py` | credit numbers compare as numbers (below) |
| `tests/implementations/extract/ceterms/test_ceterms_creditValue__*.py` + `tests/implementations/test_extract_credit.py` | fixture pages and trap cases |
| `tests/fixtures/html/extract/course/credit-*.html` | trimmed real pages, first line `<!-- Trimmed from <url> -->` (the `extract_doubles` convention) |

File names follow `common.keys.property_key`: `>` becomes `__` and `:` becomes `_`. `xtra catalog extract` refuses
a module whose name doesn't match its `PROPERTY`.

### Finding the credit text (`course_credits`)

Look inside the course's own occurrence only. Try these in order and stop at the first hit:

1. **Platform spot** (`CREDIT_SELECTORS`): CourseLeaf `span.credits`, `.detail-hours_html`, `.courseblockhours`;
   CurriQunet `.course-unit-range`; eLumen `p.header-x-meta`.
2. **CourseLeaf title tail**: `.courseblocktitle` ends with `N Hours.`, `N-M Hours.` or `N,M Hours.` (WVU).
3. **Amount + credit word** anywhere in the course: `4 Units`, `3 Credits`, `Three credit hours`, `5 Credit(s)`,
   `.5 - 2 Units`, `One, two, or three credit hours`.
4. **Credit label + amount**: `Credit(s): 3`, `Credits: 1`, `Credits 2`, `Credits Hours: 3`, `credits | 3`.
5. **Amount + "hours"** anywhere in the course (Q6: search the rest of the text). This one is known to read contact
   hours at ATU ("Lecture three hours").

Guards, each from a real miss in the prototype:
- An amount over 50 is a course number, not credits: `LAWW 65863 Credits Hours: 3` must not read 65863.
- Rule 3 skips a match followed by `:` or `(s):`, which makes it a label for rule 4. Otherwise "GT-AH1Credit(s): 3"
  reads 1.
- An amount may follow a letter with no space, as in "Differences0 Units", but not a digit or a period.

### Splitting (`printed` → value / min / max / unit)

| Printed | value | min | max | unit |
|---|---|---|---|---|
| `3 Credit hours`, `3.0 Units`, `(1.0)`, `Three credit hours.` | 3 / 3.0 / 1.0 / 3 | – | – | as printed (`Credit hours`, `Units`, …) |
| `1-4 Credit hours`, `1.0 - 8.0 Units`, `(1.0-3.0)`, `One to nine credit hours` | – | first | last | as printed |
| `3,4 Hours.`, `Two or three credit hours` | – | first | last | as printed (Q4: a range, per Jared) |
| `One, two, three, or four credit hours` | – | 1 | 4 | as printed |
| `0.0 Units` | 0.0 | – | – | `Units` (zero is a value, not "no credits") |
| nothing found | – | – | – | – (reason `no_candidate`) |

- Numbers are JSON numbers. Whole numbers are written as integers (`"3"` and `"3.0"` are 3). Fractions keep their decimal (`".5"` is 0.5, `"2.5"` is 2.5), as Jared asked. The words zero–twelve become 0–12.
- The unit is the word as printed: `Hours`, `Credit hours`, `credit hours`, `Units`, `Credits Hours`. CurriQunet pages
  print no word, so their unit is `"credit"`, which is what CCSF's golden data holds.
- `raw_text` is the printed credit text, e.g. `"1-4 Credit hours"` or `"Three credit hours"`.

### Scoring change

Today `is_exact()` compares strings, so 3 against golden "3.0" or "Three" isn't exact. For the three number paths
(`ceterms:creditValue>schema:value|minValue|maxValue`), convert both sides with the same word/number conversion,
then compare: equal numbers are exact. `creditUnitType` stays a text comparison.

Also check the older credit code path in the scorer (`CREDIT_PROFILE_KEYS`, `_add_profile`), which treats a single
printed credit as both min and max. Golden doesn't do that: a single credit is `value` only, and min/max are absent.
Make sure per-property scoring of the new files doesn't go through it. Prove this with a test, and with one dry-run
score on CCSF before the full run.

If Jared answers Q1 with "keep the printed text", the only change is which field the three number extractors put
in `value`. Both are already computed.

### Tests

Trap cases, each a test, from real pages:

| Input | Expect |
|---|---|
| WVU `LAW 683.  Essay Writing Workshop 2.  1 Hour.` | value 1, unit `Hour` |
| WVU `CE 361.  Structural Analysis 1.  3,4 Hours.` | min 3, max 4 |
| Marshall `span.credits` "1-4 Credit hours" | min 1, max 4, value null |
| CCSF `(1.0-3.0)` | min 1.0, max 3.0, unit `credit` |
| AVC `1.0 - 8.0 Units` | min 1.0, max 8.0 |
| AVC `0.0 Units` | value 0.0 |
| UALR `Three credit hours.` | value 3, raw_text `Three credit hours` |
| UALR `One, two, three, or four credit hours` | min 1, max 4 |
| UALR law `Administrative Law - LAWW 65043 Credits Hours: 3` | value 3, not 65043 |
| Pueblo `ART 1112 - Art History…: GT-AH1 Credit(s): 3 Lecture Hour(s): 3` | value 3 |
| BCC `Study Strategies and Learning Differences0 Units, .5 - 6 hours lab` | value 0 |
| Atlantic Cape `Credits 1 Lab/Clinical/Field Study Hours 1` | value 1 |
| UALR MATH 40036 (no credits; description says "12 weeks (420 hours)") | all null: 420 is over the 50 guard. The prototype's extra last step, the old `CREDIT_VALUE_RE`, skipped the guard and read 420, so the spec has no step after rule 5. |

Plus one fixture page per platform seen (CourseLeaf ×3 styles, CurriQunet, eLumen, Acalog, Clean Catalog), checking
every course on it.

### Run, score, post

For each of the five catalogs and each of the four properties, use the same commands as In Catalog on 25 Nov
(`xtra catalog extract <property> --catalog-id … --run-id … --discovery-run-id 2026-11-20T16-28-37Z`, source and target
`xtra-cli-output`), then the Studio scorer. On #452, post one table per property (golden and silver × exact and
exact + partial, per catalog), plus a short list of misses grouped by cause.

### Done when

- Tests pass.
- On the golden catalogs, the extractors do at least as well as the prototype did: WVU, Marshall and CCSF 100% on all
  four properties; AVC and UALR ≥ 99%.
- The tables are posted on #452. Seth has the file list.

### Not in this work

- Learning Program credit values (#529).
- Splitting pages into courses on UCA and NJC (their pages come out as one occurrence).
- ATU's credits, which are only in the course number (HSCI 112**3**).
- Coastline's noncredit "27 Hours". It's read as printed, and Jared can decide later.
- Moving files into Seth's new layout.

## Answers from Jared (Slack, 2026-12-01 12:15)

The questions as sent: [`images/questions-for-jared.png`](images/questions-for-jared.png)


1. **Printed text or number?** "I think it's fine to convert the text to numbers as long as it retains the decimal point
   for any fractional values. Some courses are 0.5 or 2.5 credits, for example."
2. **Is "3,4 Hours" a range?** "I looked in the catalog for guidance on this and, finding none, interpreted it as a
   range, therefore using min/max value."

### Still open

- In Catalog at WVU: `http://` as crawled vs `https://` in golden.

## Built

| PR | What | Proof |
|---|---|---|
| #544 | score inferred golden values (`location: null`) | ![](images/544-before-after.png) |
| #546 | `ceterms:inCatalog` | ![](images/546-incatalog-url-to-value.png) |
| #547 | `ceterms:creditValue` (value, min, max, unit type) | ![](images/547-creditvalue-pages-to-values.png) |
| #545 | the Studio's copy of #544 | |
