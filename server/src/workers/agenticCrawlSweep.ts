import { PageStatus } from "../../../common/types";
import { findPages, updatePage } from "../data/extractions";
import { getSqliteTimestamp } from "../data/schema";
import { getPageIdsWithExistingJobs } from ".";
import getLogger from "../logging";

const logger = getLogger("workers.agenticCrawlSweep");

/**
 * Resolve pages left in transient states once the agentic crawl job has
 * ended, so the extraction completion parity check
 * (extractions.attempted == downloads.succeeded over DETAIL pages) can pass:
 *
 * - IN_PROGRESS: registration never completed and no content was stored.
 *   Marked EXTRACTED_NO_DATA; dataExtractionStartedAt is set as well because
 *   the completion stats only count a DETAIL page as an attempted extraction
 *   when that field is present.
 * - DOWNLOADED: content was stored but its ExtractData job is gone (failed or
 *   never enqueued). Marked ERROR so it shows as failed and can be retried
 *   via "Retry failed items".
 *
 * Pages that still have a pending or active ExtractData job are left alone.
 */
export async function sweepOrphanedCrawlPages(
  extractionId: number,
  crawlStepId: number
): Promise<void> {
  const pages = (await findPages(crawlStepId)).filter(
    (page) =>
      page.status === PageStatus.IN_PROGRESS ||
      page.status === PageStatus.DOWNLOADED
  );
  if (pages.length === 0) {
    return;
  }

  const { extractDataPageIds } = await getPageIdsWithExistingJobs(extractionId);

  for (const page of pages) {
    if (extractDataPageIds.has(page.id)) {
      logger.info(
        `Page ${page.id} (${page.status}) still has a pending extraction job; skipping`
      );
      continue;
    }

    if (page.status === PageStatus.IN_PROGRESS) {
      await updatePage(page.id, {
        status: PageStatus.EXTRACTED_NO_DATA,
        dataExtractionStartedAt: getSqliteTimestamp(),
      });
      logger.info(`Marked orphaned page ${page.id} as EXTRACTED_NO_DATA`);
    } else {
      await updatePage(page.id, {
        status: PageStatus.ERROR,
      });
      logger.info(`Marked orphaned page ${page.id} as ERROR`);
    }
  }
}
