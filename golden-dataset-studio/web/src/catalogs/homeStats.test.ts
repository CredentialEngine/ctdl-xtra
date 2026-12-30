import { describe, expect, it, vi } from "vitest";
import type { CatalogSummary } from "../api/types";
import { ASK_AGAIN_MS, MAX_IN_FLIGHT, PAGE_SIZE, StatsQueue, type RowStats } from "./homeStats";

const S: CatalogSummary = { columns: {}, coverage: 1, score: null };
const names = (n: number) => Array.from({ length: n }, (_, i) => `c${i}`);
const row = (c: string) => Number(c.slice(1));
const flush = () => new Promise((r) => setTimeout(r, 0));

/** A queue whose requests wait until `answer` is called; `asked` lists them in order. */
function harness(fill = false) {
  const asked: { names: string[]; resolve: () => void; reject: () => void }[] = [];
  const got: Record<string, RowStats> = {};
  const q = new StatsQueue((_cls, ns) => new Promise((resolve, reject) => asked.push({ names: ns,
    resolve: () => resolve(Object.fromEntries(ns.map((n) => [n, S]))), reject: () => reject(new Error("boom")) })),
  (_cls, g) => Object.assign(got, g), fill);
  return { q, asked, got };
}

describe("the home table's stats queue", () => {
  it("asks for pages of PAGE_SIZE, at most MAX_IN_FLIGHT at once, the rows in view first", async () => {
    const { q, asked } = harness();
    q.focus(18, 31);
    q.add("course", names(40), row);
    expect(asked).toHaveLength(MAX_IN_FLIGHT);
    expect(asked.every((a) => a.names.length === PAGE_SIZE)).toBe(true);
    expect(asked.flatMap((a) => a.names)).toEqual(["c18", "c19", "c20", "c21", "c22", "c23", "c24", "c25"]);
    asked[0].resolve();
    await flush();
    expect(asked).toHaveLength(MAX_IN_FLIGHT + 1);  // the next nearest page takes its place
  });

  it("moves on to the rows that scrolled into view; the far ones wait", async () => {
    const { q, asked } = harness();
    q.focus(0, 9);
    q.add("course", names(40), row);  // c0..c7 asked
    q.focus(30, 33);
    asked[0].resolve();
    await flush();
    expect(asked[MAX_IN_FLIGHT].names).toEqual(["c30", "c31"]);
  });

  it("asks only for the rows in the page, unless filling behind", async () => {
    const { q, asked } = harness();
    q.focus(0, 3);
    q.add("course", names(40), row);
    expect(asked.map((a) => a.names[0])).toEqual(["c0", "c2"]);
    const fill = harness(true);
    fill.q.focus(0, 3);
    fill.q.add("course", names(40), row);
    expect(fill.asked.map((a) => a.names[0])).toEqual(["c0", "c2", "c4", "c6"]);
  });

  it("fills the rows on screen top down, every class's, before the overscan", () => {
    const { q, asked } = harness();
    q.add("course", names(12), row);
    q.add("credential", names(12), row);
    expect(asked).toHaveLength(0);  // nothing is on screen yet
    q.focus(0, 11, 4, 7);
    expect(asked.map((a) => a.names[0])).toEqual(["c4", "c4", "c6", "c6"]);
  });

  it("reports a failed page on its rows, and asks again on a retry", async () => {
    const { q, asked, got } = harness();
    q.focus(0, 1);
    q.add("course", names(2), row);
    asked[0].reject();
    await flush();
    expect(got.c0).toEqual({ failed: "boom" });
    q.retry("course", "c1");
    expect(asked).toHaveLength(2);
    asked[1].resolve();
    await flush();
    expect(got.c0).toEqual(S);
  });

  it("stops asking for a dropped class and after close", async () => {
    const { q, asked, got } = harness();
    q.focus(0, 19);
    q.add("course", names(20), row);
    q.drop("course");
    expect(q.has("course")).toBe(false);
    asked[0].resolve();
    await flush();
    expect(asked).toHaveLength(MAX_IN_FLIGHT);
    q.add("credential", names(20), row);
    q.close();
    asked[1].resolve();
    await flush();
    expect(got.c2).toBeUndefined();
  });

  it("keeps a row the server hasn't counted yet loading, and asks for it again", async () => {
    vi.useFakeTimers();
    const got: Record<string, RowStats> = {};
    let calls = 0;
    const q = new StatsQueue((_c, ns) => { calls += 1; const late = calls === 1;
      return Promise.resolve(Object.fromEntries(ns.map((n) => [n, n === "c1" && late ? { ...S, pending: true } : S]))); },
    (_c, g) => Object.assign(got, g));
    q.focus(0, 1);
    q.add("course", names(2), row);
    await vi.advanceTimersByTimeAsync(0);
    expect(Object.keys(got)).toEqual(["c0"]);
    await vi.advanceTimersByTimeAsync(ASK_AGAIN_MS);
    expect(Object.keys(got)).toEqual(["c0", "c1"]);
    expect(calls).toBe(2);
    vi.useRealTimers();
  });
});
