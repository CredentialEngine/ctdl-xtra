// The home table's stats, a few catalogs at a time (home-lazy-load). The rows come from /api/catalogs at once; each
// ticked class's stats (column statuses, coverage, score) come from /api/catalogs-summary?catalogs=a,b in pages of
// PAGE_SIZE rows, at most MAX_IN_FLIGHT at once, for the rows in the page (on screen and the overscan), the ones on
// screen first. A page that scrolls away before it is asked for waits until it comes back; one already asked for is
// left to finish (the server works it out anyway, and keeps it). Rows far off screen are not asked for: filling the
// whole table behind the view kept the server busy for minutes and slowed every other request (FILL_BEHIND, measured
// in docs/qrspi/home-lazy-load/measurements.md). The table has no sort or filter on a stat; one added later turns
// FILL_BEHIND on and sorts or filters once every row's stats are in.
import type { CatalogSummary } from "../api/types";
import type { ClassSlug } from "../shell/router";

/** catalogs per request: small, so the first rows' stats come back while the slower catalogs are worked out */
export const PAGE_SIZE = 2;
/** requests at once: PAGE_SIZE × this = the server's slots for the home table (8), and the browser keeps connections
 * for the page's other requests */
export const MAX_IN_FLIGHT = 4;
/** a row the server hasn't counted yet (`pending`) is asked for again after this long */
export const ASK_AGAIN_MS = 3000;
/** also ask for the rows off screen, nearest first, once the ones in view are in */
export const FILL_BEHIND = false;

export type FetchPage = (cls: ClassSlug, names: string[], signal: AbortSignal) => Promise<Record<string, CatalogSummary>>;
/** a row's stats for a class: the stats (which may carry the server's `error` about that catalog, shown as before),
 * null (no stats: not in this view), or `failed`: the request for its page failed */
export type RowStats = CatalogSummary | null | { failed: string };
type Listener = (cls: ClassSlug, got: Record<string, RowStats>) => void;

interface Page { cls: ClassSlug; names: string[]; first: number; last: number; state: "waiting" | "asked" | "done" }

export const statsKey = (cls: ClassSlug, catalog: string) => `${cls}\t${catalog}`;
const isPending = (s: RowStats | undefined) => !!s && "pending" in s && !!s.pending;
export const isFailed = (s: RowStats | undefined): s is { failed: string } => !!s && "failed" in s;

export class StatsQueue {
  private pages: Page[] = [];
  private readonly classes = new Set<ClassSlug>();
  private view: [number, number] = [-1, -1];   // the rows in the page (none until `focus`)
  private shown: [number, number] = [-1, -1];  // the ones on screen
  private asked = 0;
  private readonly stop = new AbortController();

  constructor(private readonly fetchPage: FetchPage, private readonly onStats: Listener, private readonly fill = FILL_BEHIND) {}

  /** A class's rows with stats (`names`), paged in the table's order (`row`: a catalog's row index). */
  add(cls: ClassSlug, names: string[], row: (catalog: string) => number): void {
    this.classes.add(cls);
    const inOrder = names.filter((n) => row(n) >= 0).sort((a, b) => row(a) - row(b));
    for (let i = 0; i < inOrder.length; i += PAGE_SIZE) {
      const part = inOrder.slice(i, i + PAGE_SIZE);
      this.pages.push({ cls, names: part, first: row(part[0]), last: row(part[part.length - 1]), state: "waiting" });
    }
    this.pump();
  }

  /** Whether a class's rows are in line (`add`ed and not `drop`ped). */
  has(cls: ClassSlug): boolean { return this.classes.has(cls); }

  /** Stop asking for a class's stats (its columns are hidden); a page already asked for still reports. */
  drop(cls: ClassSlug): void {
    this.classes.delete(cls);
    this.pages = this.pages.filter((p) => p.cls !== cls || p.state === "asked");
  }

  /** The rows in the page (`first`..`last`, the overscan too) and the ones on screen: the pages on screen go next,
   * top row first (every ticked class's), then the overscan's. */
  focus(first: number, last: number, shownFirst = first, shownLast = last): void {
    this.view = [first, last];
    this.shown = [shownFirst, shownLast];
    this.pump();
  }

  /** Ask again for the page holding this catalog's stats for the class (after an error). */
  retry(cls: ClassSlug, catalog: string): void {
    const p = this.pages.find((x) => x.cls === cls && x.names.includes(catalog));
    if (p && p.state === "done") { p.state = "waiting"; this.pump(); }
  }

  /** Stop: requests in flight are aborted and nothing more is asked or reported. */
  close(): void { this.stop.abort(); }

  private pump(): void {
    while (this.asked < MAX_IN_FLIGHT && !this.stop.signal.aborted) {
      const next = this.nearest();
      if (!next) return;
      this.ask(next);
    }
  }

  private nearest(): Page | undefined {
    let best: Page | undefined, bestKey = [Infinity, Infinity];
    for (const p of this.pages) {  // ties in class order: the first ticked class's columns first
      if (p.state !== "waiting" || !(this.fill || distance(p, this.view) === 0)) continue;
      const key = [distance(p, this.shown), p.first];
      if (key[0] < bestKey[0] || (key[0] === bestKey[0] && key[1] < bestKey[1])) { best = p; bestKey = key; }
    }
    return best;
  }

  private ask(p: Page): void {
    p.state = "asked";
    this.asked += 1;
    this.fetchPage(p.cls, p.names, this.stop.signal).then(
      (got) => this.answer(p, Object.fromEntries(p.names.map((n) => [n, got[n] ?? null]))),
      (e) => this.answer(p, Object.fromEntries(p.names.map((n) => [n, { failed: String(e?.message ?? e) }]))),
    );
  }

  private answer(p: Page, got: Record<string, RowStats>): void {
    if (this.stop.signal.aborted) return;
    p.state = "done";
    this.asked -= 1;
    const pending = p.names.filter((n) => isPending(got[n]));
    this.onStats(p.cls, Object.fromEntries(Object.entries(got).filter(([, s]) => !isPending(s))));
    if (pending.length) this.askAgain(p, pending);
    this.pump();
  }

  /** The rows not counted yet stay as they are (loading) and go back in line in a while. */
  private askAgain(p: Page, names: string[]): void {
    setTimeout(() => {
      if (this.stop.signal.aborted || !this.classes.has(p.cls)) return;
      this.pages.push({ ...p, names, state: "waiting" });
      this.pump();
    }, ASK_AGAIN_MS);
  }
}

/** Rows between a page and a range of rows (0: they overlap). */
const distance = (p: Page, [first, last]: [number, number]) => Math.max(0, first - p.last, p.first - last);
