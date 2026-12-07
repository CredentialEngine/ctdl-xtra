# Queue actions: open, watch and cancel any AI run from the queue

Status: built 2026-12-07. The spec below is what was reviewed; "As built" at the end says what changed during the build.

## Why

On 2026-12-07 at 9:21 AM MST the Studio's **AI runs** panel said:

> Working now: 1 of 2 places
> Working: AVC LearningProgram: Program pages. Jared Diener. Started 32 min ago, about 1 min left

The panel was wrong on both counts:

- **Nothing was working.** Claude's only reply in that K2 session, at 8:49:14 AM, was `Login expired · Please run /login`. The Claude process stayed open at that prompt, so K2 kept reporting the session as `live: true, phase: "working"`. The Studio only checks that the session is live, so the run kept holding one of the two places, and it would have kept it until the 90-minute timeout.
- **"About 1 min left" was made up.** The estimate is `max(1, median run length - minutes so far)`. Once a run passes the median (6 min), it says "about 1 min left" for as long as the run lasts.

The panel also gave no way to act on what it showed. Its rows are plain text. To cancel the run you had to know it was on AVC, switch the Studio to AVC and then to LearningProgram, and find Cancel in the run bar. A run on another catalog can't be opened from the panel at all.

## Today (real component, live data from 9:21 AM)

![Today: the AI runs panel](screens/0-today-queue.png)

The rows under "Working now" and "Waiting" can't be clicked. Only the rows under "Past AI runs" can, and only for the catalog that's open.

## Proposal

![Proposal: the queue with links and buttons](screens/1-queue-actions.png)

Each row in **Working now** and **Waiting** gets three things. Nothing else in the panel changes.

| What | Where | What it does |
|---|---|---|
| **Catalog link** | The catalog and class at the start of the row: "AVC LearningProgram" | Opens that catalog and class on the Rules tab, at the run's first rule (`#/c/avc/learningprogram/rules/<rule>`), and closes the panel. Tooltip: "Open AVC LearningProgram on Program pages". |
| **Watch** | Button on the right, with an eye icon in the accent color, on working runs only | Opens the run inside the panel (below), on any catalog. Clicking the row does the same. Tooltip: "Claude's progress notes, the run's facts and the prompt". "Watch" is the word the run bar already uses for this. |
| **Cancel** | Button on the right, with a stop icon (a square in a circle), on working and waiting runs. The icon is grey. On hover, the border, icon and word turn red. | Asks first, naming who started the run: "Cancel Jared Diener's run on AVC LearningProgram: Program pages? Claude is stopped and its place goes to the next run." Then it calls the existing `POST /api/catalogs/{catalog}/agent-runs/{run}/cancel` with that run's class. Anyone can cancel any run, as in the run bar today. |

The status line under each working run now tells the truth:

| Case | Line (today it always says "about N min left") |
|---|---|
| Normal | Eric Riddoch. Started 4 min ago, about 2 min left |
| Past the median | Eric Riddoch. Started 9 min ago, taking longer than most (about 6 min) |
| No note from Claude 5 min after the start (amber, label "No word") | Jared Diener. Started 32 min ago. No word from Claude yet; it may have stopped. |

**The label moves only while Claude is reporting.** A working run's purple "Working" gets the run bar's pulsing dot and a light sweep across the word, every 2 seconds. When Claude hasn't written a note in 5 minutes, the label becomes **No word**, in amber, and holds still. So motion always means Claude is actually reporting, never just that a K2 session is open. With the system's "reduce motion" setting on, the label stays plain purple.

The 5-minute rule already exists: the run bar uses it today (`isSilent` in `RunBar.tsx`) to show "Claude isn't responding". The queue rows will use the same rule.

### The run, opened from the queue

![Proposal: a run opened from the queue](screens/2-run-from-queue.png)

This is the run bar's existing Watch view (facts, progress notes, the prompt), shown inside the AI runs panel with "← AI runs" to go back. Three changes:

- It works for a run on **any** catalog and class. Today the panel can only open runs on the catalog that's open.
- A **Catalog** fact links to the run's catalog and class.
- When Claude hasn't written in 5 minutes, an amber box at the top says so and suggests cancelling the run and starting it again. The foot gets **Cancel run** next to **Past AI runs**.

### The run bar

The run bar is the strip under the top bar. It shows while a run works or waits on the open catalog and class.

**Today** (the real app, 9:21 AM):

![Today: the run bar](screens/3-today-run-bar.png)

- **"No update in 5 minutes" is wrong.** It had been 32 minutes. The 5 minutes is the threshold, not the real gap.
- **It doesn't say which run or whose.** You have to hover to find out.
- **Getting to the queue is unreliable.** "See the queue" appears only when a run is waiting. On this page you can't get to the queue from the bar at all.
- **"Mark as ended" and "Cancel" sit side by side** with no hint of the difference. Both end the run, and the Studio's loop then kills Claude's session.

**Proposal: Claude has gone quiet** (this morning):

![Proposal: the run bar when Claude has gone quiet](screens/4-run-bar-silent.png)

**Proposal: a normal run, with one in line:**

![Proposal: the run bar during a normal run](screens/5-run-bar-working.png)

| Part | Change |
|---|---|
| Sentence | Names the rule in bold and who started the run. The quiet case gives the real gap: "No word since it started 32 min ago". The normal case gives the time left, with the same "taking longer than most" wording as the queue once a run passes the median. |
| **Watch** and **Cancel** | Same icons and look as in the queue. Cancel asks first, the same way. |
| **Mark as ended** | Moves out of the bar into the Watch view only. One way to stop a run in the bar is enough. |
| **AI runs: 2 working, 1 waiting** | New. It's always there while the bar shows, after a thin divider, and opens the queue. It replaces "See the queue", which only showed when a run was waiting. The counts are for every catalog, so you can see the Studio is busy elsewhere before you start a run. |

## Ideas checked and dropped

| Idea | Checked how | Verdict |
|---|---|---|
| Link each run to its K2 session, so people see Claude's terminal | K2's web app needs the K2 owner's login. Neither `/s/<id>` nor `/sessions/<id>` exists (both 404). | Dropped. Jared can't reach it, and there's no page to link to. |
| Show the last lines of Claude's terminal in the Studio | The Studio's K2 key can read `GET …/host-sessions/<id>` and `…/<id>/messages` only. `/transcript`, `/output`, `/screen` and `/events` all return 404. For the stuck run, K2 said `phase: "working"`, with 0 messages. | Dropped for now. It needs a new K2 endpoint, and even K2 couldn't tell that this run was stuck. The Studio's own "no note in 5 min" check is the better signal, and we already have it. |
| Put the actions behind a "⋯" menu on each row | | Dropped. It hides Cancel, the action that was missing, behind an extra click. Two small bordered buttons fit on the row. |
| Show the buttons only on hover | | Dropped. Nobody can find them on a touch screen or at a glance. |
| Show both Cancel and Mark as ended on each row | Both end the run, and the Studio's loop then kills the K2 session. Mark as ended adds a note about what happened. | Cancel only, on the row. Mark as ended stays in the Watch view. |
| Expand the row in place to show the notes | | Dropped. It would copy the Watch view and make the queue long. |

## Changes

**Server** (`agent_runs.py`, `Queue.compute`):

- Each working row gets `last_note_at`: the time of Claude's last note, or `null` if there is none. The cap is 2, so this reads at most 2 runs' notes per poll.
- Rows already carry `catalog`, `class` and `rules`. These build the link and the cancel call, so no other route changes.
- `left_min` becomes `null` once a run passes the median, and the row gets `over_median: true` with `median_min`.

**Web**:

- `RunsPanel.tsx` `QueueSections`: the rows become clickable, with a catalog link, Watch and Cancel. The status line comes from the three cases above.
- `RunDetailView` takes `{catalog, class}` from the queue row, not from the open page (`inClass(cls, () => agentApi2.detail(...))`).
- For a live run, it shows the run bar's `LiveWatch` content: facts, a Catalog link, notes, the amber box and Cancel run.
- `RunBar.tsx`: the sentence names the rule and who started the run, and gives the real gap. Watch and Cancel get icons. Mark as ended leaves the bar for the Watch view. "See the queue" becomes "AI runs: N working, M waiting", shown always. The counts come from the queue the bar already polls.
- Two new icons in `shell/icons.tsx`: `eye` (Watch), `stop` (Cancel) and `queue` (AI runs). Both are 16x16 line icons in the style of the existing set.
- New CSS: about 15 lines (a third grid column for the buttons, the link color, the icon colors, Cancel's red hover, the amber line and box). It's in `harness/proposal.css`.

**Tests** (vitest, `picker.test.tsx`):

- The catalog link's href.
- Cancel posts to the run's own catalog with its class, and asks first.
- Watch opens a run on another catalog.
- The amber line appears 5 minutes after the start with no note.
- A run past the median never says "1 min left".

## Not in this change

- **Ending a run by itself when Claude can't sign in.** When Claude's first reply is `Login expired` or another `authentication_failed`, the Studio could fail the run at once, without waiting 90 minutes. That needs a signal from K2 (`messages` stays at 0 either way) or a check of the transcript on the K2 side. It's worth its own change. The amber line above makes the problem visible within 5 minutes in the meantime.

## How the pictures were made

Each picture is the whole Studio window at 1440x900.

- **The page behind the panel** is the real Studio app, on AVC LearningProgram's Rules tab, with real data. It comes from a local server that reads the live storage. `harness/serve_readonly.py` starts that server with the background loops off and every storage write blocked.
- **The AI-run data** copies the live queue at 9:21 AM MST. This includes the run bar's real "Claude isn't responding" line.
- **"Today"** is the app's own AI runs panel.
- **The proposal pictures** draw the new panel with the Studio's CSS.

To make them again: copy `harness/shots.html` into `web/`, and `harness/main.tsx`, `harness/proposal.tsx` and `harness/proposal.css` into `web/src/shots/`. Run Vite on port 5191 and the read-only server on port 8000, then run `harness/shoot.py`. The harness files aren't part of the app.

## As built

Reviewed with Eric on 2026-12-07. Changes from the spec above:

- **One view of a run.** The run bar's Watch and "Read the report" now open the run in the AI runs panel. There is no separate Watch panel any more. So a run looks the same wherever you open it: the amber warning, "No word" as its state, the Catalog link, Cancel run and Mark as ended.
- **A top bar on the run's view.** A big back arrow goes up to the AI runs. Next to it are "AI runs: 2 working, 1 waiting" (also a link) and the run's title. The circle round the arrow shows only on hover, keyboard focus or press.
- **"AI runs" everywhere.** The panel's title, the footer link on the Rules page and the back link all say "AI runs" with the live counts, so it reads as the queue as well as the history. "Past AI runs" is only the heading over the history. With nothing working or waiting, the panel says so.
- **Cancel is danger red** in the queue rows, the run bar and the run's view.
- **The run bar's Cancel names the catalog,** as the queue's does: "Cancel your run on WVU Course: Subject Webpage?"

![As built: Watch from the run bar opens the run in the AI runs panel](screens/6-built-run-view.png)

![As built: the queue, Cancel in red](screens/7-built-queue.png)

![As built: the circle round the back arrow on hover](screens/8-built-arrow-hover.png)

### How it was tested

`e2e/` runs the real Studio against real catalog data without writing to the shared storage:

- `overlay.py` patches the Studio's Azure storage so reads come from Azure and every write lands in a local folder. The Azure SDK's own write calls are blocked too.
- `fake_k2.py` stands in for K2 and logs every spawn and kill.
- `serve.py` starts the Studio on that overlay with only the AI-run loop.
- `scenario.py` sets up the queue: a run quiet for 32 minutes, a run with a note from Claude, and a run waiting.
- `ui.py` drives the app in Chromium through every action (36 checks), including that each Cancel killed the right K2 session and the next run started.
