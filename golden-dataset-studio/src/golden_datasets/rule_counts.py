"""Each rule's status and "Annotated by" counts, kept in a small file per catalog and class (`rule-counts.json`), so the
Rules tab's list opens without loading an extraction (docs/qrspi/home-lazy-load/fast-open.md).

The numbers are exact. They are what `Review` works out, saved under the same key: the extraction, the one before it and
the rule's own live events. A rule someone labelled since has another key: its saved counts are not used, and the list
loads the extraction and works out that rule. The home table's background process writes the file (home_table.py), so
saving a label does nothing here.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import Counter, OrderedDict, defaultdict
from functools import cached_property
from pathlib import Path

import pyarrow.compute as pc

from . import layout, review
from .context import Ctx
from .errors import ConflictError
from .profiles import role_of, roles

#: The code that works the counts out. Another version's file is not used: it is written again.
CODE = hashlib.sha256(b"".join(Path(p).read_bytes() for p in (__file__, review.__file__))).hexdigest()[:12]
READ_AGAIN = 5.0  # seconds before a file that didn't have a rule's counts is looked at again
KEPT = 16         # reviews and files kept in memory: each is small


class RulesOnly(review.Snapshot):
    """An extraction's rules without its tables: enough to list the rules, given their counts."""

    def __init__(self, ctx: Ctx, ext: str):
        self.ctx, self.ext, self.meta = ctx, ext, ctx.extraction_meta(ext)
        self.ruleset_version = self.meta.get("ruleset_version")
        self.ruleset, self.rules = self._read_rules()
        self.settings = self.ruleset["settings"]

    @cached_property
    def labels_by_rule(self) -> dict[str, list[dict]]:
        """Which pages each page rule recognised: only read when someone commented on a page."""
        out: dict[str, list[dict]] = defaultdict(list)
        for label in self.ctx.table(self.ext, "page_labels").to_pylist():
            if label["matched"]:
                out[label["rule_id"]].append(label)
        return out


class PreviousRun:
    """What a review asks of the extraction before its own: the row keys each rule had there ("new in this version").
    Two columns, read when first asked for, instead of the whole extraction (seconds and hundreds of MB on WVU)."""

    def __init__(self, ctx: Ctx, ext: str):
        self.ctx, self.ext = ctx, ext
        self._keys: dict[str, frozenset[str]] = {}

    @cached_property
    def rules(self) -> dict[str, dict]:
        return self.ctx.ruleset_rules(self.ctx.extraction_meta(self.ext)["ruleset_version"])[1]

    @cached_property
    def _matches(self):
        """Each rule's first value on each course: the rows of a property rule."""
        t = self.ctx.read_table(self._file("matches"), ["rule_id", "occurrence_key", "value_index"])
        return t.filter(pc.equal(pc.fill_null(t["value_index"], 0), 0)).select(["rule_id", "occurrence_key"])

    @cached_property
    def _occurrences(self):
        return self.ctx.read_table(self._file("occurrences"), ["locator_rule_id", "occurrence_key"])

    @cached_property
    def _labels(self):
        t = self.ctx.read_table(self._file("page_labels"), ["rule_id", "page_stem", "matched"])
        return t.filter(t["matched"])

    def _file(self, table: str) -> str:
        return layout.extraction_file(self.ctx.catalog, self.ctx.crawl, self.ctx.cls, self.ext, table)

    def row_keys(self, rule_id: str) -> frozenset[str]:
        """The keys `Snapshot.rows(rule_id)` has on that extraction."""
        if rule_id not in self._keys:
            self._keys[rule_id] = self._read_keys(rule_id, self.rules[rule_id])
        return self._keys[rule_id]

    def _read_keys(self, rule_id: str, rule: dict) -> frozenset[str]:
        if rule["kind"] == "page":
            return _where(self._labels, "rule_id", rule_id, "page_stem")
        if rule["kind"] == "locator":
            return _where(self._occurrences, "locator_rule_id", rule_id, "occurrence_key")
        if rule["definition"].get("rule_type") == "none":
            return _where(self._occurrences, "locator_rule_id", rule["definition"]["locator"], "occurrence_key")
        return _where(self._matches, "rule_id", rule_id, "occurrence_key")


def _where(table, column: str, value: str, wanted: str) -> frozenset[str]:
    return frozenset(table.filter(pc.equal(table[column], value))[wanted].to_pylist())


# =====================================================================================================
# A review from saved counts
# =====================================================================================================
class SavedReview(review.Review):
    """A review whose every rule's counts are known already, over an extraction whose tables aren't loaded. It lists the
    rules, the "Annotated by" menu and the comments; a rule's rows need the loader's own `review`."""

    def __init__(self, ctx: Ctx, ext: str, events: list[dict]):
        snap = RulesOnly(ctx, ext)
        parent = snap.meta.get("parent_extraction")
        super().__init__(snap, events, PreviousRun(ctx, parent) if parent else None, roles(ctx.root))
        self._known: dict[str, tuple[dict, dict]] = {}

    def fill(self, saved: dict) -> bool:
        """Every rule's counts, from this process's caches or `saved`, the file's. False when one is in neither."""
        for rid in self.snap.rules:
            key = self._rule_key(rid)
            got = review.STATUS_CACHE.get(key), review.PEOPLE_CACHE.get(key)
            if None in got:
                got = _from_file(saved.get(rid), key)
                if got is None:
                    continue
                review._keep(review.STATUS_CACHE, key, got[0])  # the loader's review of this extraction uses them too
                review._keep(review.PEOPLE_CACHE, key, got[1])
            self._known[rid] = got
        return len(self._known) == len(self.snap.rules)

    def rule_status(self, rule_id: str, states: dict | None = None) -> dict:
        return dict(self._known[rule_id][0])

    def _people_entry(self, rule_id: str) -> dict:
        return self._known[rule_id][1]


_REVIEWS: OrderedDict[tuple, SavedReview] = OrderedDict()
_FILES: dict[tuple, tuple[float, dict]] = {}  # (root, catalog, class) → when it was read, its rules
_LOCK = threading.Lock()


def saved_review(ctx: Ctx, ext: str) -> SavedReview | None:
    """The review of this extraction from saved counts, or None when a rule has none that are current."""
    log = review.LOADER.log(ctx)
    events = log.events()
    key = (ctx.root.uri, ctx.catalog, ctx.cls, ctx.crawl, ext, log.offset, review.LOADER.generation)
    with _LOCK:
        if key in _REVIEWS:
            return _REVIEWS[key]
    rv = SavedReview(ctx, ext, events)
    if not (rv.fill({}) or rv.fill(_read(ctx, rv))):
        return None
    with _LOCK:
        _REVIEWS[key] = rv
        while len(_REVIEWS) > KEPT:
            _REVIEWS.popitem(last=False)
    return rv


def _read(ctx: Ctx, rv: SavedReview) -> dict:
    """The file's rules, when it is of this extraction, these roles and this code; {} otherwise."""
    key = (ctx.root.uri, ctx.catalog, ctx.cls)
    at, doc = _FILES.get(key, (float("-inf"), {}))
    if time.monotonic() - at > READ_AGAIN:
        try:
            doc = ctx.read_json(layout.rule_counts(ctx.catalog, ctx.cls), immutable=False)
        except (FileNotFoundError, json.JSONDecodeError):
            doc = {}
        if len(_FILES) > KEPT:
            _FILES.clear()
        _FILES[key] = (time.monotonic(), doc)
    return doc.get("rules", {}) if doc.get("of") == _of(rv) else {}


def _of(rv: review.Review) -> list:
    """What the whole file's counts depend on; each rule's own events are beside its counts (`events`)."""
    return [CODE, rv.snap.ctx.crawl, rv.snap.ext, rv.parent.ext if rv.parent else None, roles_used(rv.events, rv.roles)]


def roles_used(events: list[dict], who: dict[str, str]) -> dict[str, str | None]:
    """author → role, for the authors whose events don't say it: a change of one of these changes the counts."""
    return roles_now({e["author"] for e in events if not e.get("author_role")}, who)


def roles_now(authors, who: dict[str, str]) -> dict[str, str | None]:
    return {a: role_of({"author": a}, who) for a in sorted(authors)}


def _events_of(rule_key: tuple) -> str:
    return hashlib.sha256("\n".join(rule_key[-1]).encode()).hexdigest()[:16]


def _from_file(entry: dict | None, rule_key: tuple) -> tuple[dict, dict] | None:
    if entry is None or entry["events"] != _events_of(rule_key):
        return None
    p = entry["people"]
    return entry["status"], {**p, "values": Counter(p["values"]),
                             "counts": Counter({(by, verdict): n for by, verdict, n in p["counts"]})}


# =====================================================================================================
# Writing the file (the home table's process)
# =====================================================================================================
def refresh(ctx: Ctx) -> bool:
    """Write the file if a rule's counts in it aren't current. Works out only those rules. Whether it wrote."""
    ext = ctx.latest_extraction()
    if ext is None or saved_review(ctx, ext) is not None:
        return False
    rv = review.LOADER.review(ctx, ext)
    doc = {"of": _of(rv), "rules": {rid: _entry(rv, rid) for rid in rv.snap.rules}}
    try:
        ctx.root.write_text(layout.rule_counts(ctx.catalog, ctx.cls), json.dumps(doc, ensure_ascii=False))
    except (ConflictError, PermissionError) as exc:
        print(f"rule counts ({ctx.catalog}, {ctx.cls}): not saved: {exc}")
        return False
    return True


def _entry(rv: review.Review, rule_id: str) -> dict:
    status, people = rv.rule_status(rule_id), rv._people_entry(rule_id)
    counts = [[by, verdict, n] for (by, verdict), n in people["counts"].items() if n]
    return {"events": _events_of(rv._rule_key(rule_id)), "status": status,
            "people": {**people, "values": dict(people["values"]), "counts": counts}}
