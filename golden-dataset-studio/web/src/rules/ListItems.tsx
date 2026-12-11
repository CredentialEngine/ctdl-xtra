// A list property's items (property-rules spec §4.4, m2; competencies spec §7): one line per item, each with its own ✓,
// ✕ (pressed again: taken back) and comment; the id another rule generates for it, small above its number; the items
// reviewers added under them, each with a ✕ to take it back; and "＋ Add a missing <noun>", which adds one by selecting
// it on the page: several drags add several pieces (an item split across the page), saved as one item.
// Clicking an item selects it: the page pane scrolls to it and outlines it more strongly.
// The Rules tab shows it on a list row, the Records tab on a list property's card: the same verdicts, the same state.
import type { EventBrief, RowItem } from "../api/types";
import type { CapturedSelection } from "../pagepane";
import { Ico } from "../shell/icons";
import { addedItemText, clip, type Draft } from "./logic";
import { Expansion, HistoryLine } from "./parts";

/** A missing item being added: the pieces selected on the page so far, in page order. */
export interface ItemAdd { captures: CapturedSelection[] }
/** A comment being written on one item. */
export interface ItemComment { valueIndex: number; draft: Draft }

/** The list a row or a card holds: its items and the items reviewers added. */
export interface ItemList { items?: RowItem[]; missing_items?: EventBrief[] }

export interface ListItemsProps {
  row: ItemList; noun: string;
  /** can add: shows "＋ Add a missing …" (the selected row; every list card in the Records tab) */
  on: boolean; add: ItemAdd | null;
  /** the selected item's value_index */
  selected?: number | null; onSelect?: (it: RowItem) => void;
  /** ✓ / ✕ on an item; pressing the lit one again takes the verdict back (the parent decides) */
  onVerdict: (it: RowItem, verdict: "correct" | "wrong") => void;
  onStartAdd: () => void; onSaveAdd: () => void; onCancelAdd: () => void;
  /** ✕ on an added item takes it back */
  onTakeBack?: (added: EventBrief) => void;
  comment?: ItemComment | null; onComment?: (it: RowItem) => void; onCommentChange?: (d: Draft) => void;
  onCommentSave?: () => void; onCommentCancel?: () => void;
  /** a list of generated ids shown on its own (the Rules tab's id rule): nothing to review per item */
  readOnly?: boolean;
}

export function ListItems(p: ListItemsProps) {
  const items = p.row.items ?? [];
  const added = (p.row.missing_items ?? []).filter((m) => m.verdict === "missing");
  return (
    <div className="items" data-testid="items">
      {items.map((it) => <ItemBlock key={it.value_index} it={it} p={p} />)}
      {added.map((m) => <AddedItem key={m.annotation_id} m={m} noun={p.noun} onTakeBack={p.onTakeBack} />)}
      {!p.readOnly && <ItemsMeta items={items} p={p} />}
      {p.add && <AddItem add={p.add} p={p} />}
    </div>
  );
}

function ItemBlock({ it, p }: { it: RowItem; p: ListItemsProps }) {
  const writing = p.comment?.valueIndex === it.value_index ? p.comment : null;
  return (<>
    <ItemLine it={it} p={p} />
    {!!it.comments?.length && <div className="item-hist"><HistoryLine state={null} verdict={null} comments={it.comments} /></div>}
    {writing && <Expansion draft={writing.draft} propertyRule={false} noQuestion onChange={(d) => p.onCommentChange?.(d)}
      onSave={() => p.onCommentSave?.()} onCancel={() => p.onCommentCancel?.()} />}
  </>);
}

function ItemLine({ it, p }: { it: RowItem; p: ListItemsProps }) {
  const sel = p.selected === it.value_index;
  return (
    <div className={`item${it.state ? ` st-${it.state}` : ""}${sel ? " sel" : ""}${p.onSelect ? " pickable" : ""}`} data-testid="item"
      aria-current={sel || undefined} onClick={p.onSelect ? stopping(() => p.onSelect!(it)) : undefined}>
      <ItemKey it={it} />
      <span className="item-v">{it.value}</span>
      {!p.readOnly && <ItemButtons it={it} p={p} />}
    </div>
  );
}

/** The item's number, with the id generated for it above it: small, abbreviated, the whole id on hover. */
function ItemKey({ it }: { it: RowItem }) {
  const g = it.generated;
  return (
    <span className={`item-k${g ? " with-id" : ""}`}>
      {g && <span className="item-id" title={`${g.label ?? "Generated id"}: ${g.value}`}>{abbrevId(g.value)}</span>}
      <span className="item-n" aria-hidden="true">{it.value_index}</span>
    </span>
  );
}

function ItemButtons({ it, p }: { it: RowItem; p: ListItemsProps }) {
  const talk = it.comments?.length || p.comment?.valueIndex === it.value_index ? " on" : "";
  return (
    <span className="item-btns">
      <button type="button" className={`ibtn ok${it.state === "correct" ? " on" : ""}`} aria-label={`Correct ${it.value}`}
        title={it.state === "correct" ? "Correct · press again to take it back" : `Correct: this ${p.noun} is right`}
        onClick={stopping(() => p.onVerdict(it, "correct"))}><Ico name="correct" /></button>
      <button type="button" className={`ibtn no${it.state === "wrong" ? " on" : ""}`} aria-label={`Wrong ${it.value}`}
        title={it.state === "wrong" ? "Wrong · press again to take it back" : `Wrong: this ${p.noun} shouldn't be here`}
        onClick={stopping(() => p.onVerdict(it, "wrong"))}><Ico name="wrong" /></button>
      {p.onComment && <button type="button" className={`ibtn talk${talk}`} aria-label={`Comment on ${it.value}`}
        title={`Comment on this ${p.noun}`} onClick={stopping(() => p.onComment!(it))}><Ico name="bubble" /></button>}
    </span>
  );
}

function AddedItem({ m, noun, onTakeBack }: { m: EventBrief; noun: string; onTakeBack?: (added: EventBrief) => void }) {
  const text = addedItemText(m.expected);
  return (
    <div className="item added" data-testid="added-item" title={`Added by ${m.author}: the rule missed it`}>
      <span className="item-n" aria-hidden="true">+</span>
      <span className="item-v">{text}</span>
      <span className="item-btns"><span className="faint item-by">{m.author}</span>
        {onTakeBack && <button type="button" className="ibtn no" aria-label={`Remove the added ${noun} ${text}`}
          title={`Remove this ${noun}: take the add back`} onClick={stopping(() => onTakeBack(m))}><Ico name="wrong" /></button>}</span>
    </div>
  );
}

function ItemsMeta({ items, p }: { items: RowItem[]; p: ListItemsProps }) {
  const ticked = items.filter((it) => it.state === "correct").length;
  return (
    <div className="items-meta">
      {p.on && !p.add && <button type="button" className="add-item" onClick={stopping(p.onStartAdd)}
        title={`The rule missed a ${p.noun}: select it on the page (drag across several pieces if it is split)`}>
        <Ico name="missing" />Add a missing {p.noun}</button>}
      <span className="faint">{items.length} found · {ticked} ✓</span>
    </div>
  );
}

function AddItem({ add, p }: { add: ItemAdd; p: ListItemsProps }) {
  const n = add.captures.length;
  return (
    <div className="add-item-q" data-testid="add-item" onClick={(e) => e.stopPropagation()}>
      <span className="faint">{n ? `Missing ${p.noun}${n > 1 ? `, ${n} pieces joined in page order` : ""}:`
        : `Drag across the missing ${p.noun} on the page. Split across the page? Drag across each piece.`}</span>
      {add.captures.map((c, i) => <blockquote key={i} className="sel-quote" data-testid="add-piece">{clip(c.text)}</blockquote>)}
      {n > 0 && <button type="button" className="btn primary save" onClick={stopping(p.onSaveAdd)}>
        Save missing {p.noun} <kbd className="kb-inv">Enter</kbd></button>}
      <button type="button" className="btn cancel" onClick={stopping(p.onCancelAdd)}>Cancel</button>
    </div>
  );
}

/** An id shortened to its start and its end ("competency-demonstrat…ary-in"): a few short lines above the number. */
export const abbrevId = (id: string): string => (id.length > 30 ? `${id.slice(0, 20)}…${id.slice(-6)}` : id);

const stopping = (f: () => void) => (e: React.MouseEvent) => { e.stopPropagation(); f(); };
