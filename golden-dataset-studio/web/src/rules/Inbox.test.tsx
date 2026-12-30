// The review inbox (docs/qrspi/review-queue/03-spec.md, concept A): the line and its count, the open list, From by
// role with "Mark all from … as read" and its confirm, `[` and `]`, and the hints only while open. Invented data.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setIdentity } from "../shell/reviewer";
import { InboxLine, InboxPanel, withInboxHints } from "./Inbox";
import { historyItems } from "./logic";
import { openInbox, resetInbox, useInbox, type InboxItem, type InboxResponse } from "./inboxStore";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const CAT = "cuesta-curriqunet-com-catalog-iq-27137";
const item = (o: Partial<InboxItem>): InboxItem => ({
  id: "it-1", catalog: CAT, short: "cuesta", catalog_name: "Cuesta College", class: "course", rule_id: "course-description",
  property: "Description", kind: "match", row_key: "page-1@h1", record_id: "BIOL110", page_stem: "page-1", by: "Engineer B",
  by_role: "engineer", from: "engineer", to: "sme", at: "2026-12-18T18:02:11Z", note: "Should a description keep the prerequisite?",
  state: "unread", answer: null, ...o });
const ITEMS = [
  item({ id: "it-1" }),
  item({ id: "it-2", record_id: "ACCT199", property: "Credit Value", by: "Reviewer Bot", by_role: "ai", from: "ai", note: "A range or one value?" }),
  item({ id: "it-3", record_id: "GEOG222", by: "Reviewer Bot", by_role: "ai", from: "ai", state: "answered",
         answer: { state: "answered", by: "SME A", at: "2026-12-18T19:00:00Z", verdict: "correct" } }),
];
const BOX: InboxResponse = { to: "sme", items: ITEMS, to_review: 2, unread: 2, from: { ai: 1, engineer: 1, sme: 0 } };

let host: HTMLDivElement, root: Root, posts: { url: string; body: unknown }[];

beforeEach(() => {
  resetInbox();
  setIdentity("SME A", "sme");
  posts = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") posts.push({ url, body: JSON.parse(String(init.body)) });
    return { ok: true, json: async () => (url.startsWith("/api/inbox?") ? BOX : { marked: 1 }) } as Response;
  }));
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  location.hash = "#/c/cuesta/course/rules";
});

afterEach(() => { act(() => root.unmount()); host.remove(); vi.unstubAllGlobals(); });

async function render(node: React.ReactNode) {
  await act(async () => { root.render(node); });
  await act(async () => { await Promise.resolve(); });
}

function Both() {
  return useInbox().open ? <InboxPanel /> : <InboxLine />;
}

const press = (key: string) => act(() => { window.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true })); });

describe("Inbox", () => {
  it("shows the line with the count still to review, and opens", async () => {
    await render(<Both />);
    const line = host.querySelector<HTMLButtonElement>("[data-testid=inbox-line]")!;
    expect(line.textContent).toContain("Inbox");
    expect(line.querySelector(".ri-count")!.textContent).toBe("2");
    expect(fetch).toHaveBeenCalledWith("/api/inbox?to=sme&person=SME%20A");
    await act(async () => line.click());
    expect(host.querySelector("[data-testid=inbox]")).not.toBeNull();
  });

  it("has no count at zero and nothing without a role", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => ({ ...BOX, items: [], to_review: 0 }) }) as Response));
    await render(<Both />);
    expect(host.querySelector(".ri-count")).toBeNull();
  });

  it("lists To review by catalog, All with the answered ones, and moves with [ and ]", async () => {
    act(() => openInbox(true));
    await render(<Both />);
    expect(host.querySelector(".ri-cat")!.textContent).toBe("Cuesta College");
    expect([...host.querySelectorAll(".ri-row")].map((r) => r.getAttribute("data-item"))).toEqual(["it-1", "it-2"]);
    expect(host.querySelector(".ri-row.unread")).not.toBeNull();
    await act(async () => host.querySelectorAll<HTMLButtonElement>(".ri-seg button")[1].click());
    expect(host.querySelectorAll(".ri-row")).toHaveLength(3);
    expect(host.querySelector(".ri-row.done .ri-st.ok")).not.toBeNull();
    await press("]");
    expect(host.querySelector("[data-testid=inbox-pos]")!.textContent).toBe("1 of 3");
    expect(location.hash).toContain("/rules/course-description?row=BIOL110");
    expect(posts[0]).toEqual({ url: "/api/inbox/reads", body: { items: ["it-1"], kind: "opened", person: "SME A" } });
    await press("]");
    expect(host.querySelector("[data-testid=inbox-pos]")!.textContent).toBe("2 of 3");
    expect(location.hash).toContain("row=ACCT199");
    await press("[");
    expect(host.querySelector("[data-testid=inbox-pos]")!.textContent).toBe("1 of 3");
  });

  it("ignores [ and ] typed in a field", async () => {
    act(() => openInbox(true));
    await render(<><Both /><input id="f" /></>);
    const f = host.querySelector<HTMLInputElement>("#f")!;
    f.focus();
    await act(async () => { f.dispatchEvent(new KeyboardEvent("keydown", { key: "]", bubbles: true })); });
    expect(host.querySelector("[data-testid=inbox-pos]")!.textContent).toBe("- of 2");
  });

  it("filters From by role only, and marks all from AI read after a confirm", async () => {
    act(() => openInbox(true));
    await render(<Both />);
    await act(async () => host.querySelector<HTMLButtonElement>(".ri-from")!.click());
    const labels = [...host.querySelectorAll(".ri-menu button")].map((b) => b.textContent);
    expect(labels).toEqual(["Everyone 2", "AI 1", "Engineers 1", "Mark all from AI as read", "Mark all from engineers as read"]);
    await act(async () => [...host.querySelectorAll<HTMLButtonElement>(".ri-menu button")][3].click());
    expect(host.querySelector(".ri-ask")!.textContent).toContain("Mark 1 item from AI as read?");
    expect(posts).toHaveLength(0);
    await act(async () => host.querySelector<HTMLButtonElement>(".ri-ask-btns .primary")!.click());
    expect(posts[0]).toEqual({ url: "/api/inbox/reads", body: { from: "ai", to: "sme", kind: "read", person: "SME A" } });
    await act(async () => host.querySelector<HTMLButtonElement>(".ri-from")!.click());
    await act(async () => [...host.querySelectorAll<HTMLButtonElement>(".ri-menu button")][2].click());
    expect(host.querySelector(".ri-from b")!.textContent).toBe("Engineers");
    expect([...host.querySelectorAll(".ri-row")].map((r) => r.getAttribute("data-item"))).toEqual(["it-1"]);
  });

  it("adds the [ and ] hints only while open", () => {
    expect(withInboxHints("keys", false)).toBe("keys");
    expect(withInboxHints("keys", true)).not.toBe("keys");
  });

  it("tags the comment that sent the row", () => {
    const c = { annotation_id: "an-1", type: "comment" as const, verdict: null, author: "Engineer B", author_role: "engineer",
      at: "2026-12-18T18:02:11Z", note: "Please check", expected: null, rule_version_seen: 1, value_seen: null, sent_to: "sme" as const };
    const [h] = historyItems({ state: null, verdict: null, comments: [c] });
    expect(h.sentTo).toBe("sme");
  });
});
