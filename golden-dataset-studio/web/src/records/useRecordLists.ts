// A list property on the Records tab (competencies spec §7): ✓ / ✕ on each item (pressed again: taken back), a comment
// on an item, an item the rule missed added by selecting it on the page (one or more pieces), an added item taken back,
// and 1 / 2 on every item at once. The same
// annotation events as the Rules tab's list row (rules/useRowActions.ts), so both tabs show the same state.
import { useCallback, useState, type Dispatch, type SetStateAction } from "react";
import { api } from "../api/client";
import type { CourseDetail, CourseProperty, EventBrief, NewEvent, RowItem } from "../api/types";
import { takeBackEvent } from "../rules/claims";
import type { ItemAdd, ItemComment } from "../rules/ListItems";
import { applyItem, applyMissingItem, briefOf, itemCommentEvent, itemEvent, itemNoun, itemTarget, missingItemEvent, newDraft,
  takeBackVerdictEvent, withItemComment, withoutItemVerdict } from "../rules/logic";
import type { Role } from "../shell/reviewer";
import { toast } from "../shell/ui";
import { valueKey, type CardValue } from "./logic";

/** A missing item being added on the Records tab: the value (card) it is for, and its pieces so far. */
export type RecordItemAdd = ItemAdd & { key: string };
/** A comment being written on one item: the value (card) it is for, the item and the draft. */
export type RecordItemComment = ItemComment & { key: string };
type SetCourse = Dispatch<SetStateAction<CourseDetail | null>>;
interface Ctx { cat: string; me: string; role: Role | null; setCourse: SetCourse }

/** A list of plain values (not a list of objects, which keeps its one block of lines here). */
export const isPlainList = (v: CardValue): boolean => !!v.items && !v.items.some((it) => it.fields);
export const nounOf = (v: CardValue): string => itemNoun(v.property_label);

/** The Records tab's list work: the item selected, a missing item being added, a comment being written on an item. */
export function useItemWork() {
  const [item, setItem] = useState<number | null>(null);
  const [itemAdd, setItemAdd] = useState<RecordItemAdd | null>(null);
  const [itemComment, setItemComment] = useState<RecordItemComment | null>(null);
  return { item, setItem, itemAdd, setItemAdd, itemComment, setItemComment };
}

type Work = ReturnType<typeof useItemWork>;

export function useRecordLists(c: Ctx, { itemAdd, setItemAdd, itemComment, setItemComment }: Work) {
  const post = usePost(c);
  const startAdd = useCallback((v: CardValue) => { setItemComment(null); setItemAdd({ key: valueKey(v), captures: [] }); },
    [setItemAdd, setItemComment]);
  const startComment = useCallback((v: CardValue, it: RowItem) => {
    setItemAdd(null);
    setItemComment({ key: valueKey(v), valueIndex: it.value_index, draft: newDraft("comment", null, null) });
  }, [setItemAdd, setItemComment]);
  return { saveItem: useSaveItem(c, post), startAdd, saveAdd: useSaveAdd(c, post, itemAdd, setItemAdd), takeBack: useTakeBack(c, post),
    markAll: useMarkAll(c, post), startComment, saveComment: useSaveComment(c, post, itemComment, setItemComment) };
}

type SetItemAdd = Work["setItemAdd"];

/** ✓ or ✕ on one item; the one already lit, pressed again, takes the verdict back. */
function useSaveItem(c: Ctx, post: Post) {
  return useCallback(async (v: CardValue, it: RowItem, verdict: "correct" | "wrong") => {
    const target = itemTarget(v.rule_id, v.occurrence_key, it.value_index);
    if (it.state === verdict && it.verdict) {
      const back = await post(v, takeBackVerdictEvent(c.me, target, it.verdict), (x) => withoutItemVerdict(x, it.value_index));
      if (back) toast(`Taken back · ${nounOf(v)}`);
      return;
    }
    const ok = await post(v, itemEvent(c.me, v.rule_id, v, it.value_index, verdict, it.verdict?.annotation_id ?? null),
      (x, brief) => applyItem(x, it.value_index, brief, c.role));
    if (ok) toast(`${verdict === "correct" ? "Correct" : "Wrong"} · ${nounOf(v)}`);
  }, [c.me, c.role, post]);
}

function useSaveComment(c: Ctx, post: Post, itemComment: RecordItemComment | null, setItemComment: Work["setItemComment"]) {
  return useCallback(async (v: CardValue) => {
    if (!itemComment || itemComment.key !== valueKey(v) || !itemComment.draft.note.trim()) return;
    const i = itemComment.valueIndex;
    const ok = await post(v, itemCommentEvent(c.me, itemTarget(v.rule_id, v.occurrence_key, i), itemComment.draft.note),
      (x, brief) => withItemComment(x, i, brief));
    if (!ok) return;
    setItemComment(null);
    toast("Comment saved");
  }, [c.me, post, itemComment, setItemComment]);
}

/** ✕ on an added item takes the add back. */
function useTakeBack(c: Ctx, post: Post) {
  return useCallback(async (v: CardValue, m: EventBrief) => {
    const ok = await post(v, takeBackEvent(c.me, v.rule_id, v.occurrence_key, m),
      (x) => ({ ...x, missing_items: (x.missing_items ?? []).filter((e) => e.annotation_id !== m.annotation_id) }));
    if (ok) toast(`Removed · ${nounOf(v)}`);
  }, [c.me, post]);
}

type Patch = (x: CourseProperty, brief: EventBrief) => CourseProperty;
type Post = (v: CardValue, ev: NewEvent, patch: Patch) => Promise<boolean>;

/** Posts one event and patches the card's value with it (no refetch); false when it wasn't saved. */
function usePost({ cat, setCourse }: Ctx): Post {
  return useCallback(async (v, ev, patch) => {
    try {
      const r = await api.annotate(cat, ev);
      const brief = briefOf(r.event as Parameters<typeof briefOf>[0]);
      setCourse((d) => d && patchValue(d, v, (x) => patch(x, brief)));
      return true;
    } catch (e) {
      toast(`Not saved: ${e instanceof Error ? e.message : String(e)}`);
      return false;
    }
  }, [cat, setCourse]);
}

function useSaveAdd(c: Ctx, post: Post, itemAdd: RecordItemAdd | null, setItemAdd: SetItemAdd) {
  return useCallback(async (v: CardValue) => {
    if (!itemAdd?.captures.length || itemAdd.key !== valueKey(v)) return;
    const ok = await post(v, missingItemEvent(c.me, v.rule_id, v.occurrence_key, itemAdd.captures), (x, brief) => applyMissingItem(x, brief));
    if (!ok) return;
    setItemAdd(null);
    toast(`Missing ${nounOf(v)} saved`);
  }, [c.me, post, itemAdd, setItemAdd]);
}

/** 1 / 2 on a list's value: every item ✓ or ✕, one event each; an item that already says so is skipped. */
function useMarkAll(c: Ctx, post: Post) {
  return useCallback(async (v: CardValue, verdict: "correct" | "wrong") => {
    let n = 0;
    for (const it of (v.items ?? []).filter((x) => x.state !== verdict)) {
      const ok = await post(v, itemEvent(c.me, v.rule_id, v, it.value_index, verdict, it.verdict?.annotation_id ?? null),
        (x, brief) => applyItem(x, it.value_index, brief, c.role));
      if (!ok) break;
      n++;
    }
    const noun = nounOf(v);
    toast(n ? `${n} ${n === 1 ? noun : `${noun}s`} ${verdict}` : `Every ${noun} is already ${verdict}`);
  }, [c.me, c.role, post]);
}

function patchValue(course: CourseDetail, v: CardValue, f: (x: CourseProperty) => CourseProperty): CourseDetail {
  return { ...course, occurrences: course.occurrences.map((o) => o.occurrence_key !== v.occurrence_key ? o
    : { ...o, properties: o.properties.map((p) => (p.rule_id === v.rule_id ? f(p) : p)) }) };
}
