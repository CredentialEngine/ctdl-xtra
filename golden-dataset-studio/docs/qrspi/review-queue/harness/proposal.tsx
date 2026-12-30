// The review inbox proposal, pass 3 (docs/qrspi/review-queue/answers-pass3.md), drawn with the app's own classes
// into the real Rules tab. Invented data: the open item is on the public test catalog; the other catalogs are
// made-up names. Scenes: closed, a (concept A), b (concept B), a-menu (concept A with the From menu open).
import { createRoot } from "react-dom/client";
import { Ico } from "../shell/icons";
import "./proposal.css";

const INBOX = <svg viewBox="0 0 16 16" fill="none"><path d="M2 9.2 3.8 3.4a1 1 0 0 1 1-.7h6.4a1 1 0 0 1 1 .7L14 9.2v3.1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V9.2Z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round"/><path d="M2 9.2h3.4l.9 1.6h3.4l.9-1.6H14" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round"/></svg>;
const CHEV = (d: "l" | "r" | "d") => <svg viewBox="0 0 16 16" fill="none" className={"ri-chev " + d}><path d="M10 3.5 5.5 8l4.5 4.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/></svg>;

type St = "ok" | "no" | "note" | "";
interface Item { cat: string; course: string; prop: string; from: string; ai?: boolean; msg: string; when: string; st: St; unread?: boolean; on?: boolean }
const ITEMS: Item[] = [
  { cat: "Cuesta", course: "GEOG 222", prop: "Coded Notation", from: "Claude", ai: true, msg: "The block prints the full code; the rule kept only the number.", when: "4:10 PM", st: "ok" },
  { cat: "Cuesta", course: "BIOL 110", prop: "Description", from: "Engineer B", msg: "Sending this to SMEs: should a description keep the prerequisite line?", when: "6:02 PM", st: "", on: true },
  { cat: "Cuesta", course: "ACCT 199", prop: "Credit Value", from: "Claude", ai: true, msg: "Unsure: the page prints a range (1.0 - 8.0 Units). Is that one Value, or a Min and a Max?", when: "4:10 PM", st: "", unread: true },
  { cat: "Cuesta", course: "CFE 114", prop: "Description", from: "Claude", ai: true, msg: "The judge's value drops the last sentence; the rule keeps it.", when: "4:10 PM", st: "", unread: true },
  { cat: "Northfield CC", course: "ART 100", prop: "Name", from: "Claude", ai: true, msg: "The rule's value adds the course code to the name.", when: "4:10 PM", st: "no" },
  { cat: "Northfield CC", course: "MUS 105", prop: "Language", from: "Engineer B", msg: "Taught in French, or about French? Please check.", when: "Tue", st: "note" },
  { cat: "Northfield CC", course: "HIST 101", prop: "Credit Value", from: "Engineer B", msg: "The page shows two credit values.", when: "Tue", st: "", unread: true },
  { cat: "Lakeside College", course: "CHEM 101", prop: "Credit Value", from: "Claude", ai: true, msg: "The rule found nothing; the page says 4 units.", when: "4:10 PM", st: "", unread: true },
  { cat: "Lakeside College", course: "HIST 210", prop: "Description", from: "Claude", ai: true, msg: "The rule found nothing; the description is the second paragraph.", when: "4:10 PM", st: "", unread: true },
  { cat: "Lakeside College", course: "BIO 120", prop: "Prerequisite", from: "Engineer B", msg: "Is \"or instructor consent\" part of the prerequisite?", when: "Mon", st: "", unread: true },
];

export function mount(s: string) {
  const col = document.querySelector<HTMLElement>("aside.col")!;
  const list = col.querySelector<HTMLElement>(".rule-list")!;
  const host = document.createElement("div");
  if (s.startsWith("a")) {
    [...list.children].forEach((c) => ((c as HTMLElement).style.display = "none"));
    list.prepend(host);
    createRoot(host).render(<Inbox concept="a" menu={s === "a-menu"} />);
  } else if (s === "b") {
    list.prepend(host);
    createRoot(host).render(<Inbox concept="b" menu={false} />);
  } else {
    list.prepend(host);
    createRoot(host).render(<InboxLine />);
  }
  const hist = document.querySelector<HTMLElement>(".row.on .hist");
  if (hist) { hist.replaceChildren(); createRoot(hist).render(<Comments />); hist.classList.add("ri-hist"); }
  const keys = document.querySelector<HTMLElement>(".keys-hints");
  if (keys && s !== "closed") { const h = document.createElement("span"); keys.appendChild(h); createRoot(h).render(<> <kbd>[</kbd>previous item <kbd>]</kbd>next item</>); }
}

/** Closed: one line at the top of the left column. */
function InboxLine() {
  return (
    <button className="ri-line" title="Rows people and AI runs sent you to review. 16 still to review.">
      <span className="ri-ico">{INBOX}</span><span className="ri-name">Inbox</span>
      <span className="ri-count" aria-label="16 to review">16</span>
      <span className="ri-go">{CHEV("r")}</span>
    </button>);
}

function Inbox({ concept, menu }: { concept: "a" | "b"; menu: boolean }) {
  const cats = [...new Set(ITEMS.map((i) => i.cat))];
  return (
    <section className={"ri-box ri-" + concept}>
      <div className="ri-head">
        <span className="ri-ico">{INBOX}</span><span className="ri-name">Inbox</span>
        <span className="ri-count" aria-label="16 to review">16</span>
        <span className="ri-nav">
          <button className="ri-arrow" title="Previous item ( [ )" aria-label="Previous item">{CHEV("l")}</button>
          <span className="ri-pos">2 of 40</span>
          <button className="ri-arrow" title="Next item to review ( ] )" aria-label="Next item">{CHEV("r")}</button>
        </span>
        <button className="ri-x" title={concept === "a" ? "Close the inbox and show the rules" : "Close the inbox"} aria-label="Close the inbox">×</button>
      </div>
      <div className="ri-tools">
        <button className={"ri-from" + (menu ? " open" : "")} title="Show items from everyone, from people, from AI, or from one sender">
          From: <b>Everyone</b>{CHEV("d")}</button>
        <span className="seg ri-seg"><button>To review</button><button className="on">All</button></span>
        {menu && <FromMenu />}
      </div>
      <div className="ri-list" role="list">
        {cats.map((c) => (
          <div key={c}>
            <div className="ri-cat">{c}</div>
            {ITEMS.filter((i) => i.cat === c).map((i) => <Row key={i.course} i={i} />)}
          </div>))}
      </div>
    </section>);
}

const STATE: Record<St, JSX.Element | null> = {
  ok: <span className="ri-st ok" title="You marked the rule correct"><Ico name="correct" /></span>,
  no: <span className="ri-st no" title="You marked the rule wrong"><Ico name="wrong" /></span>,
  note: <span className="ri-st cm" title="You commented; still to review"><Ico name="bubble" /></span>,
  "": null,
};

function Row({ i }: { i: Item }) {
  const done = i.st === "ok" || i.st === "no";
  return (
    <a role="listitem" className={"ri-row" + (i.on ? " on" : "") + (i.unread ? " unread" : "") + (done ? " done" : "")} href="#">
      <span className="ri-dot" aria-label={i.unread ? "Not opened yet" : undefined} />
      <span className="ri-l1"><span className="ri-course">{i.course}</span><span className="ri-prop">{i.prop}</span>
        <span className="ri-when">{i.when}</span></span>
      <span className="ri-l2"><span className="ri-who">{i.from}{i.ai && <span className="ri-ai">AI</span>}</span>
        <span className="ri-msg">{i.msg}</span>{STATE[i.st]}</span>
    </a>);
}

function FromMenu() {
  return (
    <div className="ri-menu" role="menu">
      <button className="on">Everyone <span>16</span></button>
      <button>People <span>5</span></button>
      <button>AI <span>11</span></button>
      <div className="ri-menu-sep" />
      <button>Engineer B <span>5</span></button>
      <button>Claude <span>11</span></button>
      <div className="ri-menu-sep" />
      <button className="ri-mark">Mark all from AI as read</button>
      <button className="ri-mark">Mark all from Engineer B as read</button>
    </div>);
}

/** The row's comments, one cell each (today they run together on one line). */
function Comments() {
  return (
    <ul className="ri-comments">
      <li><div className="ri-cm-meta"><b>Claude</b><span className="ri-role">AI</span><span className="faint">4:10 PM</span></div>
        <div>The judge's value starts after the prerequisite line; the rule's value keeps it.</div></li>
      <li><div className="ri-cm-meta"><b>Engineer B</b><span className="ri-role">Engineer</span><span className="faint">6:02 PM</span>
        <span className="ri-sent" title="This comment sent the row to the SMEs' inbox">{INBOX}Sent to SMEs</span></div>
        <div>Sending this to SMEs: should a description keep the prerequisite line?</div></li>
    </ul>);
}
