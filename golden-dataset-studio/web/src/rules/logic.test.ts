import { describe, expect, it } from "vitest";
import type { EventBrief, RuleSummary } from "../api/types";
import {
  ago, fullTime, addCapture, addedItemText, itemNoun, applyEvent, applyItem, applyMissingItem, itemEvent, matchesRule, missingItemEvent, applyReview, approveBlocked, byLabel, canConfirm, comparedLine, defaultAnnotator, filterCountTip, shortWhen, clip, controlOn, expectedOf, historyItems, isSettled, keyAction, missingEvent, newDraft, paneTabs,
  parseMark, pushRecent, rowTarget, unitWord, verdictEvent, whereWord, moveIn, pageGroups, subjectOf, withoutOut,
  isBareWrong, isGeneratedIdList,
} from "./logic";

const ev = (o: Partial<EventBrief>): EventBrief => ({
  annotation_id: "an-1", type: "verdict", verdict: "wrong", author: "Jared", at: "2026-10-21T20:00:00Z", note: null,
  expected: null, rule_version_seen: 1, value_seen: null, ...o,
});
const cap = { text: "This course provides", css_path: "html > body:nth-of-type(1)", char_start: 3, char_end: 23, prefix: "a", suffix: "b" };

describe("wording", () => {
  it("names the rows and where a rule looks", () => {
    expect(unitWord("property", "locator-course-page")).toBe("courses");
    expect(unitWord("property", "locator-program-requirement")).toBe("course lines");
    expect(unitWord("locator", null)).toBe("courses found");
    expect(unitWord("page", null)).toBe("pages");
    expect(whereWord("locator-course-page")).toBe("course pages");
  });
  it("clips long selections at both ends", () => {
    const t = "x".repeat(300);
    expect(clip(t).length).toBeLessThan(260);
    expect(clip("short")).toBe("short");
  });
  it("parses the uncovered-code detail", () => {
    expect(parseMark("'CFE 201' in “CFE 201 fulfils CORE 8 Requirements” is outside every course"))
      .toEqual({ code: "CFE 201", line: "CFE 201 fulfils CORE 8 Requirements" });
  });
  it("says why approve is greyed out", () => {
    expect(approveBlocked({ open_wrong: 0, open_missing: 0 })).toBeNull();
    expect(approveBlocked({ open_wrong: 6, open_missing: 1 })).toMatch(/^Can't approve yet: 7 courses are marked wrong or missing/);
    expect(approveBlocked({ open_wrong: 1, open_missing: 0 })).toMatch(/1 course is/);
    // a property with no rule yet can't be approved, whatever its verdicts say
    expect(approveBlocked({ open_wrong: 0, open_missing: 0, no_rule: true })).toMatch(/^No rule yet/);
  });
});

describe("row state", () => {
  it("fades only verdicts that still apply", () => {
    expect(isSettled("correct")).toBe(true);
    expect(isSettled("question")).toBe(true);
    expect(isSettled("fixed")).toBe(false);
    expect(isSettled("changed-since-correct")).toBe(false);
    expect(isSettled(null)).toBe(false);
    expect(controlOn("still-wrong")).toBe("wrong");
    expect(controlOn("fixed")).toBeNull();
  });
  it("writes the history lines of spec §7.2", () => {
    const fixed = historyItems({ state: "fixed", verdict: ev({ note: "Prerequisite is separate." }), comments: [] });
    expect(fixed[0]).toEqual({ cls: "good", text: "Fixed: Jared marked the previous version wrong; this matches the text he selected." });
    expect(fixed).toHaveLength(1); // the old note isn't repeated on a fixed row
    expect(historyItems({ state: "still-wrong", verdict: ev({}), comments: [] })[0].cls).toBe("bad");
    expect(historyItems({ state: "changed-since-correct", verdict: ev({ verdict: "correct" }), comments: [] })[0].text)
      .toMatch(/^Changed: Jared marked the previous version correct/);
    expect(historyItems({ state: "correct", verdict: ev({ verdict: "correct" }), reattached: true, comments: [] })[0].text)
      .toMatch(/^Re-attached/);
    expect(historyItems({ state: "question", verdict: ev({ verdict: "question" }), comments: [] })[0].text)
      .toBe("Waiting for the institution's answer");
    expect(historyItems({ state: "wrong", verdict: ev({}), comments: [], page_questions: [ev({ verdict: "question" })] })
      .some((h) => h.text === "Question for the institution (no note yet)")).toBe(true);
    const c = historyItems({ state: null, verdict: null, comments: [ev({ type: "comment", verdict: null, note: "hm", author: "Seth" })] });
    expect(c).toEqual([{ cls: "comment", author: "Seth", text: "“hm”", id: expect.any(String) }]);
  });
});

describe("events", () => {
  const t = rowTarget("property", "course-description", { occurrence_key: "p@x", page_stem: "p" });
  it("targets a match, an occurrence or a page", () => {
    expect(t).toEqual({ kind: "match", rule_id: "course-description", occurrence_key: "p@x", page_stem: "p" });
    expect(rowTarget("locator", "loc", { occurrence_key: "p@x", page_stem: "p" }).kind).toBe("occurrence");
    expect(rowTarget("page", "course-page", { occurrence_key: null, page_stem: "p" })).toEqual({ kind: "page", rule_id: "course-page", page_stem: "p" });
  });
  it("a changed verdict supersedes the previous one", () => {
    const e = verdictEvent("Jared", t, ev({ annotation_id: "an-old" }), { verdict: "correct" });
    expect(e).toMatchObject({ type: "verdict", verdict: "correct", supersedes: "an-old", author: "Jared" });
    expect(verdictEvent("Jared", t, null, { verdict: "correct" }).supersedes).toBeNull();
  });
  it("wrong carries the selection as expected; an empty value is wrong + text", () => {
    const d = { ...newDraft("wrong", null, null), captures: [cap], note: " drop it " };
    const e = verdictEvent("Jared", t, null, { draft: d });
    expect(e.verdict).toBe("wrong");
    expect(e.note).toBe("drop it");
    expect(e.expected).toMatchObject({ text: cap.text, css_path: cap.css_path, char_start: 3, char_end: 23,
                                       quote: { prefix: "a", exact: cap.text, suffix: "b" } });
  });
  it("one piece is expected as before; several are joined in page order, each located in segments", () => {
    expect(expectedOf([cap])).not.toHaveProperty("segments");
    expect(expectedOf([])).toBeNull();
    const b = { ...cap, text: " later ", css_path: "html > body > p:nth-of-type(9)", doc_start: 900, doc_end: 907 };
    const a = { ...cap, doc_start: 10, doc_end: 30 };
    const cs = addCapture(addCapture([], b), a);
    expect(cs.map((c) => c.doc_start)).toEqual([10, 900]);
    expect(expectedOf(cs)).toMatchObject({ text: `${cap.text.trim()}\nlater`, css_path: cap.css_path,
      segments: [{ css_path: cap.css_path }, { css_path: b.css_path, text: " later " }] });
    expect(addCapture(cs, { ...b, text: "replaced", doc_start: 905, doc_end: 950 }).map((c) => c.text)).toEqual([cap.text, "replaced"]);
  });
  it("a comment is a comment event, or a question verdict when ticked", () => {
    const d = newDraft("comment", null, null);
    expect(verdictEvent("J", t, ev({}), { draft: { ...d, note: "hi" } })).toMatchObject({ type: "comment", note: "hi" });
    expect(verdictEvent("J", t, ev({ annotation_id: "an-w" }), { draft: { ...d, note: "q?", question: true } }))
      .toMatchObject({ type: "verdict", verdict: "question", supersedes: "an-w", expected: null });
    const edit = newDraft("comment", ev({ verdict: "question", note: "old q" }), "question");
    expect(edit).toMatchObject({ note: "old q", question: true });
  });
  it("missing: a locator's course block or a page", () => {
    expect(missingEvent("J", "locator", "loc", "p", cap, "")).toMatchObject({
      verdict: "missing", target: { kind: "occurrence", rule_id: "loc", occurrence_key: null, page_stem: "p" },
      expected: { text: cap.text }, note: null });
    expect(missingEvent("J", "page", "course-page", "p", null, "why")).toMatchObject({
      verdict: "missing", target: { kind: "page", rule_id: "course-page", page_stem: "p" }, expected: null, note: "why" });
  });
  it("applies a stored event to a row", () => {
    const row = { state: "fixed" as const, verdict: ev({}), comments: [], reattached: true };
    expect(applyEvent(row, ev({ verdict: "correct", annotation_id: "an-2" }))).toMatchObject({ state: "correct", reattached: false });
    expect(applyEvent(row, ev({ type: "comment", verdict: null })).comments).toHaveLength(1);
  });
});

describe("keyboard", () => {
  it("maps the keys of spec §7.2", () => {
    expect(keyAction({ key: "Tab" }, false)).toBe("next");
    expect(keyAction({ key: "Tab", shiftKey: true }, false)).toBe("prev");
    expect(keyAction({ key: "a" }, false)).toBe("correct");
    expect(keyAction({ key: "W" }, false)).toBe("wrong");
    expect(keyAction({ key: "c" }, false)).toBe("comment");
    expect(keyAction({ key: "h" }, false)).toBe("select");
    expect([keyAction({ key: "1" }, false), keyAction({ key: "2" }, false), keyAction({ key: "3" }, false)])
      .toEqual(["correct", "wrong", "comment"]);
    expect(keyAction({ key: "1" }, true)).toBeNull(); // typing a note
    expect(keyAction({ key: "4" }, false)).toBeNull();
    expect(keyAction({ key: "Enter" }, true)).toBe("save");
    expect(keyAction({ key: "Escape" }, true)).toBe("cancel");
    expect(keyAction({ key: "a" }, true)).toBeNull();
    expect(keyAction({ key: "a", metaKey: true }, false)).toBeNull();
  });
});

describe("page tabs", () => {
  const T = (s: string) => ({ stem: s, url: `https://x/${s}`, title: s });
  it("current page, the course's other pages, then recent ones, without repeats", () => {
    expect(paneTabs(T("a"), [T("b"), T("a")], [T("c"), T("b")]).map((t) => t.stem)).toEqual(["a", "b", "c"]);
    expect(paneTabs(null, [], []).length).toBe(0);
  });
  it("keeps the last few pages viewed", () => {
    let r = [T("a"), T("b"), T("c")];
    r = pushRecent(r, T("d"));
    expect(r.map((t) => t.stem)).toEqual(["d", "a", "b"]);
    expect(pushRecent(r, T("b")).map((t) => t.stem)).toEqual(["b", "d", "a"]);
  });
});

describe("human-reviewed and engineer-checked (Evals spec §4.3)", () => {
  it("an expert's ✓ confirms; an engineer's ✓ waits, or leaves an expert's standing; other verdicts clear both", () => {
    const eric = ev({ verdict: "correct", author: "Eric Riddoch" });
    const jared = ev({ verdict: "correct", author: "Jared Diener", annotation_id: "an-2" });
    const waiting = applyReview({}, eric, "engineer");
    expect(waiting).toMatchObject({ engineer_checked: true, checked: eric });
    expect(canConfirm(waiting, "sme")).toBe(true);
    expect(canConfirm(waiting, "engineer")).toBe(false);
    const human = applyReview(waiting, jared, "sme");
    expect(human).toMatchObject({ human_reviewed: true, engineer_checked: false, human: jared, checked: eric });
    expect(applyReview(human, eric, "engineer")).toBe(human);
    expect(applyReview(human, ev({ verdict: "wrong" }), "engineer")).toMatchObject({ human_reviewed: false, engineer_checked: false });
    expect(applyReview(human, ev({ type: "comment", verdict: null }), "engineer")).toBe(human);
  });

  it("names the filter's choices and dates a check", () => {
    expect([null, "nobody", "waiting", "experts", "engineers", "Jared Diener"].map(byLabel))
      .toEqual(["Anyone", "Not annotated yet", "Any engineer · waiting for an expert", "Any subject matter expert", "Any engineer", "Jared Diener"]);
    const now = Date.parse("2026-10-28T12:00:00Z");
    expect(shortWhen("2026-10-28T11:59:30Z", now)).toBe("just now");
    expect(shortWhen("2026-10-21T10:00:00Z", now)).toBe("21 Oct");
  });
});

describe("notes made on a diff (Evals spec §4.2)", () => {
  const now = Date.parse("2026-10-30T12:00:00Z");
  it("say what they were compared with, and when", () => {
    expect(comparedLine({ at: "2026-10-28T18:00:00Z", compared_with: { kind: "extract", score: "sc-0004", value: "x" } }, now))
      .toBe("while comparing with xtra's extract output, 28 Oct");
    expect(comparedLine({ at: "2026-10-28T18:00:00Z", compared_with: { kind: "ruleset", ruleset: 1, value: null } }, now))
      .toBe("while comparing with ruleset v1, 28 Oct");
    expect(comparedLine({ at: "2026-10-28T18:00:00Z", compared_with: null }, now)).toBeUndefined();
  });
  it("show the line on the row's comment and on a wrong verdict", () => {
    const cw = { kind: "extract" as const, score: "sc-0004", value: "x" };
    const items = historyItems({ state: "wrong", comments: [ev({ type: "comment", verdict: null, note: "xtra stops early", compared_with: cw })],
      verdict: ev({ note: "The honors sentence belongs to the program", expected: { text: "Introduces the atom", css_path: null,
        char_start: null, char_end: null }, compared_with: cw }) });
    expect(items.map((h) => [h.cls, !!h.compared])).toEqual([["note", false], ["note", true], ["comment", true]]);
    expect(items[2].compared).toMatch(/^while comparing with xtra's extract output, /);
  });
});

describe("filterCountTip and defaultAnnotator", () => {
  it("says which rows a rule's count is", () => {
    expect(filterCountTip(14, "Jared Diener", null)).toBe("14 rows annotated by Jared Diener");
    expect(filterCountTip(1, "Jared Diener", "correct")).toBe("1 row annotated by Jared Diener (✓ correct)");
    expect(filterCountTip(17, "waiting", null)).toBe("17 rows checked by an engineer, waiting for an expert");
    expect(filterCountTip(9, "experts", "wrong")).toBe("9 rows annotated by a subject matter expert (✕ wrong)");
    expect(filterCountTip(30, "engineers", null)).toBe("30 rows annotated by an engineer");
    expect(filterCountTip(1048, "nobody", null)).toBe("1,048 rows nobody has annotated yet");
  });
  it("defaults to the expert who annotated most", () => {
    expect(defaultAnnotator([{ name: "Eric Riddoch", role: "engineer", values: 300 }, { name: "Cadence Calixto", role: "sme", values: 0 },
      { name: "Jared Diener", role: "sme", values: 112 }])).toBe("Jared Diener");
    expect(defaultAnnotator([])).toBeNull();
  });
});

describe("rule search (property-rules spec §4.8, m4)", () => {
  const rule = (o: Partial<RuleSummary>): RuleSummary => ({
    rule_id: "r", kind: "property", version: 1, title: "Credit Value", subtitle: "creditValue", ctdl_property: "ceterms:creditValue",
    property_label: "Credit Value", locator: "locator-course-page", status: "in review", reviewed: 0, total: 0, open_wrong: 0,
    open_missing: 0, questions: 0, approved_by: null, approved_at: null, comments: 0, parent_label: null, ...o });
  const child = rule({ title: "Credit Unit Min Value", subtitle: "part of Credit Value", ctdl_property: "ceterms:creditValue>schema:minValue",
    parent_label: "Credit Value" });

  it("matches the name, the CTDL term and the parent's name, ignoring case", () => {
    expect(matchesRule(rule({}), "CREDIT")).toBe(true);
    expect(matchesRule(rule({}), "creditvalue")).toBe(true);
    expect(matchesRule(child, "minvalue")).toBe(true);     // the term's leaf
    expect(matchesRule(child, "Credit Value")).toBe(true);  // the parent's name
    expect(matchesRule(rule({ title: "Language", subtitle: "inLanguage", ctdl_property: "ceterms:inLanguage" }), "credit")).toBe(false);
  });
  it("does not match the ceterms: or schema: prefixes", () => {
    expect(matchesRule(rule({ title: "Language", subtitle: "inLanguage", ctdl_property: "ceterms:inLanguage" }), "ceterms")).toBe(false);
  });
  it("an empty query matches every rule", () => {
    expect(matchesRule(child, "  ")).toBe(true);
  });
});

describe("list items (property-rules spec §4.4, m2)", () => {
  const target = { occurrence_key: "med49@div", page_stem: "med49" };
  it("an item's verdict targets that item by its value_index", () => {
    expect(itemEvent("Jared", "estimated-duration", target, 1, "wrong", null)).toEqual({
      type: "verdict", author: "Jared", verdict: "wrong", supersedes: null,
      target: { kind: "match", rule_id: "estimated-duration", occurrence_key: "med49@div", item: true, value_index: 1 } });
  });
  it("a changed item verdict supersedes the one it replaces", () => {
    expect(itemEvent("Jared", "estimated-duration", target, 0, "correct", "an-old").supersedes).toBe("an-old");
  });
  it("a missing item is a missing verdict with the selected text as expected, on the occurrence", () => {
    const ev = missingItemEvent("Jared", "estimated-duration", target.occurrence_key, cap, "");
    expect(ev).toMatchObject({ type: "verdict", verdict: "missing", note: null,
      target: { kind: "match", rule_id: "estimated-duration", occurrence_key: "med49@div", item: true },
      expected: { text: "This course provides", css_path: cap.css_path, char_start: 3, char_end: 23 } });
    expect(ev.target).not.toHaveProperty("value_index");
  });
  it("applies an item's verdict to the row, and a missing item to its list", () => {
    const row = { items: [{ value_index: 0, value: "Lecture - 87.5", css_path: "p", char_start: 0, char_end: 3, state: null, verdict: null, human: false },
                          { value_index: 1, value: "Lab - 35", css_path: "p", char_start: 4, char_end: 6, state: null, verdict: null, human: false }],
                 missing_items: [] as EventBrief[] };
    const brief = ev({ verdict: "correct", author: "Jared" });
    const out = applyItem(row, 1, brief, "sme");
    expect(out.items[1]).toMatchObject({ state: "correct", human: true, verdict: brief });
    expect(out.items[0]).toBe(row.items[0]);
    expect(applyItem(row, 1, brief, "engineer").items[1].human).toBe(false);
    const missing = ev({ verdict: "missing", expected: { text: "Lab - 52.5", css_path: "p", char_start: 0, char_end: 9 } });
    expect(applyMissingItem(row, missing).missing_items).toEqual([missing]);
  });
});

describe("sme-fixes: in / out pieces, anchored comments, course blocks", () => {
  const piece = (text: string, at: number, polarity?: "in" | "out") =>
    ({ ...cap, text, css_path: `html > p:nth-of-type(${at})`, doc_start: at * 100, doc_end: at * 100 + text.length, polarity });

  it("expectedOf: the in pieces joined; out pieces kept as segments with their polarity; only out → the value without them", () => {
    expect(expectedOf([piece("A", 1)])).not.toHaveProperty("segments");  // one piece in the answer: as before
    const e = expectedOf([piece("Head", 1, "out"), piece("Body", 2, "in")])!;
    expect([e.text, e.css_path, e.segments!.map((s) => [s.text, s.polarity])])
      .toEqual(["Body", "html > p:nth-of-type(2)", [["Head", "out"], ["Body", "in"]]]);
    const o = expectedOf([piece("LIMITATION ON ENROLLMENT: x.", 1, "out")], "LIMITATION ON ENROLLMENT: x.\n\nWork Experience Education")!;
    expect([o.text, o.segments!.length]).toEqual(["Work Experience Education", 1]);
    expect(withoutOut("a b c", ["b"])).toBe("a  c");
  });

  it("a comment carries the text it is about (anchor); history numbers pinned comments like their bubbles", () => {
    const d = { ...newDraft("comment", null, null), note: "Entry Condition", anchor: cap };
    expect(verdictEvent("Jared", { kind: "match", rule_id: "r", occurrence_key: "o" }, null, { draft: d })).toEqual({
      type: "comment", author: "Jared", target: { kind: "match", rule_id: "r", occurrence_key: "o" }, note: "Entry Condition",
      anchor: { css_path: cap.css_path, char_start: 3, char_end: 23, text: cap.text } });
    const items = historyItems({ state: null, verdict: null, comments: [
      ev({ type: "comment", note: "plain" }), ev({ type: "comment", note: "pinned", anchor: { ...cap } })] });
    expect(items.map((h) => h.n)).toEqual([undefined, 1]);
  });

  it("pageGroups, subjectOf and moveIn: Tab inside a page, then the next page; Shift+Tab / Esc up; Enter down", () => {
    const gs = pageGroups([{ page_stem: "a" }, { page_stem: "a" }, { page_stem: "a" }, { page_stem: "b" }, { page_stem: "b" }]);
    expect(gs).toEqual([{ stem: "a", start: 0, end: 3 }, { stem: "b", start: 3, end: 5 }]);
    expect([subjectOf(["INTD100", "INTD102"]), subjectOf(["INTD100", "ARCH1"]), subjectOf([null])]).toEqual(["INTD", "", ""]);
    expect(moveIn(gs, 0, "page", "next")).toEqual({ sel: 3, level: "page" });
    expect(moveIn(gs, 3, "page", "prev")).toEqual({ sel: 0, level: "page" });
    expect(moveIn(gs, 0, "page", "down")).toEqual({ sel: 0, level: "course" });
    expect(moveIn(gs, 1, "course", "next")).toEqual({ sel: 2, level: "course" });
    expect(moveIn(gs, 2, "course", "next")).toEqual({ sel: 3, level: "page" });
    expect(moveIn(gs, 1, "course", "prev")).toEqual({ sel: 0, level: "course" });
    expect(moveIn(gs, 0, "course", "prev")).toEqual({ sel: 0, level: "page" });
    expect(moveIn(gs, 4, "course", "up")).toEqual({ sel: 3, level: "page" });
    expect(moveIn(gs, 4, "course", "next")).toEqual({ sel: 4, level: "course" });  // the last course of the last page
  });
});

describe("a report's link to one annotation (?note=)", () => {
  it("history items carry their annotation ids", () => {
    const items = historyItems({ state: "wrong", verdict: { annotation_id: "an-v", type: "verdict", verdict: "wrong", author: "Jared",
      at: "2026-11-04T00:00:00Z", note: "drop it" } as never,
      comments: [{ annotation_id: "an-c", type: "comment", verdict: null, author: "Jared", at: "2026-11-04T00:00:00Z", note: "or keep it" } as never] });
    expect(items.map((h) => h.id)).toEqual(["an-v", "an-c"]);
  });
});

describe("ago and fullTime (one-rule-runs pass 7: no bare clock times)", () => {
  const now = new Date(2026, 10, 5, 18, 40).getTime();  // Nov 5, 2026, 6:40 PM local
  const at = (d: number, h: number, m: number) => new Date(2026, 10, d, h, m).toISOString();
  it("says a time as people say it", () => {
    expect(ago(at(5, 18, 40), now)).toBe("just now");
    expect(ago(at(5, 18, 39), now)).toBe("1 minute ago");
    expect(ago(at(5, 18, 28), now)).toBe("12 minutes ago");
    expect(ago(at(5, 15, 10), now)).toBe("3 hours ago");
    expect(ago(at(4, 9, 0), now)).toBe("yesterday");
    expect(ago(at(1, 9, 0), now)).toBe("4 days ago");
    expect(ago(at(1, 9, 0).replace("2026", "2025"), now)).toBe("Nov 1, 2025");
    expect(ago(at(5, 19, 0), now)).toBe("just now");  // a clock a little ahead
    expect(ago(null, now)).toBe("");
  });
  it("gives the full date and time with the time zone for the tooltip", () => {
    expect(fullTime(at(5, 18, 28))).toMatch(/^Nov 5, 2026, 6:28 PM (GMT|UTC|[A-Z]{2,5})/);
  });
});

describe("a list's items (competencies spec §7)", () => {
  it("names one item after its property", () => {
    expect(["Competency Text", "Estimated Duration", "Subjects", "Learning Activities", "Address"].map(itemNoun))
      .toEqual(["competency", "duration", "subject", "learning activity", "address"]);
  });
  it("an added item's text: its in pieces in page order, joined by a space", () => {
    expect(addedItemText({ text: "One", css_path: "p", char_start: 0, char_end: 3 })).toBe("One");
    expect(addedItemText({ text: "Explain\nthe  legend", css_path: "p", char_start: 0, char_end: 7, segments: [
      { text: "Explain", css_path: "p", char_start: 0, char_end: 7 }, { text: "x", css_path: "p", char_start: 9, char_end: 10, polarity: "out" },
      { text: "the  legend", css_path: "q", char_start: 0, char_end: 11, polarity: "in" }] })).toBe("Explain the legend");
  });
});

describe("competencies feedback: generated id lists and taking a ✕ back", () => {
  it("a list rule reading another rule with generated_id is an id list", () => {
    expect(isGeneratedIdList({ multiple: true, input: { from: "rule", rule: "competency-text" }, transforms: ["generated_id:competency"] })).toBe(true);
    expect(isGeneratedIdList({ multiple: true, input: { from: "rule", rule: "competency-text" }, transforms: ["trim"] })).toBe(false);
    expect(isGeneratedIdList({ multiple: true, transforms: ["generated_id:competency"] })).toBe(false);
    expect(isGeneratedIdList(null)).toBe(false);
  });

  it("only a ✕ with no answer and no reason is taken back by pressing ✕ again", () => {
    const wrong = { annotation_id: "a", type: "verdict", verdict: "wrong", author: "J", at: "t", note: null, expected: null } as EventBrief;
    expect(isBareWrong(wrong)).toBe(true);
    expect(isBareWrong({ ...wrong, expected: { text: "Yes" } } as EventBrief)).toBe(false);
    expect(isBareWrong({ ...wrong, verdict: "correct" } as EventBrief)).toBe(false);
    expect(isBareWrong(null)).toBe(false);
  });
});
