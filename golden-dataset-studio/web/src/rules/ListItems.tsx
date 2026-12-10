// A list property's items (property-rules spec §4.4, m2; competencies spec §7): one line per item, each with its own ✓
// and ✕; the items reviewers added under them, each with a ✕ to take it back; and "＋ Add a missing <noun>", which adds
// one by selecting it on the page: several drags add several pieces (an item split across the page), saved as one item.
// The Rules tab shows it on a list row, the Records tab on a list property's card: the same verdicts, the same state.
import type { EventBrief, RowItem } from "../api/types";
import type { CapturedSelection } from "../pagepane";
import { Ico } from "../shell/icons";
import { addedItemText, clip } from "./logic";

/** A missing item being added: the pieces selected on the page so far, in page order. */
export interface ItemAdd { captures: CapturedSelection[] }

/** The list a row or a card holds: its items and the items reviewers added. */
export interface ItemList { items?: RowItem[]; missing_items?: EventBrief[] }

export interface ListItemsProps {
  row: ItemList; noun: string;
  /** can add: shows "＋ Add a missing …" (the selected row; every list card in the Records tab) */
  on: boolean; add: ItemAdd | null;
  onVerdict: (it: RowItem, verdict: "correct" | "wrong") => void;
  onStartAdd: () => void; onSaveAdd: () => void; onCancelAdd: () => void;
  /** ✕ on an added item takes it back */
  onTakeBack?: (added: EventBrief) => void;
}

export function ListItems(p: ListItemsProps) {
  const items = p.row.items ?? [];
  const added = (p.row.missing_items ?? []).filter((m) => m.verdict === "missing");
  return (
    <div className="items" data-testid="items">
      {items.map((it) => <ItemLine key={it.value_index} it={it} noun={p.noun} onVerdict={p.onVerdict} />)}
      {added.map((m) => <AddedItem key={m.annotation_id} m={m} noun={p.noun} onTakeBack={p.onTakeBack} />)}
      <ItemsMeta items={items} p={p} />
      {p.add && <AddItem add={p.add} p={p} />}
    </div>
  );
}

function ItemLine({ it, noun, onVerdict }: { it: RowItem; noun: string; onVerdict: ListItemsProps["onVerdict"] }) {
  return (
    <div className={`item${it.state ? ` st-${it.state}` : ""}`} data-testid="item">
      <span className="item-n" aria-hidden="true">{it.value_index}</span>
      <span className="item-v">{it.value}</span>
      <span className="item-btns">
        <button type="button" className={`ibtn ok${it.state === "correct" ? " on" : ""}`} aria-label={`Correct ${it.value}`}
          title={`Correct: this ${noun} is right`} onClick={stopping(() => onVerdict(it, "correct"))}><Ico name="correct" /></button>
        <button type="button" className={`ibtn no${it.state === "wrong" ? " on" : ""}`} aria-label={`Wrong ${it.value}`}
          title={`Wrong: this ${noun} shouldn't be here`} onClick={stopping(() => onVerdict(it, "wrong"))}><Ico name="wrong" /></button>
      </span>
    </div>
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

const stopping = (f: () => void) => (e: React.MouseEvent) => { e.stopPropagation(); f(); };
