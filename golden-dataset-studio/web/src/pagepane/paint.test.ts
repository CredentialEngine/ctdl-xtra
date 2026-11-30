import { afterEach, describe, expect, it, vi } from "vitest";
import { paint, resolveAll, scrollToRect, type Highlight } from "./paint";

function frameWin(innerHeight: number) {
  return { innerHeight, scrollTo: vi.fn() } as unknown as Window & { scrollTo: ReturnType<typeof vi.fn> };
}

describe("scrollToRect", () => {
  it("centres a small target (a value, a selected piece)", () => {
    const w = frameWin(800);
    scrollToRect(w, { left: 0, top: 2000, width: 100, height: 20 });
    expect(w.scrollTo).toHaveBeenCalledWith({ top: 1610, left: 0, behavior: "auto" });
  });

  it("shows the top of a box taller than the view, not its middle", () => {
    const w = frameWin(800);
    scrollToRect(w, { left: 0, top: 600, width: 900, height: 5000 });
    expect(w.scrollTo).toHaveBeenCalledWith({ top: 576, left: 0, behavior: "auto" });
  });

  it("shows the top of a whole record even when it fits", () => {
    const w = frameWin(800);
    scrollToRect(w, { left: 0, top: 300, width: 900, height: 200, alignTop: true });
    expect(w.scrollTo).toHaveBeenCalledWith({ top: 276, left: 0, behavior: "auto" });
  });
});

describe("paint: a whole record's focus starts at the page's title", () => {
  afterEach(() => { vi.restoreAllMocks(); document.body.innerHTML = ""; });

  const at = (top: number, height: number) => ({ left: 0, top, width: 900, height, right: 900, bottom: top + height, x: 0, y: top, toJSON: () => ({}) });

  function page() {
    document.body.innerHTML = "<header><h1>Accounting, BS</h1></header><main><p>Program text</p></main>";
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
      return (this.tagName === "H1" ? at(400, 40) : this.tagName === "MAIN" ? at(500, 6000) : at(0, 0)) as DOMRect;
    });
  }

  it("a record box: from the h1 above it, top-aligned", () => {
    page();
    const hs: Highlight[] = [{ id: "rec", kind: "block", cssPath: "html > body > main", badge: 1, record: true }];
    const f = paint(document, resolveAll(document, hs), "rec");
    expect(f).toMatchObject({ top: 400, height: 6100, alignTop: true });
  });

  it("any other box: its own rect", () => {
    page();
    const hs: Highlight[] = [{ id: "c1", kind: "block", cssPath: "html > body > main", badge: 1 }];
    const f = paint(document, resolveAll(document, hs), "c1");
    expect(f).toEqual({ left: 0, top: 500, width: 900, height: 6000 });
  });
});
