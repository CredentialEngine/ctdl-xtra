import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setIdentity } from "../shell/reviewer";
import type { CourseDetail, NewEvent } from "../api/types";
import type { PagePaneProps } from "../pagepane";
import { parseRoute } from "../shell/router";
import type { CatalogDetail } from "../api/types";

const { course, annotate, pane } = vi.hoisted(() => ({
  course: vi.fn(), annotate: vi.fn(), pane: { props: null as PagePaneProps | null },
}));
vi.mock("../api/client", () => ({ api: { course: (...a: unknown[]) => course(...a), annotate: (...a: unknown[]) => annotate(...a) } }));
vi.mock("../rules/api", () => ({ apiX: {
  courses: () => Promise.resolve([{ record_external_identifier: "GEOG 222", occurrences: 1, line: null }]),
  annotators: () => Promise.resolve({ people: [], waiting: 0, rules: null }),
} }));
vi.mock("../pagepane", () => ({ PagePane: (p: PagePaneProps) => { pane.props = p; return null; } }));
import RecordsTab from "./RecordsTab";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const item = (value_index: number, value: string, extra = {}) => ({ value_index, value, css_path: "html > li", char_start: 0,
  char_end: value.length, state: null, verdict: null, human: false, ...extra });
const COURSE: CourseDetail = { record_external_identifier: "GEOG 222", extraction: "rs-0002", occurrences: [{
  occurrence_key: "p1@html", page_stem: "p1", url: "https://x/p1", page_title: "GEOG 222 - Cartography", locator_rule_id: "locator-course-page",
  css_path: "html", properties: [
    { rule_id: "codedNotation", property_label: "Coded Notation", ctdl_property: "ceterms:codedNotation", value: "GEOG 222", status: "found",
      css_path: "html > p", char_start: 0, char_end: 8, state: null, verdict: null, comments: [] },
    { rule_id: "isNonCredit", property_label: "Is Non-Credit", ctdl_property: "ceterms:isNonCredit", value: null, status: "none",
      css_path: null, char_start: null, char_end: null, state: null, verdict: null, comments: [] },
    { rule_id: "estimatedDuration", property_label: "Estimated Duration", ctdl_property: "ceterms:estimatedDuration",
      value: "Lecture - 87.5\nLab - 35", status: "found", css_path: null, char_start: null, char_end: null, state: null, verdict: null, comments: [],
      items: [item(0, "Lecture - 87.5", { fields: {} }), item(1, "Lab - 35", { fields: {} })], missing_items: [] },
    { rule_id: "competency-text", property_label: "Competency Text", ctdl_property: "ceasn:hasTopChild>ceasn:competencyText",
      value: "Analyze maps\nDraw maps\nRead maps", status: "found", css_path: "html > li", char_start: 0, char_end: 12, state: null,
      verdict: null, comments: [], items: [item(0, "Analyze maps", { generated: { label: "Competency Id", value: "competency-analyze-maps-0" } }),
        item(1, "Draw maps", { state: "correct" }), item(2, "Read maps")],
      missing_items: [] },
  ] }] };

let host: HTMLDivElement, root: Root;
let posted: NewEvent[] = [];
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const competencies = () => host.querySelectorAll(".card")[3];
const click = (el: Element | null | undefined) => act(async () => (el as HTMLElement).click());
const sel = (text: string, at: number) => ({ text, css_path: `html > p:nth-of-type(${at})`, char_start: 0, char_end: text.length,
  prefix: "", suffix: "", doc_start: at * 100, doc_end: at * 100 + text.length });

async function render() {
  await act(async () => {
    root.render(<RecordsTab catalog={{ short: "avc", ruleset_version: 2 } as CatalogDetail} route={parseRoute("#/c/avc/course/records/GEOG%20222")} reload={() => {}} />);
  });
  await flush();
}

beforeEach(() => {
  setIdentity("Jared", "sme");
  posted = [];
  course.mockReset().mockResolvedValue(COURSE);
  annotate.mockReset().mockImplementation((_cat: string, ev: NewEvent) => {
    posted.push(ev);
    return Promise.resolve({ event: { ...ev, annotation_id: `an-${posted.length}`, at: "2026-12-10T12:00:00Z", note: ev.note ?? null,
      expected: ev.expected ?? null, verdict: ev.verdict ?? null } });
  });
  host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host);
});
afterEach(() => { act(() => root.unmount()); host.remove(); });

describe("the Records tab's cards", () => {
  it("shows every property of the course as a card; one with no rule yet says so; a list of objects shows one line per item", async () => {
    await render();
    const cards = [...host.querySelectorAll(".card")];
    expect(cards.map((c) => c.querySelector(".lbl")!.textContent)).toEqual(["Coded Notation", "Is Non-Credit", "Estimated Duration", "Competency Text"]);
    expect(cards[1].querySelector(".tx")!.textContent).toBe("no rule yet");
    expect([...cards[2].querySelectorAll(".item-line")].map((l) => l.textContent)).toEqual(["Lecture - 87.5", "Lab - 35"]);
    expect(cards[2].querySelector(".tx")).toBeNull();
  });
});

describe("a list of plain values on the Records tab (competencies spec §7)", () => {
  it("shows each item on its own line with its own ✓ and ✕, and no ✓ / ✕ for the whole list", async () => {
    await render();
    const lines = [...competencies().querySelectorAll("[data-testid=item]")];
    expect(lines.map((l) => l.querySelector(".item-v")!.textContent)).toEqual(["Analyze maps", "Draw maps", "Read maps"]);
    expect(lines.map((l) => [...l.querySelectorAll(".ibtn")].map((b) => b.classList[1]))).toEqual(Array(3).fill(["ok", "no", "talk"]));
    expect(lines[1].querySelector(".ibtn.ok")!.className).toContain(" on");
    expect(competencies().querySelector(".cb.ok")).toBeNull();
    expect(competencies().querySelector(".cb.no")).toBeNull();
    expect(competencies().querySelector(".add-item")!.textContent).toBe("Add a missing competency");
  });

  it("✕ on an item posts the Rules tab's item verdict and marks that line", async () => {
    await render();
    await click(competencies().querySelector("[aria-label='Wrong Read maps']"));
    expect(posted).toEqual([{ type: "verdict", author: "Jared", verdict: "wrong", supersedes: null,
      target: { kind: "match", rule_id: "competency-text", occurrence_key: "p1@html", item: true, value_index: 2 } }]);
    expect(competencies().querySelectorAll("[data-testid=item]")[2].className).toContain("st-wrong");
  });

  it("adds a missing competency from two pieces of the page, saved as one item in page order, then lists it", async () => {
    await render();
    expect(pane.props!.captureSelection).toBe(false);
    await click(competencies().querySelector(".add-item"));
    expect(pane.props!.captureSelection).toBe(true);
    expect(competencies().querySelector(".add-item-q .save")).toBeNull();  // nothing selected yet
    await act(async () => pane.props!.onSelection!(sel("the legend.", 4)));
    await act(async () => pane.props!.onSelection!(sel("Explain", 3)));
    expect([...competencies().querySelectorAll("[data-testid=add-piece]")].map((q) => q.textContent)).toEqual(["Explain", "the legend."]);
    expect(pane.props!.highlights.filter((h) => h.id.startsWith("capture-")).map((h) => h.text)).toEqual(["Explain", "the legend."]);
    await click(competencies().querySelector(".add-item-q .save"));
    expect(posted[0]).toMatchObject({ type: "verdict", verdict: "missing", target: { kind: "match", rule_id: "competency-text",
      occurrence_key: "p1@html", item: true }, expected: { text: "Explain\nthe legend.", segments: [
        { text: "Explain", polarity: "in" }, { text: "the legend.", polarity: "in" }] } });
    expect(competencies().querySelector("[data-testid=added-item] .item-v")!.textContent).toBe("Explain the legend.");
    expect(pane.props!.captureSelection).toBe(false);
  });

  it("an added item's ✕ takes it back", async () => {
    await render();
    await click(competencies().querySelector(".add-item"));
    await act(async () => pane.props!.onSelection!(sel("Explain maps", 3)));
    await click(competencies().querySelector(".add-item-q .save"));
    await click(competencies().querySelector("[data-testid=added-item] .ibtn.no"));
    expect(posted[1]).toMatchObject({ verdict: "wrong", supersedes: "an-1", target: { item: true, value_index: null } });
    expect(competencies().querySelector("[data-testid=added-item]")).toBeNull();
  });

  it("clicking an item selects it: the page pane scrolls to it and outlines its whole element; Tab steps to the next item", async () => {
    await render();
    await click(competencies().querySelectorAll("[data-testid=item] .item-v")[1]);
    const line = () => [...competencies().querySelectorAll("[data-testid=item]")].findIndex((l) => l.classList.contains("sel"));
    expect(line()).toBe(1);
    const mark = pane.props!.highlights.find((h) => h.id === pane.props!.focusId)!;
    expect(mark.id.endsWith("|1")).toBe(true);
    expect(mark.charStart).toBeUndefined();  // the whole element: the stronger outline
    expect(pane.props!.highlights.filter((h) => h.id.endsWith("|0") || h.id.endsWith("|2")).every((h) => h.charStart === 0)).toBe(true);
    await act(async () => { window.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab" })); });
    expect(line()).toBe(2);
    expect(pane.props!.focusId!.endsWith("|2")).toBe(true);
  });

  it("✕ pressed again takes the verdict back: a comment that supersedes it", async () => {
    await render();
    await click(competencies().querySelector("[aria-label='Wrong Read maps']"));
    await click(competencies().querySelector("[aria-label='Wrong Read maps']"));
    expect(posted[1]).toEqual({ type: "comment", author: "Jared", note: null, supersedes: "an-1",
      target: { kind: "match", rule_id: "competency-text", occurrence_key: "p1@html", item: true, value_index: 2 } });
    expect(competencies().querySelectorAll("[data-testid=item]")[2].className).not.toContain("st-");
    expect(competencies().querySelector("a.xbtn")).not.toBeNull();  // the card stays selected through both saves
    expect(competencies().querySelectorAll("[data-testid=item]")[2].className).toContain("sel");
  });

  it("a comment on one item: the item's comment button opens the comment box, saved on that item", async () => {
    await render();
    await click(competencies().querySelector("[aria-label='Comment on Analyze maps']"));
    const input = competencies().querySelector<HTMLInputElement>(".expand.comment input")!;
    expect(competencies().querySelector(".expand.comment .chk-expert")).toBeNull();  // no question for the institution on an item
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, "Too vague");
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await click(competencies().querySelector(".expand.comment .save"));
    expect(posted[0]).toEqual({ type: "comment", author: "Jared", note: "Too vague",
      target: { kind: "match", rule_id: "competency-text", occurrence_key: "p1@html", item: true, value_index: 0 } });
    expect(competencies().querySelector(".expand.comment")).toBeNull();
    expect(competencies().querySelector("[aria-label='Comment on Analyze maps']")!.className).toContain(" on");
  });

  it("the id generated for an item shows small above its number, the whole id on hover", async () => {
    await render();
    const id = competencies().querySelector("[data-testid=item] .item-id")!;
    expect(id.getAttribute("title")).toBe("Competency Id: competency-analyze-maps-0");
    expect(competencies().querySelectorAll(".item-id")).toHaveLength(1);
  });
});
