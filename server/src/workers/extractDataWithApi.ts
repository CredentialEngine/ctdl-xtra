import { inspect } from "util";
import { createProcessor, ExtractDataJob, ExtractDataProgress } from ".";
import { createDataItem, findDataset } from "../data/datasets";
import {
  extractionExists,
  findPageForJob,
  updateExtraction,
  updatePage,
} from "../data/extractions";
import { crawlPages, getSqliteTimestamp } from "../data/schema";

import {
  CourseStructuredData,
  ExtractionStatus,
  PageStatus,
  TextInclusion,
} from "../../../common/types";
import { resolveExtractionService } from "../extraction/services";
import { DatasetNotFoundError, PermanentError } from "../extraction/permanentError";
import getLogger from "../logging";
import { attachWorkerCatchContext } from "../workerAirbrakeNotice";

const logger = getLogger("workers.extractDataWithApi");

function updatePageAndExtractionInProgress(
  page: typeof crawlPages.$inferSelect
) {
  return Promise.all([
    updatePage(page.id, {
      status: PageStatus.IN_PROGRESS,
      dataExtractionStartedAt: getSqliteTimestamp(),
    }),
    updateExtraction(page.extractionId, {
      status: ExtractionStatus.IN_PROGRESS,
    }),
  ]);
}

function updatePageAndExtractionAsComplete(
  page: typeof crawlPages.$inferSelect,
  courseCount: number
) {
  return Promise.all([
    updatePage(page.id, {
      status:
        courseCount > 0 ? PageStatus.SUCCESS : PageStatus.EXTRACTED_NO_DATA,
    }),
    updateExtraction(page.extractionId, {
      status: ExtractionStatus.COMPLETE,
      completionStats: {
        generatedAt: String(getSqliteTimestamp()),
        steps: [
          {
            extractions: {
              attempted: 1,
              succeeded: 1,
              courses: courseCount,
            },
            downloads: {
              attempted: 1,
              succeeded: 1,
              total: 1,
            },
          },
        ],
      },
    }),
  ]);
}

function updatePageAndExtractionWithError(
  page: typeof crawlPages.$inferSelect,
  error: any
) {
  return Promise.all([
    updatePage(page.id, {
      status: PageStatus.ERROR,
      fetchFailureReason: {
        reason: String(error),
        responseStatus: 1,
      },
    }),
    updateExtraction(page.extractionId, {
      status: ExtractionStatus.CANCELLED,
    }),
  ]);
}

export default createProcessor<ExtractDataJob, ExtractDataProgress>(
  async function extractDataWithApi(job) {
    if (!(await extractionExists(job.data.extractionId))) {
      return;
    }
    let crawlPage: Awaited<ReturnType<typeof findPageForJob>>;
    try {
      crawlPage = await findPageForJob(job.data.crawlPageId);
    } catch (err) {
      if (!(await extractionExists(job.data.extractionId))) {
        return;
      }
      throw err;
    }

    if (crawlPage.extraction.status == ExtractionStatus.CANCELLED) {
      logger.info(
        `Extraction ${crawlPage.extractionId} was cancelled; aborting`
      );
      return;
    }

    try {
      await updatePageAndExtractionInProgress(crawlPage);
      const dataset = await findDataset(
        job.data.datasetId
      );

      if (!dataset) throw new DatasetNotFoundError("Could not find or create dataset");

      let totalCourses = 0;
      const extractionService = resolveExtractionService(
        crawlPage.extraction.recipe
      );

      const incl = { full: true };
      const fullTextInclusion: TextInclusion<CourseStructuredData> = {
        course_description: incl,
        course_id: incl,
        course_name: incl,
        course_ceu_credits: incl,
        course_credits_max: incl,
        course_credits_min: incl,
        course_credits_type: incl,
        course_prerequisites: incl,
      };

      await extractionService.extractData(
        crawlPage.extraction.recipe,
        async (resultBatch) => {
          for (const course of resultBatch) {
            await createDataItem(
              crawlPage.id,
              dataset.id,
              course,
              fullTextInclusion
            );
            totalCourses++;
          }
          return true; // continue supplying batches
        }
      );

      await updatePageAndExtractionAsComplete(crawlPage, totalCourses);
    } catch (err) {
      if (!(await extractionExists(job.data.extractionId))) {
        return;
      }
      logger.error(inspect(err));
      await updatePageAndExtractionWithError(crawlPage, err);

      attachWorkerCatchContext(err, {
        extractionId: job.data.extractionId,
        crawlPageId: job.data.crawlPageId,
        datasetId: job.data.datasetId,
        url: crawlPage.url,
      });
      // Permanent errors (recipe config, missing dataset, catalogue type) are
      // deterministic — don't re-throw so BullMQ doesn't waste retries.
      if (err instanceof PermanentError) {
        logger.info(
          `Page ${crawlPage.url} failed permanently (${(err as Error).message}); not retrying`
        );
        return;
      }
      throw err;
    }
  }
);
