# Registry research: how competency frameworks are published

This answers questions A6 (from the Registry's side) and A8.1 of [`../01-questions.md`](../01-questions.md), plus five
questions about how real publishers shape Competency Frameworks and Competencies in the Credential Engine Registry.

Fetched 2026-12-09 with public, read-only GETs to `credentialengineregistry.org`. No API key was used. The CTDL-ASN
term pages on credreg.net refuse scripted requests (HTTP 403), so definitions come from the JSON-LD context
(which credreg.net does serve), the local schema and Minimum Data Policy copies in
`~/repos/xtra-mockup/reference/ctdl/`, and the Studio sheet's own definitions. Where a meaning had to be inferred
from real records, the text says so.

## Short answers

1. **None of our five institutions has a single competency framework or competency in the Registry.** AVC, CCSF,
   Marshall, UALR and WVU each own 0 frameworks and 0 competencies, and none of Marshall's 38 or UALR's 190 records
   points at a competency. There is no Registry ground truth for this class at our catalogs.
2. **Colleges that publish frameworks at volume generate them in bulk from the catalog, one framework per course or
   per program.** The name is the parent's name plus a fixed suffix ("ACCT 87AH - … Course Student Learning
   Outcomes"); the description is one fixed sentence per publisher; the publisher is always the college itself;
   `source` is the catalog page; competencies are almost always a flat, top-level list.
3. **Courses point at their framework with `ceterms:teaches`; credentials point at theirs with `ceterms:requires` →
   ConditionProfile → `ceterms:targetCompetency`.** Every linking record names exactly one framework and lists every
   one of its competencies. One framework can be linked from several records: at Foothill, one "Accounting Program
   Learning Outcomes" framework is required by an A.A. degree and ten certificates that share one catalog page; at
   Accelerate Montana, one framework is linked from two Learning Programs and a Micro-credential.
4. **No publisher reuses a competency.** Across all 264,626 competencies in the Registry's 14,357 frameworks, every
   competency CTID belongs to exactly one framework and `isPartOf` always holds a single value. Identical text is
   instead **repeated as separate competencies**: one De Anza statement appears 140 times, in 140 frameworks, under
   140 CTIDs.
5. **The Minimum Data Policy requires five properties on a framework (CTID, Name, Description, In Language,
   Publisher) and three on a competency (CTID, Competency Text, Is Part Of).** Everything else, including Competency
   Category, List ID, Is Top Child Of and Is Child Of, is "recommended".

---

## Method

| Endpoint | Used for |
|---|---|
| `https://credentialengineregistry.org/ce-registry/search?owned_by={org}&@type=ceasn:CompetencyFramework` | Frameworks an organization owns. `X-Total` gives the count. |
| `…/search?@type=ceasn:CompetencyFramework&per_page=100&page=N` | Every framework in the Registry (144 pages). Kept as a compact extract. |
| `…/search?owned_by={org}&envelope_ctdl_type={class}&per_page=200` | An organization's Courses, Learning Programs and credentials (49 credential classes), to see how they point at frameworks |
| `…/search?envelope_ctdl_type=ceterms:LearningProgram&per_page=200&page=N` | Every Learning Program, to find the ones that point at competencies |
| `https://credentialengineregistry.org/graph/{ctid}` | One framework with all its competencies |
| `https://credentialengineregistry.org/resources/{ctid}` | One record (course, credential, organization) |
| `https://credreg.net/ctdlasn/schema/context/json` | The CTDL-ASN JSON-LD context: the value type of each term (no definitions) |

**A search quirk worth knowing.** Filtering with `envelope_ctdl_type=ceasn:CompetencyFramework` counts every node
inside each framework envelope, so it says Salem owns 5,708 "frameworks". Filtering with
`@type=ceasn:CompetencyFramework` counts the frameworks themselves (Salem: 118) and `@type=ceasn:Competency` the
competencies (Salem: 5,590). All counts below use `@type`. A filter on `ceasn:publisher=` returned 0 even for Salem,
so it does not work; ownership (`owned_by`) is the reliable filter.

The raw Registry files are not kept in the repo (about 9.5 MB); the scripts in [`scripts/`](scripts/) fetch them again into `registry-raw/`.

| File | Content |
|---|---|
| `our-orgs-competency-counts.csv` | Q1 counts for the five institutions (and Salem as a control) |
| `search/fts-fw-*.json` | Full-text searches for each institution's name, restricted to frameworks |
| `search/{marshall,ualr,rcbi}-owned-all.json(.gz)` | Every record those three own, scanned for competency links |
| `all-frameworks-compact.jsonl.gz` | One line per framework in the Registry (14,357): name, description, language, publisher, source, competency count, categories, depth, properties used. Competency texts were used for Q4 but not kept (86 MB). |
| `framework-owner-names.json` | Owner CTID → name and state, for the 210 organizations that own frameworks |
| `graph/{ctid}.json` | 13 full frameworks quoted below |
| `resources/{ctid}.json` | Courses and credentials quoted below |
| `links/links-{owner}.json(.gz)` | For 11 publishers: every Course, Learning Program and credential that points at a competency, and how |
| `links/learningprograms-with-competency-links.jsonl` | The 13 Learning Programs (of 20,315) that point at competencies |
| `schema/ctdlasn-context.json` | The CTDL-ASN JSON-LD context |

---

## 1. Our five institutions publish no competencies

| Organization | Org CTID | Records owned | Frameworks owned | Competencies owned |
|---|---|---|---|---|
| Antelope Valley College | `ce-c67bf86a-7ed0-4ea0-9d0e-049a7f18c345` | 1 (itself) | 0 | 0 |
| Antelope Valley CCD | `ce-f20746b5-3837-4c2b-9dc6-b26ce48ee5bf` | 1 | 0 | 0 |
| City College of San Francisco | `ce-bc50c9a0-01ee-4baf-9a2b-bafc29ca9082` | 1 | 0 | 0 |
| Marshall University | `ce-6e3b9fd7-10f5-4acd-800d-4fe4e3aadee5` | 38 | 0 | 0 |
| Marshall RCBI | `ce-5b02907c-a9ec-4fe4-a86a-dd013756ca4f` | 4 | 0 | 0 |
| UA Little Rock | `ce-e439cfc7-6db2-46b3-9a21-5ec5de0f2988` | 190 | 0 | 0 |
| West Virginia University | `ce-3cc4e2c2-9e8d-4097-8674-5938ffc6c6d4` | 1 | 0 | 0 |
| *Salem Community College (control, to show the query works)* | `ce-c2292122-adc3-4133-b44e-07f74f20fc2e` | 5,926 | **118** | **5,590** |

Three more checks, all empty:

- **Nobody else published frameworks for them.** No framework in the whole Registry has any of the five as its
  publisher or creator (checked over all 14,357 frameworks). Full-text searches for "Antelope Valley", "City College
  of San Francisco", "CCSF", "Little Rock" returned 0 frameworks. "Marshall University" (14 hits) and "West Virginia
  University" (12 hits) matched only loosely: every hit is a Tennessee college's "University Parallel" framework,
  owned by someone else (for example `ce-fe813c10-ad09-4bbb-9ee8-d6fbddc0fc94`).
- **Their credentials don't point at competencies.** All 38 Marshall records, 190 UALR records and 4 RCBI records were
  scanned. They contain `CredentialAlignmentObject`s, but only for `instructionalProgramType`, `occupationType`,
  `degreeMajor`, `credentialStatusType` and similar. None has `teaches`, `requires/targetCompetency` or a link to a
  `ceasn:` record.
- **The California frameworks in the Registry are not AVC's or CCSF's.** The only California community colleges that
  own frameworks are De Anza (2,078), Foothill (2,001) and Chaffey (201).

**So A8.1 has no answer from our catalogs.** The shapes in section 2 come from other colleges.

---

## 2. How colleges that publish many frameworks shape them

The Registry holds **14,357 frameworks and 264,626 competencies**, owned by 210 organizations. The biggest
college publishers, with California first:

| Publisher | State | Frameworks | Competencies | Median per framework |
|---|---|---|---|---|
| De Anza College `ce-3568a5fd-…` | CA | 2,078 | 16,546 | 8 |
| Foothill College `ce-02f4781d-…` | CA (the record has no state) | 2,001 | 17,975 | 8 |
| Chaffey College `ce-e993c80b-…` | CA | 201 | 839 | 4 |
| Ivy Tech Community College `ce-1abb6c52-…` | IN | 2,282 | 27,167 | 9 |
| Forsyth Technical CC `ce-0f390b16-…` | NC | 921 | 1,122 | 1 |
| Rio Salado College `ce-2198982c-…` | AZ | 757 | 7,732 | 9 |
| Community College of Denver `ce-b692697b-…` | CO | 754 | 6,982 | 8 |
| Salem Community College `ce-c2292122-…` | NJ | 118 | 5,590 | 37.5 |
| Bergen Community College `ce-2f02a62a-…` | NJ | 107 | 530 | 5 |

### 2a. One framework per course or per program, named after it

Every one of these publishers makes **one framework per parent record**. The name is the parent's name plus a fixed
suffix. Per publisher the pattern is nearly constant:

| Publisher | Course framework name | Program framework name |
|---|---|---|
| De Anza | "APRN 60F - No-Start Diagnosis Course Student Learning Outcomes" `ce-b0a11df3-4b17-4144-800a-f592a12336cd` | "Program Learning Outcomes for Associate in Arts (A.A.) Degree in Network Administration" `ce-dbf951fb-4611-48b3-8792-68a9458b76f9` |
| Foothill | "NCAL 419I - Improvisation For Older Adults: Student Learning Outcomes and Course Objectves" `ce-ae53318b-f667-4457-891a-897ff8bef54f` (1,880 of 2,001 use this suffix, typo included) | "Accounting Program Learning Outcomes" `ce-f6b6d958-ad11-42d4-8d58-f3a0b67caadf` |
| Chaffey | (none) | "Environmental Science - Associate in Science for Transfer Program Learning Outcomes" `ce-19a84bd3-13d6-402b-9463-9aa2a25658bb` (all 201 end "… Program Learning Outcomes") |
| Salem | "Drawing — Student Learning Outcomes" `ce-1961d380-baa5-45b2-a5bd-6eac61ff2a59` (all 118) | (none) |
| Ivy Tech | "BOAT 009 - Introduction to Keyboarding's Major Course Learning Objectives" | (none) |
| Rio Salado | "HIS102: History of Western Civilization 1789 to Present's Official Course Competencies" | (none) |
| Denver | "ACC 1012: Managerial Accounting" (the course name alone) | (none) |
| Bergen | (none) | "Liberal Arts AA - Economics Option's Program Learning Outcomes" `ce-25cd0237-3cdc-4509-8663-3d658d506387` |

Course framework names usually start with the **course code**; program framework names carry the **award**
("Associate in Arts (A.A.) Degree in …", "Certificate of Achievement").

**Name collisions are rare.** After lower-casing and removing spaces and dashes, De Anza has 2 names used twice (4
frameworks of 2,078, for example two "AUTO 360N - Hybrid Vehicle Safety and Maintenance" frameworks), Ivy Tech 5 (10
of 2,282), Foothill, Chaffey and Salem none. Including the course code in the name is what keeps them apart.

### 2b. Description: one fixed sentence per publisher, never text from the page

| Publisher | Description | How many |
|---|---|---|
| De Anza | "Upon completion, students will be able to demonstrate the following course student learning outcomes." / "… program learning outcomes." | 1,856 / 222 of 2,078 (two sentences in total) |
| Foothill | "Upon completion, students will be able to demonstrate the following student learning outcomes and course objectives." | 1,880 of 2,001 |
| Chaffey | "Program learning outcomes are identified and assessed within the Environmental Science program." (the program's name inserted) | 201 of 201 |
| Bergen | the same template as Chaffey: "Program learning outcomes are identified and assessed within the Liberal Arts AA - Economics Option program." | 107 of 107 |
| Salem | "Student learning outcomes for Drawing (ART 104) at Salem Community College (2024-2025 Catalog)." (name, code, school, catalog year) | 116 of 118 |
| Ivy Tech | "Upon successful completion of this course the student will be able to demonstrate each of the major course learning objectives." | 2,061 of 2,282 |
| Rio Salado | "Graduates will be able to:" | 757 of 757 |
| Denver | "This is the course competency framework for ACC 1012: Managerial Accounting" | 749 of 754 |
| Accelerate Montana | "These are the competencies associated with Job Site Ready." `ce-d5569375-f12b-46eb-b56b-790d1a167c57` | (the exact form of the sample in the Studio sheet) |

Two kinds, then: **a generic lead-in sentence** ("Upon completion, students will be able to demonstrate…", "Graduates
will be able to:"), the same on every framework, or **a template with the parent's name filled in** (Chaffey, Bergen,
Salem, Denver, and the sheet's own sample). Across the Registry, 1,150 of 14,357 frameworks simply repeat the name as
the description (Ivy Tech: 186). None of these publishers prints a per-framework description taken from the page.
Description is required by the Minimum Data Policy, which is why every framework has one.

### 2c. Language: `en` mostly; the case varies

Framework `ceasn:inLanguage` across all 14,357 frameworks: **`["en"]` 11,517**, `["en-US"]` 2,363, `["en-us"]` 475,
`["en-gb"]` 2.

| Publisher | inLanguage |
|---|---|
| De Anza, Foothill, Salem, Ivy Tech (2,278 of 2,282), Rio Salado, Bergen, Forsyth (900 of 921) | `["en"]` |
| Chaffey | `["en-us"]` (lower case) |
| Denver, Accelerate Montana | `["en-US"]` |

The language **keys** on text are a separate thing and almost always `en-us`: `"ceasn:name": {"en-us": "Drawing —
Student Learning Outcomes"}` (14,316 of 14,357). Salem's framework uses both in one record:

```json
"ceasn:name": { "en-us": "Drawing \u2014 Student Learning Outcomes" },
"ceasn:inLanguage": [ "en" ],
```

### 2d. Publisher: the college's own organization record

The publisher equals the owner in **13,953 of 14,357** frameworks, and in **every** framework of De Anza, Foothill,
Chaffey, Salem, Ivy Tech, Forsyth, Rio Salado and Denver. `ceasn:creator` is the same organization, and
`ceasn:publisherName` repeats its name:

```json
"ceasn:creator":   ["https://credentialengineregistry.org/resources/ce-c2292122-adc3-4133-b44e-07f74f20fc2e"],
"ceasn:publisher": ["https://credentialengineregistry.org/resources/ce-c2292122-adc3-4133-b44e-07f74f20fc2e"],
"ceasn:publisherName": { "en-us": ["Salem Community College"] }
```

The 356 exceptions are third-party publishing (NC3 publishes for Lincoln Electric, Trane and others) and two broken
cases (see Surprises). 48 frameworks have no publisher at all, although the policy requires it.

### 2e. Source: the catalog page the list came from

| Publisher | `ceasn:source` example |
|---|---|
| De Anza, course | `https://www.deanza.edu/catalog/courses/outline.html?y=2024-2025&course=aprnd060f` |
| De Anza, program | `https://deanza.elumenapp.com/catalog/2024-2025/program/network-administration-fall-2024` |
| Foothill, course | `https://catalog.foothill.edu/course-outlines/NCAL-419I` |
| Foothill, program | `https://catalog.foothill.edu/degrees-certificates/accounting` |
| Chaffey | `https://chaffey.programmapper.com/academics/interest-clusters/…/programs/2f1cd95f-…` |
| Salem | a SharePoint PDF of the catalog (`https://salemcommunitycollege.sharepoint.com/:b:/s/AcademicAffairsTeamSite/…`) |
| Denver | none (all 754) |

11,131 of 14,357 frameworks have a source. These publishers use it for **the web page the list was read from**,
although the policy defines Source as "the original competency framework which this resource is based on or derived
from" (section 5). That is the same use the Studio would make of it: the page URL.

### 2f. Competency Category: separates outcomes from objectives, inside one framework

| Publisher | `ceasn:competencyCategory` values |
|---|---|
| De Anza | "Course Objective" 11,905, "Course Student Learning Outcome" 3,900, none 741 (all program competencies) |
| Foothill | "Course Objective" 13,353, "Student Learning Outcome" 4,216, "Program Learning Outcome" 406 |
| Salem | "Student Learning Outcome" 5,590 (all) |
| Ivy Tech | "Objective" 20,277, none 6,890 |
| Rio Salado | "Course Competency" 5,735, none 1,997 |
| Forsyth | "Competency" 900, none 222 |
| Chaffey, Bergen, Denver | none; Chaffey puts "Program Learning Outcome" in `ceasn:competencyLabel` instead |

**De Anza and Foothill put a course's outcomes and its objectives in one framework and tell them apart by
category.** De Anza's APRN 60F framework `ce-b0a11df3-4b17-4144-800a-f592a12336cd` holds 1 "Course Student Learning
Outcome" and 5 "Course Objective" competencies, and the `listID` restarts at 1 for each category:

| listID | competencyCategory | competencyText |
|---|---|---|
| 1 | Course Student Learning Outcome | Identify basic internal combustion principles for the gasoline engine. |
| 1 | Course Objective | Identify the requirements for combustion in an engine |
| 2 | Course Objective | Describe how to test and diagnose batteries, starting and charging systems |
| … | … | … |
| 5 | Course Objective | Describe how to test a gasoline fuel delivery system |

The Registry-wide top values are "Competency" (40,614), "Course Objective" (25,258), "Tasks to DWAs", "Objective",
"Student Learning Outcome" (15,119), "Criterion", "Course Competency", "Program Learning Outcome" (3,736); 84,669
competencies have none. The category is free text, chosen by each publisher.

Chaffey's version, with the label in a different property:

```json
{
  "@type": "ceasn:Competency",
  "ceasn:listID": "1",
  "ceterms:ctid": "ce-533cf2fb-f128-458a-a946-2cb280b41c21",
  "ceasn:isPartOf": "https://credentialengineregistry.org/resources/ce-19a84bd3-13d6-402b-9463-9aa2a25658bb",
  "ceasn:inLanguage": ["en-us"],
  "ceasn:isTopChildOf": "https://credentialengineregistry.org/resources/ce-19a84bd3-13d6-402b-9463-9aa2a25658bb",
  "ceasn:competencyText": { "en-us": "Demonstrate skill in scientific thinking, communication, problem solving, and experimental methodology." },
  "ceasn:competencyLabel": { "en-us": "Program Learning Outcome" }
}
```

### 2g. List ID: the printed position

`ceasn:listID` is a string "1", "2", "3"… in Salem, Chaffey, Foothill, Ivy Tech and Rio Salado. De Anza sets it on
course competencies (restarting per category, above) but not on program competencies; Bergen and Denver don't set
it. 34% of all competencies in the Registry have one.

### 2h. Depth: almost always flat

Every competency in De Anza (16,546), Chaffey, Salem, Rio Salado, Bergen, Denver and Forsyth is a **top-level**
competency (`isTopChildOf` the framework, no `isChildOf`). Only 866 of 14,357 frameworks have any child at all.

**How sub-points are represented, three ways:**

1. **As real children (Foothill: 228 of 17,975).** Foothill's NCAL 419I framework `ce-ae53318b-…`:

   ```json
   { "ceterms:ctid": "ce-0245e252-4407-412d-b745-159ba325eb60", "ceasn:listID": "2",
     "ceasn:isTopChildOf": "https://credentialengineregistry.org/resources/ce-ae53318b-f667-4457-891a-897ff8bef54f",
     "ceasn:hasChild": ["…/ce-9530f8a9-18eb-4fbe-9ef6-bdbe3871f30b", "…/ce-e637a8c4-83ae-4701-8524-585b5166c993"],
     "ceasn:competencyText": { "en-us": "Broaden their ability to receive, process, and act on new ideas through listening enhancement." },
     "ceasn:competencyCategory": { "en-us": "Course Objective" } }

   { "ceterms:ctid": "ce-e637a8c4-83ae-4701-8524-585b5166c993", "ceasn:listID": "2",
     "ceasn:isPartOf": "https://credentialengineregistry.org/resources/ce-ae53318b-f667-4457-891a-897ff8bef54f",
     "ceasn:isChildOf": ["https://credentialengineregistry.org/resources/ce-0245e252-4407-412d-b745-159ba325eb60"],
     "ceasn:competencyText": { "en-us": "Cooperative discovery." } }
   ```

   The child has `isPartOf` (the framework) and `isChildOf` (its parent competency), but not `isTopChildOf`.

2. **Flattened into the top level (Salem).** Salem's Drawing framework has 40 top-level competencies numbered 1-40,
   but the catalog clearly had an outline: listID 6 is a heading-like goal and 7-9 are its points.

   | listID | competencyText |
   |---|---|
   | 6 | Students will implement positive and negative space to create a series of drawings. Students will explore the positive n… |
   | 7 | Identify positive and negative space. |
   | 8 | Use negative space to define imagery. |
   | 9 | Examine drawing from observation to create positive negative drawings. |

   That is why Salem's median is 37.5 competencies per course and one course, "Fundamentals of Anatomy and
   Physiology" (BIO 150) `ce-2b37be71-4a62-47c7-8ddb-c0c85e740bf4`, has **301**.

3. **As a parsing accident (Ivy Tech).** COMM 212 `ce-7c59a031-af05-44a1-9e50-0c574e456ec5` keeps the catalog's
   numbering in the text ("1.\tIdentify, describe, and explain…") and turned a wrapped line into a child: competency
   5 "Compare and contrast communication styles between cultures such as African American," has one child,
   "Latino, Indian, Middle Eastern, Native Americans, and Asians." 415 Ivy Tech texts start with a number.

### 2i. Competency text: the statement alone, no lead-in

The lead-in ("Upon completion, students will be able to:") is never repeated in each competency; where a publisher
keeps it, it is in the framework description (2b). Most texts start with the verb ("Identify…", "Describe…").
Some keep the subject: 1,515 of Foothill's 17,975 start "Students will…" ("Students will be able to explain
accounting terminology, concepts, principles, and frameworks."), 815 of Salem's 5,590. Trailing periods depend on the
publisher: 100% at Foothill and Salem, 71% at De Anza, 3% at Denver.

---

## 3. How frameworks link to courses, programs and credentials

The link always goes **from the parent to the framework**, never the other way: a competency's `isPartOf` names only
its framework, and a framework has no property naming its course or credential. The parent holds a list of
`CredentialAlignmentObject`s, **one per competency**, each naming the framework and that competency.

Checked for 11 publishers (all of their Courses, Learning Programs and credentials, 49 credential classes):

| Publisher | Course → framework | Credential → framework | Learning Program → framework |
|---|---|---|---|
| Salem | 116 Courses, `teaches` | none (39 credentials, none link) | none owned |
| De Anza | 1,761 Courses, `teaches` | 222 credentials, `requires` → `targetCompetency` | none owned |
| Foothill | 1,731 Courses, `teaches` | 220 credentials, `requires` → `targetCompetency` | none owned |
| Chaffey | none (884 Courses, none link) | 175 credentials, `requires` → `targetCompetency` | none owned |
| Bergen | none | 107 credentials, `requires` → `targetCompetency` | none owned |
| Forsyth, Denver | 917 and 148 Courses, `teaches` | none | Forsyth owns none; Denver's 3 don't link |
| Rio Salado | 584 `LearningOpportunityProfile`s (its course records), `teaches` | 163 credentials of 7 classes, `requires` → `targetCompetency` | 1 owned, does not link |
| Google | | 3 Certificates, `requires` → `targetCompetency` | 10 Learning Programs, `teaches` |
| Accelerate Montana | | 1 Micro-credential, `recommends` → `targetCompetency` | 2 Learning Programs, `teaches` and `requires` → `targetCompetency` |

**Course, `ceterms:teaches`.** Salem's ART 104 "Drawing" `ce-c93dabcf-dc2a-4491-9c11-feda59cc5ec6` has 40 of these,
one per competency:

```json
"ceterms:teaches": [
  { "@type": "ceterms:CredentialAlignmentObject",
    "ceterms:framework": "https://credentialengineregistry.org/resources/ce-1961d380-baa5-45b2-a5bd-6eac61ff2a59",
    "ceterms:targetNode": "https://credentialengineregistry.org/resources/ce-9a4f0e6e-c568-48d5-a999-d36cf0e64676",
    "ceterms:frameworkName": { "en-US": "Drawing - Student Learning Outcomes" },
    "ceterms:targetNodeName": { "en-US": "Analyze the different materials used within the class." } },
  …
]
```

**Credential, `ceterms:requires` → ConditionProfile → `ceterms:targetCompetency`.** Foothill's "Accounting -
Associate Of Arts Degree" `ce-c0eae014-97e0-4449-9dc6-bf4c2547484a`:

```json
"ceterms:requires": [
  { "@type": "ceterms:ConditionProfile",
    "ceterms:name": { "en-US": "Requires" },
    "ceterms:description": { "en-US": "Condition for Accounting - Associate Of Arts Degree" },
    "ceterms:targetCompetency": [
      { "@type": "ceterms:CredentialAlignmentObject",
        "ceterms:framework": "https://credentialengineregistry.org/resources/ce-f6b6d958-ad11-42d4-8d58-f3a0b67caadf",
        "ceterms:targetNode": "https://credentialengineregistry.org/resources/ce-7eeeccf5-8e9f-4fdd-9e60-9456f86ac735",
        "ceterms:frameworkName": { "en-US": "Accounting Program Learning Outcomes" },
        "ceterms:targetNodeName": { "en-US": "Students will be able to explain accounting terminology, concepts, principles, and frameworks." } } ] } ]
```

Chaffey's ConditionProfile description says it outright: "In earning this credential, learners will complete the
following competency framework(s)."

**Learning Program, `ceterms:teaches`** (and sometimes also `requires`). Only **13 of the Registry's 20,315 Learning
Programs** point at any competency (10 Google, 2 Accelerate Montana, 1 Arkansas Rural Health Academy). No college in
the table above links a program framework from a Learning Program; they link it from the credential.

**Two more rules held without exception** at the 8 college publishers (Salem, De Anza, Foothill, Chaffey, Bergen, Forsyth, Denver, Rio Salado): every linking record names **exactly one
framework**, and it lists **every competency** in that framework (children included, at Foothill). So "the course
teaches this framework" and "the course teaches these competencies" are the same fact.

### Can one framework be linked from both a program and a credential? Yes, with real cases

- **A Learning Program and a credential: Accelerate Montana's "Job Site Ready"** framework
  `ce-d5569375-f12b-46eb-b56b-790d1a167c57` (12 competencies) is linked from
  - the Learning Program "Job Site Ready" `ce-c7c245d6-4972-477b-8bce-c539c69c5004` (`teaches`, and `requires` →
    `targetCompetency` with the description "Learners who complete this program also complete the following
    competency framework."),
  - the Learning Program "Job Site Ready Mobile" `ce-ee2a343e-6a38-4a72-a629-b68e07df8387` (`requires`), and
  - the Micro-credential "Job Site Ready" `ce-0eabbe54-4c7f-43cf-8cc8-9e89286ad148` (`recommends` →
    `targetCompetency`). All three have the subject webpage `https://jobsitereadymt.com`.
- **Several credentials on one catalog page: Foothill's "Accounting Program Learning Outcomes"**
  `ce-f6b6d958-ad11-42d4-8d58-f3a0b67caadf` (2 competencies, source
  `https://catalog.foothill.edu/degrees-certificates/accounting`) is required by the A.A. degree
  `ce-c0eae014-…` and ten Certificates of Achievement (Bookkeeping `ce-a87dfc3b-3618-4697-8f61-4e0f2d5eb876`, Tax
  Specialist `ce-9fce5f2b-2ed2-4ad9-b2f9-440cdadff709`, Payroll Preparation, four "CPA Exam Preparation" certificates
  and others). All eleven have the same subject webpage. Foothill has 36 such frameworks, each linked from an A.A. or A.S.
  degree and one or more certificates. The page printed one list of outcomes, and Foothill published it once.
- **De Anza does the opposite:** each award gets its own framework even when the program is the same. "Program
  Learning Outcomes for Associate in Arts (A.A.) Degree in Graphic Design" `ce-6090031a-…`, "… Certificate of
  Achievement (COA) in Graphic Design" `ce-7703d7a8-…` and "… Certificate of Achievement-Advanced (COA-A) in Graphic
  Design" `ce-8874b1d8-…` are three frameworks, each linked from its own credential (their eLumen source pages differ:
  `graphic-design-fall-2024v2`, `…v2v3`, `graphic-design-fall-2024`).
- **Chaffey has one by mistake:** its ASL framework `ce-cbdef3a7-dadb-4f0f-b158-fe8e2f08be61` is linked from "American
  Sign Language Studies - A.A. Degree" and from "Airframe and Powerplant Technician - Certificate of Achievement"
  `ce-e6163e04-98b3-414d-ae44-3bf183655174`, whose subject webpage is wrongly the ASL program page.

---

## 4. Competencies are never reused; identical text is repeated

**Same CTID in two frameworks: never.** Of 264,626 competency CTIDs in all 14,357 framework graphs, 0 appear in more
than one framework. `ceasn:isPartOf` is a single URI on every competency (never a list), although the sheet marks Is
Part Of as "Multiple".

**Same text as separate competencies: common.**

| Publisher | Competencies | Distinct texts | Texts in two or more frameworks | Competencies carrying them | Repeated inside one framework |
|---|---|---|---|---|---|
| De Anza | 16,546 | 10,429 | 3,169 | 9,270 (56%) | 41 |
| Foothill | 17,975 | 14,128 | 2,066 | 5,696 | 276 |
| Ivy Tech | 27,167 | 21,892 | 3,088 | 8,139 | 467 |
| Rio Salado | 7,732 | 6,393 | 751 | 2,084 | 11 |
| Chaffey | 839 | 619 | 132 | 352 | 0 |
| Bergen | 530 | 460 | 40 | 110 | 0 |
| Salem | 5,590 | 5,464 | 110 | 236 | 0 |

(Texts compared after lower-casing and collapsing spaces.)

Examples:

- "Apply knowledge of basic fitness concepts as they apply to health and wellness." is in **140** De Anza
  frameworks, for example "KNES 37BX - Soccer Level 2" `ce-d805f93a-b568-4340-81c3-e7711311fef3` (competency
  `ce-625b7930-b720-4fd8-a4b9-012b36b8ac3c`) and "KNES 32BX - Advanced Beginning Tennis"
  `ce-4b7998e7-9873-4d95-81ed-85221861812e` (competency `ce-2d92d3b5-f409-4ae8-80f7-c9ef02afa73e`).
- **Cross-listed courses get a full copy each.** De Anza's "APRN 60F", "AUTO 60F" and "AUTO 360F - No-Start
  Diagnosis" are three frameworks (`ce-b0a11df3-…`, `ce-5fdcba19-3cd3-47f3-b50a-cef7b8c0cb87`,
  `ce-881c090d-6c31-47a5-a373-b793a19815b2`) with the same statements under different CTIDs: "Identify basic internal
  combustion principles for the gasoline engine." is `ce-2c4c7792-…`, `ce-20f04557-…` and `ce-d5739bcc-…`.
- Chaffey: "Demonstrate the ability to work effectively as a member of a team." in 17 program frameworks.

This is the same choice Eric made for the Studio (answers pass 1): a competency's identity includes its framework, so
the same sentence in two frameworks is two competencies.

---

## 5. CTDL-ASN definitions and the Minimum Data Policy

**Sources.** credreg.net's term pages return 403 to scripts. Definitions below are quoted from the local Minimum Data
Policy copy (`minimum-data-policy.txt`) and schema copy (`ctdl-schema.json`) in `~/repos/xtra-mockup/reference/ctdl/`,
and from the Studio sheet export (`../competency-properties-2026-12-09.csv`). Value types come from the live JSON-LD
context `https://credreg.net/ctdlasn/schema/context/json` (saved as `registry-raw/schema/ctdlasn-context.json`).

| Term | Definition (quoted) | Value (context) | What real records do |
|---|---|---|---|
| `ceasn:isPartOf` | "Competency framework that this competency is a part of." Sheet usage note: "This property does not indicate whether or not this statement is a top-level statement in the referenced competency framework; only that it is in some way a part of that framework. To indicate that this statement is a top-level statement, use both this property and the isChildOf property." | a URI | On 100% of competencies; always one framework URI |
| `ceasn:isTopChildOf` | "Indicates that this competency is at the top of some arbitrary hierarchy." | a URI | The framework's URI, on top-level competencies only (61% of all competencies). Despite the sheet's note, publishers mark top level with `isTopChildOf`, not `isChildOf`. |
| `ceasn:isChildOf` | "The referenced resource is higher in some arbitrary hierarchy than this resource." | a URI | A parent **competency**'s URI, as a list (Foothill's "Cooperative discovery." above) |
| `ceasn:hasTopChild` | "Top-level child competency of a competency framework." | a URI | On every framework: the list of its top-level competencies, in order |
| `ceasn:hasChild` | "The referenced resource is lower in some arbitrary hierarchy than this resource." | a URI | On a parent competency, listing its children |
| `ceasn:competencyCategory` | "The textual label identifying the category of the competency as designated by the promulgating body." | language-tagged text | Free text: "Student Learning Outcome", "Course Objective", "Program Learning Outcome" (2f) |
| `ceasn:listID` | "An alphanumeric string indicating the relative position of a resource in an ordered list of resources." | string | "1", "2", "3"; restarts per category at De Anza and Foothill |
| `ceasn:source` | "The original competency framework which this resource is based on or derived from." | a URI | In practice the catalog page or PDF the list was read from (2e) |
| `ceasn:publisher` | "An agent responsible for making this resource available." | a URI | The college's organization record |
| `ceasn:creator` | "An entity primarily responsible for making this resource." | a URI | The same organization as publisher |
| `ceasn:competencyLabel` | (not in the local copies; inferred from Chaffey: a short label for the competency) | language-tagged text | Chaffey uses it where others use competencyCategory |

### Minimum Data Policy

**Competency Framework**, "Entity comprised of a logically related set of competencies."

| Required ("you will get an error" without them) | Recommended benchmark |
|---|---|
| CTID (`ceterms:ctid`), Name (`ceasn:name`), Description (`ceasn:description`), In Language (`ceasn:inLanguage`), Publisher (`ceasn:publisher`) | Publisher Name, Creator, Date Copyrighted, Derived From, Has Top Child, Is Version Of, License, Publication Status Type, Repository Date, Rights, Source, Concept Keyword, Concept Term, Date Valid From, Date Valid Until |

**Competency**, "Measurable or observable knowledge, skill, or ability necessary to successful performance of a
person."

| Required | Recommended benchmark |
|---|---|
| CTID (`ceterms:ctid`), Competency Text (`ceasn:competencyText`), Is Part Of (`ceasn:isPartOf`) | Concept Keyword, Concept Term, Coded Notation, **Competency Category**, Education Level Type, Has Child, **Is Child Of**, **Is Top Child Of**, **List ID**, Weight |

The policy's change log adds two details: "No longer require Date Created for Competency Frameworks" (9/24/2020), and
"the removal of ceasn:inLanguage from ceasn:Competency … because all language-dependent strings that are a part of
this class utilize rdf:langString" (3/30/2020).

**The Studio sheet's eight properties are exactly the eight required ones.** Framework: Description, In Language,
Name, Publisher, CTID. Competency: Competency Text, Is Part Of, CTID.

---

## A6 from the Registry's side: which framework values are read, derived, constant or minted

This is what the Registry publishers do. Whether our five catalogs print each value is a crawl question and is not
answered here.

| Property | What publishers do | Kind |
|---|---|---|
| Framework Name | Parent's name + a fixed suffix ("… Course Student Learning Outcomes") | derived from the printed parent name |
| Framework Description | One fixed sentence per publisher, sometimes with the name filled in | constant or derived; never read |
| Framework In Language | `en` on every framework of a publisher | constant |
| Framework Publisher | The college's organization record | constant |
| Framework CTID | One per framework | minted |
| Competency Text | The printed statement, without the lead-in | read |
| Competency Is Part Of | The one framework | derived (the framework's identity) |
| Competency CTID | One per competency, never shared | minted |

---

## What this means for the Studio

- **Description.** No publisher reads a description from the page; each uses one sentence for all its frameworks,
  either a generic lead-in (De Anza: "Upon completion, students will be able to demonstrate the following program
  learning outcomes.") or a template with the parent's name (Chaffey: "Program learning outcomes are identified and
  assessed within the Environmental Science program."; the sheet: "These are the competencies associated with …",
  which Accelerate Montana uses word for word). That supports making Description **derived from a template**, not
  labelled. If a page prints a lead-in, it could be kept as an optional printed value, but no Registry publisher does
  that. The template text is Jared's choice.
- **Language.** A constant. `en` is what 80% of frameworks use (De Anza, Foothill, Salem, Ivy Tech); `en-US` is the
  sheet's sample and 16%. Either is valid; the Studio only needs one constant, and the scorer should treat `en`,
  `en-US` and `en-us` as equal. This is a separate thing from the `en-us` keys on text values.
- **Publisher.** A constant per catalog: the institution. Every college publisher in this sample names itself, as
  creator and publisher. The page the list was read from belongs in Source, not Publisher. None of our five
  institutions has frameworks to compare against, but AVC, CCSF, Marshall, UALR and WVU all have organization CTIDs
  already (section 1), so the constant can be the organization's CTID or name.
- **CTID.** Minted, never labelled. The Registry never shares a competency across frameworks, so the Studio's
  identifier "framework identifier + hash of the competency text" matches how publishers treat identity. Including
  the course code in the framework identifier is worth it: names without codes collide (two De Anza "AUTO 360N"
  frameworks; three cross-listed "No-Start Diagnosis" courses would collide on the name without the code).
- **Is Part Of.** One framework, always; no publisher uses multiple values, so the sheet's "Multiple" can be read as
  "single in practice". Every competency in the Registry also says `isTopChildOf` the framework when it is top
  level; if the Studio extracts top-level competencies only (the CA MAP rule), Is Top Child Of is the same value as
  Is Part Of and costs nothing to emit.
- **Links to parents.** A framework never names its course or credential; the parent names the framework (Course:
  `teaches`; credential: `requires` → `targetCompetency`; Learning Program: `teaches`). For the golden data that means
  the framework record needs **a pointer to the page's course, program or credential records** (by their Studio
  identifiers) so the link can be built at transformation time, and one framework may need **several** such
  pointers: Foothill's Accounting page publishes one framework for a degree and ten certificates. The Studio's
  answer from pass 2 ("a framework can belong to more than one record") matches Foothill; De Anza instead publishes
  one framework per award. Both are valid; the golden data can't tell which one a publisher will choose.
- **Outcomes vs objectives.** If the Studio puts a course's "Student Learning Outcomes" and "Course Objectives" into
  one framework (as De Anza and Foothill do), Competency Category is the property that keeps them apart, and the
  printed heading is its natural value. It isn't in the sheet; worth raising with Jared because without it the two
  lists merge into one.
- **Sub-points.** Publishers that kept them (Foothill, 228 of 17,975) used `isChildOf`; others flattened them (Salem)
  or broke them by accident (Ivy Tech). Top-level only, as the CA MAP rule says, avoids all three problems.

## Surprises

1. **Our institutions have nothing in the Registry for this class**, not even through a third party. Golden values
   can't be checked against the Registry for any of the five catalogs.
2. **The search's type filter counts nodes, not records.** `envelope_ctdl_type=ceasn:CompetencyFramework` says Salem
   has 5,708 frameworks; `@type=ceasn:CompetencyFramework` says 118. Any earlier count made the first way is wrong.
3. **Foothill's 1,880 course frameworks all say "Course Objectves"** (sic) in the name, for example
   "NCAL 419I - Improvisation For Older Adults: Student Learning Outcomes and Course Objectves".
4. **The framework's name and the course's copy of it differ.** Salem's framework is "Drawing — Student Learning
   Outcomes" (em dash); the course ART 104 calls it "Drawing - Student Learning Outcomes" (hyphen) in `frameworkName`.
   Matching on names would miss this.
5. **Two publishers point at an organization that doesn't exist.** All 107 Bergen frameworks name
   `ce-84b7d711-b47e-412b-a89c-2e8165db56b2` as publisher, and 41 Columbia State frameworks name
   `ce-4406c570-36fc-42dd-ba34-7e28fbb4999e`; both return "Resource not found". Rio Salado has 12 course records whose
   `teaches` points at frameworks not in the Registry.
6. **A placeholder published as a competency.** Denver's "ACC 2080: Internship" framework
   `ce-e25a6ad5-c455-436a-ba2e-5d8290060013` has one competency, `ce-faeb7695-c455-473f-a150-44a6f5e29753`: "There
   are no competencies for ACC 2080." That is the kind of positive absence the Studio wants to record, published in
   the wrong place.
7. **Salem's lists are huge because the outline was flattened:** one course, BIO 150, has 301 top-level
   competencies, where the catalog had goals with points under each.
8. **The policy says competencies no longer carry inLanguage (since 2020), but 72% still do** (every De Anza,
   Foothill, Salem and Chaffey competency).
9. **Source is used against its definition.** The policy defines it as "the original competency framework which this
   resource is based on"; publishers fill it with the catalog page URL, which is in fact the useful value.
10. **Learning Programs almost never carry competencies.** 13 of 20,315 do. Colleges hang program outcomes on the
    credential, not the program.
11. **Chaffey linked an Airframe and Powerplant certificate to the American Sign Language outcomes**, because the
    certificate's subject webpage is the ASL program page. Bulk publishing from a wrong URL copies the wrong list.
