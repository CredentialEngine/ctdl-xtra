import { describe, expect, it } from "vitest";
import { PageType } from "../../common/types";
import { agenticCrawlPrompt } from "../src/agentic/prompts";
import {
  AGENTIC_CRAWL_ALLOWED_TOOLS,
  allowAgenticCrawlTools,
} from "../src/agentic/permissions";
import { parseXtraToolResult } from "../src/agentic/agenticRecipeEvents";
import {
  assertAgenticCrawlRecipeConfiguration,
  assertRecipeConfigurationHasDetailLeaf,
} from "../src/agentic/recipeConfigurationValidation";

describe("agentic crawl permissions", () => {
  it("allows crawl xTRA tools and puppeteer", async () => {
    expect(AGENTIC_CRAWL_ALLOWED_TOOLS).toContain(
      "mcp__xtra__xtra_register_page_content"
    );
    await expect(
      allowAgenticCrawlTools("mcp__xtra__xtra_register_page_content", {}, {} as never)
    ).resolves.toEqual({ behavior: "allow" });
    await expect(
      allowAgenticCrawlTools("mcp__xtra__xtra_submit_recipe_configuration", {}, {} as never)
    ).resolves.toMatchObject({ behavior: "deny" });
  });
});

describe("agenticCrawlPrompt", () => {
  it("includes register tool name and start URL", () => {
    const prompt = agenticCrawlPrompt({
      rootUrl: "https://example.edu/catalog",
      catalogueType: undefined,
    });
    expect(prompt).toContain("https://example.edu/catalog");
    expect(prompt).toContain("xtra_register_page_content");
    expect(prompt).toContain("clicks");
    expect(prompt).not.toContain("When finished, stop calling tools");
    expect(prompt).toContain("unattended automated tool");
  });
});

describe("agentic crawl recipe validation", () => {
  it("accepts DETAIL root with agentic crawl enabled", () => {
    const configuration = {
      pageType: PageType.DETAIL,
      agenticCrawl: { enabled: true },
    };
    assertRecipeConfigurationHasDetailLeaf(configuration);
    expect(() =>
      assertAgenticCrawlRecipeConfiguration(configuration)
    ).not.toThrow();
  });

  it("rejects nested links", () => {
    expect(() =>
      assertAgenticCrawlRecipeConfiguration({
        pageType: PageType.DETAIL_LINKS,
        linkRegexp: "/courses/",
        agenticCrawl: { enabled: true },
        links: { pageType: PageType.DETAIL },
      })
    ).toThrow(/root level/);
  });
});

describe("page_registered xtra events", () => {
  it("parses register tool payloads", () => {
    const payload = JSON.stringify({
      xtraEvent: true,
      kind: "page_registered",
      url: "https://example.edu/course/1",
      registeredCount: 2,
      crawlPageId: 99,
    });
    expect(parseXtraToolResult(payload)).toMatchObject({
      kind: "page_registered",
      url: "https://example.edu/course/1",
      registeredCount: 2,
      crawlPageId: 99,
    });
  });
});
