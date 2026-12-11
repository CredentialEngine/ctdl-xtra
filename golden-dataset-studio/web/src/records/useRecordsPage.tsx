// The Records tab's state: the address, the record list, the open record's cards, the page pane and the verdicts.
import { useCallback, useEffect, useMemo, useRef, useState, type Dispatch, type RefObject, type SetStateAction } from "react";
import { api } from "../api/client";
import type { CatalogDetail, ClassSummary, CourseDetail, CourseProperty, EventBrief, NewEvent } from "../api/types";
import type { CapturedSelection, Highlight } from "../pagepane";
import { apiX, type Annotators, type CourseHitX } from "../rules/api";
import {
  applyEvent, applyReview, briefOf, canConfirm, isBareWrong, isField, keyAction, newDraft, scrollWithin, shortTitle, takeBackVerdictEvent,
  verdictEvent, withoutVerdict, type Draft,
} from "../rules/logic";
import { useReviewer, useRole, type Role } from "../shell/reviewer";
import { go, href, type ClassSel, type ClassSlug, type Route } from "../shell/router";
import { toast, useKeyHints } from "../shell/ui";
import { groupCards, splitCards, valueKey, type Card, type CardValue } from "./logic";
import { isPlainList, useItemWork, useRecordLists } from "./useRecordLists";
import { addedItemMarks } from "../rules/highlights";
import { inClass, recordNoun } from "../shell/klass";

export type RecordsPage = ReturnType<typeof useRecordsPage>;
type Address = ReturnType<typeof readAddress>;
type Selection = ReturnType<typeof useSelection>;
type Cards = ReturnType<typeof useCards>;
type Entry = { card: Card; v: CardValue };
type Verdict = { verdict: "correct" } | { draft: Draft };
type Pick = "correct" | "wrong" | "comment";
interface SaveRequest {
  cat: string; me: string; role: Role | null; v: CardValue; what: Verdict;
  patch: (v: CardValue, ev: EventBrief | null) => void; setDraft: (d: Draft | null) => void;
}
type TakeBack = { cat: string; me: string; v: CardValue; patch: SaveRequest["patch"] };

const HINTS = (
  <span className="key-hints"><kbd>1</kbd>correct <kbd>2</kbd>wrong <kbd>3</kbd>comment <kbd>Enter</kbd>save{" "}
    <kbd>Esc</kbd>cancel · same verdicts as the Rules tab</span>
);

export function useRecordsPage(catalog: CatalogDetail, route: Route) {
  const address = readAddress(catalog.short, route);
  const me = useReviewer();
  const role = useRole();
  const selection = useSelection();
  const list = useRecordList(catalog, route.cls, address);
  const record = useRecord(address, selection, list.setError);
  const cards = useCards(record.course, address, selection, list.error);
  const cardsRef = useScrollToSelection(list, address.recordKey, selection.sel, record.course);
  const pane = usePane(record.course, cards, selection);
  const actions = useVerdicts(address.cat, me, role, record.setCourse, selection);
  const lists = useRecordLists({ cat: address.cat, me, role, setCourse: record.setCourse }, selection);
  useVerdictKeys((e) => handleVerdictKey(e, cards, selection, actions, lists));
  return { catalog, address, me, role, selection, list, record, cards, cardsRef, pane, actions, lists };
}

function readAddress(cat: string, route: Route) {
  const by = route.params.get("by");
  // with All classes, every class's records, a folding heading per class (approved item 16)
  const allCls = route.cls === "all";
  const openCls = (route.params.get("in") as ClassSlug | null) ?? (allCls ? null : (route.cls as ClassSlug));
  return {
    cat, by, allCls, openCls, recordKey: route.id,
    wantProp: route.params.get("prop") ?? (by ? null : "Description"),
    wantOcc: route.params.get("occ"),
    noun: recordNoun(allCls ? (openCls ?? "course") : (route.cls as ClassSlug)),
  };
}

function useSelection() {
  const [sel, setSel] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [activeStem, setActiveStem] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const work = useItemWork();  // a list's selected item, a missing item being selected on the page, an item's comment
  const { setItem, setItemAdd, setItemComment } = work;
  const clearWork = useCallback(() => { setDraft(null); setActiveStem(null); setItem(null); setItemAdd(null); setItemComment(null); },
    [setItem, setItemAdd, setItemComment]);
  const select = useCallback((key: string) => { setSel(key); clearWork(); }, [clearWork]);
  const selectItem = useSelectItem(sel, setSel, setItem, clearWork);
  const resetForRecord = useCallback(() => { clearWork(); setShowAll(false); }, [clearWork]);
  return { sel, setSel, draft, setDraft, activeStem, setActiveStem, showAll, setShowAll, select, selectItem, resetForRecord, ...work };
}

/** An item of a list: its value is selected too, and the page pane scrolls to the item. */
function useSelectItem(sel: string | null, setSel: (k: string) => void, setItem: (i: number | null) => void, clearWork: () => void) {
  return useCallback((key: string, index: number) => {
    if (sel !== key) { setSel(key); clearWork(); }
    setItem(index);
  }, [sel, setSel, setItem, clearWork]);
}

function useRecordList(catalog: CatalogDetail, cls: ClassSel, address: Address) {
  const [q, setQ] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [shut, setShut] = useState<Record<string, boolean>>({});
  const listRef = useRef<HTMLDivElement>(null);
  const people = useAnnotators(address.cat);
  const ruled = useMemo(() => (catalog.classes ?? []).filter((c) => c.ruleset_version), [catalog.classes]);
  const { hits, listLoading } = useHits({ address, cls, q, ruled, error, setError });
  useOpenFirstRecord(address, hits, q, ruled);
  return { q, setQ, error, setError, shut, setShut, listRef, people, ruled, hits, listLoading };
}

function useAnnotators(cat: string): Annotators | null {
  const [people, setPeople] = useState<Annotators | null>(null);
  useEffect(() => { apiX.annotators(cat).then(setPeople, () => setPeople(null)); }, [cat]);
  return people;
}

function useHits({ address: { cat, by, allCls }, cls, q, ruled, error, setError }: {
  address: Address; cls: ClassSel; q: string; ruled: ClassSummary[]; error: string | null; setError: (e: string) => void;
}) {
  const [hits, setHits] = useState<CourseHitX[] | null>(null);
  // the list belongs to one catalog and class: after a switch, a loading preview shows until that list arrives
  // (typing a search keeps the current list; only a switch clears it)
  const listKey = `${cat}|${cls}`;
  const [hitsFor, setHitsFor] = useState<string | null>(null);
  const ruledKey = ruled.map((c) => c.slug).join(",");
  useEffect(() => {
    let live = true;
    const show = (h: CourseHitX[]) => { if (live) { setHits(h); setHitsFor(listKey); } };
    const t = window.setTimeout(() => findRecords(cat, q, by, allCls ? ruled : null).then(show, (e) => setError(String(e))), q ? 120 : 0);
    return () => { live = false; window.clearTimeout(t); };
  }, [cat, q, by, allCls, ruledKey, listKey, setError]);
  return { hits, listLoading: hitsFor !== listKey && !error };
}

function findRecords(cat: string, q: string, by: string | null, classes: ClassSummary[] | null): Promise<CourseHitX[]> {
  if (!classes) return apiX.courses(cat, q || undefined, by);
  return Promise.all(classes.map((c) => inClass(c.slug, () => apiX.courses(cat, q || undefined, by))
    .then((hs) => hs.map((h) => ({ ...h, cls: c.slug }))))).then((xs) => xs.flat());
}

// no record in the address yet: open the first one in the list
function useOpenFirstRecord({ cat, by, recordKey, allCls, openCls }: Address, hits: CourseHitX[] | null, q: string,
                            ruled: ClassSummary[]) {
  useEffect(() => {
    if (recordKey || !hits || !hits.length || q) return;
    const h = hits.find((x) => !allCls || x.cls === (openCls ?? ruled[ruled.length - 1]?.slug)) ?? hits[0];
    go(href(cat, "records", h.record_external_identifier, { by, in: allCls ? h.cls : null }), true);
  }, [recordKey, hits, q, cat, by]);
}

function useRecord({ cat, recordKey, openCls }: Address, { resetForRecord }: Selection, setError: (e: string | null) => void) {
  const [course, setCourse] = useState<CourseDetail | null>(null);
  useEffect(() => {
    if (!recordKey) return;
    let live = true;
    resetForRecord();
    api.course(cat, recordKey).then((d) => { if (live) { setCourse(d); setError(null); } },
      (e) => { if (live) { setCourse(null); setError(String(e)); } });
    return () => { live = false; };
  }, [cat, recordKey, openCls, resetForRecord, setError]);
  return { course, setCourse };
}

function useCards(course: CourseDetail | null, { recordKey, by, wantProp, wantOcc }: Address, selection: Selection,
                  error: string | null) {
  const all = useMemo(() => (course ? groupCards(course) : []), [course]);
  // the record in the address hasn't arrived yet (another record, or a class switch): placeholders, not the last one
  const recordLoading = !!recordKey && !error && course?.record_external_identifier !== recordKey;
  // the pages the record's values come from: only when there are several does each card say which (approved item 16)
  const pages = useMemo(() => new Set(course?.occurrences.map((o) => o.page_stem) ?? []).size, [course]);
  const { mine, folded } = useMemo(() => splitCards(all, by), [all, by]);
  const cards = useMemo(() => (selection.showAll ? [...mine, ...folded] : mine), [mine, folded, selection.showAll]);
  useSelectWantedValue(cards, wantProp, wantOcc, selection.setSel);
  const flat = useMemo(() => cards.flatMap((c) => c.values.map((v) => ({ card: c, v }))), [cards]);
  const cur: Entry | null = flat.find((x) => valueKey(x.v) === selection.sel) ?? flat[0] ?? null;
  return { all, recordLoading, pages, folded, cards, flat, cur };
}

function useSelectWantedValue(cards: Card[], wantProp: string | null, wantOcc: string | null,
                              setSel: (key: string) => void) {
  // once per record and link, not again when a saved verdict patches the cards (that moved the selection away)
  const shape = cards.map((c) => `${c.property}:${c.values.map(valueKey).join(",")}`).join("|");
  useEffect(() => {
    if (!cards.length) return;
    const card = cards.find((c) => c.property === wantProp) ?? cards[0];
    // the entry the Rules tab came from (a course can be on several pages), else the first
    setSel(valueKey(card.values.find((v) => v.occurrence_key === wantOcc) ?? card.values[0]));
  }, [shape, wantProp, wantOcc, setSel]);  // eslint-disable-line react-hooks/exhaustive-deps
}

function useScrollToSelection(list: { listRef: RefObject<HTMLDivElement>; hits: CourseHitX[] | null },
                              recordKey: string | null, sel: string | null, course: CourseDetail | null) {
  useScrollListToRecord(list.listRef, list.hits, recordKey);
  return useScrollToSelectedCard(sel, course);
}

function useScrollListToRecord(listRef: RefObject<HTMLDivElement>, hits: CourseHitX[] | null, recordKey: string | null) {
  useEffect(() => {
    const box = listRef.current;
    const el = box?.querySelector<HTMLElement>(".course-item.on");
    if (box && el) scrollWithin(box, el, false);
  }, [hits, recordKey, listRef]);
}

function useScrollToSelectedCard(sel: string | null, course: CourseDetail | null) {
  const cardsRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = cardsRef.current;
    const el = box?.querySelector<HTMLElement>(".v.on")?.closest<HTMLElement>(".card");
    if (box && el) box.scrollTop = el.offsetTop - box.offsetTop - 8;
  }, [sel, course]);
  return cardsRef;
}

function usePane(course: CourseDetail | null, { flat, cur }: Cards, { activeStem, draft, itemAdd, item }: Selection) {
  const tabs = useMemo(() => pageTabs(course), [course]);
  const active = activeStem ?? cur?.v.page_stem ?? tabs[0]?.stem ?? null;
  const pieces = useMemo(() => draft?.captures ?? itemAdd?.captures ?? [], [draft, itemAdd]);
  const highlights = useMemo(() => paneHighlights(flat, active, pieces, cur, item), [flat, active, pieces, cur, item]);
  const focusId = pieces.length ? "capture-0" : cur && cur.v.page_stem === active ? focusOf(cur.v, item) : null;
  return { tabs, active, highlights, focusId };
}

/** What the pane scrolls to: the selected item of a list (else its first), or the value. */
function focusOf(v: CardValue, item: number | null): string {
  if (!isPlainList(v) || !v.items?.length) return valueKey(v);
  return itemMarkId(v, item ?? v.items[0].value_index);
}

const itemMarkId = (v: CardValue, index: number) => `${valueKey(v)}|${index}`;

function useVerdicts(cat: string, me: string, role: Role | null, setCourse: Dispatch<SetStateAction<CourseDetail | null>>,
                     { sel, setSel, setDraft, setActiveStem }: Selection) {
  const patch = useCallback((v: CardValue, ev: EventBrief | null) => {
    setCourse((d) => d && patchCourse(d, v, ev, role));
  }, [role, setCourse]);
  const save = useCallback((v: CardValue, what: Verdict) => saveVerdict({ cat, me, role, v, what, patch, setDraft }),
    [cat, me, role, patch, setDraft]);
  const pick = useCallback((v: CardValue, k: Pick) => {
    if (valueKey(v) !== sel) { setSel(valueKey(v)); setActiveStem(null); }
    if (k === "correct") { void save(v, { verdict: "correct" }); return; }
    if (k === "wrong" && v.state === "wrong" && isBareWrong(v.verdict)) { void takeBack({ cat, me, v, patch }); return; }
    setDraft(newDraft(k, v.verdict, v.state));
  }, [sel, save, setSel, setActiveStem, setDraft, cat, me, patch]);
  return { save, pick };
}

/** The keys (1 2 3, Enter, Esc, Tab) and their hints in the footer. */
function useVerdictKeys(handleKey: (e: KeyboardEvent) => void) {
  useKeyHints(HINTS, []);
  const keys = useRef<(e: KeyboardEvent) => void>(handleKey);
  keys.current = handleKey;
  useEffect(() => {
    const on = (e: KeyboardEvent) => keys.current(e);
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, []);
}

function handleVerdictKey(e: KeyboardEvent, { flat, cur }: Cards, s: Selection, { save, pick }: ReturnType<typeof useVerdicts>,
                          lists: Lists): void {
  const a = keyAction(e, isField(e.target));
  if (!a || !cur) return;
  if (a === "save") { saveByKey(e, cur.v, s, save, lists); return; }
  if (a === "cancel") { s.setDraft(null); s.setItemAdd(null); s.setItemComment(null); return; }
  e.preventDefault();
  if (a === "next" || a === "prev") step(flat, cur, s, a === "next" ? 1 : -1);
  else if (isPlainList(cur.v) && (a === "correct" || a === "wrong")) void lists.markAll(cur.v, a);  // as on a Rules tab's list row
  else if (isPlainList(cur.v) && a === "select") lists.startAdd(cur.v);
  else pick(cur.v, a === "correct" ? "correct" : a === "comment" ? "comment" : "wrong");
}

type Lists = ReturnType<typeof useRecordLists>;

/** Enter: saves the ✕ / comment being written, an item's comment, or the missing item being selected. */
function saveByKey(e: KeyboardEvent, v: CardValue, { draft, itemAdd, itemComment }: Selection,
                   save: ReturnType<typeof useVerdicts>["save"], lists: Lists): void {
  if (draft) { e.preventDefault(); void save(v, { draft }); }
  else if (itemComment) { e.preventDefault(); void lists.saveComment(v); }
  else if (itemAdd?.captures.length) { e.preventDefault(); void lists.saveAdd(v); }
}

/** Tab / Shift-Tab: through a list's items one by one, then on to the next value (its first item, if a list). */
function step(flat: Entry[], cur: Entry, s: Selection, dir: 1 | -1): void {
  const its = isPlainList(cur.v) ? cur.v.items ?? [] : [];
  const next = s.item == null ? (dir > 0 ? its[0] : undefined) : its[its.findIndex((x) => x.value_index === s.item) + dir];
  if (next) { s.selectItem(valueKey(cur.v), next.value_index); return; }
  const n = neighbour(flat, cur, dir);
  if (n === cur) return;
  const nits = isPlainList(n.v) ? n.v.items ?? [] : [];
  if (nits.length) s.selectItem(valueKey(n.v), nits[dir > 0 ? 0 : nits.length - 1].value_index);
  else s.select(valueKey(n.v));
}

/** ✓ or ✕ pressed again: the verdict is taken back (a comment superseding it), the value back to not reviewed. */
async function takeBack({ cat, me, v, patch }: TakeBack): Promise<void> {
  if (!v.verdict) return;
  try {
    await api.annotate(cat, takeBackVerdictEvent(me, matchTarget(v), v.verdict));
    patch(v, null);
    toast(`Taken back · ${v.property_label ?? v.rule_id}`);
  } catch (e) {
    toast(`Not saved: ${e instanceof Error ? e.message : String(e)}`);
  }
}

async function saveVerdict({ cat, me, role, v, what, patch, setDraft }: SaveRequest): Promise<void> {
  const confirming = "verdict" in what && canConfirm(v, role);
  if ("verdict" in what && v.state === "correct" && !confirming) { await takeBack({ cat, me, v, patch }); return; }
  const ev = verdictEvent(me, matchTarget(v), v.verdict, what);
  try {
    const r = await api.annotate(cat, ev);
    patch(v, briefOf(r.event as Parameters<typeof briefOf>[0]));
    setDraft(null);
    toast(savedMessage(ev, v, confirming));
  } catch (e) {
    toast(`Not saved: ${e instanceof Error ? e.message : String(e)}`);
  }
}

function matchTarget(v: CardValue): NewEvent["target"] {
  return { kind: "match", rule_id: v.rule_id, occurrence_key: v.occurrence_key, page_stem: v.page_stem };
}

function savedMessage(ev: NewEvent, v: CardValue, confirming: boolean): string {
  if (ev.type === "comment") return "Comment saved";
  if (ev.verdict === "question") return "Question for the institution saved";
  return `${confirming ? "Confirmed: human-reviewed" : ev.verdict === "correct" ? "Correct saved" : "Wrong saved"} · ${v.property_label ?? v.rule_id}`;
}

/** The value with a new event applied, or (`ev` null) with its verdict taken back. */
function patchCourse(course: CourseDetail, v: CardValue, ev: EventBrief | null, role: Role | null): CourseDetail {
  const apply = (f: CourseProperty) => (ev ? applyReview(applyEvent(f, ev), ev, role) : withoutVerdict(f));
  return { ...course, occurrences: course.occurrences.map((o) => o.occurrence_key !== v.occurrence_key ? o
    : { ...o, properties: o.properties.map((f) => (f.rule_id === v.rule_id ? apply(f) : f)) }) };
}

function neighbour(flat: Entry[], cur: Entry, step: number): Entry {
  return flat[Math.max(0, Math.min(flat.length - 1, flat.indexOf(cur) + step))];
}

function pageTabs(course: CourseDetail | null) {
  const seen = new Map<string, { stem: string; url: string; title: string; course: boolean }>();
  for (const o of course?.occurrences ?? []) {
    if (!seen.has(o.page_stem)) seen.set(o.page_stem, { stem: o.page_stem, url: o.url, title: shortTitle(o.page_title ?? o.page_stem), course: false });
    if (o.locator_rule_id === "locator-course-page") seen.get(o.page_stem)!.course = true;
  }
  return [...seen.values()].sort((a, b) => Number(b.course) - Number(a.course)).map((t, i) => ({ stem: t.stem, url: t.url, title: t.title, badge: i + 1 }));
}

function paneHighlights(flat: Entry[], active: string | null, pieces: CapturedSelection[], cur: Entry | null,
                        item: number | null): Highlight[] {
  const listed = !!cur && cur.v.page_stem === active && isPlainList(cur.v);  // its items are drawn one by one instead
  const hs: Highlight[] = flat.filter(({ v }) => v.page_stem === active && v.css_path && !(listed && v === cur!.v)).map(({ card, v }) => (
    { id: valueKey(v), kind: "value", cssPath: v.css_path!, charStart: v.char_start, charEnd: v.char_end, text: v.value, badge: card.n }));
  if (listed) hs.push(...listMarks(cur!, item));
  pieces.forEach((c, i) => hs.push({ id: `capture-${i}`, kind: "expected", cssPath: c.css_path, charStart: c.char_start,
    charEnd: c.char_end, text: c.text, removable: true }));
  return hs;
}

/** The selected list's items each where it is on the page, the selected one outlined as a whole (stronger), and the
 * items added. */
function listMarks({ card, v }: Entry, item: number | null): Highlight[] {
  const items: Highlight[] = (v.items ?? []).filter((it) => it.css_path).map((it) => (it.value_index === item
    ? { id: itemMarkId(v, it.value_index), kind: "value", cssPath: it.css_path!, badge: card.n }
    : { id: itemMarkId(v, it.value_index), kind: "value", cssPath: it.css_path!, charStart: it.char_start, charEnd: it.char_end, text: it.value }));
  return [...items, ...addedItemMarks(v.missing_items ?? [])];
}
