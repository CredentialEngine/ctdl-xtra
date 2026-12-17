import { SETTING_DEFAULTS } from "../constants";
import { findSetting } from "../data/settings";

export interface AgenticRecipeLimits {
  maxTurns: number;
  maxBudgetUsd: number;
}

/** Turn and budget limits for agentic recipe configuration, from the settings or their defaults. */
export async function resolveAgenticRecipeLimits(): Promise<AgenticRecipeLimits> {
  const [turnsSetting, budgetSetting] = await Promise.all([
    findSetting<number>("AGENTIC_RECIPE_MAX_TURNS"),
    findSetting<number>("AGENTIC_RECIPE_MAX_BUDGET"),
  ]);
  return {
    maxTurns:
      typeof turnsSetting?.value === "number" && turnsSetting.value > 0
        ? turnsSetting.value
        : SETTING_DEFAULTS.AGENTIC_RECIPE_MAX_TURNS,
    maxBudgetUsd:
      typeof budgetSetting?.value === "number" && budgetSetting.value >= 0
        ? budgetSetting.value
        : SETTING_DEFAULTS.AGENTIC_RECIPE_MAX_BUDGET,
  };
}
