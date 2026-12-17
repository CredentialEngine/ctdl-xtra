import {
  ExtractionStatus,
  PageStatus,
  PageType,
  Step,
} from "../../../common/types";
import {
  createPage,
  findExtractionById,
  findPageByUrl,
  updatePage,
} from "../data/extractions";
import { storeContent } from "../data/schema";
import { normalizeUrl } from "../utils";
import { Queues, submitJob } from "../workers";
import type { RegisteredPagePayload } from "./crawlMcpEnv";

export interface RegisterPageContentResult {
  url: string;
  crawlPageId: number;
  registeredCount: number;
  skippedExtract?: boolean;
}

let registeredCount = 0;

export function resetRegisterPageContentSessionCounter() {
  registeredCount = 0;
}

export async function registerPageContent(
  page: RegisteredPagePayload,
  context: {
    extractionId: number;
    datasetId: number;
    crawlStepId: number;
    baseUrl?: string;
  }
): Promise<RegisterPageContentResult> {
  const url = normalizeUrl(page.url.trim(), context.baseUrl);
  const content = page.content.trim();
  if (!url) {
    throw new Error("url is required");
  }
  if (!content) {
    throw new Error("content is required");
  }

  if (process.env.XTRA_CRAWL_DRY_RUN === "1") {
    registeredCount += 1;
    return {
      url,
      crawlPageId: registeredCount,
      registeredCount,
    };
  }

  const extraction = await findExtractionById(context.extractionId);
  if (!extraction) {
    throw new Error(`Extraction ${context.extractionId} not found`);
  }
  if (extraction.status === ExtractionStatus.CANCELLED) {
    throw new Error("Extraction was cancelled");
  }

  const existingPage = await findPageByUrl(context.extractionId, url);
  let skippedExtract = false;

  if (existingPage) {
    if (
      existingPage.status === PageStatus.SUCCESS ||
      existingPage.status === PageStatus.EXTRACTED_NO_DATA ||
      existingPage.status === PageStatus.DOWNLOADED
    ) {
      skippedExtract = true;
      registeredCount += 1;
      return {
        url,
        crawlPageId: existingPage.id,
        registeredCount,
        skippedExtract,
      };
    }
  }

  const crawlPageId =
    existingPage?.id ??
    (
      await createPage({
        crawlStepId: context.crawlStepId,
        step: Step.AGENTIC_CRAWL,
        extractionId: context.extractionId,
        url,
        pageType: PageType.DETAIL,
        status: PageStatus.IN_PROGRESS,
      })
    ).id;

  const html = `<html><body><pre>${escapeHtml(content)}</pre></body></html>`;
  const storedPath = await storeContent(
    context.extractionId,
    context.crawlStepId,
    crawlPageId,
    html,
    content
  );

  await updatePage(crawlPageId, {
    content: storedPath,
    status: PageStatus.DOWNLOADED,
  });

  registeredCount += 1;

  if (!skippedExtract) {
    await submitJob(
      Queues.ExtractData,
      {
        crawlPageId,
        extractionId: context.extractionId,
        datasetId: context.datasetId,
      },
      `extractData.${context.datasetId}.${crawlPageId}`
    );
  }

  return {
    url,
    crawlPageId,
    registeredCount,
    skippedExtract,
  };
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
