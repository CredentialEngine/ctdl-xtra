import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { CatalogCard } from "../api/types";
import { OpeningCrumb, OpeningTab, rememberCards } from "./Opening";

describe("a catalog being opened", () => {
  it("shows its name from the home page's card, by folder or short name, and nothing for one it hasn't seen", () => {
    rememberCards([{ catalog: "www-ccsf-edu", short: "ccsf", name: "CCSF", logo: null } as CatalogCard]);
    expect(renderToStaticMarkup(<OpeningCrumb name="ccsf" />)).toContain("CCSF");
    expect(renderToStaticMarkup(<OpeningCrumb name="www-ccsf-edu" />)).toContain("CCSF");
    expect(renderToStaticMarkup(<OpeningCrumb name="other" />)).toBe("");
  });

  it("draws the tab's shape while it waits", () => {
    expect(renderToStaticMarkup(<OpeningTab />)).toContain("Opening the catalog");
  });
});
