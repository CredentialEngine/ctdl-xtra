import { v4 as uuidv4 } from "uuid";
import { DelayedError } from "bullmq";
import {
  createProcessor,
  DelayOptions,
  FetchPageJob,
  FetchPageProgress,
  getRedisConnection,
  JobWithProgress,
  Queues,
  submitJob,
  submitJobs,
} from ".";
import {
  CatalogueType,
  ExtractionStatus,
  FetchFailureReason,
  LogLevel,
  PageStatus,
  PageType,
  PaginationConfiguration,
  RecipeConfiguration,
  Step,
} from "../../../common/types";
import {
  createExtractionLogSafe,
  createStepAndPages,
  extractionExists,
  findPageByUrl,
  findPageForJob,
  updateExtraction,
  updatePage,
} from "../data/extractions";
import { attachWorkerCatchContext } from "../workerAirbrakeNotice";
import {
  readMarkdownContent,
  readScreenshot,
  storeContent,
  storeScreenshot,
} from "../data/schema";
import { BrowserFetchError, fetchBrowserPage, simplifiedMarkdown } from "../extraction/browser";
import { discoverDynamicLinks } from "../extraction/dynamicLinkDiscovery";
import { PermanentError, RecipeConfigurationError } from "../extraction/permanentError";
import { SelectorError } from "../extraction/selectorError";
import {
  resolveCrawlPageBaseUrl,
  resolveCrawlPageUrl,
} from "../extraction/crawlPageUrl";
import { detectPageCount } from "../extraction/llm/detectPageCount";
import { createUrlExtractor } from "../extraction/llm/detectUrlRegexp";
import { findRule, isUrlAllowedForRule } from "../extraction/robotsParser";
import getLogger from "../logging";
import { isProxyError } from "../utils";

const logger = getLogger("workers.fetchPage");
const redis = getRedisConnection();

/** Safety net: how many times a job may re-delay itself while the crawl-lock is held. */
const MAX_LOCK_WAITS = +(process.env.FETCH_PAGE_MAX_LOCK_WAITS ?? 100);

/**
 * Releases the crawl-lock only if the caller still owns it.
 *
 * Plain "GET then DEL" is two separate commands, and another worker can run
 * between them: if a fetch outlives the lock's TTL, the key expires on its own
 * and a different worker acquires the lock with its own token. The slow
 * worker's DEL would then wipe the *new* holder's lock, leaving the domain
 * unprotected. This script runs atomically in Redis — no command can interleave
 * between its GET and its DEL — and compares the stored value against the
 * caller's unique token, deleting the key only when they match. A worker can
 * therefore never release a lock it no longer owns.
 */
const RELEASE_LOCK_SCRIPT =
  "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end";

export const constructPaginatedUrls = (
  configuration: PaginationConfiguration
) => {
  const urlPattern = configuration.urlPattern.trim();
  if (!urlPattern) {
    throw new RecipeConfigurationError("Pagination URL pattern cannot be empty");
  }

  const urls = [];
  if (configuration.urlPatternType == "offset") {
    // TODO: implement offset logic
    return [];
  } else if (configuration.urlPatternType == "page_num") {
    if (!urlPattern.includes("{page_num}")) {
      throw new RecipeConfigurationError(
        `Pagination URL pattern must include {page_num}: ${urlPattern}`
      );
    }

    const startPage = configuration.startPage ?? 1;
    const endPage = startPage + configuration.totalPages - 1;
    for (let i = startPage; i <= endPage; i++) {
      urls.push(urlPattern.replace("{page_num}", i.toString()));
    }
    return urls;
  } else {
    throw new RecipeConfigurationError("Unknown pagination pattern type");
  }
};

async function enqueueExtraction(
  datasetId: number,
  crawlPage: Awaited<ReturnType<typeof findPageForJob>>
) {
  logger.info(`Enqueuing extraction for page ${crawlPage.url}`);
  return submitJob(
    Queues.ExtractData,
    { crawlPageId: crawlPage.id, extractionId: crawlPage.extractionId, datasetId },
    `extractData.${crawlPage.id}`
  );
}

async function enqueuePages(
  configuration: RecipeConfiguration,
  datasetId: number,
  crawlPage: Awaited<ReturnType<typeof findPageForJob>>,
  catalogueType: CatalogueType,
  delayOptions: DelayOptions
) {
  logger.info(`Enqueuing page fetches for page ${crawlPage.url}`);

  constructPaginatedUrls(configuration.pagination!);

  const pageCount = await detectPageCount(
    {
      content: await readMarkdownContent(
        crawlPage.extractionId,
        crawlPage.crawlStepId,
        crawlPage.id
      ),
      screenshot: await readScreenshot(
        crawlPage.extractionId,
        crawlPage.crawlStepId,
        crawlPage.id
      ),
      logApiCalls: {
        extractionId: crawlPage.extractionId,
        crawlPageId: crawlPage.id,
      },
      url: crawlPage.url,
      catalogueType,
    },
    configuration.pagination!.urlPattern,
    configuration.pagination!.urlPatternType
  );

  const totalPages =
    pageCount?.totalPages ?? configuration.pagination!.totalPages;
  if (!Number.isFinite(totalPages) || totalPages < 1) {
    throw new RecipeConfigurationError("Couldn't determine page count for paginated page");
  }
  if (!pageCount) {
    logger.info(
      `Using recipe totalPages (${totalPages}) as fallback; LLM did not detect page count for ${crawlPage.url}`
    );
  }

  const updatedPagination = {
    ...configuration.pagination!,
    totalPages,
  };

  const pageUrls = constructPaginatedUrls(updatedPagination);

  if (!pageUrls.length) {
    logger.info(`No paginated pages found for page ${crawlPage.url}`);
    return;
  }

  const stepAndPages = await createStepAndPages({
    extractionId: crawlPage.extractionId,
    step: Step.FETCH_PAGINATED,
    parentStepId: crawlPage.crawlStepId,
    configuration,
    pageType: configuration.pageType,
    pages: pageUrls.map((url) => ({ url })),
  });

  await submitJobs(
    Queues.FetchPage,
    stepAndPages.pages.map((page) => ({
      data: { crawlPageId: page.id, extractionId: crawlPage.extractionId, datasetId },
      options: { jobId: `fetchPage.${page.id}`, lifo: true },
    })),
    delayOptions
  );
}

export async function processLinks(
  configuration: RecipeConfiguration,
  datasetId: number,
  crawlPage: Awaited<ReturnType<typeof findPageForJob>>,
  delayOptions: DelayOptions
) {
  logger.info(`Processing links for page ${crawlPage.url}`);

  let urls: string[] = [];

  if (configuration.clickSelector) {
    logger.info(
      `Using click-based discovery with selector ${configuration.clickSelector}`
    );
    const discovered = await discoverDynamicLinks({
      rootUrl: crawlPage.url,
      selector: configuration.clickSelector,
      clickOptions: configuration.clickOptions,
      pageSetup: configuration.pageSetup,
    });
    for (const url of discovered) {
      const page = await findPageByUrl(crawlPage.extractionId, url);
      if (!page) {
        urls.push(url);
      } else {
        logger.info(`Skipping ${url} because it has already been fetched`);
      }
    }
  } else if (configuration.linkRegexp) {
    const regexp = new RegExp(configuration.linkRegexp, "g");
    const extractor = createUrlExtractor(regexp);
    const content = await readMarkdownContent(
      crawlPage.extractionId,
      crawlPage.crawlStepId,
      crawlPage.id
    );
    const extractedUrls = await extractor(crawlPage.url, content, configuration.exactLinkPatternMatch);
    for (const url of extractedUrls) {
      if (!url) {
        continue;
      }
      const page = await findPageByUrl(crawlPage.extractionId, url);
      if (!page) {
        urls.push(url);
      } else {
        logger.info(`Skipping ${url} because it has already been fetched`);
      }
    }
  } else {
    logger.info(`No link discovery configured for ${crawlPage.url}`);
  }

  if (!urls.length) {
    logger.info(`No URLs found for page ${crawlPage.url}`);
    return;
  }

  const stepAndPages = await createStepAndPages({
    extractionId: crawlPage.extractionId,
    step: Step.FETCH_LINKS,
    parentStepId: crawlPage.crawlStepId,
    configuration: configuration.links!,
    pageType: configuration.links!.pageType,
    pages: urls.map((url) => ({ url })),
  });

  await submitJobs(
    Queues.FetchPage,
    stepAndPages.pages.map((page) => ({
      data: {
        crawlPageId: page.id,
        extractionId: crawlPage.extractionId,
        datasetId
      },
      options: {
        jobId: `fetchPage.${page.id}`,
        lifo: true,
      },
    })),
    delayOptions
  );
}

const processNextStep = async (
  datasetId: number,
  crawlPage: Awaited<ReturnType<typeof findPageForJob>>,
  delayOptions: DelayOptions
) => {
  const configuration = crawlPage.crawlStep
    .configuration as RecipeConfiguration;
  const currentStep = crawlPage.crawlStep.step;
  const catalogueType = crawlPage.extraction.recipe.catalogue
    .catalogueType as CatalogueType;

  if (configuration.pagination && currentStep != Step.FETCH_PAGINATED) {
    return enqueuePages(configuration, datasetId, crawlPage, catalogueType, delayOptions);
  }

  if (configuration.pageType == PageType.DETAIL) {
    return enqueueExtraction(datasetId, crawlPage);
  }

  if (!configuration.links) {
    throw new RecipeConfigurationError(
      "Don't know what to do - no links and no matching page type"
    );
  }

  await processLinks(configuration, datasetId, crawlPage, delayOptions);
};

interface ClassifiedError {
  failureReason: FetchFailureReason;
  /** Permanent failures (4xx, selector errors) should not be retried by BullMQ. */
  isPermanent: boolean;
}

function classifyFetchError(err: unknown): ClassifiedError {
  if (err instanceof BrowserFetchError) {
    const is4xx = err.status >= 400 && err.status < 500 && !isProxyError(err);
    return {
      failureReason: { responseStatus: err.status, reason: err.uiMessage() },
      isPermanent: is4xx,
    };
  }

  if (err instanceof SelectorError) {
    return {
      failureReason: {
        reason: err.message,
        selectorType: err.selectorType,
        selector: err.selector,
      },
      isPermanent: true,
    };
  }

  if (err instanceof PermanentError) {
    return {
      failureReason: { reason: err.message },
      isPermanent: true,
    };
  }

  const reason =
    err instanceof Error
      ? err.message || `Generic failure: ${err.constructor.name}`
      : `Unknown error: ${String(err)}`;

  return { failureReason: { reason }, isPermanent: false };
}

export const performJob = async (
  job: JobWithProgress<FetchPageJob, FetchPageProgress>,
  crawlPage: Awaited<ReturnType<typeof findPageForJob>>,
  delayOptions: DelayOptions
) => {
  if (crawlPage.extraction.status == ExtractionStatus.CANCELLED) {
    logger.info(`Extraction ${crawlPage.extractionId} was cancelled; aborting`);
    return;
  }

  if (crawlPage.crawlStep.step == Step.FETCH_ROOT) {
    await updateExtraction(crawlPage.extractionId, {
      status: ExtractionStatus.IN_PROGRESS,
    });
  }

  try {
    logger.info(`Loading ${crawlPage.url}`);
    await updatePage(crawlPage.id, { status: PageStatus.IN_PROGRESS });

    const configuration = crawlPage.crawlStep.configuration as RecipeConfiguration;
    const rootConfiguration = crawlPage.extraction.recipe
      .configuration as RecipeConfiguration | undefined;

    const baseUrl = await resolveCrawlPageBaseUrl(crawlPage);

    const page = await fetchBrowserPage({
      url: crawlPage.url,
      skipProxy: false,
      pageLoadWaitTime: rootConfiguration?.pageLoadWaitTime,
      pageSetup: configuration.pageSetup,
      baseUrl,
    });

    if (!page.content) {
      throw new Error(`Could not fetch URL ${crawlPage.url}`);
    }

    // Store raw HTML and screenshot before any selector-based processing so the
    // content is available for debugging even when a CSS selector fails.
    crawlPage.screenshot = await storeScreenshot(
      crawlPage.extractionId,
      crawlPage.crawlStepId,
      crawlPage.id,
      page.screenshot
    );
    crawlPage.content = await storeContent(
      crawlPage.extractionId,
      crawlPage.crawlStepId,
      crawlPage.id,
      page.content,
      "" // markdownContent placeholder; updated below if selector succeeds
    );
    await updatePage(crawlPage.id, {
      content: crawlPage.content,
      screenshot: crawlPage.screenshot,
    });

    const contentSelector = configuration.contentSelector;
    const markdownContent = await simplifiedMarkdown(page.content, contentSelector);
    // Re-store with the actual markdown content now that the selector succeeded.
    crawlPage.content = await storeContent(
      crawlPage.extractionId,
      crawlPage.crawlStepId,
      crawlPage.id,
      page.content,
      markdownContent
    );
    await updatePage(crawlPage.id, { content: crawlPage.content });
    await processNextStep(job.data.datasetId, crawlPage, delayOptions);
    await updatePage(crawlPage.id, {
      status: PageStatus.DOWNLOADED,
    });
  } catch (err) {
    const { failureReason, isPermanent } = classifyFetchError(err);

    await updatePage(crawlPage.id, {
      status: PageStatus.ERROR,
      fetchFailureReason: failureReason,
    });

    // Permanent failures (4xx client errors, CSS selector errors) complete without
    // re-throwing so BullMQ doesn't retry them. Transient errors re-throw for retry.
    if (isPermanent) {
      logger.info(
        `Page ${crawlPage.url} failed permanently (${failureReason.reason}); marking as failed without retry`
      );
      return;
    }

    logger.info(`Throwing error for ${crawlPage.url} - BullMQ will retry`);
    attachWorkerCatchContext(err, {
      extractionId: crawlPage.extractionId,
      crawlPageId: crawlPage.id,
      datasetId: job.data.datasetId,
      url: crawlPage.url,
      responseStatus: err instanceof BrowserFetchError ? err.status : undefined,
      ...(err instanceof BrowserFetchError
        ? err.proxyUrl
          ? { proxyUrl: err.proxyUrl }
          : { directConnection: true }
        : {}),
    });
    throw err;
  }
};

export default createProcessor<FetchPageJob, FetchPageProgress>(
  async (job: JobWithProgress<FetchPageJob, FetchPageProgress>) => {
    if (!(await extractionExists(job.data.extractionId))) {
      return;
    }
    try {
      const crawlPage = await findPageForJob(job.data.crawlPageId);

      const delayOptions: DelayOptions = {
        delayInterval: 3000,
        startWithDelay: 0,
      };

    const absoluteUrl = await resolveCrawlPageUrl(crawlPage);

    const robotsTxt = crawlPage.extraction.recipe.acknowledgedSkipRobotsTxt
      ? undefined
      : crawlPage.extraction.recipe.robotsTxt || undefined;

    if (robotsTxt) {
      const robotsRule = findRule(robotsTxt, "*");
      if (
        robotsRule &&
        isUrlAllowedForRule(robotsRule, absoluteUrl) &&
        robotsRule.crawlDelay &&
        robotsRule.crawlDelay > 0
      ) {
        delayOptions.delayInterval = robotsRule.crawlDelay * 1000;
      }
    }

    const domain = new URL(absoluteUrl).hostname;
    const lockKey = `crawl-lock:${domain}`;
    const lockToken = uuidv4();

    // Attempt to acquire the lock atomically
    const lockAcquired = await redis.set(
      lockKey,
      lockToken,
      "PX",
      delayOptions.delayInterval,
      "NX"
    );

    if (!lockAcquired) {
      // Lock is held by another worker
      const remainingCooldownMillis = await redis.pttl(lockKey);
      const delay =
        remainingCooldownMillis > 0
          ? remainingCooldownMillis
          : delayOptions.delayInterval;

      const lockWaitCount = (job.data.lockWaitCount ?? 0) + 1;
      if (lockWaitCount > MAX_LOCK_WAITS) {
        logger.warn(
          `Page ${crawlPage.url} exceeded ${MAX_LOCK_WAITS} crawl-lock waits for domain ${domain}; giving up`
        );
        await updatePage(crawlPage.id, {
          status: PageStatus.ERROR,
          fetchFailureReason: {
            reason: `Exceeded ${MAX_LOCK_WAITS} crawl-lock waits for domain ${domain}`,
          },
        });
        return;
      }

      logger.trace(
        `Domain ${domain} locked. Re-delaying ${crawlPage.url} by ${delay}ms (wait ${lockWaitCount}/${MAX_LOCK_WAITS}).`
      );
      await job.updateData({ ...job.data, lockWaitCount });
      await job.moveToDelayed(Date.now() + delay, job.token);
      throw new DelayedError();
    }

    try {
      logger.info(`Processing URL: ${crawlPage.url} for domain ${domain}`);
      return await performJob(job, crawlPage, delayOptions);
    } finally {
      // Release the lock only if we still own it: the fetch may have outlived
      // the TTL, in which case the key is gone or owned by another worker.
      await redis.eval(RELEASE_LOCK_SCRIPT, 1, lockKey, lockToken);
    }
  } catch (err) {
    if (err instanceof DelayedError) {
      throw err;
    }
    if (!(await extractionExists(job.data.extractionId))) {
      return;
    }
    await createExtractionLogSafe(
      job.data.extractionId,
      "Fetch failed for",
      undefined,
      err,
      LogLevel.ERROR,
      job.data.crawlPageId
    );
    attachWorkerCatchContext(err, {
      extractionId: job.data.extractionId,
      crawlPageId: job.data.crawlPageId,
      datasetId: job.data.datasetId,
    });
    throw err;
  }
  }
);
