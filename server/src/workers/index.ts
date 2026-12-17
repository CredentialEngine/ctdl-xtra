import * as Airbrake from "@airbrake/node";
import {
  BulkJobOptions,
  DefaultJobOptions,
  DelayedError,
  JobsOptions,
  Queue,
  RepeatOptions,
  SandboxedJob,
  Worker,
} from "bullmq";
import { default as IORedis } from "ioredis";
import { closeCluster } from "../extraction/browser";
import getLogger from "../logging";
import {
  buildWorkerAirbrakeNotice,
  workerAirbrakeInputForJobFailure,
} from "../workerAirbrakeNotice";

import { AGENTIC_RECIPE_CONFIG_JOB_RETENTION_MS } from "../../../common/recipe";

const PENDING_EXTRACTION_JOB_STATES: (
  | "active"
  | "waiting"
  | "delayed"
  | "prioritized"
  | "wait"
)[] = ["active", "waiting", "delayed", "prioritized", "wait"];

const JOB_SCAN_PAGE_SIZE = 100;

const logger = getLogger("workers");
const REDIS_URL = process.env.REDIS_URL || "redis://localhost:6379";
export const REPEAT_UPDATE_COMPLETION_EVERY_MS = 2 * 60 * 1000;

export function getRedisConnection() {
  const connection = new IORedis(REDIS_URL, { maxRetriesPerRequest: null });
  connection.setMaxListeners(30);
  return connection;
}

export interface BaseProgress {
  status?: "info" | "success" | "failure";
  message: string;
}

export interface JobWithProgress<T, K extends BaseProgress>
  extends SandboxedJob<T> {
  /** BullMQ worker lock token; present when the job is active. */
  token?: string;
  updateProgress(value: object | number): Promise<void>;
  updateProgress(value: K): Promise<void>;
}

export type Processor<T, K extends BaseProgress, L = any> = (
  job: JobWithProgress<T, K>
) => Promise<L>;

export const createProcessor = <T, K extends BaseProgress>(
  fn: Processor<T, K>
) => {
  process.on("SIGTERM", async () => {
    logger.info(`Shutting down ${fn.name}`);
    closeCluster();
  });

  let airbrake: Airbrake.Notifier | null = null;
  if (process.env.AIRBRAKE_PROJECT_ID && process.env.AIRBRAKE_PROJECT_KEY) {
    airbrake = new Airbrake.Notifier({
      projectId: parseInt(process.env.AIRBRAKE_PROJECT_ID),
      projectKey: process.env.AIRBRAKE_PROJECT_KEY,
    });
  }

  return async (job: JobWithProgress<T, K>, token?: string) => {
    job.token = token;
    try {
      await fn(job);
    } catch (error) {
      // A job that moved itself to delayed is not a failure; the worker
      // recognizes DelayedError and leaves the job in the delayed set.
      if (error instanceof DelayedError) {
        throw error;
      }
      if (airbrake) {
        await airbrake.notify(
          buildWorkerAirbrakeNotice(
            workerAirbrakeInputForJobFailure(error, job.data, job.name)
          )
        );
      }
      throw error;
    }
  };
};

export async function submitJob<T, K extends T>(
  queue: Queue<T>,
  data: K,
  jobId: string,
  priority?: number
) {
  const name = `${queue.name}.default`;
  return queue.add(name, data, { jobId, priority: priority || 100 });
}

const inflightJobStates = new Set([
  "active",
  "waiting",
  "delayed",
  "prioritized",
  "paused",
  "waiting-children",
]);

/** Removes a completed/failed job so the same jobId can be enqueued again. */
export async function removeJobIfInactive<T>(
  queue: Queue<T>,
  jobId: string
): Promise<"absent" | "removed" | "active"> {
  const existing = await queue.getJob(jobId);
  if (!existing) {
    return "absent";
  }
  const state = await existing.getState();
  if (inflightJobStates.has(state)) {
    return "active";
  }
  await existing.remove();
  return "removed";
}

export async function submitJobWithOpts<T, K extends T>(
  queue: Queue<T>,
  data: K,
  opts: JobsOptions
) {
  const name = `${queue.name}.default`;
  return queue.add(name, data, opts);
}

export async function submitRepeatableJob<T, K extends T>(
  queue: Queue<T>,
  data: K,
  jobId: string,
  repeat: RepeatOptions
) {
  const name = `${queue.name}.default`;
  return queue.add(name, data, { jobId, repeat });
}

export interface SubmitJobsItem<K> {
  data: K;
  options: BulkJobOptions & { jobId: string };
}

export interface DelayOptions {
  delayInterval: number;
  startWithDelay: number;
}

export async function submitJobs<T, K extends T>(
  queue: Queue<T>,
  jobs: SubmitJobsItem<K>[],
  delayOptions?: DelayOptions
) {
  const name = `${queue.name}.default`;

  const bulkJobs = [];
  let delay = delayOptions?.startWithDelay || undefined;
  logger.info(
    `[Batch starting with ${jobs[0].options.jobId}] Delay interval ${delayOptions?.delayInterval}`
  );
  for (const job of jobs) {
    bulkJobs.push({
      name,
      data: job.data,
      opts: {
        ...job.options,
        delay,
      },
    });
    if (delay && delayOptions?.delayInterval) {
      delay += delayOptions.delayInterval + 1000;
    }
  }

  return queue.addBulk(bulkJobs);
}

export function startProcessor<T>(
  queue: Queue<T>,
  processor: string,
  localConcurrency: number = 1
) {
  const worker = new Worker(queue.name, processor, {
    connection: getRedisConnection(),
    useWorkerThreads: false,
    concurrency: localConcurrency,
  });
  return worker;
}

export interface DetectConfigurationJob {
  recipeId: number;
  /** User who requested detection; omitted on older queued jobs. */
  triggeredByUserId?: number | null;
}

export interface AgenticRecipeConfigJob {
  recipeId: number;
  /** User who requested agentic configuration; omitted on older queued jobs. */
  triggeredByUserId?: number | null;
  /** Claude model id used for this run; omitted on older queued jobs. */
  model?: string;
}

export interface AgenticCrawlJob {
  extractionId: number;
  datasetId: number;
  crawlPageId: number;
  triggeredByUserId?: number | null;
  model?: string;
}

export interface FetchPageJob {
  crawlPageId: number;
  extractionId: number;
  datasetId: number;
  /** Number of times this job re-delayed itself while the crawl-lock was held. */
  lockWaitCount?: number;
}

export interface ExtractDataJob {
  crawlPageId: number;
  extractionId: number;
  datasetId: number;
}

export interface UpdateExtractionCompletionJob {
  extractionId: number;
}

export interface DetectConfigurationProgress extends BaseProgress {}
export interface AgenticRecipeConfigProgress extends BaseProgress {
  elapsedSeconds?: number;
  step?: number;
}
export interface AgenticCrawlProgress extends BaseProgress {
  pagesRegistered?: number;
  extractionsQueued?: number;
}
export interface FetchPageProgress extends BaseProgress {}
export interface ExtractDataProgress extends BaseProgress {}
export interface UpdateExtractionCompletionProgress extends BaseProgress {}

const connection = getRedisConnection();

const defaultJobOptions: DefaultJobOptions = {
  attempts: 3,
  backoff: {
    type: "exponential",
    delay: 1000,
  },
  removeOnComplete: true,
  removeOnFail: {
    age: 1000 * 60 * 60 * 24 * 5, // 5 days
  },
};

/** BullMQ `age` is seconds. keepLogs caps the Redis list while the job exists. */
const agenticRecipeConfigJobRetentionSeconds =
  +(
    process.env.AGENTIC_RECIPE_CONFIG_JOB_RETENTION_MS ??
    AGENTIC_RECIPE_CONFIG_JOB_RETENTION_MS
  ) / 1000;

const agenticRecipeConfigJobOptions: DefaultJobOptions = {
  attempts: 1,
  keepLogs: 500,
  removeOnComplete: {
    age: agenticRecipeConfigJobRetentionSeconds,
  },
  removeOnFail: {
    age: agenticRecipeConfigJobRetentionSeconds,
  },
};

export async function detectExtractionJobs(extractionId: number) {
  const queues = [
    Queues.AgenticCrawl,
    Queues.FetchPage,
    Queues.ExtractData,
    Queues.ExtractDataWithAPI,
  ];
  for (const queue of queues) {
    let start = 0,
      end = 100;
    while (true) {
      const jobs = await queue.getJobs(
        ["active", "waiting", "delayed", "prioritized", "repeat", "wait"],
        start,
        end
      );
      if (jobs.length === 0) {
        break;
      }
      for (const job of jobs) {
        if (!job || !job.data) continue;

        if (job.data.extractionId === extractionId) {
          return true;
        }
      }
      start = end;
    }
  }
  return false;
}

export interface PageIdsWithExistingJobs {
  fetchPageIds: Set<number>;
  extractDataPageIds: Set<number>;
  extractDataWithApiPageIds: Set<number>;
}

export interface ExtractionActiveJobCounts {
  fetchPage: number;
  extractData: number;
  extractDataWithApi: number;
}

export async function getActiveJobCountsForExtraction(
  extractionId: number
): Promise<ExtractionActiveJobCounts> {
  const [fetchPageJobs, extractDataJobs, extractDataWithApiJobs] =
    await Promise.all([
      collectJobsForExtraction(Queues.FetchPage, extractionId),
      collectJobsForExtraction(Queues.ExtractData, extractionId),
      collectJobsForExtraction(Queues.ExtractDataWithAPI, extractionId),
    ]);
  return {
    fetchPage: fetchPageJobs.length,
    extractData: extractDataJobs.length,
    extractDataWithApi: extractDataWithApiJobs.length,
  };
}

export async function getPageIdsWithExistingJobs(
  extractionId: number
): Promise<PageIdsWithExistingJobs> {
  const result: PageIdsWithExistingJobs = {
    fetchPageIds: new Set(),
    extractDataPageIds: new Set(),
    extractDataWithApiPageIds: new Set(),
  };

  const fetchPageJobs = await collectJobsForExtraction(
    Queues.FetchPage,
    extractionId
  );
  for (const job of fetchPageJobs) {
    result.fetchPageIds.add(job.data.crawlPageId);
  }

  const extractDataJobs = await collectJobsForExtraction(
    Queues.ExtractData,
    extractionId
  );
  for (const job of extractDataJobs) {
    result.extractDataPageIds.add(job.data.crawlPageId);
  }

  const extractDataWithApiJobs = await collectJobsForExtraction(
    Queues.ExtractDataWithAPI,
    extractionId
  );
  for (const job of extractDataWithApiJobs) {
    result.extractDataWithApiPageIds.add(job.data.crawlPageId);
  }

  return result;
}

async function collectJobsForExtraction<
  T extends { extractionId: number; crawlPageId: number },
>(queue: Queue<T>, extractionId: number): Promise<Array<{ data: T }>> {
  const jobs: Array<{ data: T }> = [];
  let start = 0;
  while (true) {
    const end = start + JOB_SCAN_PAGE_SIZE - 1;
    const batch = await queue.getJobs(PENDING_EXTRACTION_JOB_STATES, start, end);
    if (batch.length === 0) {
      break;
    }
    for (const job of batch) {
      if (job?.data?.extractionId === extractionId) {
        jobs.push({ data: job.data });
      }
    }
    if (batch.length < JOB_SCAN_PAGE_SIZE) {
      break;
    }
    start += JOB_SCAN_PAGE_SIZE;
  }
  return jobs;
}

export const Queues = {
  DetectConfiguration: new Queue<DetectConfigurationJob>(
    "recipes.detectConfiguration",
    {
      connection,
      defaultJobOptions,
    }
  ),
  AgenticRecipeConfig: new Queue<AgenticRecipeConfigJob>(
    "recipes.agenticRecipeConfig",
    {
      connection,
      defaultJobOptions: agenticRecipeConfigJobOptions,
    }
  ),
  AgenticCrawl: new Queue<AgenticCrawlJob>("extractions.agenticCrawl", {
    connection,
    defaultJobOptions: agenticRecipeConfigJobOptions,
  }),
  FetchPage: new Queue<FetchPageJob>("extractions.fetchPage", {
    connection,
    defaultJobOptions,
  }),
  ExtractData: new Queue<ExtractDataJob>("extractions.extractData", {
    connection,
    defaultJobOptions,
  }),
  ExtractDataWithAPI: new Queue<ExtractDataJob>(
    "extractions.extractDataWithApi",
    {
      connection,
      defaultJobOptions,
    }
  ),
  UpdateExtractionCompletion: new Queue<UpdateExtractionCompletionJob>(
    "extractions.updateExtractionCompletion",
    {
      connection,
      defaultJobOptions,
    }
  ),
};
