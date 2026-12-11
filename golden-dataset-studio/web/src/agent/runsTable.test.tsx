// @vitest-environment jsdom
// Past AI runs as a table: every catalog's runs under a heading per day, narrowed by catalog, property and person.
import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentRun } from "./api";
import { RunsPanel } from "./RunsPanel";
import { byDay, NO_FILTERS, resultOf, RunsTable, type AnyRun, type Filters } from "./RunsTable";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const run = (id: string, at: string, more: Partial<AnyRun> = {}): AnyRun => ({
  run_id: id, catalog: "x", catalog_short: "avc", catalog_name: "AVC", class: "course", scope: { kind: "rules", rules: [] },
  rule_names: { "course-description": "Description" }, started_by: "Jared Diener", created_at: at, updated_at: at, deadline: "",
  state: "finished", sent_at: at, next_try_at: null, k2: { url: "", agent: "", delivery_id: null }, ruleset_before: 1, ruleset_after: 2,
  outcome: "Claude published Description in v2.", ended_at: new Date(Date.parse(at) + 5 * 60000).toISOString(), ended_by: null,
  fallback_reason: null, rulesets_published: [2], ...more,
});
const RUNS: AnyRun[] = [
  run("a", "2026-12-07T17:29:00Z", { catalog_short: "marshall", catalog_name: "Marshall", class: "learningprogram",
    rule_names: { "learningprogram-description": "Description" } }),
  run("b", "2026-12-07T16:12:00Z", { state: "needs_you", to_do_count: 2, started_by: "Eric Riddoch", rulesets_published: [] }),
  run("c", "2026-11-25T19:51:00Z", { rule_names: { "course-credit-value": "Credit Value", "course-a": "A", "course-b": "B",
    "course-c": "C", "course-d": "D", "course-e": "E" }, also_changed: ["course-a"] }),
];

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-07T20:00:00Z"));
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const rows = () => [...host.querySelectorAll(".rt-row[data-run]")].map((r) => r.getAttribute("data-run"));
const pick = (label: string) => [...host.querySelectorAll<HTMLLabelElement>(".rt-pick")].find((l) => l.textContent!.startsWith(label))!
  .querySelector("select")!;
async function choose(label: string, value: string) {
  const s = pick(label);
  await act(async () => { s.value = value; s.dispatchEvent(new Event("change", { bubbles: true })); });
}

function Table({ initial = NO_FILTERS, onOpen = () => {} }: { initial?: Filters; onOpen?: (r: AnyRun) => void }) {
  const [f, setF] = useState(initial);
  return <RunsTable runs={RUNS} filters={f} setFilters={setF} onOpen={onOpen} />;
}

describe("RunsTable", () => {
  it("shows each run's result, catalog and class, properties, who, when and how long, under a heading per day", async () => {
    await act(async () => root.render(<Table />));
    expect([...host.querySelectorAll(".rt-day h4")].map((h) => h.textContent)).toEqual(["Today", "Wed, Nov 25"]);
    const [a, b, c] = host.querySelectorAll(".rt-row[data-run]");
    expect(a.querySelector(".rt-result")!.textContent).toBe("Publishedv2");
    expect(a.querySelector(".rt-cat")!.textContent).toBe("MarshallLearningProgram");
    expect(b.querySelector(".rt-result")!.textContent).toBe("Needs you2 decisions");
    expect(b.querySelector(".rt-who")!.textContent).toBe("Eric Riddoch");
    expect([...b.querySelectorAll(".rt-num")].map((x) => x.textContent)).toEqual([
      new Date("2026-12-07T16:12:00Z").toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }), "5 min"]);
    // six properties: four chips and "+2"; every one in the tooltip; one Claude also changed has its own look
    expect([...c.querySelectorAll(".rt-prop")].map((x) => x.textContent)).toEqual(["Credit Value", "A", "B", "C"]);
    expect(c.querySelector(".rt-more")!.textContent).toBe("+2");
    expect(c.querySelector(".rt-props")!.getAttribute("title")).toBe("Credit Value, A, B, C, D, E");
    expect(c.querySelector(".rt-prop.is-also")!.textContent).toBe("A");
    expect(host.querySelector(".rt-count")!.textContent).toBe("3 runs");
  });

  it("narrows by catalog, property (each class's own) and person, says how many match, and shows every run again", async () => {
    await act(async () => root.render(<Table />));
    const groups = [...pick("Property").querySelectorAll("optgroup")].map((g) => `${g.label}: ${[...g.children].map((o) => o.textContent).join(", ")}`);
    expect(groups).toEqual(["Course: A, B, C, Credit Value, D, Description, E", "LearningProgram: Description"]);
    await choose("Property", "course|Description");
    expect(rows()).toEqual(["b"]);  // not Marshall's LearningProgram Description
    expect(host.querySelector(".rt-count")!.textContent).toBe("1 of 3 runs");
    expect(host.querySelector(".rt-prop.is-match")!.textContent).toBe("Description");
    await choose("Property", "");
    await choose("Catalog", "avc");
    expect(rows()).toEqual(["b", "c"]);
    await choose("Started by", "Eric Riddoch");
    expect(rows()).toEqual(["b"]);
    await choose("Catalog", "marshall");
    expect(host.querySelector(".rt-none")!.textContent).toBe("No AI run matches.");
    await act(async () => host.querySelector<HTMLButtonElement>(".rt-clear")!.click());
    expect(rows()).toEqual(["a", "b", "c"]);
    expect(host.querySelector(".rt-clear")).toBeNull();
  });

  it("puts the property it is narrowed to first", async () => {
    await act(async () => root.render(<Table initial={{ ...NO_FILTERS, prop: "course|E" }} />));
    expect(host.querySelector(".rt-prop")!.textContent).toBe("E");
  });

  it("opens the run a row is", async () => {
    const opened: string[] = [];
    await act(async () => root.render(<Table onOpen={(r) => opened.push(r.run_id)} />));
    await act(async () => host.querySelector<HTMLButtonElement>(".rt-row[data-run=c]")!.click());
    expect(opened).toEqual(["c"]);
  });
});

describe("result words and days", () => {
  it("says how each run ended in a word or two", () => {
    const r = RUNS[0] as AgentRun;
    expect(resultOf({ ...r, state: "cancelled", ended_by: "Seth Alt" })).toEqual(["Cancelled", "by Seth Alt"]);
    expect(resultOf({ ...r, state: "cancelled", ended_by: "Jared Diener" })).toEqual(["Cancelled", null]);
    expect(resultOf({ ...r, state: "finished", rulesets_published: [12, 13] })).toEqual(["Published", "v12, v13"]);
    expect(resultOf({ ...r, state: "finished", rulesets_published: [] })).toEqual(["Finished", null]);
    expect(resultOf({ ...r, state: "failed" })).toEqual(["Didn't finish", null]);
    expect(resultOf({ ...r, state: "timed_out" })).toEqual(["Timed out", null]);
  });

  it("names days Today, Yesterday, then by date, with the year when it isn't this year's", () => {
    const now = new Date(2026, 11, 7, 12);
    const at = (y: number, m: number, d: number) => run(`${y}${m}${d}`, new Date(y, m, d, 9).toISOString());
    expect(byDay([at(2026, 11, 7), at(2026, 11, 6), at(2026, 10, 25), at(2025, 11, 31)], now).map(([d]) => d))
      .toEqual(["Today", "Yesterday", "Wed, Nov 25", "Wed, Dec 31, 2025"]);
  });
});

describe("RunsPanel opened from a rule", () => {
  it("narrows the past runs to that rule on this catalog, and Show every run widens them", async () => {
    vi.stubGlobal("fetch", (url: string) => Promise.resolve(new Response(JSON.stringify(
      url.startsWith("/api/agent-runs/history") ? RUNS : url.startsWith("/api/agent-runs/queue") ? { cap: 2, working: [], waiting: [] }
        : { enabled: true, cap: 2, prompt_users: [] }), { status: 200, headers: { "content-type": "application/json" } })));
    await act(async () => root.render(<RunsPanel catalog="avc" initial={null} rule="course-description" ruleName="Description" onClose={() => {}} />));
    for (let i = 0; i < 4; i++) await act(async () => { await Promise.resolve(); });
    expect(host.querySelector("#runs-h")!.textContent).toBe("AI runs");
    expect(rows()).toEqual(["b"]);
    await act(async () => host.querySelector<HTMLButtonElement>(".rt-clear")!.click());
    expect(rows()).toEqual(["a", "b", "c"]);
  });
});
