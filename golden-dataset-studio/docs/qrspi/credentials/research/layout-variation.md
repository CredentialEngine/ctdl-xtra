# Do credential subtypes need their own rule sets? Layout variation across subtypes and catalogs

Research for Q1 in `../answers-pass2.md`: the menu entry is **Credential**, and subtypes are labels set in the page
labelling step, *if* the evidence shows one rule set captures every type. This note gives that evidence: a metric
and charts of how different credential page layouts are across subtypes, within a catalog and across catalogs.
Written 2026-12-07. Read-only against the six crawls; nothing was written to Azure.

## Verdict

**The evidence supports one Credential rule set per catalog.** Two credential pages in the same catalog share
78% of their page structure when they have the same subtype and 51% when they don't (65% of the overlap kept).
Two credential pages from different catalogs share 3%. A Course page in the same catalog shares 12%. So the
catalog (its platform and template) decides the layout, and the Studio already handles that with per-catalog
rulesets. Inside one catalog section (graduate or undergraduate catalog, WVU campus), the gap narrows to
0.80 vs 0.63. Where a rule would read each property agrees at 94-100% for Name and Credential Type in four of six
catalogs (WVU Name 88%, UARK Credential Type 79%), and at 87-100% for Description in five of six (Marshall 72%).
The exceptions are specific and fixable inside one rule set, and only one
of them follows the subtype. **WVU prints a certificate's name in an `h2` ("Graduate Certificate in Applied
Biostatistics") under a field-only `h1` ("Applied Biostatistics")**, on 47 of 50 certificate pages and almost no
degree page. That needs one extra Name rule scoped to WVU certificate pages, not a separate class. The others
follow page kind or missing text, not subtype: credentials printed on course pages (AVC, UARK); Marshall B.A.
pages with no overview paragraph; WVU pages that don't print a Major Code.

## Method in plain words

1. **Label every credential (Step A).** Each of the 2,190 candidate pages from `inventory.md` was read, and each
   credential that is the subject of the page, or of a section of it, became one row of `credentials-draft.csv`.
   That gives 2,373 rows: 1,824 credentials, 525 program parts (minors, emphases, endorsements) and 24 unclear.
   The subtype comes from the credential's **printed name only** (the product owner's rule, Q4 + Q9 b):
   - the CTDL class comes from the award words;
   - the most generic class those words support is used;
   - plain Credential is never used, and nothing comes from unit counts.

   The award-word to class table is `scripts/subtype_map.csv`, 64 ordered patterns, for review. Examples:
   - "Certificate of Achievement", "Graduate Certificate" and "Technical Certificate" → `ceterms:Certificate`;
   - "Post-Master's Certificate" → `ceterms:PostMasterCertificate`;
   - "M.Acc.", "M.B.A." → `ceterms:MasterDegree`;
   - "AA-T" → `ceterms:AssociateOfArtsDegree`;
   - "Ph.D." → `ceterms:ResearchDoctorate`;
   - "Pharm.D.", "D.N.P." → `ceterms:ProfessionalDoctorate`;
   - "Accelerated Graduate Degree" → `ceterms:Degree`.

   Minors, emphases, concentrations, tracks, specializations and endorsements become `not_credential:<part>`. A
   part word *before* the award keeps the award ("Biology, General Biology Concentration, B.S." is a B.S.). A part
   word after it, or "Emphasis in M.A.", makes the page a part.
2. **Pick the pages whose layout is one credential's layout (Step B).** A page qualifies when it holds exactly one
   credential, named by the page itself rather than by one heading of a department page: 1,517 pages. Of these,
   1,449 are program pages; the rest are course, department and other pages. Two reference groups set the scale:
   - minor and emphasis pages (same catalog, not credentials);
   - 40 random Course pages per catalog (a different class).
3. **Measure each page's layout.** Only the page's own content is used: the catalog's content root minus
   nav/header/footer/aside/breadcrumbs.
   - **Structure:** the set of 3-level tag paths, such as `div#textcontainer.page_content>table.sc_courselist>tbody`.
   - **Headings:** the set of section labels with award words, field words and digits removed, so "Program
     Requirements - M.S." becomes "program requirements".
   - **Similarity of two pages:** the Jaccard index, meaning shared items ÷ all items (1 = identical, 0 = nothing
     shared).
4. **Compare pairs.** Every pair of pages is one of:
   - same catalog, same subtype;
   - same catalog, different subtype;
   - different catalogs.

   If the second is close to the first and far above the third, subtype barely matters and the catalog decides.
5. **Find where each property is printed.** For each of the 8 Phase 1 properties on each credential page, the
   script records a locator signature: where a rule would read the value.
   - Examples: `h1.page-title`, `#textcontainer p`, "in a sentence", "URL folder only", "not printed".
   - **Strict signature:** the exact parent > element path, plus the heading the value sits under.
   - **Loose signature:** the tab or container that holds the value. For label-anchored values (an identifier
     printed as "Major Code - X", a status word) the loose signature is just whether the value is printed.
   - **Property location agreement:** the share of a catalog's credential pages whose locator equals that catalog's
     most common one, broken down by subtype. The chart also counts "not printed" as agreeing, because a missing
     value doesn't need a different rule.

## Results

### 1. What subtypes the catalogs hold

![Subtype x catalog counts](charts/1-subtype-by-catalog.png)

Certificate dominates the community colleges (AVC 113, CCSF 218). The universities spread over 15 to 18 named
subtypes. Every catalog holds at least 3 subtypes, so "one rule set per subtype" would mean 3 to 18 rule sets per
catalog. Only Marshall, UALR and WVU have minors and emphases (525 rows, excluded).

### 2. How similar layouts are: pairs of pages

| Comparison (structure Jaccard, all 1,517 credential pages) | Pairs | Mean | Median |
|---|---|---|---|
| Same catalog, same subtype | 53,857 | **0.78** | 0.87 |
| Same catalog, different subtype | 185,816 | **0.51** | 0.46 |
| Different catalog | 910,213 | **0.03** | 0.00 |
| Same catalog, credential vs minor/emphasis page (reference) | 170,248 | 0.31 | 0.28 |
| Same catalog, credential vs Course page (reference) | 46,325 | 0.12 | 0.09 |
| *Within one catalog section, same subtype* | 50,309 | 0.80 | 0.89 |
| *Within one catalog section, different subtype* | 96,757 | 0.63 | 0.70 |

Other cuts tell the same story (`layout/pair_summary.csv`):
- **Program pages only:** 0.80 / 0.53 / 0.03.
- **Subtype family** (Associate, Bachelor, Master, Doctoral, Certificate, …) instead of subtype: 0.72 / 0.49 / 0.03.
- **Heading labels:** 0.40 / 0.21 / 0.01.

![Variation sources](charts/3-variation-sources.png)

Per catalog (structure, mean Jaccard):

| Catalog | Credential pages | Subtypes | Same subtype | Different subtype | Other catalogs | Course page (ref.) |
|---|---|---|---|---|---|---|
| AVC | 218 | 8 | 0.89 | 0.74 | 0.01 | 0.15 |
| CCSF | 337 | 5 | 0.92 | 0.88 | 0.00 | 0.09 |
| Marshall | 278 | 18 | 0.41 | 0.25 | 0.07 | 0.05 |
| UALR | 230 | 17 | 0.71 | 0.60 | 0.01 | 0.17 |
| WVU | 435 | 18 | 0.54 | 0.41 | 0.05 | 0.07 |
| UARK | 19 | 3 | 0.81 | 0.75 | 0.00 | 0.78 |

In every catalog the different-subtype value sits much closer to the same-subtype value than to the other-catalog
value. Marshall and WVU (both CourseLeaf) are the least uniform catalogs, but that holds even within one subtype
(0.41 and 0.54): their pages vary a lot whatever the subtype. UARK's credentials *are* its course pages, so its
"Course page" reference is high by design.

### 3. Group by group

![Similarity matrix](charts/2-similarity-matrix.png)

Each dark block on the diagonal is one catalog. Inside a block, the credential subtypes are nearly the same shade.
Between blocks, everything is near white. The light rows inside a block are:
- the Course reference;
- in AVC, the Certification and Certificate of Completion rows, which are AVC *course* pages ("Welding
  Certification Exam", "EMT: certificate of completion").

Those rows differ by **page kind**, not by credential subtype.

### 4. Is each property printed in the same place for every subtype?

![Property location agreement](charts/4-property-location-agreement.png)

Loose signature, share at the catalog's most common locator (all credential pages):

| Catalog | Name | Credential Type | Description | External Identifier | Life Cycle Status | Language, Subject Webpage, In Catalog |
|---|---|---|---|---|---|---|
| AVC | 1.00 | 0.94 | 1.00 | 1.00 (not printed) | 1.00 (not printed) | 1.00 |
| CCSF | 0.99 | 0.99 | 0.94 | 1.00 (not printed) | 1.00 (not printed) | 1.00 |
| Marshall | 1.00 | 0.98 | **0.72** | 1.00 (not printed) | 0.96 | 1.00 |
| UALR | 0.98 | 0.98 | 0.91 | 0.99 (not printed) | 0.98 | 1.00 |
| WVU | **0.88** | 0.99 | 0.87 | 0.54 printed, 1.00 with "not printed" | 0.97 | 1.00 |
| UARK | 1.00 | **0.79** | 0.95 | 1.00 (not printed) | 1.00 (not printed) | 1.00 |

With the strict signature (exact element path plus the heading above it), Description drops to 0.32 at Marshall,
0.43 at UALR and 0.53 at WVU. That's because "the first paragraph" sits under differently worded headings
("Program Description", "Nature of the Program", none at all). A rule that takes the first paragraph of the
container doesn't care about that. The full table, both levels and every subtype, is in `layout/agreement.csv`.

**Every cell below 80%, explained:**

| Where | Subtype(s) | Share | Why | Needs another class? |
|---|---|---|---|---|
| WVU Name | Certificate (50) | 0.06 | The h1 is the field ("Applied Biostatistics"); the credential name is the first h2 ("Graduate Certificate in Applied Biostatistics"), 34 + 3 pages, or an h3 (9). Same template as the degrees otherwise (Description 0.86). | **No.** One more Name rule in WVU's Credential ruleset, limited to pages with "Certificate Code" or the `/graduatecertificates/` and `/undergraduatecertificate/` folders. |
| AVC Credential Type | Certificate of Completion (6), Certification (10) | 0.17, 0.80 | These are course pages ("Water Treatment I: …receive a certificate of successful completion"); the award is in a sentence, not the name. | No. A second page rule for course-page credentials, in the same class. |
| UARK Credential Type | Certification (7) | 0.43 | Every UARK credential is a course page. The award is in the name on some ("Acidified Foods Certification") and in a sentence on others. | No. Two Credential Type rules (name, sentence). |
| Marshall Description | B.A. (46), Bachelor other (19), Certificate (39), B.S. (47) | 0.33, 0.32, 0.72, 0.70 | 16 of 46 B.A. pages print no overview paragraph, so the first long text is a note in the Course Requirements tab. The rest use `#textcontainer` or `#overviewtextcontainer`. This is about whether text is present, across undergraduate pages, not about the B.A. layout. | No. Description = first paragraph of `#overviewtextcontainer`, else of `#textcontainer`. |
| WVU Description | M.A. (19) | 0.53 | 8 of 19 open with a bulleted list (`#textcontainer li`) instead of a paragraph. | No. |
| WVU External Identifier | Associate degrees (54), Ph.D. (49) | 0.0 printed | Potomac State's associate pages and many doctoral pages print no Major Code. Where it is printed, one text rule (`(Major\|Minor\|Certificate) Code[ -:]+X`) reads it in any tab. | No. Absent, not elsewhere (1.00 counting "not printed"). |
| Small groups | WVU Degree (5), UALR Ph.D. Status (10), Marshall Master other Status (8) | 0.2-0.75 | A handful of pages; "not accepting new applicants" or similar wording. | No. |

## The audit of Step A (subtype labels)

- **The sample.** A seeded 10% sample (239 rows, `random.Random(20261207)`) was re-labelled by hand from the page
  text without seeing the draft label. `scripts/audit_sample.py blind` writes the blind file; the labels are
  `audit/second-pass-labels.csv`; `compare` joins them.
- **Agreement:** **230 / 239 = 96.2%**.
  - High-confidence rows: 198 / 201.
  - Low-confidence rows: 32 / 38.
- **The 9 disagreements:**

  | Row | Page / mention | Draft | Second pass | Cause | Fixed? |
  |---|---|---|---|---|---|
  | 230 | CCSF course subject "CS - Computer Science" | Certificate | not a credential | "earn course and certificate credit" read as an award | yes ("…credit" excluded); now `unclear` |
  | 235 | CCSF Veterans Services, heading "Submit Certification" | Certification | not a credential | a form step in a heading | yes (a heading needs a field) |
  | 611 | Marshall "Area of Emphasis for the M.S. in Adult and Continuing Education" | Master of Science | emphasis | "Emphasis for the M.S." not seen as a part | yes |
  | 614 | Marshall "Area of Emphasis for the M.A. in Counseling" | Master of Arts | emphasis | same | yes |
  | 649 | Marshall "Area of Emphasis for Master of Arts in Special Education" | Master of Arts | emphasis | same | yes |
  | 707 | Marshall "Psychology (Clinical), Post-Master's Certificate" | Certificate | Post-Master Certificate | curly apostrophe (’) missed by the pattern | yes |
  | 1195 | UALR STEM college page, bare heading "Graduate Certificate" | Certificate | not a credential | a heading with no field | yes |
  | 1476 | UALR "Nursing RN to BSN Completion, B.S.N." (2nd row) | Bachelor of Science | duplicate | "BSN" and "B.S.N." made two rows | yes (one row per subtype per name) |
  | 2292 | WVU "Bachelor of Science in Nursing, B.S.N." (2nd row) | Bachelor of Science | duplicate | same | yes |

- **After the fixes:** 238 / 239 (99.6%) agree with the regenerated draft. That number is optimistic, because the
  fixes were made from this sample. The remaining one is row 230: a course subject page that is now `unclear`
  rather than not a credential.
- **Known soft spots,** all flagged `confidence=low` (393 rows) for a human to check:
  - the 204 `section` rows (one per award heading on department, college and course-listing pages). These hold
    the most noise, such as "Goals of the Ph.D." or "Scientific Underpinnings for the DNP" on a course list;
  - "Certificate of Proficiency" → ProficiencyCertificate, which matches the words, though an SME may prefer plain
    Certificate;
  - licensure programs → License (still open as 2b);
  - B.S.N./B.S.E.-style → Bachelor of Science.

## Caveats

- **Draft labels.** Subtypes are Step A's draft labels (96% agreement on the audit), not SME-approved. Mislabels
  blur the same/different-subtype split slightly. With 1,517 pages and the family-level cut giving the same
  picture, the conclusion doesn't rest on single labels.
- **Structure similarity measures layout, not extraction.** It counts all markup in the content area, so a
  long course table or an extra tab lowers it even when every property is in the same place. That's why
  locator agreement (section 4) is the more direct test of "one rule set works". The two agree.
- **Confounds.** Subtype goes with catalog section (graduate vs undergraduate), department and page kind. The
  within-section cut (0.80 vs 0.63) and the program-pages-only cut (0.80 vs 0.53) remove the two biggest. Some of
  the remaining gap is sibling pages from one department, which look alike whatever their subtype.
- **Locators are heuristic.** They come from a script (first ≥100-character block = Description; "… Code" label =
  identifier), not from published Credential rules, which don't exist yet. Subject Webpage and In Catalog never
  depend on the page, and Language is `html[lang]` on every page; those three columns are 100% by construction.
- **Small and rare subtypes are thin.** Badge (1), Diploma (4), License (9), Apprenticeship (1), and every group
  under 5 pages are counted in chart 1 but too small for the similarity and agreement charts. These rare ones sit
  mostly on course or front-matter pages, the "page kind" case above.
- **Multi-credential pages are left out of the layout metrics.** That's the 81 pages with two or more credential rows,
  plus any page whose credential comes from a section heading (73 pages have section rows). Examples are "Conducting, M.M.,
  D.M.A." and WVU department pages with a tab per degree. They need a `repeat` record locator (inventory §3.4)
  whatever the subtype question.
- **Static charts.** The charts are light-mode PNG/SVG for embedding. Every number on them is also in the CSVs
  below.

## Files and how to reproduce

Run from `golden-dataset-studio/`, in this order (numpy and matplotlib are added per run, not to the project):

```
uv run python docs/qrspi/credentials/research/scripts/credentials_draft.py          # credentials-draft.csv
uv run python docs/qrspi/credentials/research/scripts/audit_sample.py compare        # audit/agreement.csv
uv run --with numpy python docs/qrspi/credentials/research/scripts/layout_variation.py
uv run --with numpy --with matplotlib python docs/qrspi/credentials/research/scripts/charts.py
```

(`audit_sample.py blind` re-draws the blind sample from `audit/credentials-draft-as-audited.csv`'s row count; run
it only to start a new audit.)

| File | What it holds |
|---|---|
| `credentials-draft.csv` | One row per credential mention: catalog, url, record_index_on_page, name, award_text, subtype, rule_matched, confidence, plus source (name/heading/section/statement/paragraph/url), page_kind, stem |
| `scripts/subtype_map.csv` | The reviewable award pattern → CTDL class table (ordered; first match wins, spans masked) |
| `audit/` | `blind-sample.csv` (what the second pass saw), `second-pass-labels.csv`, `agreement.csv`, `credentials-draft-as-audited.csv` (the draft as audited) |
| `layout/pages.csv` | The 2,249 pages used (1,517 credential + reference pages), with subtype, family, catalog section |
| `layout/pair_summary.csv`, `layout/by_catalog.csv` | The pair comparisons above, every cut |
| `layout/group_matrix.csv` | Mean structure and heading similarity between every (catalog, subtype) group with 3+ pages |
| `layout/locators.csv` | Strict and loose locator signature of all 8 properties on every credential page |
| `layout/agreement.csv` | Property location agreement per catalog × property × subtype, strict and loose |
| `charts/` | The four charts, PNG and SVG |
