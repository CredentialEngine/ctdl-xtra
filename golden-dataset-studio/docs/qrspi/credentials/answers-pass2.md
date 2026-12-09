# Answers, pass 2 (Eric, 2026-12-07, voice review of 02-questions-round2.md)

## Settled

- **The sheet is approved for Credential** (Jared said so). **Add Subject Webpage** as an eighth Phase 1 property.
  Leaving it out was probably an accident, and the Minimum Data Policy requires it.
- **The Credential Type list holds all 48 CTDL classes,** whatever the sheet lists. It stores the CTDL class id and
  shows a readable name. Plain **Degree** is used for awards like M.Acc. or B.B.A. when no more specific degree class
  fits. Degree and Quality Assurance Credential still go to Jared as a heads-up.
- **Q1. A subtype never gets its own menu entry. The menu entry is Credential.** Subtypes are labelled in the page
  labelling step. This holds **only if the evidence shows** that one rule set captures every type reliably, and Eric
  wants to see that evidence. New research ask: **a metric and a visual of how different the page layouts are across
  subtypes, within a catalog and across catalogs.**
- **Q2. A missing subtype is fine, but the UI must say so.** For example: "this catalog has no badge". The UI should
  draw attention to that claim. Otherwise badges that are there but weren't read stay invisible, and nobody notices.
- **Q3. Subtype is a label, and each label has a record locator** pointing at the chunk of text for that credential.
  A department page with "Mathematics, B.A." and "Mathematics, B.S." gets two labels, each with its own locator.
- **Q4. Never blank, and never plain Credential.** When the page doesn't name the exact subtype, the label falls back
  to the most generic *subtype* the page's words support, such as Certificate or Bachelor's Degree. This is Jared's
  explicit direction. When it's unclear, a human decides. **Gap:** the UI has no place today to surface "unclear".
- **Q5. The exhaustive plan is approved:** page rules → the script sweep catches what they missed → Claude labels
  every credential (subtype plus properties) → a hand-check of a random sample of non-credential pages → SME approval.
- **Q6. Two separate records.** A page like "Accountancy, M.Acc." gets both labels, Learning Program and Credential,
  each with its own record locator.
  - **Design intent:** rules are pub/sub. Several downstream rules can subscribe to the output of one upstream rule.
    Two page rules (Learning Program and Credential) should both subscribe to the same source of pages. **If the code
    doesn't work that way, report it.**
- **Q7.** Approved: the CTDL class id, shown with a readable name, and all 48 classes.
- **Q8.** Approved: four mockup shapes (subtype tags on rules, a subtype picker, one entry per family, all 48
  entries).
- **Q9. (b): the class comes from the name only.** Certificate levels are not derived from units. This follows
  Jared's and Jeanne's direction that the credential type is defined by its name. Plain Certificate is fine, and an
  SME can tune the rule while labelling real catalogs.
- **J-c answered:** no unit-based derivation for now.

## New asks from Eric

1. **Show a real example** of a California "Certificate of Achievement" in the Registry typed as plain Certificate.
   Done in the next round: Chaffey College's "Management - Certificate of Achievement", `ce-f1523500-e31b-4047-a3c3-10124d324d8a`.
2. **Explain "the Minimum Data Policy has one Credential section".** Eric didn't follow it.
3. **Layout variation metric and visual** (Q1).
4. **The UI hides what its filters drop.** The Studio is a cascade of filters: crawl pages → page rules → record
   locators → values. The UI shows only what passed each filter. Anything that was uncertain, or that no rule
   claimed, is invisible. Example: on 2026-12-04 Jared reported in #xtra-project-flexion that Learning Program page
   rules miss UALR's general education curriculum pages
   (<https://catalog.ualr.edu/content.php?catoid=43&navoid=5042>), and he had no way to find them in the Studio. He
   only noticed by luck. This makes gaps in the golden datasets. It is a Studio-wide problem to research and
   discuss.
5. **Correction UI exploration.** What kinds of corrections an SME (Jared) will need to make when a rule goes wrong,
   and the most convenient interface for each. Examples are a badge that is really a Master of Accountancy, a wrong
   value, or a wrong text span. The data isn't arbitrary: a typed property should get a typed editor (a pick list for
   Credential Type, and later an AND/OR builder for prerequisites), with free text plus a comment always available.
   The editor could live in the HTML viewer or in the left panel. Don't stop at pick lists.

## Still open

- **2b.** Are recognition badges (Marshall's Dean's List e-badge, WVU's Honors in Action) and licensure programs
  credentials? Not discussed. The working answer stands: no, and it goes to Jared.
