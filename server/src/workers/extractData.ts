import {
  createProcessor,
  ExtractDataJob,
  ExtractDataProgress,
  Queues,
  submitJobs,
} from ".";
import { createDataItem, findDataset } from "../data/datasets";
import {
  countParentNodesOfCrawlSteps,
  createExtractionLogSafe,
  createStepAndPages,
  extractionExists,
  findPageForJob,
  updatePage,
} from "../data/extractions";
import {
  getSqliteTimestamp,
  readMarkdownContent,
  readScreenshot,
} from "../data/schema";

import {
  CatalogueType,
  ExtractionStatus,
  FetchFailureReason,
  PageStatus,
  LogLevel,
  PageType,
  ProviderModel,
  Step,
} from "../../../common/types";
import { getCatalogueTypeDefinition } from "../extraction/catalogueTypes";
import { resolveCrawlPageUrl } from "../extraction/crawlPageUrl";
import { DatasetNotFoundError, PermanentError } from "../extraction/permanentError";
import { exploreAdditionalPages } from "../extraction/llm/exploreAdditionalPages";
import { runEntityExtraction } from "../extraction/runEntityExtraction";
import getLogger from "../logging";
import { attachWorkerCatchContext } from "../workerAirbrakeNotice";

const logger = getLogger("workers.extractData");

function getExtractionFailureReason(err: unknown): FetchFailureReason {
  const statusError = err as { status?: unknown };
  const responseStatus =
    typeof statusError.status === "number" ? statusError.status : undefined;
  const reason =
    err instanceof Error
      ? err.message || `Generic failure: ${err.constructor.name}`
      : `Unknown error: ${String(err)}`;

  return {
    responseStatus,
    reason,
  };
}

export default createProcessor<ExtractDataJob, ExtractDataProgress>(
  async function extractData(job) {
    if (!(await extractionExists(job.data.extractionId))) {
      return;
    }
    try {
      let crawlPage = await findPageForJob(job.data.crawlPageId);

      if (crawlPage.extraction.status == ExtractionStatus.CANCELLED) {
        logger.info(
          `Extraction ${crawlPage.extractionId} was cancelled; aborting`
        );
        return;
      }

        await updatePage(crawlPage.id, {
        dataExtractionStartedAt: getSqliteTimestamp(),
      });

      const dataset = await findDataset(
        job.data.datasetId
      );

      if (!dataset) throw new DatasetNotFoundError("Could not find dataset");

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

      const catalogueType = crawlPage.extraction.recipe.catalogue
        .catalogueType as CatalogueType;
      const entityDef = getCatalogueTypeDefinition(catalogueType);
      const pageUrl = await resolveCrawlPageUrl(crawlPage);
      const extractionOptions = {
        url: pageUrl,
        content,
        screenshot,
        catalogueType,
        modelOverride: (crawlPage.extraction.model ?? undefined) as
          | ProviderModel
          | undefined,
        logApiCalls: {
          extractionId: crawlPage.extractionId,
          datasetId: dataset.id,
          crawlPageId: crawlPage.id,
        },
      };

      let extractedEntityCount = 0;

      for await (const {
        entity,
        textInclusion,
      } of runEntityExtraction(extractionOptions)) {
        await createDataItem(
          crawlPage.id,
          dataset.id,
          entity,
          textInclusion
        );
        extractedEntityCount++;

        // If we're dealing with large amount of entities in the same doc,
        // check for cancelation every 2 entities
        if (extractedEntityCount % 2 === 0) {
          crawlPage = await findPageForJob(crawlPage.id);
          if (crawlPage.extraction.status == ExtractionStatus.CANCELLED) {
            logger.info(
              `Extraction ${crawlPage.extractionId} was cancelled; aborting`
            );
            return;
          }
        }
      }

      await updatePage(crawlPage.id, {
        status:
          extractedEntityCount > 0
            ? PageStatus.SUCCESS
            : PageStatus.EXTRACTED_NO_DATA,
      });

      if (extractedEntityCount > 0 && entityDef.exploreDuringExtraction) {
        const pageDepth = await countParentNodesOfCrawlSteps(
          crawlPage.crawlStepId
        );
        if (pageDepth > 8) {
          logger.info(
            `Not adding new pages, crawling new pages limited to 8 levels relative to catalogue root.`
          );
          return;
        }

        exploreAdditionalPages(extractionOptions, catalogueType)
          .then(async ({ data: urls }) => {
            if (!urls?.length) {
              return;
            }

            const stepAndPages = await createStepAndPages({
              extractionId: crawlPage.extractionId,
              step: Step.FETCH_LINKS,
              parentStepId: crawlPage.crawlStepId,
              configuration: {
                pageType: PageType.DETAIL,
              },
              pageType: PageType.DETAIL,
              pages: urls.map((url) => ({ url })),
            });

            await submitJobs(
              Queues.FetchPage,
              stepAndPages.pages.map((page) => ({
                data: {
                  crawlPageId: page.id,
                  extractionId: crawlPage.extractionId,
                  datasetId: job.data.datasetId
                },
                options: {
                  jobId: `fetchPage.${page.id}`,
                  lifo: true,
                  delay: 1500,
                },
              }))
            );
          })
          .catch((err) => logger.error(err));
      }
    } catch (err) {
      if (!(await extractionExists(job.data.extractionId))) {
        return;
      }
      const errStr = await createExtractionLogSafe(
        job.data.extractionId,
        "Extraction failed for",
        undefined,
        err,
        LogLevel.ERROR,
        job.data.crawlPageId
      );
      logger.error(errStr);
      await updatePage(job.data.crawlPageId, {
        status: PageStatus.ERROR,
        fetchFailureReason: getExtractionFailureReason(err),
      });
      attachWorkerCatchContext(err, {
        extractionId: job.data.extractionId,
        crawlPageId: job.data.crawlPageId,
        datasetId: job.data.datasetId,
      });
      // Permanent errors (recipe config, missing dataset, catalogue type) are
      // deterministic — don't re-throw so BullMQ doesn't waste retries.
      if (err instanceof PermanentError) {
        logger.info(
          `Page ${job.data.crawlPageId} failed permanently (${(err as Error).message}); not retrying`
        );
        return;
      }
      throw err;
    }
  }
);
