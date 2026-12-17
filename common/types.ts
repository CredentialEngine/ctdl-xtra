import { toTitleCase } from "./utils";

export enum CatalogueType {
  COURSES = "COURSES",
  LEARNING_PROGRAMS = "LEARNING_PROGRAMS",
  COMPETENCIES = "COMPETENCIES",
  CREDENTIALS = "CREDENTIALS",
}

export enum PageType {
  DETAIL = "DETAIL",
  CATEGORY_LINKS = "CATEGORY_LINKS",
  DETAIL_LINKS = "DETAIL_LINKS",
  API_REQUEST = "API_REQUEST",
  EXPLORATORY = "EXPLORATORY",
}

export enum ApiProvider {
  Coursedog = "Coursedog",
}

export enum UrlPatternType {
  page_num = "page_num",
  offset = "offset",
}

export enum AgenticRecipeStage {
  ASSESS_USABILITY = "ASSESS_USABILITY",
  MAP_STRUCTURE = "MAP_STRUCTURE",
  WRITE_CONFIGURATION = "WRITE_CONFIGURATION",
  VERIFY_RECIPE = "VERIFY_RECIPE",
}

export const AGENTIC_RECIPE_STAGES: AgenticRecipeStage[] = [
  AgenticRecipeStage.ASSESS_USABILITY,
  AgenticRecipeStage.MAP_STRUCTURE,
  AgenticRecipeStage.WRITE_CONFIGURATION,
  AgenticRecipeStage.VERIFY_RECIPE,
];

export function isAgenticRecipeStage(
  value: unknown
): value is AgenticRecipeStage {
  return (
    typeof value === "string" &&
    (AGENTIC_RECIPE_STAGES as string[]).includes(value)
  );
}

export interface PaginationConfiguration {
  urlPatternType: UrlPatternType;
  urlPattern: string;
  totalPages: number;
  startPage?: number;
}

/** Ordered actions after navigation; extend the union for new step kinds. */
export type PageSetupStep =
  | { type: "click"; selector: string }
  | { type: "wait"; seconds: number };

export interface PageSetupConfig {
  enabled: boolean;
  steps: PageSetupStep[];
}

export interface AgenticCrawlConfiguration {
  enabled: boolean;
  extraInstructions?: string;
  maxTurns?: number;
  maxBudgetUsd?: number;
  /** Optional prompt fragment; may also be set by agentic recipe configuration. */
  agenticHints?: string;
}

export function isAgenticCrawlEnabled(
  configuration: RecipeConfiguration | null | undefined
): boolean {
  return configuration?.agenticCrawl?.enabled === true;
}

export interface RecipeConfiguration<
  ConfigType extends ApiProvider = ApiProvider,
> {
  pageType: PageType;
  agenticCrawl?: AgenticCrawlConfiguration;
  linkRegexp?: string;
  clickSelector?: string;
  clickOptions?: ClickDiscoveryOptions;
  pagination?: PaginationConfiguration;
  links?: RecipeConfiguration;
  apiProvider?: ApiProvider;
  apiConfig?: ApiConfig[ConfigType];
  pageLoadWaitTime?: number;
  contentSelector?: string;
  pageSetup?: PageSetupConfig;

  /**
   * When true, the links gathered from the page
   * will be the sub-segment that exactly matches the link pattern.
   *
   * So for example, if the link pattern is course\/([A-Za-z0-9]+)
   * and the URL is /2025-2026/course/acb then the page enqueued
   * will be /course/acb instead of /2025-2026/course/acb which
   * is the default behavior without this flag.
   *
   * This is needed when catalogues use links that are not
   * correctly resolved by the NodeJS URL class.
   *
   * For example, The Antelope Valley College uses links such as
   * 2025-2026/course/acb in its courses index page but the
   * catalogue index page already contains the 2025-2026 segment
   * segment leading to URLs being formed to /2025-2026/2025-2026/course/acb
   * instead of /2025-2026/course/acb.
   *
   * For some reason browsers handle this correctly but NodeJS URL
   * keeps the duplicate segment.
   *
   */
  exactLinkPatternMatch?: boolean;
}

export type ApiConfig = {
  [ApiProvider.Coursedog]: {
    schoolId: string;
    catalogIds: string[];
  };
};

export enum LogLevel {
  INFO = "INFO",
  ERROR = "ERROR",
}

export enum Provider {
  OpenAI = "openai",
  Anthropic = "anthropic",
}

export enum ProviderModel {
  Gpt4o = "gpt-4o",
  Gpt41 = "gpt-4.1",
  O3Mini = "o3-mini",
  O4Mini = "o4-mini",
  Gpt5 = "gpt-5",
  Gpt5Nano = "gpt-5-nano",
  Gpt54 = "gpt-5.4",
  Gpt54Mini = "gpt-5.4-mini",
  Gpt54Nano = "gpt-5.4-nano",
  Gpt6Astra = "gpt-6-astra",
  Gpt61Sol = "gpt-6.1-sol",
  Gpt6Luna = "gpt-6-luna",
  ClaudeHaiku45 = "claude-haiku-4-5",
  ClaudeHaiku55 = "claude-haiku-5-5",
  ClaudeSonnet5 = "claude-sonnet-5",
  ClaudeSonnet55 = "claude-sonnet-5-5",
  ClaudeOpus5 = "claude-opus-5",
  ClaudeOpus55 = "claude-opus-5-5",
  ClaudeFable51 = "claude-fable-5-1",
}

export enum ExtractionStatus {
  WAITING = "WAITING",
  IN_PROGRESS = "IN_PROGRESS",
  COMPLETE = "COMPLETE",
  STALE = "STALE",
  CANCELLED = "CANCELLED",
}

export enum PageStatus {
  WAITING = "WAITING",
  IN_PROGRESS = "IN_PROGRESS",
  DOWNLOADED = "DOWNLOADED",
  SUCCESS = "SUCCESS",
  EXTRACTED_NO_DATA = "EXTRACTED_NO_DATA",
  ERROR = "ERROR",
}

export const UIPageStatus: { value: PageStatus; label: string }[] = (
  Object.values(PageStatus) as PageStatus[]
).map((value) => ({
  value,
  label: toTitleCase(String(value).replace(/_/g, " ")),
}));

export enum RecipeDetectionStatus {
  WAITING = "WAITING",
  IN_PROGRESS = "IN_PROGRESS",
  SUCCESS = "SUCCESS",
  ERROR = "ERROR",
}

export enum Step {
  FETCH_ROOT = "FETCH_ROOT",
  FETCH_PAGINATED = "FETCH_PAGINATED",
  FETCH_LINKS = "FETCH_LINKS",
  FETCH_VIA_API = "FETCH_VIA_API",
  AGENTIC_CRAWL = "AGENTIC_CRAWL",
}

export interface FetchFailureReason {
  responseStatus?: number;
  reason: string;
  /** Which kind of CSS selector failed (contentSelector, clickSelector, pageSetup). */
  selectorType?: string;
  /** The actual selector string that failed, for debugging. */
  selector?: string;
}

export interface CourseStructuredData {
  course_id: string;
  course_name: string;
  course_description: string;
  course_credits_min?: number;
  course_credits_max?: number;
  course_credits_type?: string;
  course_ceu_credits?: number;
  course_prerequisites?: string;
  course_non_credit?: boolean;
}

export interface LearningProgramStructuredData {
  learning_program_id: string;
  learning_program_name: string;
  learning_program_description: string;
}

export interface CompetencyStructuredData {
  text: string;
  competency_framework: string;
  language?: string;
  competency_category?: "outcomes" | "course_objectives" | "unknown";
}

export type TextInclusion<T> = {
  [K in keyof T]: { full: boolean; sentences?: boolean };
};

export interface StepCompletionStats {
  downloads: {
    total: number;
    attempted: number;
    succeeded: number;
  };
  extractions: {
    attempted: number;
    succeeded: number;
    courses: number;
  };
}

export interface CostCallSite {
  callSite: string;
  model: ProviderModel;
  totalInputTokens: number;
  totalOutputTokens: number;
  /** Stored USD cost from the API call log; present when the call reported one. */
  totalCostUsd?: number;
  estimatedCost: number;
}

export interface CostSummary {
  totalInputTokens: number;
  totalOutputTokens: number;
  callSites: CostCallSite[];
  estimatedCost: number;
}

export interface CompletionStats {
  costs?: CostSummary;
  steps: StepCompletionStats[];
  generatedAt: string;
}

export interface ProxySettings {
  url: string;
}

export interface CredentialStructuredData {
  credential_name: string;
  credential_description: string;
  credential_type?: string;
  language?: string;
}

export interface ClickDiscoveryOptions {
  limit?: number;
  waitMs?: number;
}

export enum EmailNotificationPreference {
  ALWAYS = "always",
  MINE = "mine",
  OFF = "off",
}

export interface UserEmailPreferences {
  /** Default: ALWAYS (legacy / no stored preference). */
  notifications?: EmailNotificationPreference;
}

export interface UserPreferences {
  email?: UserEmailPreferences;
}

export function defaultUserPreferences(): UserPreferences {
  return {
    email: {
      notifications: EmailNotificationPreference.ALWAYS,
    },
  };
}
