import { AgenticPublicLogCard } from "@/components/app/jobs/AgenticPublicLogCard";
import JobOutputModal from "@/components/app/jobs/JobOutputModal";
import {
  AgenticModelLabel,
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
import { ExtractionStatus, trpc } from "@/utils";
import {
  isAgenticCrawlEnabled,
  Step,
  type RecipeConfiguration,
} from "@common/types";
import { ScrollText } from "lucide-react";
import { useState } from "react";

type AgenticCrawlProgress = {
  pagesRegistered?: number;
};

type CrawlStepRef = {
  step: string;
};

export default function ExtractionAgenticCrawlStatus({
  extractionId,
  extractionStatus,
  agenticCrawlEnabled,
}: {
  extractionId: number;
  extractionStatus: ExtractionStatus;
  agenticCrawlEnabled: boolean;
}) {
  const [jobOutputOpen, setJobOutputOpen] = useState(false);
  const jobStatusQuery = trpc.extractions.agenticCrawlJobStatus.useQuery(
    { extractionId },
    {
      enabled: agenticCrawlEnabled,
      refetchInterval: (data) => {
        if (
          REFETCH_EXTRACTION_STATES.includes(extractionStatus) ||
          (data?.state && !isTerminalJobState(data.state))
        ) {
          return 2000;
        }
        return false;
      },
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }
  );

  const watchKey = jobStatusQuery.data?.watchKey ?? null;
  const jobIsActive =
    !!jobStatusQuery.data?.state &&
    !isTerminalJobState(jobStatusQuery.data.state);
  const shouldPoll =
    jobIsActive || REFETCH_EXTRACTION_STATES.includes(extractionStatus);
  const jobWatcher = useJobWatcher(watchKey, { poll: shouldPoll });

  if (!agenticCrawlEnabled) {
    return null;
  }

  if (!jobStatusQuery.data && !jobStatusQuery.isLoading) {
    return null;
  }

  const progress = jobStatusQuery.data?.progress as
    | AgenticCrawlProgress
    | null
    | undefined;
  const progressFromWatcher = jobWatcher.status?.progress as
    | AgenticCrawlProgress
    | null
    | undefined;
  const pagesRegistered =
    progress?.pagesRegistered ?? progressFromWatcher?.pagesRegistered;

  const jobState = jobStatusQuery.data?.state;
  const crawlJobFailed = jobState === "failed";
  const crawlJobComplete = jobState === "completed";
  const isRunning =
    !!jobState && !isTerminalJobState(jobState) && !jobWatcher.isTerminal;
  const showOutputButton =
    !crawlJobComplete || jobWatcher.logs.length > 0;

  const showRunningCard =
    jobStatusQuery.data &&
    !crawlJobFailed &&
    (isRunning || crawlJobComplete || jobWatcher.logs.length > 0);
  const showErrorCard = jobStatusQuery.data && crawlJobFailed;

  const extraContent =
    pagesRegistered !== undefined ? (
      <p className="text-muted-foreground">
        Detail pages registered:{" "}
        <span className="font-medium text-foreground">{pagesRegistered}</span>
      </p>
    ) : null;

  return (
    <>
      {showRunningCard ? (
        <div className="mt-4 grid gap-2 md:grid-cols-[1fr_250px] lg:grid-cols-2 lg:gap-4">
          <AgenticPublicLogCard
            title="Agentic crawl"
            logs={jobWatcher.logs}
            isRunning={isRunning}
            isComplete={crawlJobComplete}
            startedAt={jobWatcher.startedAt}
            model={jobStatusQuery.data?.model}
            runningLabel="Agent is browsing and registering detail pages…"
            completeLabel="Agent finished crawling. Remaining pages continue through extraction."
            extraContent={extraContent}
          />
        </div>
      ) : null}
      {showErrorCard ? (
        <div className="mt-4 grid gap-2 md:grid-cols-[1fr_250px] lg:grid-cols-2 lg:gap-4">
          <Card>
            <CardHeader>
              <CardDescription>Agentic crawl</CardDescription>
              <AgenticModelLabel model={jobStatusQuery.data?.model} />
            </CardHeader>
            <CardContent className="text-sm space-y-3">
              <p className="text-red-800 font-semibold">
                The agentic crawl job failed. Registered pages may still be
                processed if any were captured before the failure.
              </p>
              {extraContent}
              {jobWatcher.logs.length > 0 ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setJobOutputOpen(true)}
                >
                  <ScrollText className="w-4 h-4 mr-2" />
                  View output
                </Button>
              ) : null}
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

const REFETCH_EXTRACTION_STATES = [
  ExtractionStatus.IN_PROGRESS,
  ExtractionStatus.WAITING,
];

export function extractionUsesAgenticCrawl(
  recipeConfiguration: RecipeConfiguration | null | undefined,
  crawlSteps?: CrawlStepRef[]
): boolean {
  if (isAgenticCrawlEnabled(recipeConfiguration)) {
    return true;
  }
  return (
    crawlSteps?.some((step) => step.step === Step.AGENTIC_CRAWL) ?? false
  );
}