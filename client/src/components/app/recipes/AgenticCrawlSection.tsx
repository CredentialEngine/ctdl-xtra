import { Control, useFormContext } from "react-hook-form";
import { Checkbox } from "@/components/ui/checkbox";
import {
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { PageType } from "../../../../../common/types";
import { ExpandableRecipeSection } from "./ExpandableRecipeSection";
import type { FormRecipeConfiguration } from "./RecipeLevel";

type ConfigurationForm = {
  configuration?: FormRecipeConfiguration;
};

function stripClassicRecipeFields(
  cfg: FormRecipeConfiguration | undefined
): FormRecipeConfiguration {
  return {
    pageType: PageType.DETAIL,
    pageLoadWaitTime: cfg?.pageLoadWaitTime,
    pageSetup: cfg?.pageSetup ?? { enabled: false, steps: [] },
    agenticCrawl: {
      enabled: true,
      extraInstructions: cfg?.agenticCrawl?.extraInstructions,
      maxTurns: cfg?.agenticCrawl?.maxTurns,
      maxBudgetUsd: cfg?.agenticCrawl?.maxBudgetUsd,
      agenticHints: cfg?.agenticCrawl?.agenticHints,
    },
  };
}

export function AgenticCrawlSection({
  control,
}: {
  // Shared across create/edit forms with different shape
  control: Control<ConfigurationForm>;
}) {
  const form = useFormContext<ConfigurationForm>();
  const agenticEnabled = form.watch("configuration.agenticCrawl.enabled");

  return (
    <ExpandableRecipeSection expanded contentClassName="space-y-4">
      <FormField
        control={control}
        name="configuration.agenticCrawl.enabled"
        render={({ field }) => (
          <FormItem className="flex flex-row items-start space-x-3 space-y-0 rounded-md border p-4">
            <FormControl>
              <Checkbox
                checked={field.value === true}
                onCheckedChange={(checked) => {
                  const enabled = checked === true;
                  field.onChange(enabled);
                  const cfg = form.getValues("configuration");
                  if (enabled) {
                    form.setValue(
                      "configuration",
                      stripClassicRecipeFields(cfg)
                    );
                  } else {
                    form.setValue("configuration", {
                      pageType: PageType.DETAIL,
                      pageLoadWaitTime: cfg?.pageLoadWaitTime,
                      pageSetup: cfg?.pageSetup ?? { enabled: false, steps: [] },
                      agenticCrawl: { enabled: false },
                    });
                  }
                }}
              />
            </FormControl>
            <div className="space-y-1 leading-none">
              <FormLabel className="text-base font-medium">
                Agentic crawl
              </FormLabel>
              <FormDescription>
                A browser agent explores the catalogue by clicks, registers
                detail pages, and runs normal extraction. Link regexes and recipe
                levels are not used.
              </FormDescription>
            </div>
          </FormItem>
        )}
      />

      {agenticEnabled && (
        <>
          <FormField
            control={control}
            name="configuration.pageLoadWaitTime"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Page load wait (seconds)</FormLabel>
                <FormControl>
                  <Input
                    type="number"
                    placeholder="0"
                    {...field}
                    onChange={(e) => {
                      const value = e.target.value
                        ? parseInt(e.target.value, 10)
                        : undefined;
                      field.onChange(value);
                    }}
                    value={(field.value ?? "") as string | number}
                  />
                </FormControl>
                <FormDescription>
                  Extra wait after navigation for dynamic catalogues (same as
                  recipe page load wait).
                </FormDescription>
                <FormMessage />
              </FormItem>
            )}
          />
          <FormField
            control={control}
            name="configuration.agenticCrawl.extraInstructions"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Extra instructions (optional)</FormLabel>
                <FormControl>
                  <Textarea
                    placeholder="e.g. Skip staff directories. Prioritize course detail pages under Academics."
                    className="min-h-[80px]"
                    {...field}
                    value={field.value ?? ""}
                  />
                </FormControl>
                <FormDescription>
                  Final instructions for the crawl agent. Placed last in its
                  prompt, so they refine or override the default crawl rules.
                </FormDescription>
                <FormMessage />
              </FormItem>
            )}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              control={control}
              name="configuration.agenticCrawl.maxTurns"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Max agent turns (optional)</FormLabel>
                  <FormControl>
                    <Input
                      type="number"
                      placeholder="200"
                      {...field}
                      onChange={(e) => {
                        const value = e.target.value
                          ? parseInt(e.target.value, 10)
                          : undefined;
                        field.onChange(value);
                      }}
                      value={(field.value ?? "") as string | number}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={control}
              name="configuration.agenticCrawl.maxBudgetUsd"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Max agent budget USD (optional)</FormLabel>
                  <FormControl>
                    <Input
                      type="number"
                      step="0.01"
                      placeholder="50"
                      {...field}
                      onChange={(e) => {
                        const value = e.target.value
                          ? parseFloat(e.target.value)
                          : undefined;
                        field.onChange(value);
                      }}
                      value={(field.value ?? "") as string | number}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          </div>
          <FormField
            control={control}
            name="configuration.agenticCrawl.agenticHints"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Prompt hints (optional)</FormLabel>
                <FormControl>
                  <Textarea
                    placeholder="e.g. Credential pages list the credential type under the page title; include continuing education certificates."
                    className="min-h-[60px]"
                    {...field}
                    value={field.value ?? ""}
                  />
                </FormControl>
                <FormDescription>
                  Early context for the crawl agent, shown before it starts
                  browsing. Use for what to look for, not how to behave.
                </FormDescription>
                <FormMessage />
              </FormItem>
            )}
          />
        </>
      )}
    </ExpandableRecipeSection>
  );
}
