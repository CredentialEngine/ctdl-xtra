/**
 * Dev CLI for agentic crawl using the same runBrowserAgent + crawl MCP mode as production.
 * Uses XTRA_CRAWL_DRY_RUN so the MCP subprocess does not touch the database.
 */
import "dotenv/config";
import { CatalogueType } from "../../../../common/types";
import { agenticCrawlPrompt, runBrowserAgent } from "../index";
import {
  DEFAULT_MAX_BUDGET_USD,
  DEFAULT_MAX_TURNS,
  resolveAgentModel,
} from "../types";

function usage() {
  console.error(
    [
      "Usage:",
      "  pnpm run agentic:experiment -- <url> --catalogue-type <TYPE> [extra instructions]",
      "",
      `Catalogue types: ${Object.values(CatalogueType).join(", ")}`,
      "",
      "Optional env: AGENTIC_EXPERIMENT_MAX_TURNS, AGENTIC_EXPERIMENT_MAX_BUDGET_USD, AGENTIC_EXPERIMENT_AGENT_MODEL",
    ].join("\n")
  );
}

async function main() {
  const args = process.argv.slice(2);
  const typeIndex = args.indexOf("--catalogue-type");
  if (args.length < 1 || typeIndex === -1) {
    usage();
    process.exit(1);
  }
  const url = args[0];
  const catalogueType = args[typeIndex + 1] as CatalogueType;
  if (!Object.values(CatalogueType).includes(catalogueType)) {
    console.error(`Invalid catalogue type: ${catalogueType}`);
    usage();
    process.exit(1);
  }
  const extraInstructions = args
    .filter((arg, i) => {
      if (arg === url) return false;
      if (arg === "--catalogue-type") return false;
      if (i > 0 && args[i - 1] === "--catalogue-type") return false;
      return true;
    })
    .join(" ")
    .trim();

  const maxTurns =
    Number(process.env.AGENTIC_EXPERIMENT_MAX_TURNS) || DEFAULT_MAX_TURNS;
  const maxBudgetUsd =
    Number(process.env.AGENTIC_EXPERIMENT_MAX_BUDGET_USD) ||
    DEFAULT_MAX_BUDGET_USD;

  const result = await runBrowserAgent({
    prompt: agenticCrawlPrompt({
      rootUrl: url,
      catalogueType,
      extraInstructions: extraInstructions || undefined,
    }),
    model: resolveAgentModel(process.env.AGENTIC_EXPERIMENT_AGENT_MODEL),
    maxTurns,
    maxBudgetUsd,
    browser: { baseUrl: url },
    session: {
      kind: "crawl",
      extractionId: 1,
      datasetId: 1,
      crawlStepId: 1,
      baseUrl: url,
      catalogueType,
      dryRun: true,
    },
  });

  console.log(
    JSON.stringify(
      {
        turns: result.numTurns,
        costUsd: result.totalCostUsd,
        tools: result.toolNames,
        summary: result.resultText.slice(0, 800),
      },
      null,
      2
    )
  );
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
