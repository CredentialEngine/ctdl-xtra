# R9. Telemetry baseline for the review inbox (read-only)

Source: the Studio's telemetry (browser and server spans), 2026-11-24 to 2026-12-18 (the earliest data found; a 40-day-old window is empty). Aggregates only. Method: trace searches over 6-hour windows, de-duplicated; `session.id` is the browser session (30 min idle, 12 h max).
Limits: three 6-hour windows hit the 1000-trace search cap (busy days around 12-09, 12-14, 12-16), so the busiest hours are somewhat undercounted. 166 sessions in all.

## 1. What is emitted today

Browser (service `golden-dataset-studio-web`), `web/src/telemetry/`:
- `page_view`: one span per route (`ce.page_view.kind` hard/soft, `url.fragment`, `ce.page_view.id`, `ce.page_view.end_reason`, `ce.page.ready.duration_ms`, `ce.stats.api.*` calls/errors/polls/bytes/duration/slowest, `ce.page.dom_nodes`). Ends when the page's API calls go quiet (500 ms) or after 30 s, or on hide.
- One client span per API call to the Studio's API: named `<ce.action>` for changes (`annotate`, `start_score`, ...) or `<METHOD> <url.template>` for reads; attributes `http.request.method`, `url.full`, `url.path`, `url.template`, `server.address`, `ce.action`, `http.response.status_code`, `http.response.body.size`, `error.type`, `ce.request.aborted`. Reads made while a page loads are children of its `page_view`; changes (POST/DELETE) are traces of their own. Timed polls (`agent-runs/current|queue`) have no span, only `ce.stats.api.polls`.
- Web vitals (FCP, LCP, INP, CLS, TTFB) and `exception` spans from the SDK.
- On every browser span (`whoAndWhere`): `user.id`, `user.roles` (the profile picked on "Who are you?"), `ce.page` (sign-in, catalogs, rules, records, compare, datasets, evals), `ce.page.template`, `ce.catalog`, `ce.class`, `ce.rule.id` (the route's rule; `ce.record.external_identifier` on Records), `ce.page_view.id`, `ce.entry_page` (the page of the browser's first load), `session.id` (SDK), plus build resource attributes. `user.id`, `user.roles`, `session.id`, `ce.page`, `ce.page_view.id` also travel as baggage to the server.

Server (`src/golden_datasets/telemetry.py`): one wide span per request with the baggage copied on, the route's path parameters (`ce.rule.id`, `ce.page.stem`, `ce.record...`, `ce.class`, ...), query parameters (`ce.rule`, `ce.query.*`), storage and process counters, `ce.error.detail`. Route-specific: the rows route sets `ce.rows.total`, `ce.rows.returned`, `ce.rows.missing`; the answer route sets `ce.annotation.type`, `.verdict`, `.target_kind`, `.author_role`, `ce.course.key`, `ce.page.stem`, then `ce.annotation.id`, `ce.golden.published`, `ce.golden.publication`, `ce.score.id`.

Which call is what:
- Loading rows: `GET /api/catalogs/{catalog}/rules/{rule_id}/rows` (agent runs use `.../agent-runs/{run_id}/rows`).
- Answering a row: `POST /api/catalogs/{catalog}/annotations` (client span `annotate`; server span carries the `ce.annotation.*` attributes). Annotations are written to the catalog's log; there is no row id attribute besides `ce.course.key` and `ce.page.stem`.
- The HTML/page view pane: `GET /api/catalogs/{catalog}/pages/{stem}/render` (and `.../source`, `.../overlay`).

Does selecting a row or pressing an answer key emit a span? No span of its own. `?row=` is written with `history.replaceState`, with no hashchange, and `routeNow()` ignores the query, so no route change and no `page_view` is started by the selection itself. Key presses emit nothing; only the resulting `annotate` POST is seen. Side effect found in the data: a `page_view` ends once its reads are quiet, and the next non-poll read (a page render, the annotation list, a rows refetch) while no view is open starts a new implicit `page_view` for the same route, with the current `?row=` in `url.fragment`. So 7283 of 8811 Rules `page_view`s (83%) repeat the route of the previous Rules view in the same session (3047 of them with a different `?row=`, about 51% within 5 s after an answer POST). Page views are therefore a loose signal of activity, not of navigation; "views per session" below overstates visits.

## 2. Baseline

| Measure | Result |
|---|---|
| Sessions / with a Rules view / with at least one answer | 166 / 138 / 42 |
| Rules `page_view`s per session (sessions with any) | median 5.5, mean 63.8, p90 168, max 988 (inflated by implicit views above) |
| Rules `page_view`s, all | 8811 of 10404 views (85%); 79% of them have `?row=` in the URL at view start (6991) |
| Answers (annotate POST, 200) | 2807 in 42 sessions; per session median 31.5, p90 162, max 394 |
| Time between successive answer POSTs, same session (proxy for seconds per row) | gaps up to 10 min (2726 of 2765): median 6.6 s, p25 3.7 s, p90 45.6 s. Up to 2 min: median 6.2 s, p90 27.8 s. Up to 30 min: median 6.7 s, p90 56.3 s. 38% of gaps are under 5 s, 8% under 2 s |
| Sessions that start from a deep link | Hard loads: 319; their `ce.entry_page` is rules for 168 (53%), and 116 of those 168 (69%) carry `?row=` and 133 a rule id. By session, 62 of 166 sessions (37%) have a Rules entry page; of those only 16 carry `?row=` in the first view |
| Rule switches inside a session (consecutive Rules views on a different rule, same catalog) | 45% of sessions with Rules views switch at least once (mean 3.9 per session, median 0) |
| Catalog switches inside a session | 27% of those sessions switch at least once (mean 5.5, median 0) |
| Distinct rules / catalogs per session | median 1 / 1 |
| Consecutive answers that change rule or catalog | 4% |
| Rules page-view ready time | median 0.35 s, p90 1.63 s |

Reading it: most answering happens in long single-rule runs (median 1 rule, 4% rule change between answers), at a median of about 6-7 s a row; the p90 (about 46 s) is the cost of rows that need reading or the page pane. A gap is a ceiling for the row before it, since the reviewer may have looked at other rows first, and it also includes pauses, so treat the median as an upper bound on quick rows, not the work per row.

What can't be established, and why:
- Pasted deep link: `ce.entry_page` says what page the browser loaded first and `url.fragment` whether a `?row=` was present, but there is no referrer or "opened from link" flag, so a pasted link, a bookmark and a refresh are indistinguishable. 69% of Rules entries with a row is an upper bound on pasted links.
- Time per row for rows that were selected but not answered (a skip), and returning to a row: no span for selection.
- Per-session numbers rest on 42 answering sessions across a handful of busy days; one or two long sessions dominate the tail.

## 3. Hand-off for the telemetry workstream

What the inbox would want to answer: time per item; items skipped and later returned to; how often the reviewer opens the page (HTML) view or the panel for an item; whether the order of the list changes speed or answers; where in a list a session stops (abandonment); how many items a session covers.

What can't be answered today: all of the above except the number of answers and the gap between them. There is no event for selecting a row, no notion of a list, no position in it, nothing for opening the page pane (the render GET is a side effect, and is made for rows the reviewer never asked to see), and answers don't carry which row they answered besides `ce.course.key`/`ce.page.stem`. Implicit `page_view`s add noise as shown.

Minimum additions (a suggestion, for the telemetry workstream to decide):
1. A `row_select` span (or span event on the current `page_view`), emitted where `replaceParam("row", ...)` runs, with: `ce.row.key` (the occurrence key, already in the URL), `ce.row.index` (position in the current ordered list), `ce.row.select_method` (click, next key, previous key, deep link, auto-advance after an answer). Time per item = next `row_select` minus this one (or end of session); skips and returns follow from the sequence of keys.
2. `ce.inbox.id` (list id) and `ce.inbox.item` (item key or index) on every span from the browser while a list is active, via `whoAndWhere`, so the existing `annotate` span and the server span (through baggage) say which list an answer belongs to. Add `ce.inbox.order` (the order the reviewer picked) and `ce.inbox.size` on `row_select`, to compare orders.
3. `ce.row.key` on the `annotate` span and on the server annotation span (today only course key and page stem), plus `ce.annotation.answer_key` (how it was answered: key, button) so answers join to `row_select`.
4. A `page_pane_open` event (HTML or source, from the pane toggle, with `ce.row.key`) instead of inferring from the render GET.
5. Make `page_view` stop restarting on any later read: start views only on route change (the `opensUnnamedPage` rule), so Rules views per session mean visits. Add a flag for an entry opened from an inbox link (for example `ce.entry.link=inbox` set when the URL carries the list id) to separate pasted links from refreshes.

None of this needs the question text, annotation comments or reviewer names to be recorded; keys and indexes are enough. Rules-tab telemetry stays unchanged by the inbox work itself.
