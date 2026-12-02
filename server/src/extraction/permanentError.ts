/**
 * Base class for errors that are deterministic and will never succeed on
 * retry (e.g. recipe misconfiguration, missing dataset, unknown catalogue
 * type). Workers check for this class to decide whether to re-throw for
 * BullMQ retry or mark the page as failed without retrying.
 */
export abstract class PermanentError extends Error {
  abstract readonly errorKind: string;
}

/** Thrown when the recipe configuration is invalid and cannot be fixed by retrying. */
export class RecipeConfigurationError extends PermanentError {
  readonly errorKind = "recipeConfiguration";

  constructor(message: string) {
    super(message);
    this.name = "RecipeConfigurationError";
  }
}

/** Thrown when a referenced dataset no longer exists. */
export class DatasetNotFoundError extends PermanentError {
  readonly errorKind = "datasetNotFound";

  constructor(message: string) {
    super(message);
    this.name = "DatasetNotFoundError";
  }
}

/** Thrown when the catalogue type is missing or not recognized. */
export class CatalogueTypeError extends PermanentError {
  readonly errorKind = "catalogueType";

  constructor(message: string) {
    super(message);
    this.name = "CatalogueTypeError";
  }
}
