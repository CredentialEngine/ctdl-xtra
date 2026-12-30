# Home table lazy loading: measurements

How the home page's catalogs table loads (research catalogs on: 130 rows, 97 of them research):

- **Rows** come right away from `GET /api/catalogs`: name, logo, Open button, pages date.
- **Columns** come from `GET /api/catalogs-summary/head?class=..`, one small request per class. It reads the manifest and the annotation logs, never an extraction.
- **Stats** come from `GET /api/catalogs-summary?class=..&catalogs=a,b`, 2 catalogs per request with at most 4 requests in flight, and only for the rows in the page (the ones on screen plus 8 rows of overscan). The rows on screen go first, from the top down, across every ticked class.
- **Server bound:** a single `CATALOG_SLOTS` semaphore (8, `HOME_WORKERS`) caps how many catalogs are worked out at once, across all requests. That includes the whole-class call, which still serves the Evals tab and the warmer.

Setup: the local Studio root, a test server with no warmers (every first visit is cold), headless Chromium at 1440x900, all 5 classes ticked (the default). Times are in ms from navigation unless marked.

## Picking the page size (API only, Course, research on, cold)

Each config ran against a freshly started server. "First 20" is the time until the first 20 rows have their stats.

| catalogs/request | in flight | head | first page | first 20 | all 114 | slowest request |
|---|---|---|---|---|---|---|
| (whole class, before) | 1 | - | 73.1 s | 73.1 s | 73.1 s | 73.1 s |
| 1 | 8 | 0.70 s | 0.73 s | 6.4 s | 74.4 s | 11.4 s |
| **2** | **4** | 0.78 s | 1.16 s | 6.8 s | 74.8 s | 10.4 s |
| 4 | 4 | 0.73 s | 2.11 s | 6.5 s | 74.4 s | 16.3 s |
| 8 | 2 | 0.71 s | 2.74 s | 8.7 s | 74.4 s | 13.1 s |

- **Total time doesn't change.** The server's 8 slots bound it whatever the page size.
- **Small pages win.** They return the first rows sooner and stop one slow catalog from holding up its neighbours.
- **Chosen: 2 x 4.** That fills exactly the 8 slots and leaves 2 of the browser's 6 connections for logos and other calls. 1 x 8 would take all 6 connections.
- **Warm:** the whole-class call takes 12 ms.
- **Memory:** a cold whole-class Course call peaked at 4.35 GB RSS.

## Paint: separate requests vs merged vs before

- **new:** this change. Row shell and stats come from separate requests.
- **merged:** a throwaway build in which a row shows nothing until its stats arrive, as if the icon and Open-button data came back inside the stats response.
- **before:** the previous build, which waits for every ticked class's whole-class summary.

Columns:

- **FCP / LCP:** first and largest contentful paint, from the browser.
- **row:** the first catalog row painted.
- **stat:** the first stats cell painted.
- **screen:** every row on screen has its stats.
- **RSS:** the server's peak memory over the cold run and the warm run.

| variant | research | run | FCP | LCP | row | stat | screen | peak RSS |
|---|---|---|---|---|---|---|---|---|
| new | off | cold | 156 | 504 | 494 | 853 | 7 768 | 1.46 GB |
| new | off | warm | 116 | 148 | 136 | 153 | 208 | |
| new | on | cold | 180 | 1 760 | 1 751 | 2 096 | 11 946 | 2.11 GB |
| new | on | warm | 192 | 320 | 308 | 317 | 365 | |
| merged | off | cold | 200 | 560 | 1 990 | 1 990 | 7 552 | 1.45 GB |
| merged | off | warm | 120 | 196 | 208 | 208 | 273 | |
| merged | on | cold | 152 | 1 720 | 1 713* | 3 056 | 8 087 | 2.11 GB |
| merged | on | warm | 132 | 240 | 233 | 250 | 278 | |
| before | off | cold | 176 | 71 616 | 71 511 | 71 511 | 71 511 | 3.75 GB |
| before | off | warm | 164 | 340 | 236 | 236 | 236 | |
| before | on | cold | not run (memory; the API-only number above is 73 s for Course alone) | | | | | |

\* With research on, the first rows have no stats in some classes, so the merged build can paint them without waiting. The first row with stats came at 3 056 ms.

What the numbers show:

- **Merging costs paint time.** It doesn't move FCP. LCP moves little, because the largest element is the heading text, not a row. But the first row painted moves from about 0.5 s to about 2.0 s cold (research off), and rows show in a scattered order. So the requests stay **separate** (the default).
- **Rows show fast, research on.** They paint once `/api/catalogs` answers, which takes about 1.7 s on a freshly started server and 0.3 s warm.
- **The table no longer waits for everything.** Before, it painted nothing for 71.5 s cold. Now it paints rows in 0.5 s, the first stats in 0.85 s, and the whole screen in 8-12 s. Peak memory dropped from 3.75 GB to 1.5-2.1 GB, because only the rows in the page are worked out.
- **Order bias:** the variants ran in the order new, merged, before. The OS file cache warms across runs, so the later variants' cold "screen" times are flattered. The merged build's row delay shows despite that.

## Filling behind the view: off

The first build went on to fetch every row's stats in the background, nearest first, once the rows on screen were done. After a cold visit, that kept the server's 8 slots busy for minutes. Because of Python's GIL, every other request slowed down too: the next page load's FCP went from 116 ms to 1 832 ms.

So only the rows in the page are asked for now. Rows far off screen are fetched when they scroll near. `FILL_BEHIND` in `web/src/catalogs/homeStats.ts` turns background filling back on.

The table has no sort or filter on a stat today. If one is added, it should turn `FILL_BEHIND` on and sort or filter only once every row's stats are in. Until then, a sort would order only the rows loaded so far.

A request that has already been sent is left to finish when its rows scroll away: the server works it out anyway and caches it. A request still waiting in line just waits until its rows come back.
