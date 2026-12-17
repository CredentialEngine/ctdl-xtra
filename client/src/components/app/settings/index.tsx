import { AnthropicApiKeyForm } from "./anthropic";
import { OpenAIApiKeyForm } from "./openapi";
import { ProxySettingsForm } from "./proxy";
import { MaxExtractionBudgetForm } from "./budget";
import { AgenticRecipeModelForm } from "./agenticRecipeModel";
import {
  AgenticRecipeMaxBudgetForm,
  AgenticRecipeMaxTurnsForm,
} from "./agenticRecipeLimits";
import { DefaultExtractionModelForm } from "./defaultModel";

export default function Settings() {
  return (
    <>
      <div className="flex items-center">
        <h1 className="text-lg font-semibold md:text-2xl">Settings</h1>
      </div>
      <div className="flex gap-4 min-h-0 w-full shadow-sm flex-wrap">
        <OpenAIApiKeyForm />
        <AnthropicApiKeyForm />
        <ProxySettingsForm />
        <MaxExtractionBudgetForm />
        <DefaultExtractionModelForm />
        <AgenticRecipeModelForm />
        <AgenticRecipeMaxTurnsForm />
        <AgenticRecipeMaxBudgetForm />
      </div>
    </>
  );
}
