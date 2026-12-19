# Remaining legacy xTRA capabilities: migration choices

Comparison baseline: `ctdl-xtra-xtra-backup.zip` (commit
`dd9d7bd2c0995d780b337717482cb05a06d849fc`) against this updated `xtra-cli`.
The following is a decision inventory, not a plan to change the crawler.
Source paths below refer to the backup. Some features are partly adapted,
others belong to the old application rather than discovery/extraction.

## Already adapted in this update

- `server/src/extraction/browser.ts`: `simplifyHtml` / `simplifiedMarkdown`
  supplied deterministic simplification and a recipe `contentSelector` before
  LLM operations. The new cleaner removes site furniture deterministically or
  with model-selected deletion IDs, supports a strict selector, and keeps
  structural HTML and source evidence. The original browser source and its
  `server/tests/browser.test.ts` fixture are preserved in this archive.
- The earlier migration adapted `detectPageType`, `detectCatalogueType`,
  entity-presence reasoning, `extractEntityData`, and verification/retries to
  the current CLI's discovery labels and per-property readers; not exact
  one-for-one behavioral ports.

## Independent stage refactor

`catalog clean`, `catalog image`, and `catalog markdown` are now independent
commands. They write timestamped runs and preserve HTML evidence. OpenAI
image-to-Markdown and Markdown/PNG-assisted discovery/extraction are now
available. IDs 1 and 8 are therefore substantially adapted; the original
Turndown/attribute-stripping behavior and live screenshot capture are not
exact ports. The other IDs below remain as migration choices, not completed
features. All future processing should use explicit commands or strategies
with a manifest and a new output run ID rather than hidden preprocessing.

## Candidates within the requested discovery/extraction scope

| ID | Legacy behavior and source | Remaining difference / decision |
| --- | --- | --- |
| 1 | HTML-to-Markdown using Turndown (`browser.ts`, `simplifiedMarkdown`, `toMarkdown`). Removes attributes except href, head, footer, empty iframes and redundant div wrappers. | Adapted: standalone `catalog markdown` with deterministic Markdownify or OpenAI. The HTML evidence remains intact; legacy blanket attribute stripping is intentionally not copied. |
| 2 | Multi-course chunking (`splitChunks.ts`, `detectMultipleCourses.ts`, `detectChunkSplitRegexp.ts`). For course pages over 1,000 tokens, asks if multiple courses exist, generates a lookahead regex, estimates course count, discards leading junk before first title, checks counts and retries up to 10 times. | Current course occurrence boundaries are deterministic. Add a bounded, validated model segmentation fallback on saved pages, preferably block IDs/spans rather than executing unconstrained generated regex. |
| 3 | Explicit noncredit and CEU fields plus inferred credit-unit enum (`common/catalogueTypes.ts`, `extractEntityData.ts`, `processCourseField`). | Current credit semantics use existing numeric min/max/value and printed units; need CTDL mapping decisions for CEUs/noncredit and inferred enum. Legacy single credit went in max; do not change the established CLI value contract silently. |
| 4 | Credential award classification (`common/catalogueTypes.ts` credentials schema). | Credential name/description/language/URL are supported, but the legacy credential type enum is not emitted as a mapped CTDL class/type. |
| 5 | Competency hierarchy/category (`common/catalogueTypes.ts` competencies schema). | Competency text, language and framework names are available; category (outcomes/course_objectives/unknown), relationships and stable cross-page framework identities are not emitted. |
| 6 | Full entity structured extraction and field-specific postprocessing (`extractEntityData.ts`, `processEntity`). | Current command extracts one property at a time; whole-entity consistency across properties, the legacy trimming/empty-field processing and model-specific sampling are not exact ports. Consider a reusable verified entity cache under extraction runs. |
| 7 | Presence gate and field-level inclusion diagnostics (`runEntityExtraction.ts`, `determinePresenceOfEntity.ts`, `extractAndVerifyEntityData.ts`). | Discovery and exact evidence/retries already approximate this; legacy had per-type presence prompts, normalized inclusion per field and optional sentence-level matching. Can add explicit diagnostics without weakening exact evidence. |
| 8 | Screenshot-assisted classification/extraction (`llm/index.ts` `userPageMessage`, `detectPageType.ts`, `detectCatalogueType.ts`, `detectChunkSplitRegexp.ts`, `workers/fetchPage.ts`). | Adapted: standalone `catalog image` renders saved HTML offline; OpenAI discovery and extraction accept its PNG, and `catalog markdown --with-openai` transcribes it. No live screenshot capture or model-assisted chunking. |
| 9 | Token usage and pricing (`server/src/llm/LLMProviderApi.ts`, `pricing.ts`, `data/extractions.ts`). | Current transport retries and records model/version; no per-request input/output token and estimated cost reports. Add local/Azure run-level usage records, no old DB needed. |
| 10 | Provider abstraction and model settings (`LLMProviderApi.ts`, `openaiAdapter.ts`, `anthropicAdapter.ts`, `common/modelMetadata.ts`). | OpenAI is the only integrated LLM strategy; support for Anthropic, provider-specific model routing/settings remains optional. |
| 11 | Embedding-based similarity evaluation (`server/src/embedding.ts`, `server/tests/extractions/credentials/embeddings.test.ts`, `server/tests/assertions.ts`). | Legacy demonstrates semantic similarity for tests, not established production entity deduplication. Optional scoring/evaluation strategy; do not infer that it was a deduplication feature. |
| 12 | Resume and targeted retry (`server/src/extraction/resumeExtraction.ts`, `retryFailedItems.ts`, `workers/extractData.ts`). | Current CLI can re-run property extraction, but legacy server resumes cancelled/stale jobs and queues failed items. A timestamped failed-page manifest and resume command would be a CLI-native adaptation. |

## Acquisition/recipe features: intentionally left out of the current scope

The following are in the backup; existing xtra-cli crawling remains the owner
of acquisition, including its own retry and navigation logic. Do not introduce
another crawler to port these. If useful, some can instead be redesigned as
analysis-only reports over the existing saved URLs and HTML.

| ID | Legacy behavior and source | Scope consideration |
| --- | --- | --- |
| 13 | LLM URL pattern detection (`detectUrlRegexp.ts`), page count (`detectPageCount.ts`), pagination (`detectPagination.ts`), additional-page exploration (`exploreAdditionalPages.ts`). | Could infer catalog URL shapes and pagination evidence offline; do not follow links. |
| 14 | Recipe configuration detection (`recursivelyDetectConfiguration.ts`, `submitRecipeDetection.ts`), agentic staged workflow with validation and test extraction (`agentic/prompts.ts`, `recipeStages.ts`, `testExtraction.ts`, `verifyRecipeLinks.ts`). | Old server orchestrated live exploration. An offline, reviewable saved-crawl recipe suggestion could be designed separately. |
| 15 | Dynamic click-discovery and Coursedog pagination-button-to-link rewriting (`dynamicLinkDiscovery.ts`, `browser.ts`); vendor API probing and direct API extraction (`vendor-probes/coursedog.ts`, `services/coursedog.ts`). | Acquisition-specific; do not port into current stages. Existing crawler behavior should remain unchanged. |
| 16 | Old web application/datasets, CSV, job tracking, database, queues, authentication, notifications and UI (`data/`, `workers/`, `routers/`, `jobWatching/`, `client/`). | Different application contracts; not necessary for the requested CLI integration. Some corresponding CLI functionality may already exist independently. |

## Suggested next choices (not implemented)

- 2: chunking/occurrence fallback to improve multi-course layouts.
- 9: token/cost accounting before running the LLM on large crawls.
- 3–5: explicit CTDL mappings to recover remaining legacy data fields.

An additional *new* enhancement (not a confirmed backup feature) would learn
cross-page repeated DOM blocks per crawl, with safeguards for repeated
educational content. The current cleaner recognizes site furniture per page;
it does not claim to learn site-wide templates from multiple pages.
