// The run bar under the top bar (spec §1; one-rule-runs §1.3, §1.7): what Claude is doing on this catalog right now,
// for everyone, in sentences ("Claude is working on Description. Your run on Subject Webpage is 2nd in line. It should
// start in about 6 min."), with Watch, Cancel and the way to the AI runs; after a run ends, its outcome until someone
// dismisses it. Watch and "Read the report" open the run in the AI runs panel (RunsPanel), whose run view becomes the
// report when the run ends. No " · " separators: who started a run is in the report's facts.
import { useState, type ReactNode } from "react";
import "../prompt/prompt.css";
import { Ico } from "../shell/icons";
import { apiClass } from "../shell/klass";
import { useReviewer } from "../shell/reviewer";
import { CLASS_NAME, href } from "../shell/router";
import { toast } from "../shell/ui";
import { compareOf, agentApi, andNames, elapsed, endedIcon, endedWords, openRuns, ruleNames, scopeWords, stateClass, waitingWords,
  type AgentConfig, type AgentRun, type LiveRun, type RecentRun, type RunNote,
} from "./api";
import { openPrompt } from "../prompt/PromptModal";
import { useReportRows } from "./Report";
import { classPrefix, useAgent, type AgentState } from "./state";
import { cancelQuestion, queueCount, timeLeftWords } from "./queueWords";
import "./agent.css";

/** `name`: the catalog's display name ("WVU"), for Cancel's question. Watch and Read the report open the AI runs panel on that run: one view of a run wherever you come from, with the
 * way up to the AI runs, the quiet warning, Cancel run and Mark as ended. */
export function RunBar({ catalog, name }: { catalog: string; name?: string }) {
  const agent = useAgent();
  const [, bump] = useState(0);
  const ended = shownEnded(agent);
  if (!agent.runs.length && !ended) return null;
  return <RunBarLine catalog={catalog} name={name ?? catalog} agent={agent} ended={ended}
    onWatch={(id) => openRuns(id)} onDismiss={(id) => { dismiss(id); bump((k) => k + 1); }} />;
}

/** The run that ended, while nothing is live, it is under a day old and nobody dismissed it here. */
function shownEnded({ runs, last, now }: AgentState): AgentRun | null {
  return runs.length === 0 && last && !dismissed(last.run_id) && last.ended_at
    && Date.parse(now) - Date.parse(last.ended_at) < SHOW_ENDED_HOURS * 3600_000 ? last : null;
}

interface Lineup { working: LiveRun[]; waiting: LiveRun[]; silent?: LiveRun; primary?: LiveRun }
interface Summary { text: ReactNode; tip?: string; cls: string }

interface RunBarLineProps {
  catalog: string; name: string; agent: AgentState; ended: AgentRun | null; onWatch: (id: string) => void; onDismiss: (id: string) => void;
}

function RunBarLine({ catalog, name, agent, ended, onWatch, onDismiss }: RunBarLineProps) {
  const me = useReviewer();
  const { lineup, summary: { text, tip, cls } } = useBarSummary(catalog, agent, ended, me);
  return (
    <div className={`run-bar ${cls}`} role="status" data-testid="run-bar">
      {lineup.silent ? <Ico name="signal" /> : agent.runs.length ? <span className="run-pulse" aria-hidden="true" /> : <Ico name={endedIcon(ended!)} />}
      <span className="run-text" title={tip}>{text}</span>
      <span className="run-actions">
        {ended && <EndedActions catalog={catalog} ended={ended} onWatch={onWatch} onDismiss={onDismiss} />}
        <LiveActions catalog={catalog} name={name} lineup={lineup} me={me} refresh={agent.refresh} onWatch={onWatch} />
        {agent.runs.length > 0 && <QueueButton slots={agent.slots} />}
      </span>
    </div>
  );
}

function useBarSummary(catalog: string, agent: AgentState, ended: AgentRun | null, me: string): { lineup: Lineup; summary: Summary } {
  const { data: feedback } = useReportRows(catalog, ended?.report_version ? ended.run_id : null);
  const lineup = lineupOf(agent.runs, me, agent.now);
  const summary = agent.runs.length ? liveSummary(agent, lineup, me) : endedSummary(ended!, agent.classes, feedback?.new_feedback ?? 0);
  return { lineup, summary };
}

function lineupOf(runs: LiveRun[], me: string, now: string): Lineup {
  const working = runs.filter((r) => r.state !== "waiting");
  const waiting = runs.filter((r) => r.state === "waiting");
  // the run Cancel and Mark as ended act on: yours in line first, else the first working
  const primary = waiting.find((r) => r.started_by === me) ?? working[0] ?? waiting[0];
  const silent = working.find((r) => isSilent(r, r.notes ?? [], now));
  return { working, waiting, silent, primary };
}

function liveSummary({ runs, recent, classes, now, config }: AgentState, { working, waiting, silent }: Lineup, me: string): Summary {
  const name = agentNameOf(config);
  const parts: ReactNode[] = [...working.map((r) => <>{classPrefix(r, classes)}{r === silent ? silentWords(r, me, now) : workingWords(r, name, me)}</>),
                ...waiting.map((r) => classPrefix(r, classes) + waitingWords(r, me)), ...decisionWords(runs, recent)];
  const text = <>{parts.map((p, i) => <span key={i}>{i ? " " : ""}{p}</span>)}</>;
  const tip = working[0] ? workingTip(working[0], working[0].notes ?? [], now) : undefined;
  return { text, tip, cls: silent ? "is-silent" : "is-live" };
}

/** Rules whose last run waits for decisions, while no live run works on them. */
function decisionWords(runs: LiveRun[], recent: Record<string, RecentRun>): string[] {
  const live = new Set(runs.flatMap((r) => r.scope.rules ?? []));
  return Object.entries(recent).filter(([rule, r]) => !live.has(rule) && r.state === "needs_you" && r.to_do_count && (r as { rule_name?: string }).rule_name)
    .map(([, r]) => `${(r as { rule_name?: string }).rule_name} needs ${r.to_do_count} decision${r.to_do_count === 1 ? "" : "s"} from you.`);
}

function endedSummary(e: AgentRun, classes: AgentState["classes"], n: number): Summary {
  const also = (e.also_changed ?? []).map((id) => e.rule_names?.[id] ?? id);
  const text = [`${classPrefix(e, classes)}${endedWords(e)}.`, also.length ? `It also changed ${andNames(also)}.` : "",
                n ? `${n} row${n === 1 ? " has" : "s have"} new feedback since.` : ""].filter(Boolean).join(" ");
  return { text, cls: stateClass(e) };
}

function EndedActions({ catalog, ended, onWatch, onDismiss }: {
  catalog: string; ended: AgentRun; onWatch: (id: string) => void; onDismiss: (id: string) => void;
}) {
  return (
    <>
      {published(ended) && <CompareLink catalog={catalog} run={ended} />}
      {ended.fallback_reason && <button className="btn" onClick={() => openPrompt(ended.fallback_reason!)}>Open the prompt</button>}
      <button className="btn" onClick={() => onWatch(ended.run_id)} title="Claude's report and progress notes">Read the report</button>
      <button className="run-x" aria-label="Dismiss" title="Dismiss" onClick={() => onDismiss(ended.run_id)}>×</button>
    </>
  );
}

/** Watch and Cancel, with the queue's icons. Mark as ended lives in the Watch view: one way to stop a run here is enough. */
function LiveActions({ catalog, name, lineup: { working, primary }, me, refresh, onWatch }: {
  catalog: string; name: string; lineup: Lineup; me: string; refresh: () => void; onWatch: (id: string) => void;
}) {
  return (
    <>
      {working[0] && <button className="btn q-watch" onClick={() => onWatch(working[0].run_id)}
        title="Claude's progress notes, the run's facts and the prompt"><Ico name="eye" />Watch</button>}
      {primary && <button className="btn q-cancel" onClick={() => cancelRun(catalog, name, primary, me, refresh)}
        title={`Cancel ${primary.started_by === me ? "your" : `${primary.started_by}'s`} run: Claude is stopped and its place goes to the next run`}>
        <Ico name="stop" />Cancel</button>}
    </>
  );
}

/** The way to the queue, always there while the bar shows: how many runs work and wait, on every catalog. */
function QueueButton({ slots }: { slots: AgentState["slots"] }) {
  const words = `AI runs: ${queueCount(slots)}`;
  return <>
    <span className="run-sep" aria-hidden="true" />
    <button className="btn q-queue" onClick={() => openRuns()} title="Every AI run working now or in line, on every catalog">
      <Ico name="queue" />{words}</button>
  </>;
}

async function cancelRun(catalog: string, name: string, run: LiveRun, me: string, refresh: () => void) {
  // the queue's words: "WVU Course: Credit Unit Value"
  const what = `${name} ${CLASS_NAME[run.cls ?? apiClass()]}: ${ruleNames(run).join(", ") || scopeWords(run.scope)}`;
  if (!window.confirm(cancelQuestion(run.started_by, me, what))) return;
  try { await agentApi.cancel(catalog, run.run_id, me); toast("Run cancelled"); } catch (e) { toast(String((e as Error).message)); }
  refresh();
}

function CompareLink({ catalog, run, className = "btn" }: { catalog: string; run: AgentRun; className?: string }) {
  const c = compareOf(run);
  if (!c) return null;
  return <a className={className} href={href(catalog, "compare", null, c)}
    title="What changed between the two rulesets, rule by rule">Compare v{c.a} → v{c.b}</a>;
}

/** No word from Claude this long after the message was delivered: it has probably stopped (sme-fixes spec §4). The
 * prompt makes a note Claude's first action, so the silence means something. `now` is server time, from the poll. */
export const SILENT_MS = 5 * 60_000;
export function isSilent(run: AgentRun, notes: RunNote[], now: string): boolean {
  if (run.state !== "running" || notes.some((n) => n.kind !== "studio")) return false;
  return Date.parse(now) - Date.parse(run.sent_at ?? run.created_at) >= SILENT_MS;
}
/** "Claude isn't responding on Program pages, Jared Diener's run. No word since it started 32 min ago; it may have
 * stopped." The real gap, not the 5-minute threshold. */
function silentWords(run: LiveRun, me: string, now: string): ReactNode {
  const what = onWhat(run);
  const whose = run.started_by === me ? "your run" : `${run.started_by}'s run`;
  const mins = Math.max(5, Math.round((Date.parse(now) - Date.parse(run.sent_at ?? run.created_at)) / 60_000));
  return <>Claude isn't responding{what ? <> on <b>{what}</b></> : ""}, {whose}. No word since it started {mins} min ago; it may have stopped.</>;
}

/** A working run's sentence: "Claude is working on Program pages for Jared Diener, about 2 min left." */
function workingWords(run: LiveRun, agentName: string, me: string): ReactNode {
  const what = onWhat(run);
  if (run.state === "sending") return what ? <>Starting Claude on <b>{what}</b>.</> : `Sending to the ${agentName}.`;
  const who = run.started_by === me ? "" : ` for ${run.started_by}`;
  const left = run.queue ? timeLeftWords(run.queue) : "";
  return what ? <>Claude is working on <b>{what}</b>{who}{left ? `, ${left}` : ""}.</> : `Claude is ${scopeWords(run.scope)}.`;
}

/** The hover line of a working run: who started it, and when Claude last wrote. */
function workingTip(run: AgentRun, notes: RunNote[], now: string): string {
  const lastNote = [...notes].reverse().find((n) => n.kind === "note");
  return `Started by ${run.started_by}, ${elapsed(run.sent_at ?? run.created_at, now)} ago. `
    + (lastNote ? `Last update ${elapsed(lastNote.at, now)} ago.` : "No update from Claude yet.");
}

/** What a run works on: its rules by name, or (older runs) a few words. */
const onWhat = (r: AgentRun) => (r.scope.kind === "rules" && ruleNames(r).length ? andNames(ruleNames(r)) : null);
const agentNameOf = (config: AgentConfig | null) => config?.agent_name ?? "Remote AI rule generator";
const published = (r: AgentRun) => r.ruleset_after != null && r.ruleset_before != null && r.ruleset_after > r.ruleset_before;

const DISMISSED = "studio.run.dismissed";
const SHOW_ENDED_HOURS = 24;
// remembered in this browser; where localStorage is unavailable (private mode, tests), until the page is reloaded
const gone = new Set<string>();
function dismissed(id: string): boolean {
  if (gone.has(id)) return true;
  try { return localStorage.getItem(`${DISMISSED}.${id}`) === "1"; } catch { return false; }
}
function dismiss(id: string): void {
  gone.add(id);
  try { localStorage.setItem(`${DISMISSED}.${id}`, "1"); } catch { /* private mode */ }
}
