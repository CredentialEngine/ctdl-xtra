import { beforeEach, describe, expect, it, vi } from "vitest";
import { PageStatus } from "../../common/types";

vi.mock("../src/data/extractions", () => ({
  findPages: vi.fn(),
  updatePage: vi.fn(),
}));

vi.mock("../src/workers", () => ({
  getPageIdsWithExistingJobs: vi.fn(),
}));

import { findPages, updatePage } from "../src/data/extractions";
import { getPageIdsWithExistingJobs } from "../src/workers";
import { sweepOrphanedCrawlPages } from "../src/workers/agenticCrawlSweep";

const findPagesMock = vi.mocked(findPages);
const updatePageMock = vi.mocked(updatePage);
const getPageIdsWithExistingJobsMock = vi.mocked(getPageIdsWithExistingJobs);

function page(id: number, status: PageStatus) {
  return {
    id,
    extractionId: 1,
    crawlStepId: 10,
    url: `https://example.edu/page/${id}`,
    status,
  };
}

describe("sweepOrphanedCrawlPages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    updatePageMock.mockResolvedValue(undefined as never);
    getPageIdsWithExistingJobsMock.mockResolvedValue({
      fetchPageIds: new Set(),
      extractDataPageIds: new Set(),
      extractDataWithApiPageIds: new Set(),
    });
  });

  it("does nothing when no pages are in transient states", async () => {
    findPagesMock.mockResolvedValue([
      page(1, PageStatus.SUCCESS),
      page(2, PageStatus.EXTRACTED_NO_DATA),
      page(3, PageStatus.ERROR),
    ] as never);

    await sweepOrphanedCrawlPages(1, 10);

    expect(updatePageMock).not.toHaveBeenCalled();
    expect(getPageIdsWithExistingJobsMock).not.toHaveBeenCalled();
  });

  it("marks IN_PROGRESS pages as EXTRACTED_NO_DATA with an extraction timestamp", async () => {
    findPagesMock.mockResolvedValue([page(1, PageStatus.IN_PROGRESS)] as never);

    await sweepOrphanedCrawlPages(1, 10);

    expect(updatePageMock).toHaveBeenCalledWith(1, {
      status: PageStatus.EXTRACTED_NO_DATA,
      dataExtractionStartedAt: expect.anything(),
    });
  });

  it("marks orphaned DOWNLOADED pages as ERROR", async () => {
    findPagesMock.mockResolvedValue([page(2, PageStatus.DOWNLOADED)] as never);

    await sweepOrphanedCrawlPages(1, 10);

    expect(updatePageMock).toHaveBeenCalledWith(2, {
      status: PageStatus.ERROR,
    });
  });

  it("leaves pages alone while their ExtractData job is still pending", async () => {
    findPagesMock.mockResolvedValue([
      page(1, PageStatus.IN_PROGRESS),
      page(2, PageStatus.DOWNLOADED),
    ] as never);
    getPageIdsWithExistingJobsMock.mockResolvedValue({
      fetchPageIds: new Set(),
      extractDataPageIds: new Set([2]),
      extractDataWithApiPageIds: new Set(),
    });

    await sweepOrphanedCrawlPages(1, 10);

    expect(updatePageMock).toHaveBeenCalledTimes(1);
    expect(updatePageMock).toHaveBeenCalledWith(1, {
      status: PageStatus.EXTRACTED_NO_DATA,
      dataExtractionStartedAt: expect.anything(),
    });
    expect(updatePageMock).not.toHaveBeenCalledWith(2, expect.anything());
  });
});
