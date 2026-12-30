import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CatalogCard, CatalogsSummary, ColumnStatus, ScoreBasis } from "../api/types";

const card = (o: Partial<CatalogCard>): CatalogCard => ({ catalog: "avc", short: "avc", name: "AVC",
  institution: "Antelope Valley College", platform: "", logo: null, pages: 1062, crawl: "2026-10-12T20-59-13Z", ruleset_version: 3,
  rules_total: 14, rules_approved: 1, status: "ready", ...o });
const CARDS = [card({}), card({ catalog: "ualr", short: "ualr", name: "University of Arkansas at Little Rock", ruleset_version: null,
  rules_total: 0, rules_approved: 0, status: "not imported", crawl: "2026-10-18T00-00-00Z" })];
// one column per property, in order; the Required ones first (property-rules spec §4.9)
const COLS = ["codedNotation", "identifier", "Learning Type", "name", "description", "subjectWebpage", "lifeCycleStatusType",
  "inLanguage", "creditValue", "creditValue>minValue", "prerequisite"];
const LABELS: Record<string, string> = { ...Object.fromEntries(COLS.map((c) => [c, c])), "creditValue>minValue": "creditValue → minValue" };
const REQUIRED = COLS.slice(0, 8);
const counts = (match: number, partial: number, wrong: number) => ({ values: match + partial + wrong, match, partial, wrong, missing: 0 });
const col = (status: ColumnStatus, ruleset: number | null, found = 1062) => ({ status, ruleset, human: 14, rule: 0, found });
const TIERS = Object.fromEntries(COLS.map((c, i) => [c, i < 8 ? "required" : c === "prerequisite" ? "phase2" : "phase1"])) as CatalogsSummary["tiers"];
const LP_SUM: CatalogsSummary = { basis: "human", cls: "learningprogram", columns: ["identifier", "name", "Learning Type"],
  labels: { identifier: "identifier", name: "name", "Learning Type": "Learning Type" }, required: ["identifier", "name"],
  tiers: { identifier: "required", name: "required", "Learning Type": "phase1" }, properties: 3, catalogs: {} };
const CRED_SUM: CatalogsSummary = { basis: "human", cls: "credential", columns: ["identifier", "name", "@type"],
  labels: {}, required: [], tiers: { identifier: "required", name: "required", "@type": "required" }, properties: 3, catalogs: {} };
const summary = (basis: ScoreBasis): CatalogsSummary => ({ basis, columns: COLS, labels: LABELS, required: REQUIRED, properties: COLS.length,
  tiers: TIERS,
  catalogs: { avc: {
    coverage: 9,
    columns: {
      codedNotation: col("in review", null), identifier: col("in review", null), "Learning Type": col("in review", null),
      name: col("in review", null), description: col("needs work", null), subjectWebpage: col("in review", null),
      lifeCycleStatusType: col("in review", null), inLanguage: { ...col("published", 3), rule: 1048 },
      creditValue: col("in review", null, 1062),
      "creditValue>minValue": { status: "in review", ruleset: null, human: 0, rule: 0, found: 0, no_rule: true },
    },
    score: basis === "human" ? { id: "sc-0006", golden: "ruleset-v3", output: "2026-10-26T20-36-03Z", output_at: null, values: 56,
      outcomes: { match: 31, partial: 21, wrong: 4, missing: 0 }, implied: ["subjectWebpage", "lifeCycleStatusType", "inLanguage"],
      by_column: { codedNotation: counts(14, 0, 0), identifier: counts(0, 14, 0), name: counts(14, 0, 0), description: counts(3, 7, 4) } } : null,
  } } });
const calls: string[] = [];
const pages: string[] = [];  // the stats pages asked for: "class:a,b"
const failing = new Set<string>();  // catalogs whose page fails
const noted = new Set<string>();  // catalogs whose stats carry the server's own error (e.g. no xtra output to score)
const sumOf = (b: ScoreBasis, cls?: string) => (cls === "learningprogram" ? LP_SUM : cls === "credential" ? CRED_SUM : summary(b));
vi.mock("../api/client", () => ({ api: {
  catalogs: () => Promise.resolve(CARDS),
  catalogsSummaryHead: (b: ScoreBasis, cls: string) => {
    calls.push(`${b}:${cls}`);
    const { catalogs, ...head } = sumOf(b, cls);
    return Promise.resolve({ ...head, names: Object.keys(catalogs) });
  },
  catalogsSummaryPage: (b: ScoreBasis, cls: string, names: string[]) => {
    pages.push(`${cls}:${names.join(",")}`);
    if (names.some((n) => failing.has(n))) return Promise.reject(new Error("500 Internal Server Error"));
    const all = sumOf(b, cls).catalogs;
    return Promise.resolve({ basis: b, cls, catalogs: Object.fromEntries(names.filter((n) => all[n])
      .map((n) => [n, noted.has(n) ? { ...all[n], error: "no xtra output root" } : all[n]])) });
  },
  scoreHistory: () => new Promise(() => {}), propertyStatuses: () => Promise.resolve({}),
} }));
import { setIdentity } from "../shell/reviewer";
import CatalogPicker from "./CatalogPicker";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
window.scrollTo = () => {};  // jsdom has none; the virtual list scrolls to keep rows in place as they are measured
// jsdom lays nothing out: give elements a screen-sized box, so the virtual list shows its rows
Object.defineProperty(HTMLElement.prototype, "offsetHeight", { configurable: true, get: () => 800 });
Object.defineProperty(HTMLElement.prototype, "offsetWidth", { configurable: true, get: () => 1200 });
let host: HTMLDivElement, root: Root;
beforeEach(() => {
  try { localStorage.setItem("studio.loop.hidden", "1"); } catch { /* no storage */ }
  history.replaceState(null, "", "#/");
  calls.length = 0; pages.length = 0; failing.clear(); noted.clear();
  host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host);
});
afterEach(() => { act(() => root.unmount()); host.remove(); document.querySelectorAll("[role=tooltip]").forEach((t) => t.remove()); });

async function render() {
  await act(async () => root.render(<CatalogPicker />));
  const gotIt = [...host.querySelectorAll("button")].find((b) => b.textContent === "Got it");
  if (gotIt) await act(async () => gotIt.click());
}
const button = (t: string) => [...host.querySelectorAll("button")].find((b) => b.textContent === t)!;
const rows = () => [...host.querySelectorAll("tbody tr")];

describe("the catalogs table", () => {
  it("golden dataset: one angled column per property (the labels), Required in bold, a fraction per column, — with no rule, and Coverage", async () => {
    history.replaceState(null, "", "#/?cls=course");
    await render();
    const heads = [...host.querySelectorAll("th.rot")];
    // Required, then Phase 1, then Phase 2 folded into one column
    expect(heads.map((t) => t.textContent)).toEqual([...COLS.slice(0, 10).map((c) => LABELS[c]), "+ 1 Phase 2"]);
    expect(heads.filter((t) => t.classList.contains("req")).map((t) => t.textContent)).toEqual(REQUIRED.map((c) => LABELS[c]));
    expect(host.querySelector(".ctab i.sw")).toBeNull();     // no coloured circles
    const [avc, ualr] = rows();
    expect(avc.querySelector("td.date")!.textContent).toBe("12 Oct 2026");
    expect(avc.querySelector("td.cov")!.textContent).toBe("9 of 11 Course");
    const cellsOf = [...avc.querySelectorAll("td.c")];
    expect(cellsOf).toHaveLength(10);
    expect(cellsOf[9].textContent).toBe("—");   // creditValue → minValue: no rule in this catalog
    expect(avc.querySelector("td.p2c")!.textContent).toBe("0 of 1");  // prerequisite: Phase 2, no rule here
    expect(avc.querySelectorAll("td.c .katex")).toHaveLength(9);
    expect(avc.querySelector("td.c[aria-label='inLanguage: published'] annotation")!.textContent).toBe("\\dfrac{14}{1{,}062}");
    expect(avc.querySelector("td.c[aria-label='name: in review'] annotation")!.textContent).toBe("\\dfrac{14}{1{,}062}");
    expect(avc.querySelector("a.btn")!.textContent).toBe("Open →");
    expect(avc.querySelector("a.btn")!.getAttribute("href")).toBe("#/c/avc/course/rules");
    expect(ualr.textContent).toContain("no rules yet");
    expect(ualr.querySelector("button")!.textContent).toBe("Generate rules");
    expect(ualr.querySelector("button .ico svg")).toBeTruthy();  // the AI sparkle
    // Phase 2 opens on a click
    await act(async () => host.querySelector<HTMLElement>("th.p2")!.click());
    expect([...host.querySelectorAll("th.rot")].map((t) => t.textContent).slice(-1)).toEqual(["prerequisite"]);
    expect(rows()[0].querySelectorAll("td.c")).toHaveLength(11);
    // hovering a fraction says what it is, in words, after a second
    vi.useFakeTimers();
    const pub = rows()[0].querySelector("td.c[aria-label='inLanguage: published'] .evx-tipw")!;
    await act(async () => pub.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })));
    expect(document.querySelector("[role=tooltip]")).toBeNull();
    await act(async () => { vi.advanceTimersByTime(1000); });
    vi.useRealTimers();
    expect(document.querySelector("[role=tooltip]")!.textContent).toBe(
      "14 values an expert reviewed, of 1,062 values the rule found");
  });

  it("puts the ticked classes' columns side by side under a heading each; a catalog without a class's rules says so", async () => {
    await render();
    expect([...host.querySelectorAll("tr.cls-row th[data-class]")].map((t) => t.textContent)).toEqual([
      "Course8 required, 2 more in Phase 1, 1 in Phase 2", "LearningProgram2 required, 1 more in Phase 1, 0 in Phase 2",
      "Credential3 required, 0 more in Phase 1, 0 in Phase 2", "CompetencyFramework8 required, 2 more in Phase 1, 1 in Phase 2"]);
    const avc = rows()[0];
    expect(avc.querySelector("td.nosrc")!.textContent).toBe("No LearningProgram rules yet");
    expect(avc.querySelector("td.nosrc")!.getAttribute("colspan")).toBe("3");
    // the Classes menu: what each class has, and unticking one drops its columns
    await act(async () => host.querySelector<HTMLButtonElement>("[data-testid=classes-menu]")!.click());
    expect([...host.querySelectorAll(".hm-pop .hm-opt")].map((o) => o.textContent)).toEqual([
      "Course11 properties, 1 catalog", "LearningProgram3 properties, 0 catalogs", "Credential3 properties, 0 catalogs",
      "CompetencyFramework11 properties, 1 catalog"]);
    expect(host.querySelector(".hm-foot")!.textContent).toBe("Columns for each ticked class, side by side");
    await act(async () => host.querySelectorAll<HTMLInputElement>(".hm-pop input")[1].click());
    expect(location.hash).toBe("#/?cls=course%2Ccredential%2Ccompetencyframework");
    expect(calls.sort()).toEqual(["human:competencyframework", "human:course", "human:credential", "human:learningprogram"]);
  });

  it("asks for the rows' stats a page at a time, only for the ticked classes with stats, and never the whole class", async () => {
    history.replaceState(null, "", "#/?cls=course");
    await render();
    expect(pages).toEqual(["course:avc"]);  // ualr has no Course stats; the other classes aren't ticked
  });

  it("shows a page that failed on its rows only, with a retry", async () => {
    history.replaceState(null, "", "#/?cls=course");
    failing.add("avc");
    await render();
    const [avc, ualr] = rows();
    expect(avc.querySelector("td.st-err")!.textContent).toBe("Couldn't load these stats Retry");
    expect(avc.querySelector("td.st-err")!.getAttribute("title")).toBe("500 Internal Server Error");
    expect(ualr.textContent).toContain("no rules yet");
    failing.clear();
    await act(async () => avc.querySelector<HTMLButtonElement>(".st-retry")!.click());
    expect(pages).toEqual(["course:avc", "course:avc"]);
    expect(rows()[0].querySelector("td.cov")!.textContent).toBe("9 of 11 Course");
  });

  it("shows a catalog whose stats carry the server's own error as stats, not as a failed load", async () => {
    history.replaceState(null, "", "#/?cls=course");
    noted.add("avc");
    await render();
    expect(host.querySelector("td.st-err")).toBeNull();
    expect(rows()[0].querySelector("td.cov")!.textContent).toBe("9 of 11 Course");
  });

  it("names a catalog that isn't a source of a class", async () => {
    CARDS[0] = { ...CARDS[0], not_sources: ["learningprogram"] };
    await render();
    expect(rows()[0].querySelector("td.nosrc")!.textContent).toBe("Not a LearningProgram source");
    CARDS[0] = { ...CARDS[0], not_sources: [] };
  });

  it("switches to the xtra score view, which keeps the address", async () => {
    await render();
    await act(async () => button("xtra score").click());
    expect(location.hash).toBe("#/?v=score");
    expect(host.querySelector("[data-testid=catalogs-menu]")).not.toBeNull();
  });
});

describe("research catalogs", () => {
  const RESEARCH = card({ catalog: "uark", short: "uark", name: "UARK", institution: "University of Arkansas", engineer_only: true });
  const clearCookie = () => { document.cookie = "studio_research=; path=/; max-age=0"; };
  const asRole = (role: "sme" | "engineer") => setIdentity("Eric", role);
  const toggle = () => host.querySelector<HTMLInputElement>(".rs-toggle input");
  beforeEach(clearCookie);
  afterEach(clearCookie);

  it("shows the toggle to engineers only", async () => {
    asRole("sme");
    await render();
    expect(toggle()).toBeNull();
    act(() => root.unmount()); root = createRoot(host);
    asRole("engineer");
    await render();
    expect(toggle()).not.toBeNull();
    expect(toggle()!.checked).toBe(false);
  });

  it("sets the cookie, asks again and marks the research rows", async () => {
    asRole("engineer");
    await render();
    expect(host.querySelector(".rs-tag")).toBeNull();
    CARDS.push(RESEARCH);
    try {
      const before = calls.length;
      await act(async () => toggle()!.click());
      expect(document.cookie).toContain("studio_research=1");
      expect(calls.length).toBeGreaterThan(before);  // the summaries were asked for again
      expect(host.querySelector(".rs-tag")?.textContent).toBe("research");
      expect(host.querySelector(".rs-tag")?.closest("tr")?.textContent).toContain("University of Arkansas");
      await act(async () => toggle()!.click());
      expect(document.cookie).not.toContain("studio_research=1");
    } finally { CARDS.pop(); }
  });

  it("explains the toggle in a tooltip", async () => {
    asRole("engineer");
    await render();
    await act(async () => { toggle()!.parentElement!.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); toggle()!.dispatchEvent(new FocusEvent("focusin", { bubbles: true })); });
    expect(document.body.textContent).toContain("AI-drafted rules, no human review");
  });
});
