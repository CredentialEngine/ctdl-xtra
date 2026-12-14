# R: Research for Assessment Profile

Phase 2 of QRSPI. It answers [`01-questions.md`](01-questions.md) Part B from the 21-page crawl of Microsoft Learn
and from the Studio's code. Written 2026-12-14.

- **The crawl:** `~/xtra-cli-output/learn-microsoft-com-en-us-credentials/2026-12-14T17-02-54Z/`, written locally,
  not to Azure. It holds 21 pages: 14 exam pages, 6 certification pages and the `/credentials/` hub. How it was run:
  [`research/microsoft-learn-crawl.md`](research/microsoft-learn-crawl.md).
- **DP-800 is left out,** as Seth said (2026-12-14). Its certification page wasn't saved (the crawl note says why).
- **Per page:** [`research/crawl-pages-2026-12-14.json`](research/crawl-pages-2026-12-14.json) holds every exam
  card on every saved page, read with the script [`research/scripts/cards.py`](research/scripts/cards.py).

---

## The finding that changes the record: the exam card

Every Microsoft Learn credential page has a **Schedule exam** section. Each exam in it is one card
(`<div data-learn-uid="exam.az-305">`), and the card holds the exam's own facts:

```html
<div data-learn-type="certification" data-learn-uid="exam.az-802">
  <h3><a class="exam-card-title" href="./">Exam AZ-802: Administering Windows Server</a></h3>
  <p><strong>Languages:</strong> English</p>
  <p class="retirement-date-container"><strong>Retirement date:</strong> none</p>
  <div><p>This certification validates your ability to deploy, implement, manage, and troubleshoot …</p></div>
</div>
```

- **Exam pages** have one card, their own exam (the title links to `./`).
- **Certification pages have cards too.** That corrects
  [`research/record-identity.md`](research/record-identity.md), which read DP-800's page and found no exam title or
  description. In this crawl, every certification page holds its exams' full cards, and the title links to the exam
  page (`../exams/az-305/`).
- **"Umbrella" Office Specialist certifications have three cards.** "Office Specialist: 2016 Master" prints 77-726,
  77-728 and 77-729; "Office Specialist: Associate (Office 2019)" prints MO-100, MO-200 and MO-300.
- **The hub** (`/credentials/`) has no card.

Across the 21 pages: **24 cards, 17 distinct exams.**

| Page kind | Pages | Cards | Exams with no other page in the crawl |
|---|---|---|---|
| Exam (`page_kind: examination`) | 14 | 14 | — |
| Certification, one exam | 4 | 4 | — (AB-100, AZ-305, AZ-400, AI-500 also have exam pages) |
| Certification, umbrella | 2 | 6 | MO-100, MO-200, MO-300 |
| Hub | 1 | 0 | — |

**The same exam's card is the same on every page.** Seven exams appear on two pages. Their title, retirement date
and description are identical character for character. Only the Languages line differs in markup: the certification
page prints the languages as separate `<span>`s that CSS joins with commas (`is-comma-delimited`); the exam page
prints one comma-separated string.

**So a record is one exam card.** That fits CTDL (one Assessment Profile per assessment) and gives a rule one
place to read on every page shape. It raises the question of an exam with two pages, answered in B3a.

---

## B1. Page shapes and counts

From the browse API and Microsoft's credentials sitemap (2026-12-11, in
[`research/record-identity.md`](research/record-identity.md)):

- **Certification pages:** 76.
- **Exam pages:** 14. The sitemap lists 102 URLs under `/exams/`, but 88 of them are practice assessments (44) and
  practice-assessment results (44), not exams.
- **Applied Skills:** 37, no exam code. Out of this pass (C2 note).
- **Fundamentals** are ordinary certification pages (Azure Fundamentals, AI Fundamentals), not a shape of their own.
- **77 distinct exams** on the live site; the Registry has 173 Microsoft assessments. The Registry counts retired
  exams and Applied Skills too, so the two numbers aren't comparable one for one.

## B2. The values are in the saved HTML

Yes. The crawler saves the page after it renders (Playwright), and every saved page holds its cards' title,
languages, retirement date and description as plain text. The Studio's page pane never runs JavaScript, and it
doesn't need to here.

## B3. Which description

**The card's paragraph**, not the page's opening text.

- An exam page opens with "As a candidate for this exam, you…": it describes the candidate.
- A certification page opens with "As a candidate for this certification…": it describes the credential. That is
  the sheet's DP-800 sample, which belongs to the Certification, not the Assessment Profile.
- The card's paragraph says what the exam measures ("This exam measures your ability to accomplish the following
  technical tasks: …" or "…complete the following tasks: …") on 8 of the 14 exams. The other six are still about
  the exam: 77-726 and 77-728 ("Expert-level candidates for the … exam …"), 77-729 ("Successful candidates will
  have…"), AI-500 ("As a candidate for this exam…"), AI-901 ("Prove that you can describe…") and AZ-802 (below).

Two descriptions are Microsoft's own errors, recorded as printed:
- **AB-100** describes an information-protection exam ("implement information protection; implement data loss
  prevention…").
- **AZ-802** says "This certification validates…", in an exam card.

## B3a. An exam on two pages

Seven exams in the crawl have a card on two pages (AB-100, AI-500, AZ-305, AZ-400, 77-726, 77-728, 77-729). The
cards agree, so the question is only where the record lives.

Two ways to treat it:
- **Every card is an occurrence of its exam (proposed).** One record per External Identifier, found on every page
  that prints it. The Studio already groups occurrences by identifier (B8: "Values from 2 pages"), and golden files
  are per page, so each page's file holds the exams it prints. Nothing is lost when an exam has no exam page: 63 of
  the live site's 77 exams don't, MO-100's card links to an exam page the crawl doesn't have, and DP-800's is a 404.
- **Only the exam's own page.** The rule keeps a card only when its title links to `./`. Every exam is then on one
  page, but MO-100, MO-200 and MO-300 have no record, and in the full crawl most exams would have none.

Subject Webpage is the same either way: the exam page's address, built from the card (B7).

## B4. The exam code

Answered in A6, and confirmed in the crawl: every card has `data-learn-uid="exam.<code>"`, and its title starts
"Exam <CODE>:". External Identifier is the code as printed in the title: `AZ-305`, `77-726`.

## B5. Life Cycle Status

The card's "Retirement date:" alone is not enough. Of the 14 exam pages:

| Exam | Card says | Warning above the overview | Life Cycle Status |
|---|---|---|---|
| 11 exams | none | none, or only "Important: … was updated" | Active |
| AZ-400 | none | "This exam will retire on February 1, 2027." | **Ceasing** |
| MB-240 | none | "This exam and the renewal assessment are retired." | **Ceased** |
| MB-300 | 02/29/2024 | "This exam retired on February 29, 2024." | **Ceased** |

The `lifeCycleStatusType` extractor's rule, "default Active plus printed-status overrides", covers it if the
override reads the Warning as well as the card. A certification page's warning speaks for the certification and
its exam together ("This certification, related exam, and renewal assessments will be retired…" on DevOps
Engineer), so it applies to the exam too.

## B6. Language

**The card's Languages list, one value per language.** The page's `lang="en-us"` says what language the page is
in; the card says what languages the exam is given in, which is what an Assessment Profile's In Language means.
The sheet allows Multiple, and its sample is "English | Spanish". The counts in the crawl run from 1 (AZ-802,
AI-500, MO-211) to 18 (77-729).

The values are Microsoft's names ("Chinese (Simplified)", "Portuguese (Brazil)"). The Studio keeps them as printed;
turning them into codes (`zh-Hans`, `pt-BR`) belongs to the transform after golden data, as for Course.

## B7. In Catalog and Subject Webpage

- **Subject Webpage:** the exam page, `https://learn.microsoft.com/en-us/credentials/certifications/exams/<code>/`.
  The rule builds it from the card's `data-learn-uid` (`exam.az-305` → `…/exams/az-305/`), so it is the same on
  every page that prints the card. The card's title links there too, but as a relative link (`./`,
  `../exams/az-305/`). For an exam with no exam page (DP-800) the address is a 404; see the spec's decisions.
- **In Catalog:** empty. Course uses it when the source is a catalog listing; Microsoft Learn has no catalog page an
  exam sits in (the hub is a search page built by script). It stays a column with a rule that finds nothing, so a
  reviewer can still mark a value if Jared wants one.

## B8. The Studio's code paths

From a read of `golden-dataset-studio/src` and `xtra-cli/src`, then proved with a prototype. The prototype was a
copy of the Studio in a scratch folder, with the Microsoft Learn crawl and the first rules. The worktree wasn't
touched. Its diff is [`build/prototype.diff`](build/prototype.diff).

**`CtdlClass` plus `properties sync` is most of it, not all.** A fifth class needs:

| Where | What | Why |
|---|---|---|
| `classes.py` `CLASSES` | the `assessmentprofile` entry, `ASSESSMENT_PROFILE_REQUIRED`, `ASSESSMENT_PROFILE_SCOPE` | the class itself |
| `properties/assessmentprofile.csv` | `properties sync --class assessmentprofile --from <tab export>` | 7 properties, 6 required (from `CtdlClass.required`: the tab has no Required column) |
| `server/routes_review.py` | `PAGE_RULE_TITLES`, `PLAIN_SUBTITLES`, `RECORD_NOUN` | titles; they fall back to the rule id |
| `web/src/shell/router.ts`, `api/types.ts`, `shell/klass.ts` | the slug in `ClassSlug`, `CLASS_SLUGS`, `CLASS_NAME`, `NOUN` | `NOUN` is a typed `Record`, so the typecheck fails without it |
| `web/src/rules/logic.ts` | `whereWord` | "pages with exams" under each property's title |
| `catalogs.py` `KNOWN`, `web/public/logos/` | the Microsoft Learn entry and logo | names, logo, `not_sources` |
| `tests/test_learning_programs.py:100`, web tests | the list of class slugs | they assert the exact list |

**Three bugs the prototype hit**, each in code that assumed every catalog has Course rules or a clean crawl folder:

1. **`crawls add` crashes on xtra-cli's `pages/skipped/` folder.** xtra-cli now writes a `.meta.json` for each skipped
   page in `pages/skipped/`, with no HTML. `extract._page_rows` lists `pages/` recursively and opens
   `<stem>.html` for each. Fix: read only the meta files directly under `pages/`.
2. **The home page counts only Course.** `_crawl_progress` (`routes_review.py`) checks Course rules, so a catalog
   with only Assessment Profile rules shows "not imported" with a **Generate rules** button, and **Open →** goes to
   Course (`CatalogPicker.tsx`). Fix: the first class the catalog has rules for; open it in the first class it is a
   source of.
3. **The page pane asks for Course's ruleset.** `renderUrl` (`web/src/pagepane/pages.ts`) sends no `?class=`, so the
   server reads Course's ruleset list, and a catalog with no Course v1 gets "no ruleset v1" in place of the page.
   Credential and CompetencyFramework never hit it because their catalogs all have Course rules. Fix: send the class.

**xtra-cli doesn't extract the class, and doesn't need to.** Nothing in xtra-cli mentions AssessmentProfile; its
extractors are all `ceterms:Course`. Credential and CompetencyFramework already work the same way: every column
reads "xtra doesn't extract", and the Evals tab says so. The Studio needs only `GOLDEN_DATASETS_XTRA_SOURCE` to find
the crawl.

**First rules have no template.** `prompt --first-rules` copies rules from a catalog that already has the class;
none does. Credential's first rules were written by hand in a script (`credentials/build/make_rules.py`), and so are
these: [`build/make_rules.py`](build/make_rules.py), 9 rules.

**The same exam on two pages is already handled.** The records view groups occurrences by
`record_external_identifier`: AZ-305 shows "Values from 2 pages", with each value once per page. Golden files are
per page, so the exam's record is written to both pages' files (`golden.py` `_GoldenPages`).

**What the prototype's rules extract from the 21 pages** (`rule try`, then `rule publish` into a local root):
- **Pages:** 20 match the page rule; the hub doesn't (no exam card).
- **Records:** 24 occurrences, 17 distinct exams, every one with all six required properties.
- **In Catalog:** no rule, no value.
- **Life Cycle Status:** AZ-400 Ceasing, MB-240 and MB-300 Ceased, the rest Active.
- **The one disagreement:** AZ-400 is Ceasing on its exam page and Active on the DevOps Engineer certification
  page, because the rule reads the Warning only on exam pages. The first version read every page's Warning and
  marked 77-726, 77-728 and 77-729 Ceased from "Office Specialist: 2016 Master"'s certification Warning, while their
  own pages say "Retirement date: none".
