import { cn } from "@/utils";
import {
  AGENTIC_RECIPE_STAGE_LABELS,
  agenticRecipeStageUiStates,
  latestAgenticRecipeStageFromLogs,
  parseAgenticRecipeStageLog,
  type AgenticRecipeStageUiState,
} from "@common/recipe";
import { anthropicModelLabel } from "@common/anthropicModels";
import {
  AGENTIC_RECIPE_STAGES,
  type AgenticRecipeStage,
} from "@common/types";
import { Check, ChevronsRight } from "lucide-react";
import { Fragment, type ReactNode } from "react";

export const STATUS_LOG_PREFIX = "<status>";
export const STATUS_LOG_SUFFIX = "</status>";
export const TOOL_LOG_PREFIX = "<tool>";
export const TOOL_LOG_SUFFIX = "</tool>";

export function parseTaggedLogMessage(
  line: string,
  prefix: string,
  suffix: string
): string | null {
  if (!line.startsWith(prefix)) {
    return null;
  }
  let message = line.slice(prefix.length);
  if (message.endsWith(suffix)) {
    message = message.slice(0, -suffix.length);
  }
  message = message.trim();
  return message || null;
}

export function parseStatusLogMessage(line: string): string | null {
  return parseTaggedLogMessage(line, STATUS_LOG_PREFIX, STATUS_LOG_SUFFIX);
}

export function parseToolLogMessage(line: string): string | null {
  return parseTaggedLogMessage(line, TOOL_LOG_PREFIX, TOOL_LOG_SUFFIX);
}

export function isStageOrStatusLog(line: string): boolean {
  return (
    parseAgenticRecipeStageLog(line) !== null ||
    parseStatusLogMessage(line) !== null ||
    line.includes("```")
  );
}

function isSafeHttpUrl(href: string): boolean {
  try {
    const url = new URL(href);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

function renderMarkdownCodeBlock(code: string, key: string) {
  return (
    <pre
      key={key}
      className="my-1 box-border block w-full max-w-full max-h-[50vh] overflow-auto whitespace-pre rounded-md border bg-muted/60 p-2 font-mono text-xs"
    >
      {code}
    </pre>
  );
}

export function renderMarkdown(text: string, keyPrefix = "md"): ReactNode {
  const fencePattern = /```[^\n]*\n?([\s\S]*?)```/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let blockIndex = 0;
  for (const match of text.matchAll(fencePattern)) {
    const index = match.index ?? 0;
    if (index > lastIndex) {
      nodes.push(
        <Fragment key={`${keyPrefix}-p-${blockIndex}`}>
          {renderInlineMarkdown(
            text.slice(lastIndex, index),
            `${keyPrefix}-i-${blockIndex}`
          )}
        </Fragment>
      );
    }
    nodes.push(
      renderMarkdownCodeBlock(
        match[1].replace(/^\n/, "").replace(/\n$/, ""),
        `${keyPrefix}-c-${blockIndex}`
      )
    );
    lastIndex = index + match[0].length;
    blockIndex += 1;
  }
  if (lastIndex < text.length) {
    nodes.push(
      <Fragment key={`${keyPrefix}-p-end`}>
        {renderInlineMarkdown(text.slice(lastIndex), `${keyPrefix}-i-end`)}
      </Fragment>
    );
  }
  return nodes;
}

function renderInlineMarkdown(text: string, keyPrefix = "md"): ReactNode {
  const pattern = /\[([^\]]*)\]\(([^)]+)\)|`([^`]+)`|\*\*(.+?)\*\*/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let matchIndex = 0;
  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > lastIndex) {
      nodes.push(
        <Fragment key={`${keyPrefix}-t-${matchIndex}`}>
          {text.slice(lastIndex, index)}
        </Fragment>
      );
    }
    const key = `${keyPrefix}-${matchIndex}`;
    if (match[2] !== undefined) {
      const href = match[2];
      const label = match[1] ?? "";
      if (isSafeHttpUrl(href)) {
        nodes.push(
          <a
            key={key}
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-2 hover:opacity-80"
          >
            {renderInlineMarkdown(label, key)}
          </a>
        );
      } else {
        nodes.push(<Fragment key={key}>{match[0]}</Fragment>);
      }
    } else if (match[3] !== undefined) {
      nodes.push(
        <pre key={key} className="inline whitespace-pre-wrap font-mono">
          {match[3]}
        </pre>
      );
    } else {
      nodes.push(
        <strong key={key}>
          {renderInlineMarkdown(match[4] ?? "", key)}
        </strong>
      );
    }
    lastIndex = index + match[0].length;
    matchIndex += 1;
  }
  if (lastIndex < text.length) {
    nodes.push(
      <Fragment key={`${keyPrefix}-t-end`}>{text.slice(lastIndex)}</Fragment>
    );
  }
  return nodes;
}

export function renderAgenticPublicLogLine(line: string) {
  const stage = parseAgenticRecipeStageLog(line);
  if (stage) {
    return (
      <>
        <em className="text-yellow-800">Stage:</em>{" "}
        {AGENTIC_RECIPE_STAGE_LABELS[stage]}
      </>
    );
  }
  const statusMessage = parseStatusLogMessage(line);
  if (statusMessage) {
    return (
      <>
        <em className="text-green-800">Status changed:</em>{" "}
        {renderMarkdown(statusMessage)}
      </>
    );
  }
  const toolMessage = parseToolLogMessage(line);
  if (toolMessage) {
    return (
      <>
        <em className="text-fuchsia-700">Tool:</em>{" "}
        {renderMarkdown(toolMessage)}
      </>
    );
  }
  return renderMarkdown(line);
}

export function latestStatusFromLogs(logs: string[]): string | null {
  for (let i = logs.length - 1; i >= 0; i--) {
    const statusMessage = parseStatusLogMessage(logs[i]);
    if (statusMessage) {
      return statusMessage;
    }
  }
  return null;
}

const STAGE_STATE_STYLES: Record<
  AgenticRecipeStageUiState,
  { row: string; indicator: string; label: string }
> = {
  pending: {
    row: "text-gray-700",
    indicator: "bg-gray-700",
    label: "Pending",
  },
  in_progress: {
    row: "text-yellow-500",
    indicator: "text-yellow-500",
    label: "In progress",
  },
  done: {
    row: "text-green-600",
    indicator: "text-green-600",
    label: "Done",
  },
};

function StageIndicator({ state }: { state: AgenticRecipeStageUiState }) {
  const styles = STAGE_STATE_STYLES[state];
  if (state === "pending") {
    return (
      <span
        className={cn(
          "h-2.5 w-2.5 shrink-0 rounded-full",
          styles.indicator
        )}
        aria-hidden
      />
    );
  }
  if (state === "in_progress") {
    return (
      <ChevronsRight
        className={cn("h-4 w-4 shrink-0", styles.indicator)}
        aria-hidden
      />
    );
  }
  return (
    <Check
      className={cn("h-4 w-4 shrink-0", styles.indicator)}
      aria-hidden
    />
  );
}

export function AgenticRecipeStageList({
  logs,
  completed,
}: {
  logs: string[];
  completed: boolean;
}) {
  const current = latestAgenticRecipeStageFromLogs(logs);
  const states = agenticRecipeStageUiStates(current, { completed });

  return (
    <ol className="space-y-2">
      {AGENTIC_RECIPE_STAGES.map((stage: AgenticRecipeStage) => {
        const state = states[stage];
        const styles = STAGE_STATE_STYLES[state];
        return (
          <li
            key={stage}
            className={cn("flex items-center gap-2 text-sm", styles.row)}
          >
            <StageIndicator state={state} />
            <span>{AGENTIC_RECIPE_STAGE_LABELS[stage]}</span>
            <span className="sr-only">{styles.label}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function AgenticModelLabel({ model }: { model?: string | null }) {
  if (!model) {
    return null;
  }
  return (
    <p className="text-xs opacity-80">Model: {anthropicModelLabel(model)}</p>
  );
}
