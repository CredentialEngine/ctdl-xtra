# Legacy xTRA LLM knowledge retained

Source: `ctdl-xtra-xtra-backup.zip`, commit
`dd9d7bd2c0995d780b337717482cb05a06d849fc` (2026-11-25).
The TypeScript files and tests here are reference copies from that snapshot.
They are not part of the Python runtime, not a second CLI, and are not expected
to compile independently of the former server. Their paths retain their original
relative layout to ease future migration.

| Legacy capability | Current treatment |
| --- | --- |
| `detectPageType`, `detectCatalogueType`, `determinePresenceOfEntity` | Adapted into OpenAI discovery over saved HTML, mapping to existing labels and recording detail/link/category/other shape. |
| `extractEntityData`, `extractAndVerifyEntityData` | Adapted into strict property readings, exact evidence checks, bounded correction retries, and additional opt-in entity classes. |
| `catalogueTypes` definitions | Course/prerequisite/credit, learning program, credential and competency instructions adapted; original complete definitions, examples and enums retained here. |
| `detectMultipleCourses`, `detectChunkSplitRegexp`, `splitChunks` | Retained for reference. Course extraction uses current CLI's occurrence segmentation and IDs instead of executing model-generated regexes. Unmapped multiple-course layouts may still require better occurrence detection. |
| `detectUrlRegexp`, `detectPagination`, `detectPageCount`, `exploreAdditionalPages` | Retained for reference only. No legacy live navigation or crawling is invoked; the existing crawler is the sole owner of acquisition. |
| `LLMProviderApi`, `openaiAdapter`, `models`, `pricing`, `jsonSchema`, legacy provider tests | Retained for reference; active Python adapter calls OpenAI directly, with no server/database/queue dependency. |
| `runEntityExtraction`, agentic prompts and entity test suites | Retained for reference; the CLI's stage writer, source selection, and per-property reports remain authoritative. |

Not all former fields have a direct property-level contract in this CLI.
Legacy noncredit and CEU fields, inferred credit-unit enum, credential type,
competency category and framework relationships, additional-page exploration,
model-assisted chunking, and cost accounting are retained in original source but not
emitted as new properties. The current CLI's printed-unit and single/range
credit conventions take precedence. Competency framework names can be read via
`ceasn:CompetencyFramework`, but framework relationships are not created.
Further work should establish CTDL mappings/identity rules and explicit output
contracts before activating those fields. This is an incremental integration,
not a full replacement for the legacy application.

The follow-up migration separates deterministic/OpenAI-assisted HTML cleaning,
offline image rendering and deterministic/OpenAI Markdown conversion into
independent timestamped commands. OpenAI discovery and extraction can consume
the saved Markdown or PNG while retaining HTML as the evidence source.
See [remaining capabilities](REMAINING-CAPABILITIES.md) for the expanded,
numbered migration decision inventory. `browser.ts` and its simplification
fixture have been retained verbatim for reference.
