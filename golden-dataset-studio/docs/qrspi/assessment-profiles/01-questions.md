# Q: Questions for Assessment Profile, the Studio's next class

This is phase 1 of QRSPI (questions, research, structure, plan, implement) for **adding `ceterms:AssessmentProfile`
to the Golden Dataset Studio**, starting with **Microsoft Learn** as its only catalog.

Part A is what's already found. Part B holds the questions research answers on its own. Part C holds the questions
only Seth (or Jared) can answer; each has a **Default** that research works from until it is answered.

- Original prompt: [`prompt.md`](prompt.md)
- Research so far: [`research/required-properties.md`](research/required-properties.md),
  [`research/microsoft-learn-crawl.md`](research/microsoft-learn-crawl.md)
- The sheet's tab: [`assessment-profile-properties-2026-12-11.csv`](assessment-profile-properties-2026-12-11.csv)
- Branch `golden-dataset-studio-assessment-profile`, off `origin/golden-dataset-studio`. Written 2026-12-11.

---

## Part A: What is already found

### A1. The sheet: one tab, seven properties, all Phase 1

"xTRA Benchmarking Classes + Properties" (the sheet `properties.py` syncs from) has an **Assessment Profile** tab:

| # | Property | Path | Multiple | Sample |
|---|---|---|---|---|
| 1 | External Identifier | `ceterms:identifier` | Multiple | DP-800 |
| 2 | Name | `ceterms:name` | Single | Microsoft Certified: SQL AI Developer Associate |
| 3 | Description | `ceterms:description` | Single | As a candidate for this Microsoft Certification, you should have subject matter expertise in … |
| 4 | Life Cycle Status Type | `ceterms:lifeCycleStatusType` | Single | Active ("typically Active" for the initial upload) |
| 5 | Language | `ceterms:inLanguage` | Multiple | English \| Spanish |
| 6 | In Catalog | `ceterms:inCatalog` | Single | https://example.com/incatalogurl |
| 7 | Subject Webpage | `ceterms:subjectWebpage` | Single | https://learn.microsoft.com/en-us/credentials/certifications/developing-ai-enabled-database-solutions/?practice-assessment-type=certification |

- **No Phase 2 rows.** The Phase 1 / Phase 2 question doesn't arise yet. If Phase 2 rows appear later, they show as
  columns in the records view without draft rules, as Seth asked.
- **No page-extraction sheet.** I found no separate sheet that says how to read an assessment from a page. The
  tab's Extraction Notes column is empty except on Life Cycle Status, In Catalog and Subject Webpage. A Drive
  full-text search for "Assessment Profile" and "Microsoft Learn" turned up nothing else on xTRA. The one lead not yet
  read is "CTDL xTRA Engineering Running Notes (Shared)". So the page rules are ours to write, as they were for the
  other classes.

### A2. What CTDL requires (the schema's application profile)

CE's schema repo has a profile for each class, `src/Profiles/ceterms_AssessmentProfile.json`, that sorts every
property into required, recommended or optional. Of the sheet's seven:

- **Required:** Name, Description, Subject Webpage, Life Cycle Status Type, Language.
- **Optional:** External Identifier, In Catalog.

The profile also requires CTID, one of Owned By or Offered By, and one location property. The Minimum Data Policy
says the same, and the Registry Assistant API agrees except that it no longer requires a location.

None of those three is on the sheet's tab, and none is read from a page:

- **CTID** is minted when the record is published.
- **Owned By** is the organization, so for every Microsoft Learn record it would be Microsoft.
- **Location** is optional in practice: the published DP-800 record has none.

Details: [`research/required-properties.md`](research/required-properties.md).

### A3. An example Assessment Profile

The sheet's sample, DP-800, is already in the Registry as
[`ce-e7185207-16c8-4383-8749-47f4417d8cfd`](https://credentialengineregistry.org/resources/ce-e7185207-16c8-4383-8749-47f4417d8cfd):

| Property | Value |
|---|---|
| Name | DP-800: Microsoft Certified: SQL AI Developer Associate |
| Description | As a candidate for this Microsoft Certification, you should have subject matter expertise in designing and developing AI-enabled database solutions across Microsoft SQL platforms, … |
| Subject Webpage | learn.microsoft.com/en-us/credentials/certifications/developing-ai-enabled-database-solutions/ |
| In Language | en |
| Life Cycle Status | Active |
| Owned By | Microsoft (a CredentialOrganization) |
| Assessment Method | Exam |

The Registry puts the exam code inside the Name and has no `ceterms:identifier`. The sheet's sample keeps them
apart: Identifier DP-800, Name without the code. The Registry search finds 173 Microsoft assessments.

### A4. The Microsoft Learn crawl is the wrong site

`xtra-cli-output/www-microsoft-com-en-us-microsoft-learn/` exists.

- **Pages:** its one run with pages (2026-10-22, status *incomplete*) holds 5,330 pages, all from
  `www.microsoft.com/en-us/`: research, the store, security, Windows.
- **No certifications:** it has no `learn.microsoft.com` page, so no certification or exam page. The seed page
  links to `learn.microsoft.com/en-us/certifications/`, but that is another host, so the crawler skipped it as out of
  scope.
- **The later runs:** three runs (Nov 6, Nov 18, Dec 9) hold only a `manifest.json`.

**There is nothing to extract an Assessment Profile from until xtra-cli crawls `learn.microsoft.com`.** Evidence:
[`research/microsoft-learn-crawl.md`](research/microsoft-learn-crawl.md).

Seth said a learn.microsoft.com crawl should exist, so it was searched for again (2026-12-11). These were checked:
- every container in both storage accounts of the subscription;
- the seed URL of every run in all 79 catalog folders of `xtra-cli-output`;
- the review-ui indexes;
- local folders.

None holds one.

### A6. One record is one exam, keyed by its exam code

CTDL settles certification vs exam. A Microsoft certification is a `ceterms:Certification`, a credential. An
Assessment Profile is "an assessment for a credential", linked by the credential's `requires` → `targetAssessment`.
**So one record is one exam.**

On the live site, from the browse API and all 90 certification and exam pages:
- **77 distinct exams.**
- **72 certification pages** each name exactly one exam.
- **4 "umbrella" Office Specialist certifications** are earned through other certifications' exams and have no
  exam of their own.
- **14 exam pages**, 9 of which repeat a certification page's exam.

No page names two exams of its own. **External Identifier is the exam code**, upper case as printed (`DP-800`,
`MO-100`, `77-726`), and it becomes the resource ID in golden data. Details:
[`research/record-identity.md`](research/record-identity.md), per page:
[`research/exam-codes-2026-12-11.csv`](research/exam-codes-2026-12-11.csv).

### A5. Registering a catalog, and its logo

- **Add a catalog (UI and CLI).** The picker (`routes_crawls.py`, `CatalogPicker.tsx`) and `golden-datasets crawls
  add` add any crawl xtra-cli has written. They put it in the manifest, index its pages and archive its assets.
- **The display name, short name and logo** come from code: `catalogs.CATALOGS` holds the five originals, and
  `catalogs.KNOWN` holds later additions (UARK, with `logo: None`). The logo files live in `web/public/logos/`.
- So "registering" Microsoft Learn means three things: a `KNOWN` entry, a logo file, and running Add a catalog once
  a learn.microsoft.com crawl exists.
- **The logo:** Microsoft Learn's own favicon is the Microsoft four-square mark. Its 128 px frame is saved as
  [`images/microsoft-learn.png`](images/microsoft-learn.png).

---

## Part B: Questions research answers

**B1. How many assessments does Microsoft Learn print, and in what page shapes?** Read
`learn.microsoft.com/en-us/credentials/` and its sitemap, then count each kind of page:
- certification pages (`/credentials/certifications/<slug>/`);
- exam pages (`/credentials/certifications/exams/<code>/`);
- Applied Skills pages (`/credentials/applied-skills/<slug>/`);
- Fundamentals pages.

Compare the count against the Registry's 173 Microsoft assessments.

**B2. Does the page HTML hold the values without running JavaScript?** The crawler saves the page after it renders.
Check that a saved page has the title, both description blocks, the exam code and "Last Updated". The Studio's page
pane never runs JS.

**B3. Which description is the record's?** The certification page prints a short hero summary ("As a candidate for
this certification, you should be adept at…") and a longer Overview ("As a candidate for this Microsoft
Certification, you should have subject matter expertise…"). The sheet and the Registry use the Overview's first
paragraph. Confirm that across the pages.

**B3a. The Name of an exam with two pages.** For the 9 exams that have both a certification page and an exam page,
compare the two pages. Propose which page's name and description the record takes, and which page is its Subject
Webpage.

**B4. (Answered in A6.) Where does the exam code come from?** On a certification page, DP-800 appears only in "Take the exam". Is it
always there? Does a certification ever need two exams, and an exam count toward two certifications? Do Applied
Skills pages have a code at all? This settles whether External Identifier reads a code or falls back to a generated
`assessment-<normalized name>`.

**B5. Life Cycle Status from the page.** Microsoft prints retirement notices ("This certification will retire on
…"). Find how many pages carry one. Then decide whether the existing `lifeCycleStatusType` extractor's "default
Active plus printed-status overrides" rule covers them.

**B6. Language.** The pages say `lang="en-us"`, and Microsoft offers exams in several languages ("English, Japanese,
…" on exam pages). Decide whether In Language is the page's language or the exam's languages. The sheet's sample is
"English | Spanish".

**B7. In Catalog vs Subject Webpage.** Course settled that In Catalog is used when the source is a catalog. Microsoft
Learn is a product site, not a course catalog. Check what the Course and Credential classes did, and propose one of
the two.

**B8. The Studio's code paths for a fifth class.** Check that `CtdlClass(..., learning_type=False)` plus `properties
sync` is enough. The places to check are the records view, `generated_id`, `xtra_paths`, scoring, and xtra-cli's
`entity_type`. xtra-cli has no AssessmentProfile extraction or discovery label today; confirm that, and what the
Studio needs from xtra for a class xtra doesn't extract.

---

## Part C: Questions for Seth

**C1. Who crawls learn.microsoft.com, and with what seed?** The existing crawl can't be used (A4).
*Default:* ask the xtra-cli crawl owner for a new crawl. Seed `https://learn.microsoft.com/en-us/credentials/`,
scope `/en-us/credentials/`. The Studio's work goes ahead against a small set of hand-saved pages until the crawl
lands.

> **Answer:** learn.microsoft.com should already be crawled; look in the Azure bucket.

**Note (Claude):** I searched every container and every run's seed URL (A4). Only the www.microsoft.com crawl
exists. Who ran the learn.microsoft.com crawl, and where did it write? If nobody did, the default stands. The site
is small (about 90 certification and exam pages; 127 counting Applied Skills), so a crawl scoped to
`/en-us/credentials/` should finish in hours.

**C2. What is one Assessment Profile on Microsoft Learn: a certification or an exam?** The sheet's sample takes
everything from a certification page: its name, description and URL, plus the exam code DP-800. Microsoft also has
a separate page per exam (`/exams/dp-800/`). The CTDL definition is "an assessment for a credential". So the exam is
the assessment, and the certification is the credential.
*Default:* follow the sheet and Registry. One record per certification page that names an exam. Name is the
certification name, External Identifier is the exam code, Subject Webpage is the certification page.

> **Answer:** Find it in the CTDL schema. There may be one record per page or several per page, but each one found
> gets its own External Identifier, which becomes the resource ID in golden data.

**Note (Claude):** Settled in A6: one record per exam, External Identifier = the exam code. No page names two exams
of its own, so it is one record per page in practice. The exception is an exam with both a certification page and
an exam page (9 exams): the two pages give one record. Left open:
- **The Name of an exam found on both pages.** The certification page's name (as the sheet's sample does), or the
  exam page's title (B3a, below)?
- **The 37 Applied Skills assessments.** They have no code; they stay out unless you want them.

**C3. Which properties are required?**
*Default:* External Identifier, Name, Description, Subject Webpage, Life Cycle Status Type and Language. These are
the Studio's usual six (`REQUIRED` minus Learning Type), and they match the policy minus CTID, Owned By and location
(A2). In Catalog is a column with a draft rule, but not required.

> **Answer:** We just want the Phase 1 properties. Whether they're required comes from the CTDL schema.

**Note (Claude):** All seven are Phase 1, so all seven get rules. The schema's profile (A2) marks five as required:
Name, Description, Subject Webpage, Life Cycle Status Type and Language. External Identifier and In Catalog are
optional in CTDL. The Studio still requires External Identifier, as the record key.

**C4. Owned By.** The policy requires Owned By or Offered By, and it isn't on the sheet's tab.
*Default:* leave it out of the Studio. It is one constant per catalog (Microsoft), added at transformation like the
CTID. Ask Jared to add the row only if he wants it reviewed.

**C5. Is Microsoft Learn also a source of other classes?** Microsoft's certifications are credentials, and its
training paths could be courses or programs.
*Default:* Assessment Profile only for now. The `KNOWN` entry marks Course, LearningProgram, Credential and
Competency Framework as `not_sources`.

**C6. The catalog's names.**
*Default:* short name `mslearn`, display name "Microsoft Learn", institution "Microsoft", platform "Microsoft
Learn", logo `microsoft-learn.png`.

**C7. Scope statement for Claude.** Credential and Competency each have one (`CREDENTIAL_SCOPE`,
`COMPETENCY_SCOPE`).
*Default draft:* "An assessment profile is one exam a learner takes to earn a Microsoft certification. Its page is
the certification's page. Training modules, learning paths, practice assessments and product pages are not
assessments." This gets revised once B1 has counted the page shapes.
