import { AgenticPublicLogCard } from "@/components/app/jobs/AgenticPublicLogCard";
import JobOutputModal from "@/components/app/jobs/JobOutputModal";
import {
  AgenticModelLabel,
  AgenticRecipeStageList,
  isStageOrStatusLog,
  renderAgenticPublicLogLine,
} from "@/components/app/jobs/agenticPublicLogs";
import {
  isTerminalJobState,
  useJobWatcher,
} from "@/components/app/jobs/useJobWatcher";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import { useToast } from "@/components/ui/use-toast";
import { RecipeDetectionStatus, trpc } from "@/utils";
import { LoaderIcon, RotateCcw, ScrollText } from "lucide-react";
import { useEffect, useState } from "react";

export default function RecipeJobStatus({ recipeId }: { recipeId: number }) {
  const [jobOutputOpen, setJobOutputOpen] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [pollJob, setPollJob] = useState(false);
  const { toast } = useToast();
  const utils = trpc.useContext();
  const recipeQuery = trpc.recipes.detail.useQuery(
    { id: recipeId },
    {
      refetchInterval: (data) => {
        if (retrying) {
          return 2000;
        }
        if (
          data?.status === RecipeDetectionStatus.WAITING ||
          data?.status === RecipeDetectionStatus.IN_PROGRESS
        ) {
          return 2000;
        }
        return false;
      },
    }
  );
  const recipeStatus = recipeQuery.data?.status;
  const jobStatusQuery = trpc.recipes.configurationJobStatus.useQuery(
    { recipeId },
    {
      refetchInterval: (data) => {
        if (retrying && !data?.watchKey) {
          return 2000;
        }
        if (data?.watchKey) {
          return false;
        }
        if (
          recipeStatus === RecipeDetectionStatus.WAITING ||
          recipeStatus === RecipeDetectionStatus.IN_PROGRESS
        ) {
          return 2000;
        }
        return false;
      },
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }
  );
  const jobIsActive =
    !!jobStatusQuery.data?.state &&
    !isTerminalJobState(jobStatusQuery.data.state);
  const jobWatcher = useJobWatcher(jobStatusQuery.data?.watchKey ?? null, {
    poll: pollJob || jobIsActive,
  });
  const reconfigureRecipe = trpc.recipes.reconfigure.useMutation();
  const reconfigureAgenticRecipe = trpc.recipes.reconfigureAgentic.useMutation();

  useEffect(() => {
    setRetrying(false);
    setPollJob(false);
  }, [recipeId]);

  const recipe = recipeQuery.data;
  const isAgenticJob = jobStatusQuery.data?.kind === "agentic";
  const isRetrying =
    retrying ||
    reconfigureRecipe.isLoading ||
    reconfigureAgenticRecipe.isLoading;
  const agenticModel =
    jobStatusQuery.data?.kind === "agentic"
      ? jobStatusQuery.data.model
      : undefined;
  if (!recipe || (recipe.status === RecipeDetectionStatus.SUCCESS && !isAgenticJob)) {
    return null;
  }

  const isAgenticComplete =
    isAgenticJob && recipe.status === RecipeDetectionStatus.SUCCESS;
  const showAgenticRunningCard =
    isAgenticJob &&
    (recipe.status !== RecipeDetectionStatus.ERROR || isRetrying);
  const showDetectPendingCard =
    !showAgenticRunningCard &&
    ((recipe.status === RecipeDetectionStatus.WAITING && !isAgenticJob) ||
      (isRetrying && !isAgenticJob));
  const showErrorCard =
    recipe.status === RecipeDetectionStatus.ERROR && !isRetrying;
  const showOutputButton =
    !isAgenticComplete || jobWatcher.logs.length > 0;

  async function onReconfigure() {
    if (!recipe) {
      return;
    }
    const useAgentic = isAgenticJob;
    setRetrying(true);
    setPollJob(true);
    jobWatcher.resetLogs();
    utils.recipes.detail.setData({ id: recipeId }, (current) =>
      current
        ? {
            ...current,
            status: RecipeDetectionStatus.WAITING,
            detectionFailureReason: null,
          }
        : current
    );
    try {
      if (useAgentic) {
        const result = await reconfigureAgenticRecipe.mutateAsync({
          id: recipe.id,
        });
        utils.recipes.configurationJobStatus.setData({ recipeId }, {
          kind: "agentic",
          state: "waiting",
          progress: null,
          model: agenticModel ?? "",
          ...result,
        });
      } else {
        const result = await reconfigureRecipe.mutateAsync({ id: recipe.id });
        utils.recipes.configurationJobStatus.setData({ recipeId }, {
          kind: "detect",
          state: "waiting",
          progress: null,
          ...result,
        });
      }
      jobWatcher.resumeWatching();
      await Promise.all([recipeQuery.refetch(), jobStatusQuery.refetch()]);
      setRetrying(false);
    } catch (err) {
      setPollJob(false);
      jobWatcher.resumeWatching();
      setRetrying(false);
      await Promise.all([recipeQuery.refetch(), jobStatusQuery.refetch()]);
      toast({
        title: useAgentic
          ? "Could not retry agentic configuration"
          : "Could not redetect configuration",
        description: (err as Error).message,
        variant: "destructive",
      });
    }
  }

  return (
    <>
      {showAgenticRunningCard ? (
        <div className="mt-4 grid gap-2 md:grid-cols-[1fr_250px] lg:grid-cols-2 lg:gap-4">
          <AgenticPublicLogCard
            title="Agentic Configuration"
            logs={jobWatcher.logs}
            isRunning={!isAgenticComplete && !jobWatcher.isTerminal}
            isComplete={isAgenticComplete}
            startedAt={jobWatcher.startedAt}
            model={agenticModel}
            runningLabel="Agent is configuring this recipe…"
            completeLabel="Agent finished configuring this recipe."
            showStages
            stagesCompleted={isAgenticComplete}
          />
        </div>
      ) : null}
      {showDetectPendingCard ? (
        <div className="mt-4 grid gap-2 md:grid-cols-[1fr_250px] lg:grid-cols-2 lg:gap-4">
          <Card>
            <CardHeader>
              <CardDescription>Configuration Pending</CardDescription>
            </CardHeader>
            <CardContent className="text-sm">
              <p>
                Configuration detection hasn't started for this recipe. Please
                check back later.
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}
      {showErrorCard ? (
        <div className="mt-4 grid gap-2 md:grid-cols-[1fr_250px] lg:grid-cols-2 lg:gap-4">
          <Card>
            <CardHeader>
              <CardDescription>Configuration Error</CardDescription>
              {isAgenticJob ? (
                <AgenticModelLabel model={agenticModel} />
              ) : null}
            </CardHeader>
            <CardContent className="text-sm">
              <p className="text-red-800 font-semibold">
                {isAgenticJob
                  ? "The agentic configuration workflow failed for this recipe."
                  : "CTDL xTRA failed to detect a valid configuration for this recipe."}
              </p>
              {isAgenticJob ? (
                <div className="mt-4">
                  <AgenticRecipeStageList
                    logs={jobWatcher.logs}
                    completed={false}
                  />
                </div>
              ) : null}
              <p className="mt-4">You can adjust the URL, or try again.</p>
              <p className="mt-8">Failure reason:</p>
              {isAgenticJob ? (
                <p className="mt-2 text-sm whitespace-pre-wrap">
                  {recipe.detectionFailureReason}
                </p>
              ) : (
                <pre className="mt-2 text-xs overflow-x-auto">
                  {recipe.detectionFailureReason}
                </pre>
              )}
              {jobWatcher.logs.length > 0 ? (
                <Button
                  type="button"
                  className="mt-4"
                  variant="outline"
                  size="sm"
                  onClick={() => setJobOutputOpen(true)}
                >
                  <ScrollText className="w-4 h-4 mr-2" />
                  View output
                </Button>
              ) : null}
              <Button
                type="button"
                className="mt-8"
                variant="outline"
                size="sm"
                onClick={onReconfigure}
                disabled={isRetrying}
              >
                {isRetrying ? (
                  <LoaderIcon className="w-4 h-4 mr-2 animate-spin" />
                ) : (
                  <RotateCcw className="w-4 h-4 mr-2" />
                )}
                {isAgenticJob
                  ? "Retry agentic configuration"
                  : "Redetect configuration"}
              </Button>
            </CardContent>
          </Card>
        </div>
      ) : null}
      <JobOutputModal
        open={jobOutputOpen && showOutputButton}
        onOpenChange={setJobOutputOpen}
        logs={jobWatcher.logs}
        isRunning={!jobWatcher.isTerminal}
        renderLine={renderAgenticPublicLogLine}
        isStageOrStatusLine={isStageOrStatusLog}
      />
    </>
  );
}
