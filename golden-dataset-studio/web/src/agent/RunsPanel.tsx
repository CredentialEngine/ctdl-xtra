// AI runs: the queue (the runs working now and the runs in line, on every catalog: one-rule-runs §1.7), then every
// run of Claude on this catalog, newest first; one run's report (rendered from `report.resolved.json`, or an older run's
// Markdown `summary.md`), its progress notes, and the exact prompt it was given. Read-only. Opened from the footer, the
// bottom of the rule list, the run bar (See the queue, Read the report), and a rule's AI status (`rule`: that rule's
// runs, spec §1.5).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Markdown } from "../prompt/markdown";
import "../prompt/prompt.css";
import { Ico } from "../shell/icons";
import { useReviewer } from "../shell/reviewer";
import { CLASS_NAME, href, parseRoute, type ClassSlug } from "../shell/router";
import { compareOf, agentApi, agentApi2, andNames, elapsed, LIVE, ordinal, ruleNames, scopeWords, type AgentRun, type Queue, type QueueRun, type RunDetail,
} from "./api";
import { apiClass, classOfRule, inClass, noteRunClass } from "../shell/klass";
import { cancelAnyRun, markAnyEnded, queueCountOf, quietMinutes, workingLine } from "./queueWords";
import { NavBar } from "./NavBar";
import { Report } from "./Report";
import { classPrefix, useAgent } from "./state";
import { openRunDialog } from "./RunDialog";
import "./agent.css";

interface RunsPanelProps { catalog: string; initial: string | null; rule?: string | null; ruleName?: string | null; onClose: () => void }
interface RunsData { runs: AgentRun[] | null; error: string | null; queue: Queue | null; busy: boolean; refreshQueue: () => void }
/** The run the panel shows: one of this catalog's, or one from the queue, on any catalog and class. */
interface Opened { id: string; catalog: string; cls?: ClassSlug; name?: string; /** "AVC Course: Entry Condition" */ what?: string }

export function RunsPanel({ catalog, initial, rule = null, ruleName = null, onClose }: RunsPanelProps) {
  const { open, setOpen, only, setOnly, data, back } = usePanel(catalog, initial, rule);
  const title = useOpenTitle(open, data.runs);
  useCloseTriggers(onClose);
  return (
    <div className="ac-back" onClick={onClose}>
      <aside className="run-watch runs-panel" role="dialog" aria-modal="true" aria-labelledby="runs-h" onClick={(e) => e.stopPropagation()}>
        {open ? <NavBar up="AI runs" upNote={queueCountOf(data.queue)} title={title} titleId="runs-h" onUp={back} onClose={onClose} />
          : <RunsHead title={panelTitle(only, ruleName)} onClose={onClose} />}
        {open ? <RunDetailView open={open} onEnded={back} onClose={onClose} />
          : <RunsBody only={only} ruleName={ruleName} data={data} onOpen={(id) => setOpen({ id, catalog })} onOpenQueued={(w) => setOpen(openedOf(w))} onEvery={() => setOnly(null)} onClose={onClose} />}
      </aside>
    </div>
  );
}

/** Which run is open (none: the lists), whose runs the lists show, and going back to the lists. */
function usePanel(catalog: string, initial: string | null, rule: string | null) {
  const [open, setOpen] = useState<Opened | null>(initial ? { id: initial, catalog } : null);
  const [only, setOnly] = useState<string | null>(rule);
  const data = useRunsData(catalog, only);
  return { open, setOpen, only, setOnly, data, back: () => { setOpen(null); data.refreshQueue(); } };
}

const openedOf = (w: QueueRun): Opened => ({ id: w.run, catalog: w.catalog, cls: w.class, name: w.catalog_name, what: `${whereOf(w)}: ${ruleWords(w)}` });

/** The open run's title in the bar: where and what, from its queue row, else from the runs the Studio polls (the run
 * bar's: a run opened with Watch) or this catalog's past runs. */
function useOpenTitle(open: Opened | null, runs: AgentRun[] | null): string {
  const { runs: live, last } = useAgent();
  if (!open) return "";
  if (open.what) return open.what;
  const r = [...live, ...(last ? [last] : []), ...(runs ?? [])].find((x) => x.run_id === open.id);
  if (!r) return "AI run";
  return r.rule_names ? `AI run on ${ruleNames(r).join(", ")}` : `AI run ${scopeWords(r.scope)}`;
}

function panelTitle(only: string | null, ruleName: string | null): string {
  return only ? `AI runs on ${ruleName ?? only}` : "AI runs";
}

function useRunsData(catalog: string, only: string | null): RunsData {
  const { runs, error } = useRunHistory(catalog, only);
  const { queue, refresh: refreshQueue } = useQueue(only);
  const busy = !!queue && (queue.working.length > 0 || queue.waiting.length > 0);
  return { runs, error, queue, busy, refreshQueue };
}

function useRunHistory(catalog: string, only: string | null): { runs: AgentRun[] | null; error: string | null } {
  const { classes } = useAgent();
  const [runs, setRuns] = useState<AgentRun[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setRuns(null);
    fetchHistory(catalog, only, classes).then((r) => { if (live) setRuns(r); }, (e) => { if (live) setError(String(e.message ?? e)); });
    return () => { live = false; };
  }, [catalog, only, classes.join(",")]);  // eslint-disable-line react-hooks/exhaustive-deps
  return { runs, error };
}

/** With All classes: every class's runs, each tagged with its class, newest first. */
function fetchHistory(catalog: string, only: string | null, classes: ClassSlug[]): Promise<AgentRun[]> {
  const each = classes.length > 1 && !only ? classes : [only ? classOfRule(only) ?? apiClass() : apiClass()];
  return Promise.all(each.map((cls) => inClass(cls, () => (only ? agentApi2.ofRule(catalog, only) : agentApi.history(catalog)))
    .then((rs) => (each.length > 1 ? rs.map((r) => { noteRunClass(r.run_id, cls); return { ...r, cls }; }) : rs))))
    .then((xs) => xs.flat().sort((a, b) => b.created_at.localeCompare(a.created_at)));
}

/** The queue, every few seconds while the panel is open (its labels and lines follow Claude's notes). */
function useQueue(only: string | null): { queue: Queue | null; refresh: () => void } {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (only) return;
    let live = true;
    const load = () => agentApi2.queue().then((q) => { if (live) setQueue(q); }, () => {});
    load();
    const id = window.setInterval(() => { if (document.visibilityState !== "hidden") load(); }, QUEUE_POLL_MS);
    return () => { live = false; window.clearInterval(id); };
  }, [only, tick]);
  return { queue, refresh: () => setTick((k) => k + 1) };
}
const QUEUE_POLL_MS = 5000;

function useCloseTriggers(onClose: () => void): void {
  useCloseOnEscape(onClose);
  useCloseOnTabChange(onClose);
}

function useCloseOnEscape(onClose: () => void): void {
  useEffect(() => {
    const on = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [onClose]);
}

/** A link in a report to another tab (Compare vN → vM, Values changed's Compare): show that tab, not this drawer.
 * Subscribed once: App re-renders on the same hashchange (a discrete event, flushed during the dispatch), and a
 * listener re-subscribed for a new onClose would be removed before the browser calls it. */
function useCloseOnTabChange(onClose: () => void): void {
  const openedOn = useRef(parseRoute(location.hash).tab);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const on = () => { if (parseRoute(location.hash).tab !== openedOn.current) close.current(); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
}

function RunsHead({ title, onClose }: { title: string; onClose: () => void }) {
  return (
    <div className="ac-head">
      <h2 id="runs-h">{title}</h2>
      <button className="ac-x" aria-label="Close" onClick={onClose}>×</button>
    </div>
  );
}

function RunsBody({ only, ruleName, data: { runs, error, queue, busy, refreshQueue }, onOpen, onOpenQueued, onEvery, onClose }: {
  only: string | null; ruleName: string | null; data: RunsData; onOpen: (id: string) => void; onOpenQueued: (w: QueueRun) => void;
  onEvery: () => void; onClose: () => void;
}) {
  const me = useReviewer();
  if (error) return <p className="prompt-error runs-pad">{error}</p>;
  return <>
    <div className="runs-detail" data-testid="runs-list">
      {only && <ImproveRule only={only} ruleName={ruleName} onClose={onClose} />}
      {busy ? <QueueSections q={queue!} me={me} onOpen={onOpenQueued} onClose={onClose} onChanged={refreshQueue} /> : !only && queue && <QueueIdle />}
      <PastRuns runs={runs} busy={busy} heading={busy || (!only && !!queue)} only={only} onOpen={onOpen} />
    </div>
    {only && <div className="ac-foot"><button className="linkish" onClick={onEvery}>Every AI run on this catalog</button></div>}
  </>;
}

function ImproveRule({ only, ruleName, onClose }: { only: string; ruleName: string | null; onClose: () => void }) {
  return (
    <section className="runs-sec runs-head-acts">
      <button className="btn" onClick={() => { onClose(); openRunDialog([only]); }}><Ico name="spark" />Improve {ruleName ?? only}</button>
    </section>
  );
}

/** Nothing working or waiting: say so, so the panel reads as the queue too, not only the history. */
function QueueIdle() {
  return <section className="runs-sec" data-testid="queue-idle">
    <p className="faint">No AI run is working or waiting. Runs show here while they work or wait for a place, on every catalog.</p>
  </section>;
}

function PastRuns({ runs, busy, heading, only, onOpen }: {
  runs: AgentRun[] | null; busy: boolean; heading: boolean; only: string | null; onOpen: (id: string) => void;
}) {
  const { classes } = useAgent();
  const shown = (runs ?? []).filter((r) => !busy || !LIVE.includes(r.state));
  return (
    <section className={heading ? "runs-sec" : "runs-sec runs-plain"}>
      {heading && <h3>Past AI runs</h3>}
      {!runs ? <p className="faint">Loading…</p>
        : shown.length === 0
          ? <p className="faint">{only ? "No AI run has worked on this rule yet." : "No runs yet on this catalog."}</p>
        : <ol className="runs-list">{shown.map((r) => <RunItem key={r.run_id} run={r} classes={classes} onOpen={onOpen} />)}</ol>}
    </section>
  );
}

function RunItem({ run: r, classes, onOpen }: { run: AgentRun; classes: ClassSlug[]; onOpen: (id: string) => void }) {
  return (
    <li>
      <button className="runs-item" onClick={() => onOpen(r.run_id)} data-run={r.run_id}>
        <span className={`runs-state s-${r.state}`}>{STATE[r.state] ?? r.state}</span>
        <span className="runs-what">{classPrefix(r, classes)}{r.outcome ?? (r.scope.kind === "rules" && r.rule_names
          ? `Improving ${andNames((r.scope.rules ?? []).map((id) => r.rule_names?.[id] ?? id))}` : scopeWords(r.scope))}</span>
        <span className="runs-meta faint">{runMeta(r)}</span>
      </button>
    </li>
  );
}

interface QueueActs { q: Queue; me: string; onOpen: (w: QueueRun) => void; onClose: () => void; onChanged: () => void }

/** "Working now: 2 of 2 places", "Waiting", and where the estimates come from (spec §1.7). Each row links to its
 * catalog and opens its run (Watch); anyone can cancel it (queue-actions spec). */
export function QueueSections(p: QueueActs) {
  return <>
    <WorkingSection {...p} />
    {p.q.waiting.length > 0 && <WaitingSection {...p} />}
  </>;
}

function WorkingSection(p: QueueActs) {
  const { q } = p;
  return (
    <section className="runs-sec" data-testid="queue-working">
      <h3>Working now: {q.working.length} of {q.cap} place{q.cap === 1 ? "" : "s"}</h3>
      {q.working.length === 0 ? <p className="faint">No run is working.</p>
        : <ol className="runs-list">{q.working.map((w) => <WorkingRow key={w.run} w={w} {...p} />)}</ol>}
    </section>
  );
}

/** A working run: "Working" while Claude reports, "No word" (amber, still) once it has been quiet 5 minutes. */
function WorkingRow(p: QueueActs & { w: QueueRun }) {
  const line = workingLine(p.w, p.q.now ?? new Date().toISOString());
  return <QueueRow {...p} watch
    state={line.quiet ? <span className="runs-state s-quiet">No word</span> : <WorkingLabel w={p.w} />}
    meta={<span className={`runs-meta ${line.quiet ? "q-warn" : "faint"}`}>{line.text}</span>} />;
}

/** "Working", with the run bar's pulse and a sweep across the word: it moves only while Claude is reporting. */
function WorkingLabel({ w }: { w: QueueRun }) {
  if (w.state === "sending") return <span className="runs-state s-sending">Starting</span>;
  return (
    <span className="runs-state s-running">
      <span className="q-live" title="Claude is reporting as it goes"><span className="run-pulse" aria-hidden="true" /><span className="q-shimmer">Working</span></span>
    </span>
  );
}

function WaitingSection(p: QueueActs) {
  const { q } = p;
  return (
    <section className="runs-sec" data-testid="queue-waiting">
      <h3>Waiting</h3>
      <ol className="runs-list">{q.waiting.map((w) => (
        <QueueRow key={w.run} w={w} {...p} watch={false}
          state={<span className="runs-state s-waiting">{ordinal(w.place ?? 1)} in line</span>}
          meta={<span className="runs-meta faint">{w.started_by}. Starts in about {Math.max(1, w.start_in_min ?? 1)} min</span>} />))}
      </ol>
      {q.note && <p className="faint">{q.note}</p>}
    </section>
  );
}

/** One run in the queue: its catalog (a link), its rules, a line, Watch (working runs) and Cancel. Clicking the row
 * opens the run, as Watch does. */
function QueueRow(p: QueueActs & { w: QueueRun; state: ReactNode; meta: ReactNode; watch: boolean }) {
  const { w, me, onOpen, onClose } = p;
  return (
    <li>
      <div className="runs-item q-item" data-run={w.run} role="button" tabIndex={0} title="Open this run: Claude's progress notes and the prompt"
        onClick={() => onOpen(w)} onKeyDown={(e) => { if (e.key === "Enter") onOpen(w); }}>
        {p.state}
        <span className="runs-what"><CatalogLink w={w} onClose={onClose} />: {ruleWords(w)}{w.started_by === me ? " (yours)" : ""}</span>
        {p.meta}
        <QueueRowActs {...p} />
      </div>
    </li>
  );
}

/** "AVC LearningProgram": opens that catalog and class on the run's first rule, and closes the panel. */
function CatalogLink({ w, onClose }: { w: QueueRun; onClose: () => void }) {
  return <a className="q-cat" href={catalogHref(w)} title={`Open ${whereOf(w)} on ${ruleWords(w)}`}
    onClick={(e) => { e.stopPropagation(); onClose(); }}>{whereOf(w)}</a>;
}

function QueueRowActs({ w, me, watch, onOpen, onChanged }: QueueActs & { w: QueueRun; watch: boolean }) {
  const cancel = async () => { if (await cancelAnyRun(w, me, `${whereOf(w)}: ${ruleWords(w)}`)) onChanged(); };
  return (
    <span className="q-acts" onClick={(e) => e.stopPropagation()}>
      {watch && <button className="btn q-watch" title="Claude's progress notes, the run's facts and the prompt"
        onClick={() => onOpen(w)}><Ico name="eye" />Watch</button>}
      <button className="btn q-cancel" title={`Cancel ${w.started_by === me ? "your" : `${w.started_by}'s`} run: Claude is stopped and its place goes to the next run`}
        onClick={cancel}><Ico name="stop" />Cancel</button>
    </span>
  );
}

/** "AVC LearningProgram", "WVU Course": the catalog and class a queued run works on. */
const whereOf = (w: QueueRun) => `${w.catalog_name ?? w.catalog} ${CLASS_NAME[w.class ?? "course"]}`;
const ruleWords = (w: QueueRun) => (w.rule_names?.length ? w.rule_names : w.rules).join(", ");
/** The run's catalog and class on the Rules tab, at its first rule. */
const catalogHref = (w: QueueRun) => href(w.catalog, "rules", w.rules[0] ?? null, undefined, w.class ?? "course");

function RunDetailView({ open, onEnded, onClose }: { open: Opened; onEnded: () => void; onClose: () => void }) {
  const { catalog, id } = open;
  const { d, error } = useRunDetail(catalog, id, open.cls);
  if (error) return <p className="prompt-error runs-pad">{error}</p>;
  if (!d) return <p className="faint runs-pad">Loading…</p>;
  if (d.report) return <Report catalog={catalog} run={d.run} report={d.report} notes={d.notes} />;
  if (LIVE.includes(d.run.state)) return <LiveDetail open={open} d={d} onEnded={onEnded} onClose={onClose} />;
  return <EndedDetail catalog={catalog} runId={id} d={d} />;
}

function EndedDetail({ catalog, runId, d }: { catalog: string; runId: string; d: RunDetail }) {
  return (
    <div className="runs-detail" data-testid="run-detail">
      <DetailFacts catalog={catalog} run={d.run} />
      <DetailSummary run={d.run} summary={d.summary} />
      <DetailNotes notes={d.notes} />
      <PromptToggle catalog={catalog} runId={runId} />
    </div>
  );
}

type Detail = RunDetail;
interface LiveProps { open: Opened; d: Detail; onEnded: () => void; onClose: () => void }

/** A live run opened from the queue, on any catalog: the run bar's Watch view, with its catalog and Cancel run. */
function LiveDetail(p: LiveProps) {
  const me = useReviewer();
  const { d: { run }, open: { catalog } } = p;
  const at = liveFacts(p);
  const cancel = () => cancelLive(p, at, me);
  return <>
    <div className="runs-detail" data-testid="run-live">
      {at.quiet != null && <QuietLead minutes={at.quiet} />}
      <LiveFacts {...p} at={at} />
      <DetailNotes notes={p.d.notes} live />
      <PromptToggle catalog={catalog} runId={run.run_id} />
    </div>
    <LiveFoot onCancel={cancel} onEnd={async () => { if (await markAnyEnded({ run: run.run_id, catalog, class: at.cls }, me)) p.onEnded(); }} />
  </>;
}

/** Cancel run stops Claude (danger red); Mark as ended is for a run whose Claude already stopped by itself. */
function LiveFoot({ onCancel, onEnd }: { onCancel: () => void; onEnd: () => void }) {
  return <div className="ac-foot"><button className="btn q-cancel" onClick={onCancel}><Ico name="stop" />Cancel run</button>
    <button className="btn" onClick={onEnd} title="For a run whose Claude already stopped by itself: ends it here, with a note">Mark as ended</button></div>;
}

async function cancelLive({ d: { run }, open: { catalog }, onEnded }: LiveProps, at: ReturnType<typeof liveFacts>, me: string) {
  if (await cancelAnyRun({ run: run.run_id, catalog, class: at.cls, started_by: run.started_by }, me, `${at.where}: ${at.names.join(", ")}`)) onEnded();
}

/** What the live view says about the run: its class and catalog, its rules, and how long Claude has been quiet. */
function liveFacts({ open, d }: LiveProps) {
  const run = d.run as AgentRun & { class?: ClassSlug; sending_at?: string | null };
  const cls = open.cls ?? run.class ?? apiClass();
  const now = d.now ?? new Date().toISOString();
  const firstNote = d.notes.find((n) => n.kind !== "studio")?.at;
  const quiet = run.state === "running" ? quietMinutes(run.sent_at ?? run.sending_at, firstNote, now) : null;
  const rules = run.scope.rules ?? [];
  return { cls, now, quiet, rules, names: rules.map((id) => run.rule_names?.[id] ?? id),
           where: `${open.name ?? open.catalog.toUpperCase()} ${CLASS_NAME[cls]}` };
}

function QuietLead({ minutes }: { minutes: number }) {
  return <div className="q-lead" role="alert"><Ico name="signal" />
    <span>No word from Claude since it started {minutes} min ago. It may have stopped. Cancel it, then start it again.</span></div>;
}

function LiveFacts({ open, d: { run }, onClose, at }: LiveProps & { at: ReturnType<typeof liveFacts> }) {
  return (
    <dl className="run-facts">
      <dt>State</dt>{at.quiet != null ? <dd className="q-warn s-quiet-fact">No word</dd> : <dd>{STATE[run.state] ?? run.state}</dd>}
      <dt>Catalog</dt><dd><a className="q-cat" href={href(open.catalog, "rules", at.rules[0] ?? null, undefined, at.cls)} onClick={onClose}>{at.where}</a></dd>
      {at.names.length > 0 && <><dt>Rules to improve</dt><dd>{at.names.join(", ")}</dd></>}
      <dt>Started</dt><dd>by {run.started_by}, {elapsed(run.created_at, at.now)} ago ({when(run.created_at)})</dd>
      <dt>Run id</dt><dd className="mono faint">{run.run_id}</dd>
    </dl>
  );
}

/** The run's detail; a live run's again every few seconds (its notes arrive as Claude works). `cls`: a run from the
 * queue, maybe of another class than the page's. */
function useRunDetail(catalog: string, runId: string, cls?: ClassSlug): { d: Detail | null; error: string | null } {
  const [d, setD] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (cls) noteRunClass(runId, cls);
    return pollDetail(catalog, runId, setD, setError);
  }, [catalog, runId, cls]);
  return { d, error };
}

/** Fetch the run now, and again every few seconds while it is live; returns the stop. */
function pollDetail(catalog: string, runId: string, setD: (d: Detail) => void, setError: (e: string) => void): () => void {
  let live = true;
  let timer = 0;
  const load = () => agentApi2.detail(catalog, runId).then((x) => {
    if (!live) return;
    setD({ ...x, now: x.now ?? new Date().toISOString() });
    if (LIVE.includes(x.run.state)) timer = window.setTimeout(load, DETAIL_POLL_MS);
  }, (e) => { if (live) setError(String(e.message ?? e)); });
  load();
  return () => { live = false; window.clearTimeout(timer); };
}
const DETAIL_POLL_MS = 3000;

function DetailFacts({ catalog, run }: { catalog: string; run: AgentRun }) {
  const grew = compareOf(run);
  return (
    <dl className="run-facts">
      <dt>Outcome</dt><dd><b>{STATE[run.state] ?? run.state}</b>{run.outcome ? `: ${run.outcome}` : ""}</dd>
      <dt>Asked to</dt><dd>{scopeWords(run.scope)}{run.scope.rules?.length ? <span className="mono faint"> ({run.scope.rules.join(", ")})</span> : null}</dd>
      <dt>Started</dt><dd>{runMeta(run)}</dd>
      {grew && <><dt>Published</dt><dd>ruleset v{run.ruleset_after}.{" "}
        <a href={href(catalog, "compare", null, grew)}>Compare v{grew.a} → v{grew.b}</a></dd></>}
      <dt>Run id</dt><dd className="mono faint">{run.run_id}</dd>
    </dl>
  );
}

function DetailSummary({ run, summary }: { run: AgentRun; summary: string | null }) {
  return (
    <section className="runs-sec">
      <h3>Claude's report</h3>
      {summary ? <div className="prompt-md runs-report"><Markdown text={summary} /></div>
        : <p className="faint">No report was saved with this run{LIVE.includes(run.state) ? " yet" : ""}. Runs started before
          reports were kept have theirs only in the golden-rules chat on the Remote AI rule generator.</p>}
    </section>
  );
}

function DetailNotes({ notes, live = false }: { notes: RunDetail["notes"]; live?: boolean }) {
  return (
    <section className="runs-sec">
      <h3>Progress notes</h3>
      <ol className="run-notes">
        {notes.length === 0 && <li className="faint">No notes.</li>}
        {notes.map((n, i) => <li key={i} className={`rn-${n.kind}`}><time dateTime={n.at}>{clock(n.at)}</time><span>{n.text}</span></li>)}
        {live && <li className="faint rn-wait">Claude reports as it goes; this updates every few seconds.</li>}
      </ol>
    </section>
  );
}

function PromptToggle({ catalog, runId }: { catalog: string; runId: string }) {
  const [prompt, setPrompt] = useState<string | null>(null);
  const [showPrompt, setShowPrompt] = useState(false);
  useEffect(() => {
    if (!showPrompt || prompt !== null) return;
    agentApi.prompt(catalog, runId).then((p) => setPrompt(p.text), () => setPrompt("(the prompt wasn't kept)"));
  }, [catalog, runId, showPrompt, prompt]);
  return (
    <section className="runs-sec">
      <button className="linkish" onClick={() => setShowPrompt((v) => !v)}>{showPrompt ? "Hide" : "Show"} the prompt Claude was given</button>
      {showPrompt && <pre className="prompt-pre runs-prompt">{prompt ?? "Loading…"}</pre>}
    </section>
  );
}

/** "Nov 5, 2:35 PM by Jared Diener, ran 4 min" (no " · ", one-rule-runs §1.5). */
export function runMeta(r: AgentRun): string {
  return `${when(r.created_at)} by ${r.started_by}${r.ended_at ? `, ran ${elapsed(r.created_at, r.ended_at)}` : LIVE.includes(r.state) ? ", still going" : ""}`;
}

const STATE: Record<string, string> = {
  sending: "Starting", waiting: "In line", running: "Working", finished: "Finished", needs_you: "Things to fix", failed: "Didn't finish",
  cancelled: "Cancelled", timed_out: "Timed out", ended: "Marked as ended",
};
const when = (iso: string) => new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const clock = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
