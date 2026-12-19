// Research catalogs (manifest `engineer_only`): an engineer's per-browser opt-in to see them. The server reads the
// `studio_research` cookie on every request and, without it, never reads those catalogs (state.py ResearchView).
import { useEffect, useState } from "react";

export const RESEARCH_COOKIE = "studio_research";
const EVENT = "studio-research";

export function researchOn(): boolean {
  return document.cookie.split(";").some((c) => c.trim() === `${RESEARCH_COOKIE}=1`);
}

export function setResearch(on: boolean): void {
  document.cookie = `${RESEARCH_COOKIE}=${on ? "1" : ""}; path=/; SameSite=Lax; max-age=${on ? 365 * 24 * 3600 : 0}`;
  window.dispatchEvent(new Event(EVENT));
}

/** Whether this browser shows research catalogs; changes when the toggle is used. */
export function useResearch(): boolean {
  const [on, setOn] = useState(researchOn);
  useEffect(() => {
    const sync = () => setOn(researchOn());
    window.addEventListener(EVENT, sync);
    return () => window.removeEventListener(EVENT, sync);
  }, []);
  return on;
}
