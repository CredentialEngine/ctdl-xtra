import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/use-toast";
import { trpc } from "@/utils";
import { useEffect, useState } from "react";

export function AgenticRecipeMaxTurnsForm() {
  const settingQuery = trpc.settings.detail.useQuery({
    key: "AGENTIC_RECIPE_MAX_TURNS",
  });
  const updateMutation = trpc.settings.setAgenticRecipeMaxTurns.useMutation();
  const [maxTurns, setMaxTurns] = useState(
    settingQuery.data?.value !== undefined ? String(settingQuery.data.value) : ""
  );
  const { toast } = useToast();

  useEffect(() => {
    setMaxTurns(
      settingQuery.data?.value !== undefined
        ? String(settingQuery.data.value)
        : ""
    );
  }, [settingQuery.data]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const parsed = parseInt(maxTurns, 10);
    if (Number.isNaN(parsed) || parsed < 1) {
      toast({
        title: "Invalid max turns",
        description: "Please enter a positive whole number.",
        variant: "destructive",
      });
      return;
    }
    try {
      await updateMutation.mutateAsync(parsed);
      toast({
        title: "Max Turns Updated",
        description: "Agentic recipe max turns has been updated.",
      });
      settingQuery.refetch();
    } catch (error) {
      toast({
        title: "Error",
        description: "There was an error updating the max turns.",
        variant: "destructive",
      });
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <Card className="flex-1 h-full w-[440px]">
        <CardHeader>
          <CardTitle>Agentic Recipe Max Turns</CardTitle>
          <CardDescription>
            Maximum number of agent turns for agentic recipe configuration.
            {settingQuery.data?.value !== undefined && typeof settingQuery.data.value === "number" && (
              <span className="ml-1">(Current: {settingQuery.data.value})</span>
            )}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-6">
          <div className="grid gap-2">
            <Label htmlFor="agentic_recipe_max_turns">New max turns</Label>
            <Input
              id="agentic_recipe_max_turns"
              placeholder="e.g. 200"
              value={maxTurns}
              onChange={(e) => { setMaxTurns(e.target.value) }}
              type="number"
              inputMode="numeric"
              min="1"
              step="1"
            />
          </div>
        </CardContent>
        <CardFooter>
          <Button
            variant="outline"
            disabled={settingQuery.isLoading || updateMutation.isLoading}
          >
            Update
          </Button>
        </CardFooter>
      </Card>
    </form>
  );
}

export function AgenticRecipeMaxBudgetForm() {
  const settingQuery = trpc.settings.detail.useQuery({
    key: "AGENTIC_RECIPE_MAX_BUDGET",
  });
  const updateMutation = trpc.settings.setAgenticRecipeMaxBudget.useMutation();
  const [maxBudget, setMaxBudget] = useState(
    settingQuery.data?.value !== undefined ? String(settingQuery.data.value) : ""
  );
  const { toast } = useToast();

  useEffect(() => {
    setMaxBudget(
      settingQuery.data?.value !== undefined
        ? String(settingQuery.data.value)
        : ""
    );
  }, [settingQuery.data]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const parsed = parseFloat(maxBudget);
    if (Number.isNaN(parsed) || parsed < 0) {
      toast({
        title: "Invalid budget",
        description: "Please enter a non-negative number.",
        variant: "destructive",
      });
      return;
    }
    try {
      await updateMutation.mutateAsync(parsed);
      toast({
        title: "Budget Updated",
        description: "Agentic recipe max budget has been updated.",
      });
      settingQuery.refetch();
    } catch (error) {
      toast({
        title: "Error",
        description: "There was an error updating the budget.",
        variant: "destructive",
      });
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <Card className="flex-1 h-full w-[440px]">
        <CardHeader>
          <CardTitle>Agentic Recipe Max Budget</CardTitle>
          <CardDescription>
            Maximum USD budget for agentic recipe configuration runs.
            {settingQuery.data?.value !== undefined && typeof settingQuery.data.value === "number" && (
              <span className="ml-1">(Current: ${settingQuery.data.value})</span>
            )}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-6">
          <div className="grid gap-2">
            <Label htmlFor="agentic_recipe_max_budget">New budget (USD)</Label>
            <Input
              id="agentic_recipe_max_budget"
              placeholder="e.g. 15.00"
              value={maxBudget}
              onChange={(e) => { setMaxBudget(e.target.value) }}
              type="number"
              inputMode="decimal"
              min="0"
              step="0.01"
            />
          </div>
        </CardContent>
        <CardFooter>
          <Button
            variant="outline"
            disabled={settingQuery.isLoading || updateMutation.isLoading}
          >
            Update
          </Button>
        </CardFooter>
      </Card>
    </form>
  );
}
