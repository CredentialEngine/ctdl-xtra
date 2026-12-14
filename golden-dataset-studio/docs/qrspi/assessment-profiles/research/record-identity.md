# One record per what? The exam, keyed by its exam code

Researched 2026-12-11 against the live site, because no crawl of learn.microsoft.com exists yet (see
[`microsoft-learn-crawl.md`](microsoft-learn-crawl.md)).

## What CTDL says

From CE's schema (`CredentialEngine/Schema-Development`, `src/Schema/ctdl/Split/`):

- **`ceterms:AssessmentProfile`** is an "entity that describes the key characteristics of an assessment **for a
  credential**", meant for "stand-alone assessments".
- **`ceterms:Certification`** is a credential: "Time-limited, revocable, renewable credential awarded by an
  authoritative body for demonstrating the knowledge, skills, and abilities…".
- **The link between them.** A credential `ceterms:requires` a ConditionProfile whose `ceterms:targetAssessment`
  (range `ceterms:AssessmentProfile`) is the assessment. From the other side, the assessment `ceterms:isRequiredFor`
  the credential.

So a Microsoft **certification** is a `ceterms:Certification`, and its **exam** is the `ceterms:AssessmentProfile`.
**One Assessment Profile record is one exam.** The page we read it from is usually the certification's page, because
Microsoft prints the exam there.

## What the site holds

Microsoft's own browse API (`/api/contentbrowser/search/credentials?locale=en-us`) lists 127 credentials. Saved as
[`credentials-browse-2026-12-11.json`](credentials-browse-2026-12-11.json):

| Kind | Count | Exam on the page |
|---|---|---|
| Certification | 76 | 72 name exactly one exam; 4 are "umbrella" Office Specialist certifications earned by passing other certifications' exams, with no exam of their own |
| Examination (`/credentials/certifications/exams/<code>/`) | 14 | one exam each; 9 of them are also a certification page's exam |
| Applied Skills | 37 | none: a lab assessment with no code |

I fetched all 90 certification and exam pages. Per page, the code is in:
- the "Schedule exam" link (`examUid=exam.DP-800`) on 58 pages;
- else the printed "Exam DP-800 study guide" / "Exam MO-100" text;
- else, on the 4 umbrella pages, only in the API's `exams` list.

Result per page: [`exam-codes-2026-12-11.csv`](exam-codes-2026-12-11.csv).

- **77 distinct exams.** No page names two exams of its own.
- **9 exam codes appear on two pages,** the certification page and the exam page (AZ-305, AZ-400, SC-100, …). These
  are one record, found twice.
- **The exam has no page of its own** in most cases. `/exams/dp-800/` is a 404, and the DP-800 exam is described on
  the "Microsoft Certified: SQL AI Developer Associate" page.

## External Identifier = the exam code

- **The sheet's sample uses it:** External Identifier `DP-800`.
- **Every exam prints one.** Microsoft's own uid is `exam.DP-800`, and every one of the 77 exams has a code.
- **It is the resource ID in golden data,** as `record_external_identifier` is for every class (issue #368). It is
  unique per exam across the site, and stable when the certification is renamed.
- **The form:** upper case with the hyphen, as printed: `DP-800`, `MO-100`, `77-726`, `62-193`.

**Not the certification's URL slug.** A slug such as `developing-ai-enabled-database-solutions` names the credential,
not the assessment, and it changes when Microsoft renames a certification.

## The example: an exam page (Seth, 2026-12-11: "that's a credential; an assessmentProfile is like an exam or test")

The first example drew its Name and Description from a certification page, and those describe the credential. An
**exam page** describes the exam itself. Microsoft marks these pages `<meta name="page_kind" content="examination">`
and `schema="Examination"`, at `/en-us/credentials/certifications/exams/<code>/`, and there are 14 of them.

[Exam AZ-305](https://learn.microsoft.com/en-us/credentials/certifications/exams/az-305/):

| Property | Value | Where |
|---|---|---|
| External Identifier | `AZ-305` | the heading "Exam AZ-305: …", the URL, `uid` `exam.az-305` |
| Name | Designing Microsoft Azure Infrastructure Solutions (the heading reads "Exam AZ-305: Designing Microsoft Azure Infrastructure Solutions") | `<h1>` |
| Description | "This exam measures your ability to accomplish the following technical tasks: design identity, governance, and monitoring solutions; design data storage solutions; design business continuity solutions; and design infrastructure solutions." | Schedule exam box |
| Language | English, Japanese, Chinese (Simplified), Korean, German, French, Spanish, Portuguese (Brazil), Chinese (Traditional), Italian | "Languages:" in the Schedule exam box |
| Life Cycle Status Type | Active | "Retirement date: none" |
| Subject Webpage | https://learn.microsoft.com/en-us/credentials/certifications/exams/az-305/ | canonical link |
| In Catalog | none | |

- **More on the page:** "Passing score: 700."; "Assessed on this exam", with four skill areas weighted 15–35%; "Part of the
  requirements for: Microsoft Certified: Azure Solutions Architect Expert". That last one is the
  `isRequiredFor` link to the credential.
- **The page's opening paragraphs** ("As an Azure solutions architect, you have subject matter expertise…")
  describe the candidate, not the exam.

**What changes:**
- **Exam pages are the clean source.** All 14 give a name, description, languages and retirement date of the exam's
  own.
- **The other ~63 exams have no exam page.** For DP-800, the certification page carries only the code, a practice
  assessment and a languages list: no exam title and no exam description. Whether those certification pages yield
  Assessment Profiles, and with which name, is now an open question for Seth.

## What this means for the class

- **Record locator:** each exam a certification or exam page names. Two pages for one exam become one record. An
  umbrella certification yields no record.
- **Name:** on a certification page, the sheet and the Registry take the certification's name ("Microsoft
  Certified: SQL AI Developer Associate"). On an exam page, it is the exam's title ("Designing Microsoft Azure
  Infrastructure Solutions"). Research has to settle which name an exam found on both pages gets (Q B3a).
- **Applied Skills:** 37 assessments with no code. They are out of this first pass, unless Seth wants them; then the
  identifier would have to be generated (`assessment-<normalized name>`).
