# Q: Questions for Credential, the Studio's third class

This is phase 1 of QRSPI (questions, research, structure, plan, implement) for **adding `ceterms:Credential` to the
Golden Dataset Studio**.

Course and Learning Program each have one entry in the class menu at the top of the Studio, and each entry has its
own rules, ruleset, golden records and scores. Credential is different because CTDL splits it into **48 classes**,
such as Bachelor of Science Degree, Digital Badge and License. The main question for this work is how many menu
entries Credential needs. Each entry means its own loop of labelling, rules, extraction, scoring and, later, an ML
model:

- **One entry for all of them.** Credential Type is a property of the record. This is the best case.
- **One entry per subtype.** There would be up to 48 loops. This is the worst case.
- **A few families,** such as Degrees, Certificates, and Badges & Licenses.

Research will measure how alike the subtypes really are on our six catalogs, and the recommendation will rest on
those measurements.

- Original prompt: [`prompt.md`](prompt.md)
- Issues: [#555](https://github.com/CredentialEngine/ctdl-xtra/issues/555) "Configure Studio to implement the class
  (Credential)", [#503](https://github.com/CredentialEngine/ctdl-xtra/issues/503) "Preparing the properties and
  sources (Credential)", and [#556](https://github.com/CredentialEngine/ctdl-xtra/issues/556)–[#561](https://github.com/CredentialEngine/ctdl-xtra/issues/561),
  one "Evaluate ceterms:… for the class (Credential)" issue per property.
- Asked 2026-12-07. **Part A** lists what research will answer on its own. **Part B** lists what only you can
  answer. Each Part B question has a **Default**, and research works from the default until you answer.

---

## What I already looked at

1. **CTDL has 48 credential classes, nested up to three levels deep.** This is from the CTDL schema JSON (local copy
   dated 2026-10-07). credreg.net blocks scripted downloads, so research will confirm the list against the live
   site.

   | Family | Classes under it |
   |---|---|
   | Degree (16) | Associate Degree (and its AA, AS, AAA, AAS kinds), Bachelor Degree (BA, BS), Master Degree (MA, MS), Doctoral Degree (Professional, Research), Specialist Degree |
   | Certificate (22) | Academic Certificate (and its 11 kinds: Post-Baccalaureate, Post-Master, Basic Technical, Technical Level 1–3, General/Higher Education Level 1–2, Secondary Education), Certificate of Completion, Certificate of Participation, Professional Certificate, Proficiency Certificate, Work-Based Learning Certificate (and Apprenticeship, Pre-Apprenticeship, Journeyman, Master) |
   | Badge (3) | Badge, Digital Badge, Open Badge |
   | Diploma (3) | Diploma, GED, Secondary School Diploma |
   | Others (4) | Certification, License, Micro-Credential, Quality Assurance Credential |

2. **The properties sheet already treats the subtype as a property.** The sheet "xTRA Benchmarking Classes +
   Properties" now has a **Credential Properties** tab with seven Phase 1 rows: External Identifier, Name,
   **Credential Type**, Description, Life Cycle Status Type, Language and In Catalog. The note on Credential Type
   says: *"This is not a CTDL property. Rather, this defines the appropriate subclass of Credential for this
   resource."* Its vocabulary is the subclass list ("Badge, Digital Badge, Open Badge, Certificate, Certificate of
   Completion, Academic Certificate…"). So the sheet's author already pictures **one Credential class with the type
   as a value**, which is the best case.

3. **The sheet and issue #503 list different properties.** The sheet has no Subject Webpage, Coded Notation, Credit
   Value or Prerequisite. Issue #503 lists Coded Notation, Credit Value, Credit Unit Type and Prerequisite, and it
   doesn't list Credential Type. For Learning Program we followed the sheet and ignored the issue.

4. **The six catalogs** are the five course catalogs (AVC, CCSF, Marshall, UALR, WVU) plus **UARK**, the University of
   Arkansas Professional and Workforce Development training portal. UARK was added from the picker and is marked "Not
   a LearningProgram source". UARK is the most likely place for non-degree credentials such as certificates of
   completion, badges and certifications.

5. **The credential pages are mostly the same pages as the Learning Program pages.** The Learning Program research
   counted program pages per catalog, and their titles already show several subtypes:

   | Catalog | Program pages | Award words in the titles |
   |---|---|---|
   | AVC | 197 | 66 `-cert`, 37 `-as`, 21 `-aa`, 18 `-aa-t`, 17 `-certificate-noncredit`, 10 `-as-t`, 1 `-bs` |
   | CCSF | 335 | 158 Certificate of Achievement, 52 AS Degree, 30 Certificate of Accomplishment, 25 AA-T, 20 AA, 19 Certificate of Competency, 12 AS-T, 3 Certificate of Completion |
   | Marshall | about 550 | 103 Minor, about 147 Emphasis, 45 Accelerated Graduate Degree, 39 B.A., 33 B.S., 32 M.S., 26 Graduate Certificate, 14 M.A., 12 B.B.A. |
   | UALR | 319 | 73 Minor, 65 Certificate, 22 Concentration, 13 Track, 12 Emphasis, plus degrees |
   | WVU | 617 | 357 degrees ("Music, B.A."), 184 minors, 46 certificates, 30 others |

   The California colleges' "Certificate of Achievement / Accomplishment / Competency" don't match any CTDL class
   name. No badge, license or certification shows up in these titles.

6. **The Learning Program work assumed a degree page would also hold a Credential.** For a page such as WVU's
   "Accountancy, M.Acc.", the working answer (still waiting on Jared) was "label it as a LearningProgram now, and
   label its Credential when that class comes". That time is now. xtra-cli does it the other way round: it calls a
   page that names an award a `Credential` and **not** a `LearningProgram`.

7. **xtra-cli can already find awards on a page.** Its discovery step labels Credential pages and records an `AWARD`
   entity (for example `Associate in Applied Science`) with a quote. Research can start from that.

8. **What a new class costs in the Studio today.** Learning Program set the pattern: a `<Class> Properties` tab synced
   from the sheet, three tiers (Required, Phase 1, Phase 2), rule ids per class, the record key is the External
   Identifier or `{type}-{normalized name}`, and one entry in the class menu. Adding a class takes no new code, but
   every class needs its own rules, golden records, AI runs and scores, and a person to review them.

---

## Part A: what research will answer

### A1. Which subtypes exist on the six catalogs, and how many of each?

- **A1.1** For each catalog, every credential it offers is listed with its name, page URL, the award text as printed
  (such as `B.S.M.E.` or `Certificate of Achievement`) and the CTDL class I'd assign. This sweep covers **every
  page**, not a sample (see B6 for how).
- **A1.2** The counts go into a subtype × catalog table. Which subtypes appear in only one catalog, and which appear in
  none?
- **A1.3** I'll look for credentials printed somewhere other than a program page: catalog front matter ("Degrees
  and Certificates Offered"), department pages, UARK course pages that end in a certificate, and badges or
  certifications mentioned inside a course description.
- **A1.4** Does each crawl have every credential? CCSF's crawl is marked incomplete (437 pages left in its frontier).
  Each catalog's own "list of programs" page will show what's missing.
- **A1.5** Does the Registry already hold Credential records for these six organizations, and which types do they
  use? The Registry is our ground truth, and its types show how Credential Engine itself classifies these awards.

### A2. Can the subtype be read from the page, and how sure is it?

- **A2.1** I'll build a table from each printed award to its CTDL class (`B.S.` → Bachelor of Science Degree, `AA-T` →
  Associate of Arts Degree), with how often each printed form appears.
- **A2.2** Where is the mapping ambiguous? Likely cases are California's certificate names, "Graduate Certificate"
  (Post-Baccalaureate or Academic Certificate), `B.B.A.` and `B.S.M.E.` (is a specialised bachelor's still a Bachelor
  of Science?), "Accelerated Graduate Degree", and noncredit certificates.
- **A2.3** How deep in the tree can the page support? It might name the leaf (Bachelor of Science Degree) or only the
  parent (Bachelor Degree).
- **A2.4** How well does xtra-cli's existing `AWARD` entity do on all six catalogs?

### A3. Do the subtypes print the same properties in the same places?

- **A3.1** For each subtype and property, how often is the property printed, and in what form? The result is a
  presence matrix with one example quote per cell.
- **A3.2** Within one catalog, do all subtypes share one page template? CourseLeaf probably prints a B.A. and a
  Graduate Certificate the same way, and eLumen probably prints an AA and a noncredit certificate the same way.
- **A3.3** Across catalogs, does the platform explain more of the differences than the subtype does? If a WVU
  certificate looks like a WVU degree and nothing like an AVC certificate, then the "band" should follow the
  catalog's ruleset, which the Studio already has. It should not follow the subtype.
- **A3.4** Does CTDL give any subclass its own properties, or its own minimum data? I'll check the schema's domains and
  the Minimum Data Policy.

### A4. The experiment: do rules transfer between subtypes?

This experiment decides the recommendation.

- **A4.1** In a scratch copy (never the live root), I'll write Studio-style rules for the seven sheet properties for
  one subtype in one catalog, run them on that catalog's other subtypes, and score them against values I've labelled
  by hand. The result is a **transfer matrix**: rows are the subtypes the rules were written for, columns are the
  subtypes they were tested on, and each cell is a match rate.
- **A4.2** I'll then write one set of rules for all subtypes in the catalog, and compare its accuracy with the rules
  written per subtype. If the shared rules cost little, "one entry" wins.
- **A4.3** Which properties break the transfer? My guess is that Name and Description transfer and Credential Type
  doesn't. Credential Type is one rule with a lookup table, not a reason for a new class.
- **A4.4** Locating records: is "where does one credential start and stop on a page" the same for every subtype? A
  department page that holds a B.A., a B.S. and a minor is the hard case. So is one degree split over several pages
  (Marshall emphases, WVU campuses).

### A5. Auditing my own work

- **A5.1** Hand labels are checked twice. A second pass by a separate agent re-reads a random sample of each subtype
  without seeing my labels, and I report how often we disagree.
- **A5.2** Every number in the findings links to the pages it came from, so you can open any cell and check it.
- **A5.3** For each catalog, a sample of pages my sweep said hold **no** credential is checked by hand. This measures
  what the sweep missed.

### A6. What the findings will look like

- **A6.1** A subtype × catalog heatmap of credential counts. It shows where data exists, and which subtypes we can't
  judge at all, such as badges and licenses if no catalog has them.
- **A6.2** A property presence dot matrix, subtypes × properties.
- **A6.3** The rule transfer matrix from A4.1.
- **A6.4** A clustering of subtypes by layout and property profile. Subtypes that land close together could share an
  entry.
- **A6.5** One chart comparing the variation between catalogs with the variation between subtypes.
- **A6.6** Mockups of the class menu at the top of the Studio in all three shapes (one entry, one per family, one per
  subtype), as real-DOM screenshots of the Studio, plus the Rules and Records tabs for the recommended shape. For
  example, a Credential Type facet and column if it's one entry.

---

## Part B: questions only you can answer

**B1. Are these the six catalogs?** I count AVC, CCSF, Marshall, UALR, WVU and UARK (the University of Arkansas
workforce training portal, which was added from the picker).
- **Default:** those six. If you meant a different sixth catalog, tell me which one.

**B2. What does one menu entry ("band") commit us to?** Today an entry in the class menu has its own property tab,
rules, ruleset, golden records, AI runs and scores, and later its own extractor and ML model. A middle ground exists:
**one Credential entry** with Credential Type as a property, where the Rules and Records tabs can filter by type, and
a rule can be limited to some types when it really has to differ. Rules for a property would be shared unless they
had to split.
- **Default:** the recommendation compares three shapes: (a) one entry with type-scoped rules where needed, (b) one
  entry per family (Degree, Certificate, Other), and (c) one entry per subtype. An ML model per entry isn't part of
  this decision.

**B3. How alike is "alike enough" to share an entry?** The issues set a 90% accuracy target per property.
- **Default:** two subtypes share an entry when rules written for one score at least 90% on the other in the same
  catalog, or when the shared ruleset loses less than 5 points against rules written per subtype. Below that, they
  split.

**B4. Subtypes we can't see.** Badges, licenses, certifications and diplomas will probably be missing from all six
catalogs, so research has no evidence for them.
- **Default:** they join the Credential entry, with a note that nothing has tested them. They don't get entries of
  their own until we have a catalog that has them.

**B5. Is a minor, a concentration, an emphasis or a track a Credential?** Usually no award is conferred for them, but
some schools print a minor on the transcript. Marshall and UALR have hundreds of them.
- **Default:** no. They stay Learning Programs only. Research still counts them, so the cost of either answer is
  known. This also goes on the list of asks for Jared.

**B6. How exhaustive is "exhaustive"?** The five course crawls have 8,241 pages (UALR alone has 4,439), and UARK adds more. Having an AI
read every page is slow and expensive.
- **Default:** a scripted sweep reads every page for award words and program-page signals. AI reads every page the
  sweep flags, plus a random sample of the pages it didn't flag (A5.3), so the misses are measured rather than
  assumed.

**B7. Which property list?** The sheet's tab has seven rows (fact 2), and issue #503 lists eight different ones (fact
3).
- **Default:** the sheet's seven rows, as for Learning Program. I'll also note, without building rules, whether Credit
  Value and Coded Notation are printed, since you may want them later.

**B8. One page, two records.** A page like "Accountancy, M.Acc." describes a Learning Program and the Credential it
leads to.
- **Default:** each class gets its own record from the same page, and research doesn't link the two. A later question
  can decide whether a Credential points at its program.

**B9. Where research runs.** Rules for the experiment (A4) could go into the live Studio as draft rules, or into a
local scratch copy only.
- **Default:** a local read-only copy. Nothing is written to the live Azure root or published during research.

**B10. Where you review it.** Learning Program used a Paradev page with screenshots and charts per wave.
- **Default:** the same. The docs go in `golden-dataset-studio/docs/qrspi/credentials/`, and the research findings
  and charts go on a Paradev page.

### Asks for Jared (sent once research has examples)

These go to Jared with real pages attached, not before.

- **J1.** California certificates: which CTDL class is a "Certificate of Achievement", a "Certificate of
  Accomplishment" or a "Certificate of Competency"? And a noncredit certificate?
- **J2.** How specific should Credential Type be? Is "Music, B.A." a Bachelor of Arts Degree (the leaf) or a Bachelor
  Degree (its parent)? Where does `B.S.M.E.` or `B.B.A.` go?
- **J3.** Is a minor a Credential (B5)?
- **J4.** The sheet has no Subject Webpage row for Credential, though Course and Learning Program have one. Did he
  leave it out on purpose?
