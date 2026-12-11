# Answers, pass 2 (Eric, 2026-12-09, voice review of answers-pass1.md "Still open")

Eric's instruction for any further questions: **every question gets specific, concrete examples** (a real page, the
real text, what each answer would produce). Otherwise, start research.

## Settled

- **A framework can belong to more than one record.** On a page that is both a program and a credential, the
  framework doesn't need one owner; it can be linked to both. Eric expects that usually a program page links to a
  separate credential page, and research should check that.
- **Language:** English for now.
- **Publisher:** the institution that owns the catalog. Checked on the Registry example (Salem Community College's
  framework "Drawing — Student Learning Outcomes", `ce-1961d380-baa5-45b2-a5bd-6eac61ff2a59`):
  `ceasn:publisher` is the organization's own Registry record (`ce-c2292122-…`, a `ceterms:CredentialOrganization`
  named "Salem Community College", subject webpage salemcc.edu), with `ceasn:publisherName` "Salem Community
  College". **The page the list was read from is not the publisher**; that goes in a different property,
  `ceasn:source` (in the example, a SharePoint PDF of the catalog). So in the Studio, Publisher is one constant per
  catalog: the institution's name.
- **One competency = one point under a framework heading.** Under a heading such as "Student Learning Outcomes", each
  bullet is a competency; without bullets, each new line is a competency.
- **Approve a whole framework at once.** Frameworks are a heading and a list, so there's no reason to approve
  competencies one at a time.

## Answered here (Eric asked which one)

- **"Description" means the Competency Framework's Description.** A competency has no Description in the sheet; its
  only read value is Competency Text. Examples of what a framework Description could be:
  - Jared's sheet sample, built from the name: "These are the competencies associated with English Associate In Arts
    Degree For Transfer".
  - The Registry example, built from the name, code, school and catalog year: "Student learning outcomes for Drawing
    (ART 104) at Salem Community College (2024-2025 Catalog)."
  - A printed intro, when there is one, e.g. WVU's lead-in "Following the completion of this program, graduates will
    be able to:".
  Research counts how often a printed intro exists, and the choice goes to Jared with these three examples.

## Still open, carried into research (not blocking)

- **The false-negative strategy** (how the UI shows lists no rule found). Research brings a concrete proposal, with
  real missed pages as examples.
- **The framework identifier:** the course code when the page prints one, else the parent's normalized name.
  Research counts name collisions to show whether the code is needed.
