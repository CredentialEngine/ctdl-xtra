import JobOutputModal from "@/components/app/jobs/JobOutputModal";
import {
  AgenticModelLabel,
  AgenticRecipeStageList,
  isStageOrStatusLog,
  latestStatusFromLogs,
  renderAgenticPublicLogLine,
  renderMarkdown,
} from "@/components/app/jobs/agenticPublicLogs";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import { TimeElapsedText } from "@/useTimeElapsed";
import { Check, LoaderIcon, ScrollText } from "lucide-react";
import { useState, type ReactNode } from "react";

export type AgenticPublicLogCardProps = {
  title: string;
  logs: string[];
  isRunning: boolean;
  isComplete: boolean;
  startedAt: string | null;
  model?: string | null;
  runningLabel?: string;
  completeLabel?: string;
  showStages?: boolean;
  stagesCompleted?: boolean;
  /** When false, hide “View output” after success if there are no log lines. */
  alwaysShowOutputButton?: boolean;
  extraContent?: ReactNode;
  className?: string;
};

export function AgenticPublicLogCard({
  title,
  logs,
  isRunning,
  isComplete,
  startedAt,
  model,
  runningLabel = "Agent is running…",
  completeLabel = "Agent finished.",
  showStages = false,
  stagesCompleted = false,
  alwaysShowOutputButton = false,
  extraContent,
  className,
}: AgenticPublicLogCardProps) {
  const [jobOutputOpen, setJobOutputOpen] = useState(false);
  const lastStatus = latestStatusFromLogs(logs);
  const showOutputButton =
    alwaysShowOutputButton || !isComplete || logs.length > 0;
  const elapsedTickMs = isRunning ? 1000 : 0;
  const elapsed = (
    <TimeElapsedText
      startTimestamp={startedAt}
      tickIntervalMs={elapsedTickMs}
    />
  );

  return (
    <>
      <Card className={className}>
        <CardHeader>
          <CardDescription>{title}</CardDescription>
          <AgenticModelLabel model={model} />
        </CardHeader>
        <CardContent className="text-sm space-y-3">
          {isComplete ? (
            <div className="flex items-center">
              <Check className="mr-2 w-4 h-4" />
              <span>{completeLabel}</span>
            </div>
          ) : (
            <div className="flex items-center">
              <LoaderIcon className="animate-spin mr-2 w-4 h-4" />
              <span>{runningLabel}</span>
            </div>
          )}
          {showStages ? (
            <AgenticRecipeStageList
              logs={logs}
              completed={stagesCompleted}
            />
          ) : null}
          {extraContent}
          {lastStatus ? (
            <p
              className="font-serif text-muted-foreground line-clamp-6 break-words"
              title={lastStatus}
            >
              {renderMarkdown(lastStatus)}
              {startedAt ? <> · {elapsed}</> : null}
            </p>
          ) : startedAt && isRunning ? (
            <p className="text-muted-foreground">Running for {elapsed}</p>
          ) : null}
          {showOutputButton ? (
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
      <JobOutputModal
        open={jobOutputOpen && showOutputButton}
        onOpenChange={setJobOutputOpen}
        logs={logs}
        isRunning={isRunning}
        renderLine={renderAgenticPublicLogLine}
        isStageOrStatusLine={isStageOrStatusLog}
      />
    </>
  );
}
