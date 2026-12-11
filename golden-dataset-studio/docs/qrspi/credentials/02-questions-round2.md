# Q, round 2: Credential questions still open

This round asks only what is still open after your first review ([`answers-pass1.md`](answers-pass1.md)). Each
question stands on its own and has a **Default** that research works from until you answer.

## Where things stand (2026-12-07)

- **Jared's Credential tab is all Phase 1.** It has seven rows: External Identifier, Name, Credential Type,
  Description, Life Cycle Status Type, Language and In Catalog. It has no Phase 2 rows, and no Subject Webpage,
  Coded Notation or Credit Value. Credential Type isn't a CTDL property; it holds which CTDL class the credential is.
- **Jared's Credential Type list has 46 values. CTDL has 48 classes.** The two he left out are **Degree**, the plain
  parent of Associate, Bachelor's and so on, and **Quality Assurance Credential**. The other differences are spelling
  only. For example, he writes "Master Trade Certificate" and CTDL's label is "Master Certificate"; he writes
  "Professional Doctorate Degree" and CTDL's label is "Professional Doctorate".
- **Running now in the background, with nothing written to the live Studio:**
  1. **CTDL and the Registry.** The definition of each class. Whether CTDL counts a minor or a concentration as a
     credential. Which class fits California's "Certificate of Achievement". How Credential Engine's own Registry
     types these six schools' credentials.
  2. **Every page of all six crawls** is read by a script for award words: B.S., AA-T, Certificate of Achievement,
     Badge, License and so on. The result is a list of every page that has or could have a credential, plus every
     place a rare subtype (badge, license, certification) shows up. UARK's pages are being downloaded first.

## What CTDL and the Registry answered (research/ctdl.md, research/registry.md)

credreg.net refused automated requests (HTTP 403), so the CTDL answers come from the local schema, handbook and
policy copies dated 2026-10-07. The Registry API worked.

- **Minors, concentrations, emphases and tracks are not Credentials in CTDL.** Major, minor and concentration are
  properties of a degree (`degreeMajor`, `degreeMinor`, `degreeConcentration`). The handbook says a degree's
  alternative paths "are referred to in CTDL as concentrations". So these stay Learning Programs, and the earlier B5
  and J3 are settled.
- **There is a blanket class, plain `ceterms:Certificate`.** California colleges that publish to the Registry type
  their "Certificate of Achievement" as exactly that. All 608 such records in the sample are typed `Certificate`.
- **CTDL's most specific certificate classes are defined by unit count.** Under 9 units is a Basic Technical
  Certificate, 9–29 is Technical Level 1, and 30–59 is Technical Level 2. "As granular as possible" therefore needs the
  certificate's units, which come from Credit Value, and Credit Value isn't on Jared's Credential tab.
- **All 48 classes share the same properties,** apart from six that matter only to degrees, apprenticeships and
  non-credit flags. The Minimum Data Policy has one Credential section for all of them. **From CTDL's side, one shared
  rule set is possible. The hard part is choosing the class, not reading the properties.**
- **The Minimum Data Policy requires Subject Webpage** for every credential, but Jared's tab doesn't have it.
- **Ground truth in the Registry is thin.** AVC, CCSF and WVU have no credentials there. Marshall has 37, all
  Micro-Credentials. UALR has 189 across 16 classes. UArk has 414, including 115 Certificates of Completion from the
  training portal we crawled. The UALR and UArk records use the field as the name (for example "Law") and a
  placeholder description, so only their type is worth comparing.

---

**1. When do two subtypes go in the same menu entry? (This rewords the earlier B3.)**

By *menu entry* I mean one item in the class menu at the top of the Studio, where you pick Course or
LearningProgram today. Each item has its own Rules tab, rules, golden records and scores.

You said rules are shared by default, and a subtype gets its own version of a rule only when it explicitly differs.
So the question becomes: when do those exceptions add up to enough that a subtype should get its own menu entry?

An example on WVU:
- Say the rule for **Name** reads the page title and drops the award, so "Music, B.A." gives "Music". If the same
  rule also works on "Graduate Certificate in Data Science", the two subtypes share that rule.
- Say the rule for **Description** needs a different page section for certificates. Then that rule gets a
  certificate-only version.

With seven properties, a subtype can need its own version of 0 to 7 rules.

- **Default:** one Credential entry for everything. Research counts how many of the seven rules each subtype needed
  its own version of, per catalog. If a whole family needs its own versions of most rules (say 4 or more of 7, in most
  catalogs), the recommendation will show that family as its own entry, with the evidence. You decide from the chart,
  not from a fixed threshold.

**2. Subtypes no catalog has. (This explains "untested" from the earlier B4.)**

"Untested" was the wrong word. I meant that if no page in the six catalogs is a badge, nothing in our data shows
whether the shared rules would work on a badge page. Since subtypes are optional page labels, a missing subtype costs
nothing: no rules, no entry, and the label simply never appears.

- **Default:** the findings list these subtypes as "not found in these six catalogs" and nothing more. They're
  checked again when a catalog that has them is added.

**What the sweep found for the rare subtypes** (each hit, with its URL and quote, is in research/rare_hits.csv):

| Subtype | Offered by the school itself | Not credentials (passing mentions) |
|---|---|---|
| Badge | WVU Honors in Action: a Career Ready Badge plus four experience badges, noted on the diploma. Marshall: electronic badges for Dean's List and President's List | ID badges, police badges |
| Micro-Credential | none (Marshall and WVU mention one offered elsewhere) | |
| Apprenticeship Certificate | AVC: Industrial Manufacturing Technician | CCSF union apprenticeship courses |
| Diploma | CCSF: High School Diploma Program | "high school diploma required" (most of 353 hits) |
| License / Certification | Marshall: superintendent, supervisor and attendance **licensure programs**, and a Mathematics Teacher Certification. UALR: teacher licensure programs and a National Cyber Teaching Academy Certification. UARK: food-safety certifications | CompTIA, CPA, NCLEX and other outside exams a course prepares for |

**2b. Are these credentials, and of which class?**
- **Recognition badges.** Is Marshall's Dean's List badge a Badge credential? Is WVU's Honors in Action badge set? Both
  recognise something, but neither has its own program page.
- **Licensure programs.** Is "Superintendent Licensure" a License? The state issues the license; the school offers a
  program that leads to it.
- **Default:** a recognition badge with no requirements page is not a credential. A licensure program is a
  Learning Program that leads to a License issued by someone else, so it is not labelled as a License. Both go to
  Jared as examples.

**3. Is the subtype a label on the page, or on each credential?**

Most program pages hold one credential. Some hold several:
- A department page can list "Mathematics, B.A." and "Mathematics, B.S." on one page.
- WVU's English department page prints both an M.A. and a Ph.D.

If the subtype is a label on the page, that page gets two labels, Bachelor of Arts Degree and Bachelor of Science
Degree, and the Studio can't tell which credential is which. If it is the value of each credential record's
Credential Type property, the same way Name is, each credential carries its own subtype. The page then shows the set
of its records' subtypes as a facet.

**How common it is:** the sweep found **256 pages that name two or more credentials**. Examples are WVU department
pages with one tab per degree, WVU titles like "Educational Leadership, Ph.D., Ed.D.", and UALR college pages that
list about 20 awards each. The Studio's program page rule gives one record per page today, so these pages need record
locators that split them.

- **Default:** the subtype is each credential's Credential Type value. The page-level label is derived from its
  records, for filtering. Both are optional, and the SME approves both.

**4. What does "optional" mean for the subtype?**

There are two readings:
- **(a)** A credential may have no Credential Type when the page doesn't say what it is.
- **(b)** When the page is vague, the label falls back to the most specific class the page supports. "Certificate"
  with nothing else becomes Certificate. "Bachelor's degree" with no B.A. or B.S. becomes Bachelor's Degree.

- **Default:** (b), and (a) only when not even the family is clear. This follows "as granular as possible" and still
  leaves a value wherever the page gives one.

**5. Step 1 of "completely exhaustive": how a page becomes a credential page.**

For courses and programs, the Studio finds pages with **page rules**: a URL pattern or a page feature. One example
is WVU's "page has a course list table". Then **record locators** split a page into records. For Credential I'd do the
same, with the script sweep as a check on the page rules:
1. **Page rules** mark credential pages. Most are the program pages the Learning Program work already found, plus
   any others the sweep turns up, such as department pages and UARK training pages.
2. **The script sweep** reads every page for award words. Any page it flags that no page rule caught is reviewed.
   Either the rule grows to cover it, or the page is marked "mentions a credential but isn't one". An example of the
   second kind is a course page that says "required for the B.S.".
3. **Claude labels every credential** on the credential pages: the subtype plus the seven properties, not a sample.
4. **A random sample of non-credential pages is checked by hand,** to measure what steps 1 and 2 missed.
5. **The SME approves** subtypes and values in the Studio.

**The numbers from the sweep** (research/inventory.md). The script read every page of all six crawls: 8,516 files,
which are 7,465 distinct pages.

| Catalog | Distinct pages | Could hold a credential | of which program pages | Not flagged | Hand-check sample |
|---|---|---|---|---|---|
| AVC | 1,390 | 222 | 197 | 1,168 | 57 |
| CCSF | 516 | 345 | 330 | 171 | 48 |
| Marshall | 907 | 590 | 575 | 317 | 53 |
| UALR | 3,599 | 333 | 318 | 3,266 | 58 |
| WVU | 779 | 667 | 605 | 112 | 44 |
| UARK | 274 | 33 | 0 | 241 (112 are login walls) | 44 |
| **Total** | **7,465** | **2,190** | **2,025** | **5,275** | **304** |

- **Step 1 cuts 7,465 pages to 2,190.** 2,025 of them are pages the Studio already treats as program pages. The other
  165 are department, course and other pages that only the sweep found.
- **Step 4 means hand-checking 304 pages.** That is enough that, if none of them turns out to be a missed credential,
  the miss rate is under about 5% with 95% confidence.
- **No catalog's own list of programs has a program missing from its crawl.** CCSF's crawl is marked incomplete, but
  all 331 of its listed programs are there.
- **The 2,190 pages still include minors and emphases.** Marshall has about 250 and WVU 184. Since CTDL says these
  aren't credentials, step 2 removes them. So the count of real credentials will be well under 2,190.
- **UARK has no program pages.** Its credentials are its training courses, which call themselves certificates of
  completion, so its page rule is a course-page rule.

- **Default:** this plan, using the numbers above.

**6. One page, two records. (The earlier B8, not yet discussed.)**

A page like WVU's "Accountancy, M.Acc." describes a Learning Program (the program of study) and a Credential (the
degree it leads to). The Learning Program work labelled such pages as Learning Programs.

- **Default:** the same page gets a Credential record as well, separate from its Learning Program record. Research
  doesn't link the two. Whether a Credential should point at its program is a later question.

**7. What Credential Type stores.**

Jared's list uses display names such as "Bachelor of Arts Degree". CTDL uses class ids such as
`ceterms:BachelorOfArtsDegree`. His names also differ from CTDL's labels in a few places (see above).

- **Default:** store the CTDL class id, show Jared's name, and allow every CTDL class, including the two he left out
  (Degree and Quality Assurance Credential), so a page that only says "degree" still gets a value under 4(b). The two
  omissions go to Jared as a question.

**8. The mockups.**

You asked for every option. I plan to show the class menu, plus the Rules tab and the Records tab, in four shapes,
as real Studio screenshots changed in place:
- **One Credential entry.** Credential Type is a column and a filter, and rules that apply only to some subtypes are
  tagged with those subtypes.
- **One Credential entry with a subtype picker.** Choosing a subtype narrows Rules and Records, but the rules are still
  shared.
- **One entry per family:** Degree, Certificate, and Other (badge, diploma, license and the rest).
- **One entry per subtype.** All 48 entries in the menu, to show the cost.

- **Default:** these four. The families follow CTDL's own top levels. Tell me if you'd group them differently, for
  example by level: sub-baccalaureate, undergraduate, graduate.

**9. "As granular as possible" when the class depends on unit count.**

AVC's "Accounting Certificate of Achievement" says nothing about its CTDL class. Its requirements, though, add up to
(say) 24 units, and CTDL calls a 9–29 unit academic certificate a Technical Level 1 Certificate. There are two ways
to label it:
- **(a) Derive the class.** The label is Technical Level 1 Certificate, worked out from the units the page prints.
  This is more specific, but it depends on reading the credit total correctly, and it differs from what every
  California college has published to the Registry (plain Certificate).
- **(b) Use only the class the page names.** The label is Certificate, because "Certificate of Achievement" names no
  level.

- **Default:** (a). The label records the units it was derived from, so it can always be rolled back to Certificate,
  which follows your "we can lose specificity later" rule. Scoring counts a match on the parent class (Certificate)
  separately from an exact match, so the Registry's plain Certificate records aren't scored as wrong.

### For Jared (no change for you)

- **J-a.** He left plain **Degree** out of the Credential Type list. CTDL says to use it when no more specific degree
  class fits, such as an "M.Acc." or a "B.B.A.". Can it be added?
- **J-b.** The Minimum Data Policy requires **Subject Webpage** for every credential, and his tab doesn't have it.
  Was it left out on purpose?
- **J-c.** Can certificate levels (Technical Level 1/2, Basic Technical) be derived from unit counts, as in question
  9?
- **J-d.** Recognition badges and licensure programs (question 2b): Marshall's Dean's List e-badge, WVU's Honors in
  Action badges, Marshall's Superintendent Licensure program, UARK's food-safety certifications. Which of these are
  Credentials, and of which class?
