// When the page pane paints and when it scrolls. It scrolls once per target (a page loads, another row, another focus),
// then lets go: a re-render with equal highlights does nothing, and the reader's own scroll stops the late re-scrolls.
import { useEffect, useMemo } from "react";
import type { Highlight } from "./paint";

/** Re-apply while web fonts and late CSS settle (positions move). */
export const RESCROLL_MS = [250, 700, 1400];

export interface Painter {
  /** Paint now and again at RESCROLL_MS; `scroll` also brings the focus into view, until the reader scrolls. */
  schedule(scroll: boolean): void;
  /** The reader scrolled: the pending re-applies paint without scrolling. */
  release(): void;
  dispose(): void;
}

export function createPainter(apply: (scroll: boolean) => void): Painter {
  const st = { timers: [] as ReturnType<typeof setTimeout>[], armed: false };  // armed: a scroll is under way
  const stop = () => { st.timers.forEach((t) => clearTimeout(t)); st.timers = []; };
  return {
    schedule(scroll) {
      stop();
      if (scroll) st.armed = true;
      apply(st.armed);
      st.timers = RESCROLL_MS.map((ms, i) => setTimeout(() => reapply(st, apply, i === RESCROLL_MS.length - 1), ms));
    },
    release() { st.armed = false; },
    dispose() { stop(); st.armed = false; },
  };
}

/** One late re-apply: it keeps the focus in view while a scroll is under way; the last one ends the scroll. */
function reapply(st: { armed: boolean }, apply: (scroll: boolean) => void, last: boolean): void {
  apply(st.armed);
  if (last) st.armed = false;
}

/** The same object while its content is the same, so a rebuilt but equal array changes nothing downstream. */
export function useSame<T>(value: T): T {
  const key = JSON.stringify(value);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  return useMemo(() => value, [key]);
}

/** What the pane scrolls to: the focus id and where its highlight is. */
export function focusKey(highlights: Highlight[], focusId?: string | null): string {
  const h = focusId ? highlights.find((x) => x.id === focusId) : undefined;
  return JSON.stringify(h ? [h.id, h.cssPath, h.charStart, h.charEnd, h.text] : null);
}

export interface RepaintInput {
  highlights: Highlight[];
  focusId?: string | null;
  loaded: boolean;
  /** Anything that moves the highlights without changing them: zoom, layout width, pane width. */
  layout: unknown[];
}

/** Scrolls when the page loads or the focus target changes; only repaints when the highlights or the layout change. */
export function useRepaint({ highlights, focusId, loaded, layout }: RepaintInput, schedule: (scroll: boolean) => void): void {
  const same = useSame(highlights);
  const target = focusKey(same, focusId);
  const layoutKey = JSON.stringify(layout);
  useEffect(() => {
    if (loaded) schedule(true);
  }, [loaded, target, schedule]);
  useEffect(() => {
    if (loaded) schedule(false);  // keeps a scroll under way going, starts none
  }, [same, layoutKey, loaded, schedule]);
}
