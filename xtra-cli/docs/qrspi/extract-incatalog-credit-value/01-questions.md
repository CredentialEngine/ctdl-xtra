# Q — Questions: extraction for In Catalog and Credit Value

Phase 1 of QRSPI (questions, research, structure, plan, implement) for **adding xtra-cli extractors for four Course
properties** that have golden data but no extractor:

| Property (sheet path) | Studio label | Extractor file it would be |
|---|---|---|
| `ceterms:inCatalog` | In Catalog | `ceterms/ceterms_inCatalog.py` |
| `ceterms:creditValue>schema:value` | Credit Unit Value | `ceterms/ceterms_creditValue__schema_value.py` |
| `ceterms:creditValue>schema:minValue` | Credit Unit Min Value | `ceterms/ceterms_creditValue__schema_minValue.py` |
| `ceterms:creditValue>schema:maxValue` | Credit Unit Max Value | `ceterms/ceterms_creditValue__schema_maxValue.py` |

File names follow `common.keys.property_key`: `>` becomes `__`, `:` becomes `_`. The `xtra catalog extract` command
refuses a module whose name doesn't match its `PROPERTY` (`src/xtra/catalog/extract.py`, `_named_for`).

- Asked by: Seth Alt, Slack, 2026-12-01 8:53. He asked for the three Credit Value parts, then suggested In Catalog as
  an easier start.
- Issues: [#451](https://github.com/CredentialEngine/ctdl-xtra/issues/451) "Run evals on In Catalog",
  [#452](https://github.com/CredentialEngine/ctdl-xtra/issues/452) "Run evals on Credit Value". Both are open. Jared
  says the golden data for both is promoted in all five catalogs (comments of 24 and 25 Nov).
- Asked: 2026-12-01. Each question has a **Default**. Research works from the default until you answer.

---

## What I already looked at

1. **An In Catalog extractor already exists, but it was never committed.** It was written and scored on 25 Nov. It
   lives in worktree `some-tasks-open-github-b5412248`, branch `run-cdtl-evals-reports-b5412248`. Four files are
   modified and two are new:

   | File | Change |
   |---|---|
   | `xtra-cli/src/implementations/extract/ceterms/ceterms_inCatalog.py` | new, 50 lines: the value is `page.url`, the address the crawl recorded (strategy `page_url`) |
   | `xtra-cli/tests/implementations/extract/ceterms/test_ceterms_inCatalog.py` | new, 74 lines |
   | `xtra-cli/src/implementations/score_extraction_match.py` | `PAGE_ADDRESS_PROPERTIES = {"ceterms:inCatalog"}`, so `is_implied()` no longer skips it |
   | `xtra-cli/tests/implementations/test_score_extraction_match.py` | tests for the above |
   | `xtra-cli/tests/xtra/catalog/test_extract.py` | the extractor list now includes inCatalog |
   | `golden-dataset-studio/src/golden_datasets/scores.py` | `is_implied()` calls xtra's version; `RecordsStore.reports()` prefers today's per-property reports over an old `extract-report.json` (AVC had both) |

2. **This is the "inferred" problem.** In Catalog isn't printed on the page. Its golden values have
   `location: null`, and the scorer reads that as *implied*: not on the page, so not scored (PR #343). As a result, In
   Catalog scored nothing at first. The uncommitted change exempts In Catalog from that rule, because its value is the
   page's own address.

3. **The 25 Nov run scored well.** It ran against the five catalogs' crawls in Azure `xtra-cli-output`:
   - Golden (human-reviewed): 69/69 exact.
   - Silver (rule-matched): 12,811 of 34,826 exact, and 34,826/34,826 exact or partial.
   - WVU's partials differ only in scheme. The golden value is `https://catalog.wvu.edu/graduate/collegeofappliedhumansciences/`,
     and xtra wrote `http://…` (similarity 0.992).
   - WVU's 30 human-approved values belong to courses outside WVU's golden sample, so they were scored as silver.

   The numbers went into Jared's running-notes doc. That doc's WVU row still says "scoring".

4. **In Catalog replaces Subject Webpage on catalog pages.** On 5 Nov, Jared marked six Marshall Subject Webpage values
   ✕: *"When a resource is in a clearly defined catalog, use the property ceterms:inCatalog instead of
   ceterms:subjectWebpage for the page URL."* There's no `ceterms_subjectWebpage.py` extractor yet.

5. **Credit has been extracted before, but not as one-property extractors.** PR #344 (28 Oct) split a printed range
   into `creditMinValue`/`creditMaxValue` in the old single `extract.py`. That file is gone. Two pieces survive:
   - `discover_rules.credit_amounts("1-3 credits")` returns `("1", "3")`. Next to it are `CREDIT_VALUE_RE`,
     `LECTURE_LAB_CREDIT_RE` and `total_credits_line`.
   - `src/lib/FIELD_INVENTORY.csv` has the old labeling rule: *"A single printed credit is one value. Do not emit
     min/max unless the page prints a range or both bounds."*

6. **Issue #452 lists four parts. Seth listed three.** #452 also has `ceterms:creditUnitType`, a vocabulary concept
   (Academic Unit, Credit Hour, …), and Jared's 25 Nov comment says it has golden data too.

7. **The extract framework reads one value per occurrence.** Each module declares `PROPERTY`, `CLASS` and
   `read(occurrence, page) -> Reading`, and every file holds one `value`. The only class it knows is `ceterms:Course`
   (`CLASSES = {COURSE}`). Learning Program credit is a separate issue
   ([#529](https://github.com/CredentialEngine/ctdl-xtra/issues/529)).

8. **Seth is reorganizing the code these files go into.** He's applying Rohit's feedback on the layout of the
   extraction and scoring files and folders. The path Seth gave, `/src/implementation/extract/ceterms/`, is today's
   `xtra-cli/src/implementations/extract/ceterms/`.

---

## Questions

### Scope and sequencing

**Q1. Do we commit the 25 Nov In Catalog work as is, or rewrite it?**
Default: move it into this branch as is: the extractor, its test, the scorer exemption and the two Studio
`scores.py` fixes. Then re-run and re-score the five catalogs to confirm the numbers.

**Q2. One PR or two?**
Default: two. First In Catalog, since it's nearly done and closes #451. Then Credit Value for #452.

**Q3. Is `creditUnitType` in scope?**
Default: no, only the three numbers Seth listed. `creditUnitType` maps a printed word ("units", "credit hours") to a
vocabulary concept, so it needs its own value rules. It gets its own follow-up.

**Q4. Course only, or Learning Program too (#529)?**
Default: Course only. The framework knows only `ceterms:Course`, and Learning Program golden data is a separate effort.

**Q5. How do we avoid colliding with Seth's restructure?**
Default: build in today's layout from `main`, keep the PRs small, and tell Seth which files they touch so he can
rebase or move them.

### In Catalog

**Q6. Is "the address the crawl recorded" the right value everywhere?**
It's the course's own page on eLumen and Acalog, and the listing page on CourseLeaf and CurriQunet. Default: yes,
because that's what Jared's golden values hold. Research checks one golden value per catalog against the extractor.

**Q7. What do we do about http vs https (WVU)?**
Options:
- (a) Write the address as crawled and accept partial matches.
- (b) Write it with `https` when the site serves https.
- (c) Have the scorer treat a scheme-only difference as exact.

Default: (a) for now. The doc already shows the partials. Raise it with Jared.

**Q8. How should the scorer know a property's value is the page's address, not text on the page?**
Default: a hard-coded `PAGE_ADDRESS_PROPERTIES` set in the scorer, as on 25 Nov. The other option is a flag on the
golden field (the Studio rule already says `source: page_url`). That's cleaner but touches the Studio's golden format.

**Q9. Is Subject Webpage in scope?**
Jared moved the page URL from Subject Webpage to In Catalog on catalog pages. Default: no. Note it on #451 as a
follow-up.

### Credit Value

**Q10. Which part gets the number?**
Default, per the old labeling rule:

| Printed | `schema:value` | `schema:minValue` | `schema:maxValue` |
|---|---|---|---|
| "3 units" | 3 | — | — |
| "1-3 units" | — | 1 | 3 |

Research must confirm this against the golden records of all five catalogs before any code is written.

**Q11. What if a course prints more than one credit amount?**
Examples: lecture and lab hours ("3 units: 2 lecture, 1 lab"), a total line, or semester and quarter credits. And
can one course have more than one Value Profile in the golden data? The framework writes one value per file. Default:
one Value Profile per course, holding the course's total credits. Research reads the golden data for each case it
finds.

**Q12. What should a value look like?**
For example "3", "3.0", 3, "0.5" or ".5". Default: match the golden value exactly. Research records how each catalog's
golden data writes it and what the scorer compares (string or number).

**Q13. Should the three extractors share one parser?**
Default: yes. A shared `course_credits(occurrence, page)` helper, next to `course_code` in `extract_course.py`, built on
`credit_amounts` and `CREDIT_VALUE_RE`, so value, min and max always agree. That's how `codedNotation` and
`identifier` share `course_code`.

**Q14. How far should we generalize from the five catalogs?**
Seth has been asking Claude to borrow each catalog's Studio rule and generalize it. Default: same approach. Read the
five Credit Value rules and their golden values, then write platform-neutral rules (the credits field the platform
marks up, then the text) with fixture tests from real pages on each platform.

### Scoring and reporting

**Q15. Does scoring already handle a nested path like `ceterms_creditValue__schema_minValue`?**
Default: assume yes (Studio's `xtra_paths.py` names that key). Research confirms it with one score run.

**Q16. Is "scored and posted" part of this work?**
#451 and #452 both ask for an extraction run, a scoring run, posted results, and a look at the misses. Default: yes.
Run on the five catalogs, post the table to the issue in the doc's format (golden/silver × exact/exact-or-partial),
and list the misses.

**Q17. How do we tell Seth?**
Default: reply in his thread that In Catalog already has an extractor waiting to be committed, and that we'll open
In Catalog first and Credit Value next.

---

## For research (R) to produce

- The 25 Nov diff, checked against today's `main`. Does it apply cleanly, and do its tests pass?
- For each of the five catalogs:
  - the Studio rule and three golden values for In Catalog, value, minValue and maxValue;
  - how each catalog prints credits;
  - the platform (eLumen, CurriQunet, Acalog, CourseLeaf, …).
- Every case where the golden data has more than one credit amount, or none, for a course.
- What the scorer does with nested paths, and with the value's type.
- What Seth's restructure changes, if he has pushed a branch.
