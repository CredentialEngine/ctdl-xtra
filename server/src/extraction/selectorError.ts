/**
 * Base class for errors caused by a recipe CSS selector not matching
 * anything on the page. Each subclass sets a `selectorType` so the
 * caller can identify which part of the recipe configuration failed.
 */
export abstract class SelectorError extends Error {
  readonly selector?: string;
  abstract readonly selectorType: string;

  constructor(message: string, selector?: string) {
    super(message);
    this.selector = selector;
  }
}
