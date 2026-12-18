# xtra-cli

Command-line ETL for public college catalog pages used by Credential Engine xTRA.

The layout follows **ceops**: Click commands live at `src/xtra/<noun>/<verb>.py`, tests at `tests/xtra/<noun>/test_<verb>.py`, and reusable storage code lives in `src/common/`. There is no pack folder and no zip of a run. Each run is identified by an ISO8601 UTC timestamp `yyyy-MM-ddTHH:mm:ssZ`.

This CLI does not invent CTIDs and does not publish to the Credential Registry.

> **Architecture and ETL pipeline:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) —
> how the five stages (crawl → discover → extract → transform → score) fit together,
> with flow charts, the storage layout, the data contracts between stages, and what
> lives in `src/common/` versus `src/lib/`. Read that first if you are new to the repo;
> this README is the operator's reference for the flags.

## Install

Python 3.10+. From this directory:

```bash
python3 -m pip install -e ".[dev]"
python3 -m playwright install chromium
```

Azure Blob (production or Azurite) needs the extra:

```bash
python3 -m pip install -e ".[dev,azure]"
```

`--with-crawl4ai` is a separate extra, kept out of the default install
because it pulls a large dependency tree:

```bash
python3 -m pip install -e ".[crawl4ai]"
```

Azurite (local Azure Blob emulator), same as ceops:

```bash
export AZURE_STORAGE_CONNECTION_STRING="UseDevelopmentStorage=true"
```

## Windows

PowerShell, from the repo root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".\xtra-cli[dev]"
python -m playwright install chromium

xtra --version
xtra environment set dev --data-uri .\xtra-cache
xtra catalog crawl --with-playwright --url https://catalog.brookdalecc.edu --limit 5 --min-interval-in-seconds 10
```

If activation is blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
first. In `cmd.exe` the activate line is `.\.venv\Scripts\activate.bat`.

Environment variables are set per shell:

```powershell
$env:AZURE_STORAGE_CONNECTION_STRING = "UseDevelopmentStorage=true"
$env:XTRA_ENV = "test"
$env:XTRA_CONFIG_DIR = "C:\ci\xtra-config"
$env:LOG_LEVEL = "DEBUG"
```

In `cmd.exe` use `set NAME=value`, and `setx NAME value` to persist across sessions.

One Windows difference to expect:

- **The config file is not permission protected.** `save_config` calls `chmod(0o600)`,
  which on Windows only toggles the read-only bit. `%USERPROFILE%\.xtra\config.json`
  holds no secret, only the name of the variable that does, but do not treat its
  permissions as equivalent to POSIX.

Local paths work in both forms: `.\xtra-cache`, `C:\xtra-cache`, or
`file:///C:/xtra-cache`.

## Environments

An xTRA environment names *where a run is written*: the storage container and the variable holding its secret. Same verbs as `ceops environment`:

```bash
xtra environment list
xtra environment set prod --data-uri azure://https://ACCOUNT.blob.core.windows.net/xtra
xtra environment show
```

`set` saves the active environment to `~/.xtra/config.json` (`XTRA_CONFIG_DIR` relocates it for CI and containers). Only the *name* of the secret variable is stored; the connection string itself never touches disk. Running `set` again for the environment that is already active keeps its saved `--data-uri` and `--connection-string-env` unless you pass new ones.

`dev` is the only environment with a built-in container (Azurite at `127.0.0.1:10000`). `test`, `sandbox`, and `prod` ship blank on purpose so nobody guesses a real account name; give each one a `--data-uri` once.

Once an environment is active, the ETL commands no longer need URIs:

```bash
export AZURE_STORAGE_CONNECTION_STRING="DefaultEndpointsProtocol=https;AccountName=...;AccountKey=..."
xtra catalog crawl --with-playwright --url https://catalog.brookdalecc.edu --limit 5
```

To run one command elsewhere without changing the active environment, pass `--env` (or set `XTRA_ENV`):

```bash
xtra catalog crawl --with-playwright --env sandbox --url https://catalog.brookdalecc.edu --limit 5
XTRA_ENV=test xtra catalog extract ceterms:name --catalog-id brookdalecc --run-id 2026-09-14T18:12:00Z
```

Resolution order for every run, highest first:

| Source | Storage URI | Azure secret |
| --- | --- | --- |
| Command flag | `--target-uri` / `--source-uri` | `--azure-storage-connection-string` |
| `--env NAME` or `XTRA_ENV` | that environment's data URI | that environment's secret variable |
| Active environment | saved data URI | saved secret variable |

An explicit URI always wins, so `--target-uri ./xtra-cache` keeps working with no environment configured at all. When nothing resolves, the command fails with the exact `xtra environment set` line to run.

Per-environment secrets in one shell, without repeated exports:

```bash
xtra environment set prod \
  --data-uri azure://https://ACCOUNT.blob.core.windows.net/xtra \
  --connection-string-env CE_PROD_STORAGE
export CE_PROD_STORAGE="DefaultEndpointsProtocol=https;AccountName=...;AccountKey=..."
```

Scoring reads the baseline it compares against from its own container. The
scorer does not care whether the baseline is verified. Save it per environment
the same way, with `--baseline-uri` (or pass `--baseline-uri` or
`XTRA_BASELINE_URI` on the command). By default it uses the same connection
string as the data URI; pass `--baseline-azure-storage-connection-string` when
the baseline lives in a different storage account:

```bash
xtra environment set test \
  --baseline-uri azure://https://ACCOUNT.blob.core.windows.net/xtra-golden-sets-verified
```

## Commands

Filesystem path matches invocation, the same way ceops does (`ceops elasticsearch graphs create` → `src/ceops/elasticsearch/graphs/create.py`):

```text
xtra environment set    -> src/xtra/environment.py
xtra catalog crawl      -> src/xtra/catalog/crawl.py
xtra catalog crawl status -> src/xtra/catalog/crawl_status.py
xtra catalog crawl summary -> src/xtra/catalog/crawl_summary.py
  --with-playwright     -> src/implementations/crawl_browser.py
  --with-crawl4ai       -> src/implementations/crawl_crawl4ai.py
  --with-firecrawl      -> src/implementations/crawl_firecrawl.py
xtra catalog discover   -> src/xtra/catalog/discover.py
xtra catalog extract PROPERTY -> src/xtra/catalog/extract.py
  ceterms:name          -> src/implementations/extract/ceterms/ceterms_name.py
xtra catalog transform CLASS -> src/xtra/catalog/transform.py
  reads, groups, writes     -> src/implementations/transform_run.py
  ceterms:Course            -> src/implementations/transform_course.py
xtra score extraction match -> src/xtra/score/extraction/match.py
  exact, then partial       -> src/implementations/score_extraction_match.py
  reads an extraction run   -> src/implementations/score_extraction_transform.py
```

### Crawl

The crawler downloads and saves. It renders a page, writes the HTML and a
metadata meta, follows links, and stops when nothing in scope is left or
`--limit` is reached. It does not detect a CMS family, name an institution,
pick a template, or normalize text. Those are jobs for discovery and
extraction, which read what the crawler saved.

```bash
xtra catalog crawl --with-playwright \
  --url https://catalog.brookdalecc.edu \
  --target-uri azure://https://ACCOUNT.blob.core.windows.net/xtra-golden-sets \
  --limit 40 \
  --concurrency-limit 1 \
  --min-interval-in-seconds 180 \
  --max-interval-in-seconds 3600
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--url` | required | The catalog URL the crawl starts from. |
| `--run-id` | now | UTC run id, `yyyy-MM-ddTHH:mm:ssZ` or `yyyy-MM-ddTHH-mm-ssZ`. A run id is used once. |
| `--from-run-id` | none | An earlier run to continue from. The pages it saved are copied instead of fetched. See [Continuing a run](#continuing-a-run). |
| `--limit` | none | Stop after this many pages are saved in the run, copied pages included. |
| `--concurrency-limit` | `1` | Workers, each with its own browser and its own pacing clock. Only `1` for now. |
| `--min-interval-in-seconds` | `180` | Smallest gap between one worker's GETs, and the first retry wait. At least `10`. |
| `--max-interval-in-seconds` | `3600` | Cap on the exponential backoff between retries. |
| `--max-retries` | `5` | Retries after the first attempt, for network errors, timeouts, HTTP 429, HTTP 5xx, and bot-challenge pages that were not waited out. |
| `--max-consecutive-failures` | `20` | Stop the run after this many blocking failures in a row. See [Failures](#failures). |
| `--scope-prefix` | directory of `--url` | Keep only URLs whose path starts with this URL's path. |
| `--include-regex` | none | Repeatable. A followed URL is kept only when it matches one of these. |
| `--exclude-regex` | none | Repeatable. A followed URL is dropped when it matches one of these. |
| `--seed-urls-file` | none | Extra start URLs, one per line, for pages no link reaches. |
| `--browser` | `chromium` | With `--with-playwright`: `chromium`, which comes with Playwright, or `chrome`, Google Chrome as installed. See [Which browser](#which-browser). |
| `--keep-browser-open` | off | With `--with-playwright`, keep each worker's browser open for the whole run instead of closing it between pages. See [The browser between pages](#the-browser-between-pages). |

A crawl is a rare, one-time job, so the defaults are slow on purpose: one
page every three minutes or a little more, one worker. Getting it wrong
means doing it again.

No wait is exact. Every gap between GETs and every retry wait adds a random
0 to 25 percent on top of what it would otherwise be, so a site never sees
requests on a fixed beat. The random addition never takes a wait past
`--max-interval-in-seconds`.

#### Which strategy to pick

Three backends fetch pages. Everything else about a crawl is identical
whichever one runs: the frontier, the scope rules, robots.txt, the retry
ladder, the pacing, the page records, the log lines, and everything discovery
reads afterwards. A strategy only decides how one URL becomes one saved page.

| Flag | Key needed | Install | Pick it when |
| --- | --- | --- | --- |
| `--with-playwright` | no | included | The default. A browser we drive ourselves, with nothing between us and the page. |
| `--with-crawl4ai` | no | optional extra | A site blocks the plain browser, or the pages need clicking through before the HTML is worth taking. |
| `--with-firecrawl` | yes | included | Neither of the above can run, or the site needs a residential exit. Costs money per page. |

`--with-ai-agent` and `--with-third-party` stay registered and fail closed
with a message naming the three that work.

**Start with `--with-playwright`.** It is the default because it has the
fewest moving parts and no dependency beyond the browser. Reach for another
only when it fails, and say so in the run notes when you do.

`crawl.json` records `strategy`, `pages_saved` and `total_bytes`, so two
small runs into two run ids settle any argument about which one is getting
more of a given catalog. It also records `strategy_version`, read from the
installed packages rather than written down anywhere, `strategy_settings`,
what the backend was handed, and `strategy_notes`, the places where a
backend honours one of those settings only approximately. Every saved page
carries its `strategy` in the meta, so one page can be traced back to the
backend that fetched it.

```bash
xtra catalog crawl --with-playwright --url "$CATALOG" --run-id "$A" --limit 5 --target-uri "$TARGET"
xtra catalog crawl --with-crawl4ai   --url "$CATALOG" --run-id "$B" --limit 5 --target-uri "$TARGET"
```

On the catalog tested here the two agreed to within half a percent of bytes,
which is the expected result when a site is not fighting back. The difference
only shows up when one is.

#### The browser between pages

`--keep-browser-open` keeps one browser per worker for the whole run, as
earlier versions did. Try it on a site that challenges every fresh browser.
`crawl.json` records which was used as `strategy_settings.between_pages`.
A browser that cannot be opened again stops the run the same way one that
cannot start at all does.

#### Which browser

`--with-playwright` starts Playwright's own Chromium unless `--browser
chrome` asks for Google Chrome as installed on the machine. Chromium needs
no install beyond `playwright install chromium`.  `crawl.json` records the choice as `strategy_settings.browser_channel`.


#### Crawl4AI

An open-source crawler, Apache 2.0, no key and no bill. It drives a browser
the way the playwright strategy does, but brings stealth handling and hooks
for running JavaScript on the page before the HTML is taken. That last part
is the reason it is here: a catalog that hides its course list behind a Next
button cannot be reached by fetching alone, and no amount of better rendering
changes that.

```bash
python -m pip install -e ".[crawl4ai]"
xtra catalog crawl --with-crawl4ai --url "$CATALOG" --target-uri "$TARGET" --limit 5
```

It is an optional extra on purpose. The package pulls about 75 dependencies,
among them LLM clients, scientific computing libraries, and a second
Playwright fork. None of that belongs in a default install of a deterministic
ETL tool, and nothing in this repository calls a model. Installing the extra
is a deliberate act; the import is deferred until a crawl actually asks for
the strategy, and a clear error names the install command if it is missing.

Its own cache is always bypassed. The crawl decides what it already has from
storage, and a cached hit would report a status and a latency that never
happened on this run.

#### Firecrawl

```bash
export FIRECRAWL_API_KEY="fc-..."
xtra catalog crawl --with-firecrawl --url "$CATALOG" --target-uri "$TARGET" --limit 5
```

The key comes from `--firecrawl-api-key` or `FIRECRAWL_API_KEY` and is sent
in one header. It is never logged and never written to `crawl.json`.
`--firecrawl-api-url` points at a self-hosted instance, which is the way to
use Firecrawl without a key at all.

Only the HTTP shape is implemented, with no SDK, so this adds no dependency.
Two things to know before reaching for it: every crawled URL goes to a third
party, and it renders the same page a browser would, so it does not reach
content that sits behind pagination or a button.

A rejected key is not retried. Six retries a page on a bad key would spend a
whole crawl's budget before anyone noticed, so only HTTP 429 and 5xx from the
service are waited out.

#### What stays in scope

A URL is kept only when **all** of these hold:

- the scheme is `http` or `https`
- the host is the host of `--url`
- the path starts with the `--scope-prefix` path. Without that flag the
  prefix is the directory of `--url`, so
  `https://catalog.example.edu/courses/index.html` crawls
  `https://catalog.example.edu/courses/` and nothing above it
- it matches at least one `--include-regex`, when any are given
- it matches no `--exclude-regex`
- `robots.txt` allows it for user-agent `*`
- the extension is not one a browser would download rather than render:
  `pdf doc docx xls xlsx ppt pptx zip jpg jpeg png gif svg webp ico css js
  xml mp3 mp4`

`http` and `https` are the same site for both scope and duplicate detection.
Two URLs are the same page when the lowercased host, the path, and the query
match; the fragment is dropped. The URL a redirect actually lands on is
remembered too, so a redirect chain is not walked twice.

Links come from the `href` of `a`, `area`, and `link rel=next` in the
rendered HTML.

A response that is not `text/html` or `application/xhtml+xml`, and a
navigation that starts a download, are skipped with reason `non_html`. A
redirect that lands off the site is skipped with reason
`redirect_out_of_scope`.

The frontier starts from `--url`, then the same-host URLs in `/sitemap.xml`
and in any `Sitemap:` line of `robots.txt`, then every line of
`--seed-urls-file`, then the links found on the pages themselves in document
order. That order is recorded as `frontier_order` in `crawl.json`. The
sitemap is the site's own index of its content pages, so a limited run
reaches real content first and a full run ends up with the same pages either
way. A run started with `--from-run-id` builds its queue the same way, so
sitemap URLs do not wait behind a section the earlier run queued.

Sitemap index files and `.gz` sitemaps are followed. `robots.txt` is fetched
with `httpx2` and the shared browser user agent; a 4xx means the site
published no rules, and a 5xx or a network error means the same plus a
warning. `robots_status` is recorded in `crawl.json`. When `robots.txt` sets
`Crawl-delay` for `*`, the effective minimum interval is the larger of that
and `--min-interval-in-seconds`.

The two start URLs an operator types, `--url` and the lines of
`--seed-urls-file`, are exempt from `--include-regex` and `--exclude-regex`:
those flags narrow what the crawl *follows*, and a start URL that failed its
own filter would leave nothing to start from. They still have to be the same
host, inside the scope prefix, and allowed by `robots.txt`.

#### Catalogs that keep several years

Some hosts publish every catalog year on one site. That is an operator
decision, not something the crawler guesses, so narrow the run with a regex.
It is searched anywhere in the full URL, so bound the number, or `catoid=13`
also keeps `catoid=130`; the `;` covers links written with a stray `&amp;`:

```bash
xtra catalog crawl --with-playwright \
  --url "https://catalog.bergen.edu/content.php?catoid=13&navoid=664" \
  --include-regex '[?&;]catoid=13(?!\d)' \
  --target-uri ./xtra-cache
```

Start URLs skip the regex, but the links that lead to the catalog have to
pass it. When the start page links only to other years, as a home page that
lists its current catalogs only in a drop-down does, put each wanted
catalog's `index.php?catoid=N` page in `--seed-urls-file`, or the run saves
the start page and ends `complete`.

#### What the log says

One INFO line per event:

```text
GET https://catalog.example.edu/english/engl101 -> 200 48213 bytes 1840 ms -> azure://https://ACCOUNT.blob.core.windows.net/xtra-golden-sets/catalog-example-edu/2026-09-17T14-20-01Z/pages/catalog-example-edu-english-engl101-300f5d79ef.html
RETRY https://catalog.example.edu/english/engl102 attempt 2 of 6 after HTTP 429, waiting 360 s
FAIL https://catalog.example.edu/english/engl103 after 6 attempts: HTTP 503
SKIP https://catalog.example.edu/private/x reason=robots
CACHE run 2026-09-17T14:20:01Z saved 412 pages; each is copied when the crawl reaches it, instead of fetched
COPY https://catalog.example.edu/english/engl101 (saved by run 2026-09-17T14:20:01Z, no GET)
RETRY https://catalog.example.edu/english/engl104 attempt 2 of 6 after aws-waf challenge did not resolve within 30 s, waiting 180 s
REFETCH https://catalog.example.edu/english/engl105 the page run 2026-09-17T14:20:01Z saved is a bot challenge (aws-waf), not the catalog page, so it is fetched again
PROGRESS saved=120 copied=80 failed=2 skipped=340 frontier=880 elapsed=06:01:10 eta=44:00:00
STOP 20 blocking failures in a row (401, 403, 429, 5xx, challenge pages, network errors; --max-consecutive-failures 20). The site is probably blocking this crawl, so the run is left incomplete.
```

A firewall's bot challenge, the script page AWS WAF serves with HTTP 202 or
Cloudflare's "Just a moment...", is never saved, whatever the strategy. With
`--with-playwright` it is waited out in the browser, and a page that needed
one says so under `render.challenge` in its meta; the other strategies
detect the challenge page and retry it. One that does not clear is a
retryable failure. Runs crawled before challenges were waited out
(2026-10-01) can hold saved challenge pages; a run started from one with
`--from-run-id` logs each as a `REFETCH` WARNING and fetches it again
instead of copying it.

`bytes` is the size of the saved HTML in UTF-8. `latency_ms` runs from
navigation start to the HTML being in hand. The path is the full URI of the
saved object. `PROGRESS` is logged every 25 saved pages, and `eta` is
`frontier x effective minimum interval / --concurrency-limit`.

Two warnings say out loud when a run is narrower than its name suggests. A
`FOLDER` line when the host that answers is not the host `--url` named: the
folder name is kept as typed, so the run id stays stable, and `crawl.json`
records `resolved_seed_url` and `catalog_folder_matches_resolved_host`. A
`SCOPE` line when `--url` has a path, because the crawl then covers that
section of the catalog and nothing above it.

Skips that are ordinary scope decisions (`out_of_scope`, `duplicate`,
`extension`, `include_rule`, `exclude_rule`, `scheme`) log at DEBUG, because
on a real catalog they outnumber the GET lines many times over. The
surprises (`robots`, `non_html`, `redirect_out_of_scope`) stay at INFO,
once per URL: a disallowed page linked from every page of the catalog is
one INFO line, and the repeats go to DEBUG. Set `LOG_LEVEL=DEBUG` to see
every decision.

`crawl.json` is printed to stdout when the run ends.

#### Continuing a run

A run is never continued in place, and a run id is used once. When a run
stops, by `--limit`, Ctrl+C, a `STOP` or a crash, carry on with a **new run**
that names it:

```bash
xtra catalog crawl --with-playwright --url https://catalog.example.edu --from-run-id 2026-09-17T14:20:01Z
```

The new run gets its own run id (now, unless `--run-id` gives one) and
builds its queue from scratch, exactly as a first run does. When the queue
reaches a page the earlier run saved, that page and its meta are
**copied** into the new run's `pages/` instead of fetched (`COPY` in the
log), and its links are followed. Nothing is sent to the site for it, and
there is no pacing wait.

| In the earlier run | In the new run |
| --- | --- |
| a saved page | copied, with `copied_from_run` and `copied_at` added to its meta; `retrieved_at` stays the time of the original GET |
| a saved bot-challenge page (runs before 2026-10-01) | fetched again (`REFETCH`), never copied |
| a page whose meta is missing or unreadable | fetched again |
| a failed URL, a 404 included | fetched again |
| a skipped URL | fetched again |

**The manifest.** The first thing a run writes is `manifest.json`, once:
the settings that decide which pages belong to it (`--url`,
`--scope-prefix`, `--include-regex`, `--exclude-regex`, the URLs of
`--seed-urls-file`, the `--with-<strategy>`) under `locked`, their SHA-256
as `locked_sha256`, and `from_run_id`. When a later run copies from this
one, it checks the backend against that manifest, and a manifest edited by
hand is refused.

**What each URL leaves behind.** Every URL the run asks for gets one
`.meta.json`, written once, in a folder that says what became of it:

```text
pages/{stem}.html               the page
pages/{stem}.meta.json          saved: the meta, "result": "saved"
pages/failed/{stem}.meta.json   failed or failed-retryable: the error, status, attempts and kind
pages/skipped/{stem}.meta.json  answered, but not a page of the run: non_html, redirect_out_of_scope
```

#### What crawl.json says while a run is going

`crawl.json` is written when the run ends: complete, limit reached,
stopped (blocked, or a browser or storage failure), or Ctrl+C. Until then a
run has its `manifest.json` and its page files, and `crawl status` counts
those live, saying `run=running`. A process killed outright writes no
`crawl.json`; the next run with `--from-run-id` copies its pages all the
same. `crawl.json` records `from_run_id`, `pages_copied` and
`pages_fetched`, and `finished_at` is null after a Ctrl+C.

#### Seeing what a run has crawled

```bash
xtra catalog crawl status --url https://catalog.example.edu --run-id 2026-09-17T14:20:01Z
```

```text
TOTAL failed=1 saved=102 urls=103 copied=80 fetched=22 from_run=2026-09-16T10:00:00Z run=incomplete frontier_remaining=103 updated_at=2026-09-17T22:41:53Z
```

One line. The counts come from one listing of the run's `pages/`,
`pages/failed/` and `pages/skipped/` without opening a file, so it is quick
on a run of any size, in Azure too, and safe to run every few minutes while
the crawl is going. `copied`, `fetched`, `from_run`, `run`,
`frontier_remaining` and `updated_at` come from `crawl.json`, which is
written when the run ends; until then the line ends
`run=running (crawl.json is written when it ends)`.

```bash
xtra catalog crawl summary --url https://catalog.example.edu --run-id 2026-09-17T14:20:01Z
xtra catalog crawl summary --url https://catalog.example.edu --run-id 2026-09-17T14:20:01Z --failed
xtra catalog crawl summary --url https://catalog.example.edu --run-id 2026-09-17T14-20-01Z --format csv > crawl.csv
```

```text
RESULT  HTTP_STATUS  ATTEMPTS  BYTES  AT                    URL                                          DETAIL
saved   200          1         48213  2026-09-16T10:03:02Z  https://catalog.example.edu/english/engl101  copied from 2026-09-16T10:00:00Z
failed  404          1                2026-09-17T14:26:15Z  https://catalog.example.edu/english/gone     HTTP 404
TOTAL failed=1 saved=1 urls=2 copied=1 fetched=0 from_run=2026-09-16T10:00:00Z run=incomplete frontier_remaining=880 updated_at=2026-09-17T14:26:15Z
```

One row per URL the run has asked for, read from its `.meta.json`, then the
same totals line. It opens every `.meta.json`, so on a large run in Azure it
takes a minute or so; `status` gives the counts at once.

| Flag | Command | What it does |
| --- | --- | --- |
| `--url` | both | The catalog URL the crawl started from. Required. |
| `--run-id` | both | The run, in either form: with colons as `crawl.json` writes it, or with hyphens as the folder is named. Required. |
| `--saved` / `--failed` / `--skipped` | summary | Show only those rows. They combine; with none, every row is shown. `--failed` includes `failed-retryable`. |
| `--format` | summary | `table` (default) or `csv`, for Excel. The totals line is printed with `table` only. |
| `--target-uri`, `--env`, `--azure-storage-connection-string` | both | Where the run lives, resolved the same way as for the crawl. |

URLs found but not asked for yet have no row, and neither do URLs skipped
before a fetch (robots, scope, duplicates); those are counted under
`skipped_by_reason` in `crawl.json`. A run crawled before failures got their
own `.meta.json` shows only its saved pages. Every option goes after the
subcommand: `xtra catalog crawl --url X status` is refused with a message
saying so, because `--url` there would be read as the crawl's own option.

#### Failures

A failure is one of two kinds, recorded in its
`pages/failed/{stem}.meta.json`:

- **page**: an HTTP 4xx other than 401, 403 and 429, such as a 404 or a 410.
  The page is gone; the site is still answering. It is recorded and never
  counted toward stopping the run, and it does not reset the count either.
- **blocking**: HTTP 401, 403, 429 or 5xx after every retry, a bot challenge
  that did not clear, a network error, or a worker that crashed. These are how
  a site refusing a crawl looks.

After `--max-consecutive-failures` blocking failures in a row (default 20) the
run logs `STOP`, writes `crawl.json`, and reports `incomplete`, on the
assumption that the site is blocking it. A saved page, or a URL the site
answered and that was skipped (`non_html`, `redirect_out_of_scope`), resets
the count. Pages copied from `--from-run-id` do not, because they are not a
GET.

Two things stop a run at once, whatever the count: a browser that will not
start, and storage that refuses a write. Fetching more would either fail every
page or lose what it fetched. The run writes what it can, prints the reason on
stderr, and exits 1; fix the cause and start a new run with `--from-run-id`
naming this one.

#### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | `status` is `complete` or `limit_reached`, and no page failed |
| `1` | pages failed, the run ended `incomplete`, it was stopped by a browser that would not start or storage that refused a write, or it was refused before it started (a used `--run-id`, a `--from-run-id` with nothing in it or from another backend); one line on stderr says which |
| `2` | a usage error: a missing or wrong flag, or a minimum interval under 10 seconds |
| `130` | Ctrl+C. `crawl.json` is written before the browsers close; carry on with `--from-run-id` naming this run |

### Discover

```bash
xtra catalog discover \
  --catalog-id catalog-brookdalecc-edu \
  --run-id 2026-09-17T14:20:01Z \
  --source-uri "$TARGET" --target-uri "$TARGET" \
  --sample-size 30
```

Discovery reads **every** page the crawl saved, works out what each one is,
groups the pages that share a shape, names the shapes that are unusual, and
picks a sample that covers all of them. It fetches nothing and it samples
nothing while profiling: a special case that only appears on page 700 cannot
be found by looking at the first ten.

| Flag | Default | What it does |
| --- | --- | --- |
| `--catalog-id` | required | The catalog folder the crawl wrote. |
| `--run-id` | required | The crawl run to read. |
| `--stem` | none | Repeatable. Read only this saved page, by the stem the crawl wrote it under. |
| `--sample-label` | `Course` | Which label the golden sample is drawn from. |
| `--sample-size` | `30` | How many pages the sample should reach. |

`--stem` answers the one question the whole run cannot be read to answer
quickly: why is *this* page labelled that way. The same reports are written,
and `summary.json` carries `whole_run: false` and the stems asked for,
because every share, every rare marker and every special pattern in them is
then counted over those pages alone. A stem the run never saved is an error
rather than a report about nothing.

```bash
xtra catalog discover --catalog-id catalog-atlanticcape-edu   --run-id 2026-09-18T08:25:01Z --stem catalog-atlantic-edu-biology-21d07fde95
```

The stem is the `stem` field of the page's `.meta.json`, and `html_path`
there is the whole path to the page it describes.

Text is normalized in memory with the engine's normalizer in `src/lib/`.
No normalized file is written; only its SHA-256 is kept, which is what
identifies two copies of one page.

Every regex, keyword list, threshold, and markup selector lives in one
module, `src/implementations/discover_rules.py`. When a page is labelled
wrong the fix is a rule there, plus a fixture in `tests/fixtures/html` that
proves it.

Two readings of each page use those rules. `discover_dom.py` parses the
markup as a tree with BeautifulSoup, over lxml where it is installed, and
reports what the publisher marked up: the page's own content with the
menus dropped, the elements that are course descriptions, the tables that
are requirement lists, and any machine-readable declaration of what the
page is. `discover_page.py` reads the flattened text for everything a
sentence says. Where the two overlap the markup is believed first, because
a page that marks its course descriptions up has said where they are; the
prose rules are what answer for the many catalogs that mark up nothing.

What only the tree can say:

| Signal | Where it comes from | What it settles |
| --- | --- | --- |
| Course description block | `courseblock`, `course-description`, `node--type-class`, and the like | This run of text describes one course, whether or not a credits value is printed anywhere near it |
| Requirement list | `sc_courselist`, `program-requirements`, `plangrid`, and any course table with an hours column | These course codes are references to courses described elsewhere, and the page printing them is a program |
| Course reference | `a.bubblelink.code`, `td.codecol` | A cross-listed course named inside a description is not a second course on the page |
| Declared type | JSON-LD `@type`, microdata `itemtype` | The publisher's own answer, in the one form on the page that was not written to be read as prose |
| CMS page type | `node--type-*`, `post-type-*` on the rendered node | Reported and used for grouping only. The taxonomy is the college's own, so `degree` on one site is a credential and on the next is the department that grants it |

#### What a page gets labelled

Four labels, one per entity `src/lib/mapping.py` can write CTDL for. They are
tried in this order, and the first three are exclusive: a page has one
subject, and only a competency list rides along with it.

| Label | CTDL class | Fires when |
| --- | --- | --- |
| `Course` | `ceterms:Course` | at least one course block, with the code in the title, the `h1`, or the heading lines of the page's own content, unless that code is one the page only cites; or one or more course descriptions the platform marked up, on a page that is not printing its own requirements; or two or more course blocks on such a page; or three or more course codes under a `/courses/` path, on a page with no course block |
| `Credential` | `ceterms:Credential` | the page's name names one award; or the page prints its own requirements and names the award beside its name, in a section heading, after "Degrees Conferred", or in its first paragraph; failing both, a program or award URL segment plus an award the page names, then the URL segment alone |
| `LearningOpportunity` | `ceterms:LearningProgram` | the page prints its own requirements and names no award (a minor, a pre-professional track, a non-credit program, a "Program (not a degree)"); or a program URL segment such as `/programs/…`, `/majors/…`, `/programs-by-program/…`, or `preview_program.php` and nothing else |
| `Competency` | `ceasn:Competency` | a lead-in that names or introduces learning outcomes ("Student Learning Outcomes", "Upon completion of this program students will be able to:") followed directly by two or more outcomes, in list items or as lines that open with an action verb or "An ability to" |

A course block is an element the platform marked up as a course
description, when the page marks any. Otherwise it is a course code with a
credits, units, or hours value within 400 characters of it: a code on its
own is a cross-reference; a code with a value is the course being
described. Codes inside a requirement list or a course-reference link are
never counted, however they are printed.

Once a page prints any such course as a title — its code opening the line,
in the page's own text — only those count. A code after a label or inside
a sentence ("Prerequisite: Completion of ABC 101.", "Formerly ABC 100") is
a cross-reference, however close a credits field sits below it; a page
that titles no course is counted as before. And a code the page prints only
outside its main container is the site's, not the page's. Without that, a
catalog menu printed beside `<main>` on every page makes every course page
look like it describes several courses.

Before the tree reading, a whole catalog could be missed on the printed
form alone. A CourseLeaf graduate subject page numbers its courses with
five digits (`ASTR 50303`), which the course-code rule did not match, and
prints its credits inside the description rather than in a field; 104 of
the 303 course listings at the University of Arkansas held no course code
at all and none of them could be a `Course` page.

`Credential` and `LearningOpportunity` are the same page shape told apart by
one thing: whether the page names the award it leads to. The award is what
gets published, so a program page that names one is a credential page and a
program page that names none is a learning opportunity.

Both are read from the page's own content. Menus, sidebars, footers, the
site banner (`nav`, `aside`, `footer`, and their ARIA roles) and the
furniture a site names rather than marks up (breadcrumbs, skip links, nav
bars) are dropped first, and the text inside the page's main container is
used when it has one, because every page of a catalog links to "Degrees &
Certificates" and "Degree Requirements". The main container is `<main>` or
`role="main"`, or failing those the ids and classes the platforms use
instead (Coursedog's `id="main-content"`, Drupal's `region-content`).

The page's own name is its `h1` inside that container, or the first one
outside the menus, and never one from the menus: Coursedog prints the
college's name as the only `<h1>` on every page, inside the sidebar, which
named all 62 pages of one catalog after the college.

What is left has to show both of these:

- **It prints a program's requirements**: a requirement list the platform
  marked up, a credit total with its number (`Total Credits 60`), a
  requirements heading over a list of courses, a term-by-term plan, or a
  `Degrees Conferred:` line with an award after it. Prose that mentions
  "degree requirements" or "Fall semester" is not enough, and neither is
  any other table of course codes: a requirement list says what each of
  its courses is worth, and a transfer equivalency table is two columns of
  codes and nothing else.
- **Where it names the award**: its name (`Accounting (A.A.S.)`), the badge
  beside the name (Clean Catalog's `Associate in Science`), a section
  heading (CourseLeaf's `Requirements for B.S. in Chemical Engineering`),
  the `Degrees Conferred:` line, or its first paragraph (`This degree...`).
  A badge is a line that is nothing but an award; CourseLeaf prints its
  contacts in the same place, and `Ph.D. Program Director` or `504 J.B. Hunt
  Building` names no award of the program's.

A name that lists (`Degrees and Certificates`, `Graduate Certificates`),
states a rule (`Graduation Requirements`), or is only an award type
(`Associate in Applied Science`) names no credential, and neither does a
college's or school's own page unless it prints the requirements of one
named award, and only one — a school offering four degrees is nobody's
credential page.

A URL segment counts whole and with a page under it, or by its words when
it is a phrase and one of them is a section noun in the **plural**:
`programs-by-program` and `academic-programs` are sections holding many,
and `academic-english-language-program` is one programme's own folder with
its course pages underneath. `/honors-program` is not a program and
`/programs` is the list of them.

The first paragraph is the page's own prose, not the contact block a
bulletin opens with. A line naming a role *and* carrying a telephone
number or an email address is how to reach someone — "Dr. David Welky,
Chair, Department of History, Irby 105B, (501) 450-5624" — and reading it
as the first paragraph both described a minor with telephone numbers and
hid the sentence below it that said which award the page was about.

`Competency` rides along with any of the others: a program page that lists
what its students will be able to do is `Credential` and `Competency`, so
its `page_type` is `Multiple`. The outcomes are read from the page's own
lines, whatever element holds them, and they have to be about the learner:
a course titled "Psychotherapy Outcomes", a college's "Mission and
Objectives", a program's "objectives are to: provide...", admission
technical standards, and the ABET program educational objectives are not
competency lists.

`page_type` is the label when exactly one fired, `Multiple` when several did,
and `Unknown` when none did. `rules_fired` keeps the evidence for each.

#### Markers: the special cases a sample has to contain

`lecture_lab_credit_numbers`, `lab_clinical_field_study_hours`,
`printed_zero_hours`, `ceu`, `prerequisite`, `corequisite`,
`prerequisite_corequisite_combined`, `recommended`, `learning_outcomes`,
`program_markers`, `credential_award`, `course_requirement_list`,
`published_as`, `tabs_present`, `archived`, `catalog_year`,
`policy_or_definition_page`, `multi_course_page`, `empty_or_error_page`.

Each one is stored with a quote of up to 80 characters showing why it fired,
and `patterns.md` prints one line per marker on what it costs an extractor
that ignores it.

#### Named entities

Markers say what is *true* of a page. Entities say what it *names*. Six
kinds, written to `entities.csv` with a quote for each, and by value alone
into `pages.jsonl` and `labels.json`:

| kind | example | where it is read |
| --- | --- | --- |
| `AWARD` | `Associate in Applied Science` | the marked-up award field, a JSON-LD declaration, then the page's own content |
| `COURSE_CODE` | `ENGL 101` | course blocks first, then references in a requirement list, then the content |
| `CREDITS` | `3 credits` → `3`, `1-3 credits` → `1-3` | the marked-up credits field, then the content |
| `TERM` | `Fall 2026`, `First Semester`, `2026-2027` | term headings, seasons with a noun or a year, the catalog year |
| `ORG` | `Atlantic Cape Community College` | the site name, then names in the content |
| `OCCUPATION` | `Registered Nurse` | a career sentence, or a list under a career heading |

Nothing here is a model and nothing is downloaded. Every span is found by
the vocabulary in `discover_rules.py` that the labels already use, so an
entity a reviewer disagrees with is one line to find and one line to
change. A statistical recogniser would offer `ORG` and `DATE` and never
`AWARD` or `COURSE_CODE`, which are the two a credential catalog exists for.

Two rules keep the noise down. Entities are read from **the page's own
content**, because the menu says "Degrees & Certificates" on every page of a
catalog. And an occupation needs **two signals, never one**: a head noun
from the gazetteer *and* a sentence that introduces work ("prepares
students for careers as…") or a heading standing over a list of jobs. On
the head noun alone, "Nurse Education" is a nurse and every program
coordinator is an officer.

#### Patterns

A field label on more than 90 percent of pages is site chrome, and a label on
exactly one page cannot group anything. Both stay in `field-labels.csv` for
review and leave the signature.

```text
signature  = page_type + sorted remaining field labels + sorted marker names
pattern_id = first 8 hex characters of sha256(signature)
```

Headings never take part. A course title is written as a heading on most
catalogs, so including them would give every course its own pattern.

A pattern is **special** when any of these hold: it is under 5 percent of its
page type; it carries a field label found on under 5 percent of its page
type; it carries a marker found on under 20 percent of its page type; it is
empty or archived; or its catalog year differs from the run's most common
one. `patterns.md` lists the special ones first.

#### The golden sample

Coverage first, representation second.

1. **Coverage.** Until every feature is covered, take the page that covers the
   most uncovered features, each weighted by how rare it is in the
   population. A case that never appears in the sample is a case nobody
   checks.
2. **Representation.** Fill to `--sample-size` by pattern share, using the
   largest remainder method, so the sample still looks like the catalog.

The population is the pages carrying `--sample-label`, minus duplicates and
empty or error pages. Every tie is broken by the SHA-256 of the URL, so the
same pages and the same code always give the same sample. If coverage alone
needs more than `--sample-size` pages they are all kept, and the features that
forced the extra pages are listed. If the population is smaller than
`--sample-size` the whole of it is taken and the report says so.

#### What it writes

```text
{catalog-folder}/{run-id}/discovery/{discovery-run-id}/
  summary.json                 counts, unknown share, git commit, version
  pages.jsonl                  one profile per page, with its labels; extract reads this
  labels.json                  the labels alone, one entry per page
  field-labels.csv             vocabulary, rarest first, then headings
  entities.csv                 what each page names, by kind, with a quote
  patterns.json                every pattern as data
  patterns.md                  the demo document, special patterns first
  golden-sample-course.json    the sample, with a reason per page
```

The discovery run id is the UTC start time. A discovery run is never
overwritten, so two runs sit side by side and a rule change can be compared
against what it replaced.

`summary.json` carries a `crawl` block read from the run's `crawl.json`: the
strategy, the seed URL and the URL it resolved to, the effective minimum
interval, the crawl status, and how many pages it saved. `patterns.md`
repeats it at the top, under **Where these pages came from**. When
`crawl.json` is missing the fields are null and both files say so, because a
report that cannot name its crawl should not look as if it can.

Discovery exits non-zero when the golden sample is empty, after writing every
report, and names the label it looked for and the page types it found
instead. When the population is smaller than `--sample-size` it warns with
both numbers and takes the whole population.

Saved pages that are a firewall's bot-challenge page are counted in a
`CHALLENGE` warning and as `challenge_pages` in `summary.json`. The crawler
has not saved one since 2026-10-01, so they come from a run crawled before
then, and the warning says when the run started. Crawl again with
`--from-run-id` naming that run: the good pages are copied and just those
are fetched again, into a new run to discover. Tuning the
rules cannot help, because whatever those pages would have linked to was
never fetched. Discovery still exits 0 unless the sample is empty, so check
`challenge_pages`. When an empty sample comes with challenge pages making up
at least half the run, its error says to crawl again from the run instead
of tuning the rules.

#### What the log says

One INFO line per phase, so a run read from Azure is never silent for
minutes:

```text
LIST 556 saved pages under catalog-example-edu/2026-09-27T07-46-53Z/pages
READ 100/556 (17%) elapsed=00:00:03 eta=00:00:14
READ 556/556 (100%) elapsed=00:00:15 eta=00:00:00
PROFILE 100/556 (17%) elapsed=00:00:05 eta=00:00:26
PROFILE 556/556 (100%) elapsed=00:00:30 eta=00:00:00
PATTERNS 148 groups of pages, 130 special
SAMPLE 30 pages from the 130 labelled Course, covering 32 of 32 features
PROFILED pages=556 duplicates=1 patterns=148 special=130 unknown=96
WRITE pages.jsonl 916618 bytes -> azure://https://ACCOUNT.blob.core.windows.net/xtra/catalog-example-edu/2026-09-27T07-46-53Z/discovery/2026-10-13T16-14-07Z/pages.jsonl
DONE discovery run 2026-10-13T16-14-07Z in 00:00:47
```

`READ` and `PROFILE` report every 100 pages and at the last one, with the
time spent and an estimate of the time left. Saved pages are read 100 at a
time, with 16 downloads in parallel when the run is in Azure. A `WRITE` line
follows each of the eight reports with its size
and where it went. The `CRAWL`, `STEMS`, `CHALLENGE` and `SAMPLE` warnings
still appear when `crawl.json` is missing, `--stem` narrows the run, saved
pages are bot-challenge pages, or the golden sample is empty or short.

### Extract

`xtra catalog extract` reads one CTDL property, named by its Shorthand URI, and
writes one file per resource into an extraction run under `extractions/`,
beside `records/`. The property file declares the classes it is read from,
and the command reads every page discovery labelled with each of them, or,
for a class no label names, every page discovery profiled:

```bash
xtra catalog extract ceterms:name \
  --catalog-id catalog-wvu-edu --run-id 2026-10-20T13:19:46Z \
  --extraction-run-id wvu-2026-12-01
```

It takes `--extraction-run-id` (below), `--discovery-run-id` (default: the
newest), `--only-golden-sample`, `--limit`, `--env`, `--source-uri` and
`--target-uri` the way `discover` does.
`xtra catalog extract --help` lists every property that has an extractor,
with its class.

- **An extraction run holds every property extracted under its id.** Pass
  the same `--extraction-run-id` to extract several properties into one run.
  Without it, the command starts a new run named for when it started, in
  the hyphen form, `2026-11-30T14-05-09Z`, as discovery runs are. A
  timestamp passed with colons gets hyphens too. A passed id is one folder
  name: letters, digits, `.`, `_` and `-`, starting with a letter or digit.
- **Inside the run, files go by class, then property,** named the way CE's
  split schema names its files: `ceterms:name` read from `ceterms:Course`
  is under `ceterms_Course/ceterms_name/`. Extracting a property into a run
  that already has it overwrites its files and deletes none, so a resource
  not found the second time keeps its earlier file.

  ```text
  extractions/wvu-2026-12-01/
    ceterms_Course/
      ceterms_name/
        _index.jsonl            written once every resource file is
        _summary.json           then the counts
        {resource_id}.json      one per resource
      ceterms_description/
        …
    scoring/{scoring-run-id}/…  written by xtra score extraction match
  ```

- **One file per resource:** `{resource_id}.json`. `source_html` is the
  full URI of the crawl's saved copy of the page it was read from, in the
  form `--source-uri` takes (`azure://https://…/pages/{stem}.html`, or an
  absolute path run locally); `source_url` is the page's address on the web.

  ```json
  {
    "type": "ceterms:Course",
    "resource_id": "catalog-marshall-edu_ABA610",
    "ctdl_property": "ceterms:name",
    "value": "Theory Phil Behavioral Anyls",
    "catalog_id": "catalog-marshall-edu",
    "source_url": "https://catalog.marshall.edu/graduate/courses-az/aba/",
    "source_html": "azure://https://ceteststorage.blob.core.windows.net/xtra-cli-output/catalog-marshall-edu/2026-10-20T13-18-30Z/pages/catalog-marshall-edu-graduate-courses-az-aba-….html",
    "retrieved_at": "2026-10-20T13:28:28Z",
    "notes": "strategy=profile_title platform=courseleaf css=…"
  }
  ```

- **The index**, `_index.jsonl`, is written once every resource file is
  uploaded: one line per file of that class, naming it and the saved page it
  was read from, both as full URIs. An extraction that fails writes no
  index.

  ```json
  {"resource": "azure://https://…/ceterms_Course/ceterms_name/catalog-marshall-edu_ABA610.json", "source_html": "azure://https://…/pages/catalog-marshall-edu-graduate-courses-az-aba-….html"}
  ```

- **The summary**, `_summary.json`, comes last, with the run's id, its
  index, counts by strategy, class, platform and reason, and up to 50 values
  not found. It records whether `only_golden_sample` and `limit` were used,
  so scoring knows whether the property was read from the whole catalog.
- Earlier layouts, `extraction_report/` and the
  `extraction-ceterms_name-report.json` beside it, are left where they are.
  Nothing reads them any more.

The extractors are organized by property, the way CE's split schema names
its files (CredentialEngine/Schema-Development,
`src/Schema/ctdl/Split/properties/ceterms_name.jsonld`): a folder per
vocabulary prefix, a file per property named `<prefix>_<LocalName>`, and
nothing deeper.

```text
src/xtra/catalog/
  extract.py               the command, the registry, and CLASSES
src/implementations/
  extract/ceterms/ceterms_name.py  PROPERTY, CLASS, read (one occurrence's name)
  extract_run.py           what every property shares: pages, files, report
  extract_course.py        COURSE: the pages that hold courses, where each is, its resource id
  extract_learning_program.py  LEARNING_PROGRAM: which pages are programs, their resource id
```

To add a property, add its file to its prefix's folder, declaring
`PROPERTY = "ceterms:…"`, `CLASS = ("ceterms:Course",)` and
`read(occurrence, page) -> Reading`, and its test file. Nothing is
registered by hand: the registry walks the folders and refuses a file not
named for the property it declares, a file outside its prefix's folder,
anything nested deeper, and a class it doesn't know. A path of
properties, `ceterms:creditValue > schema:value`, is named
`ceterms/ceterms_creditValue__schema_value.py`. A new class is defined once
in `implementations/` and added to `CLASSES`.

**Programs.** `ceterms:LearningProgram` has no discovery label of its own: a
program page that names its award is labelled `Credential`, one that
doesn't `LearningOpportunity`, and some carry neither. So the class reads
every profiled page and decides which are programs. A page is a program
when one of these holds:

- its breadcrumbs say "program";
- its address has "program" in it;
- a heading, label or tab opens "Program Requirements" or "Program Summary";
- it has a course list: a table with at least three rows that open on a
  course code;
- its name names a minor, an emphasis, or general education, or its first
  paragraph opens on general education;
- a sentence in its first three paragraphs opens "This program", "In this
  program" or "The … program". On a page discovery labels `Course` this
  doesn't count: a course names the program it belongs to.

None of that counts on a page that lists or houses programs: one named
"Department of …", "College of …", "School of …" or "Division of …" (not
"Department of …, B.S."), one headed or sectioned "Programs", one under a
`/department/`, `/college/`, `/school/` or `/division/` address, or one that
is mostly links to program pages. A program page is one resource, its main
content. Its resource id is its external identifier: `program-` and its
name normalized, `program-anthropology-b.a.`, even when the page prints a
code ("Major Code: 3075"). The name is the longest
heading the page's `<title>` repeats. `ceterms:description`, `ceterms:name`,
`ceterms:identifier` and the four `ceterms:creditValue` parts are read from
courses and programs, and a program's values save under
`ceterms_LearningProgram/<property>/`:

Platform knowledge, which element holds a course or its title, is keyed by
discovery's fingerprint and holds vendor markup only. No catalog id, host
or URL appears in the extraction code, and a test checks that.

### Transform

```bash
xtra catalog transform ceterms:Course \
  --source-uri "$TARGET" --target-uri "$TARGET" \
  --catalog-id catalog-ualr-edu --run-id 2026-10-18T21:05:00Z \
  [--owned-by ce-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx]
```

It reads one class of an extraction run, the newest unless
`--extraction-run-id` names one, and writes the Credential Engine
Publisher's Bulk Upload CSV: a course goes in the Learning Opportunity
template's columns with Learning Type "Course". The CSV is where xtra
hands off. The options are the same for every class; nothing on the
command line is particular to courses.

Phase 1 properties only: External Identifier, name, description, subject
webpage, life cycle status, language, coded notation, in catalog,
non-credit, and the credit value with its unit. Any other property in the
run is counted under `ignored_properties` and left out.

- **Values go in as extracted.** Each value goes in its template column as
  the catalog prints it: "credit hours" in Credit Unit Type, "English" in
  Language. The transform does not check or correct values. Only the form
  is the CSV's: several values joined with `|`, a whole number without
  `.0`, true as `TRUE`.
- **No CTID column.** xtra makes no CTIDs.
- **A course read from several pages** (a listing page and its own page) is
  several rows with one External Identifier, the most complete first.
- **Owner and offerer.** `--owned-by` is optional. Without it the Owned By
  and Offered By columns are blank. `--offered-by`, which can be repeated,
  defaults to `same as owner`.

The output goes beside the crawl run's extractions, under
`transformations/<transform run id>/`. A run that already exists is never
overwritten.

```text
<catalog>/<crawl run>/transformations/<transform run>/
  _manifest.json                     the extraction run read; each course: identifier, resource ids
  ceterms_Course/ceterms_Course.csv  one row a resource, in the template's columns
  ceterms_Course/_summary.json       the counts the command prints, and more
```

`--run-id` names the crawl run that is read; `--transform-run-id` names
this transform run and its folder, and defaults to now. The CSV is
uploaded to the Publisher as a Bulk Upload project, in the Publisher UI or
with ce-cli. `--dry-run` reads and maps but writes nothing. Unlike `crawl`, `transform` takes no `--with-<strategy>`: there is
one way to write the CSV.

### Scoring extraction against a baseline

Scoring is not part of `catalog`: it can score any stage's output, so it has
its own `score` noun. Folders are nouns and files are verbs, so this one is
`xtra score extraction match`.

```bash
# every property of the newest extraction run
xtra score extraction match \
  --catalog-id avc-elumenapp-com-catalog-2026-27-welcome --run-id 2026-10-12T20:59:13Z

# one named extraction run, into a named scoring run
xtra score extraction match \
  --extraction-run-id avc-2026-12-01 --scoring-run-id avc-golden-1 \
  --catalog-id avc-elumenapp-com-catalog-2026-27-welcome --run-id 2026-10-12T20:59:13Z

# several properties, a score each: repeat --property
xtra score extraction match \
  --property ceterms:description \
  --property ceterms:name \
  --catalog-id avc-elumenapp-com-catalog-2026-27-welcome --run-id 2026-10-12T20:59:13Z
```

It reads an extraction run `xtra catalog extract` has already written, so a
corrected baseline can be matched again without extracting again. Each
property is matched **exactly** first. If every value matched, that is the
score; otherwise it is then matched **partially**, with the exact matches
set aside, and both go into the one score. With no `--property`, every
property in the run is scored, each into its own score.

`--extraction-run-id` picks the run; without it, the newest run named for
when it started is scored, the last to start, whether or not it finished.
A run given its own name is scored only when it is named.
`--scoring-run-id` names the scoring run; without it, a new one is named for
when it started.

`--baseline-uri` has to end in `golden` or `silver`, as the baselines in
`xtra-golden-sets/catalogs/<catalog>/versions/ruleset-vN/` do: that is the
tier the score file is named for, so golden and silver scores in one
scoring run are kept apart.

The run's resource files are turned into records in memory first, and
nothing is written to `records/`:

- each `resource_id` is one record, its `expected` the property's value;
- the record's page is the stem of its `source_url`, the name the crawl saved
  the page under, which is how the baseline is filed;
- a page's records are in the order the page prints them, found from each
  value's element (the `css=` in its notes) in the saved page. Scoring then
  pairs them with the baseline's entities in that order.


| Flag | What it does |
| --- | --- |
| `--run-id` | The crawl run whose extraction is scored. The baseline files are filed under the same run id. |
| `--catalog-id` | The catalog folder. Together with `--run-id` it locates the extractions and the baseline. |
| `--extraction-run-id` | The extraction run to score. Default: the newest run named for when it started. |
| `--scoring-run-id` | The scoring run to write into. Default: a new run, named for when it started. |
| `--property` | Score only this property, e.g. `ceterms:description`. Repeat it to score several, each into its own score. Default: every property in the extraction run. Only the baseline's fields of that property are matched; its entities keep their order, so the pairing with resources does not change. |
| `--source-uri` | Where the extractions live. The scores are written there too. Default: the environment's data URI. |
| `--baseline-uri` | Where the baseline lives, ending in `golden` or `silver`. Default: the environment's baseline URI. |
| `--source-azure-storage-connection-string` | Connection string for `--source-uri`. Default: `AZURE_STORAGE_CONNECTION_STRING`, then the environment's secret. |
| `--baseline-azure-storage-connection-string` | Connection string for `--baseline-uri`, which may be a different storage account. Same default. |

The baseline container is filed by the same catalog folder and run id as the
extraction, one folder per page, and the baseline file is named for its page:

```text
{baseline-uri}/{catalog-folder}/{yyyy-MM-ddTHH-mm-ssZ}/{stem}/{stem}.json
{baseline-uri}/{catalog-folder}/{yyyy-MM-ddTHH-mm-ssZ}/{stem}/{stem}.html
```

A baseline file is a list of entities, each a list of
`{ctdl_property, value, source_url}`. A page's first baseline entity is
compared with the first resource the page prints, the second with the
second, and so on. The baseline HTML is not read, and `source_url` is not
used: matching compares values only.

Each baseline field is matched against the value the record's `expected`
object holds for that property (`expected` is flat, keyed by ceterms property;
a record without it scores as all missing), and each extracted value can answer
only one baseline value, so one prerequisite cannot cover three. A
`creditValue` is read the way the baseline prints it: a single credit of 3,
flat or nested, is both `creditMinValue` and `creditMaxValue`, and
`subjectWebpage` is read from
the record's `source_url`. A property the record has and the baseline does not
is listed as `unscored_extras` and costs nothing; the baseline may simply be
incomplete.

**Exact** is the tier to aim for. A value matches only when it is identical to
the baseline as printed, ignoring case (`Credit Hours` matches
`credit hours`): no spacing or punctuation leniency, and `1.0` is not `1`
except for a credit amount, which compares as a number.

| Outcome | Meaning |
| --- | --- |
| `match` | Identical to the baseline value. |
| `mismatch` | A value was extracted but it is not identical. The report keeps its similarity. |
| `missing` | The extractor emitted nothing for the property. |

**Partial** tells how much non-exactness the extractor shows. Exact matches
are set aside first (the report counts them as `excluded_exact`), so a pile of
exact matches cannot hide a partial-match problem. The rest are paired by text
similarity: rapidfuzz `fuzz.ratio`, the normalized Indel similarity
(`2 * LCS / (len(a) + len(b))`), on lower-cased, whitespace-collapsed text; a
code also compares with its punctuation and spaces removed, so `ACCT 199` is
`ACCT199`. Numbers compare as numbers.

| Outcome | Meaning |
| --- | --- |
| `partial` | Similarity of 0.8 or more. A description missing a sentence lands here. |
| `wrong` | A value was extracted and its similarity is below 0.8. |
| `missing` | The extractor emitted nothing for the property. |

**Nothing is averaged.** An average hides outliers. The report carries counts
by outcome, by property and by page, plus `outliers`: every field that is not
an exact match, worst first (missing, then lowest similarity), each with its
page, property, baseline value and extracted value. The only ratio is
`exact_match_rate` (matches over fields) in the exact report.

Each baseline page falls in one of four groups:

- **scored**: extract wrote a file for a resource on it.
- **not extracted**: extract wrote nothing for it, and the run's
  `_summary.json` says it read every page it was given
  (`only_golden_sample` false, `limit` null). The baseline expected a
  course there and none came out: discovery gave the page another label, or
  its course had no code to name it by. All its fields are `missing`.
- **skipped**: listed as skipped in `extract-report.json`. All its fields are
  `missing`. Nothing writes that file any more, so no page lands here.
- **out of scope**: extract wrote nothing for it, and the run was narrowed by
  `--only-golden-sample` or `--limit`, or has no `_summary.json` (it failed,
  or is still writing), so the page may simply not have been asked for. It
  is listed and not counted.

Each property's score is written under the scoring run, in its extractor's
folders, named for the tier:
`extractions/{extraction-run-id}/scoring/{scoring-run-id}/ceterms/ceterms_name/golden-score.json`.
It holds `exact`, the exact match report, and `partial`, the partial one or
`null` when every value matched, beside `ctdl_property`,
`extraction_run_id`, `scoring_run_id`, `baseline_uri` and `tier`. Scoring
into the same scoring run again overwrites it. Earlier reports, in
`extraction_report/…/scoring/` and `extraction-match-*-report.json`, are
left where they are. The stdout JSON is one document with a short summary
per property under `scores`, and a table of the counts and the worst
outliers per match goes to stderr. A baseline with no files for the
run, or one that cannot be reached, exits non-zero. A malformed baseline file
is listed in the report under `malformed` and skipped.

## Object layout (not packs)

`--target-uri` is a ceops storage URI. Runs are keys under the catalog folder and the UTC timestamp:

```text
{target-uri}/{catalog-folder}/{yyyy-MM-ddTHH-mm-ssZ}/
  manifest.json                     written once, at the start
  crawl.json                        written at the end of the crawl
  pages/{stem}.html
  pages/{stem}.meta.json            saved
  pages/failed/{stem}.meta.json     failed
  pages/skipped/{stem}.meta.json    skipped after its fetch
  discovery/{discovery-run-id}/summary.json
  discovery/{discovery-run-id}/labels.json
  discovery/{discovery-run-id}/patterns.md
  discovery/{discovery-run-id}/golden-sample-course.json
  extractions/{extraction-run-id}/ceterms_Course/ceterms_name/_index.jsonl
  extractions/{extraction-run-id}/ceterms_Course/ceterms_name/_summary.json
  extractions/{extraction-run-id}/ceterms_Course/ceterms_name/{resource-id}.json
  extractions/{extraction-run-id}/scoring/{scoring-run-id}/ceterms/ceterms_name/{golden|silver}-score.json
  transformations/{transform-run-id}/_manifest.json
  transformations/{transform-run-id}/ceterms_Course/ceterms_Course.csv
  transformations/{transform-run-id}/ceterms_Course/_summary.json
  records/{record-id}.json
```

The catalog folder is `--url` with every run of non-alphanumeric characters
turned into one hyphen, so a crawl is recognisable from the storage path
alone: `https://catalog.atlanticcape.edu/` becomes `catalog-atlanticcape-edu`.
Downstream commands take that folder name as `--catalog-id`.

The run folder is the run id with hyphens instead of colons, the same on
every operating system, so a Windows machine and a Linux machine write the
same keys. JSON keeps the colon form in `run_id`.

Runs crawled before `--from-run-id` may also hold `checkpoints/`,
`state.json`, `outcomes/`, `quarantine/` or `failed.jsonl`. Nothing reads
them any more; a later run copies only their `pages/`.

The page file name is the same hyphen conversion of the deduplicated URL, cut
to 80 characters, plus the first 10 hex characters of its SHA-256. That keeps
a Windows path under 260 characters and keeps two long URLs apart when the
readable part truncates to the same text.

URI schemes, copied from ceops:

```text
azure://https://account.blob.core.windows.net/container/prefix
azure://http://127.0.0.1:10000/devstoreaccount1/container/prefix   # Azurite
file:///absolute/path
./relative-path
```

The container URL the Azure portal shows, `https://account.blob.core.windows.net/container/prefix`, is read as the `azure://https://` form above.

Pass `--azure-storage-connection-string` or set `AZURE_STORAGE_CONNECTION_STRING`. Production reads and writes Azure Blob containers. Tests use `file://` plus mocked Blob clients; set the connection string to `UseDevelopmentStorage=true` to exercise Azurite (`pytest -m integration`).



## Tests

```bash
cd xtra-cli
python3 -m pytest tests -q
```

Network is not required. Playwright harvest is monkeypatched. Azurite tests are marked `integration` and skip unless `AZURE_STORAGE_CONNECTION_STRING` is set.

CI runs these checks, and fails when coverage of `src/` drops under 80 percent:

```bash
python3 -m pip install -e ".[dev,azure]"
ruff check .
ruff format . --check
pytest -m "not integration" --cov=src --cov-report=term-missing --cov-report=html --cov-fail-under=80
```

The report lands in `htmlcov/index.html`. Without the `azure` extra the Blob tests skip. The workflows are described in [`CI-CD.md`](../CI-CD.md#xtra-cli).

## Docker

```bash
docker build -t xtra-cli .
docker run --rm xtra-cli --version
docker run --rm -e AZURE_STORAGE_CONNECTION_STRING xtra-cli catalog crawl \
  --with-playwright --url https://catalog.brookdalecc.edu --limit 5 \
  --target-uri azure://https://ACCOUNT.blob.core.windows.net/xtra
```

The entrypoint is `xtra`. The image carries Chrome, Playwright's chromium, and the `azure` extra, but not `crawl4ai`. It runs as uid 1001 in `/data`, so a relative `--target-uri ./xtra-cache` lands in a volume mounted there. An environment saved with `xtra environment set` lives only as long as the container unless `/home/xtra/.xtra` is mounted, so prefer `--target-uri`.

The CLI is installed editable from the source tree on purpose: `src/lib/` is not a package, so a wheel cannot import the engine discovery and crawl use. On arm64 build with `--build-arg PLAYWRIGHT_BROWSERS=chromium`, because Google ships Chrome for amd64 only.

## Non-goals

- Invent `expected` values, CTIDs, or `human_signed`
- Publish to the Credential Registry
- LLM classification or extraction (the `--with-ai-agent` flags are stubs)
- Zip or pack a catalog run
- Normalize, classify, or template-match inside the crawler
- Decide what a page is with a model: discovery is rules in one file
