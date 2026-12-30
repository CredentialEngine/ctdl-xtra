"""The review inbox (review-inbox spec): rows of the Rules tab sent to a role (SMEs or engineers) by a person, an AI
reviewer or a script, each with a comment that says why.

An item is a regular comment with `sent_to: "sme" | "engineer"` in the catalog's annotation log, so the row's comment
cell, its author and the "discussed first" order work as for any comment. So that the inbox opens without reading every
catalog's log, the root keeps a small index outside the manifest (like findings):

    review-inbox/items.jsonl         append-only: one line per send (a row sent again to the same role is one item;
                                     the later line wins its time, sender and comment)
    review-inbox/reads.jsonl         append-only: {item, person, kind: opened | read, at}
    review-inbox/batches/<id>.json   written once per CLI batch: its order, seed, sample strata and weights

States, for the people of the recipient role:
- Answered: someone of the role put ✓ or ✕ on the row after it was sent (shared by the role);
- Replied: someone of the role commented on the row after it was sent (shared);
- Read: this person marked it read (per person); Open: this person opened it; Unread: neither.
Only people count: an AI's events never answer an item. "To review" = unread or open.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, datetime

from . import layout
from .errors import UserError
from .log import AnnotationLog, new_id
from .storage import Root

ROLES = ("sme", "engineer")
DIR = "review-inbox"
ITEMS = f"{DIR}/items.jsonl"
#: Items a page gets per sender role, of those to review and of the rest: the newest. 107,000 of them were 143 MB.
SHOWN = 200
TO_REVIEW = ("unread", "open")
_INDEXES: dict[tuple[str, str], AnnotationLog] = {}  # (root, path) → its reader, which reads only what was appended
_FOLDED: dict[str, tuple[int | None, dict]] = {}  # root → the size of the items file, its items by recipient role
READS = f"{DIR}/reads.jsonl"
READ_KINDS = ("opened", "read")
ROLE_WORD = {"sme": "SMEs", "engineer": "engineers"}
SAMPLER = "properties-proportional-floor3-v1"
FLOOR = 3
MAX_RUN = 3
REDRAWS = 20
VERDICTS = ("rule-right", "judge-right", "both-wrong", "unsure")

#: (catalog, class) → that catalog's annotation events
EventsOf = Callable[[str, str], list[dict]]


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- the index --------------------------------------------------------------------------------------------------


def item_id(catalog: str, cls: str, rule_id: str, row_key: str, to: str) -> str:
    """One item per row and role: sending a row again to the same role finds the same item."""
    h = hashlib.sha1(f"{catalog}|{cls}|{rule_id}|{row_key}|{to}".encode()).hexdigest()[:12]
    return f"it-{h}"


def index_line(event: dict, cls: str, batch: str | None = None, prop: str | None = None) -> dict:
    """The index line for a comment with `sent_to` that was just appended to a catalog's log."""
    t = event["target"]
    row_key = t.get("occurrence_key") or t.get("page_stem") or ""
    return {"id": item_id(event["catalog"], cls, t.get("rule_id") or "", row_key, event["sent_to"]),
            "catalog": event["catalog"], "class": cls, "rule_id": t.get("rule_id"), "property": prop, "kind": t.get("kind"),
            "row_key": row_key, "occurrence_key": t.get("occurrence_key"),
            "record_id": t.get("record_external_identifier"), "page_stem": t.get("page_stem"),
            "value": t.get("value_seen"), "by": event["author"], "by_role": event.get("author_role"),
            "to": event["sent_to"], "at": event["at"], "comment": event["annotation_id"],
            "note": event.get("note"), "batch": batch}


def add(root: Root, lines: Iterable[dict]) -> None:
    data = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)
    if data:
        root.append(ITEMS, data.encode())


def items(root: Root, to: str | None = None) -> list[dict]:
    """Every item (its latest send), newest first; `first_at` is when it was first sent, `sends` how many times. Kept
    until the index grows: people's Studios ask every minute, and it can hold 100,000 items. Don't change the dicts."""
    log = _index(root, ITEMS)
    lines = log.events()
    size, found = _FOLDED.get(root.uri, (None, {}))
    if size != log.offset or not log.offset:
        found = _fold(lines)
        _FOLDED[root.uri] = (log.offset, found)
    return found.get(to, [])


def _fold(lines: list[dict]) -> dict[str | None, list[dict]]:
    """recipient role → its items, and None → every item."""
    latest: dict[str, dict] = {}
    for x in lines:
        was = latest.get(x["id"], {})
        latest[x["id"]] = {**x, "first_at": was.get("first_at") or x["at"], "sends": was.get("sends", 0) + 1}
    every = sorted(latest.values(), key=_order_key)
    return {None: every, **{to: [x for x in every if x["to"] == to] for to in {x["to"] for x in every}}}


def _order_key(x: dict) -> tuple:
    """Newest send first; a batch keeps its own order (`seq`), sent all at once."""
    return (_neg(x["at"]), x.get("batch") or "", x.get("seq", 0))


def _neg(at: str) -> str:
    return "".join(chr(0x10FFFF - ord(c)) for c in at)


def mark(root: Root, ids: list[str], person: str, kind: str) -> int:
    if kind not in READ_KINDS:
        raise UserError(f"kind must be one of {', '.join(READ_KINDS)}")
    if not person:
        raise UserError("say who reads them")
    at, sends = now(), {x["id"]: x["sends"] for x in items(root)}
    lines = [{"item": i, "person": person, "kind": kind, "at": at, "sends": sends.get(i, 0)} for i in dict.fromkeys(ids)]
    if lines:
        root.append(READS, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines).encode())
    return len(lines)


def reads(root: Root, person: str | None) -> dict[str, dict[str, int]]:
    """item → {opened: n, read: n}, for one person: the latest send of the item each one saw (1 = the first send)."""
    out: dict[str, dict[str, int]] = defaultdict(dict)
    if not person:
        return out
    for x in _index(root, READS).events():
        if x.get("person") == person and x.get("kind") in READ_KINDS:
            out[x["item"]][x["kind"]] = max(x.get("sends", 0), out[x["item"]].get(x["kind"], 0))
    return out


# --- states -----------------------------------------------------------------------------------------------------


def answers(its: list[dict], events_of: EventsOf, roles: dict[str, str]) -> dict[str, dict]:
    """item id → {state: answered | replied, by, at, verdict}: the first event by someone of the recipient role on the
    item's row after it was (last) sent, else nothing. Reads only the logs of the catalogs that have items."""
    from .profiles import role_of

    out: dict[str, dict] = {}
    for (catalog, cls), group in _by_catalog_class(its).items():
        try:
            events = events_of(catalog, cls)
        except Exception:  # a catalog that is gone or can't be read: its items show as not answered
            continue
        on_row = _live_rows(events)
        for x in group:
            hit = _answer(x, on_row.get((x["rule_id"], x["row_key"]), []), roles, role_of)
            if hit:
                out[x["id"]] = hit
    return out


def _by_catalog_class(its: list[dict]) -> dict[tuple, list[dict]]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for x in its:
        groups[(x["catalog"], x["class"])].append(x)
    return groups


def _live_rows(events: list[dict]) -> dict[tuple, list[dict]]:
    """A catalog's events not superseded or cleared by a reset, by row."""
    from .review import cleared_by_resets

    gone = {e["supersedes"] for e in events if e.get("supersedes")} | cleared_by_resets(events)
    on_row: dict[tuple, list[dict]] = defaultdict(list)
    for e in events:
        if e.get("annotation_id") not in gone:
            on_row[_row_of(e)].append(e)
    return on_row


def _row_of(e: dict) -> tuple:
    t = e.get("target") or {}
    return (t.get("rule_id"), t.get("occurrence_key") or t.get("page_stem") or "")


def _answer(x: dict, events: list[dict], roles: dict[str, str], role_of) -> dict | None:
    for e in sorted(events, key=lambda e: e["at"]):
        if e["at"] < x["at"] or e.get("annotation_id") == x["comment"] or role_of(e, roles) != x["to"]:
            continue
        if e["type"] == "verdict" and e.get("verdict") in ("correct", "wrong", "missing", "question"):
            return {"state": "answered", "by": e["author"], "at": e["at"], "verdict": e["verdict"]}
        if e["type"] == "comment" and not e.get("sent_to"):
            return {"state": "replied", "by": e["author"], "at": e["at"], "verdict": None}
    return None


def state_of(x: dict, answer: dict | None, mine: dict[str, int]) -> str:
    """answered | replied | read | open | unread. A read or an open of an earlier send doesn't count."""
    if answer:
        return answer["state"]
    if mine.get("read", 0) >= x["sends"]:
        return "read"
    if mine.get("opened", 0) >= x["sends"]:
        return "open"
    return "unread"


def inbox(root: Root, to: str, person: str | None, events_of: EventsOf, roles: dict[str, str]) -> dict:
    """A role's inbox as `person` sees it: items newest first, each with its state; counts per sender role."""
    if to not in ROLES:
        raise UserError(f"to must be one of {', '.join(ROLES)}")
    out, unread = [], 0
    to_review, listed = Counter(), Counter()  # by sender role; by sender role and whether it is still to review
    for x, state, answer in _states(root, to, person, events_of, roles):
        sender, todo = sender_role(x), state in TO_REVIEW
        to_review[sender] += todo
        unread += state == "unread"
        listed[(sender, todo)] += 1
        if listed[(sender, todo)] <= SHOWN:
            out.append({**x, "state": state, "answer": answer, "from": sender})
    return {"to": to, "items": out, "to_review": sum(to_review.values()), "unread": unread,
            "from": {r: to_review[r] for r in ("ai", "engineer", "sme")}, "left_out": sum(listed.values()) - len(out)}


def _states(root: Root, to: str, person: str | None, events_of: EventsOf, roles: dict[str, str]) -> Iterable[tuple]:
    """(item, its state for this person, its answer), newest first."""
    its = items(root, to)
    done, mine = answers(its, events_of, roles), reads(root, person)
    return ((x, state_of(x, done.get(x["id"]), mine.get(x["id"], {})), done.get(x["id"])) for x in its)


def still_to_review(root: Root, to: str, person: str, sender: str, events_of: EventsOf, roles: dict[str, str]) -> list[str]:
    """The ids "Mark all from AI as read" marks: every one, not only those the page was sent."""
    return [x["id"] for x, state, _ in _states(root, to, person, events_of, roles)
            if state in TO_REVIEW and sender_role(x) == sender]


def sender_role(x: dict) -> str:
    """ai | engineer | sme: who sent it, by role (the From filter has no names)."""
    r = x.get("by_role")
    return r if r in ("ai", "engineer", "sme") else "engineer"


# --- sending from the CLI -----------------------------------------------------------------------------------------


def read_items_file(path: str) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    need = ("catalog", "class", "rule_id", "row", "message")
    problems = []
    for i, r in enumerate(rows, start=2):
        missing = [k for k in need if not (r.get(k) or "").strip()]
        if missing:
            problems.append(f"line {i}: no {', '.join(missing)}")
        v = (r.get("ai_verdict") or "").strip()
        if v and v not in VERDICTS:
            problems.append(f"line {i}: ai_verdict must be one of {', '.join(VERDICTS)}")
    if problems:
        raise UserError("the items file has problems:\n  " + "\n  ".join(problems))
    return [{k: (v or "").strip() for k, v in r.items() if k} for r in rows]


def find_row(rows: list[dict], want: str) -> dict | None:
    """A row as `?row=` finds it: its key, occurrence key, record id (with or without a space, any case), page stem."""
    for name in ("key", "occurrence_key", "record_external_identifier", "page_stem"):
        for r in rows:
            if r.get(name) == want:
                return r
    if "@" not in want:
        f = want.replace(" ", "").upper()
        for r in rows:
            if (r.get("record_external_identifier") or "").replace(" ", "").upper() == f:
                return r
    return None


def target_kind(rule: dict) -> str:
    return {"property": "match", "locator": "occurrence"}.get(rule.get("kind"), "page")


def sample(cands: list[dict], n: int, seed: str) -> tuple[list[dict], dict]:
    """Proportional by property (`rule_id`), at least FLOOR each (a property with FLOOR or fewer is taken whole);
    inside a property, round-robin over catalogs in a seeded order. Returns the draw and its strata (N, n, weight)."""
    by_prop: dict[str, list[dict]] = defaultdict(list)
    for c in cands:
        by_prop[c["rule_id"]].append(c)
    want = _wanted(by_prop, n, len(cands))
    out, strata = [], {}
    for p, rs in sorted(by_prop.items()):
        drawn = _draw(rs, want[p], seed)
        out += drawn
        strata[p] = {"N": len(rs), "n": len(drawn), "weight": len(rs) / len(drawn) if drawn else 0}
    return out, strata


def _draw(rs: list[dict], want: int, seed: str) -> list[dict]:
    """`want` rows of one property: round-robin over its catalogs, both in a seeded order."""
    from .facets import shuffle

    keyed = {_cand_key(r): r for r in rs}
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for k in shuffle(list(keyed), seed):
        by_cat[keyed[k]["catalog"]].append(keyed[k])
    cats = [by_cat[c] for c in shuffle(list(by_cat), seed)]
    return _round_robin(cats)[:want]


def _wanted(by_prop: dict[str, list[dict]], n: int, total: int) -> dict[str, int]:
    """How many rows each property gets: proportional, at least FLOOR, trimmed until the sum fits n."""
    want = {p: min(len(rs), max(FLOOR, round(n * len(rs) / total))) for p, rs in by_prop.items()}
    while sum(want.values()) > n and any(want[p] > min(FLOOR, len(by_prop[p])) for p in want):
        p = max((p for p in want if want[p] > min(FLOOR, len(by_prop[p]))), key=lambda p: want[p] - n * len(by_prop[p]) / total)
        want[p] -= 1
    return want


def _round_robin(lists: list[list[dict]]) -> list[dict]:
    out, i = [], 0
    while any(i < len(x) for x in lists):
        out += [x[i] for x in lists if i < len(x)]
        i += 1
    return out


def _cand_key(c: dict) -> str:
    return f"{c['catalog']}|{c['class']}|{c['rule_id']}|{c['row']}"


def block_order(its: list[dict], seed: str) -> list[dict]:
    """Catalogs in a seeded random order, each catalog's items in a random order as one block; a block with a run of
    more than MAX_RUN items sharing a property or an AI verdict is drawn again (up to REDRAWS tries)."""
    from .facets import shuffle

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for x in its:
        by_cat[x["catalog"]].append(x)
    out = []
    for cat in shuffle(list(by_cat), seed):
        keyed = {_cand_key(x): x for x in by_cat[cat]}
        block = []
        for t in range(REDRAWS + 1):
            block = [keyed[k] for k in shuffle(list(keyed), f"{seed}:{cat}:{t}")]
            if not _long_run(block):
                break
        out += block
    return out


def _long_run(block: list[dict]) -> bool:
    for field in ("rule_id", "ai_verdict"):
        run = 1
        for a, b in zip(block, block[1:]):
            run = run + 1 if a.get(field) and a.get(field) == b.get(field) else 1
            if run > MAX_RUN:
                return True
    return False


def send(root: Root, cands: list[dict], to: str, by: str, role: str, *, title: str | None = None,
         n: int | None = None, order: str = "blocks", seed: str | None = None, skip_golden: bool = False,
         dry_run: bool = False, log=print) -> dict:
    """Resolve every row, then (unless dry) post one comment with `sent_to` on each and write the batch."""
    _check_send_args(to, by, role)
    seed = seed or new_id("seed")
    resolved = resolve(root, cands)
    golden = [x for x in resolved if x["golden"]]
    resolved, strata = _select(resolved, n, seed, skip_golden)
    resolved = _ordered(resolved, order, seed)
    batch_id = new_id("ib")
    doc = _batch_doc(batch_id, (title, to, by, role, seed, order), cands, resolved, strata, len(golden), skip_golden)
    if dry_run:
        return {**doc, "dry_run": True}
    return _write_batch(root, doc, _post_comments(root, resolved, to, by, role, batch_id))


def _write_batch(root: Root, doc: dict, lines: list[dict]) -> dict:
    """Name each row's item in the batch file, write it, then index the items."""
    for i, line in enumerate(lines):
        doc["items"][i]["item"] = line["id"]
    root.write_json(f"{DIR}/batches/{doc['id']}.json", doc)
    add(root, lines)
    return doc


def _check_send_args(to: str, by: str, role: str) -> None:
    if to not in ROLES:
        raise UserError(f"--to must be one of {', '.join(ROLES)}")
    if role not in ("ai", "engineer", "sme"):
        raise UserError("--role must be ai, engineer or sme")
    if not by:
        raise UserError("say who sends them (--by)")


def _select(resolved: list[dict], n: int | None, seed: str, skip_golden: bool) -> tuple[list[dict], dict | None]:
    """Leave out golden rows if asked, then draw `n` by property if there are more rows than that."""
    if skip_golden:
        resolved = [x for x in resolved if not x["golden"]]
    if n is not None and n < len(resolved):
        return sample(resolved, n, seed)
    return resolved, None


def _ordered(rows: list[dict], order: str, seed: str) -> list[dict]:
    if order == "blocks":
        return block_order(rows, seed)
    if order != "given":
        raise UserError("--order must be blocks or given")
    return rows


def _batch_doc(batch_id: str, head: tuple, cands: list[dict], resolved: list[dict], strata: dict | None,
               golden_named: int, skip_golden: bool) -> dict:
    """The batch file: its order, seed, sample strata and the rows in the order they were sent."""
    title, to, by, role, seed, order = head
    return {"id": batch_id, "title": title, "to": to, "by": by, "by_role": role, "at": now(), "seed": seed,
            "order": order, "sampler": SAMPLER if strata else None, "floor": FLOOR if strata else None,
            "strata": strata, "candidates": len(cands),
            "candidates_hash": hashlib.sha1("\n".join(sorted(_cand_key(c) for c in cands)).encode()).hexdigest(),
            "golden_named": golden_named, "skipped_golden": skip_golden,
            "items": [{k: x[k] for k in ("catalog", "class", "rule_id", "row", "row_key", "record_id", "page_stem",
                                         "value", "ai_verdict", "golden")} for x in resolved]}


def resolve(root: Root, cands: list[dict]) -> list[dict]:
    """Each candidate's row in its catalog's latest extraction; every problem at once, nothing sent if any."""
    from .context import Ctx
    from .review import LOADER

    out, problems = [], []
    for (catalog, cls), group in _by_catalog_class(cands).items():
        try:
            ctx = Ctx(root, catalog, cls=cls)
            rv = LOADER.review(ctx, ctx.latest_extraction())
        except Exception as e:  # noqa: BLE001 - every problem is listed
            problems += [f"{catalog} ({cls}): {e}"]
            continue
        found = (_resolve_one(rv, catalog, c, has_golden(ctx), problems) for c in group)
        out += [f for f in found if f]
    _raise_problems(problems)
    return out


def _raise_problems(problems: list[str]) -> None:
    if problems:
        raise UserError(f"{len(problems)} row{'' if len(problems) == 1 else 's'} can't be sent; nothing was sent:\n  "
                        + "\n  ".join(problems))


def _resolve_one(rv, catalog: str, c: dict, golden: bool, problems: list[str]) -> dict | None:
    """One candidate with its row's fields; a problem is added to `problems` and gives None."""
    rule = rv.snap.rules.get(c["rule_id"])
    if rule is None:
        problems.append(f"{catalog}: no rule {c['rule_id']}")
        return None
    r = find_row(rv.snap.rows(c["rule_id"]), c["row"])
    if r is None:
        problems.append(f"{catalog} {c['rule_id']}: no row {c['row']}")
        return None
    return {**c, "ai_verdict": c.get("ai_verdict") or None, "kind": target_kind(rule),
            "occurrence_key": r.get("occurrence_key"), "record_id": r.get("record_external_identifier"),
            "page_stem": r.get("page_stem"), "row_key": r.get("occurrence_key") or r.get("page_stem"),
            "value": r.get("value"), "golden": golden}


def has_golden(ctx) -> bool:
    try:
        return bool(ctx.root.list_dirs(f"{layout.crawl_class_dir(ctx.catalog, ctx.crawl, ctx.cls)}/golden"))
    except Exception:  # noqa: BLE001 - no crawl yet: no golden dataset
        return False


def _comment_event(x: dict, by: str, role: str) -> dict:
    return {"type": "comment", "author": by, "author_role": role, "note": x["message"],
            "target": {"kind": x["kind"], "rule_id": x["rule_id"], "occurrence_key": x["occurrence_key"],
                       "page_stem": x["page_stem"]}}


def _post_comments(root: Root, its: list[dict], to: str, by: str, role: str, batch_id: str) -> list[dict]:
    """One comment per item, in the catalog's log, filled in as the Studio fills one; their index lines, in order."""
    lines = []
    for seq, x in enumerate(its):
        full, prop = _post_comment(root, x, to, by, role)
        lines.append({**index_line(full, x["class"], batch_id, prop), "seq": seq})
    return lines


def _post_comment(root: Root, x: dict, to: str, by: str, role: str) -> tuple[dict, str | None]:
    """Append one item's comment to its catalog's log; the full event and the rule's property label."""
    from .context import Ctx
    from .review import LOADER
    from .server.routes_review import _full_event, _target

    ctx = Ctx(root, x["catalog"], cls=x["class"])
    rv = LOADER.review(ctx, ctx.latest_extraction())
    event = _comment_event(x, by, role)
    full = {**_full_event(rv, event, _target(rv, event)), "sent_to": to}
    log = LOADER.log(ctx)
    log.append(full)
    log.refresh()
    return full, rv.snap.rules[x["rule_id"]].get("property_label")


# --- reading batches back ---------------------------------------------------------------------------------------


def batches(root: Root) -> list[dict]:
    out = []
    for path in root.list(f"{DIR}/batches/"):
        if path.endswith(".json"):
            out.append(root.read_json(path))
    return sorted(out, key=lambda b: b["at"], reverse=True)


def batch(root: Root, batch_id: str) -> dict:
    try:
        return root.read_json(f"{DIR}/batches/{batch_id}.json")
    except FileNotFoundError:
        raise UserError(f"no batch {batch_id}") from None


def results(root: Root, batch_id: str, events_of: EventsOf, roles: dict[str, str]) -> dict:
    """Each item's state and answer; per property: answered, ✓ share with its Wilson 95% range."""
    b = batch(root, batch_id)
    its = {x["id"]: x for x in items(root, b["to"]) if x.get("batch") == batch_id}
    done = answers(list(its.values()), events_of, roles)
    rows = []
    for x in b["items"]:
        a = done.get(x.get("item") or "")
        rows.append({**x, "state": a["state"] if a else "to review", "verdict": a and a["verdict"],
                     "by": a and a["by"]})
    return {"batch": b, "items": rows, "properties": _per_property(rows),
            "counts": dict(Counter(r["state"] for r in rows))}


def _per_property(rows: list[dict]) -> dict[str, dict]:
    per: dict[str, dict] = {}
    for r in rows:
        p = per.setdefault(r["rule_id"], {"items": 0, "answered": 0, "correct": 0, "replied": 0})
        p["items"] += 1
        p["answered"] += r["state"] == "answered" and r["verdict"] in ("correct", "wrong")
        p["correct"] += r["verdict"] == "correct"
        p["replied"] += r["state"] == "replied"
    for p in per.values():
        p["correct_range"] = wilson(p["correct"], p["answered"])
    return per


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float] | None:
    """The Wilson score interval for k of n, as fractions (0 of 3 → 0.00-0.56)."""
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


# --- files ------------------------------------------------------------------------------------------------------


def _index(root: Root, path: str) -> AnnotationLog:
    return _INDEXES.setdefault((root.uri, path), AnnotationLog(root, path))
