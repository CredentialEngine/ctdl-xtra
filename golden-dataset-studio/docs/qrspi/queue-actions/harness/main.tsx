// Screenshot harness for docs/qrspi/queue-actions (not part of the app). The real Studio app runs against a read-only
// local server; only the AI-run endpoints answer with the queue as it was on 2026-12-07 09:21 MST.
// ?s=today opens the real AI runs panel over the page; ?s=queue and ?s=run draw the proposal over the same page.
import { createRoot } from "react-dom/client";
import App from "../App";
import { initTheme } from "../shell/theme";
import { setIdentity } from "../shell/reviewer";
import { openRuns } from "../agent/api";
import { Proposal, ProposedBar } from "./proposal";

const NOW = "2026-12-07T16:21:00Z";
const QUEUE = {
  cap: 2, median_min: 6, from_runs: 10, note: "Estimates use the last 10 runs, which took 6 min each (median). Two runs work at a time.",
  working: [{ run: "20261207T154912Z-a1c3", catalog: "avc", catalog_name: "AVC", class: "learningprogram", rules: ["learningprogram-page"],
    rule_names: ["Program pages"], started_by: "Jared Diener", since: "2026-12-07T15:49:13Z", minutes_so_far: 32, left_min: 1 }],
  waiting: [],
};
const LIVE = { run_id: "20261207T154912Z-a1c3", catalog: "avc-elumenapp-com-catalog-2026-27-welcome", catalog_short: "avc",
  class: "learningprogram", scope: { kind: "rules", rules: ["learningprogram-page"] }, rule_names: { "learningprogram-page": "Program pages" },
  started_by: "Jared Diener", created_at: "2026-12-07T15:49:12Z", updated_at: "2026-12-07T15:49:13Z", deadline: "2026-12-07T17:19:13Z",
  state: "running", sent_at: "2026-12-07T15:49:13Z", next_try_at: null, k2: { url: "", agent: "", delivery_id: null },
  ruleset_before: 3, ruleset_after: null, outcome: null, ended_at: null, ended_by: null, fallback_reason: null,
  notes: [{ at: "2026-12-07T15:49:12Z", kind: "studio", text: "Started by Jared Diener", by: "the Studio" },
          { at: "2026-12-07T15:49:13Z", kind: "studio", text: "Sent to K2 (golden-rules)", by: "the Studio" }],
  queue: { place: null, start_in_min: null, left_min: 1, minutes_so_far: 32 } };
const PAST = [
  { ...LIVE, run_id: "20261207T161213Z-ff9a", class: "learningprogram", scope: { kind: "rules", rules: ["learningprogram-name"] }, rule_names: { "learningprogram-name": "Name" },
    started_by: "Eric Riddoch", created_at: "2026-12-07T16:12:13Z", state: "finished", outcome: "Name now skips the page's breadcrumb",
    ended_at: "2026-12-07T16:14:40Z", ended_by: "agent", ruleset_before: 2, ruleset_after: 3 },
  { ...LIVE, run_id: "20261207T154201Z-6c11", scope: { kind: "rules", rules: ["learningprogram-description"] }, rule_names: { "learningprogram-description": "Description" },
    created_at: "2026-12-07T15:42:01Z", state: "cancelled", ended_at: "2026-12-07T15:44:30Z", ended_by: "Jared Diener" },
];

const json = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } }));
const real = window.fetch.bind(window);
window.fetch = ((input: RequestInfo | URL, init?: RequestInit) => {
  const url = String(input instanceof Request ? input.url : input);
  if (url.includes("/api/agent-runs/config")) return json({ enabled: true, off_reason: null, agent_name: "Remote AI rule generator", k2_url: null, agent: null, minutes: 90, prompt_users: [], cap: 2 });
  if (url.includes("/agent-runs/current")) {
    const lp = url.includes("class=learningprogram");
    return json({ run: lp ? LIVE : null, last: null, notes: lp ? LIVE.notes : [], since: 2, now: NOW, runs: lp ? [LIVE] : [], recent: {} });
  }
  if (url.includes("/api/agent-runs/queue")) return json(QUEUE);
  if (url.includes("/agent-runs?")) return json(url.includes("class=learningprogram") ? PAST : []);
  if (url.includes("/api/telemetry")) return json({});
  return real(input, init);
}) as typeof fetch;

// freeze the clock at 09:21 MST so "32 min ago" and the run bar match the live Studio that morning
const T = Date.parse(NOW);
const RealDate = Date;
class FrozenDate extends RealDate {
  constructor(...a: unknown[]) { super(...((a.length ? a : [T]) as [number])); }
  static now() { return T; }
}
(window as unknown as { Date: DateConstructor }).Date = FrozenDate as unknown as DateConstructor;

const s = new URLSearchParams(location.search).get("s") ?? "today";
try { localStorage.setItem("studio.tour.seen", "1"); } catch { /* */ }
setIdentity("Eric Riddoch", "engineer");
initTheme();
createRoot(document.getElementById("root")!).render(<App />);
setTimeout(() => {
  if (s === "today") { openRuns(); return; }
  if (s === "bar-today") return;
  if (s.startsWith("bar-")) {  // the proposed run bar, in place of the real one
    const real = document.querySelector<HTMLElement>(".run-bar")!;
    const host = document.createElement("div");
    host.style.display = "contents";
    real.before(host);
    real.style.display = "none";
    createRoot(host).render(<ProposedBar scene={s} />);
    return;
  }
  const host = document.createElement("div");
  document.body.appendChild(host);
  createRoot(host).render(<Proposal scene={s} />);
}, 6000);
