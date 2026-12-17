import { DEFAULT_AGENTIC_RECIPE_MODEL } from "../../../common/modelMetadata";
import type { CatalogueType, PageSetupConfig } from "../../../common/types";

export const DEFAULT_AGENT_MODEL = DEFAULT_AGENTIC_RECIPE_MODEL;
export const DEFAULT_MAX_TURNS = 400;
export const DEFAULT_MAX_BUDGET_USD = 50;
export const AGENT_SMOKE_URL = "https://www.google.com";

export function resolveAgentModel(model?: string | null): string {
  const trimmed = model?.trim();
  return trimmed || DEFAULT_AGENT_MODEL;
}

/**
 * Browser context aligned with `FetchBrowserPageOptions`.
 * Launch, proxy, page wait, and page setup are applied by the Puppeteer MCP session.
 */
export interface AgentBrowserOptions {
  skipProxy?: boolean;
  /** When true (default), try direct first then each configured proxy. */
  rotateProxies?: boolean;
  /** Explicit proxy URL. When omitted, uses `findProxies()` like fetchBrowserPage. */
  proxyUrl?: string;
  pageLoadWaitTime?: number;
  pageSetup?: PageSetupConfig;
  baseUrl?: string;
}

export type AgentEvent =
  | { type: "status"; message: string }
  | { type: "toolCall"; message: string }
  | { type: "assistant"; message: string }
  | { type: "tool"; message: string; isError?: boolean };

/** Token and cost usage reported by the Claude Agent SDK for a run. */
export interface AgentRunUsage {
  inputTokens: number;
  outputTokens: number;
  cacheReadInputTokens: number;
  cacheCreationInputTokens: number;
  numTurns: number;
  totalCostUsd: number;
}

/** Error carrying the SDK-reported usage of a failed agent run. */
export type AgentQueryError = Error & { agentUsage?: AgentRunUsage };

export function agentUsageFromError(error: unknown): AgentRunUsage | undefined {
  return (error as AgentQueryError)?.agentUsage;
}

export interface AgentRunResult {
  resultText: string;
  toolNames: string[];
  toolErrors: string[];
  numTurns: number;
  totalCostUsd: number;
  usage?: AgentRunUsage;
  /** Proxy used for the successful attempt; undefined when direct. */
  proxyUrlUsed?: string;
  proxyAttempts?: number;
}

export type AgentSession =
  | { kind: "recipe_config"; recipeId: number }
  | {
      kind: "crawl";
      extractionId: number;
      datasetId: number;
      crawlStepId: number;
      baseUrl: string;
      catalogueType?: CatalogueType;
      /** Skip DB persistence (dev CLI dry run). */
      dryRun?: boolean;
    };

/** @deprecated Use `session: { kind: "recipe_config", recipeId }` */
export interface AgenticRecipeSessionOptions {
  recipeId: number;
}

export interface RunBrowserAgentOptions {
  prompt: string;
  apiKey?: string;
  model?: string;
  maxTurns?: number;
  maxBudgetUsd?: number;
  browser?: AgentBrowserOptions;
  /** Attach xTRA MCP with tools for recipe configuration or agentic crawl. */
  session?: AgentSession;
  /** @deprecated Use `session: { kind: "recipe_config", recipeId }` */
  agenticRecipe?: AgenticRecipeSessionOptions;
  /** Fail if the agent never called a Puppeteer MCP tool. Default true. */
  requireBrowserTool?: boolean;
  /** When true, crawl sessions require at least one xTRA register call. Default true for crawl. */
  requireXtraTool?: boolean;
  onEvent?: (event: AgentEvent) => void;
}
