import { deepEqual } from "fast-equals";
import {
  createProcessor,
  detectExtractionJobs,
  JobWithProgress,
  Queues,
  UpdateExtractionCompletionJob,
  UpdateExtractionCompletionProgress,
} from ".";
import {
  CompletionStats,
  CostCallSite,
  CostSummary,
  ExtractionStatus,
  PageStatus,
  ProviderModel,
  StepCompletionStats,
} from "../../../common/types";
import { SETTING_DEFAULTS } from "../constants";
import { findLatestDataset } from "../data/datasets";
import {
  createExtractionAuditLog,
  findExtractionById,
  findExtractionStartUserId,
  getApiCallSummary,
  getStepStats,
  updateExtraction,
} from "../data/extractions";
import { findSetting } from "../data/settings";
import { sendEmailToAll } from "../email";
import ExtractionComplete from "../emails/extractionComplete";
import getLogger from "../logging";
import { estimateCost } from "../llm/LLMProviderApi";

const logger = getLogger("workers.updateExtractionCompletion");

async function getStepCompletionStats(
  extraction: NonNullable<Awaited<ReturnType<typeof findExtractionById>>>
) {
  const stats: StepCompletionStats[] = [];

  const latestDataset = await findLatestDataset(extraction.id);
  if (!latestDataset) {
    return stats;
  }

  for (const step of extraction.crawlSteps || []) {
    const rawStepStats = await getStepStats(latestDataset.id, step.id);
    let downloadsTotal = 0,
      downloadsAttempted = 0,
      downloadsSucceeded = 0,
      extractionsAttempted = 0,
      extractionsSucceeded = 0,
      extractionsCourses = 0;
    for (const rawPageStats of rawStepStats) {
      downloadsTotal += 1;
      if (
        rawPageStats.status == PageStatus.DOWNLOADED ||
        rawPageStats.status == PageStatus.SUCCESS ||
        rawPageStats.status == PageStatus.EXTRACTED_NO_DATA
      ) {
        downloadsAttempted += 1;
        downloadsSucceeded += 1;
      } else if (rawPageStats.status == PageStatus.ERROR) {
        downloadsAttempted += 1;
      }

      if (
        rawPageStats.dataExtractionStartedAt &&
        (rawPageStats.status == PageStatus.SUCCESS ||
          rawPageStats.status == PageStatus.EXTRACTED_NO_DATA)
      ) {
        extractionsAttempted += 1;
        if (rawPageStats.dataItemCount > 0) {
          extractionsSucceeded += 1;
          extractionsCourses += rawPageStats.dataItemCount;
        }
      }
    }
    stats.push({
      downloads: {
        total: downloadsTotal,
        attempted: downloadsAttempted,
        succeeded: downloadsSucceeded,
      },
      extractions: {
        attempted: extractionsAttempted,
        succeeded: extractionsSucceeded,
        courses: extractionsCourses,
      },
    });
  }
  return stats;
}

async function removeSelf(
  job: JobWithProgress<
    UpdateExtractionCompletionJob,
    UpdateExtractionCompletionProgress
  >
) {
  logger.info(`Removing repeatable job ${job.repeatJobKey}`);
  return Queues.UpdateExtractionCompletion.removeRepeatableByKey(
    job.repeatJobKey!
  );
}

async function computeCosts(
  extraction: NonNullable<Awaited<ReturnType<typeof findExtractionById>>>
) {
  const apiCallSummary = await getApiCallSummary(extraction.id);

  let totalInputTokens = 0;
  let totalOutputTokens = 0;
  const callSites: CostCallSite[] = [];

  for (const summary of apiCallSummary) {
    totalInputTokens += summary.totalInputTokens;
    totalOutputTokens += summary.totalOutputTokens;
    const storedCostUsd = summary.totalCostUsd ?? null;
    callSites.push({
      callSite: summary.callSite,
      model: summary.model as ProviderModel,
      totalInputTokens: summary.totalInputTokens,
      totalOutputTokens: summary.totalOutputTokens,
      totalCostUsd: storedCostUsd ?? undefined,
      estimatedCost:
        storedCostUsd != null
          ? storedCostUsd
          : estimateCost(
              summary.model as ProviderModel,
              summary.totalInputTokens,
              summary.totalOutputTokens
            ),
    });
  }

  const costSummary: CostSummary = {
    totalInputTokens,
    totalOutputTokens,
    callSites,
    estimatedCost: callSites.reduce((sum, site) => sum + site.estimatedCost, 0),
  };

  return costSummary;
}

async function computeCompletionStats(
  extraction: NonNullable<Awaited<ReturnType<typeof findExtractionById>>>
) {
  const stepStats = await getStepCompletionStats(extraction);
  const costStats = await computeCosts(extraction);
  const completionStats: CompletionStats = {
    generatedAt: new Date().toISOString(),
    steps: stepStats,
    costs: costStats,
  };
  return { stepStats, costStats, completionStats };
}

async function afterExtractionComplete(
  extraction: NonNullable<Awaited<ReturnType<typeof findExtractionById>>>,
  job: JobWithProgress<
    UpdateExtractionCompletionJob,
    UpdateExtractionCompletionProgress
  > | null
) {
  if (job) await removeSelf(job);
  if (job) {
    const triggeredByUserId = await findExtractionStartUserId(extraction.id);
    await sendEmailToAll(
      ExtractionComplete,
      {
        extractionId: extraction.id,
        recipeId: extraction.recipeId,
        catalogueId: extraction.recipe.catalogueId,
        catalogueName: extraction.recipe.catalogue.name,
        url: extraction.recipe.url,
        completionStats: extraction.completionStats!,
        createdAt: extraction.createdAt.toISOString(),
        stale: extraction.status == ExtractionStatus.STALE,
      },
      `Extraction #${extraction.id} has finished`,
      { triggeredByUserId }
    );
  }
}

async function handleStaleExtraction(
  extraction: NonNullable<Awaited<ReturnType<typeof findExtractionById>>>,
  staleMs: number,
  job: JobWithProgress<
    UpdateExtractionCompletionJob,
    UpdateExtractionCompletionProgress
  > | null
) {
  const allStepsCompleted = extraction.completionStats!.steps.every(
    (s) =>
      s.downloads.attempted == s.downloads.total &&
      s.extractions.attempted == s.downloads.succeeded
  );
  const status = allStepsCompleted
    ? ExtractionStatus.COMPLETE
    : ExtractionStatus.STALE;

  const waitForCompletionMs = 5 * 60 * 1000;
  const waitForStaleMs = 4 * 60 * 60 * 1000;

  if (status == ExtractionStatus.COMPLETE) {
    if (staleMs < waitForCompletionMs) {
      const remainingTime = (waitForCompletionMs - staleMs) / 1000;
      logger.info(
        `No changes for extraction ${extraction.id}, looks complete; waiting ${remainingTime}s`
      );
      return;
    } else {
      const shouldKeepWaiting = await detectExtractionJobs(extraction.id);
      if (shouldKeepWaiting) {
        logger.info(
          `No changes for extraction ${extraction.id}, there are pending jobs; waiting`
        );
        return;
      }
      logger.info(`Found no pending jobs for extraction ${extraction.id}`);
    }
  } else if (status == ExtractionStatus.STALE && staleMs < waitForStaleMs) {
    const remainingTime = (waitForStaleMs - staleMs) / 1000;
    logger.info(
      `No changes for extraction ${extraction.id}, looks incomplete; waiting ${remainingTime}s`
    );
    return;
  }

  logger.info(`Marking extraction ${extraction.id} as ${status}`);
  extraction.status = status;
  await updateExtraction(extraction.id, {
    status,
  });
  return afterExtractionComplete(extraction, job);
}

export type RunUpdateExtractionCompletionJob =
  | JobWithProgress<
      UpdateExtractionCompletionJob,
      UpdateExtractionCompletionProgress
    >
  | null;

/**
 * Full completion stats update logic: compute stats, enforce budget, handle
 * stale extractions, update DB. Callable from the BullMQ processor or scripts.
 *
 * @param extractionId - Extraction to update
 * @param job - When provided (processor), runs removeSelf and sendEmailToAll.
 *              When null (script), skips Redis/email.
 */
export async function runUpdateExtractionCompletion(
  extractionId: number,
  job: RunUpdateExtractionCompletionJob = null
) {
  const extraction = await findExtractionById(extractionId);
  if (!extraction) {
    if (job) await removeSelf(job);
    return { extractionId, skipped: true as const, reason: "NOT_FOUND" };
  }
  if (
    extraction.status == ExtractionStatus.COMPLETE ||
    extraction.status == ExtractionStatus.CANCELLED
  ) {
    if (job) await removeSelf(job);
    return { extractionId, skipped: true as const, reason: "COMPLETE or CANCELLED" };
  }

  logger.info(`Updating completion for extraction ${extraction.id}`);

  const { stepStats, costStats, completionStats } =
    await computeCompletionStats(extraction);
  const currentDate = new Date();

  // Enforce budget: cancel extraction if estimated cost exceeds max budget
  const maxBudgetSetting = await findSetting<number>("MAX_EXTRACTION_BUDGET");
  const maxBudget =
    maxBudgetSetting?.value ?? SETTING_DEFAULTS.MAX_EXTRACTION_BUDGET;
  if (
    typeof maxBudget === "number" &&
    maxBudget >= 0 &&
    costStats.estimatedCost > maxBudget
  ) {
    logger.warn(
      `Cancelling extraction ${extraction.id} due to budget overage: $${costStats.estimatedCost.toFixed(
        4
      )} > $${maxBudget}`
    );
    await updateExtraction(extraction.id, {
      status: ExtractionStatus.CANCELLED,
      completionStats,
    });
    await createExtractionAuditLog(
      extraction.id,
      null,
      "CANCEL",
      `Budget setting of ${maxBudget} was exceeded.`
    );
    if (job) await removeSelf(job);
    return { extractionId, stepStats, costStats, completionStats, cancelled: true };
  }

  // If there's a preexisting completionStats value, check if it changed
  if (extraction.completionStats) {
    const stale = deepEqual(stepStats, extraction.completionStats.steps);
    if (stale) {
      const timeDiff = Math.abs(
        currentDate.getTime() -
          new Date(extraction.completionStats.generatedAt).getTime()
      );
      await handleStaleExtraction(extraction, timeDiff, job);
      return { extractionId, stepStats, costStats, completionStats, stale: true };
    }
  }

  logger.info(`Detected changes for extraction ${extraction.id}; updating`);
  await updateExtraction(extraction.id, { completionStats });
  return { extractionId, stepStats, costStats, completionStats };
}

export default createProcessor<
  UpdateExtractionCompletionJob,
  UpdateExtractionCompletionProgress
>(async function updateExtractionCompletion(job) {
  await runUpdateExtractionCompletion(job.data.extractionId, job);
});
