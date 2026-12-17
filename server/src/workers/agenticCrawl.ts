import {
  AgenticCrawlJob,
  AgenticCrawlProgress,
  createProcessor,
  JobWithProgress,
} from ".";
import {
  CatalogueType,
  ExtractionStatus,
  PageStatus,
  Provider,
  ProviderModel,
  Step,
} from "../../../common/types";
import {
  agenticCrawlPrompt,
  formatAgentEventForPublicLog,
  runBrowserAgent,
  statusLog,
  toolLog,
} from "../agentic";
import type { AgentEvent } from "../agentic/types";
import {
  agentUsageFromError,
  DEFAULT_MAX_BUDGET_USD,
  DEFAULT_MAX_TURNS,
  resolveAgentModel,
  type AgentRunUsage,
} from "../agentic/types";
import { isProxyError } from "../utils";
import { resolveAgenticRecipeModel } from "../agentic/resolveAgenticRecipeModel";
import {
  findExtractionById,
  createModelApiCallLog,
  findPageForJob,
  findPages,
  updateExtraction,
} from "../data/extractions";
import { sweepOrphanedCrawlPages } from "./agenticCrawlSweep";
import { mergeJobProgress, publicLog } from "../jobWatching";
import type { PublicLoggableJob } from "../jobWatching/publicLog";
import getLogger from "../logging";

const logger = getLogger("workers.agenticCrawl");

function createPublicLogHandler(
  job: JobWithProgress<AgenticCrawlJob, AgenticCrawlProgress>,
  logPrefix: string
) {
  let pagesRegistered = 0;
  return {
    onEvent(event: AgentEvent) {
      logger.info(`${logPrefix} ${event.type}: ${event.message.slice(0, 200)}`);
      const formatted = formatAgentEventForPublicLog(event);
      if (formatted?.kind === "plain" && formatted.message.startsWith("Registered page")) {
        pagesRegistered += 1;
        void mergeJobProgress(job, {
          message: formatted.message,
          status: "info",
          pagesRegistered,
        });
      }
      if (!formatted) {
        return;
      }
      if (formatted.kind === "tool") {
        void publicLog(
          job as PublicLoggableJob,
          logger,
          toolLog(formatted.message)
        );
        return;
      }
      const logLine =
        formatted.kind === "status" || formatted.kind === "plain"
          ? formatted.kind === "status"
            ? statusLog(formatted.message)
            : formatted.message
          : null;
      if (logLine) {
        void publicLog(job as PublicLoggableJob, logger, logLine);
      }
      if (formatted.kind === "status") {
        void mergeJobProgress(job, {
          message: formatted.message,
          status: "info",
          pagesRegistered,
        });
      }
    },
    pagesRegistered: () => pagesRegistered,
  };
}

async function countRegisteredCrawlPages(
  crawlStepId: number,
  extractionId: number
): Promise<number> {
  const pages = await findPages(crawlStepId);
  return pages.filter(
    (page) =>
      page.extractionId === extractionId &&
      (page.status === PageStatus.DOWNLOADED ||
        page.status === PageStatus.SUCCESS ||
        page.status === PageStatus.EXTRACTED_NO_DATA)
  ).length;
}

/**
 * Persist the Claude Agent SDK-reported usage for this crawl so it counts
 * toward the extraction's cost summary and budget. Cache tokens are folded
 * into the input count; costUsd is the SDK-computed total and is preferred
 * by the cost summary over a token-based estimate.
 */
async function logAgenticCrawlUsage(
  extractionId: number,
  datasetId: number,
  model: string,
  usage: AgentRunUsage
): Promise<void> {
  if (!Object.values(ProviderModel).includes(model as ProviderModel)) {
    logger.warn(
      `Skipping agentic crawl usage log for extraction ${extractionId}: unknown agent model ${model}`
    );
    return;
  }
  try {
    await createModelApiCallLog(
      extractionId,
      Provider.Anthropic,
      model as ProviderModel,
      "agentic_crawl",
      usage.inputTokens +
        usage.cacheReadInputTokens +
        usage.cacheCreationInputTokens,
      usage.outputTokens,
      { datasetId, costUsd: usage.totalCostUsd }
    );
  } catch (err) {
    logger.warn(
      `Failed to log agentic crawl usage for extraction ${extractionId}: ${
        err instanceof Error ? err.message : err
      }`
    );
  }
}

export default createProcessor<AgenticCrawlJob, AgenticCrawlProgress>(
  async function agenticCrawl(job) {
    const { extractionId, datasetId, crawlPageId } = job.data;
    const logPrefix = `[agenticCrawl.${extractionId}]`;

    const extraction = await findExtractionById(extractionId);
    if (!extraction) {
      throw new Error(`${logPrefix} Extraction ${extractionId} not found`);
    }
    if (extraction.status === ExtractionStatus.CANCELLED) {
      logger.info(`${logPrefix} Extraction cancelled; skipping`);
      return;
    }

    await updateExtraction(extractionId, {
      status: ExtractionStatus.IN_PROGRESS,
    });

    const recipe = extraction.recipe;
    const configuration = recipe.configuration;
    const agenticCrawlConfig = configuration?.agenticCrawl;
    if (!agenticCrawlConfig?.enabled) {
      throw new Error(`${logPrefix} Recipe is not configured for agentic crawl`);
    }

    const crawlPage = await findPageForJob(crawlPageId);
    const crawlStep = crawlPage.crawlStep;
    if (crawlStep.step !== Step.AGENTIC_CRAWL) {
      throw new Error(`${logPrefix} Expected AGENTIC_CRAWL step`);
    }

    logger.info(`${logPrefix} Starting job ${job.id}`);
    await publicLog(job, logger, statusLog("Starting agentic crawl"));
    await mergeJobProgress(job, {
      message: "Starting agentic crawl",
      status: "info",
      pagesRegistered: 0,
    });

    const catalogueType = recipe.catalogue?.catalogueType as
      | CatalogueType
      | undefined;
    const pageLoadWaitTime = configuration?.pageLoadWaitTime;
    const pageSetup = configuration?.pageSetup;
    const model = resolveAgentModel(
      job.data.model ?? (await resolveAgenticRecipeModel())
    );

    const logHandler = createPublicLogHandler(job, logPrefix);
    let agentError: string | null = null;
    let agentErrorObj: unknown = null;
    let agentResult:
      | Awaited<ReturnType<typeof runBrowserAgent>>
      | undefined;

    try {
      agentResult = await runBrowserAgent({
        prompt: agenticCrawlPrompt({
          rootUrl: recipe.url,
          catalogueType,
          extraInstructions: agenticCrawlConfig.extraInstructions,
          agenticHints: agenticCrawlConfig.agenticHints,
        }),
        model,
        maxTurns: agenticCrawlConfig.maxTurns ?? DEFAULT_MAX_TURNS,
        maxBudgetUsd: agenticCrawlConfig.maxBudgetUsd ?? DEFAULT_MAX_BUDGET_USD,
        browser: {
          pageLoadWaitTime,
          pageSetup,
          baseUrl: recipe.url,
        },
        session: {
          kind: "crawl",
          extractionId,
          datasetId,
          crawlStepId: crawlStep.id,
          baseUrl: recipe.url,
          catalogueType,
        },
        onEvent: async (event) => {
          const latest = await findExtractionById(extractionId);
          if (latest?.status === ExtractionStatus.CANCELLED) {
            throw new Error("Extraction was cancelled");
          }
          logHandler.onEvent(event);
        },
      });
    } catch (err) {
      agentErrorObj = err;
      agentError = err instanceof Error ? err.message : "Browser agent failed";
    }

    // Proxy failures have already been retried inside runBrowserAgent; any
    // other agent failure ends the crawl, so finalize the extraction instead
    // of leaving it IN_PROGRESS for the stale checker. Cancellations surface
    // as errors too but set CANCELLED via onEvent, so only mark COMPLETE when
    // the extraction is still IN_PROGRESS.
    const isProxyFailure = isProxyError(
      agentErrorObj instanceof Error ? agentErrorObj : agentError ?? undefined
    );
    if (agentErrorObj && !isProxyFailure) {
      const latest = await findExtractionById(extractionId);
      if (latest && latest.status === ExtractionStatus.IN_PROGRESS) {
        await publicLog(
          job,
          logger,
          statusLog(
            `Agent stopped with an error (${agentError}); marking extraction as complete.`
          )
        );
        await updateExtraction(extractionId, {
          status: ExtractionStatus.COMPLETE,
        });
      }
    }

    const agentUsage =
      agentResult?.usage ??
      (agentErrorObj ? agentUsageFromError(agentErrorObj) : undefined);
    if (agentUsage) {
      await logAgenticCrawlUsage(
        extractionId,
        datasetId,
        model,
        agentUsage
      );
    }

    await sweepOrphanedCrawlPages(extractionId, crawlStep.id);

    const registeredCount = await countRegisteredCrawlPages(
      crawlStep.id,
      extractionId
    );

    if (agentResult) {
      await publicLog(
        job,
        logger,
        statusLog(
          `Agent finished (${agentResult.numTurns} turns, $${agentResult.totalCostUsd.toFixed(4)}). Pages registered: ${registeredCount}.`
        )
      );
    }

    if (registeredCount === 0) {
      const message =
        agentError ??
        "Agentic crawl finished without registering any detail pages.";
      await publicLog(job, logger, statusLog(message));
      await mergeJobProgress(job, {
        status: "failure",
        message,
        pagesRegistered: 0,
      });
      throw new Error(`${logPrefix} ${message}`);
    }

    if (agentError) {
      await publicLog(
        job,
        logger,
        statusLog(`Crawl stopped early (${agentError}); partial results kept.`)
      );
      await mergeJobProgress(job, {
        status: "success",
        message: `Partial crawl: ${registeredCount} page(s) registered.`,
        pagesRegistered: registeredCount,
      });
      return;
    }

    await mergeJobProgress(job, {
      status: "success",
      message: `Agentic crawl registered ${registeredCount} page(s).`,
      pagesRegistered: registeredCount,
    });
  }
);
