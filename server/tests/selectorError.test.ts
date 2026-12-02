import { describe, expect, it } from "vitest";
import { SelectorError } from "../src/extraction/selectorError";
import { ContentSelectorError } from "../src/extraction/browser";
import { ClickSelectorError } from "../src/extraction/dynamicLinkDiscovery";
import { PageSetupError } from "../src/extraction/pageSetup";

describe("SelectorError instanceof", () => {
  it("matches all selector error subclasses via the base class", () => {
    const errors: SelectorError[] = [
      new ContentSelectorError("no match", ".main-content"),
      new ClickSelectorError(".load-more"),
      new PageSetupError("step failed", {
        selector: "#cookie-banner button",
        stepType: "click",
        stepIndex: 1,
      }),
    ];

    for (const err of errors) {
      expect(err instanceof SelectorError).toBe(true);
    }
  });

  it("each subclass reports its own selectorType and selector", () => {
    const content = new ContentSelectorError("no match", ".main-content");
    expect(content.selectorType).toBe("contentSelector");
    expect(content.selector).toBe(".main-content");

    const click = new ClickSelectorError(".load-more");
    expect(click.selectorType).toBe("clickSelector");
    expect(click.selector).toBe(".load-more");

    const setup = new PageSetupError("step failed", {
      selector: "#cookie-banner button",
      stepType: "click",
      stepIndex: 1,
    });
    expect(setup.selectorType).toBe("pageSetup");
    expect(setup.selector).toBe("#cookie-banner button");
  });

  it("does not match unrelated errors", () => {
    expect(new Error("boom") instanceof SelectorError).toBe(false);
  });
});
