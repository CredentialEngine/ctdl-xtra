import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Highlight } from "./paint";
import { createPainter, RESCROLL_MS, useRepaint, type RepaintInput } from "./repaint";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const value = (cssPath = "html > body > p"): Highlight => ({ id: "value", kind: "value", cssPath, charStart: 0, charEnd: 4, text: "4 cr" });

function Repaint(p: RepaintInput & { schedule: (scroll: boolean) => void }) {
  useRepaint(p, p.schedule);
  return null;
}

function mount() {
  const box = document.createElement("div");
  const root = createRoot(box);
  const schedule = vi.fn();
  const render = (p: Partial<RepaintInput>) => act(() => root.render(
    <Repaint highlights={[value()]} focusId="value" loaded layout={[1, 1000]} schedule={schedule} {...p} />));
  return { schedule, render, unmount: () => act(() => root.unmount()) };
}

describe("useRepaint: scroll once per target", () => {
  it("does nothing on a re-render with equal highlights (a new array of the same marks)", () => {
    const m = mount();
    m.render({});
    expect(m.schedule.mock.calls.filter(([s]) => s)).toHaveLength(1);
    m.schedule.mockClear();
    m.render({ highlights: [value()] });
    m.render({ highlights: [value()], layout: [1, 1000] });
    expect(m.schedule).not.toHaveBeenCalled();
    m.unmount();
  });

  it("only repaints when the marks change but the focus stays (a box turns green)", () => {
    const m = mount();
    m.render({});
    m.schedule.mockClear();
    m.render({ highlights: [value(), { id: "b", kind: "block", cssPath: "main", state: "ok" }] });
    expect(m.schedule.mock.calls).toEqual([[false]]);
    m.unmount();
  });

  it("scrolls again for a new focus target, a moved focus, or a page that loads", () => {
    const m = mount();
    m.render({ loaded: false });
    expect(m.schedule).not.toHaveBeenCalled();
    m.render({});
    expect(m.schedule).toHaveBeenCalledWith(true);
    m.schedule.mockClear();
    m.render({ highlights: [value("html > body > div")] });
    expect(m.schedule).toHaveBeenCalledWith(true);
    m.schedule.mockClear();
    m.render({ highlights: [value("html > body > div")], focusId: null });
    expect(m.schedule).toHaveBeenCalledWith(true);  // no target: paints, scrolls nowhere
    m.unmount();
  });

  it("repaints without scrolling when the view moves the marks (zoom, pane width)", () => {
    const m = mount();
    m.render({});
    m.schedule.mockClear();
    m.render({ layout: [1.25, 1000] });
    expect(m.schedule.mock.calls).toEqual([[false]]);
    m.unmount();
  });
});

describe("createPainter: late re-scrolls", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it("re-applies the scroll while the page settles, then lets go", () => {
    const apply = vi.fn();
    const p = createPainter(apply);
    p.schedule(true);
    vi.advanceTimersByTime(RESCROLL_MS[RESCROLL_MS.length - 1]);
    expect(apply.mock.calls).toEqual([[true], [true], [true], [true]]);
    apply.mockClear();
    p.schedule(false);  // a later repaint
    vi.runAllTimers();
    expect(apply.mock.calls.every(([s]) => s === false)).toBe(true);
  });

  it("stops scrolling once the reader scrolls", () => {
    const apply = vi.fn();
    const p = createPainter(apply);
    p.schedule(true);
    vi.advanceTimersByTime(RESCROLL_MS[0]);
    p.release();
    apply.mockClear();
    vi.runAllTimers();
    expect(apply.mock.calls).toEqual([[false], [false]]);  // still repaints (positions settle), never scrolls
    p.schedule(false);
    vi.runAllTimers();
    expect(apply.mock.calls.every(([s]) => s === false)).toBe(true);
  });

  it("a repaint during a scroll keeps the scroll going", () => {
    const apply = vi.fn();
    const p = createPainter(apply);
    p.schedule(true);
    p.schedule(false);
    expect(apply.mock.calls).toEqual([[true], [true]]);
    p.dispose();
  });
});
