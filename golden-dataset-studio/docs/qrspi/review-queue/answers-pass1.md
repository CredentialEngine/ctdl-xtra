# Answers, pass 1 (owner, 2026-12-18, voice)

| Question | Answer |
|---|---|
| 1. Name | **Review inbox.** The inbox can behave like a queue (work through it item by item). |
| 2. One item | One row of one rule. Agreed. |
| 4. AI verdict shown? | **Not blind.** Show the AI reviewer's verdict from the start; the owner accepts the anchoring bias. |
| 5. Stratification and order | Agreed: stratified build (property, catalog, verdict) with a seed, one shuffled order. |
| 7. UI | Minimal UI agreed: a link opens a slim bar over the Rules tab, plus an items panel. No new tab. |
| 13. Telemetry | Read-only in this work. Agreed. |
| Others (3, 6, 8-12, 14) | Not answered: research works from the defaults, adjusted for the answers above. |

Consequences for research:

- Everywhere: "review list" becomes **review inbox** (UI, CLI, API, file names).
- Question 4: the reason box shows the AI reviewer's verdict and reason up front. The first inbox no longer
  measures independent human-vs-AI agreement; it settles the 4 unsure items and gets a person's check of the 36.
- Question 5's sub-question (unsure items shuffled in, so the reviewer can't tell which the AI found hard) loses its
  reason once the verdict is shown. Research revisits: unsure items first may now be the better default.
- Question 14: the first inbox is all 40, verdicts shown, shuffled once, SME role.
