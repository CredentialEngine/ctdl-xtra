import { describe, expect, beforeAll, beforeEach, test, vi } from "vitest";
import { DelayedError } from "bullmq";
import {
  ExtractionStatus,
  LogLevel,
  PageStatus,
  Step,
} from "../../common/types";

process.env.FETCH_PAGE_MAX_LOCK_WAITS = "3";

const { fakeRedis } = vi.hoisted(() => {
  const store = new Map<string, string>();
  return {
    fakeRedis: {
      store,
      set: vi.fn(async (key: string, value: string) => {
        if (store.has(key)) {
          return null;
        }
        store.set(key, value);
        return "OK";
      }),
      pttl: vi.fn(async () => 2000),
      // Mirrors the compare-and-delete semantics of RELEASE_LOCK_SCRIPT.
      eval: vi.fn(
        async (_script: string, _numKeys: number, key: string, token: string) => {
          if (store.get(key) === token) {
            store.delete(key);
            return 1;
          }
          return 0;
        }
      ),
    },
  };
});

vi.mock("../src/workers", async (importOriginal) => {
  const actual = await importOriginal<Record<string, any>>();
  return {
    ...actual,
    getRedisConnection: () => fakeRedis,
  };
});

vi.mock("../src/data/extractions", () => ({
  createExtractionLogSafe: vi.fn(),
  createStepAndPages: vi.fn(),
  extractionExists: vi.fn(async () => true),
  findPageByUrl: vi.fn(),
  findPageForJob: vi.fn(),
  updateExtraction: vi.fn(),
  updatePage: vi.fn(),
}));

vi.mock("../src/data/schema", () => ({
  readMarkdownContent: vi.fn(),
  readScreenshot: vi.fn(),
  storeContent: vi.fn(),
  storeScreenshot: vi.fn(),
}));

vi.mock("../src/extraction/browser", () => ({
  BrowserFetchError: class BrowserFetchError extends Error {},
  closeCluster: vi.fn(),
  fetchBrowserPage: vi.fn(),
  simplifiedMarkdown: vi.fn(),
}));

vi.mock("../src/extraction/dynamicLinkDiscovery", () => ({
  discoverDynamicLinks: vi.fn(),
}));

vi.mock("../src/extraction/permanentError", () => ({
  PermanentError: class PermanentError extends Error {},
  RecipeConfigurationError: class RecipeConfigurationError extends Error {},
}));

vi.mock("../src/extraction/selectorError", () => ({
  SelectorError: class SelectorError extends Error {},
}));

vi.mock("../src/extraction/crawlPageUrl", () => ({
  resolveCrawlPageBaseUrl: vi.fn(),
  resolveCrawlPageUrl: vi.fn(async (crawlPage: any) => crawlPage.url),
}));

vi.mock("../src/extraction/llm/detectPageCount", () => ({
  detectPageCount: vi.fn(),
}));

vi.mock("../src/extraction/llm/detectUrlRegexp", () => ({
  createUrlExtractor: vi.fn(),
}));

vi.mock("../src/robotsParser", () => ({
  findRule: vi.fn(),
  isUrlAllowedForRule: vi.fn(),
}));

vi.mock("../src/workerAirbrakeNotice", () => ({
  attachWorkerCatchContext: vi.fn(),
}));

import {
  createExtractionLogSafe,
  extractionExists,
  findPageForJob,
  updatePage,
} from "../src/data/extractions";

const LOCK_KEY = "crawl-lock:example.com";

const makeCrawlPage = (extractionStatus: ExtractionStatus) => ({
  id: 1,
  url: "https://example.com/courses",
  extractionId: 1,
  crawlStepId: 10,
  crawlStep: {
    id: 10,
    step: Step.FETCH_ROOT,
    configuration: {},
  },
  extraction: {
    id: 1,
    status: extractionStatus,
    recipe: {
      acknowledgedSkipRobotsTxt: true,
      catalogue: { catalogueType: "COLLEGE" },
    },
  },
});

const makeJob = () => {
  const job: any = {
    name: "extractions.fetchPage.default",
    data: { crawlPageId: 1, extractionId: 1, datasetId: 1 },
    opts: { jobId: "fetchPage.1", attempts: 3, lifo: true },
    updateData: vi.fn(async function (newData: any) {
      job.data = newData;
    }),
    moveToDelayed: vi.fn(async () => {}),
  };
  return job;
};

describe("fetchPage crawl-lock handling", () => {
  let processor: (job: any, token?: string) => Promise<any>;

  beforeAll(async () => {
    const fetchPage = await import("../src/workers/fetchPage");
    processor = fetchPage.default as unknown as (
      job: any,
      token?: string
    ) => Promise<any>;
  });

  beforeEach(() => {
    vi.clearAllMocks();
    fakeRedis.store.clear();
    vi.mocked(findPageForJob).mockResolvedValue(
      makeCrawlPage(ExtractionStatus.WAITING) as any
    );
  });

  test("re-delays the same job instead of submitting a new one when the crawl-lock is held", async () => {
    fakeRedis.store.set(LOCK_KEY, "other-worker");
    const job = makeJob();

    await expect(processor(job, "worker-token")).rejects.toThrowError(
      DelayedError
    );

    // Same job re-delayed: updateData + moveToDelayed, no re-creation.
    // A regression to the `${jobId}.delayed.${uuid}` re-submission would
    // resolve instead of throwing DelayedError, failing this test.
    expect(job.opts.jobId).toBe("fetchPage.1");
    expect(job.moveToDelayed).toHaveBeenCalledOnce();
  });

  test("moveToDelayed receives the worker token and the remaining cooldown", async () => {
    fakeRedis.store.set(LOCK_KEY, "other-worker");
    const job = makeJob();

    await expect(processor(job, "worker-token")).rejects.toThrowError(
      DelayedError
    );

    expect(job.moveToDelayed).toHaveBeenCalledOnce();
    const [delayUntil, token] = job.moveToDelayed.mock.calls[0];
    expect(token).toBe("worker-token");
    expect(delayUntil).toBeGreaterThanOrEqual(Date.now() + 1500);
    expect(delayUntil).toBeLessThanOrEqual(Date.now() + 2500);
    expect(job.updateData).toHaveBeenCalledWith(
      expect.objectContaining({ crawlPageId: 1, lockWaitCount: 1 })
    );
    expect(job.data.lockWaitCount).toBe(1);
  });

  test("increments lockWaitCount on the same job across re-delays", async () => {
    fakeRedis.store.set(LOCK_KEY, "other-worker");
    const job = makeJob();

    await expect(processor(job, "worker-token")).rejects.toThrowError(
      DelayedError
    );
    expect(job.data.lockWaitCount).toBe(1);

    await expect(processor(job, "worker-token")).rejects.toThrowError(
      DelayedError
    );
    expect(job.data.lockWaitCount).toBe(2);
  });

  test("gives up after MAX_LOCK_WAITS and marks the page failed without re-delaying", async () => {
    fakeRedis.store.set(LOCK_KEY, "other-worker");
    const job = makeJob();
    job.data.lockWaitCount = 4; // cap is 3 in this test run

    await expect(processor(job, "worker-token")).resolves.toBeUndefined();

    expect(job.moveToDelayed).not.toHaveBeenCalled();
    expect(job.updateData).not.toHaveBeenCalled();
    expect(updatePage).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        status: PageStatus.ERROR,
        fetchFailureReason: expect.objectContaining({
          reason: expect.stringContaining("crawl-lock waits"),
        }),
      })
    );
  });

  test("releases the lock it owns once the fetch finishes", async () => {
    vi.mocked(findPageForJob).mockResolvedValue(
      makeCrawlPage(ExtractionStatus.CANCELLED) as any
    );
    const job = makeJob();

    await expect(processor(job, "worker-token")).resolves.toBeUndefined();

    const setCall = fakeRedis.set.mock.calls.find(
      (call) => call[0] === LOCK_KEY
    );
    expect(setCall).toBeDefined();
    const lockToken = setCall![1];

    expect(fakeRedis.eval).toHaveBeenCalledWith(
      expect.stringContaining("redis.call('del'"),
      1,
      LOCK_KEY,
      lockToken
    );
    expect(fakeRedis.store.has(LOCK_KEY)).toBe(false);
  });

  test("does not release a lock whose TTL expired and was taken over by another worker", async () => {
    vi.mocked(findPageForJob).mockResolvedValue(
      makeCrawlPage(ExtractionStatus.CANCELLED) as any
    );
    // Simulate the fetch outliving the lock TTL and another worker taking over.
    fakeRedis.set.mockImplementationOnce(async (key: string, value: string) => {
      fakeRedis.store.set(key, value);
      fakeRedis.store.set(key, "next-worker");
      return "OK";
    });
    const job = makeJob();

    await expect(processor(job, "worker-token")).resolves.toBeUndefined();

    expect(fakeRedis.store.get(LOCK_KEY)).toBe("next-worker");
  });

  test("a lock-wait is not logged as an extraction error or sent to Airbrake", async () => {
    fakeRedis.store.set(LOCK_KEY, "other-worker");
    const job = makeJob();

    await expect(processor(job, "worker-token")).rejects.toThrowError(
      DelayedError
    );

    expect(createExtractionLogSafe).not.toHaveBeenCalled();
    expect(createExtractionLogSafe).not.toHaveBeenCalledWith(
      expect.anything(),
      expect.anything(),
      expect.anything(),
      expect.anything(),
      LogLevel.ERROR,
      expect.anything()
    );
    const { attachWorkerCatchContext } = await import("../src/workerAirbrakeNotice");
    expect(attachWorkerCatchContext).not.toHaveBeenCalled();
    expect(extractionExists).not.toHaveBeenCalledTimes(2);
  });
});
