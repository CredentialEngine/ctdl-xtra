// The review inbox in the Rules tab's left column (docs/qrspi/review-queue/03-spec.md, concept A). Closed: one line
// above RULESET with a soft red count of items still to review. Open: it takes the column, like a mail client's list:
// "‹ 2 of 40 ›" (plain chevrons), From (by role: Everyone, AI, Engineers, SMEs, and "Mark all from … as read"),
// To review or All, items grouped by catalog. `[` and `]` move between items only while it is open.
import { useCallback, useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { Ico } from "../shell/icons";
import { useReviewer, useRole } from "../shell/reviewer";
import { useWindowEvent } from "../shell/ui";
import { ago, isField } from "./logic";
import { FROM_WORD, loadInbox, markAllRead, openInbox, openItem, setFrom, setSeg, shown, step, toReview, useInbox,
  type FromRole, type InboxItem, type InboxRole, type Seg } from "./inboxStore";
import "./inbox.css";

export const INBOX_ICON = <svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M2 9.2 3.8 3.4a1 1 0 0 1 1-.7h6.4a1 1 0 0 1 1 .7L14 9.2v3.1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V9.2Z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round"/><path d="M2 9.2h3.4l.9 1.6h3.4l.9-1.6H14" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round"/></svg>;
const CHEV = (d: "l" | "r" | "d") => <svg viewBox="0 0 16 16" fill="none" className={"ri-chev " + d} aria-hidden="true"><path d="M10 3.5 5.5 8l4.5 4.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/></svg>;

/** The viewer's inbox role (their profile's role), and their name; null without a role. */
function useWho(): { to: InboxRole | null; me: string } {
  const role = useRole(), me = useReviewer();
  return { to: role === "sme" || role === "engineer" ? role : null, me };
}

/** Loads the inbox on mount and every minute, and when the window gets focus back. */
function useInboxData(to: InboxRole | null, me: string): void {
  useEffect(() => {
    void loadInbox(to, me);
    const t = window.setInterval(() => void loadInbox(to, me), 60_000);
    const onFocus = () => void loadInbox(to, me);
    window.addEventListener("focus", onFocus);
    return () => { window.clearInterval(t); window.removeEventListener("focus", onFocus); };
  }, [to, me]);
}

/** Closed: "Inbox" and its count, at the top of the left column. Nothing without a role. */
export function InboxLine() {
  const { to, me } = useWho();
  const s = useInbox();
  useInboxData(to, me);
  if (!to) return null;
  const n = s.data?.to_review ?? 0;
  return (
    <button type="button" className="ri-line" data-testid="inbox-line" onClick={() => openInbox(true)}
      title={n ? `Rows people and AI reviewers sent you to review. ${n} still to review.` : "Rows people and AI reviewers sent you to review"}>
      <span className="ri-ico">{INBOX_ICON}</span><span className="ri-name">Inbox</span>
      {n > 0 && <span className="ri-count" aria-label={`${n} to review`}>{n}</span>}
      <span className="ri-go">{CHEV("r")}</span>
    </button>);
}

/** Open: the inbox takes the left column (concept A). */
export function InboxPanel() {
  const { to, me } = useWho();
  const s = useInbox();
  useInboxData(to, me);
  useInboxKeys(me);
  const list = shown(s.data, s.from, s.seg);
  return (
    <section className="ri-box ri-a" data-testid="inbox" aria-label="Inbox">
      <InboxHead list={list} current={s.current} n={s.data?.to_review ?? 0} me={me} />
      <InboxTools me={me} />
      <InboxList list={list} current={s.current} me={me} more={s.data?.left_out ?? 0} empty={!s.data ? "Loading" : s.seg === "review" ? "Nothing to review" : "No items"} />
    </section>);
}

function InboxHead({ list, current, n, me }: { list: InboxItem[]; current: string | null; n: number; me: string }) {
  const pos = list.findIndex((x) => x.id === current);
  return (
    <div className="ri-head">
      <span className="ri-ico">{INBOX_ICON}</span><span className="ri-name">Inbox</span>
      {n > 0 && <span className="ri-count" aria-label={`${n} to review`}>{n}</span>}
      <span className="ri-nav">
        <button type="button" className="ri-arrow" title="Previous item ( [ )" aria-label="Previous item" onClick={() => step(-1, me)}>{CHEV("l")}</button>
        <span className="ri-pos" data-testid="inbox-pos">{list.length ? `${pos < 0 ? "-" : pos + 1} of ${list.length}` : "0 of 0"}</span>
        <button type="button" className="ri-arrow" title="Next item ( ] )" aria-label="Next item" onClick={() => step(1, me)}>{CHEV("r")}</button>
      </span>
      <button type="button" className="ri-x" title="Close the inbox and show the rules" aria-label="Close the inbox"
        onClick={() => openInbox(false)}>×</button>
    </div>);
}

function InboxTools({ me }: { me: string }) {
  const s = useInbox();
  const [menu, setMenu] = useState(false);
  const close = useCallback(() => setMenu(false), []);
  return (
    <div className="ri-tools">
      <button type="button" className={"ri-from" + (menu ? " open" : "")} aria-haspopup="menu" aria-expanded={menu}
        title="Show items from everyone, or from AI, engineers or SMEs" onClick={() => setMenu(!menu)}>
        From: <b>{s.from === "all" ? "Everyone" : cap(FROM_WORD[s.from])}</b>{CHEV("d")}</button>
      <SegPick seg={s.seg} />
      {menu && <FromMenu me={me} onClose={close} />}
    </div>);
}

function SegPick({ seg }: { seg: Seg }) {
  return (
    <span className="seg ri-seg">
      <button type="button" className={seg === "review" ? "on" : ""} onClick={() => setSeg("review")}
        title="Items nobody of your role has answered yet, that you haven't marked read">To review</button>
      <button type="button" className={seg === "all" ? "on" : ""} onClick={() => setSeg("all")}
        title="Every item, answered and read ones too">All</button>
    </span>);
}

const cap = (w: string) => w[0].toUpperCase() + w.slice(1);

/** `[` and `]` move between items; Esc closes. Not from inside a field, and not with a modifier key. */
function useInboxKeys(me: string): void {
  const on = useCallback((e: Event) => {
    const k = e as KeyboardEvent;
    if (isField(k.target) || k.metaKey || k.ctrlKey || k.altKey || k.defaultPrevented) return;
    if (k.key === "]" || k.key === "[") { k.preventDefault(); step(k.key === "]" ? 1 : -1, me); }
  }, [me]);
  useWindowEvent("keydown", on);
}

function InboxList({ list, current, me, more, empty }: { list: InboxItem[]; current: string | null; me: string; more: number; empty: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.querySelector(".ri-row.on")?.scrollIntoView?.({ block: "nearest" }); }, [current]);
  if (!list.length) return <div className="ri-list ri-empty faint">{empty}</div>;
  return (
    <div className="ri-list" role="list" ref={ref}>
      {byCatalog(list).map((b, i) => (
        <div key={`${b[0].catalog}-${i}`}>
          <div className="ri-cat" title={b[0].catalog}>{b[0].catalog_name}</div>
          {b.map((x) => <Row key={x.id} x={x} on={x.id === current} me={me} />)}
        </div>))}
      {more > 0 && <div className="ri-empty faint" data-testid="inbox-more">The newest from each sender. {more.toLocaleString()} more not listed</div>}
    </div>);
}

/** Consecutive items of one catalog, under one header. */
function byCatalog(list: InboxItem[]): InboxItem[][] {
  const blocks: InboxItem[][] = [];
  for (const x of list) {
    const last = blocks[blocks.length - 1];
    if (last && last[0].catalog === x.catalog) last.push(x);
    else blocks.push([x]);
  }
  return blocks;
}

function Row({ x, on, me }: { x: InboxItem; on: boolean; me: string }) {
  const done = !toReview(x);
  return (
    <a role="listitem" href="#" data-item={x.id}
      className={"ri-row" + (on ? " on" : "") + (x.state === "unread" ? " unread" : "") + (done ? " done" : "")}
      onClick={(e) => { e.preventDefault(); openItem(x, me); }}>
      <span className="ri-dot" aria-label={x.state === "unread" ? "Not opened yet" : undefined} />
      <span className="ri-l1"><span className="ri-course">{x.record_id ?? x.page_stem}</span>
        <span className="ri-prop">{x.property ?? x.rule_id}</span>
        <span className="ri-when" title={x.at}>{ago(x.at)}</span></span>
      <span className="ri-l2"><span className="ri-who">{x.by}{x.from === "ai" && <span className="ri-ai">AI</span>}</span>
        <span className="ri-msg" title={x.note ?? undefined}>{x.note}</span><StateIcon x={x} /></span>
    </a>);
}

function StateIcon({ x }: { x: InboxItem }) {
  const a = x.answer;
  if (x.state === "answered" && a?.verdict === "correct") return <span className="ri-st ok" title={`${a.by} marked it correct`}><Ico name="correct" /></span>;
  if (x.state === "answered") return <span className="ri-st no" title={`${a?.by} marked it ${a?.verdict === "question" ? "a question for the institution" : "wrong"}`}><Ico name="wrong" /></span>;
  if (x.state === "replied") return <span className="ri-st cm" title={`${a?.by} replied`}><Ico name="bubble" /></span>;
  if (x.state === "read") return <span className="ri-st rd" title="You marked it read">read</span>;
  return null;
}

/** From: the sender roles with how many items each still has to review; "Mark all from … as read", confirmed. */
function FromMenu({ me, onClose }: { me: string; onClose: () => void }) {
  const s = useInbox();
  const [ask, setAsk] = useState<FromRole | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  useDismiss(ref, onClose);
  const counts = s.data?.from ?? { ai: 0, engineer: 0, sme: 0 };
  if (ask) return <ConfirmMark ref_={ref} n={counts[ask]} from={ask} onYes={() => { void markAllRead(ask, me); onClose(); }} onNo={() => setAsk(null)} />;
  const present = (["ai", "engineer", "sme"] as FromRole[]).filter((r) => s.data?.items.some((x) => x.from === r));
  return (
    <div className="ri-menu" role="menu" ref={ref}>
      <MenuPick label="Everyone" n={s.data?.to_review ?? 0} on={s.from === "all"} onPick={() => { setFrom("all"); onClose(); }} />
      {present.map((r) => <MenuPick key={r} label={cap(FROM_WORD[r])} n={counts[r]} on={s.from === r} onPick={() => { setFrom(r); onClose(); }} />)}
      <MarkItems roles={present.filter((r) => counts[r] > 0)} onAsk={setAsk} />
    </div>);
}

function MenuPick({ label, n, on, onPick }: { label: string; n: number; on: boolean; onPick: () => void }) {
  return <button type="button" role="menuitem" className={on ? "on" : ""} onClick={onPick}>{label} <span>{n}</span></button>;
}

function MarkItems({ roles, onAsk }: { roles: FromRole[]; onAsk: (r: FromRole) => void }) {
  if (!roles.length) return null;
  return (<>
    <div className="ri-menu-sep" />
    {roles.map((r) => (
      <button type="button" role="menuitem" key={r} className="ri-mark" onClick={() => onAsk(r)}>Mark all from {FROM_WORD[r]} as read</button>))}
  </>);
}

function ConfirmMark({ ref_, n, from, onYes, onNo }: {
  ref_: RefObject<HTMLDivElement>; n: number; from: FromRole; onYes: () => void; onNo: () => void;
}) {
  return (
    <div className="ri-menu" role="dialog" ref={ref_} aria-label="Confirm">
      <div className="ri-ask">Mark {n} item{n === 1 ? "" : "s"} from {FROM_WORD[from]} as read? They leave To review for you, not for others.</div>
      <div className="ri-ask-btns">
        <button type="button" className="btn primary" onClick={onYes}>Mark read</button>
        <button type="button" className="btn" onClick={onNo}>Cancel</button>
      </div>
    </div>);
}

/** A click outside the menu (but not on its button) or Esc closes it. */
function useDismiss(ref: RefObject<HTMLDivElement>, onClose: () => void): void {
  useEffect(() => {
    const away = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node) && !(e.target as Element).closest?.(".ri-from")) onClose(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    document.addEventListener("mousedown", away);
    window.addEventListener("keydown", esc, true);
    return () => { document.removeEventListener("mousedown", away); window.removeEventListener("keydown", esc, true); };
  }, [ref, onClose]);
}

/** The footer's key hints, with `[` and `]` while the inbox is open. */
export function withInboxHints(hints: ReactNode, open: boolean): ReactNode {
  return open ? <>{hints} <span data-testid="inbox-keys"><kbd>[</kbd>previous item <kbd>]</kbd>next item</span></> : hints;
}
