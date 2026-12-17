import { inspect } from "util";
import {
  and,
  asc,
  count,
  desc,
  eq,
  gte, inArray,
  isNotNull,
  isNull,
  lte,
  or,
  SQL,
  sql,
} from "drizzle-orm";
import { SQLiteUpdateSetSource } from "drizzle-orm/sqlite-core";
import db from "../data";
import {
  catalogues,
  crawlPages,
  crawlSteps,
  dataItems,
  datasets,
  extractionLogs,
  extractions,
  extractionsAuditLog,
  modelApiCalls,
  recipes,
  users,
} from "../data/schema";

import {
  LogLevel,
  PageStatus,
  PageType,
  Provider,
  ProviderModel,
  RecipeConfiguration,
  Step,
} from "../../../common/types";
import { findLatestDataset } from "./datasets";
import getLogger from "../logging";

export async function createExtraction(
  recipeId: number,
  model?: ProviderModel
) {
  const result = await db
    .insert(extractions)
    .values({
      recipeId,
      model: model ?? null,
    })
    .returning();
  return result[0];
}

export async function createExtractionAuditLog(
  extractionId: number,
  userId: number | null | undefined,
  action: string,
  reason?: string | null
) {
  const result = await db
    .insert(extractionsAuditLog)
    .values({
      extractionId,
      userId: userId || null,
      action,
      reason: reason || null,
    })
    .returning();
  return result[0];
}

export async function findExtractionStartUserId(
  extractionId: number
): Promise<number | null> {
  const result = await db
    .select({ userId: extractionsAuditLog.userId })
    .from(extractionsAuditLog)
    .where(
      and(
        eq(extractionsAuditLog.extractionId, extractionId),
        eq(extractionsAuditLog.action, "START"),
        isNotNull(extractionsAuditLog.userId)
      )
    )
    .orderBy(asc(extractionsAuditLog.createdAt))
    .limit(1);
  return result[0]?.userId ?? null;
}

export async function findLastAuditLogEntry(extractionId: number) {
  const result = await db
    .select({
      id: extractionsAuditLog.id,
      extractionId: extractionsAuditLog.extractionId,
      userId: extractionsAuditLog.userId,
      action: extractionsAuditLog.action,
      reason: extractionsAuditLog.reason,
      createdAt: extractionsAuditLog.createdAt,
      user: {
        id: users.id,
        name: users.name,
        email: users.email,
      },
    })
    .from(extractionsAuditLog)
    .leftJoin(users, eq(users.id, extractionsAuditLog.userId))
    .where(eq(extractionsAuditLog.extractionId, extractionId))
    .orderBy(desc(extractionsAuditLog.createdAt))
    .limit(1);
  
  if (!result[0]) {
    return null;
  }

  const entry = result[0];
  
  // Return System user when userId is null (system-initiated actions)
  if (entry.userId === null || entry.userId === undefined) {
    return {
      ...entry,
      user: {
        id: null,
        name: "System",
        email: null,
      },
    };
  }

  return entry;
}

export async function findAuditLogs(extractionId: number) {
  const result = await db
    .select({
      id: extractionsAuditLog.id,
      extractionId: extractionsAuditLog.extractionId,
      userId: extractionsAuditLog.userId,
      action: extractionsAuditLog.action,
      reason: extractionsAuditLog.reason,
      createdAt: extractionsAuditLog.createdAt,
      user: {
        id: users.id,
        name: users.name,
        email: users.email,
      },
    })
    .from(extractionsAuditLog)
    .leftJoin(users, eq(users.id, extractionsAuditLog.userId))
    .where(eq(extractionsAuditLog.extractionId, extractionId))
    .orderBy(desc(extractionsAuditLog.createdAt));
  
  // Map results to return System user when userId is null (system-initiated actions)
  return result.map((entry) => {
    if (entry.userId === null || entry.userId === undefined) {
      return {
        ...entry,
        user: {
          id: null,
          name: "System",
          email: null,
        },
      };
    }
    return entry;
  });
}

export async function updateExtraction(
  extractionId: number,
  updateAttributes: SQLiteUpdateSetSource<typeof extractions>
) {
  const result = await db
    .update(extractions)
    .set(updateAttributes)
    .where(eq(extractions.id, extractionId))
    .returning();
  return result[0];
}

export async function createExtractionLog(
  extractionId: number,
  log: string,
  logLevel: LogLevel = LogLevel.INFO,
  crawlPageId?: number
) {
  const result = await db
    .insert(extractionLogs)
    .values({
      extractionId,
      log,
      logLevel,
      crawlPageId: crawlPageId ?? null,
    })
    .returning();
  return result[0];
}

/**
 * Safe wrapper for createExtractionLog. Builds a log message from an error
 * (using inspect with try/catch), optionally writes to extraction_logs,
 * and returns the safe error string for use with logger. Never throws.
 * Use in worker jobs to avoid extraction log failures from affecting retry behavior.
 */
export async function createExtractionLogSafe(
  extractionId: number | undefined,
  logPrefix: string,
  url: string | undefined,
  err: unknown,
  logLevel: LogLevel = LogLevel.ERROR,
  crawlPageId?: number
): Promise<string> {
  let errStr: string;
  try {
    errStr = inspect(err);
  } catch {
    errStr = "Unknown error";
  }

  if (extractionId != null) {
    try {
      const log = `${logPrefix} ${url ?? "unknown"}: ${errStr}`;
      await createExtractionLog(extractionId, log, logLevel, crawlPageId);
    } catch (dbError) {
      getLogger("data.extractions").error(
        "Failed to write extraction log to database",
        dbError
      );
    }
  }

  return errStr;
}

export async function getExtractionCount(
  dateFrom?: Date,
  dateTo?: Date
) {
  const whereClauses: SQL[] = [];
  if (dateFrom) whereClauses.push(gte(extractions.createdAt, dateFrom));
  if (dateTo) whereClauses.push(lte(extractions.createdAt, dateTo));

  const query = db.select({ count: sql<number>`count(*)` }).from(extractions);
  const result = whereClauses.length
    ? await query.where(and(...whereClauses))
    : await query;
  return result[0].count;
}

export async function getPageCount(stepId: number) {
  const result = await db
    .select({ count: sql<number>`count(*)` })
    .from(crawlPages)
    .where(eq(crawlPages.crawlStepId, stepId));
  return result[0].count;
}

export async function findExtractions(limit: number = 20, offset?: number) {
  offset = offset || 0;
  return db.query.extractions.findMany({
    limit,
    offset,
    with: {
      recipe: {
        with: {
          catalogue: true,
        },
      },
    },
    orderBy: (extractions, { desc }) => desc(extractions.createdAt),
  });
}

export type ExtractionsSortKey =
  | "date"
  | "status"
  | "catalogue"
  | "type"
  | "items"
  | "cost";
export type ExtractionsSortOrder = "asc" | "desc";

function withRecipeDisplayName<T extends { id: number; name: string | null }>(
  recipe: T
): T & { name: string };
function withRecipeDisplayName(recipe: null): null;
function withRecipeDisplayName<T extends { id: number; name: string | null }>(
  recipe: T | null
): (T & { name: string }) | null;
function withRecipeDisplayName<T extends { id: number; name: string | null }>(
  recipe: T | null
): (T & { name: string }) | null {
  if (!recipe) {
    return null;
  }
  return {
    ...recipe,
    name: recipe.name || `Recipe #${recipe.id}`,
  };
}

export async function findExtractionsSorted(
  limit: number = 20,
  offset: number = 0,
  sortKey: ExtractionsSortKey = "date",
  sortOrder: ExtractionsSortOrder = "desc",
  dateFrom?: Date,
  dateTo?: Date
) {
  const dir = sortOrder === "asc" ? asc : desc;

  const whereClauses: SQL[] = [];
  if (dateFrom) whereClauses.push(gte(extractions.createdAt, dateFrom));
  if (dateTo) whereClauses.push(lte(extractions.createdAt, dateTo));

  const itemsCountByExtraction = db
    .select({
      extractionId: datasets.extractionId,
      itemsCount: count(dataItems.id).as("items_count"),
    })
    .from(dataItems)
    .innerJoin(datasets, eq(datasets.id, dataItems.datasetId))
    .groupBy(datasets.extractionId)
    .as("items_count_by_extraction");

  const orderExpr = (() => {
    switch (sortKey) {
      case "status":
        return dir(extractions.status);
      case "catalogue":
        return dir(catalogues.name);
      case "type":
        return dir(catalogues.catalogueType);
      case "items":
        return dir(sql`coalesce(${itemsCountByExtraction.itemsCount}, 0)`);
      case "cost":
        return dir(
          sql`(${extractions.completionStats}->'costs'->>'estimatedCost')::double precision`
        );
      case "date":
      default:
        return dir(extractions.createdAt);
    }
  })();

  const rows = await db
    .select({
      extraction: extractions,
      recipe: recipes,
      catalogue: catalogues,
      itemsCount: itemsCountByExtraction.itemsCount,
    })
    .from(extractions)
    .leftJoin(recipes, eq(recipes.id, extractions.recipeId))
    .leftJoin(catalogues, eq(catalogues.id, recipes.catalogueId))
    .leftJoin(
      itemsCountByExtraction,
      eq(itemsCountByExtraction.extractionId, extractions.id)
    )
    .where(whereClauses.length ? and(...whereClauses) : undefined)
    .orderBy(orderExpr)
    .limit(limit)
    .offset(offset);

  return rows.map((r) => ({
    ...r.extraction,
    itemsCount: r.itemsCount ?? 0,
    recipe: {
      ...withRecipeDisplayName(r.recipe),
      catalogue: r.catalogue,
    },
  }));
}

export async function extractionExists(id: number) {
  const row = await db.query.extractions.findFirst({
    where: (extractionsTable, { eq: equals }) => equals(extractionsTable.id, id),
    columns: { id: true },
  });
  return row != null;
}

export async function findExtractionById(id: number) {
  return db.query.extractions.findFirst({
    where: (catalogues, { eq }) => eq(catalogues.id, id),
    with: {
      recipe: {
        with: {
          catalogue: true,
        },
      },
      crawlSteps: {
        orderBy: (e) => e.createdAt,
      },
    },
  });
}

type CrawlStepWithPages = Awaited<ReturnType<typeof db.query.crawlSteps.findFirst>> & {
  itemCount: number;
  crawlPages: Awaited<ReturnType<typeof findPages>>;
};

export async function findExtractionForDetailPage(id: number) {
  const result = await db.query.extractions.findFirst({
    where: (catalogues, { eq }) => eq(catalogues.id, id),
    with: {
      recipe: {
        with: {
          catalogue: true,
        },
      },
      crawlSteps: {
        orderBy: (e) => e.createdAt,
        extras: {
          itemCount: sql<number>`0`.as("item_count"),
        },
      },
      modelApiCalls: {
        orderBy: (e) => e.createdAt,
      },
      logs: {
        orderBy: (e) => e.createdAt,
      },
    },
  });
  if (result) {
    if (result.recipe) {
      result.recipe = withRecipeDisplayName(result.recipe);
    }
    for (const step of result.crawlSteps) {
      step.itemCount = await getPageCount(step.id);
      // Get all pages for this step
      const pages = await findPages(step.id);
      (step as CrawlStepWithPages).crawlPages = pages;
    }
  }
  return result;
}

export async function findLogs(
  extractionId: number,
  limit: number = 20,
  offset?: number
) {
  return db.query.extractionLogs.findMany({
    where: (logs, { eq }) => eq(logs.extractionId, extractionId),
    limit,
    offset,
    orderBy: (logs, { desc }) => desc(logs.createdAt),
  });
}

export async function findLogsByCrawlPageId(crawlPageId: number) {
  return db.query.extractionLogs.findMany({
    where: (logs, { eq }) => eq(logs.crawlPageId, crawlPageId),
    orderBy: (logs, { desc }) => desc(logs.createdAt),
  });
}

export async function getLogCount(extractionId: number) {
  const result = await db
    .select({ count: sql<number>`count(*)` })
    .from(extractionLogs)
    .where(eq(extractionLogs.extractionId, extractionId));
  return result[0].count;
}

export async function findErrorPagesForExtraction(extractionId: number) {
  return db.query.crawlPages.findMany({
    columns: {
      content: false,
      screenshot: false,
    },
    where: (pages, { and, eq }) =>
      and(eq(pages.extractionId, extractionId), eq(pages.status, PageStatus.ERROR)),
    orderBy: (pages, { desc }) => desc(pages.createdAt),
  });
}

export async function findNoDataPagesForExtraction(extractionId: number) {
  const extraction = await findExtractionById(extractionId);
  if (!extraction) {
    return [];
  }
  const latestDataset = await findLatestDataset(extractionId);
  if (!latestDataset) {
    return [];
  }
  // Use the exact same logic as getStepCompletionStats so we return the same
  // pages that contribute to totalExtractionErrors
  const noDataPageIds: number[] = [];
  for (const step of extraction.crawlSteps || []) {
    const rawStepStats = await getStepStats(latestDataset.id, step.id);
    for (const rawPageStats of rawStepStats) {
      if (
        rawPageStats.dataExtractionStartedAt &&
        rawPageStats.dataItemCount === 0
      ) {
        noDataPageIds.push(rawPageStats.crawlPageId);
      }
    }
  }
  if (noDataPageIds.length === 0) {
    return [];
  }
  return db.query.crawlPages.findMany({
    columns: {
      content: false,
      screenshot: false,
    },
    where: (pages, { inArray }) => inArray(pages.id, noDataPageIds),
    orderBy: (pages, { desc }) => desc(pages.createdAt),
  });
}

export async function findStep(stepId: number) {
  const result = await db.query.crawlSteps.findFirst({
    where: (steps, { eq }) => eq(steps.id, stepId),
  });
  return result;
}

export async function findExtractionValidPages(
  extractionId: number,
  limit: number = 20,
  offset?: number
) {
  offset = offset || 0;
  const result = await db.query.crawlPages.findMany({
    columns: {
      content: false,
      screenshot: false,
    },
    limit,
    offset,
    where: (crawlPages, { and, eq, inArray }) =>
      and(
        eq(crawlPages.extractionId, extractionId),
        inArray(crawlPages.status, [
          PageStatus.DOWNLOADED,
          PageStatus.SUCCESS,
          PageStatus.EXTRACTED_NO_DATA,
        ])
      ),
    orderBy: (crawlPages) => crawlPages.createdAt,
  });
  return result;
}

export async function findPagesNeedingFetch(extractionId: number) {
  return db.query.crawlPages.findMany({
    columns: {
      content: false,
      screenshot: false,
    },
    where: (crawlPages, { and, eq }) =>
      and(
        eq(crawlPages.extractionId, extractionId),
        eq(crawlPages.status, PageStatus.WAITING)
      ),
    orderBy: (crawlPages) => crawlPages.createdAt,
  });
}

export async function findPagesNeedingExtractData(extractionId: number) {
  return db.query.crawlPages.findMany({
    columns: {
      content: false,
      screenshot: false,
    },
    where: (crawlPages, { and, eq }) =>
      and(
        eq(crawlPages.extractionId, extractionId),
        eq(crawlPages.status, PageStatus.DOWNLOADED),
        eq(crawlPages.pageType, PageType.DETAIL)
      ),
    orderBy: (crawlPages) => crawlPages.createdAt,
  });
}

export async function findInProgressPagesWithoutJobs(
  extractionId: number,
  pageIdsWithJobs: Set<number>
) {
  const allInProgress = await db.query.crawlPages.findMany({
    columns: { id: true },
    where: (crawlPages, { and, eq }) =>
      and(
        eq(crawlPages.extractionId, extractionId),
        eq(crawlPages.status, PageStatus.IN_PROGRESS)
      ),
  });
  return allInProgress.filter((p) => !pageIdsWithJobs.has(p.id));
}

export async function resetInProgressPagesToWaiting(
  extractionId: number,
  pageIds: number[]
) {
  if (pageIds.length === 0) {
    return 0;
  }
  const result = await db
    .update(crawlPages)
    .set({ status: PageStatus.WAITING })
    .where(
      and(
        eq(crawlPages.extractionId, extractionId),
        inArray(crawlPages.id, pageIds),
        eq(crawlPages.status, PageStatus.IN_PROGRESS)
      )
    )
    .returning({ id: crawlPages.id });
  return result.length;
}

export async function findApiExtractionRootPage(extractionId: number) {
  return db.query.crawlPages.findFirst({
    where: (crawlPages, { and, eq }) =>
      and(
        eq(crawlPages.extractionId, extractionId),
        eq(crawlPages.step, Step.FETCH_VIA_API)
      ),
  });
}

export async function findPages(stepId: number) {
  const result = await db.query.crawlPages.findMany({
    where: (crawlPages, { eq }) => eq(crawlPages.crawlStepId, stepId),
    orderBy: (crawlPages) => crawlPages.createdAt,
  });
  return result;
}

export async function findPagesPaginated(
  stepId: number,
  limit: number = 20,
  offset?: number
) {
  offset = offset || 0;
  const result = await db.query.crawlPages.findMany({
    columns: {
      content: false,
      screenshot: false,
    },
    limit,
    offset,
    where: (crawlPages, { eq }) => eq(crawlPages.crawlStepId, stepId),
    orderBy: (crawlPages) => crawlPages.createdAt,
  });
  return result;
}

export async function findPage(crawlPageId: number) {
  const result = await db.query.crawlPages.findFirst({
    where: (crawlPages, { eq }) => eq(crawlPages.id, crawlPageId),
    with: {
      crawlStep: true,
      extraction: {
        with: {
          recipe: true,
        },
      },
    },
  });
  return result;
}

export async function findPageForJob(crawlPageId: number) {
  const result = await db.query.crawlPages.findFirst({
    where: (crawlPages, { eq }) => eq(crawlPages.id, crawlPageId),
    with: {
      extraction: {
        with: {
          recipe: {
            with: {
              catalogue: true,
            },
          },
        },
      },
      crawlStep: true,
    },
  });
  if (!result) {
    throw new Error(`Step item ${crawlPageId} not found`);
  }
  return result;
}

export async function findPageByUrl(extractionId: number, url: string) {
  const result = await db.query.crawlPages.findFirst({
    where: (crawlPages, { eq, and }) =>
      and(eq(crawlPages.url, url), eq(crawlPages.extractionId, extractionId)),
    with: {
      crawlStep: {
        with: {
          extraction: true,
        },
      },
    },
  });
  return result;
}
export async function findCrawlPageByUrl(url: string) {
  const result = await db.query.crawlPages.findFirst({
    where: (crawlPages, { eq }) => eq(crawlPages.url, url),
    with: {
      crawlStep: true,
    },
  });
  return result;
}

export interface CreateStepOptions {
  extractionId: number;
  step: Step;
  parentStepId?: number;
  configuration: RecipeConfiguration;
}

export async function createStep({
  extractionId,
  step,
  parentStepId,
  configuration,
}: CreateStepOptions) {
  const result = await db
    .insert(crawlSteps)
    .values({
      extractionId,
      step,
      parentStepId,
      configuration,
    })
    .returning();
  return result[0];
}

export interface CreatePageOptions {
  crawlStepId: number;
  step: Step;
  extractionId: number;
  url: string;
  pageType: PageType;
  content?: string;
  screenshot?: string;
  status?: PageStatus;
}

export async function createPage({
  crawlStepId,
  step,
  extractionId,
  url,
  content,
  pageType,
  status,
  screenshot,
}: CreatePageOptions) {
  const result = await db
    .insert(crawlPages)
    .values({
      crawlStepId,
      step,
      extractionId,
      content,
      pageType,
      url,
      screenshot,
      status: status || PageStatus.WAITING,
    })
    .returning();
  return result[0];
}

export interface CreateStepAndPagesOptions {
  extractionId: number;
  step: Step;
  parentStepId?: number;
  configuration: RecipeConfiguration;
  pageType: PageType;
  pages: {
    url: string;
  }[];
}

export async function createStepAndPages(
  createOptions: CreateStepAndPagesOptions
) {
  const blankPageIndex = createOptions.pages.findIndex(
    (pageCreateOptions) => !pageCreateOptions.url.trim()
  );
  if (blankPageIndex >= 0) {
    throw new Error(
      `Cannot create crawl page with empty URL at index ${blankPageIndex} for step ${createOptions.step}`
    );
  }

  return await db.transaction(async (tx) => {
    const step = (
      await tx
        .insert(crawlSteps)
        .values({
          extractionId: createOptions.extractionId,
          step: createOptions.step,
          parentStepId: createOptions.parentStepId,
          configuration: createOptions.configuration,
        })
        .returning()
    )[0];
    let pages;
    try {
      pages = await tx
        .insert(crawlPages)
        .values(
          createOptions.pages.map((pageCreateOptions) => ({
            crawlStepId: step.id,
            step: createOptions.step,
            extractionId: createOptions.extractionId,
            url: pageCreateOptions.url,
            pageType: createOptions.pageType,
          }))
        )
        .returning();
    } catch (err) {
      const dbError = err as Error & {
        code?: string;
        constraint?: string;
        detail?: string;
      };

      if (
        dbError.code === "23505" &&
        dbError.constraint === "crawl_pages_extraction_id_url_step_unique"
      ) {
        const attemptedUrls = createOptions.pages
          .map((pageCreateOptions) => pageCreateOptions.url)
          .join(", ");
        const detail = dbError.detail ? ` ${dbError.detail}` : "";
        throw new Error(
          `${dbError.message}.${detail} Attempted crawl page URLs: ${attemptedUrls}`
        );
      }

      throw err;
    }
    return {
      step,
      pages,
    };
  });
}

export async function countParentNodesOfCrawlSteps(
  crawlStepId: number
): Promise<number> {
  const result = await db.execute(
    sql`
      WITH RECURSIVE ancestors AS (
        SELECT id, parent_step_id FROM crawl_steps WHERE id = ${crawlStepId}
        UNION ALL
        SELECT c.id, c.parent_step_id FROM crawl_steps c
        INNER JOIN ancestors a ON c.id = a.parent_step_id
      )
      SELECT COUNT(*) FROM ancestors;
    `
  );

  return Number(result.rows[0].count);
}

export async function getApiCallSummary(extractionId: number) {
  const latestDataset = await findLatestDataset(extractionId);
  let query = db
    .select({
      callSite: modelApiCalls.callSite,
      model: modelApiCalls.model,
      totalInputTokens: sql<number>`SUM(${modelApiCalls.input_token_count})`,
      totalOutputTokens: sql<number>`SUM(${modelApiCalls.output_token_count})`,
      totalCostUsd: sql<number | null>`SUM(${modelApiCalls.costUsd})`,
    })
    .from(modelApiCalls)
    .$dynamic();

  if (latestDataset) {
    query = query
      .where(
        and(
          eq(modelApiCalls.extractionId, extractionId),
          or(
            eq(modelApiCalls.datasetId, latestDataset.id),
            isNull(modelApiCalls.datasetId)
          )
        )
      )

  } else {
    query = query.where(eq(modelApiCalls.extractionId, extractionId))
  }

  return query.groupBy(modelApiCalls.callSite, modelApiCalls.model);
}

export async function createModelApiCallLog(
  extractionId: number,
  provider: Provider,
  model: ProviderModel,
  callSite: string,
  inputTokenCount: number,
  outputTokenCount: number,
  options?: { datasetId?: number; crawlPageId?: number; costUsd?: number }
) {
  const result = await db
    .insert(modelApiCalls)
    .values({
      extractionId,
      provider,
      model,
      callSite,
      input_token_count: inputTokenCount,
      output_token_count: outputTokenCount,
      costUsd: options?.costUsd ?? null,
      datasetId: options?.datasetId,
      crawlPageId: options?.crawlPageId,
    })
    .returning();
  return result[0];
}

export async function updatePage(
  crawlPageId: number,
  updateAttributes: SQLiteUpdateSetSource<typeof crawlPages>
) {
  const result = await db
    .update(crawlPages)
    .set(updateAttributes)
    .where(eq(crawlPages.id, crawlPageId))
    .returning();
  return result[0];
}

export async function getStepStats(datasetId: number, crawlStepId: number) {
  return await db
    .select({
      crawlPageId: crawlPages.id,
      status: crawlPages.status,
      dataExtractionStartedAt: crawlPages.dataExtractionStartedAt,
      dataItemCount: sql<number>`COUNT(${dataItems.id})::integer`,
    })
    .from(crawlPages)
    .leftJoin(dataItems,
      and(
        eq(dataItems.datasetId, datasetId),
        eq(dataItems.crawlPageId, crawlPages.id)
      )
    )
    .where(
      and(
        eq(crawlPages.crawlStepId, crawlStepId),
        eq(crawlPages.pageType, PageType.DETAIL)
      )
    )
    .groupBy(
      crawlPages.id,
      crawlPages.status,
      crawlPages.dataExtractionStartedAt
    );
}

export async function findFailedAndNoDataPageIds(crawlStepId: number) {
  // Pages where the download failed
  const failedIds = await db
    .select({
      id: crawlPages.id,
    })
    .from(crawlPages)
    .where(
      and(
        eq(crawlPages.crawlStepId, crawlStepId),
        eq(crawlPages.status, PageStatus.ERROR)
      )
    );

  // Pages where a data extraction was attempted, but no data was found
  const noDataIds = await db
    .select({
      id: crawlPages.id,
    })
    .from(crawlPages)
    .leftJoin(dataItems, eq(dataItems.crawlPageId, crawlPages.id))
    .where(
      and(
        eq(crawlPages.crawlStepId, crawlStepId),
        inArray(crawlPages.status, [
          PageStatus.SUCCESS,
          PageStatus.EXTRACTED_NO_DATA,
        ]),
        eq(crawlPages.pageType, PageType.DETAIL),
        isNotNull(crawlPages.dataExtractionStartedAt)
      )
    )
    .groupBy(crawlPages.id)
    .having(eq(count(dataItems.id), 0));

  return [...new Set(failedIds.concat(noDataIds).map((p) => p.id))];
}

export async function destroyExtraction(id: number) {
  return db.delete(extractions).where(eq(extractions.id, id));
}

export {
  findSampledPagesForExtraction,
  type SamplePagesOptions,
  type SampleSortOption,
  type SampledPageRow,
} from "./extractionsSample";
