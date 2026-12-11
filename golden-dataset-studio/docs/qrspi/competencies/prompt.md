# Original prompt (Eric, 2026-12-09, voice)

> All right, we recently added credentials to the UI. Now we're going to do competencies and competency frameworks.
> Please borrow from the learnings and methods and process of our QRSPI and the final solution from how we did
> credential and repeat that process for competencies and competency frameworks. Start with Q, and if there's any
> areas of ambiguity, push those to me in a separate area. Come up with questions that you want to just answer for
> yourself. Motivate a lot of these questions with some similar questions and research findings and the ultimate spec
> from the credential flow.

Follow-up the same morning: "consider this recent issue as well:
<https://github.com/CredentialEngine/ctdl-xtra/issues/571>" (Jared, 2026-12-08, "Configure Studio to implement the
class (Competency)").

## Sources read before writing Q

- Credential QRSPI: [`../credentials/`](../credentials/) (prompt, 01-questions, 02-questions-round2, answers pass 1-3,
  questions-for-jared, research/*.md), and the shipped result: PR #573, `classes.py` (`CREDENTIAL_SCOPE`),
  `properties/credential.csv`.
- Issues #571 (Competency), #511 / #517 (Competency Framework, template only), #192 (Jeanne: SLOs and course
  objectives are both competencies), #262 (CA MAP: top-level competencies only), #209 (course vs program competencies).
- The sheet "xTRA Benchmarking Classes + Properties", tabs *Competency Framework* and *Competency*, saved here as
  [`competency-framework-properties-2026-12-09.csv`](competency-framework-properties-2026-12-09.csv) and
  [`competency-properties-2026-12-09.csv`](competency-properties-2026-12-09.csv).
- xtra-cli: `README.md` (discovery's `Competency` label), `src/implementations/discover_rules.py`,
  `src/lib/mapping.py`, `src/lib/record.schema.json`.
