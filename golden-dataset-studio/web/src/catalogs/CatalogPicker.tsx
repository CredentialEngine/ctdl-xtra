// Home: the catalogs table (Evals spec §6.1, §6.2; property-rules spec §4.9, m5; LearningProgram spec, item 12). One
// compact row per catalog: Open → (or ✦ Generate rules for a catalog without rules) in its own first column, its logo,
// its name, then one cell per property under angled headers, and Coverage. Two views, switched next to the heading:
// - Golden dataset: the date of its pages and, per property, a small fraction (KaTeX): the values an expert reviewed
//   over the values the property's rule found; "—" with no rule yet. A Classes menu ticks the classes whose columns
//   show, side by side under a heading per class, in the three tiers (Required in bold, Phase 1, Phase 2 folded into
//   one column until clicked). A catalog without a class's rules says so across that class's columns.
// - xtra score: ScoreViews (the four scopes of the score history).
// + Add a catalog (a crawl xtra-cli has already made) adds a row that shows its progress until it's ready.
// Loading (home-lazy-load): the rows come at once from /api/catalogs, each ticked class's columns from a small head
// request, and the stats a few rows at a time as they scroll into view (homeStats.ts); only the rows on screen and
// near it are in the page (a virtual list), and a page of stats that fails says so on its rows, with a retry.
//
// URL: #/?v=score&cls=course&c=wvu&p=course:name&rows=props&n=1 (homeState.ts)
import katex from "katex";
import "katex/dist/katex.min.css";
import { useVirtualizer } from "@tanstack/react-virtual";
import { createContext, Fragment, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { CatalogCard, CatalogSummary, CatalogsSummaryHead } from "../api/types";
import { Tip } from "../evals/EvalsTab";
import { rememberCards } from "../shell/Opening";
import { CLASS_NAME, CLASS_SLUGS, href, useRoute, type ClassSlug } from "../shell/router";
import { setResearch, useResearch } from "../shell/research";
import { useRole } from "../shell/reviewer";
import { fmt, fmtDate, Ico } from "../shell/ui";
import { AddCatalogModal } from "./AddCatalogModal";
import { GenerateRulesModal } from "./GenerateRulesModal";
import { goHome, readHome, type HomeState, type LabelledBy } from "./homeState";
import { isFailed, statsKey, StatsQueue, type RowStats } from "./homeStats";
import { LoopModal, shouldShowLoop } from "./LoopModal";
import { ClassesMenu, type ClassInfo } from "./menus";
import { ScoreViews } from "./ScoreViews";
import "../evals/evals.css";
import "./ctab.css";
import "./scores.css";

type Heads = Partial<Record<ClassSlug, CatalogsSummaryHead>>;
type Stats = Map<string, RowStats>;
type Catalogs = ReturnType<typeof useCatalogs>;
type Modals = ReturnType<typeof useHomeModals>;
interface ColumnGroup { cls: ClassSlug; s: CatalogsSummaryHead; names: Set<string>; req: string[]; ph1: string[]; ph2: string[]; open: boolean }
interface ContentProps {
  state: HomeState; home: Catalogs; modals: Modals; p2: Set<ClassSlug>; showP2: (cls: ClassSlug) => void; head: ReactNode;
}
interface TableProps {
  cats: CatalogCard[]; groups: ColumnGroup[]; modals: Modals; load: () => void; showP2: (cls: ClassSlug) => void;
  stats: Stats; queue: StatsQueue | null; by: LabelledBy;
}
interface RowProps extends TableProps { card: CatalogCard; index: number; measure: (el: HTMLTableRowElement | null) => void }

/** rows kept in the page beyond the screen, above and below; their stats are asked for with the ones in view */
const OVERSCAN = 8;
/** a row's height before it is measured (one line of name, the logo) */
const ROW_GUESS = 45;

const STEP: Record<string, string> = {
  starting: "Starting…", copying: "Copying pages…", indexing: "Indexing pages…", assets: "Saving page styles…",
  done: "Finishing…",
};

export default function CatalogPicker() {
  const state = readHome(useRoute().params);
  const home = useCatalogs(state.classes);
  const modals = useHomeModals(home.load);
  const [p2, setP2] = useState<Set<ClassSlug>>(new Set());  // the classes whose Phase 2 columns are shown
  const showP2 = (cls: ClassSlug) => setP2((x) => new Set([...x, cls]));
  return (
    <div className="picker">
      <PickerContent state={state} home={home} modals={modals} p2={p2} showP2={showP2}
        head={<PickerHead state={state} heads={home.heads} onAdd={modals.showAdd} />} />
      {modals.modal}
    </div>
  );
}

function PickerContent({ state, home, modals, p2, showP2, head }: ContentProps) {
  const { cats, heads, error } = home;
  if (error) return <div className="picker-in ctab-page">{head}<p className="muted">{error}</p></div>;
  if (!cats) return <div className="picker-in ctab-page">{head}</div>;
  if (state.view === "score") {
    return (
      <div className="picker-in ctab-page sv-page">{head}<ScoreViews key={String(home.research)} cats={cats} state={state} />
        <button className="loop-again" onClick={modals.showLoop}>How the Studio works</button></div>
    );
  }
  // the golden view: each ticked class's columns, side by side under its heading, in the three tiers (once every
  // ticked class's head is here, so columns don't move; until then the rows show without them)
  const groups = state.classes.some((c) => !heads[c]) ? [] : columnGroups(state.classes, heads, p2);
  return <div className="picker-in ctab-page">{head}<GoldenView cats={cats} groups={groups} modals={modals} load={home.load}
    showP2={showP2} stats={home.stats} queue={home.queue} by={state.by} /></div>;
}

function PickerHead({ state, heads, onAdd }: { state: HomeState; heads: Heads; onAdd: () => void }) {
  return (
    <div className="picker-head">
      <h1>Catalogs</h1>
      <ViewSwitch state={state} />
      {state.view === "golden" && <BySwitch state={state} />}
      {state.view === "golden" && <ClassesMenu picked={state.classes} info={classInfo(heads)} onChange={(c) => goHome({ ...state, classes: c })}
        note="Columns for each ticked class, side by side" />}
      <span className="grow" />
      <ResearchToggle />
      <button className="btn" onClick={onAdd}>+ Add a catalog</button>
    </div>
  );
}

/** Engineers only: include the research catalogs (the server doesn't read them for anyone who hasn't asked). */
function ResearchToggle() {
  const on = useResearch();
  if (useRole() !== "engineer") return null;
  return (
    <Tip width={300} tip="Show the research catalogs: AI-drafted rules, no human review. Slower, because the page reads each one.">
      <label className="rs-toggle">
        <input type="checkbox" checked={on} onChange={(e) => setResearch(e.target.checked)} />Research catalogs
      </label>
    </Tip>
  );
}

function ViewSwitch({ state }: { state: HomeState }) {
  const view = state.view;
  return (
    <span className="seg" role="group" aria-label="View">
      <button className={view === "golden" ? "on" : ""} onClick={() => goHome({ ...state, view: "golden" })}>Golden dataset</button>
      <button className={view === "score" ? "on" : ""} onClick={() => goHome({ ...state, view: "score" })}>xtra score</button>
    </span>
  );
}

/** The golden view's sub-tab, for the cells (deep in the virtual table) without passing it through every row. */
const ByContext = createContext<LabelledBy>("expert");

const BY_LABEL: Record<LabelledBy, string> = { expert: "Expert", engineer: "Engineer", ai: "AI" };
const BY_TIP: Record<LabelledBy, string> = {
  expert: "Values an expert reviewed: the golden dataset.",
  engineer: "Values an engineer judged (correct or wrong). They wait for an expert.",
  ai: "Values the AI judged (correct or wrong). They never count as reviewed.",
};

/** The golden view's sub-tab: whose labels the cells count. */
function BySwitch({ state }: { state: HomeState }) {
  return (
    <span className="seg seg-sub" role="group" aria-label="Labelled by">
      {(Object.keys(BY_LABEL) as LabelledBy[]).map((b) => (
        <button key={b} className={state.by === b ? "on" : ""} title={BY_TIP[b]}
          onClick={() => goHome({ ...state, by: b })}>{BY_LABEL[b]}</button>
      ))}
    </span>
  );
}

function GoldenView(table: TableProps) {
  return (
    <>
      <div className="ctab-wrap"><ByContext.Provider value={table.by}><GoldenTable {...table} /></ByContext.Provider></div>
      <div className="ctab-key"><span><b>Bold</b>required</span><span>Regular: the rest of Phase 1</span>
        <span>+ Phase 2: click to show its columns</span></div>
      <button className="loop-again" onClick={table.modals.showLoop}>How the Studio works</button>
    </>
  );
}

function GoldenTable(table: TableProps) {
  return (
    <table className="ctab">
      <thead>
        <ClassHeadRow groups={table.groups} />
        <ColumnHeadRow groups={table.groups} showP2={table.showP2} />
      </thead>
      <VirtualBody {...table} />
    </table>
  );
}

/** The rows on screen and OVERSCAN either side, between two spacer rows the height of the rest; tells the queue which
 * rows those are, so their stats go next. */
function VirtualBody(table: TableProps) {
  const body = useRef<HTMLTableSectionElement>(null);
  const { scroller, top } = useScroller(body, table.groups.length);
  const v = useVirtualizer({ count: table.cats.length, getScrollElement: () => scroller, estimateSize: () => ROW_GUESS, overscan: OVERSCAN, scrollMargin: top });
  const items = v.getVirtualItems();
  useFocus(table.queue, [items[0]?.index ?? -1, items[items.length - 1]?.index ?? -1], [v.range?.startIndex ?? -1, v.range?.endIndex ?? -1]);
  const width = 5 + table.groups.reduce((n, g) => n + groupWidth(g), 0);
  return (
    <tbody ref={body}>
      <Spacer height={(items[0]?.start ?? top) - top} width={width} />
      {items.map((it) => <CatalogRow key={table.cats[it.index].catalog} card={table.cats[it.index]} index={it.index} measure={v.measureElement} {...table} />)}
      <Spacer height={v.getTotalSize() - ((items[items.length - 1]?.end ?? top) - top)} width={width} />
    </tbody>
  );
}

/** Tell the queue which rows are in the page and which on screen, so their stats go next. */
function useFocus(queue: StatsQueue | null, [first, last]: number[], [shownFirst, shownLast]: number[]) {
  useEffect(() => { queue?.focus(first, last, shownFirst, shownLast); }, [queue, first, last, shownFirst, shownLast]);
}

/** The element the home page scrolls in (`.picker`, not the window) and the table body's distance from the top of
 * its content, read again when the window resizes or `again` changes. */
function useScroller(el: React.RefObject<HTMLElement>, again: unknown): { scroller: HTMLElement | null; top: number } {
  const [at, setAt] = useState<{ scroller: HTMLElement | null; top: number }>({ scroller: null, top: 0 });
  useLayoutEffect(() => {
    const read = () => {
      const s = el.current?.closest<HTMLElement>(".picker") ?? null;
      if (s && el.current) setAt({ scroller: s, top: el.current.getBoundingClientRect().top - s.getBoundingClientRect().top + s.scrollTop });
    };
    read();
    window.addEventListener("resize", read);
    return () => window.removeEventListener("resize", read);
  }, [el, again]);
  return at;
}

function Spacer({ height, width }: { height: number; width: number }) {
  return height > 0 ? <tr className="spacer" aria-hidden><td colSpan={width} style={{ height }} /></tr> : null;
}

function ClassHeadRow({ groups }: { groups: ColumnGroup[] }) {
  return (
    <tr className="cls-row"><th colSpan={3} className="fixed" /><th className="gap" />
      {groups.map((g) => (
        <th key={g.cls} colSpan={groupWidth(g)} data-class={g.cls}><span className="in"><b>{CLASS_NAME[g.cls]}</b>
          {g.req.length} required, {g.ph1.length} more in Phase 1, {g.ph2.length} in Phase 2</span></th>))}
      <th className="fixed right" /></tr>
  );
}

function ColumnHeadRow({ groups, showP2 }: { groups: ColumnGroup[]; showP2: (cls: ClassSlug) => void }) {
  return (
    <tr>
      <th className="act" /><th className="logo" /><th className="name plain">Catalog</th><th className="date plain">Pages from</th>
      {groups.map((g) => <Fragment key={g.cls}>
        {g.req.map((k, i) => <PropertyHead key={`${g.cls}:${k}`} group={g} column={k} start={i === 0} />)}
        {g.ph1.map((k, i) => <PropertyHead key={`${g.cls}:${k}`} group={g} column={k} start={i === 0} />)}
        {g.open ? g.ph2.map((k, i) => <PropertyHead key={`${g.cls}:${k}`} group={g} column={k} start={i === 0} />)
          : g.ph2.length > 0 && <th className="rot p2 tier-start" title="Show the Phase 2 columns"
            onClick={() => showP2(g.cls)}><span>+ {g.ph2.length} Phase 2</span></th>}
      </Fragment>)}
      <th className="cov plain" title="The numbers in this table are counted in the background and can be a few minutes old">Coverage</th>
    </tr>
  );
}

function PropertyHead({ group: g, column: k, start }: { group: ColumnGroup; column: string; start: boolean }) {
  return <th className={`rot${g.req.includes(k) ? " req" : ""}${start ? " tier-start" : ""}`}><span>{g.s.labels[k] ?? k}</span></th>;
}

function CatalogRow({ card: c, index, measure, groups, modals, load, stats, queue }: RowProps) {
  const retry = (cls: ClassSlug) => queue?.retry(cls, c.catalog);
  return (
    <tr className={rowClass(c)} data-index={index} ref={measure}>
      <td className="act"><RowAction card={c} load={load} onGenerate={modals.setGenerate} /></td>
      <td className="logo">{c.logo && <img src={c.logo} alt={`${c.name} logo`} />}</td>
      <td className="name"><span className="nm">{c.institution}{c.engineer_only && <ResearchTag />}</span></td>
      <td className="date" title={c.pages != null ? `${fmt(c.pages)} pages in this crawl` : undefined}>{c.crawl ? fmtDate(c.crawl) : "—"}</td>
      {c.status !== "ready"
        ? <td colSpan={groups.reduce((n, g) => n + groupWidth(g), 0)} className="c faint why" title={c.adding?.error ?? undefined}>{whyNotReady(c)}</td>
        : groups.map((g) => <ClassCells key={g.cls} card={c} group={g} st={stats.get(statsKey(g.cls, c.catalog))} retry={retry} />)}
      <RowCoverage card={c} groups={groups} stats={stats} />
    </tr>
  );
}

function RowCoverage({ card: c, groups, stats }: { card: CatalogCard; groups: ColumnGroup[]; stats: Stats }) {
  if (c.status !== "ready") return <td className="cov"><span className="faint">—</span></td>;
  return <td className="cov">{groups.map((g) => <ClassCoverage key={g.cls} group={g} card={c} st={stats.get(statsKey(g.cls, c.catalog))} />)}</td>;
}

function ResearchTag() {
  return <span className="rs-tag" title="A research catalog: AI-drafted rules, no human review">research</span>;
}

function RowAction({ card: c, load, onGenerate }: { card: CatalogCard; load: () => void; onGenerate: (c: CatalogCard) => void }) {
  if (c.status === "ready") return <a className="btn sm" href={href(c.short, "rules")}>Open →</a>;
  if (c.status === "failed") return <button className="btn sm" onClick={() => api.dismissAdd(c.catalog).then(load)}>Dismiss</button>;
  if (c.status === "not imported" && c.pages) {
    return <button className="btn sm" onClick={() => onGenerate(c)}><Ico name="spark" />Generate rules</button>;
  }
  return null;
}

interface CellsProps { card: CatalogCard; group: ColumnGroup; st: RowStats | undefined; retry: (cls: ClassSlug) => void }

function ClassCells({ card: c, group: g, st, retry }: CellsProps) {
  if (!g.names.has(c.catalog) || st === null) return <NoRulesCells card={c} group={g} />;
  if (st === undefined) return <PendingCells group={g} />;
  if (isFailed(st)) return <FailedCells group={g} error={st.failed} retry={retry} />;
  const s = st;
  return <>
    <GoldenCells s={s} cols={g.req} start />
    <GoldenCells s={s} cols={g.ph1} start />
    {g.open ? <GoldenCells s={s} cols={g.ph2} start />
      : g.ph2.length > 0 && <td className="p2c tier-start" title="Phase 2 properties with a rule here">
        {g.ph2.filter((k) => s.columns[k] && !s.columns[k].no_rule).length} of {g.ph2.length}</td>}
  </>;
}

function NoRulesCells({ card: c, group: g }: { card: CatalogCard; group: ColumnGroup }) {
  return <td colSpan={groupWidth(g)} className="nosrc tier-start">
    {(c.not_sources ?? []).includes(g.cls) ? `Not a ${CLASS_NAME[g.cls]} source` : `No ${CLASS_NAME[g.cls]} rules yet`}</td>;
}

/** A row's cells for a class whose page of stats failed: says so across them, with a retry. */
function FailedCells({ group: g, error, retry }: { group: ColumnGroup; error: string; retry: (cls: ClassSlug) => void }) {
  return <td colSpan={groupWidth(g)} className="nosrc tier-start st-err" title={error}>
    Couldn't load these stats <button className="st-retry" onClick={() => retry(g.cls)}>Retry</button></td>;
}

/** A row's cells while its stats are on the way: one faint mark per column. */
function PendingCells({ group: g }: { group: ColumnGroup }) {
  return <>{Array.from({ length: groupWidth(g) }, (_, i) => <td key={i} className={`c ld${i === 0 ? " tier-start" : ""}`}
    aria-label="Loading"><i /></td>)}</>;
}

function ClassCoverage({ group: g, card: c, st }: { group: ColumnGroup; card: CatalogCard; st: RowStats | undefined }) {
  if (!g.names.has(c.catalog) || st === null || isFailed(st)) return null;
  if (st === undefined) return <span className="cl ld"><i /></span>;
  return <span className="cl"><b>{st.coverage}</b> <span className="faint">of {g.s.properties} {CLASS_NAME[g.cls]}</span></span>;
}

/** Golden dataset: per property, its values in the golden dataset as a fraction ("—" with no rule in this catalog).
 * `start`: the first column of a tier, set apart by a rule. */
function GoldenCells({ s, cols, start }: { s: CatalogSummary; cols: string[]; start?: boolean }) {
  return (
    <>
      {cols.map((k, i) => <GoldenCell key={k} column={k} st={s.columns[k]} edge={start && i === 0 ? " tier-start" : ""} />)}
    </>
  );
}

function GoldenCell({ column: k, st, edge }: { column: string; st: CatalogSummary["columns"][string] | undefined; edge: string }) {
  const by = useContext(ByContext);
  if (!st || st.no_rule) return <td className={`c faint${edge}`}>—</td>;
  const n = by === "expert" ? st.human : st[by] ?? 0;
  const of = by === "expert" ? st.found : st.records ?? st.found;
  return (
    <td className={"c frac " + st.status.replace(" ", "-") + edge} aria-label={`${k}: ${st.status}`}>
      <Tip tip={fractionTip(n, of, st.status, by)} width={300} delay={1000}>
        <span tabIndex={0} className="fr" dangerouslySetInnerHTML={katexHtml(fractionTex(n, of))} />
      </Tip>
    </td>
  );
}

function useCatalogs(ticked: ClassSlug[]) {
  const [cats, setCats] = useState<CatalogCard[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const research = useResearch();  // the server's answers differ with it: ask again when it changes
  const load = useCallback(() => api.catalogs().then((c) => { rememberCards(c); setCats(c); }, (e) => setError(String(e))), []);
  useEffect(() => { setCats(null); load(); }, [load, research]);
  const added = useFollowAdding(cats, load);
  const heads = useClassHeads(added, research, setError);
  const { stats, queue } = useHomeStats(cats, heads, ticked, `${added}:${research}`);
  return { cats, heads, stats, queue, error, load, research };
}

// while a catalog is being added, follow its progress; once it's added, its row's summary
function useFollowAdding(cats: CatalogCard[] | null, load: () => void): number {
  const busy = !!cats?.some((c) => c.status === "adding");
  const [added, setAdded] = useState(0);
  useEffect(() => {
    if (!busy) return;
    const t = window.setInterval(load, 2000);
    return () => { window.clearInterval(t); setAdded((n) => n + 1); };
  }, [busy, load]);
  return added;
}

// every class's head (columns, the catalogs with stats; no stats): the Classes menu says what each has, the table
// shows the ticked ones
function useClassHeads(added: number, research: boolean, setError: (e: string) => void): Heads {
  const [heads, setHeads] = useState<Heads>({});
  useEffect(() => {
    let live = true;
    setHeads({});
    for (const cls of CLASS_SLUGS) {
      api.catalogsSummaryHead("human", cls).then((s) => live && setHeads((x) => ({ ...x, [cls]: s })), (e) => live && setError(String(e)));
    }
    return () => { live = false; };
  }, [added, research, setError]);
  return heads;
}

// the ticked classes' stats, a page of rows at a time (homeStats.ts): one queue per `epoch` (the view: research on or
// off, a catalog added), each ticked class put in line once its head is here, an unticked one taken out
function useHomeStats(cats: CatalogCard[] | null, heads: Heads, ticked: ClassSlug[], epoch: string) {
  const { stats, queue } = useStatsQueue(epoch);
  const tickedKey = ticked.join(",");
  useEffect(() => {
    if (!queue || !cats) return;
    const row = new Map(cats.map((c, i) => [c.catalog, i]));
    for (const cls of CLASS_SLUGS) {
      const h = heads[cls], on = tickedKey.split(",").includes(cls);
      if (on && h && !queue.has(cls)) queue.add(cls, h.names.filter((n) => !stats.has(statsKey(cls, n))), (n) => row.get(n) ?? -1);
      if (!on && queue.has(cls)) queue.drop(cls);
    }
  }, [queue, cats, heads, tickedKey]);  // eslint-disable-line react-hooks/exhaustive-deps -- `stats`: only the ones in at the time
  return { stats, queue };
}

function useStatsQueue(epoch: string) {
  const [stats, setStats] = useState<Stats>(new Map());
  const [queue, setQueue] = useState<StatsQueue | null>(null);
  useEffect(() => {
    setStats(new Map());
    const q = new StatsQueue((cls, names, signal) => api.catalogsSummaryPage("human", cls, names, signal).then((r) => r.catalogs),
      (cls, got) => setStats((m) => new Map([...m, ...Object.entries(got).map(([c, v]) => [statsKey(cls, c), v] as const)])));
    setQueue(q);
    return () => q.close();
  }, [epoch]);
  return { stats, queue };
}

function useHomeModals(load: () => void) {
  const [loop, setLoop] = useState(shouldShowLoop);
  const [adding, setAdding] = useState(false);
  const [generate, setGenerate] = useState<CatalogCard | null>(null);
  const modal = (loop && <LoopModal onClose={() => setLoop(false)} />)
    || (adding && <AddCatalogModal onClose={() => setAdding(false)} onAdded={load} />)
    || (generate && <GenerateRulesModal card={generate} onClose={() => { setGenerate(null); load(); }} />);
  return { modal, showLoop: () => setLoop(true), showAdd: () => setAdding(true), setGenerate };
}

function columnGroups(classes: ClassSlug[], heads: Heads, p2: Set<ClassSlug>): ColumnGroup[] {
  return classes.flatMap((cls) => {
    const s = heads[cls];
    if (!s) return [];
    const tier = (k: string) => s.tiers?.[k] ?? (s.required.includes(k) ? "required" : "phase1");
    const inTier = (t: string) => s.columns.filter((k) => tier(k) === t);
    return [{ cls, s, names: new Set(s.names), req: inTier("required"), ph1: inTier("phase1"), ph2: inTier("phase2"), open: p2.has(cls) }];
  });
}

function groupWidth(g: ColumnGroup): number {
  return g.req.length + g.ph1.length + (g.open ? g.ph2.length : g.ph2.length ? 1 : 0);
}

function classInfo(heads: Heads): Record<string, ClassInfo> {
  return Object.fromEntries(Object.entries(heads).map(([k, s]) =>
    [k, { slug: k, properties: s!.properties, catalogs: s!.names.length } as ClassInfo]));
}

function rowClass(c: CatalogCard): string {
  const inFlight = c.status === "adding" || c.status === "failed";
  return c.status === "ready" ? "" : `off ${inFlight ? c.status : ""}`;
}

function whyNotReady(c: CatalogCard): string {
  if (c.status === "adding" || c.status === "failed") return addingText(c);
  return c.status === "not imported" ? (c.pages ? "no rules yet" : "pages not indexed") : "";
}

function addingText(c: CatalogCard): string {
  const a = c.adding;
  if (!a) return "";
  if (c.status === "failed") return "Couldn't add it";
  return a.step === "copying" && a.total ? `Copying pages… ${Math.floor((100 * a.done) / a.total)}%` : STEP[a.step] ?? "Adding…";
}

/** A column's human-reviewed (or engineer- or AI-judged) values over the values its rule found: \frac{H}{N}. */
export function fractionTex(human: number, found: number): string {
  return `\\dfrac{${tex(human)}}{${tex(found)}}`;
}

/** The fraction in plain words (its delayed tooltip). */
export function fractionTip(human: number, found: number, status: string, by: LabelledBy = "expert"): string {
  const v = (n: number) => `${fmt(n)} value${n === 1 ? "" : "s"}`;
  const who = { expert: "an expert reviewed", engineer: "an engineer judged", ai: "the AI judged" }[by];
  const of = by === "expert" ? `${v(found)} the rule found` : `${fmt(found)} record${found === 1 ? "" : "s"} the rule ran on (found or empty)`;
  return `${v(human)} ${who}, of ${of}`
    + (status === "needs work" ? ". Some values are marked wrong." : "");
}

/** LaTeX for a count: thousands with a thin comma (1{,}048). */
const tex = (n: number) => fmt(n).replace(/,/g, "{,}");
const katexHtml = (src: string) => ({ __html: katex.renderToString(src, { throwOnError: false }) });
