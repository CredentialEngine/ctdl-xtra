import { z } from "zod";
import { authenticatedProcedure, publicProcedure, router } from ".";
import {
  CatalogueType,
  ExtractionStatus,
  PageStatus,
  ProviderModel,
} from "../../../common/types";
import { AppError, AppErrors } from "../appErrors";
import {
  findDataItemsByCrawlPageId,
  findExtractionDatasets,
} from "../data/datasets";
import {
  createExtractionAuditLog,
  destroyExtraction,
  findAuditLogs,
  findErrorPagesForExtraction,
  findExtractionForDetailPage,
  findNoDataPagesForExtraction,
  findExtractionsSorted,
  findLastAuditLogEntry,
  findLogs,
  findLogsByCrawlPageId,
  findPage,
  findPageForJob,
  findPagesPaginated,
  findSampledPagesForExtraction,
  findStep,
  getApiCallSummary,
  getExtractionCount,
  getLogCount,
  getPageCount,
  updateExtraction,
} from "../data/extractions";
import {
  readContent,
  readMarkdownContent,
  readScreenshot,
} from "../data/schema";
import { extractEntityData } from "../extraction/llm/extractEntityData";
import { resumeExtraction } from "../extraction/resumeExtraction";
import { retryFailedItems } from "../extraction/retryFailedItems";
import {
  rerunDataExtraction,
  startExtraction,
} from "../extraction/startExtraction";
import { getActiveJobCountsForExtraction } from "../workers";
import { resolveAgentModel } from "../agentic/types";
import { toWatchRef } from "../jobWatching";
import { Queues } from "../workers";

export const extractionsRouter = router({
  create: authenticatedProcedure
    .input(
      z.object({
        catalogueId: z.number().positive(),
        recipeId: z.number().positive(),
        model: z.nativeEnum(ProviderModel).optional(),
      })
    )
    .mutation(async (opts) => {
      return startExtraction(
        opts.input.catalogueId,
        opts.input.recipeId,
        opts.ctx.user.id,
        opts.input.model,
      );
    }),
  cancel: authenticatedProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .mutation(async (opts) => {
      const result = await updateExtraction(opts.input.id, {
        status: ExtractionStatus.CANCELLED,
      });

      if (result) {
        await createExtractionAuditLog(
          opts.input.id,
          opts.ctx.user.id,
          "CANCEL",
          null
        );
      }

      return result;
    }),
  resume: authenticatedProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .mutation(async (opts) => {
      return resumeExtraction(opts.input.id, opts.ctx.user.id);
    }),
  retryFailed: publicProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .mutation(async (opts) => {
      return retryFailedItems(opts.input.id);
    }),
  rerunData: publicProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .mutation(async (opts) => {
      return rerunDataExtraction(opts.input.id);
    }),
  detail: publicProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      const result = await findExtractionForDetailPage(opts.input.id);
      if (!result) {
        throw new AppError("Extraction not found", AppErrors.NOT_FOUND);
      }
      const datasets = await findExtractionDatasets(opts.input.id);
      const lastAuditLog = await findLastAuditLogEntry(opts.input.id);

      const apiSummary = await getApiCallSummary(opts.input.id);
      const totalInputTokens = apiSummary.reduce(
        (sum, s) => sum + Number(s.totalInputTokens ?? 0),
        0
      );
      const totalOutputTokens = apiSummary.reduce(
        (sum, s) => sum + Number(s.totalOutputTokens ?? 0),
        0
      );

      return {
        ...result,
        datasets,
        latestDataset: datasets[0],
        lastAuditLog,
        totalInputTokens,
        totalOutputTokens,
      };
    }),
  activeJobCounts: publicProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      return getActiveJobCountsForExtraction(opts.input.id);
    }),
  agenticCrawlJobStatus: publicProcedure
    .input(
      z.object({
        extractionId: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      const jobId = `agenticCrawl.${opts.input.extractionId}`;
      const job = await Queues.AgenticCrawl.getJob(jobId);
      if (!job) {
        return null;
      }
      const state = await job.getState();
      const progress = job.progress as
        | import("../workers").AgenticCrawlProgress
        | undefined;
      const watch = toWatchRef(Queues.AgenticCrawl, jobId);
      return {
        state,
        progress: progress ?? null,
        model: resolveAgentModel(job.data.model),
        ...watch,
      };
    }),
  destroy: publicProcedure
    .input(
      z.object({
        id: z.number().int().positive(),
      })
    )
    .mutation(async (opts) => {
      return destroyExtraction(opts.input.id);
    }),
  logs: publicProcedure
    .input(
      z.object({
        extractionId: z.number().int().positive(),
        page: z.number().int().positive().default(1),
        perPage: z.number().int().positive().default(10),
      })
    )
    .query(async (opts) => {
      const totalItems = await getLogCount(opts.input.extractionId);
      const totalPages = Math.ceil(totalItems / opts.input.perPage);
      const offset = opts.input.page * opts.input.perPage - opts.input.perPage;
      return {
        totalItems,
        totalPages,
        results: await findLogs(
          opts.input.extractionId,
          opts.input.perPage,
          offset
        ),
      };
    }),
  errorPages: publicProcedure
    .input(
      z.object({
        extractionId: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      return findErrorPagesForExtraction(opts.input.extractionId);
    }),
  noDataPages: publicProcedure
    .input(
      z.object({
        extractionId: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      return findNoDataPagesForExtraction(opts.input.extractionId);
    }),
  auditLogs: publicProcedure
    .input(
      z.object({
        extractionId: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      return findAuditLogs(opts.input.extractionId);
    }),
  stepDetail: publicProcedure
    .input(
      z.object({
        stepId: z.number().int().positive(),
        page: z.number().int().positive().default(1),
      })
    )
    .query(async (opts) => {
      const crawlStep = await findStep(opts.input.stepId);
      if (!crawlStep) {
        throw new AppError("Step not found", AppErrors.NOT_FOUND);
      }
      const totalItems = await getPageCount(opts.input.stepId);
      const totalPages = Math.ceil(totalItems / 20);
      const offset = opts.input.page * 20 - 20;
      const crawlPages = await findPagesPaginated(crawlStep.id, 20, offset);
      return {
        crawlStep,
        crawlPages: {
          totalItems,
          totalPages,
          results: crawlPages,
        },
      };
    }),
  crawlPageDetail: publicProcedure
    .input(
      z.object({
        crawlPageId: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      const crawlPage = await findPage(opts.input.crawlPageId);
      if (!crawlPage) {
        throw new AppError("Step item not found", AppErrors.NOT_FOUND);
      }
      const dataItems = await findDataItemsByCrawlPageId(opts.input.crawlPageId);
      try {
        return {
          crawlPage,
          dataItems,
          content: await readContent(
            crawlPage.extractionId,
            crawlPage.crawlStepId,
            crawlPage.id
          ),
          markdownContent: await readMarkdownContent(
            crawlPage.extractionId,
            crawlPage.crawlStepId,
            crawlPage.id
          ),
          screenshot: await readScreenshot(
            crawlPage.extractionId,
            crawlPage.crawlStepId,
            crawlPage.id
          ),
        };
      } catch (error) {
        return {
          crawlPage,
          dataItems,
          content: null,
          markdownContent: null,
          screenshot: null,
        };
      }
    }),
  list: publicProcedure
    .input(
      z
        .object({
          page: z.number().int().positive().default(1),
          sortKey: z
            .enum(["date", "status", "catalogue", "type", "items", "cost"])
            .default("date"),
          sortOrder: z.enum(["asc", "desc"]).default("desc"),
          dateFrom: z.string().datetime().optional(),
          dateTo: z.string().datetime().optional(),
        })
        .default({})
    )
    .query(async (opts) => {
      const dateFrom = opts.input.dateFrom ? new Date(opts.input.dateFrom) : undefined;
      const dateTo = opts.input.dateTo ? new Date(opts.input.dateTo) : undefined;
      const totalItems = await getExtractionCount(dateFrom, dateTo);
      const totalPages = Math.ceil(totalItems / 20);
      const limit = 20;
      const offset = opts.input.page * limit - limit;
      const results = await findExtractionsSorted(
        limit,
        offset,
        opts.input.sortKey,
        opts.input.sortOrder,
        dateFrom,
        dateTo
      );
      return { totalItems, totalPages, results };
    }),
  crawlPageLogs: publicProcedure
    .input(
      z.object({
        crawlPageId: z.number().int().positive(),
      })
    )
    .query(async (opts) => {
      return findLogsByCrawlPageId(opts.input.crawlPageId);
    }),
  samplePages: publicProcedure
    .input(
      z.object({
        extractionId: z.number().int().positive(),
        sampleSizePercent: z.number().min(0).max(100),
        dataStatus: z.array(z.enum(["present", "absent"])),
        statuses: z.array(z.nativeEnum(PageStatus)),
        sortBy: z.enum(["random", "most_expensive", "most_data_items", "least_data_items"]),
        applyKey: z.number().optional(),
      })
    )
    .query(async (opts) => {
      return findSampledPagesForExtraction({
        extractionId: opts.input.extractionId,
        sampleSizePercent: opts.input.sampleSizePercent,
        dataStatus: opts.input.dataStatus,
        statuses: opts.input.statuses,
        sortBy: opts.input.sortBy,
      });
    }),
  simulateDataExtraction: publicProcedure
    .input(
      z.object({
        crawlPageId: z.number().int().positive(),
      })
    )
    .mutation(async (opts) => {
      const crawlPage = await findPageForJob(opts.input.crawlPageId);
      if (!crawlPage) {
        throw new AppError("Page not found", AppErrors.NOT_FOUND);
      }
      if (!crawlPage.content) {
        return null;
      }
      const content = await readMarkdownContent(
        crawlPage.extractionId,
        crawlPage.crawlStepId,
        crawlPage.id
      );
      const screenshot = await readScreenshot(
        crawlPage.extractionId,
        crawlPage.crawlStepId,
        crawlPage.id
      );
      return await extractEntityData(
        {
          url: crawlPage.url,
          content,
          screenshot,
          modelOverride: (crawlPage.extraction.model ??
            undefined) as ProviderModel | undefined,
          logApiCalls: {
            extractionId: crawlPage.extractionId,
            crawlPageId: crawlPage.id,
          },
        },
        crawlPage.extraction.recipe.catalogue.catalogueType as CatalogueType
      );
    }),
});
