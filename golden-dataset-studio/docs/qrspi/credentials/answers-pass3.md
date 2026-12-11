# Pass 3: the uncertainty inbox (Eric's idea, 2026-12-07) and a proposal

## Eric's idea

The Studio needs an **inbox of uncertain pages and records**: anything that *might* be a Learning Program, a
Credential and so on, but that no rule positively claimed. Jared works the inbox down by adding or changing rules
until every item is accounted for.

**The principle: false negatives cost far more than false positives.** A false positive shows up in the labeller, and
someone can act on it. A false negative is invisible. The cascade of filters (crawl → page rules → record locators →
values) only shows what passed, so a missed page is never surfaced. That is what happened with UALR's general
education pages (Jared, #xtra-project-flexion, 2026-12-04). So the step before the page rules should prefer false
positives.

**The same applies to Credential Type.** A blank or unclear value is better than a silent wrong one, as long as
every blank lands in the inbox and the rules are updated until all of them are resolved.

## Evidence from the credential sweep (research/pages.csv, all six crawls)

| | AVC | CCSF | Marshall | UALR | WVU | UARK | Total |
|---|---|---|---|---|---|---|---|
| Claimed: credential candidate | 222 | 345 | 590 | 333 | 667 | 33 | 2,190 |
| **Maybe: award words, but not claimed** | 335 | 149 | 200 | 510 | 102 | 89 | **1,385** |
| No signal | 833 | 22 | 117 | 2,756 | 10 | 152 | 3,890 |

- **Jared's UALR page is in the "maybe" tier.** `content.php?catoid=43&navoid=5042`, "General Core Requirements",
  mentions an award 19 times ("Associate of Arts x5, Associate of Science x4…"). It is not a credential candidate,
  and no Learning Program page rule matched it. An inbox would have surfaced it.
- **Most "maybe" pages are course pages** (AVC 244, UALR 443, Marshall 105). Dismissing them one by one would be too
  much work, so dismissals have to work by pattern.

## Proposal

1. **Suspect detectors, one set per class, tuned for recall.** They run before the page rules. Sources:
   - **Word lists:** award words for Credential, requirement lists and course-code density for Learning Program.
   - **xtra-cli discovery labels.**
   - **"Looks like an approved page":** structural similarity to pages already claimed, using the layout fingerprint
     from research/layout-variation.md. It improves as Jared approves pages, and it's the natural place for an ML
     classifier later.
2. **The inbox exists at three stages:**
   - **Page:** a suspect page that no page rule claimed.
   - **Record:** a claimed page with award or record signals outside every record. Example: the locator found the
     B.A. on a department page but not the B.S.
   - **Value:** a blank, "unclear" or "not on the page" value, including a Credential Type the name rule couldn't
     decide.
3. **An item leaves the inbox in one of two ways:** a rule now claims it, or Jared dismisses it. **A dismissal is a
   rule** with a pattern and a reason, for example "UALR course pages that mention a degree are not credentials". It
   stays visible and can be undone. Single-row dismissals are allowed too.
4. **"Everything is accounted for" becomes a number:** the inbox count per class and catalog, shown next to the
   scores. A zero here is also the positive absence claim ("no badge in this catalog").

## Questions for Eric

1. **Blank vs never blank.** Pass 2 said Credential Type is never blank. Pass 3 says blank is fine if it goes to the
   inbox. **Default:** a *rule* may output blank or unclear, and that sends the item to the inbox. A *golden* value
   is never blank, because a human resolves it before approval.
2. **Dismissals as pattern rules?** **Default:** yes, by group, with single-row dismissals also allowed.
3. **Scope.** **Default:** designed once for the whole Studio, built first for Credential, then back-filled for
   Learning Program, which is where Jared's general education pages land.
4. **Should "looks like an approved page" be a detector?** **Default:** yes.

This supersedes visibility options A ("Unclaimed pages") and D (the coverage strip) in research/cascade-visibility.md.
The inbox is both.
