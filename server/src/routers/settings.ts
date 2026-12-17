import { z } from "zod";
import { providerForModel } from "../../../common/modelMetadata";
import { Provider, ProviderModel } from "../../../common/types";
import { publicProcedure, router } from ".";
import { createOrUpdate, findSetting } from "../data/settings";
import { SETTING_DEFAULTS } from "../constants";

const DetailQuerySchema = z.object({
  key: z.enum([
    "PROXY",
    "PROXY_ENABLED",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "MAX_EXTRACTION_BUDGET",
    "AGENTIC_RECIPE_MAX_TURNS",
    "AGENTIC_RECIPE_MAX_BUDGET",
    "DEFAULT_EXTRACTION_MODEL",
    "AGENTIC_RECIPE_MODEL",
  ]),
});

type DetailQueryInput = z.infer<typeof DetailQuerySchema>;

function parseProxyPreviews(
  encryptedPreview: string | null | undefined
): string[] {
  if (!encryptedPreview) return [];
  try {
    const parsed = JSON.parse(encryptedPreview);
    return Array.isArray(parsed) ? parsed : [encryptedPreview];
  } catch {
    return [encryptedPreview];
  }
}

export const settingsRouter = router({
  proxyPreviews: publicProcedure.query(async () => {
    const proxy = await findSetting("PROXY", false);
    return parseProxyPreviews(proxy?.encryptedPreview ?? null);
  }),
  detail: publicProcedure
    .input(DetailQuerySchema)
    .query(async (opts: { input: DetailQueryInput }) => {
      const found = await findSetting(opts.input.key);
      if (found) {
        return found;
      }
      return {
        key: opts.input.key,
        value: SETTING_DEFAULTS[opts.input.key],
        isEncrypted: false,
        encryptedPreview: null,
        createdAt: new Date(),
      };
    }),
  setOpenAIApiKey: publicProcedure
    .input(
      z.object({
        apiKey: z.string().regex(/^sk-.{30,200}$/),
      })
    )
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "OPENAI_API_KEY",
        value: opts.input.apiKey,
        isEncrypted: true,
        encryptedPreview: `sk-...${opts.input.apiKey.slice(-4)}`,
      });
    }),
  setAnthropicApiKey: publicProcedure
    .input(
      z.object({
        apiKey: z.string().regex(/^sk-ant-.{20,200}$/),
      })
    )
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "ANTHROPIC_API_KEY",
        value: opts.input.apiKey,
        isEncrypted: true,
        encryptedPreview: `sk-ant-...${opts.input.apiKey.slice(-4)}`,
      });
    }),
  setProxyEnabled: publicProcedure.input(z.boolean()).mutation(async (opts) => {
    await createOrUpdate({
      key: "PROXY_ENABLED",
      value: opts.input,
    });
  }),
  addProxyUrl: publicProcedure
    .input(
      z
        .string()
        .url()
        .describe("Proxy URL, e.g. http://user:password@proxy.example.com:8080")
    )
    .mutation(async (opts) => {
      const proxy = await findSetting<string | string[]>("PROXY", true);
      const current: string[] =
        Array.isArray(proxy?.value) && proxy.value.length > 0
          ? proxy.value
          : typeof proxy?.value === "string" && proxy.value.trim()
            ? [proxy.value]
            : [];
      const updated = [...current, opts.input];
      const previews = updated.map((urlStr) => {
        const uri = new URL(urlStr);
        return `${uri.username}:******@${uri.hostname}:${uri.port}`;
      });
      await createOrUpdate({
        key: "PROXY",
        value: updated,
        isEncrypted: true,
        encryptedPreview: JSON.stringify(previews),
      });

      const proxyEnabledExists = await findSetting<boolean>("PROXY_ENABLED");
      if (!proxyEnabledExists) {
        await createOrUpdate({ key: "PROXY_ENABLED", value: true });
      }
    }),
  removeProxyUrl: publicProcedure
    .input(z.number().int().min(0))
    .mutation(async (opts) => {
      const proxy = await findSetting<string | string[]>("PROXY", true);
      const current: string[] =
        Array.isArray(proxy?.value) && proxy.value.length > 0
          ? proxy.value
          : typeof proxy?.value === "string" && proxy.value.trim()
            ? [proxy.value]
            : [];
      const index = opts.input;
      if (index >= current.length) return;
      const updated = current.filter((_, i) => i !== index);
      const previews = updated.map((urlStr) => {
        const uri = new URL(urlStr);
        return `${uri.username}:******@${uri.hostname}:${uri.port}`;
      });
      await createOrUpdate({
        key: "PROXY",
        value: updated,
        isEncrypted: true,
        encryptedPreview: updated.length > 0 ? JSON.stringify(previews) : null,
      });
    }),
  setDefaultExtractionModel: publicProcedure
    .input(z.nativeEnum(ProviderModel))
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "DEFAULT_EXTRACTION_MODEL",
        value: opts.input,
      });
    }),
  setAgenticRecipeModel: publicProcedure
    .input(
      z
        .nativeEnum(ProviderModel)
        .refine(
          (model) => providerForModel(model) === Provider.Anthropic,
          "Agentic recipe configuration uses a Claude model."
        )
    )
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "AGENTIC_RECIPE_MODEL",
        value: opts.input,
      });
    }),
  setMaxExtractionBudget: publicProcedure
    .input(
      z
        .number()
        .nonnegative()
        .finite()
        .describe(
          "Maximum USD budget allowed per extraction. No enforcement logic here."
        )
    )
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "MAX_EXTRACTION_BUDGET",
        value: opts.input,
      });
    }),
  setAgenticRecipeMaxTurns: publicProcedure
    .input(
      z
        .number()
        .int()
        .positive()
        .describe(
          "Maximum number of agent turns for agentic recipe configuration."
        )
    )
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "AGENTIC_RECIPE_MAX_TURNS",
        value: opts.input,
      });
    }),
  setAgenticRecipeMaxBudget: publicProcedure
    .input(
      z
        .number()
        .nonnegative()
        .finite()
        .describe(
          "Maximum USD budget for agentic recipe configuration runs."
        )
    )
    .mutation(async (opts) => {
      await createOrUpdate({
        key: "AGENTIC_RECIPE_MAX_BUDGET",
        value: opts.input,
      });
    }),
});
