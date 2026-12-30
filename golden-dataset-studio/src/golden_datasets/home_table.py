"""The home page's numbers, kept in one small file (`home-table.json` in the Studio's root) and refreshed behind the
page, so no visit reads an annotation log or an extraction (docs/qrspi/home-lazy-load/summary-file.md).

They trade accuracy for speed: a number can be about a minute behind a label made in the Studio, and up to SWEEP
seconds behind one written by something else. Saving a label only marks its catalog as due (`touch`, no I/O). A
background thread recounts the due catalogs one at a time in a process of its own, at low priority, so neither
labelling nor a page waits for a count, and the memory a count takes goes back when the process ends.

`golden-datasets home-table` counts them from the command line: once before the first deploy, or after a bulk write.
"""

from __future__ import annotations

import itertools
import json
import multiprocessing
import os
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed

from . import classes, layout, manifest, telemetry
from .context import Ctx
from .errors import ConflictError, UserError
from .profiles import role_of, roles
from .storage import Root, open_root

VERSION = 1          # of the file's shape and of how its numbers are counted: another version's numbers are recounted
SETTLE = 60.0        # a label's catalog is recounted this long after it: once a minute at most, however fast the labels
SWEEP = 300.0        # look this often for logs and rule runs that something other than this server wrote
MAX_AGE = 3600.0     # recount a catalog people label at least this often (a published dataset, a score, a role)
TICK = 1.0
PER_PROCESS = 8      # catalogs one process counts before a new one takes over (its memory goes back)
SAVE_EVERY = 15.0
ASKED = float("-inf")  # `after` for a catalog a visitor is looking at and that has no numbers: before all others

Key = tuple[str, str]  # (catalog folder, class)


# =====================================================================================================
# Counting one catalog
# =====================================================================================================
def count_catalog(root_uri: str, catalog: str, slugs: list[str]) -> dict[str, dict]:
    """class → its entry. Runs in a process of its own: it loads extractions and logs, and keeps nothing."""
    root = open_root(root_uri)
    return {cls: _count_class(Ctx(root, catalog, manifest_ttl=60.0, cls=cls)) for cls in slugs}


def _count_class(ctx: Ctx) -> dict:
    from . import rule_counts, scores
    from .review import LOADER, human_reviewed_counts

    log = LOADER.log(ctx)
    events = log.events()
    entry = {"v": VERSION, "code": rule_counts.CODE, "who": rule_counts.roles_used(events, roles(ctx.root)), "at": time.time(), "ext": ctx.latest_extraction(), "log": log.offset,
             **_events_by_role(ctx, events), **_rules(ctx, events),
             "expert_values": dict(human_reviewed_counts(ctx.root, [ctx.catalog], lambda _c: ctx))}
    try:
        cols = scores.column_statuses(ctx)
        entry |= {"columns": cols, "coverage": scores.coverage(cols, ctx.cls), "score": _scores(ctx)}
    except (UserError, FileNotFoundError) as exc:
        entry |= {"columns": {}, "coverage": 0, "score": {}, "error": str(exc)}
    rule_counts.refresh(ctx)
    return entry


def _events_by_role(ctx: Ctx, events: list[dict]) -> dict:
    """How much each role wrote here (verdicts, comments, approvals). The home page lists the catalogs experts wrote
    most in first; the inbox skips the logs its recipients wrote nothing in."""
    who = roles(ctx.root)
    n = Counter(role_of(e, who) for e in events)
    return {"expert_events": n["sme"], "by_role": {r: n[r] for r in ("sme", "engineer")}}


def _rules(ctx: Ctx, events: list[dict]) -> dict:
    """The latest ruleset's version, how many rules it has and how many are approved (a home page card's counts)."""
    from .server.routes_review import approved_count

    versions = ctx.ruleset_versions()
    ruleset = ctx.ruleset(versions[-1]) if versions else {"version": None, "rules": []}
    return {"ruleset": ruleset["version"], "rules": len(ruleset["rules"]), "approved": approved_count(ruleset, events)}


def _scores(ctx: Ctx) -> dict:
    """basis → the latest score. Without xtra's outputs to look in there is none: the counts still show."""
    from . import scores

    try:
        return {b: scores.latest_score(ctx, b) for b in scores.BASES}
    except (UserError, FileNotFoundError):
        return {}


def _start_process() -> None:
    os.environ["GOLDEN_DATASETS_SNAPSHOT_BUDGET"] = "0"  # hold as few extractions as the loader allows
    if hasattr(os, "nice"):
        os.nice(10)  # requests come first


def count_all(root_uri: str, work: dict[str, list[str]], workers: int = 1) -> Iterable[tuple[str, dict | None, str]]:
    """(catalog, its classes' entries, the error if it couldn't be counted), as each is done. New processes every few
    catalogs, so memory goes back; the pool's own max_tasks_per_child can hang once all its processes have ended."""
    for some in itertools.batched(work.items(), workers * PER_PROCESS):
        with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                                 initializer=_start_process) as pool:
            jobs = {pool.submit(count_catalog, root_uri, c, slugs): c for c, slugs in some}
            for job in as_completed(jobs):
                exc = job.exception()
                yield jobs[job], None if exc else job.result(), f"{type(exc).__name__}: {exc}" if exc else ""


# =====================================================================================================
# The table
# =====================================================================================================
class HomeTable:
    """The numbers in memory, the file they came from, and the thread that refreshes them. `on` once that thread
    runs; a server without it (tests, read-only harnesses) works the numbers out in the request, as before."""

    def __init__(self, root: Root, entries_of: Callable[[], list[dict]]):
        self.root, self.entries_of = root, entries_of
        self.on = False
        self._table: dict[Key, dict] = {}
        self._due: dict[Key, float] = {}  # when to recount (time.monotonic)
        self._lock = threading.Lock()
        self._swept = self._saved = float("-inf")
        self._unsaved = False

    # -- what requests read and say (no I/O) ------------------------------------------------------------
    def get(self, catalog: str, cls: str) -> dict | None:
        return self._table.get((catalog, cls))

    def summary(self, catalog: str, cls: str, basis: str) -> dict:
        """The catalog's part of `/catalogs-summary`. Not counted yet: `pending`, and it is counted next."""
        e = self.get(catalog, cls)
        if e is None:
            self.touch(catalog, cls, after=ASKED)
            return {"columns": {}, "coverage": 0, "score": None, "pending": True}
        out = {"columns": e["columns"], "coverage": e["coverage"], "score": e["score"].get(basis)}
        return out | ({"error": e["error"]} if e.get("error") else {})

    def expert_values(self, catalogs: list[str], cls: str) -> Counter:
        """rule_id → values experts reviewed over these catalogs (what `review.human_reviewed_counts` reads the logs
        for): it only orders columns and rules."""
        total: Counter = Counter()
        for c in catalogs:
            total.update((self.get(c, cls) or {}).get("expert_values") or {})
        return total

    def expert_events(self, catalog: str) -> int:
        return sum((self.get(catalog, cls) or {}).get("expert_events", 0) for cls in classes.SLUGS)

    def none_by(self, role: str, catalog: str, cls: str) -> bool:
        """Nobody of this role wrote anything in the catalog's class, as of its count, and nothing was labelled here
        since. False when the table can't tell."""
        e = self.get(catalog, cls) if self.on else None
        return bool(e) and (catalog, cls) not in self._due and e.get("by_role", {}).get(role) == 0

    def touch(self, catalog: str, cls: str, after: float = SETTLE) -> None:
        """Recount this catalog's class soon. Labels that follow before then join the same count."""
        at = time.monotonic() + after
        with self._lock:
            self._due[(catalog, cls)] = min(at, self._due.get((catalog, cls), at))

    # -- the background thread --------------------------------------------------------------------------
    def start(self) -> None:
        self.load()
        self.on = True
        threading.Thread(target=self._loop, name="home-table", daemon=True).start()

    def load(self) -> None:
        try:
            doc = self.root.read_json(layout.HOME_TABLE)
        except (FileNotFoundError, json.JSONDecodeError):
            return
        self._table = {tuple(k.split("|")): e for k, e in doc.get("entries", {}).items() if e.get("v") == VERSION}

    def _loop(self) -> None:
        while True:
            try:
                self.tick()
            except Exception as exc:  # noqa: BLE001 - the next tick tries again; the page keeps the last numbers
                print(f"home table: {type(exc).__name__}: {exc}")
            time.sleep(TICK)

    def tick(self) -> None:
        if time.monotonic() - self._swept > SWEEP:
            self._swept = time.monotonic()
            self.sweep()
        work = self._take_due()
        if work:
            self.count(work)

    def sweep(self) -> list[Key]:
        """Mark what changed behind this server's back as due: the catalogs people label first."""
        found = {(e["catalog"], cls): latest_run(e, cls) for e in sorted(self.entries_of(), key=manifest.engineer_only)
                 for cls in classes.SLUGS}
        keys = [(k, ext) for k, ext in found.items() if ext]
        with ThreadPoolExecutor(8) as pool:
            stale = [k for (k, _), old in zip(keys, pool.map(lambda x: self._stale(*x), keys), strict=True) if old]
        for catalog, cls in stale:
            self.touch(catalog, cls, after=0.0)
        return stale

    def _stale(self, key: Key, ext: str) -> bool:
        from . import rule_counts

        e = self._table.get(key)
        if e is not None and e.get("who", {}) != rule_counts.roles_now(e.get("who", {}), roles(self.root)):
            return True  # someone's role changed
        if e is None or e.get("code") != rule_counts.CODE or e["ext"] != ext or (e["expert_events"] and time.time() - e["at"] > MAX_AGE):
            return True
        st = self.root.stat(layout.annotations(*key))
        return e["log"] != (st.size if st else 0)

    def _take_due(self) -> dict[str, list[str]]:
        """The next few due catalogs (all of a catalog's due classes together): those a visit asked for or people
        label first, a few at a time so a new label or visit doesn't wait behind a long sweep."""
        now = time.monotonic()
        with self._lock:
            due = [k for k, at in self._due.items() if at <= now]
            due.sort(key=lambda k: (self._due[k] != ASKED, -self.expert_events(k[0]), self._due[k]))
            work: dict[str, list[str]] = {}
            for catalog, cls in due:
                if catalog in work or len(work) < PER_PROCESS:
                    work.setdefault(catalog, []).append(cls)
                    del self._due[(catalog, cls)]
        return work

    def count(self, work: dict[str, list[str]], workers: int = 1, say: Callable[[str], None] = print) -> None:
        with telemetry.span("home.count", {"ce.catalogs.count": len(work)}):
            for catalog, got, error in count_all(self.root.uri, work, workers):
                if error:
                    say(f"home table ({catalog}): {error}")
                    continue
                self._table.update({(catalog, cls): e for cls, e in got.items()})
                self._unsaved = True
                self.save(SAVE_EVERY)
        self.save()

    def save(self, at_most_every: float = 0.0) -> None:
        if not self._unsaved or time.monotonic() - self._saved < at_most_every:
            return
        doc = {"version": VERSION, "entries": {"|".join(k): e for k, e in sorted(self._table.items())}}
        try:
            self.root.write_json(layout.HOME_TABLE, doc)
        except (ConflictError, PermissionError) as exc:
            print(f"home table: not saved: {exc}")  # a read-only root: the numbers stay in memory
        self._saved, self._unsaved = time.monotonic(), False


def latest_run(entry: dict, cls: str) -> str | None:
    """The class's latest rule run on the catalog's current crawl (`Ctx.latest_extraction`, from the manifest entry)."""
    crawl = next((c for c in entry["crawls"] if c["crawl"] == entry.get("current_crawl")), None)
    runs = manifest.crawl_class(crawl, cls, create=False)["extractions"] if manifest.has_rules(entry, cls) else []
    return max(runs, key=lambda e: (e["ruleset_version"], e["extraction"]))["extraction"] if runs else None


# =====================================================================================================
# CLI
# =====================================================================================================
def cmd_home_table(args) -> int:
    root = open_root(args.root)
    table = HomeTable(root, lambda: manifest.load(root)[0].get("catalogs", []))
    table.load()
    stale = table.sweep()
    work: dict[str, list[str]] = {}
    for catalog, cls in stale:
        work.setdefault(catalog, []).append(cls)
    print(f"{len(stale)} counts to refresh in {len(work)} catalogs")
    table.count(work, workers=args.workers)
    print(f"{layout.HOME_TABLE}: {len(table._table)} counts")
    return 0
