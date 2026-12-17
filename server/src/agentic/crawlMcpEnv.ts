import type { CatalogueType, PageSetupConfig } from "../../../common/types";

export const XTRA_MCP_MODE_ENV = "XTRA_MCP_MODE";
export const XTRA_EXTRACTION_ID_ENV = "XTRA_EXTRACTION_ID";
export const XTRA_DATASET_ID_ENV = "XTRA_DATASET_ID";
export const XTRA_CRAWL_STEP_ID_ENV = "XTRA_CRAWL_STEP_ID";
export const XTRA_BASE_URL_ENV = "XTRA_BASE_URL";
export const XTRA_CATALOGUE_TYPE_ENV = "XTRA_CATALOGUE_TYPE";
export const XTRA_CRAWL_DRY_RUN_ENV = "XTRA_CRAWL_DRY_RUN";

export type XtraMcpMode = "recipe" | "crawl";

export interface RegisteredPagePayload {
  url: string;
  title?: string | null;
  content: string;
}

export interface AgenticCrawlMcpSession {
  extractionId: number;
  datasetId: number;
  crawlStepId: number;
  baseUrl: string;
  catalogueType?: CatalogueType;
  pageLoadWaitTime?: number;
  pageSetup?: PageSetupConfig;
}

export interface AgenticRecipeMcpSession {
  recipeId: number;
  pageLoadWaitTime?: number;
  pageSetup?: PageSetupConfig;
}

export function xtraMcpModeFromSession(
  session: { kind: "recipe_config" } | { kind: "crawl" }
): XtraMcpMode {
  return session.kind === "crawl" ? "crawl" : "recipe";
}

export function xtraCrawlMcpEnv(
  session: AgenticCrawlMcpSession,
  options?: { dryRun?: boolean }
): Record<string, string> {
  const env: Record<string, string> = {
    [XTRA_MCP_MODE_ENV]: "crawl",
    [XTRA_EXTRACTION_ID_ENV]: String(session.extractionId),
    [XTRA_DATASET_ID_ENV]: String(session.datasetId),
    [XTRA_CRAWL_STEP_ID_ENV]: String(session.crawlStepId),
    [XTRA_BASE_URL_ENV]: session.baseUrl,
  };
  if (session.catalogueType) {
    env[XTRA_CATALOGUE_TYPE_ENV] = session.catalogueType;
  }
  if (session.pageSetup) {
    env.XTRA_PAGE_SETUP = JSON.stringify(session.pageSetup);
  }
  if (
    session.pageLoadWaitTime !== undefined &&
    session.pageLoadWaitTime >= 0
  ) {
    env.XTRA_PAGE_LOAD_WAIT_TIME = String(session.pageLoadWaitTime);
  }
  if (options?.dryRun) {
    env[XTRA_CRAWL_DRY_RUN_ENV] = "1";
  }
  return env;
}

export function readXtraMcpModeFromEnv(): XtraMcpMode {
  const raw = process.env[XTRA_MCP_MODE_ENV]?.trim();
  if (raw === "crawl") {
    return "crawl";
  }
  return "recipe";
}

export function readCrawlMcpContextFromEnv(): AgenticCrawlMcpSession {
  const extractionId = readPositiveIntEnv(XTRA_EXTRACTION_ID_ENV);
  const datasetId = readPositiveIntEnv(XTRA_DATASET_ID_ENV);
  const crawlStepId = readPositiveIntEnv(XTRA_CRAWL_STEP_ID_ENV);
  const baseUrl = process.env[XTRA_BASE_URL_ENV]?.trim();
  if (!baseUrl) {
    throw new Error("XTRA_BASE_URL env var is required for crawl mode");
  }
  const catalogueType = process.env[XTRA_CATALOGUE_TYPE_ENV]?.trim() as
    | CatalogueType
    | undefined;
  return {
    extractionId,
    datasetId,
    crawlStepId,
    baseUrl,
    catalogueType: catalogueType || undefined,
  };
}

function readPositiveIntEnv(name: string): number {
  const raw = process.env[name]?.trim();
  const value = Number(raw);
  if (!Number.isInteger(value) || value <= 0) {
    throw new Error(`${name} env var must be a positive integer`);
  }
  return value;
}
