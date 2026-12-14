# Is Microsoft Learn crawled?

Checked 2026-12-11 against `ceteststorage/xtra-cli-output`.

## Summary

A crawl exists, but it is a crawl of **www.microsoft.com**, not of **learn.microsoft.com**. It holds no
certification or exam pages, so there is nothing in it to extract an Assessment Profile from.

Seth expected a learn.microsoft.com crawl to exist, so it was searched for again, more thoroughly. None was found:

- **Every container's top level, in both storage accounts.** That is all 14 containers of `ceteststorage` and the 4
  of `cetestpublicstorage`, the only storage accounts in the "Credential Engine" subscription. Nothing is named for
  learn or Microsoft except `www-microsoft-com-en-us-microsoft-learn/`.
- **The seed URL of every run.** Read from `crawl.json` or `manifest.json` in each of the 79 catalog folders in
  `xtra-cli-output`. Every Microsoft seed is `https://www.microsoft.com/en-us/microsoft-learn`.
- **`review-ui-index/index.json` and `golden-data-index.json`.** No learn.microsoft.com URL.
- **Local folders.** Nothing under `~/dev` or the Studio's cache.

If the crawl exists, it lives somewhere these checks don't reach: another machine, another account, or a run still
writing locally.

## What is there

The folder is `xtra-cli-output/www-microsoft-com-en-us-microsoft-learn/`. It has four run folders:

| Run | What it holds |
|---|---|
| `2026-10-22T21-05-41Z` | The only crawl with pages: `crawl.json`, `state.json`, `failed.jsonl` and 5,330 saved `.html` pages |
| `2026-11-06T22-44-44Z` | `manifest.json` only |
| `2026-11-18T18-16-57Z` | `manifest.json` only (`from_run_id` 2026-11-06) |
| `2026-12-09T17-33-18Z` | `manifest.json` only |

`crawl.json` of the 2026-10-22 run:

- **Seed:** `seed_url` https://www.microsoft.com/en-us/microsoft-learn, with `scope_prefix` `/en-us/`.
- **Progress:** `status` **incomplete**; it stopped updating 2026-11-02, with 10,208 URLs still in the frontier.
- **Counts:** `pages_saved` 4,900; 37 failed; 279,546 links skipped as `out_of_scope`.
- **Pacing:** `min_interval_in_seconds` 180. One page every three minutes is why it ran for 11 days.

Every saved page is on `www.microsoft.com/en-us/`. The largest sections are research (831), the store's product
pages (`/d/`, 750; `/store/`, 733), security (435) and windows (430). Of the 85 file names containing "certif",
"exam" or "credential", every one is a "certified refurbished" Surface or Xbox product or a security blog tag.

### Every page's own record (checked 2026-12-11, at Seth's request)

Every `.meta.json` of the 2026-10-22 run was read: 4,901 pages, all HTTP 200.

- **Host:** `requested_url` and `final_url` are both on `www.microsoft.com` for every page. None redirected to
  learn.microsoft.com.
- **`state.json`:** contains no learn.microsoft.com URL at all.
- **Pages about learning:** 174 URLs mention learn, training, skill, exam or credential (refurbished products left
  out). They are Edge's "learning center", Copilot learning-center variants, education blogs, Viva Learning and
  research blogs; none is a certification or an exam.
- **The seed page itself:** "Online Training – Learn New Technology Skills | Microsoft". It is a marketing page that
  links to Training and Certifications on learn.microsoft.com and prints no exam code.

### Every page's text (checked 2026-12-11)

All 4,901 pages were downloaded and their text searched, with scripts, styles, headers, navs and footers stripped.
The search looked for:
- exam codes (`AZ-`, `DP-`, `AB-`, `MO-`, …);
- the phrases "Microsoft Certified:", "certification exam" / "take the exam" / "schedule exam", "practice
  assessment", "Applied Skills" and "Office Specialist" / "Certiport";
- the bare words "assessment" and "certification".

- **8 pages** have any exam or certification phrase. None of them describes an assessment:
  - a Copilot Studio blog post names trainings that prepare for AB-100 and AB-620, and one Applied Skills credential,
    in a sentence each;
  - a SQL Server community page links to "Microsoft Certified: Azure Cosmos DB Developer Specialty";
  - four Power BI pages say "you can also take practice assessments";
  - the seed page links to a blog about the exam interface;
  - one business article says an author "has written the official study guide … for their certification exams".
- **534 pages** use the word "assessment". They mean security, risk or readiness assessments (Defender, Purview,
  Zero Trust, migration), or research papers, never an exam a learner takes.

So the crawl has no page to develop Assessment Profile against. No page of the kind the sheet's sample comes from
was crawled.

## What to crawl

The certification and exam pages, the pages the sheet's sample and the Registry's DP-800 record point to:

```sh
xtra catalog crawl --with-playwright \
  --url https://learn.microsoft.com/en-us/credentials/ \
  --scope-prefix https://learn.microsoft.com/en-us/credentials/ \
  --seed-urls-file learn-credentials-seed-urls.txt
```

- **`learn-credentials-seed-urls.txt`** ([here](learn-credentials-seed-urls.txt)) lists the 90 certification and exam
  pages from Microsoft's browse API. The browse page builds its list with JavaScript, so the links may not be in
  its HTML.
- **Expected size:** about 90 assessment pages, plus browse, renewal and scheduling pages. That is hours, not days,
  even at the 180-second interval the last crawl used.
- **Applied Skills:** add `/en-us/credentials/applied-skills/…` (37 pages) only if Seth wants them (Q C2 note).

## A subset crawl that is enough for the Studio (tested 2026-12-11)

xtra-cli can crawl a hand-picked list of pages instead of a site. The relevant behaviour:

- **Seeds bypass the filters.** `--seed-urls-file` URLs are "operator seeds" (`crawl.py` `enqueue`): they skip
  `--include-regex`, but must be on the same host, inside `--scope-prefix` and allowed by robots.txt.
- **Followed links are filtered.** Links the crawler finds on saved pages, and sitemap entries, must also match
  `--include-regex`.
- **`--limit` stops the run** once that many pages are saved.
- **Sitemaps are capped.** The crawler reads at most 50 sitemap documents (`MAX_SITEMAP_DOCUMENTS`). On
  learn.microsoft.com the first 50 are `previous-versions_*`, which are all out of scope: 1,186,209 URLs read and
  skipped, in under a minute.
- **The catalog folder** comes from `--url`: `https://learn.microsoft.com/en-us/credentials/` gives
  `learn-microsoft-com-en-us-credentials`, a good name for the full crawl later too.

The seed list is [`learn-exam-subset-seed-urls.txt`](learn-exam-subset-seed-urls.txt), 20 pages:
- **The 14 exam pages.** They are all the `page_kind: examination` pages in Microsoft's own credentials sitemap
  (`/_sitemaps/credentials_en-us_1.xml`), which lists 102 URLs under `/exams/`: 14 exams, 44 practice assessments
  and 44 practice results.
- **6 certification pages:**
  - DP-800, the sheet's sample;
  - Azure Solutions Architect and DevOps Engineer, whose exams also have exam pages;
  - Azure Fundamentals;
  - Word Associate;
  - one umbrella Office Specialist certification.

```sh
xtra catalog crawl --with-playwright \
  --url https://learn.microsoft.com/en-us/credentials/ \
  --scope-prefix https://learn.microsoft.com/en-us/credentials/ \
  --include-regex '^https://learn\.microsoft\.com/en-us/credentials/certifications/(exams/)?[a-z0-9-]+/$' \
  --seed-urls-file learn-exam-subset-seed-urls.txt \
  --limit 21 --min-interval-in-seconds 10 \
  --target-uri azure://https://ceteststorage.blob.core.windows.net/xtra-cli-output
```

**Trial run.** `--limit 3`, written to a local scratch folder, Playwright Chromium.
- **Queue:** it built exactly 21 pages (the `/credentials/` hub plus the 20 seeds) and saved 3 in 1 min 41 s:
  the hub, 77-726 and 77-728.
- **Content:** the saved 77-726 page holds the exam's heading, `Languages:`, `Retirement date: none` and the
  description paragraph.
- **Full run estimate:** 21 pages at a 10-second interval comes to about 5 minutes.

**Full run (2026-12-14).** Written locally (`--target-uri ~/xtra-cli-output`), not to Azure; run
`2026-12-14T17-02-54Z`, 12 minutes, `status` `limit_reached`, 21 pages saved, 0 failed.
- **Saved:** the 14 exam pages, the `/credentials/` hub, 4 of the 6 certification seeds, and 2 certification pages
  the crawler followed from links (agentic AI business solutions, multi-agent AI solutions).
- **Skipped:** the DP-800 and Azure Fundamentals certification pages, as `redirect_out_of_scope`. Their scripts
  rewrite the address to `…/?practice-assessment-type=certification`, which `--include-regex` (ending `/$`) refuses.
  Ending the pattern with `/(\?.*)?$` would keep them.

**Then, in the Studio:**
1. `golden-datasets crawls add learn-microsoft-com-en-us-credentials`, or Add a catalog in the UI.
2. `assets fetch`.
3. The class itself, which is the build step: a `CtdlClass("assessmentprofile", …)` entry, `properties sync`
   from the sheet's tab, a `catalogs.KNOWN` entry, and the logo.

## Why the certifications are missing

The seed page is `www-microsoft-com-en-us-microsoft-learn-68e1b11809.html`. It links to
`https://learn.microsoft.com/en-us/certifications/` and `https://learn.microsoft.com/en-us/training/`. Those links
are on a different host from the seed, so the crawler counted them out of scope. The crawl then spread across the
rest of www.microsoft.com.

## What a usable crawl needs

- **Seed:** https://learn.microsoft.com/en-us/credentials/. The page title is "Professional and Technical
  Credentials and Certifications | Microsoft Learn". The sample's page lives under it at
  `/en-us/credentials/certifications/<slug>/`.
- **Scope:** most likely `/en-us/credentials/`.
- **Who runs it:** xtra-cli runs crawls; the Studio never starts one (`crawls.py`).
- **Catalog folder name:** xtra-cli will name it after the host, probably `learn-microsoft-com-en-us-credentials`.
  `crawls.short_name()` would then pick the label `learn`, so the catalog needs an entry in `catalogs.KNOWN` with a
  real short name.

## Logo

Microsoft Learn's own favicon, `https://learn.microsoft.com/favicon.ico`, is the Microsoft four-square mark. It holds
sizes 16 to 128 px. The 128 px frame is saved as [`../images/microsoft-learn.png`](../images/microsoft-learn.png),
the same kind of square mark as `avc.png` and `wvu.png` in `web/public/logos/`. The page sets no other icon link. Its
`og:image` (`/en-us/media/open-graph-image.png`, 1200×630) is a social card, too wide to use as a logo.
