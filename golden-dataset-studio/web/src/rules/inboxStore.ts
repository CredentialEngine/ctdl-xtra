// The review inbox's state (docs/qrspi/review-queue/03-spec.md): one store for the whole app, so the inbox stays open
// and keeps its place while the reader moves from catalog to catalog. Items are rows of the Rules tab sent to a role;
// the server says each one's state for the person asking (GET /api/inbox), and opening or marking read is a POST.
import { useSyncExternalStore } from "react";
import { href, go } from "../shell/router";
import type { ClassSel } from "../shell/router";

export type InboxRole = "sme" | "engineer";
export type FromRole = "ai" | "engineer" | "sme";
export type ItemState = "unread" | "open" | "read" | "answered" | "replied";

export interface InboxItem {
  id: string; catalog: string; short: string; catalog_name: string; class: string; rule_id: string; property: string | null;
  kind: string; row_key: string; record_id: string | null; page_stem: string | null; by: string; by_role: string | null;
  from: FromRole; to: InboxRole; at: string; note: string | null; state: ItemState;
  answer: { state: "answered" | "replied"; by: string; at: string; verdict: string | null } | null;
}
export interface InboxResponse { to: InboxRole; items: InboxItem[]; to_review: number; unread: number; from: Record<FromRole, number>;
  /** items there are besides these, the newest of each sender: the counts are of all */
  left_out?: number }

export type FromFilter = "all" | FromRole;
export type Seg = "review" | "all";

interface State {
  open: boolean; from: FromFilter; seg: Seg; current: string | null;
  data: InboxResponse | null; key: string | null;  // `to|person` the data is for
}

const KEY = "studio.inbox";
let state: State = { open: false, from: "all", seg: "review", current: null, data: null, key: null, ...saved() };
const listeners = new Set<() => void>();

function saved(): Partial<State> {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "{}");
    return { open: !!s.open, from: s.from ?? "all", seg: s.seg ?? "review", current: s.current ?? null };
  } catch { return {}; }
}

function set(patch: Partial<State>): void {
  state = { ...state, ...patch };
  try { sessionStorage.setItem(KEY, JSON.stringify({ open: state.open, from: state.from, seg: state.seg, current: state.current })); }
  catch { /* private window: the inbox just starts closed */ }
  listeners.forEach((f) => f());
}

export function useInbox(): State {
  return useSyncExternalStore((f) => { listeners.add(f); return () => listeners.delete(f); }, () => state);
}

export const openInbox = (open: boolean) => set({ open });
export const setFrom = (from: FromFilter) => set({ from });
export const setSeg = (seg: Seg) => set({ seg });

let inflight: Promise<void> | null = null;
let lastFor: { to: InboxRole; person: string } | null = null;

/** Fetch the inbox for this role and person (again). Safe to call often: one request at a time. */
export function loadInbox(to: InboxRole | null, person: string): Promise<void> {
  if (!to || !person) return Promise.resolve();
  lastFor = { to, person };
  if (inflight) return inflight;
  const key = `${to}|${person}`;
  inflight = fetch(`/api/inbox?to=${to}&person=${encodeURIComponent(person)}`)
    .then((r) => (r.ok ? r.json() : null))
    .then((d: InboxResponse | null) => { if (d) set({ data: d, key }); })
    .catch(() => { /* the inbox line just keeps its last count */ })
    .finally(() => { inflight = null; });
  return inflight;
}

/** After a save in the Rules tab: an answer or a reply may take an item out of To review. */
export function refreshInbox(): void {
  if (lastFor) void loadInbox(lastFor.to, lastFor.person);
}

/** The items the list shows: To review or All, from everyone or one sender role. */
export function shown(d: InboxResponse | null, from: FromFilter, seg: Seg): InboxItem[] {
  if (!d) return [];
  return d.items.filter((x) => (from === "all" || x.from === from) && (seg === "all" || toReview(x)));
}

export const toReview = (x: InboxItem) => x.state === "unread" || x.state === "open";

/** Open an item: its row in the Rules tab, marked opened for this person. */
export function openItem(x: InboxItem, person: string): void {
  const items = state.data?.items.map((i) => (i.id === x.id && i.state === "unread" ? { ...i, state: "open" as const } : i));
  set({ current: x.id, ...(state.data && items ? { data: { ...state.data, items, unread: items.filter((i) => i.state === "unread").length } } : {}) });
  go(href(x.short || x.catalog, "rules", x.rule_id, { row: x.record_id ?? x.row_key }, x.class as ClassSel));
  if (x.state === "unread") void postReads([x.id], "opened", person);
}

/** Move to the item before or after the open one in the list as shown (`[` and `]`). */
export function step(dir: 1 | -1, person: string): void {
  const list = shown(state.data, state.from, state.seg);
  if (!list.length) return;
  const i = list.findIndex((x) => x.id === state.current);
  const next = i < 0 ? list[dir > 0 ? 0 : list.length - 1] : list[i + dir];
  if (next) openItem(next, person);
}

/** "Mark all from AI as read": every item from that sender role still to review. */
export async function markAllRead(from: FromRole, person: string): Promise<number> {
  const d = state.data;
  const n = d?.from[from] ?? 0;
  if (!d || !n) return 0;
  const items = d.items.map((x) => (x.from === from && toReview(x) ? { ...x, state: "read" as const } : x));
  set({ data: { ...d, items, to_review: d.to_review - n, from: { ...d.from, [from]: 0 } } });
  await post({ from, to: d.to, kind: "read", person });  // the server marks them all, those not listed here too
  refreshInbox();
  return n;
}

const postReads = (items: string[], kind: "opened" | "read", person: string) => post({ items, kind, person });

async function post(body: Record<string, unknown>): Promise<void> {
  try {
    await fetch("/api/inbox/reads", { method: "POST", headers: { "Content-Type": "application/json" },
                                      body: JSON.stringify(body) });
  } catch { /* the next load shows it unread again */ }
}

/** The role a person's inbox is for, and the role their Send box sends to. */
export const otherRole = (r: InboxRole): InboxRole => (r === "sme" ? "engineer" : "sme");
export const ROLE_WORD: Record<InboxRole, string> = { sme: "SMEs", engineer: "engineers" };
export const FROM_WORD: Record<FromRole, string> = { ai: "AI", engineer: "engineers", sme: "SMEs" };

/** Test hook: start over. */
export function resetInbox(): void {
  state = { open: false, from: "all", seg: "review", current: null, data: null, key: null };
  lastFor = null;
  listeners.forEach((f) => f());
}
