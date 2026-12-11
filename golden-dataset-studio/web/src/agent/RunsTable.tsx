// Past AI runs, every catalog's: a table you can narrow by catalog, property and person. A row per run, under a
// heading per day: how it ended, where, the properties it touched, who, when and for how long. The outcome
// sentence is the row's tooltip; the row opens the run.
import { useMemo } from "react";
import { CLASS_NAME, type ClassSlug } from "../shell/router";
import { elapsed, type AgentRun } from "./api";

/** A run in every catalog's history (`GET /api/agent-runs/history`). */
export type AnyRun = AgentRun & { class: ClassSlug; catalog_short: string; catalog_name: string };
export interface Filters { catalog: string; prop: string; who: string }
export const NO_FILTERS: Filters = { catalog: "", prop: "", who: "" };
const SHOWN_PROPS = 5;

/** "course|Description": the property filter's value (two classes can each have a Description). */
export const propKey = (cls: string, name: string) => `${cls}|${name}`;
const propsOf = (r: AnyRun) => Object.values(r.rule_names ?? {});

export function RunsTable({ runs, filters, setFilters, onOpen }: {
  runs: AnyRun[]; filters: Filters; setFilters: (f: Filters) => void; onOpen: (r: AnyRun) => void;
}) {
  const shown = useMemo(() => runs.filter((r) => matches(r, filters)), [runs, filters]);
  return <>
    <RunFilters runs={runs} shown={shown.length} filters={filters} setFilters={setFilters} />
    {shown.length === 0 ? <p className="faint rt-none">No AI run matches.</p>
      : <div className="rt" role="table" aria-label="Past AI runs"><RtHead />
        {byDay(shown).map(([day, rs]) => <DayGroup key={day} day={day} runs={rs} prop={filters.prop} onOpen={onOpen} />)}</div>}
  </>;
}

function matches(r: AnyRun, f: Filters): boolean {
  return (!f.catalog || r.catalog_short === f.catalog) && (!f.who || r.started_by === f.who)
    && (!f.prop || propsOf(r).some((n) => propKey(r.class, n) === f.prop));
}

// -- filters -------------------------------------------------------------------------------------------------
function RunFilters({ runs, shown, filters: f, setFilters }: {
  runs: AnyRun[]; shown: number; filters: Filters; setFilters: (f: Filters) => void;
}) {
  const o = useMemo(() => optionsOf(runs), [runs]);
  const on = f.catalog || f.prop || f.who;
  return <div className="rt-filters" role="search">
    <Pick label="Catalog" all="All catalogs" value={f.catalog} set={(catalog) => setFilters({ ...f, catalog })} groups={[["", o.catalogs]]} />
    <Pick label="Property" all="All properties" value={f.prop} set={(prop) => setFilters({ ...f, prop })} groups={o.props} />
    <Pick label="Started by" all="Anyone" value={f.who} set={(who) => setFilters({ ...f, who })} groups={[["", o.people]]} />
    <span className="rt-count faint">{on ? `${shown} of ${runs.length} runs` : `${runs.length} runs`}</span>
    {on && <button className="linkish rt-clear" onClick={() => setFilters(NO_FILTERS)}>Show every run</button>}
  </div>;
}

type Opt = [value: string, label: string];
function optionsOf(runs: AnyRun[]) {
  const cats = new Map(runs.map((r) => [r.catalog_short, r.catalog_name] as const));
  const byCls = new Map<ClassSlug, Set<string>>();
  runs.forEach((r) => propsOf(r).forEach((n) => (byCls.get(r.class) ?? byCls.set(r.class, new Set()).get(r.class)!).add(n)));
  const sorted = (xs: Opt[]) => xs.sort((a, b) => a[1].localeCompare(b[1]));
  return {
    catalogs: sorted([...cats].map(([k, v]) => [k, v])),
    people: sorted([...new Set(runs.map((r) => r.started_by))].map((p) => [p, p])),
    props: [...byCls].sort().map(([cls, ns]): [string, Opt[]] => [CLASS_NAME[cls], sorted([...ns].map((n) => [propKey(cls, n), n]))]),
  };
}

/** A labelled select; `groups` with a name become option groups (the properties, by class). */
function Pick({ label, all, value, set, groups }: { label: string; all: string; value: string; set: (v: string) => void; groups: [string, Opt[]][] }) {
  const opts = (xs: Opt[]) => xs.map(([v, l]) => <option key={v} value={v}>{l}</option>);
  return <label className={"rt-pick" + (value ? " is-on" : "")}>
    <span className="rt-pick-l">{label}</span>
    <select value={value} onChange={(e) => set(e.target.value)}>
      <option value="">{all}</option>
      {groups.map(([g, xs]) => (g ? <optgroup key={g} label={g}>{opts(xs)}</optgroup> : opts(xs)))}
    </select>
  </label>;
}

// -- the table -----------------------------------------------------------------------------------------------
function RtHead() {
  return <div className="rt-row rt-head" role="row">
    {["Result", "Catalog", "Properties", "Started by", "Started", "Ran"].map((h) => <span key={h} role="columnheader">{h}</span>)}
  </div>;
}

function DayGroup({ day, runs, prop, onOpen }: { day: string; runs: AnyRun[]; prop: string; onOpen: (r: AnyRun) => void }) {
  return <section className="rt-day" role="rowgroup" aria-label={day}>
    <h4>{day}</h4>
    {runs.map((r) => <RunRow key={`${r.catalog_short}/${r.run_id}`} r={r} prop={prop} onOpen={onOpen} />)}
  </section>;
}

function RunRow({ r, prop, onOpen }: { r: AnyRun; prop: string; onOpen: (r: AnyRun) => void }) {
  const [word, more] = resultOf(r);
  return <button className="rt-row" role="row" data-run={r.run_id} title={r.outcome ?? undefined} onClick={() => onOpen(r)}>
    <span className="rt-result" role="cell"><span className={`rt-dot s-${r.state}`} />{word}{more && <small>{more}</small>}</span>
    <span className="rt-cat" role="cell">{r.catalog_name}<small>{CLASS_NAME[r.class]}</small></span>
    <span role="cell"><Props r={r} prop={prop} /></span>
    <span className="rt-who" role="cell">{r.started_by}</span>
    <span className="rt-num" role="cell">{clock(r.created_at)}</span>
    <span className="rt-num faint" role="cell">{r.ended_at ? elapsed(r.created_at, r.ended_at) : ""}</span>
  </button>;
}

/** Up to 5 property chips, then "+3" (every one is in the tooltip). The one the table is narrowed to comes first and
 * stands out; a rule Claude also changed, beyond the ones it was asked to improve, has a dashed edge. */
function Props({ r, prop }: { r: AnyRun; prop: string }) {
  const also = new Set(r.also_changed ?? []);
  const all = Object.entries(r.rule_names ?? {}).sort(([, a], [, b]) => +(propKey(r.class, b) === prop) - +(propKey(r.class, a) === prop));
  const cut = all.length > SHOWN_PROPS ? SHOWN_PROPS - 1 : SHOWN_PROPS;
  return <span className="rt-props" title={all.map(([, n]) => n).join(", ")}>
    {all.slice(0, cut).map(([id, n]) => <span key={id} title={also.has(id) ? `Claude also changed ${n}` : undefined}
      className={"rt-prop" + (also.has(id) ? " is-also" : "") + (propKey(r.class, n) === prop ? " is-match" : "")}>{n}</span>)}
    {all.length > cut && <span className="rt-more">+{all.length - cut}</span>}
  </span>;
}

const RESULT: Record<string, string> = {
  finished: "Finished", needs_you: "Needs you", failed: "Didn't finish", cancelled: "Cancelled", timed_out: "Timed out",
  ended: "Marked as ended", running: "Working", waiting: "In line", sending: "Starting",
};

/** ["Published", "v32"], ["Needs you", "2 decisions"], ["Cancelled", "by Seth Alt"]. */
export function resultOf(r: AgentRun): [string, string | null] {
  const v = r.rulesets_published ?? [];
  if (r.state === "finished" && v.length) return ["Published", v.map((n) => `v${n}`).join(", ")];
  if (r.state === "needs_you" && r.to_do_count) return ["Needs you", `${r.to_do_count} decision${r.to_do_count === 1 ? "" : "s"}`];
  if ((r.state === "cancelled" || r.state === "ended") && r.ended_by && r.ended_by !== r.started_by) return [RESULT[r.state], `by ${r.ended_by}`];
  return [RESULT[r.state] ?? r.state, null];
}

/** [["Today", runs], ["Tue, Nov 25", runs], …] in the order given (newest first). */
export function byDay(runs: AnyRun[], now = new Date()): [string, AnyRun[]][] {
  const out = new Map<string, AnyRun[]>();
  runs.forEach((r) => { const d = dayWords(new Date(r.created_at), now); (out.get(d) ?? out.set(d, []).get(d)!).push(r); });
  return [...out];
}

function dayWords(d: Date, now: Date): string {
  const days = Math.round((startOf(now) - startOf(d)) / 86400000);
  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  return d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", ...(d.getFullYear() !== now.getFullYear() && { year: "numeric" }) });
}
const startOf = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
const clock = (iso: string) => new Date(iso).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
