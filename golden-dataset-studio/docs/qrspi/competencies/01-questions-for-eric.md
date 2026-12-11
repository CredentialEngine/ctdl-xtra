# Competencies: questions only Eric can answer

We're adding two CTDL classes to the Golden Dataset Studio: **Competency Framework** (`ceasn:CompetencyFramework`)
and **Competency** (`ceasn:Competency`). A competency is one statement of what a learner will be able to do. A
framework is the list those statements belong to. Jared's issue #571 asks for both, on AVC, CCSF, Marshall, UALR and
WVU.

Each question below has a **Default**. Research works from the defaults until you answer, so you only need to
answer the ones where the default is wrong. The questions research answers by itself are in
[`01-questions.md`](01-questions.md). Written 2026-12-09.

## Three facts the questions rest on

1. **What a framework looks like on our catalogs.** Here is AVC's program page "Administration of Justice AA" (real
   text from the crawl):

   > **Program Outcomes**
   > Administration of Justice AA
   > 1. Properly interpret industry standards related to an individual's rights against illegal searches and
   >    seizures, self-incrimination, legal representation, and due process of the law.
   > 2. Analyze and evaluate crime scenes, identify unique criminal components, then properly collect, preserve,
   >    and document evidence.
   > 3. Identify and apply …

   That block would be one Competency Framework, and each numbered line one Competency.

2. **Where the lists are.** A first scan of every page (research will redo it properly):

   | Catalog | Program pages with an outcome list | Course pages with one |
   |---|---|---|
   | AVC | 197 of 197 | 15 of 1,062 |
   | CCSF | 330 of 330 | 5 of 118 |
   | Marshall | 10 of 575 | 3 of 223 |
   | UALR | 0 of 318 | 12 of 3,130 |
   | WVU | about 420 of 605 | 15 of 27 |

   So in these catalogs a framework is almost always **a program's outcomes on its program page**, about 950 of
   them. Course pages almost never print outcomes in what we crawled. Marshall and UALR print almost none.

3. **What Jared's sheet asks for.** The sheet "xTRA Benchmarking Classes + Properties" has one tab per class, all
   Phase 1:
   - **Competency Framework:** Name, Description, In Language, Publisher, CTID. His sample Name is "English
     Associate In Arts Degree For Transfer" and his sample Description is "These are the competencies associated
     with English Associate In Arts Degree For Transfer".
   - **Competency:** Competency Text, Is Part Of (which framework, can be several), CTID.

   Only **Competency Text** is clearly printed on the page. The framework's Name is the program's name, and the rest
   look generated or constant.

---

## 1. One menu entry or two?

Today the class menu at the top of the Studio lists Course, LearningProgram and Credential. Each entry has its own
Rules tab, rules, golden records and scores. For Credential we asked whether its 48 subtypes needed 48 entries, and
the data said one entry was enough.

Here the question is different: two classes that never appear apart. A framework is just the block, and the
competencies are the lines in it. Three shapes:

- **(a) Two entries, Competency Framework and Competency.** Matches the sheet and the issues one to one. Each has its
  own rules and scores. Cost: the SME reviews the same block twice, once as a framework and once as its lines, and a
  competency rule depends on where the framework rule put the block.
- **(b) One entry, Competency Framework, with the competencies inside each framework record.** The framework is the
  record; Competency Text is a list inside it, one row per statement, like other multi-valued properties the Studio
  already splits. Golden data is still written as separate Competency records (with Is Part Of) when exported, so
  xtra-cli and the Registry see two classes. Cost: the Studio's scores per competency are list scores, not record
  scores.
- **(c) One entry, Competency, grouped by framework.** Each statement is a record; the framework shows as a group
  header with its generated values. Cost: about 4,000 records to page through, and framework values have no place
  to be corrected.

- **Default:** research mocks up all three as real Studio screenshots (menu, Rules tab, Records tab, with a real AVC
  page highlighted), and recommends one. My working guess is **(b)**: it puts the SME's work where the page puts
  it, a block with its lines.

## 2. Which lists count as competencies?

Jared's note on #571: *"focus on competencies listed on the same page as the related resource (Course, Learning
Program, or Credential)."* Cases from our catalogs, and the default for each:

| Case | Example | Default |
|---|---|---|
| A program's outcomes on its program page | AVC "Program Outcomes" above; WVU "Major Learning Outcomes … graduates will be able to:" | **Counts** |
| A course's outcomes on its course page | UARK "Course Outcomes. At the end of this course, learners will be able to:" | **Counts** |
| "Course Objectives" next to "Student Learning Outcomes" on one course | Jeanne, issue #192: both are competencies | **Counts**, both lists |
| One sentence inside a course description | UALR: "As a result of this class, students will be able to explain/articulate key applied communication theoretic models…" | **Counts** as a framework of one, if it is the course's own page |
| A department's outcomes on a department page that lists several programs | WVU and Marshall department pages | **Doesn't count** (not the parent's own page); research counts them |
| The college's Institutional Learning Outcomes or General Education outcomes page | AVC's "Institutional Learning Outcomes" page | **Doesn't count**; research counts them |
| Missions, "the program's objectives are to provide…", admission technical standards, ABET program educational objectives | WVU engineering pages | **Doesn't count** (xtra-cli already rejects these) |

- **Default:** the table above. Tell me any row you'd flip.

## 3. Which record does a framework belong to on a page that is both a program and a credential?

WVU's "Accountancy, M.Acc." page is a Learning Program record and a Credential record (each class extracts on its
own). Its outcome list belongs to one framework. xtra-cli publishes such a list against the **credential**. Jared's
sample framework name, "English Associate In Arts Degree For Transfer", is a credential's name too.

The sheet has no property that links a framework to its course, program or credential. In CTDL that link lives on
the other side (a course *teaches* competencies; a credential *requires* them), and none of the Course, Learning
Program or Credential tabs has it.

- **Default:** in Phase 1 the framework is **not linked** to any record. Its Name is the page's own name as printed
  (the heading the program or credential is named by). Which record it "belongs to" goes to Jared as a Phase 2
  question.

## 4. Can a framework's Name rule read the same heading as the program's Name rule?

On 2026-12-08 you set a rule: each class extracts on its own, with its own page rule and record locator, and no rule
is named after another class. A framework's Name is the program's name. Two ways to get it:

- **(a) Read it again.** The framework class has its own Name rule that reads the page heading (or the list's own
  header, "Administration of Justice AA"), even though the Learning Program's Name rule reads the same text.
  Duplicated rules, no dependency between classes.
- **(b) Take it from the other class.** The framework's Name is the Learning Program or Credential record's Name.
  No duplication, but the first cross-class dependency in the Studio, and it breaks when the other class's rule is
  wrong or absent (UALR has no program outcomes to attach anyway).

- **Default:** (a). It keeps your rule, and the duplication is one small rule per catalog.

## 5. Values that aren't on the page

Of the eight sheet properties, only Competency Text is clearly printed. For the rest:

| Property | Where the value would come from | Default |
|---|---|---|
| Framework Name | The page heading or the list's header | A rule, as in question 4 |
| Framework Description | Jared's sample is built from the name: "These are the competencies associated with X" | **Generated** from that template, shown read-only; where a page prints an intro sentence, research reports how often |
| Framework In Language | Every page is English | **Constant** `en-US`, as in Jared's sample (Credential stores "English"; see the Jared asks) |
| Framework Publisher | The institution | **Constant** per catalog |
| Framework CTID, Competency CTID | Made when publishing to the Registry | **Not extracted, not scored**; the Studio shows the identifier from #571 in its place |
| Competency Is Part Of | The framework the statement sits in | **Generated** from the framework's identifier |

The Studio today has rules (read from the page) and one constant column (Learning Type). Generated values are new:
the SME can see them, can't edit them, and they aren't scored.

- **Default:** the table above.

## 6. The identifiers in #571, when two things share a name or a text

Jared's scheme: a framework is `competencyframework-<normalized name>`, a competency is
`competency-<hash of its normalized text>`.

- **The same statement in two frameworks.** General-education outcomes are often printed on many program pages, and
  #262 found four statements ("Critical Thinking", "Communication Skills", …) repeated across many frameworks. Under
  the hash scheme they get one identifier, so they are **one** Competency whose Is Part Of lists every framework.
  The sheet allows several Is Part Of values, so this looks intended. The SME then approves that statement once for
  all its frameworks.
- **Two frameworks with the same name.** Two programs called "Special Topics", or an A.A. and a certificate with the
  same field name if the award isn't in the name. They'd get the same identifier and merge.
- **An SME fixes a typo** in a statement. Its hash, and so its identifier, changes.

- **Default:** follow #571 as written: one Competency per distinct normalized text per catalog, with Is Part Of
  multiple. Research counts how often each collision happens. If frameworks collide, add the program's identifier
  to the name. An SME's text fix keeps the original identifier (the identifier is fixed when the record is first
  approved).

## 7. What one competency is

| Case | Example | Default |
|---|---|---|
| A numbered or bulleted line | AVC's "1. Properly interpret industry standards…" | One competency. The number ("1.") is dropped. |
| Sub-points under a statement | #262: a statement followed by "Critical Thinking", "Communication Skills" | **Top level only**, as the CA MAP team asked; the sub-points are **kept in the parent's text** (we keep whole text blocks) and are not competencies of their own |
| The lead-in "Upon completion, students will be able to:" | WVU, UARK | **Not** part of each statement |
| Several outcomes in one sentence | "Students will be able to analyze A, evaluate B and design C." | One competency; no splitting on "and" |
| Several sentences in a paragraph | CCSF "Learning Outcomes: Analyze… Define and differentiate… Evaluate…" | One competency per sentence |

- **Default:** the table above.

## 8. How exhaustive, and who reviews what

For Credential you asked for completely exhaustive labelling: every page checked, Claude labels every record, the
SME approves. Here that is about 950 frameworks and, at roughly four statements each (AVC's lists: median 3, up to 28), about 4,000 competencies.

- **Default:** the same plan. A script sweep finds every page with a list, page rules claim them, a random sample of
  the rest is hand-checked, and Claude labels every framework and statement. The SME **approves a whole framework at
  once** (its name and all its statements) and opens single statements only to fix one. Research measures how long
  that takes on one catalog before we commit to all five.

## 9. Which catalogs

#571 lists AVC, CCSF, Marshall, UALR and WVU. Credential also used UARK, the University of Arkansas workforce
training portal, which prints "Course Outcomes" lists on about 14 of its 118 training pages.

- **Default:** the five in #571. UARK is counted in research and left out of the Studio until Jared adds it.

## 10. Settled by default unless you say otherwise

These carry over from Credential unchanged:
- Research runs on a **local read-only copy**; nothing is written to the live Studio or published during research.
- Review happens on a **Paradev page** with real screenshots and charts, plus these docs in
  `golden-dataset-studio/docs/qrspi/competencies/`.
- Mockups are **real Studio screenshots** changed in place, not drawings.
- An **inbox** of suspect pages (outcome words that no rule claimed) and a **positive absence claim** per catalog:
  "UALR program pages print no outcomes" is shown as a fact, not left as silence.

---

## For Jared (once research has real pages to show him; no action for you)

- **J1. Description.** Is the framework's Description always generated ("These are the competencies associated
  with X"), or should a printed intro sentence be used when there is one?
- **J2. Language.** The Competency Framework sample is `en-US`; the Credential tab's sample is "English | Spanish".
  Which form should the Studio store?
- **J3. CTID and Publisher.** Neither has a CLI extraction label on the Framework tab, but Competency's CTID does. Are
  CTIDs ever extracted, or always minted at publish time?
- **J4. Which record a framework belongs to** on a page that is both a program and a credential (question 3), and
  whether Phase 2 should link them (a course *teaches*, a credential *requires*).
- **J5. Shared statements** (question 6): is one Competency in several frameworks what he meant by "Is Part Of:
  Multiple"?
- **J6. Marshall and UALR** may print almost no outcomes. Is that expected, or are their outcomes somewhere we
  didn't crawl?
