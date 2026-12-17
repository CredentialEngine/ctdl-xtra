import { ProviderModel } from "../../../common/types";

export const ModelPrices: Partial<
  Record<ProviderModel, { per1MInput: number; per1MOutput: number }>
> = {
  [ProviderModel.Gpt6Astra]: {
    per1MInput: 10.0,
    per1MOutput: 50.0,
  },
  [ProviderModel.Gpt61Sol]: {
    per1MInput: 2.0,
    per1MOutput: 10.0,
  },
  [ProviderModel.Gpt6Luna]: {
    per1MInput: 0.1,
    per1MOutput: 0.5,
  },
  [ProviderModel.Gpt54]: {
    per1MInput: 2.5,
    per1MOutput: 15.0,
  },
  [ProviderModel.Gpt54Mini]: {
    per1MInput: 0.75,
    per1MOutput: 4.5,
  },
  [ProviderModel.Gpt54Nano]: {
    per1MInput: 0.2,
    per1MOutput: 1.25,
  },
  [ProviderModel.Gpt5]: {
    per1MInput: 1.25,
    per1MOutput: 10.0,
  },
  [ProviderModel.Gpt5Nano]: {
    per1MInput: 0.05,
    per1MOutput: 0.4,
  },
  [ProviderModel.Gpt4o]: {
    per1MInput: 2.5,
    per1MOutput: 10.0,
  },
  [ProviderModel.O3Mini]: {
    per1MInput: 1.1,
    per1MOutput: 4.4,
  },
  [ProviderModel.Gpt41]: {
    per1MInput: 2.0,
    per1MOutput: 8.0,
  },
  [ProviderModel.O4Mini]: {
    per1MInput: 1.1,
    per1MOutput: 4.4,
  },
  [ProviderModel.ClaudeHaiku45]: {
    per1MInput: 1.0,
    per1MOutput: 5.0,
  },
  [ProviderModel.ClaudeHaiku55]: {
    per1MInput: 0.1,
    per1MOutput: 0.5,
  },
  [ProviderModel.ClaudeSonnet5]: {
    per1MInput: 2.0,
    per1MOutput: 10.0,
  },
  [ProviderModel.ClaudeSonnet55]: {
    per1MInput: 2.0,
    per1MOutput: 10.0,
  },
  [ProviderModel.ClaudeOpus5]: {
    per1MInput: 5.0,
    per1MOutput: 25.0,
  },
  [ProviderModel.ClaudeOpus55]: {
    per1MInput: 4.0,
    per1MOutput: 20.0,
  },
  [ProviderModel.ClaudeFable51]: {
    per1MInput: 10.0,
    per1MOutput: 50.0,
  },
};

export function estimateCost(
  model: ProviderModel,
  inputTokens: number,
  outputTokens: number
) {
  const prices = ModelPrices[model];
  if (!prices) {
    throw new Error(`No pricing configured for model ${model}`);
  }
  const inputCost = (inputTokens / 1_000_000) * prices.per1MInput;
  const outputCost = (outputTokens / 1_000_000) * prices.per1MOutput;
  return inputCost + outputCost;
}

/**
 * Estimate cost from a raw Anthropic usage payload. The plain Anthropic SDK
 * does not report cost, so unlike the flat input/output totals this accounts
 * for cache reads (0.1x input price) and cache writes (1.25x input price).
 * Returns undefined when the model has no configured pricing or usage is
 * missing.
 */
export function estimateAnthropicUsageCost(
  model: ProviderModel,
  usage:
    | {
        input_tokens?: number | null;
        output_tokens?: number | null;
        cache_creation_input_tokens?: number | null;
        cache_read_input_tokens?: number | null;
      }
    | undefined
): number | undefined {
  const prices = ModelPrices[model];
  if (!prices || !usage) {
    return undefined;
  }
  const inputTokens = usage.input_tokens || 0;
  const outputTokens = usage.output_tokens || 0;
  const cacheWriteTokens = usage.cache_creation_input_tokens || 0;
  const cacheReadTokens = usage.cache_read_input_tokens || 0;
  const inputCost =
    ((inputTokens + cacheWriteTokens * 1.25 + cacheReadTokens * 0.1) /
      1_000_000) *
    prices.per1MInput;
  const outputCost = (outputTokens / 1_000_000) * prices.per1MOutput;
  return inputCost + outputCost;
}
