# Answers, pass 1 (Eric, 2026-12-09, voice review of 01-questions-for-eric.md)

Settled items are not asked again in the next round.

## Settled

- **Catalogs (question 9).** The five in #571: AVC, CCSF, Marshall, UALR, WVU. No UARK.
- **Which lists count (question 2).** Lists printed on the page of the course, program or credential they belong to.
  The table of cases stands as written (Eric: "seems right", pending SME confirmation).
- **One menu entry (question 1).** One **Competency Framework** entry; each record is a framework holding its
  competencies as a list, each competency one sentence of text. The mockups still show all three shapes, **with
  real examples**.
- **Framework Name (questions 4 and 5).** The framework's name is the name of the record it belongs to: a program's,
  a credential's or a course's heading. The framework class gets its own small Name rule reading that heading,
  duplicating the other class's rule. This keeps each class extracting on its own.
- **CTIDs (question 5).** CTIDs are minted at transformation time, so they are **not an extraction concern and not a
  labelling concern**. The Studio uses the deterministic identifiers below in their place.
- **Identifiers (question 6), changed from the default.** A competency's identifier is built from **its framework's
  name plus its own text**, not its text alone. So the same statement printed in two frameworks is two competencies,
  and every competency is unique. Is Part Of then points at exactly one framework.
- **Why the identifiers exist** (Eric's explanation, recorded for later readers): normalizing means lower-casing and
  removing spaces and dashes. Hashing the normalized text gives a short, deterministic string. Its job is to **join
  labelled (golden) data to extracted data** for scoring, for every record and every relationship. A native
  identifier printed by the catalog (a course code) is preferred where one exists; the hash is the fallback.

## What `isPartOf` and the CTIDs point at (Eric asked to have this made explicit)

Checked against a real Registry record, Salem Community College's framework
`ce-1961d380-baa5-45b2-a5bd-6eac61ff2a59` ("Drawing — Student Learning Outcomes"), its competencies, and its course
ART 104 "Drawing" (fetched 2026-12-09, public read-only API):

| Thing | Points at | In the Registry example |
|---|---|---|
| Framework **CTID** | the framework itself | `ce-1961d380-…` |
| Competency **CTID** | the competency itself, one per statement | `ce-aff57a27-…` "Experiment with skills of hand-eye coordination." |
| Competency **Is Part Of** | **only a Competency Framework**, never a course, program or credential (the sheet's value type is `ceasn:CompetencyFramework`) | `ceasn:isPartOf` → the framework's URI |
| Course → framework | goes **the other way**, on the course: `ceterms:teaches`, a list of alignments naming the framework and one competency each | ART 104 `ceterms:teaches` → `{framework: ce-1961d380-…, targetNode: <competency>, frameworkName: "Drawing - Student Learning Outcomes"}` |

So the course's native identifier never goes into Is Part Of. It can still help **name** the framework, since the
framework belongs to that course. The same example also shows things the sheet doesn't ask for: `isTopChildOf`,
`listID` ("1"), `competencyCategory` ("Student Learning Outcome"), a framework name of the form
"<course name> — Student Learning Outcomes", and a description that names the course and its code ("Student learning
outcomes for Drawing (ART 104) at Salem Community College (2024-2025 Catalog).").

**Proposed identifiers** (for confirmation in round 2):

| Record | Studio identifier (stands in for the CTID) |
|---|---|
| Competency Framework | `competencyframework-<the parent's native identifier if the page prints one (a course code), otherwise the parent's normalized name>` |
| Competency | `competency-<hash of (framework identifier + normalized competency text)>` |
| Competency's Is Part Of | the framework's identifier |

## Handed to a separate workstream

- **Capturing insights.** Eric wants a knowledge base of what the project learns (from Jared, from data, from
  labeller comments, from Claude run artifacts, from meetings), kept in the repo through a new ADR practice. That runs
  as its own QRSPI in the Paradev workspace "Insights + ADRs" (branch `insights-adr-qrspi`). Insights named here and
  passed on to it: the join identifier above; false negatives cost far more than false positives and the Studio has
  no way to show them yet; outcome lists are mostly on program pages; CTIDs are minted at transformation time.

## Still open (next round)

- **The false-negative strategy for competencies.** Eric: "we still don't have a good false negative strategy. The
  ones that show up will be labelled, but the ones that don't show up, how would we ever know in the UI?" The inbox
  idea from Credential is still unbuilt. Round 2 needs a concrete proposal for competencies.
- **Question 3** (on a page that is both a program and a credential, whose framework is it?) wasn't discussed.
- **Question 5, the rest:** Description (generated from a template or printed?), In Language, Publisher.
- **Question 7** (what one competency is: sub-points, lead-ins, sentences) and **question 8** (exhaustive labelling,
  approving a whole framework at once) weren't discussed.
- The framework identifier above (native course code vs. normalized name).
