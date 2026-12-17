# How ctdl-xtra works

Three diagrams covering the recipe-based extraction flow, the agentic crawl flow, and how recipes are configured. The only components are: user, UI, worker, browser, catalogue, AI, dataset.

## 1. How it works with a recipe

![Recipe-based extraction flow](./assets/extraction-flows-recipe.svg)

Worker sends each fetched page's HTML to the AI, which extracts structured CTDL items following the recipe, and the Worker writes them into the Dataset.

## 2. How it works with agentic crawl

![Agentic crawl flow](./assets/extraction-flows-agentic-crawl.svg)

The Worker launches an AI agent instead of fixed recipe steps. The AI decides which links to follow in the Browser, sends each page's content back to the Worker, and the Worker accumulates everything in the Dataset.

## 3. How recipes are configured

![Recipe configuration flow](./assets/extraction-flows-recipe-config.svg)

The Worker asks the AI to work out the site's structure — directly from pages or by driving the Browser like an agent — then writes the recipe onto the Catalogue so the User can later run the recipe-based extraction from section 1.

Sections 1 and 3 form a loop: configuration (3) produces the recipe stored on the catalogue; extraction (1) consumes it. Section 2 is the alternative path that skips the recipe entirely and lets the AI explore.
