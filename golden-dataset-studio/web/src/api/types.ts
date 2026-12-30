// The JSON the Studio server returns (src/golden_datasets/server/routes_*.py). This file is the contract between
// the server and the tabs; change both sides together.

type ClassSlug = "course" | "learningprogram" | "credential" | "competencyframework";
export type RuleKind = "page" | "locator" | "property";
export type RuleStatus = "approved" | "needs work" | "in review";
export type Verdict = "correct" | "wrong" | "missing" | "question";
/** A row's verdict carried forward to the current rule version (review.py `_carry`). */
export type RowStateName = Verdict | "fixed" | "still-wrong" | "changed-since-correct";

export interface CatalogCard {
  /** the classes this catalog has none of ("Not a LearningProgram source" on the home page) */
  not_sources?: (ClassSlug)[];
  /** a research catalog (AI-drafted rules, no human review): only in the list of a viewer who opted in */
  engineer_only?: boolean;
  catalog: string; short: string; name: string; institution: string; platform: string; logo: string | null;
  pages: number | null; crawl: string | null; ruleset_version: number | null;
  rules_total: number; rules_approved: number; status: "ready" | "not imported" | "adding" | "failed";
  // while a catalog is being added from the picker: what it's doing ("copying", "indexing", "assets") or why it failed
  adding?: { step: string; done: number; total: number; error: string | null };
}

/** Generate rules: the prompt that has Claude Code write a new catalog's first ruleset from a template catalog. */
export interface FirstRulesPrompt {
  text: string; chars: number; tokens: number; template: string; template_name: string; root: string; studio_root?: string; warning?: string | null;
}

export type CrawlStatus = "complete" | "limit_reached" | "incomplete";
export interface CrawlRun { crawl: string; seed_url: string | null; finished_at: string | null; pages: number;
  /** pages the crawl tried and failed to fetch (crawl.json pages_failed): not added, they have no HTML */
  failed: number; status: CrawlStatus }
/** A catalog xtra-cli has crawled (Add a catalog): its latest crawl, and every crawl newest first. */
export interface CrawledCatalog extends CrawlRun {
  catalog: string; name: string; crawls: CrawlRun[]; added: boolean; adding: boolean;
}

export interface RulesetInfo {
  version: number; note: string | null; published_at: string | null; published_by: string | null;
  changed_rules: string[]; extraction: string | null;
}

/** One class in this catalog (the class menu, LearningProgram spec item 11). */
export interface ClassSummary {
  slug: ClassSlug; name: string; properties: number; noun: [string, string];
  ruleset_version: number | null; rules_total: number; rules_approved: number; records: number | null;
}

/** A catalog in one class. `extraction` is null when the class has no rules in this catalog yet. */
export interface CatalogDetail {
  catalog: string; short: string; name: string; institution: string; logo: string | null;
  crawl: string; crawl_started: string; pages: number; extraction: string; ruleset_version: number;
  extractions: { extraction: string; ruleset_version: number; parent_extraction: string | null }[];
  rulesets: RulesetInfo[]; authors: string[]; pane_css: string; root: string;
  cls?: ClassSlug; classes?: ClassSummary[];
}

export interface RuleSummary {
  rule_id: string; kind: RuleKind; version: number; title: string; subtitle: string;
  ctdl_property: string | null; property_label: string | null; locator: string | null;
  status: RuleStatus; reviewed: number; total: number; open_wrong: number; open_missing: number;
  questions: number; approved_by: string | null; approved_at: string | null; comments: number;
  rule_comments?: number;             // comments on the whole rule (sidebar)
  // property rules only (property-rules spec §4.8, §4.2, §4.4):
  required?: boolean;                 // in the Required group (Coded Notation, External Identifier, …)
  record_key?: boolean;               // External Identifier: the record key, tagged "record key"
  tier?: "required" | "phase1" | "phase2" | null;
  no_rule?: boolean;                  // rule_type none: no rule yet (Not started)
  list?: boolean;                     // `multiple`: several values per course, one line each
  path_shown?: string | null;         // "ceterms:creditValue → schema:minValue", or null for a top-level property
  parent_label?: string | null;       // "Credit Value" for a child, else null
  input?: string;                     // what the rule reads, in words: "the course record", "Credit Value's value"…
}

/** A rule group of the rule list: `id` is "page" | "locator" | "required" | "other" | "not-started" | "program";
 * `collapsed` starts it shut (Not started and Program page lines). The server sorts the rules; the list keeps that order. */
/** A rule group of the rule list. With All classes, `cls` says whose it is (the list puts a heading per class). */
export interface RuleGroup {
  id: string; kind: RuleKind; label: string; collapsed: boolean; rules: RuleSummary[]; approved: number;
  not_started?: number; cls?: ClassSlug;
}
export interface RulesResponse { extraction: string; ruleset_version: number; groups: RuleGroup[]; cls?: ClassSlug }

export interface RuleDetail extends RuleSummary {
  definition: Record<string, unknown>; what: string; how: string; why: string;
  examples: { input: string; output: string }[]; depends_on: string[]; content_hash: string;
  published_by: string | null; published_at: string | null; parent_version: number | null; versions: number[];
  fill: { rows: number; found: number }; signal_counts: Record<string, number>;
  settings: { content_root: string };
  /** a property rule's record locator, titled from its definition ("Whole page is one course", "Course blocks: …") */
  locator_title?: string | null;
}

/** A piece of the answer: `in` it (the default when missing) or `out` of it (sme-fixes §1). */
export type Polarity = "in" | "out";

/** `expected` of a verdict: the text Jared selected on the page (spec §9 highlight-to-annotate). */
export interface Expected {
  text: string; css_path: string | null; char_start: number | null; char_end: number | null;
  quote?: { prefix: string; exact: string; suffix: string } | null; located_by?: string; author?: string;
  /** A value in several pieces on the page: each piece, in page order (`text` is the `in` pieces joined by line
   * breaks; with only `out` pieces, the value found without them). */
  segments?: { text: string; css_path: string; char_start: number; char_end: number; polarity?: Polarity;
               quote?: { prefix: string; exact: string; suffix: string } }[];
  /** An object a reviewer added to a list-of-objects row (sme-fixes §5.2): its fields' words and places. */
  objects?: { fields: Record<string, ObjectField> }[];
}

/** One field of a list-of-objects value (Estimated Duration: description, timeRequired): its words and place. */
export interface ObjectField { text: string; css_path: string | null; char_start: number | null; char_end: number | null }
/** The text on the page a comment is about (sme-fixes §1). */
export interface Anchor { css_path: string; char_start: number; char_end: number; text: string }

/** What a note or a verdict made on a diff was compared with (Evals spec §4.2): xtra's extract output in a score,
 * or another ruleset version's value (Compare). `value`: the other side's value as it was shown. */
export type ComparedWith =
  | { kind: "extract"; score: string; value: string | null }
  | { kind: "ruleset"; ruleset: number; value: string | null };

export interface EventBrief {
  annotation_id: string; type: "verdict" | "comment" | "approve" | "reopen" | "reset"; verdict: Verdict | null;
  author: string; at: string; note: string | null; expected: Expected | null;
  rule_version_seen: number | null; value_seen: string | null; page_stem?: string | null; author_role?: string | null;
  compared_with?: ComparedWith | null; anchor?: Anchor | null;
  reasons?: string[];                 // "Why wrong?" flags on a ✕ (sme-fixes §6)
  /** a comment that sent its row to a role's review inbox (inbox.py) */
  sent_to?: "sme" | "engineer" | null;
  /** a comment Claude wrote in an AI run (author_role "ai", one-rule-runs §1.6): the run and the ruleset it is about */
  run_id?: string | null; ruleset_version?: number | null;
}

/** Evals §4.3: an expert confirmed the value (`human`: their verdict), or only an engineer did, waiting for an expert
 * (`checked`: the latest engineer's ✓, also the check an expert confirmed). */
export interface ReviewMarks {
  human_reviewed?: boolean; engineer_checked?: boolean; human?: EventBrief | null; checked?: EventBrief | null;
  /** the verdict Reset rule took back, on a row nobody has reviewed since (phase1-followups §4.1): a hint only */
  before_reset?: EventBrief | null;
}

/** One value of a list property's row (property-rules spec §4.4): its own verdict. `value_index` orders it. */
export interface RowItem {
  value_index: number; value: string; css_path: string | null; char_start: number | null; char_end: number | null;
  state: "correct" | "wrong" | "fixed" | null; verdict: EventBrief | null; human: boolean;
  /** a list of objects' item (sme-fixes §5): each field; `value` is the object as JSON */
  fields?: Record<string, ObjectField>;
  /** comments on this item, oldest first */
  comments?: EventBrief[];
  /** the id another rule generates for this item (a list rule reading this one with `generated_id`), by position */
  generated?: { label: string | null; value: string };
}

export interface Row extends ReviewMarks {
  key: string;                       // occurrence_key (property rules, locators) or page_stem (page rules)
  occurrence_key: string | null; record_external_identifier: string | null; page_stem: string; url: string; page_title: string | null;
  /** the record key was generated (`program-<name>`): the page prints none (issue #368) */
  key_generated?: boolean;
  /** the value's text; a list's items joined by line breaks; null for a property with no rule ("none") */
  value: string | null; status: "found" | "empty" | "no_match" | "none" | "absent";  // absent: the rule's claim (§6)
  /** a list property's items, one line each, and the items a reviewer marked missing (`expected.text`) */
  items?: RowItem[]; missing_items?: EventBrief[];
  css_path: string | null;           // document-root path of the value's element (null for constants)
  char_start: number | null; char_end: number | null;   // DOM textContent offsets in that element
  occurrence_css_path: string | null; context: string | null;   // "GEOG 222 - Cartography …" (or the page URL)
  state: RowStateName | null; verdict: EventBrief | null; reattached: boolean; comments: EventBrief[];
  signal_count: number;              // never shown as tags (spec §8); available for debugging only
  group: string | null;              // its group in the spread sample (strata.py), e.g. "51–67 words (percentile 21–41)"
}

/** How the rows without signals are spread (strata.py): what they are grouped by, and each group's size. */
export interface Spread { by: string; groups: { label: string; rows: number }[] }

export interface RowsResponse {
  rule_id: string; extraction: string; total: number; offset: number; rows: Row[];
  missing: EventBrief[];             // open "missing" verdicts of a locator / page rule
  spread: Spread;
  elapsed_ms: number;
}

export interface Overlay {
  blocks: { occurrence_key: string; css_path: string; n: number; record_external_identifier: string | null }[];
  marks: { css_path: string; char_start: number; char_end: number; detail: string }[];
}

export interface UnclassifiedPage { page_stem: string; url: string; title: string | null; detail: string }

/** A record in the Records list: its External Identifier, its name, on how many pages its values are. */
export interface CourseHit {
  record_external_identifier: string; occurrences: number; line: string | null; name?: string | null; pages?: number;
  annotated?: boolean; cls?: ClassSlug;
}
/** Where a record's External Identifier came from (the Rules tab's record-key card). */
export interface KeySource {
  identifier: string; rule_id: string | null; rule_label: string | null; from_code: boolean; generated: boolean;
  text: string | null; page_rule: string | null; url_pattern: string | null;
}
/** A value of a list property on a course (the Records tab): its text and where it is on the page. */
export interface CourseProperty extends ReviewMarks {
  /** who marked or commented on it: their verdict (correct · wrong) and note, and when (the "Annotated by" filter) */
  annotators?: Record<string, { kinds: string[]; at: string; role?: "sme" | "engineer" }>;
  rule_id: string; property_label: string | null; ctdl_property: string | null;
  /** the value (a list's items joined by line breaks); null for a property with no rule yet (status "none") */
  value: string | null;
  status: string; css_path: string | null; char_start: number | null; char_end: number | null;
  /** a list property: one line per item, each with its own verdict (as a Rules tab row's), and the items reviewers added */
  items?: RowItem[]; missing_items?: EventBrief[];
  state: RowStateName | null; verdict: EventBrief | null; comments: EventBrief[];
}
export interface CourseDetail {
  record_external_identifier: string; extraction: string;
  occurrences: { occurrence_key: string; page_stem: string; url: string; page_title: string | null;
                 locator_rule_id: string; css_path: string; properties: CourseProperty[] }[];
}

/** What the client posts to /annotations. The server fills id, time, catalog, crawl, versions and value_seen. */
export interface NewEvent {
  type: "verdict" | "comment" | "approve" | "reopen" | "reset";
  author: string;
  target: { kind: "match" | "occurrence" | "page" | "rule" | "ruleset"; rule_id: string | null;
            occurrence_key?: string | null; page_stem?: string | null;
            /** one item of a list property's row (value_index), not the whole row (property-rules spec §4.4) */
            item?: boolean; value_index?: number | null };
  verdict?: Verdict; expected?: Expected | null; note?: string | null; supersedes?: string | null;
  topic?: Topic;                      // comments on a whole rule or on the ruleset
  compared_with?: ComparedWith;       // a note or a verdict made on a diff (Evals, Compare)
  anchor?: Anchor;                    // a comment on a piece of text on the page
  extraction?: string;                // the extraction the target is in (default: the latest)
  reasons?: string[];                 // "Why wrong?" flags on a ✕ (sme-fixes §6): "not_on_page"
  sent_to?: "sme" | "engineer";       // a comment that sends its row to that role's review inbox
}

/** What a comment on a whole rule or on the ruleset is about (log.py TOPICS). */
export type Topic = "new-rule" | "approach" | "question-rule" | "other";
/** A comment on a whole rule or on the ruleset (routes_review.py `/discussion`). */
export interface TalkItem {
  annotation_id: string; author: string; at: string; note: string | null; topic: Topic | null;
  rule_id: string | null; rule_version_seen: number | null; ruleset_version_seen: number | null;
}
export interface Discussion { ruleset: TalkItem[]; rules: Record<string, TalkItem[]> }

// --- Compare (routes_compare.py, scorecard.py) -------------------------------------------------------
export interface DiffPart { op: "same" | "del" | "add"; text: string }
export interface BriefRow {
  key: string; record_external_identifier: string | null; page_stem: string; a_value: string | null; b_value: string | null;
  diff: DiffPart[]; css_path: string | null; char_start: number | null; char_end: number | null;
}
export interface AnnotatedRow extends BriefRow {
  verdict: "correct" | "wrong"; author: string; note: string | null; expected: string | null;
  outcome: "fixed" | "still wrong" | "newly wrong" | "unchanged"; annotation_id: string;
}
export interface SignalDelta { signal: string; a: number; b: number; lost: BriefRow[]; gained: BriefRow[] }
export interface RuleCard {
  rule_id: string; kind: RuleKind; ctdl_property: string | null; property_label: string | null;
  title: string; subtitle: string; a_version: number | null; b_version: number | null; why: string;
  annotated: { rows: number; fixed: number; still_wrong: number; newly_wrong: number; unchanged: number };
  annotated_rows: AnnotatedRow[];
  values: { changed: number; total: number; new: number; vanished: number };
  signals: SignalDelta[]; sample: BriefRow[]; new_rows: BriefRow[]; vanished_rows: BriefRow[]; verdict: string;
}
export interface CompareResponse {
  a: number; b: number; a_extraction: string; b_extraction: string;
  versions: { version: number; extraction: string; note: string | null }[];
  changed_rules: { rule_id: string; title: string; subtitle: string; kind: RuleKind; ctdl_property: string | null;
                   a_version: number | null; b_version: number | null; records_changed: number }[];
  records_changed: number;
  totals: { fixed: number; still_wrong: number; newly_wrong: number; unchanged: number };
  rules: RuleCard[]; elapsed_ms: number;
}

// --- Prompt (routes_prompt.py; W6) -------------------------------------------------------------------
export type PromptTarget = "local" | "azure";
export interface PromptResponse {
  scope: { rule: string | null; needs_work: boolean };
  text: string; chars: number; tokens: number; page_refs: number; rules: string[]; annotations: number;
  target: PromptTarget;
  root: string;                       // the root the prompt points Claude at
  studio_root?: string;               // the root this Studio serves
  warning?: string | null;            // e.g. the branch Claude installs the CLI from has unpushed commits
}

// --- Golden datasets (routes_golden.py; Evals spec §6.6) ------------------------------------------------
/** A golden dataset version's latest xtra score against the latest extract output. */
export interface GoldenScore {
  id: string; status: "done" | "running"; basis?: "human" | "rule"; rate?: number | null; values?: number; match?: number;
  output?: string; finished_at?: string | null;
}
export type GoldenTree = "rule-matched" | "human-reviewed";
/** One golden dataset version (ruleset-vN): its columns (CTDL terms without ceterms:), values and where it's written. */
export interface GoldenVersion {
  id: string; ruleset_version: number; latest: boolean; columns: string[]; values: number; human: number;
  published_at: string | null; created_at: string | null; published_by: string | null; extraction: string | null;
  score: GoldenScore | null;
  where: { root: string; version: string; trees: Record<GoldenTree, { prefix: string; pages: number | null }>;
           latest: string | null; studio: string };
}
/** The golden dataset as it is now (property-rules spec §4.16): only the values an expert reviewed, by property. */
export interface GoldenNow {
  by_property: { property: string; rule_id: string; path_shown: string | null; human: number }[]; human: number;
}
export interface GoldenResponse {
  catalog: string; crawl: string; versions: GoldenVersion[]; latest_output: string | null; running: string | null;
  golden: GoldenNow;
}
/** What approving a rule publishes (the approve confirmation). `publishes` false: approved without writing files.
 * `path_shown` is the property's path with arrows; `xtra_extracts` false: xtra's latest output doesn't emit it yet. */
export interface ApprovePreview {
  publishes: boolean; rule_id: string; property?: string; column?: string | null; golden?: string;
  ruleset_version?: number; creates?: boolean; now?: string[]; after?: string[]; where?: string;
  values?: number; human?: number; rule?: number; path_shown?: string | null; xtra_extracts?: boolean | null;
}
/** What Reset rule would clear and keep (phase1-followups §4.3): the Reset rule dialog's numbers. */
export interface ResetPreview {
  rule_id: string; property: string | null;
  counts: { correct: number; answered: number }; by_author: Record<string, number>;
  kept: { wrong_no_answer: number; questions: number; comments: number };
  approval: { by: string | null; at: string | null } | null;
  column: { column: string | null; golden: string } | null;
}
/** The approve's answer: what it published (a column's rule) and the score it started. */
export interface AnnotateResponse {
  event: unknown; rule: RuleSummary | null; elapsed_ms: number;
  published?: { written?: boolean; publication?: string; created?: boolean; column?: string | null; columns?: string[];
                files?: number; property?: string; error?: string } | null;
  score?: { id: string; status: string; golden: string } | null;
}

export interface GoldenFileText { text: string; stem?: string; path?: string; records?: number; bytes?: number; truncated?: boolean;
                                  truncated_page_stems?: boolean }
export interface GoldenLineage { columns: string[]; total: number; matched: number; offset: number; rows: unknown[][] }

// --- Sample drawer (facets.py): strata histograms and sample orders; /rows and /compare/records return them ---
export type SampleOrder = "review" | "auto" | "shuffle";
export interface StratumHist {
  id: string; label: string; help: string;
  uniform: boolean;                   // every row in one bucket: set aside
  spread: number;                     // how evenly the rows split over the buckets, 0–1
  buckets: { id: string; count: number; on: boolean }[];   // count: rows in the list (this stratum's own filter left out)
}
export interface SampleInfo {
  order: SampleOrder; seed: number; total: number; listed: number;
  histograms: StratumHist[];
  cross: string[];                    // Autostratify: the strata crossed
  cells: { buckets: Record<string, string>; rows: number }[];   // their combinations, rarest first
  cell_count?: number;
  tag_dims: string[];
  elsewhere?: number;                 // Rules tab: unreviewed rows whose record was reviewed in another rule
  prior?: boolean;                    // …and they come first
}
export interface StrataTag { dim: string; label: string; bucket: string }
/** {dimension: [bucket, …]}: buckets of one dimension are ORed, dimensions ANDed. */
export type FacetFilter = Record<string, string[]>;
export const filterParams = (f: FacetFilter): string[] =>
  Object.entries(f).flatMap(([d, bs]) => bs.map((b) => `${d}:${b}`));

/** `/compare/records`: every changed record without a verdict, a page at a time (routes_compare.py). */
export interface CompareRecords {
  total: number;                      // records in the list (after the strata filters)
  all: number;                        // records before filtering
  offset: number; limit: number;
  records: (BriefRow & { rule_id: string; tags: StrataTag[] })[];
  sample: SampleInfo;
}

// --- Evals (docs/qrspi/evals): extract outputs and scores against a golden dataset ----------------------------
/** A golden unit's outcome, and `extra`: a candidate with no golden partner (sme-fixes spec §8). Scores from before
 * sme-fixes have no unsure or extra. */
export type ScoreOutcome = "missing" | "wrong" | "partial" | "unsure" | "match" | "extra";
export type ScoreBasis = "human" | "rule";        // the human-reviewed values only; every rule-matched value
/** The four golden outcomes every score has; unsure and extra since sme-fixes. */
export type OutcomeTally = Record<"missing" | "wrong" | "partial" | "match", number> & Partial<Record<"unsure" | "extra", number>>;
export interface OutcomeCounts {
  values: number; missing: number; wrong: number; partial: number; match: number; unsure?: number; extra?: number;
  /** candidates: match + partial + wrong + extra; found = match ÷ values; right = match ÷ extracted */
  extracted?: number; found?: number | null; right?: number | null;
  /** courses, and those whose every unit here matched; `list` when a course has several units or an object */
  courses?: number; courses_exact?: number; list?: boolean;
}

/** The home page's catalogs table (Evals spec §6.1, §6.2; property-rules spec §4.9): one column per property, in order,
 * and per catalog with rules each column's status and fraction, and the exact matches of xtra's latest extract output
 * against the latest golden dataset, on one basis (null: not scored yet). */
export type ColumnStatus = "published" | "in review" | "needs work";
export interface ColumnSummary {
  status: ColumnStatus; ruleset: number | null;
  /** the column's values in the latest golden dataset (`human` an expert reviewed, `rule` its approved rule labels) of
   * the values its rule `found` in the latest extraction */
  human: number; rule: number; found: number;
  /** the values whose current verdict is an engineer's, and an AI's (correct or wrong): the Engineer and AI sub-tabs */
  engineer?: number; ai?: number;
  /** the records the rule ran on, found or empty: the Engineer and AI sub-tabs' denominator (verdicts on empty values
   * count too) */
  records?: number;
  /** the property has no rule in this catalog yet: its cell shows "—" */
  no_rule?: boolean;
}
export interface CatalogSummary {
  columns: Record<string, ColumnSummary>;
  /** the properties with a rule in this catalog, of `properties` */
  coverage: number;
  /** not counted yet: the server is on it (home_table.py); ask again */
  pending?: boolean;
  score: { id: string; golden: string; output: string; output_at: string | null; values: number;
    outcomes: OutcomeTally; by_column: Record<string, OutcomeCounts>; implied: string[] } | null;
  error?: string;
}
export interface CatalogsSummary {
  basis: ScoreBasis;
  /** the column keys in order: the CTDL path without prefixes ("creditValue>minValue"), or the label of a property with
   * no CTDL term ("Learning Type") */
  columns: string[];
  /** a column's header text: "creditValue → minValue", "Learning Type" */
  labels: Record<string, string>;
  /** the Required columns (bold in the home table) */
  required: string[];
  /** the class these columns are of */
  cls?: ClassSlug;
  /** column → its tier: Required, Phase 1, Phase 2 (folded on the home page) */
  tiers?: Record<string, "required" | "phase1" | "phase2">;
  properties: number;
  catalogs: Record<string, CatalogSummary>;
}
/** `/catalogs-summary/head`: the table's columns without stats, and the catalogs that have a row of stats */
export interface CatalogsSummaryHead extends Omit<CatalogsSummary, "catalogs"> {
  names: string[];
}
export interface ExtractOutput {
  id: string; path: string; report_etag: string; last_modified: string; run_id: string | null;
  discovery_run_id: string | null; only_golden_sample: boolean | null; records: number; records_written: number | null;
  records_mismatch: boolean; copy?: string; seen_at?: string;
}
export interface ScoreBrief {
  id: string; status: ScoreStatus; golden: string; output: string; created_at: string; error: string | null;
  human_rate: number | null; rule_rate: number | null; human_values: number | null; rule_values: number | null;
  human_outcomes: Partial<Record<ScoreOutcome, number>> | null; rule_outcomes: Partial<Record<ScoreOutcome, number>> | null;
  human_found?: number | null; rule_found?: number | null; human_right?: number | null; rule_right?: number | null;
  golden_kind: "version" | "human-reviewed" | "draft"; golden_as_of: string | null; finished_at: string | null;
  slot_names: boolean | null;
}
/** A golden dataset Evals can score against with Rule-matched: a published version, or a draft (an extraction). */
export interface GoldenChoice {
  id: string; kind: "version" | "draft"; ruleset_version: number; published_at: string | null; latest: boolean;
}
export type ScoreStatus = "running" | "done" | "failed" | "interrupted";
export interface ExtractOutputs {
  outputs: (ExtractOutput & { scores: ScoreBrief[] })[]; latest_golden: string | null; goldens: GoldenChoice[];
  error: string | null; running: string | null;
}
export interface ScoreResult {
  values: number; exact_match_rate: number | null; outcomes: Partial<Record<ScoreOutcome, number>>;
  found?: number | null; right?: number | null; extracted?: number; entities_exact?: number | null;
  by_column: Record<string, OutcomeCounts>; implied: Record<string, number>; pages_scored: number;
  pages_skipped: number; pages_out_of_scope: number; malformed: number; left_out: { stem: string; why: string }[];
  /** xtra's own numbers over every column of the golden tree, not only the ones its extract output emits */
  xtra?: { values: number; exact_match_rate: number | null };
}
export interface ScoreDoc {
  id: string; status: ScoreStatus; created_at: string; finished_at: string | null; by: string; reason: string;
  error: string | null;
  golden: { id: string; kind: "version" | "human-reviewed" | "draft"; from: string; as_of: string; sha256: string;
            values?: Record<ScoreBasis, number> };
  output: ExtractOutput; slot_names: boolean | null; scorer: { xtra_cli_commit: string | null }; commands: string[];
  columns: string[]; results: Partial<Record<ScoreBasis, ScoreResult | null>>;
  /** the columns the golden dataset has that xtra's extract output doesn't emit under the same path (P10) */
  not_scored?: string[];
  /** the candidates per column in the extract output (0: it claims "not on the page"), and the columns xtra's extract
   * writes at all (sme-fixes) */
  candidates?: Record<string, number>; xtra_extracts?: string[];
}
export interface ScoreRow {
  key: string; basis: ScoreBasis; column: string; ctdl_property: string; property: string | null;
  golden_record_id: string | null; page_stem: string; entity: number; outcome: ScoreOutcome; similarity: number | null;
  golden_value: string | null; extracted_value: string | null; source_url: string | null;
  golden_css_path: string | null; golden_char_start: number | null; golden_char_end: number | null;
  approval: string | null; approved_by: string | null; approved_at: string | null; subject: string | null;
  /** its Studio match, through the golden dataset's lineage: where a note or a verdict on it goes */
  rule_id: string | null; occurrence_key: string | null; value_index: number | null;
  /** value · object · absent; the object fields that differ; why it isn't a match (none on scores before sme-fixes) */
  unit?: "value" | "object" | "absent" | null; field?: string | null; reason?: string | null;
}
/** "Where it's wrong" (sme-fixes spec §8.4): units that aren't a match, grouped by outcome × field × a key. */
export type WrongKey = "auto" | "label" | "shape" | "diff" | "subject";
export interface WrongTarget { golden_record_id: string | null; rule_id: string | null; occurrence_key: string | null }
export interface WrongGroup {
  outcome: ScoreOutcome; field: string | null; column: string; by: string; key: string; reason: string | null;
  units: number; courses: number;
  example: WrongTarget & { row: string | null; golden_value: string | null; extracted_value: string | null };
  targets: WrongTarget[];
}
export interface WrongGroups { basis: ScoreBasis; column: string | null; key: WrongKey; groups: WrongGroup[] }
export interface ScoreValues {
  basis: ScoreBasis; result: ScoreResult | null; total: OutcomeCounts; columns: (OutcomeCounts & { column: string })[];
  outcomes: OutcomeCounts; groups: (OutcomeCounts & { name: string })[] | null;
  rows: { total: number; offset: number; page: number; items: ScoreRow[] };
}
/** `/match`: one property rule's row on one occurrence, with its verdict and comments (what a diff's actions act on). */
export interface MatchRow extends ReviewMarks {
  rule_id: string; kind: RuleKind; ctdl_property: string | null; property_label: string | null; extraction: string;
  key: string; occurrence_key: string; record_external_identifier: string | null; page_stem: string; value: string | null; status: string;
  css_path: string | null; char_start: number | null; char_end: number | null;
  state: RowStateName | null; verdict: EventBrief | null; comments: EventBrief[];
}

/** One outcome count of a score line (`GET /api/score-history`): values and each outcome, exact and partial apart. */
export interface ScoreNumbers {
  values: number; match: number; partial: number; unsure: number; wrong: number; missing: number; extra?: number;
  exact: number | null; partial_share: number | null; meets_target?: boolean;
}
/** One score of one property in one catalog (a line of `scores/<class>/<property>/<catalog>.jsonl`). */
export interface ScoreLine {
  at: string; extract_run: string; golden_version: string; golden_kind?: string;
  trigger: "golden-published" | "new-output" | "manual" | string; score: string;
  scored_with: { xtra_cli_version: string | null; xtra_cli_commit: string | null } | null;
  golden: ScoreNumbers | null; silver: ScoreNumbers | null;
}
export interface ScoreHistory {
  cls: ClassSlug; target: number;
  /** the class's properties in the Rules tab's order */
  properties: { column: string; label: string; term: string | null; tier: "required" | "phase1" | "phase2" }[];
  /** the catalogs (folders) with the class's rules */
  catalogs: string[];
  /** catalog → column → its last scores, oldest first */
  history: Record<string, Record<string, ScoreLine[]>>;
}

/** Findings, property status and discussion (learning-programs Phase 6). */
export type PropertyStatusName = "needs review" | "done";
export interface PropertyStatus {
  status: PropertyStatusName; by: string; role: string | null; at: string;
  history: { status: PropertyStatusName; by: string; role: string | null; at: string }[];
}
export type FindingOutcome = "partial" | "wrong" | "missing";
/** a Where-it's-wrong group a finding covers (catalog: its short name) */
export interface FindingLink { catalog: string; outcome: string; field: string | null; by: string; key: string; group_by: string }
export interface Finding {
  id: string; code: string; title: string; kind: "mismatch" | "missing";
  whose: "silver" | "extractor" | "baseline" | "normalization" | null;
  cause?: string | null; fix?: string | null; assessment?: string | null; state: "open" | "fixed";
  links: FindingLink[];
  /** the running notes' counts (golden, silver), until the finding is linked to groups */
  counts?: Partial<Record<FindingOutcome, [number, number] | null>> | null; catalogs?: string | null; source?: string;
  at: string; author: string; created: { at: string; by: string };
}
export interface FindingX extends Finding {
  /** its linked groups' units in each catalog's latest score */
  live: { counts: Record<FindingOutcome, [number, number] | null>;
          rows: { catalog: string; outcome: string; by: string; key: string; golden: number; silver: number }[] } | null;
  comments: number;
}
export interface PropertyReview {
  cls: ClassSlug; column: string; status: PropertyStatus | null; findings: FindingX[];
  /** thread key ("finding:<id>", "group:<catalog>|<outcome>|<field>|<by>|<key>") → its comments */
  threads: Record<string, number>;
}
export type ThreadTarget = { kind: "finding"; id: string }
  | { kind: "group"; catalog: string; outcome: string; field?: string | null; by: string; key: string };
export interface ThreadComment { annotation_id: string; type: "comment"; at: string; author: string; note: string; target: ThreadTarget }

