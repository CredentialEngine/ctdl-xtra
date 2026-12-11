# Q: Questions for Competency Framework and Competency, the Studio's fourth and fifth classes

This is phase 1 of QRSPI (questions, research, structure, plan, implement) for **adding `ceasn:CompetencyFramework`
and `ceasn:Competency` to the Golden Dataset Studio**.

This file holds the questions **research answers on its own**. The questions that only Eric (or Jared) can answer are
in a separate file: [`01-questions-for-eric.md`](01-questions-for-eric.md). Research works from the defaults written
there until they are answered.

Every question below says which part of the Credential work it comes from, so the reasoning can be checked against
what Credential actually found.

- Original prompt: [`prompt.md`](prompt.md)
- Issues: [#571](https://github.com/CredentialEngine/ctdl-xtra/issues/571) "Configure Studio to implement the class
  (Competency)" (Jared, 2026-12-08), [#511](https://github.com/CredentialEngine/ctdl-xtra/issues/511) and
  [#517](https://github.com/CredentialEngine/ctdl-xtra/issues/517) (Competency Framework, still the empty template),
  [#192](https://github.com/CredentialEngine/ctdl-xtra/issues/192), [#262](https://github.com/CredentialEngine/ctdl-xtra/issues/262),
  [#209](https://github.com/CredentialEngine/ctdl-xtra/issues/209) (California competency extraction, earlier this year).
- Written 2026-12-09.

---

## What Credential taught us (the parts that carry over)

| Credential finding | Where it is | What it means here |
|---|---|---|
| The hard question was "how many class-menu entries", and it was settled by data: page layout follows the **catalog**, not the subtype (structure similarity 0.78 same subtype, 0.51 different subtype, 0.03 across catalogs). | `credentials/research/layout-variation.md` | The menu question comes back in a new form: **two classes that only exist together** (a framework is a list of competencies). Settle it the same way: measure, then mock up every shape. |
| "Completely exhaustive": a script sweep of every page, page rules, Claude labels every record, a random hand-check of the pages the sweep rejected (304 pages, under 5% miss at 95% confidence). | `credentials/research/inventory.md`, answers pass 1 and 2 | Same plan. A framework holds several statements (AVC's program lists: median 3, mean 3.7, up to 28), so there are likely about 4,000 competencies across the five catalogs; the labelling and SME review cost need measuring before we promise it. |
| The sweep must read the **page's own content**: menus repeat words on every page. | `credentials/research/scripts/sweep.py`, xtra-cli README "What a page gets labelled" | Already bit this work: AVC's menu has a link "Institutional Learning Outcomes" on every page, so a naive scan says all 1,390 AVC pages mention learning outcomes. |
| A **scope statement** written for Claude (`CREDENTIAL_SCOPE`): only credentials the institution issues; minors aren't credentials; each class extracts on its own. | `src/golden_datasets/classes.py` | Competency needs its own: which lists are competencies (outcomes, objectives) and which aren't (mission statements, ABET program educational objectives, admission technical standards, institutional outcomes pages). xtra-cli's discovery rules already list several of these. |
| **Class separation**: a page that holds a course and a credential gets one page rule and one record locator per class. Never name a rule after another class. | Eric, 2026-12-08 | A framework only exists *on* a course, program or credential page, and its sample Name in the sheet is that record's name. How a framework gets its parent's name without breaking class separation is a real question. |
| **Record locators split pages**: 256 credential pages named two or more credentials. | `credentials/research/multi_credential_pages.csv` | Competency needs two levels of splitting: page into frameworks (a Marshall "courses A-Z" page holds dozens of courses), and framework into competencies. |
| **False negatives cost more than false positives**; the UI must make positive absence claims ("no badge in this catalog"); the uncertainty inbox. | `credentials/answers-pass3.md` | A course page with no outcome list must read as "this course prints no outcomes", not as silence. |
| **Ground truth in the Registry was thin** (no credentials for AVC, CCSF, WVU). | `credentials/research/registry.md` | Check whether California's competency publishing (the "CA MAP" work in issues #192, #209, #262) put AVC or CCSF frameworks in the Registry. |
| The type came **from the name only**; nothing derived. Readable labels over raw ids. | answers pass 2, PR #573 | Several framework properties may not be printed at all (Description, Publisher, Language, CTID). Which values are read, derived, constant or minted has to be settled per property. |
| **The Studio follows xtra-cli**; it never forks xtra's scorer. | memory: Studio follows xtra | xtra-cli already has a `Competency` discovery label, `competency_text` and `competency_framework_name` in its mapping, and `CompetencyFramework` / `Competency` in its golden record schema. The Studio's records must line up with those. |

## What I already looked at (2026-12-09)

1. **The sheet has the two classes on separate tabs, all Phase 1.** "xTRA Benchmarking Classes + Properties":
   - *Competency Framework* (5 rows): Description, In Language, Name, Publisher, CTID. Publisher and CTID have no CLI
     extraction label. The sample is **Name** "English Associate In Arts Degree For Transfer" and **Description**
     "These are the competencies associated with English Associate In Arts Degree For Transfer", which reads like a
     sentence built from the name, not text printed on a page.
   - *Competency* (3 rows): Competency Text, Is Part Of (Multiple, a framework), CTID.
   - Neither tab has an External Identifier row, a Subject Webpage, a Life Cycle Status, or CTDL-ASN's Competency
     Category, Coded Notation or Is Child Of.
   - The tabs are now named "Course", "Learning Program", "Credential", "Competency Framework", "Competency"; the
     Studio's `classes.py` still expects "Course Properties" etc. (see A10.2).
2. **Issue #571 settles three things:**
   - Sources: **AVC, CCSF, Marshall, UALR, WVU** (crawled). UARK, the sixth Credential catalog, isn't listed.
   - Identifiers: Competency Framework `[resource-type]-[normalized-name]`; Competency
     `[resource-type]-[hashed-normalized-name]`.
   - Labelling focus: **"competencies listed on the same page as the related resource (Course, Learning Program, or
     Credential)."**
3. **The California work this year set two conventions.** Jeanne (#192): a course's "Student Learning Outcomes" and
   its "Course Objectives" are **both** competencies, told apart by `ceasn:competencyCategory`. The CA MAP team
   (#262): extract **top-level competencies only**, no sub-points. #209: course and program competencies from one
   catalog were hard to tell apart in xTRA's UI.
4. **xtra-cli can already find competency lists.** Discovery labels a page `Competency` when a lead-in ("Student
   Learning Outcomes", "Upon completion of this program students will be able to:") is followed by two or more
   outcomes. The label rides along with Course, Credential or LearningProgram, and the competency list "is published
   against that credential rather than on its own"; a page whose only label is Competency is a framework of its own.
   It rejects missions, "objectives are to: provide…", technical standards and ABET program educational objectives.
   The older discovery runs on our crawls carry the label on 313 CCSF program pages and 84 UARK pages, and almost
   nowhere else (those runs predate the current rules).
5. **First look at the crawls** (a regex over every page's text, menus not yet stripped; research replaces this):

   Pages whose text has an outcome lead-in ("Program Outcomes", "Learning Outcomes:", "Student Learning Outcomes",
   "Course Objectives", "students will be able to", …), not counting the phrase "Institutional Learning Outcomes",
   which is a menu link on every AVC page. Page kinds come from the Credential sweep (`credentials/research/pages.csv`).

   | Catalog | Program pages | Course pages | Department pages | Most common lead-in |
   |---|---|---|---|---|
   | AVC | **197 of 197** | 15 of 1,062 | 2 of 79 | "Program Outcomes" (197) |
   | CCSF | **330 of 330** | 5 of 118 | | "Learning Outcomes:" (334) |
   | Marshall | 10 of 575 | 3 of 223 | 4 of 65 | "Learning Outcomes" (7) |
   | UALR | 0 of 318 | 12 of 3,130 | 1 of 28 | "students will be able to" (5) |
   | WVU | **420 of 605** (may include an empty tab label) | 15 of 27 | 6 of 79 | "Learning Outcomes" (444) |
   | UARK (not in #571) | | 14 of 118 | | "students will be able to" (8) |

   **What this suggests, before research checks it:** competencies in these five catalogs are mostly **program
   outcomes on program pages** at AVC, CCSF and WVU, about 950 lists. Course pages rarely print outcomes in what we
   crawled, so California's course-level SLO work (#192) mostly doesn't apply here, unless the course outcomes are
   behind a link or loaded by script (A2). Marshall and UALR may have almost no competencies at all, which would be
   a finding to state plainly, not a gap to fill.

   Spot checks of what the lists look like:
   - **AVC program pages** print a "Program Outcomes" accordion, numbered: *"Administration of Justice AA 1.
     Properly interpret industry standards related to an individual's rights against illegal searches…"*. The AVC
     course page I opened (ABDY 112) prints **no** outcomes in the saved HTML.
   - **CCSF program pages** print "Learning Outcomes:" then sentences: *"Analyze a variety of techniques and formal
     visual elements of individual works of art…"*.
   - **WVU program pages** have a "Learning Outcomes" tab whose content is in the saved page: *"Major Learning
     Outcomes. Physical Education Teacher Education. Following the completion of this program, graduates will be
     able to: Understand advanced disciplinary knowledge…"*.
   - **UALR course pages** sometimes have an outcome inside the description prose: *"As a result of this class,
     students will be able to explain/articulate key applied communication theoretic models…"*.
   - **Marshall** uses "competencies" in course descriptions as an ordinary word (*"developing competencies in
     teaching business education"*), which isn't a list.
   - **UARK** training pages print "Course Outcomes. At the end of this course, learners will be able to:" then a
     list.

---

## Part A: what research will answer

### A1. Where are the competency lists? (from Credential's inventory)

- **A1.1** For every distinct page of the five catalogs (UARK too, counted separately), after stripping menus and
  site furniture: does it print a list of what a learner will be able to do? Record the lead-in as printed ("Program
  Outcomes", "Student Learning Outcomes", "Course Objectives", "graduates will be able to:"), the page kind (course,
  program, department, other) and a quote.
- **A1.2** Sort pages into Credential's three tiers: **claimed** (a lead-in followed by two or more statements),
  **maybe** (outcome words, no list), **no signal**. Count each per catalog and page kind.
- **A1.3** Hand-check a random sample of the "no signal" and "maybe" pages, sized like Credential's (about 50 per
  catalog), so the miss rate is measured, not assumed.
- **A1.4** Which **parent** each list belongs to: a course, a learning program, a credential, a department, the
  institution, or general education. #571 says to focus on lists on the parent's own page; research counts the
  others so the cost of leaving them out is known.
- **A1.5** For each catalog, a **positive absence claim** where it holds: "AVC course pages print no outcomes", "UALR
  prints outcomes only in course descriptions". (Credential's pass 2: the UI must say what isn't there.)

### A2. Is the list in the saved page? (from Credential's UARK login walls)

- **A2.1** Tabs and accordions: WVU's "Learning Outcomes" tab and AVC's "Program Outcomes" accordion are in the
  HTML. Check every catalog's equivalent, and whether any list is loaded by script after the page renders (eLumen
  course pages are the first suspect, since ABDY 112 has none).
- **A2.2** If some lists aren't in the crawl, how many, and could xtra-cli's crawler fetch them? This goes into the
  findings as a crawl gap, not a rule gap.

### A3. What is one framework on the page? (from Credential's multi-credential pages)

- **A3.1** How many frameworks per page: one list per course page; several per page on Marshall's "courses A-Z"
  pages, WVU program pages with a tab per degree, UALR department pages.
- **A3.2** A page with **two lists for one parent** (Student Learning Outcomes and Course Objectives on one course,
  as in #192): one framework or two?
- **A3.3** A program page that is also a credential page (WVU "Accountancy, M.Acc."): whose framework is it? Count
  how often the list names the program or the award ("Administration of Justice AA" in AVC's list header).

### A4. What is one competency? (new; the CA MAP lessons)

- **A4.1** How lists are printed, per catalog: `<li>` items, numbered lines, sentences in one paragraph, table rows,
  a single sentence in prose (UALR).
- **A4.2** How often there are **sub-points** under a statement (the #262 case), and what they look like.
- **A4.3** Lead-in handling: is "Upon completion, students will be able to:" part of each competency's text? What
  does the Registry's California data do?
- **A4.4** Statements per framework: a histogram per catalog and parent kind. This sizes the labelling and review
  work.

### A5. Do the rules transfer? (from Credential's layout variation and rule-transfer plan)

- **A5.1** Reuse Credential's layout fingerprint: within a catalog, how alike are the outcome blocks on course pages
  and on program pages? Across catalogs?
- **A5.2** Run the transfer experiment Credential planned and didn't need: write locator rules for course-page lists
  in one catalog, run them on its program-page lists (and the reverse), and score against hand labels. If they
  transfer, one competency ruleset per catalog is enough. If not, the split follows the parent kind, inside one
  ruleset (the way WVU certificates needed one extra Name rule), or not.
- **A5.3** The same for the lead-in kinds (outcomes vs objectives).

### A6. Which values are read from the page? (from Credential's "type from the name only")

For each of the eight sheet properties, is the value **printed** (read by a rule), **derived** (built from something
printed), **constant** (one value per catalog) or **minted** (made at publish time)? A presence matrix, per catalog,
with a quote per cell. My expectation, to be checked:

| Property | Expected | Why |
|---|---|---|
| Framework Name | derived | The parent's name ("English Associate In Arts Degree For Transfer"); sometimes printed as the list's header ("Major Learning Outcomes. Physical Education Teacher Education") |
| Framework Description | derived or printed | The sheet's sample is a sentence built from the name; some pages print an intro |
| Framework In Language | constant | Every page is English; the sheet's sample is `en-US`, Credential's is "English" |
| Framework Publisher | constant | The institution |
| Framework CTID | minted | Made by the Registry publisher; no CLI label in the sheet |
| Competency Text | printed | The statement |
| Competency Is Part Of | derived | The framework's identifier |
| Competency CTID | minted | As above, though the sheet gives it a CLI label |

### A7. Do identifiers collide? (from #571's identifier scheme)

- **A7.1** Under `competency-<hash of normalized text>`, how many distinct statements appear in **more than one
  framework** in a catalog (shared general-education outcomes, the four repeated "Critical Thinking…" statements in
  #262, cross-listed courses printed twice)? The sheet makes Is Part Of multiple-valued, which fits one record per
  distinct text.
- **A7.2** Under `competencyframework-<normalized name>`, how many **frameworks share a name** (two "Special Topics"
  courses, a program and its credential with the same name, catalog-year copies)?
- **A7.3** What normalization does: case, punctuation, numbering ("1. Properly interpret…"), trailing periods. A
  one-character difference in text changes the hash. How does the Studio's ID join (one file per record, joined by
  ID) behave when an SME fixes a typo in a competency's text, which changes its ID?

### A8. Ground truth (from Credential's registry.md)

- **A8.1** Does the Registry hold competency frameworks owned by AVC, CCSF, Marshall, UALR or WVU? How are they
  named and described, which language code do they use, and do they use Competency Category or Is Child Of?
- **A8.2** The CA MAP extractions from this year (the Drive CSVs linked in #262) as a format reference: one row per
  competency? How was the framework named?

### A9. Lining up with xtra-cli (from "the Studio follows xtra")

- **A9.1** What does xtra-cli's extract write for competencies today (record ids like `<stem>--competency`, the
  `competency_text` and `competency_framework_name` fields), and what does its scorer do with them, if anything?
- **A9.2** How do golden and extracted competencies get matched for scoring when the text can differ slightly? An
  ID built from the text makes an exact join brittle.
- **A9.3** xtra-cli publishes a page's competency list against its credential. Does that match the Studio's class
  separation, or does it need a change in xtra-cli (which would go to main in its own PR)?

### A10. What the Studio needs to change (from Credential's "adding a class is an entry in classes.py")

- **A10.1** `classes.py`: slugs, rule prefixes, id prefixes, required properties, `learning_type=False`, and a scope
  text for each of the two classes.
- **A10.2** `properties sync`: the sheet's tabs were renamed ("Course" instead of "Course Properties"). Does sync still
  find every class's tab? The Competency tabs also have no External Identifier row, which the Studio treats as the
  record key.
- **A10.3** The engine runs page rule, then record locator, then property rules. A framework is a block; a competency
  is an item inside it. Can that be expressed today (a multiple-valued property with `split: elements`, or a locator
  scoped inside another locator's block), or is it new engine work?
- **A10.4** A property whose value is another record's identifier (Is Part Of). The Studio has never had a
  cross-record value.
- **A10.5** Review at volume: thousands of short records. What the Records tab, the HTML viewer highlight, and
  approval look like when one framework holds twelve statements. (Credential's corrections-UI research is the
  starting point.)
- **A10.6** Scoring: per-property accuracy hardly applies when a competency has one read property. The meaningful
  numbers are probably **framework recall** (did we find every list), **competency recall and precision** (did we find
  every statement, and only those), and **text exactness**.

### A11. The inbox (from Credential's pass 3)

- **A11.1** Suspect detectors for competency lists, tuned for recall: lead-in words, "will be able to", numbered
  lists of action verbs, xtra-cli's discovery label, and "looks like a list already approved".
- **A11.2** Record-stage suspects: a claimed list with statements outside every located competency; a course with
  outcomes in prose that no locator caught.

### A12. Scope text for Claude (from `CREDENTIAL_SCOPE`)

- **A12.1** Draft the Competency scope from the evidence: what counts (outcomes and objectives about what a learner
  will be able to do, on the parent's own page), and what doesn't, with a real example of each from these catalogs.
  xtra-cli's rejections are the starting list: missions, "objectives are to: provide…", technical standards, ABET
  program educational objectives, a course titled "Psychotherapy Outcomes", "competencies" used as an ordinary word.

### A13. Auditing my own work (as Credential)

- **A13.1** A blind second pass by a separate agent on a random sample of frameworks, re-reading the page without my
  labels; report agreement on framework boundaries, statement boundaries and text. (Credential's blind audit: 96.2%.)
- **A13.2** Every number links to the pages it came from.
- **A13.3** The miss sample from A1.3.

### A14. What the findings will look like

- **A14.1** A catalog × parent-kind heatmap of frameworks found.
- **A14.2** A histogram of statements per framework.
- **A14.3** A catalog × list-form matrix (A4.1), with one real snippet per cell.
- **A14.4** The layout-similarity and transfer results (A5).
- **A14.5** The property presence matrix (A6).
- **A14.6** Mockups of every class-menu shape in the questions for Eric, as real-DOM Studio screenshots: the menu, the
  Rules tab and the Records tab, with a real AVC program page and a real course page highlighted.
