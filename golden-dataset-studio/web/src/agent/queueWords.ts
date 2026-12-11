// What the queue and the run bar say about a working run (docs/qrspi/queue-actions/03-spec.md): an estimate only while
// it is honest, and "No word" once Claude has said nothing for 5 minutes after the start.
import { toast } from "../shell/ui";
import { agentApi, type Queue, type QueueRun, type Slots } from "./api";
import { noteRunClass } from "../shell/klass";
import type { ClassSlug } from "../shell/router";

/** No note from Claude this long after the start: it has probably stopped. The prompt makes a note Claude's first
 * action, so the silence means something (sme-fixes spec §4; the run bar's `isSilent` uses the same rule). */
export const QUIET_MS = 5 * 60_000;

/** Minutes since a working run started, when Claude hasn't written a note yet and it has been 5 minutes; else null. */
export function quietMinutes(startedAt: string | null | undefined, lastNoteAt: string | null | undefined, now: string): number | null {
  if (lastNoteAt || !startedAt) return null;
  const ms = Date.parse(now) - Date.parse(startedAt);
  return ms >= QUIET_MS ? Math.round(ms / 60_000) : null;
}

/** The time part of a working run's line: "about 2 min left", "taking longer than most (about 6 min)". */
export function timeLeftWords(q: { left_min?: number | null; over_median?: boolean; median_min?: number }): string {
  if (q.over_median) return `taking longer than most (about ${q.median_min ?? 6} min)`;
  return q.left_min != null ? `about ${q.left_min} min left` : "";
}

/** A queue row's grey line under a working run, and whether Claude has gone quiet (the line is then amber). */
export function workingLine(q: QueueRun, now: string): { text: string; quiet: boolean } {
  const m = q.minutes_so_far ?? 0;
  if (q.state === "running" && quietMinutes(q.since, q.last_note_at, now) != null)
    return { text: `${q.started_by}. Started ${m} min ago. No word from Claude yet; it may have stopped.`, quiet: true };
  const left = timeLeftWords(q);
  return { text: `${q.started_by}. Started ${m} min ago${left ? `, ${left}` : ""}`, quiet: false };
}

/** What the queue holds now, on every catalog: "2 working, 1 waiting", "1 of 2 working", "none working". The words
 * every way into the AI runs panel uses, so it reads as the queue as well as the history. */
export function queueCount(slots: Slots | null | undefined): string {
  return countWords(slots?.live.length ?? 0, slots?.waiting.length ?? 0, slots?.cap ?? 2);
}

/** The same words from the queue the AI runs panel polls. */
export function queueCountOf(q: Queue | null | undefined): string {
  return countWords(q?.working.length ?? 0, q?.waiting.length ?? 0, q?.cap ?? 2);
}

function countWords(working: number, waiting: number, cap: number): string {
  if (waiting) return `${working} working, ${waiting} waiting`;
  return working ? `${working} of ${cap} working` : "none working";
}

/** "Jared Diener's run on AVC LearningProgram: Program pages", "your run on …": the words Cancel asks with. */
export function cancelQuestion(who: string, me: string, what: string): string {
  return `Cancel ${who === me ? "your" : `${who}'s`} run on ${what}? Claude is stopped and its place goes to the next run.`;
}

/** Mark any live run as ended, with a short note on what happened: for a run whose Claude already stopped by itself.
 * False when not asked through. */
export async function markAnyEnded(run: { run: string; catalog: string; class?: ClassSlug }, me: string): Promise<boolean> {
  const outcome = window.prompt("Mark this run as ended? Use this when Claude has clearly stopped without saying so. "
    + "A short note on what happened (optional):", "");
  if (outcome === null) return false;
  noteRunClass(run.run, run.class ?? "course");
  try { await agentApi.end(run.catalog, run.run, me, outcome || undefined); toast("Run marked as ended"); return true; }
  catch (e) { toast(String((e as Error).message)); return false; }
}

/** Cancel any live run, on any catalog and class (anyone may, as in the run bar). False when not asked through. */
export async function cancelAnyRun(run: { run: string; catalog: string; class?: ClassSlug; started_by: string }, me: string,
                                   what: string): Promise<boolean> {
  if (!window.confirm(cancelQuestion(run.started_by, me, what))) return false;
  noteRunClass(run.run, run.class ?? "course");  // its class goes with every call about it
  try { await agentApi.cancel(run.catalog, run.run, me); toast("Run cancelled"); return true; }
  catch (e) { toast(String((e as Error).message)); return false; }
}
