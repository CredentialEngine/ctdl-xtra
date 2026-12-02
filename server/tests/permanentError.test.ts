import { describe, expect, it } from "vitest";
import {
  CatalogueTypeError,
  DatasetNotFoundError,
  PermanentError,
  RecipeConfigurationError,
} from "../src/extraction/permanentError";
import { SelectorError } from "../src/extraction/selectorError";

describe("PermanentError instanceof", () => {
  it("matches all permanent error subclasses via the base class", () => {
    const errors: PermanentError[] = [
      new RecipeConfigurationError("Pagination URL pattern cannot be empty"),
      new DatasetNotFoundError("Could not find dataset"),
      new CatalogueTypeError("Catalogue type is required"),
    ];

    for (const err of errors) {
      expect(err instanceof PermanentError).toBe(true);
    }
  });

  it("each subclass reports its own errorKind", () => {
    expect(new RecipeConfigurationError("x").errorKind).toBe(
      "recipeConfiguration"
    );
    expect(new DatasetNotFoundError("x").errorKind).toBe("datasetNotFound");
    expect(new CatalogueTypeError("x").errorKind).toBe("catalogueType");
  });

  it("does not match unrelated errors", () => {
    expect(new Error("boom") instanceof PermanentError).toBe(false);
  });

  it("does not match SelectorError subclasses (separate hierarchy)", () => {
    // SelectorError is already permanent via classifyFetchError, but it is
    // not a PermanentError subclass — the two hierarchies are distinct.
    expect(new SelectorErrorSubclass("test") instanceof PermanentError).toBe(false);
  });
});

// Concrete subclass for testing instanceof against the abstract base.
class SelectorErrorSubclass extends SelectorError {
  readonly selectorType = "test";
}
