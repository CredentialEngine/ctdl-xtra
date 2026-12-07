// The proposal (docs/qrspi/queue-actions/03-spec.md), drawn with the app's own classes: what the AI runs panel would show.
import "./proposal.css";

// two new icons for icons.tsx: an eye (Watch) and a stop square in a circle (Cancel)
const EYE = <svg viewBox="0 0 16 16" fill="none"><path d="M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8s-2.4 4.5-6.5 4.5S1.5 8 1.5 8Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"/><circle cx="8" cy="8" r="2" stroke="currentColor" strokeWidth="1.5"/></svg>;
const STOP = <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6.3" stroke="currentColor" strokeWidth="1.5"/><rect x="5.6" y="5.6" width="4.8" height="4.8" rx="1" fill="currentColor"/></svg>;

interface Row {
  state: string; cls: string; cat: string; klass: string; href: string; rules: string; mine?: boolean;
  meta: string; warn?: boolean;
}
const WORKING: Row[] = [
  { state: "No word", cls: "s-quiet", cat: "AVC", klass: "LearningProgram", href: "#/c/avc/learningprogram/rules/learningprogram-page",
    rules: "Program pages", meta: "Jared Diener. Started 32 min ago. No word from Claude yet; it may have stopped.", warn: true },
  { state: "Working", cls: "s-running", cat: "WVU", klass: "Course", href: "#/c/wvu/course/rules/course-credit-value",
    rules: "Credit Value", mine: true, meta: "Eric Riddoch. Started 4 min ago, about 2 min left" },
];
const WAITING: Row[] = [
  { state: "1st in line", cls: "s-waiting", cat: "Marshall", klass: "Course", href: "#/c/marshall/course/rules/course-description",
    rules: "Description", meta: "Seth Alt. Starts in about 2 min" },
];

export function Proposal({ scene }: { scene: string }) {
  return (
    <div className="ac-back">
      <aside className="run-watch runs-panel" role="dialog">
        {scene === "run" ? <RunView /> : <QueueView hover={scene === "hover"} />}
      </aside>
    </div>
  );
}

function Head({ title, back }: { title: string; back?: boolean }) {
  return (
    <div className="ac-head">
      <h2>{back ? <button className="linkish runs-back">← {title}</button> : title}</h2>
      <button className="ac-x" aria-label="Close">×</button>
    </div>
  );
}

function QueueView({ hover }: { hover: boolean }) {
  return <>
    <Head title="AI runs" />
    <div className="runs-detail">
      <section className="runs-sec">
        <h3>Working now: 2 of 2 places</h3>
        <ol className="runs-list">{WORKING.map((r, i) => <QRow key={i} r={r} hover={hover && i === 0} />)}</ol>
      </section>
      <section className="runs-sec">
        <h3>Waiting</h3>
        <ol className="runs-list">{WAITING.map((r, i) => <QRow key={i} r={r} hover={false} />)}</ol>
        <p className="faint">Estimates use the last 10 runs, which took 6 min each (median). Two runs work at a time.</p>
      </section>
      <section className="runs-sec">
        <h3>Past AI runs</h3>
        <ol className="runs-list">
          <li><button className="runs-item"><span className="runs-state s-finished">Finished</span>
            <span className="runs-what">Credit Value now reads the units column</span>
            <span className="runs-meta faint">Dec 7, 9:12 AM by Eric Riddoch, ran 2 min</span></button></li>
          <li><button className="runs-item"><span className="runs-state s-cancelled">Cancelled</span>
            <span className="runs-what">Improving Description</span>
            <span className="runs-meta faint">Dec 7, 8:42 AM by Jared Diener, ran 2 min</span></button></li>
        </ol>
      </section>
    </div>
  </>;
}

function QRow({ r, hover }: { r: Row; hover: boolean }) {
  return (
    <li>
      <div className={`runs-item q-item${hover ? " is-hover" : ""}`} title="Open this run: Claude's progress notes and the prompt">
        <span className={`runs-state ${r.cls}`}>{r.cls === "s-running"
          ? <span className="q-live" title="Claude wrote a note in the last 5 minutes"><span className="run-pulse" aria-hidden="true" /><span className="q-shimmer">Working</span></span>
          : r.state}</span>
        <span className="runs-what">
          <a className="q-cat" href={r.href} title={`Open ${r.cat} ${r.klass} on ${r.rules}`}>{r.cat} {r.klass}</a>: {r.rules}{r.mine ? " (yours)" : ""}
        </span>
        <span className={`runs-meta ${r.warn ? "q-warn" : "faint"}`}>{r.meta}</span>
        <span className="q-acts">
          {r.cls !== "s-waiting" && <button className="btn q-watch" title="Claude's progress notes, the run's facts and the prompt">{EYE}Watch</button>}
          <button className="btn q-cancel" title={`Cancel ${r.mine ? "your" : `${r.meta.split(".")[0]}'s`} run: Claude is stopped and its place goes to the next run`}>{STOP}Cancel</button>
        </span>
      </div>
    </li>
  );
}

function RunView() {
  return <>
    <Head title="AI runs" back />
    <div className="runs-detail">
      <div className="q-lead">
        <span className="q-warn-ico" aria-hidden="true">!</span>
        <span>No word from Claude since it started 32 min ago. It may have stopped. Cancel it, then start it again.</span>
      </div>
      <dl className="run-facts">
        <dt>State</dt><dd>Working</dd>
        <dt>Catalog</dt><dd><a className="q-cat" href="#/c/avc/learningprogram/rules/learningprogram-page">AVC LearningProgram</a></dd>
        <dt>Rules to improve</dt><dd>Program pages</dd>
        <dt>Started</dt><dd>by Jared Diener, 32 min ago (8:49 AM)</dd>
        <dt>Runs on</dt><dd>the Remote AI rule generator</dd>
        <dt>Run id</dt><dd className="mono faint">20261207T154912Z-a1c3</dd>
      </dl>
      <section className="runs-sec">
        <h3>Progress notes</h3>
        <ol className="run-notes">
          <li className="rn-studio"><time>8:49:12</time><span>Started by Jared Diener</span></li>
          <li className="rn-studio"><time>8:49:13</time><span>Sent to K2 (golden-rules)</span></li>
          <li className="faint rn-wait">Claude reports as it goes; this updates every few seconds.</li>
        </ol>
      </section>
      <section className="runs-sec"><button className="linkish">Show the prompt Claude was given</button></section>
    </div>
    <div className="ac-foot">
      <button className="linkish q-foot-left">Past AI runs</button>
      <button className="btn q-cancel">{STOP}Cancel run</button>
    </div>
  </>;
}

// the run bar under the top bar: same icons and words as the queue, and a way to the queue that is always there
const SIGNAL = <svg viewBox="0 0 16 16" fill="none"><path d="M8 2.2 14.3 13H1.7L8 2.2Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"/><path d="M8 6.5v3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/><circle cx="8" cy="11.2" r=".8" fill="currentColor"/></svg>;
const QUEUE = <svg viewBox="0 0 16 16" fill="none"><path d="M5.5 4h8M5.5 8h8M5.5 12h8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/><circle cx="2.6" cy="4" r="1" fill="currentColor"/><circle cx="2.6" cy="8" r="1" fill="currentColor"/><circle cx="2.6" cy="12" r="1" fill="currentColor"/></svg>;

export function ProposedBar({ scene }: { scene: string }) {
  const silent = scene === "bar-silent";
  return (
    <div className={`run-bar ${silent ? "is-silent" : "is-live"}`} role="status">
      {silent ? <span className="ico">{SIGNAL}</span> : <span className="run-pulse" aria-hidden="true" />}
      <span className="run-text">{silent
        ? <>Claude isn't responding on <b>Program pages</b>, Jared Diener's run. No word since it started 32 min ago; it may have stopped.</>
        : <>Claude is working on <b>Program pages</b> for Jared Diener, about 2 min left. Your run on <b>Name</b> is 1st in line.</>}</span>
      <span className="run-actions q-bar-acts">
        <button className="btn q-watch" title="Claude's progress notes, the run's facts and the prompt">{EYE}Watch</button>
        <button className="btn q-cancel" title="Cancel Jared Diener's run: Claude is stopped and its place goes to the next run">{STOP}Cancel</button>
        <span className="q-sep" aria-hidden="true" />
        <button className="btn q-queue" title="Every AI run working now or in line, on every catalog">{QUEUE}{silent ? "AI runs: 1 of 2 working" : "AI runs: 2 working, 1 waiting"}</button>
      </span>
    </div>
  );
}
