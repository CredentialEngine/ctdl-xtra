# Competency frameworks in five catalogs: what the saved pages hold

Research for adding `ceasn:CompetencyFramework` and `ceasn:Competency` to the Studio. It answers: where do the five
catalogs (AVC, CCSF, Marshall, UALR, WVU) print lists of learning outcomes, how many are there, what shapes do they
take, and what would trip up a page rule. Everything below comes from the saved crawls; every number is reproducible
with the scripts listed at the end.

## The rules the sweep applied

- **A framework** is a lead-in (a heading such as "Program Outcomes", or a sentence ending in a colon such as
  "Students will be able to:") plus the list under it, on the page of the course, program or credential it belongs
  to. The lead-in is not part of any competency.
- **A competency** is one top-level bullet, or one line when there are no bullets (one sentence each when a run-on
  paragraph is the only form). Sub-bullets stay inside their parent's text. Leading numbering ("1.", "a)", "•") is
  dropped.
- **Not competencies** (counted, then excluded): missions; "the objectives of the program are to: ..."; admission and
  technical standards; ABET program educational objectives (what graduates do years later); "competency" used as an
  ordinary word; institutional and general-education outcomes pages; lists on department, college or index pages.
  Outcomes written only as prose inside a description are counted as `prose-no-list` and excluded.
- **Names and IDs.** The framework name is the parent record's heading (page title, or a sub-heading naming a
  degree or track when one page holds several). Framework ID = `competencyframework-` + normalized course code if one
  is printed, else normalized parent name. Competency ID = `competency-` + first 12 hex characters of
  SHA-256(framework ID + newline + normalized text). Normalized means: lower-cased, all whitespace and all dash
  characters (hyphen, en/em dashes, minus) removed. Nothing else is removed, so commas, periods, apostrophes,
  parentheses, `&` and `:` stay in IDs (for example `competencyframework-pathologists'assistant,m.h.s.`).
- Only the page's own content is read (the same content root the Credential sweep uses); site menus, tab strips and
  footers are dropped. This matters at AVC, where the menu on every page says "Institutional Learning Outcomes".

## Headline numbers

| catalog | pages | frameworks (included) | competencies | pages holding them | median statements per framework |
|---|---|---|---|---|---|
| AVC | 1,390 | 243 | 791 | 197 | 3 |
| CCSF | 516 | 331 | 1,379 | 330 | 4 |
| Marshall | 907 | 20 | 114 | 19 | 5.5 |
| UALR | 3,599 | 3 | 20 | 3 | 7 |
| WVU | 779 | 472 | 2,744 | 416 | 5 |
| **all** | **7,191** | **1,069** | **5,048** | **965** | |

Every included framework has a **program** page as its parent. No course page in any of the five catalogs prints a
list of course outcomes (details per catalog below).

Pages by tier. "Claimed" means the sweep found a list framework on the page (included or excluded); "maybe" means
outcome words or prose outcomes but no list; "no-signal" means neither.

| catalog | tier | course | department | index | other | people | program | all |
|---|---|---|---|---|---|---|---|---|
| avc | claimed | 0 | 1 | 2 | 2 | 0 | 197 | 202 |
| avc | maybe | 44 | 4 | 0 | 6 | 0 | 0 | 54 |
| avc | no-signal | 1018 | 74 | 12 | 24 | 6 | 0 | 1134 |
| ccsf | claimed | 0 | 0 | 1 | 9 | 0 | 330 | 340 |
| ccsf | maybe | 21 | 0 | 4 | 4 | 0 | 0 | 29 |
| ccsf | no-signal | 97 | 0 | 13 | 35 | 2 | 0 | 147 |
| marshall | claimed | 0 | 3 | 0 | 1 | 0 | 22 | 26 |
| marshall | maybe | 26 | 18 | 1 | 9 | 0 | 27 | 81 |
| marshall | no-signal | 197 | 44 | 14 | 15 | 4 | 526 | 800 |
| ualr | claimed | 0 | 3 | 0 | 3 | 0 | 6 | 12 |
| ualr | maybe | 78 | 5 | 1 | 2 | 0 | 28 | 114 |
| ualr | no-signal | 3052 | 20 | 48 | 67 | 2 | 284 | 3473 |
| wvu | claimed | 11 | 8 | 2 | 12 | 0 | 421 | 454 |
| wvu | maybe | 13 | 11 | 6 | 5 | 0 | 2 | 37 |
| wvu | no-signal | 3 | 60 | 12 | 29 | 2 | 182 | 288 |

(The 11 WVU "course" pages that are claimed are college pages that also list courses; their lists belong to the
college page and are excluded.)

Excluded frameworks by reason:

| catalog | ABET PEOs | institutional / gen-ed | mission | not outcome statements | "objectives are to" | college page | department page | index page | other page | prose only | single line | admission / technical standards |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| avc | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 2 | 3 | 14 | 0 | 0 |
| ccsf | 0 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 9 | 0 | 1 |
| marshall | 3 | 0 | 2 | 1 | 1 | 0 | 3 | 0 | 1 | 9 | 0 | 0 |
| ualr | 1 | 0 | 1 | 0 | 3 | 0 | 7 | 0 | 2 | 7 | 0 | 1 |
| wvu | 36 | 1 | 0 | 5 | 6 | 27 | 5 | 2 | 14 | 22 | 1 | 3 |

Statements per included framework:

| catalog | frameworks | min | median | max | 1 | 2-3 | 4-6 | 7-10 | 11-20 | 21+ |
|---|---|---|---|---|---|---|---|---|---|---|
| avc | 243 | 1 | 3 | 7 | 35 | 114 | 84 | 10 | 0 | 0 |
| ccsf | 331 | 2 | 4 | 18 | 0 | 82 | 241 | 7 | 1 | 0 |
| marshall | 20 | 3 | 5.5 | 15 | 0 | 3 | 11 | 5 | 1 | 0 |
| ualr | 3 | 6 | 7 | 7 | 0 | 0 | 1 | 2 | 0 | 0 |
| wvu | 472 | 1 | 5 | 42 | 1 | 82 | 246 | 116 | 21 | 6 |

## Catalog by catalog

### AVC (eLumen)

- **Where:** every one of the 197 program pages, in the "Program Outcomes" accordion. The list is a table: one
  sub-heading row naming a program (usually the page's own), then one row per outcome, often numbered.
  242 of 243 frameworks sit under "Program Outcomes"; one under "Program Learning Outcomes".
- **Snippet** (<https://avc.elumenapp.com/catalog/2026-27/program/administration-of-justice-aa-fall-2026>, under
  "Program Outcomes"): "Properly interpret industry standards related to an individual's rights against illegal
  searches and seizures, self-incrimination, legal representation, and due process of the law."
- **Hidden text:** all 243 are inside accordions; the text is present in the saved HTML.
- **A commented-out block:** all 197 program pages also carry an HTML comment (not rendered) holding a "Program Goals
  and Objectives" accordion, for example "Program goals and objectives are to prepare students for career
  opportunities and promotion within the Criminal Justice System." It is the "objectives are to" kind and is not
  read by the sweep.
- **Course pages: no outcomes anywhere.** All 1,062 course pages have an empty `#accordion-overview` element, no
  links at all inside `#mainContent` (so no link to a course outline or course of record), and the words "student
  learning outcome", "SLO", "course outline", "course of record" or "COR" appear in only 2 of them, both as the verb
  "outlines" in a description (for example ALM 110, "The course outlines the theoretical foundations of
  leadership"). About 14 course descriptions state outcomes as prose, e.g. BIOL C1001: "By the end of the course,
  students will be able to apply an understanding of biological concepts to current issues and their impacts on
  society." (<https://avc.elumenapp.com/catalog/2026-27/course/biolc1001>).
- **Course outcomes do appear on 9 program pages**, under course-code sub-headings inside "Program Outcomes" (26
  frameworks). Example, <https://avc.elumenapp.com/catalog/2026-27/program/avc-tutor-certificate-noncredit-fall-2026>:
  "LAC 931" then "In a tutoring scenario, tutors will select communication strategies to determine tutee needs...".
  These are one statement each, which is most of the 35 single-statement AVC frameworks.

### CCSF (CurriQunet)

- **Where:** 330 program pages, a "Learning Outcomes:" bold line followed by a bullet list, inside an accordion.
- **Snippet** (<https://ccsf.curricunet.com/catalog/iq/programs/arts-media-entertainment/1780/1782>): "Analyze a
  variety of techniques and formal visual elements of individual works of art in different media and diverse
  cultures."
- **Excluded:** 23 general-education / institutional lists, e.g. <https://ccsf.curricunet.com/catalog/iq/1763>,
  "Institutional Learning Outcomes ... Students who successfully complete their educational programs at CCSF will
  achieve all or an appropriate set of the following...". One RN advanced-placement page lists "Skills competency
  evaluation / Written challenge exam(s) / Dosage calculation exam" after an admissions sentence; excluded.
- **Course pages:** no lists. A few descriptions carry prose outcomes, e.g. DANC
  (<https://ccsf.curricunet.com/catalog/iq/courses/3/57>): "Using hip-hop dance as a vehicle, students will be able
  to explore their own movement expression...". "Certificate of Competency" appears often as a credential name and is
  not an outcome.

### Marshall (Courseleaf)

- **Where:** only 22 of 575 program pages hold a list (20 included). Only 13 of the 575 program pages contain the
  words "learning outcomes", "student outcomes" or "program goals" anywhere in their raw HTML. The 526 no-signal
  program pages have no outcome text at all.
- **Forms:** 18 bullet lists, mostly after a sentence lead-in inside the page's tab panel. Snippet
  (<https://catalog.marshall.edu/graduate/programs-az/education-professional-development/counseling-ma>, "By the end of
  the program, students will:"): "Develop a strong professional identity as counselors through ethical
  decision-making, reflective practice, personal and professional wellness, and a commitment to advocacy at
  individual, institutional, and systemic levels."
- **Engineering:** four B.S. pages print the same seven ABET student outcomes ("An ability to recognize ethical and
  professional responsibilities in engineering situations...") and, separately, ABET program educational objectives
  (excluded).
- **Course pages (courses-A-Z):** 223 pages, none with an outcome list. "Competency" appears in descriptions only
  ("Requires completion of clinical hours and assigned competencies."). So the multi-course Marshall pages hold no
  multi-framework lists.

### UALR (Acalog)

- **Where:** only 3 included frameworks, all on program pages:
  - Applied Communication Studies, M.A. (<https://catalog.ualr.edu/preview_program.php?catoid=42&poid=10662>):
    "Specifically, by the end of our program, we expect students to be able to:" then "Build healthy relationships
    through ethical communication".
  - Civil and Construction Engineering, B.S. (<https://catalog.ualr.edu/preview_program.php?catoid=43&poid=10960>):
    "Student Outcomes" (seven ABET statements); its "Objectives:" list on the same page is excluded.
  - Cyber-Informed Engineering Certificate of Proficiency
    (<https://catalog.ualr.edu/preview_program.php?catoid=43&poid=11091>): "Core Competencies" written as headed
    paragraphs, "Analyze potential cyber-initiated events that could impact system operations and develop strategies
    to mitigate these risks."
- **Department pages hold the real lists.** Seven lists sit on department pages, none repeated on a program page, e.g.
  <https://catalog.ualr.edu/preview_entity.php?catoid=43&ent_oid=2438>: "Finance Educational Objectives / Students
  completing the finance degree should be able to: / Demonstrate a thorough understanding of the time value of money
  (TVM) concepts by solving representative problems." Same pattern for Economics, Management, Marketing, Business
  Information Systems (ent_oid 2438, 2439) and History (2398).
- **Course pages:** 3,130, no lists. Outcomes appear as prose inside descriptions, mostly law courses, e.g. LAWW
  61682 (<https://catalog.ualr.edu/preview_course_nopop.php?catoid=44&coid=139385>): "Additional assessed learning
  outcomes include: 1) comprehending cases and statutes to extract governing legal rules, ...".
- **Layout table:** UALR pages put all content inside a single layout `<table>`. The sweep treats a table as a data
  table only when it holds no paragraphs, lists, nested tables or top-level headings; without that, the civil
  engineering and communication lists above were invisible.

### WVU (Courseleaf)

- **Where:** program pages, in a tab panel: 309 program pages have `#learningoutcomestextcontainer` and 110 have
  `#learninggoalstextcontainer`; every one of those 419 is claimed. 182 program pages have neither container and no
  outcome text (the no-signal row). Headings: "Major Learning Outcomes" (367), "Certificate Learning Outcomes" (47),
  then "Objectives", "Student Outcomes", "Program Goals", "Major Learning Goals".
- **Snippet** (<https://catalog.wvu.edu/graduate/collegeofappliedhumansciences/pete>, "Major Learning Outcomes",
  "Following the completion of this program, graduates will be able to:"): "Understand advanced disciplinary
  knowledge and the primary modes of inquiry that form the basis for evidence-informed practice in their field.
  (Professional Knowledge)"
- **Hidden text:** 450 of 472 included frameworks sit under an `aria-hidden="true"` tab panel in the saved HTML. The
  text is there; a rule must not skip hidden elements.
- **Forms:** 419 bullet lists, 26 numbered lines, 20 plain lines (e.g. "Objective 1: Students will understand and
  interpret scholarship..." at
  <https://catalog.wvu.edu/graduate/collegeofappliedhumansciences/schoolofeducationandcounseling/educational_theory_and_practice>),
  3 headed paragraphs, 1 sentences, 3 mixed.
- **College and school pages also hold lists** (27 excluded as college pages, 5 as department pages); see the
  surprise below.

## List forms per catalog

| catalog | form | frameworks | example page | first competency |
|---|---|---|---|---|
| avc | table (numbered) | 209 | <https://avc.elumenapp.com/catalog/2026-27/program/administration-of-justice-aa-fall-2026> | Properly interpret industry standards related to an individual's rights... |
| avc | table | 34 | <https://avc.elumenapp.com/catalog/2026-27/program/advanced-esl-certificate-noncredit-fall-2026> | Recognize aurally and orally produce the segemental, suprasegmental, and lexical components... |
| ccsf | li | 331 | <https://ccsf.curricunet.com/catalog/iq/programs/arts-media-entertainment/1780/1782> | Analyze a variety of techniques and formal visual elements... |
| marshall | li | 18 | <https://catalog.marshall.edu/graduate/programs-az/education-professional-development/counseling-ma> | Develop a strong professional identity as counselors... |
| marshall | lines | 1 | <https://catalog.marshall.edu/graduate/programs-az/liberal-arts/doctor-psychology-psyd> | The primary goal of the program is to provide high quality graduate education... |
| marshall | numbered lines | 1 | <https://catalog.marshall.edu/graduate/programs-az/liberal-arts/public-administration-mpa> | manage in public organizations |
| ualr | li | 2 | <https://catalog.ualr.edu/preview_program.php?catoid=42&poid=10662> | Build healthy relationships through ethical communication |
| ualr | headed paragraphs | 1 | <https://catalog.ualr.edu/preview_program.php?catoid=43&poid=11091> | Analyze potential cyber-initiated events... |
| wvu | li | 419 | <https://catalog.wvu.edu/graduate/collegeofappliedhumansciences/pete> | Understand advanced disciplinary knowledge... |
| wvu | numbered lines | 26 | <https://catalog.wvu.edu/graduate/collegeofcreativeartsandmedia/art/gamedesign> | Graduates of this program will be able to analyze the structure of a game... |
| wvu | lines | 20 | <https://catalog.wvu.edu/graduate/collegeofappliedhumansciences/schoolofeducationandcounseling/educational_theory_and_practice> | Objective 1: Students will understand and interpret scholarship... |
| wvu | headed paragraphs | 3 | <https://catalog.wvu.edu/graduate/collegeofbusinessandeconomics/industrialrelations> | Graduates acquire knowledge and skills in basic HR functional areas... |
| wvu | sentences (1) or mixed (3) | 4 | <https://catalog.wvu.edu/graduate/schoolofdentistry/docdentalsurg> | 1a. Scientific Inquiry: Utilize scientific inquiry and current research... |

Containers: AVC 243 of 243 in accordions; CCSF 331 of 331 in accordions; Marshall 17 of 20 in tab panels (2
aria-hidden); UALR 0; WVU 472 of 472 in tab panels (450 aria-hidden). In every case the text is in the saved HTML.

## Shape

| catalog | with sub-points | with category sub-headings | pages with >1 framework | most on one page |
|---|---|---|---|---|
| avc | 0 | 0 | 21 | 8 |
| ccsf | 0 | 0 | 1 | 2 |
| marshall | 0 | 0 | 1 | 2 |
| ualr | 0 | 1 | 0 | 1 |
| wvu | 20 | 18 | 38 | 6 |

## IDs: collisions and repeated text

- **Same framework ID on different pages:** AVC 19 IDs (43 frameworks), CCSF 1, WVU 14 (33 frameworks).
  - AVC combined pages reprint the outcomes of other programs. Example: the Arts and Humanities Option III AA page
    (<https://avc.elumenapp.com/catalog/2026-27/program/arts-and-humanities-option-iii-aa-fall-2026>) holds five
    tables headed "Arts and Humanities Option III AA", "Art History AA-T", "Deaf Studies: American Sign Language AA",
    "Music AA-T", "Theatre Arts AA-T", each also on its own program page. Same for
    blueprints-structures-cert (reprints Advanced Aircraft Structures Cert and Aircraft Fabrication & Assembly
    Technician Cert) and the air-conditioning/refrigeration pages.
  - WVU has the same program at two URLs (`computer_engineering` and `computerengineering`, `psychology_ba` and
    `psychology`, `sm` and `sportmanagement`), and school pages that repeat a program's list
    (`undergraduate/schoolofnursing/bsn` and `westvirginiauniversityinstituteoftechnology/schoolofnursing`).
  - CCSF: two program pages are titled "View - CurriQunet META" in the saved HTML, so the name-based ID is
    `competencyframework-viewcurriqunetmeta` for both
    (<https://ccsf.curricunet.com/catalog/iq/programs/science-technology-engineering-mathematics/2036/2606>,
    <https://ccsf.curricunet.com/catalog/iq/programs/tools-trades/2080/2799>).
- **Same framework ID twice on one page:** AVC 5, CCSF 1, Marshall 1, WVU 33. These are pages with several lists for
  one parent, e.g. WVU Pharm.D. (<https://catalog.wvu.edu/graduate/schoolofpharmacy/pharmd>) has six "Objectives"
  lists, one per area of emphasis, all named "Doctor of Pharmacy (Pharm. D.)"; the M.S.C.E. and Civil Engineering
  Ph.D. pages each have "Program Objectives", "Program Outcomes" and "Student Learning Outcomes". The draft keeps them
  apart with `framework_seq_on_page`; the ID rule as written does not.
- **Identical text inside one framework:** once. WVU Chemistry M.S.
  (<https://catalog.wvu.edu/graduate/eberlycollegeofartsandsciences/chemistry/ms>) lists "Generate quality data using
  a variety of experimental and/or computational techniques." twice in the same framework, so both get the same
  competency ID.
- **Identical text across frameworks** (expected; IDs differ because the framework ID is in the hash): AVC 174
  texts, CCSF 123, Marshall 13, WVU 328. Most repeated: WVU "Explain the connections among major, society, and the
  environment" on 17 Potomac State pages; AVC "Analyze systems and components for proper installation, operation and
  efficiency." on 6 air-conditioning/refrigeration pages; Marshall's ABET outcomes on 4 engineering pages.

## Program pages and credential pages

Every included framework's parent page is also a Credential candidate page and names its credential itself (243/243
AVC, 331/331 CCSF, 20/20 Marshall, 3/3 UALR, 472/472 WVU). The expectation that program pages usually link to a
separate credential page does not hold in these crawls: the program page is the credential's page. Some pages link to
other pages that name a credential (Marshall 6, WVU 76), but those are emphasis or related-program pages, e.g.
Counseling M.A. links to its Clinical Mental Health Counseling emphasis
(<https://catalog.marshall.edu/graduate/programs-az/education-professional-development/counseling-ma/clinical-mental-health-counseling>).

## Miss rate

250 pages were drawn (seeded, 50 per catalog: 25 "maybe" and 25 "no-signal" where available) and each was read by
hand from the page's own content.

| catalog | sampled | of which maybe | none | prose only | excluded | missed |
|---|---|---|---|---|---|---|
| avc | 50 | 25 | 43 | 7 | 0 | 0 |
| ccsf | 50 | 25 | 49 | 1 | 0 | 0 |
| marshall | 50 | 25 | 48 | 2 | 0 | 0 |
| ualr | 50 | 25 | 43 | 7 | 0 | 0 |
| wvu | 50 | 25 | 47 | 3 | 0 | 0 |

No list was missed in the final sample. Reading earlier draws did find misses, which were fixed before this draw:
a lead-in at the end of a long paragraph (Marshall Social Work M.S.W., "Students will be able to critically identify
and assess social problems, specifically attending to:", and Geospatial Information Science minor, "Students who
complete the minor or certificate should be able to:") and the UALR layout table. Because claimed pages leave the
sample pool, a page fixed this way does not appear in the final sample. The 20 "prose only" pages hold outcomes in
running text, e.g. WVU Engineering in Society minor: "Students completing the minor will be able to demonstrate
knowledge in areas in which engineering accomplishments and processes impact society, ...". Borderline reads are in
the `note` column of `miss-sample.csv` (e.g. Marshall Graphic Design: "career-ready with many skills and experiences,
including:" followed by two bullets of skill keywords, read as not outcomes).

## Edge cases worth a decision

1. **Sub-points.** WVU Pathologists' Assistant (<https://catalog.wvu.edu/graduate/schoolofmedicine/pathologistsassistant>):
   "Demonstrate proficiency in surgical pathology" with sub-bullets "Distinguish between normal and abnormal tissue
   both grossly and microscopically", "Choose the appropriate tissue to submit...". Kept inside the parent, the text
   reads "Demonstrate proficiency in surgical pathology Distinguish between ..." with no separator. 20 WVU frameworks
   have sub-points; none elsewhere.
2. **Concentration sub-lists.** WVU English B.A.
   (<https://catalog.wvu.edu/undergraduate/eberlycollegeofartsandsciences/englishlanguageandliterature>): seven
   numbered outcomes, then "Creative Writing concentration:" and "Professional Writing and Editing concentration:"
   with four bullets each. The draft makes three frameworks named after the B.A. and the two concentrations.
3. **Objectives and outcomes on one page.** WVU M.S.C.E. and Civil Engineering Ph.D. ("Program Objectives",
   "Program Outcomes", "Student Learning Outcomes"); UALR Civil and Construction Engineering ("Objectives:" excluded,
   "Student Outcomes" included); Marshall Professional Pilot ("The program objectives for the B. S. in Professional
   Pilot, are to:", excluded).
4. **Goals with nested objectives as paragraphs.** Marshall Psy.D.
   (<https://catalog.marshall.edu/graduate/programs-az/liberal-arts/doctor-psychology-psyd>): "1. The primary goal of
   the program is ..." then "Objective 1.1: Relationship/Communication/Interpersonal competence: ...". The draft
   flattens goal and objectives into one 15-line framework.
5. **One list shared by several degrees on a page.** WVU Acting B.F.A.
   (<https://catalog.wvu.edu/undergraduate/collegeofcreativeartsandmedia/theatreanddance/acting>): "Students must
   acquire:" (8), "Upon completion of any B.F.A. professional undergraduate degree program:" (3), then "Bachelor of
   Fine Arts in Acting / Essential Competencies, Experiences, and Opportunities:" (11). The same first two lists
   appear on the Musical Theatre and Theatre Design pages.
6. **Course outcomes on a program page.** AVC noncredit and short certificates (9 pages) put each course's outcomes
   under its code inside "Program Outcomes", e.g. LAC 931/932/933 on the tutor certificate. Level sub-headings
   ("Level 1", "Level 2", "Level 3") do the same on four public-safety pages, giving IDs like
   `competencyframework-level1` shared across pages.
7. **Prose only.** UALR law courses ("core lawyering competencies of (1) identifying and assessing issues ...; and (2)
   engaging in effective problem solving", <https://catalog.ualr.edu/preview_course_nopop.php?catoid=44&coid=139462>),
   WVU English M.A. ("The M.A. program has five primary goals: (1) to extend the student's knowledge ...",
   <https://catalog.wvu.edu/graduate/eberlycollegeofartsandsciences/english>).
8. **Outcomes labelled as program educational objectives.** WVU Safety Management
   (<https://catalog.wvu.edu/graduate/collegeofengineeringandmineralresources/departmentofindustrialandmanagementsystemsengineering/safetymanagement>):
   heading "Program Educational Objectives", then "A graduate of the Safety Management program will be able to:
   Communicate effectively at all levels, ...". Excluded by the heading although the statements read as outcomes.
   The other 39 PEO exclusions read as career objectives ("Be employed in a position, or enrolled in an advanced
   education...").
9. **Labels kept in the text.** WVU lines such as "Objective 1: Students will understand ..." and "1a. Scientific
   Inquiry: Utilize ..." keep the label (only leading numbering is dropped).

## Surprises

- **No course-level outcome lists anywhere.** 4,560 course pages across the five catalogs (AVC 1,062, CCSF 118, Marshall 223, UALR 3,130, WVU 27), zero lists. AVC course
  pages have an empty overview section and no links out; course outcomes exist only as prose in some descriptions,
  or as course-code sub-headings on 9 AVC program pages.
- **Department and college pages hold real lists that exist nowhere else.** Of 47 lists excluded because their page
  is a department, college or index page, only 9 have their first statement on an included page. Examples with no
  copy elsewhere: UALR Finance/Economics/Management/Marketing/BIS objectives; WVU "MHA Competencies" (27) and "MPH
  Foundational Competencies" (22) on <https://catalog.wvu.edu/graduate/publichealth>; WVU dental hygiene "Program
  Competencies:" (28) on <https://catalog.wvu.edu/undergraduate/schoolofdentistry>; three B.S. lists on
  <https://catalog.wvu.edu/undergraduate/schoolofmedicine>. (The check is exact text of the first statement, so a
  reworded copy would count as "nowhere else".) Under the current rule these frameworks are lost.
- **Marshall has almost nothing.** 20 frameworks across 575 program pages; 526 program pages have no outcome text.
- **UALR has almost nothing on program pages** (3), and its lists were invisible until the layout table was handled.
- **WVU text is aria-hidden.** 450 of 472 WVU frameworks are inside hidden tab panels in the saved HTML.
- **AVC reprints frameworks.** Combined program pages repeat other programs' outcome tables word for word, so
  framework IDs collide across pages unless the reprint is treated as a reference.
- **Name-based framework IDs are fragile:** two CCSF pages are titled "View - CurriQunet META"; WVU lists the same
  program at two URLs; sub-headings like "Level 1" become IDs; and IDs keep punctuation
  (`competencyframework-civilengineering,b.s.c.e.`).
- **No separate credential pages.** The program page is where the credential is named in every case.

## Files

All under `golden-dataset-studio/docs/qrspi/competencies/research/`:

| file | what it holds |
|---|---|
| `pages.csv` | every page of the five crawls: kind, tier, lead-ins as printed, framework counts, exclusion reason, Credential-candidate flag, a quote |
| `frameworks-draft.csv` | one row per framework found (included and excluded): parent, lead-in, intro sentence, list form, counts, sub-points, container, hidden flag, exclusion reason, proposed ID, credential linking |
| `competencies-draft.csv` | one row per competency of an included framework: framework ID, position, text, proposed ID |
| `miss-sample.csv` | the 250-page hand-read sample with verdict, quote and note |
| `summary.json` | per-catalog totals |
| `scripts/sweep_competencies.py` | the sweep (writes the first three CSVs and `summary.json`) |
| `scripts/miss_sample.py` | draws the sample (`excerpts` mode prints what to read) and joins `scripts/miss_verdicts.csv` |
| `scripts/analyze.py` | prints every table in this document |

Run from `golden-dataset-studio/`:

```
uv run python docs/qrspi/competencies/research/scripts/sweep_competencies.py
uv run python docs/qrspi/competencies/research/scripts/miss_sample.py
uv run python docs/qrspi/competencies/research/scripts/analyze.py
```

Two runs in a row produce byte-identical CSVs and `summary.json`.
