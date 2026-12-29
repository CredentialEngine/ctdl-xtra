"""Scores (Evals spec §4): one extract output compared with one golden dataset by xtra's own scorer, and kept.

    <xtra>/<catalog>/<crawl>/extract/<output>/scores/<golden>/<class>/sc-NNNN/{score.json, values.parquet}

in xtra-cli's container (`xtra_paths`), beside the extract output it scored (approved item 21).

**The scorer** is xtra-cli's (`match_extraction_run`, a uv path dependency on `../xtra-cli`), called in-process with
two store adapters (`list_keys`, `get_json`, `describe_location`): `RecordsStore` reads an extract output's
`records/` where it is, and never writes; `GoldenStore` serves a golden dataset from memory, as the scorer reads it
(`<catalog>/<crawl>/<stem>/<stem>.json`). Nothing is written next to the records: the reports stay in memory.

**A golden dataset** is `ruleset-vN` (its version's two trees in the golden root), `human-reviewed` (the latest
version's trees as they are now: each expert verdict rewrites a page's files, so `golden.parquet` would be stale) or a
draft `rs-NNNN` (an unpublished extraction, planned in memory into the same two trees). **Each score runs the scorer
twice**, exact and partial each time: on the `human-reviewed/` tree and on the `rule-matched/` tree, exactly as
`xtra score --baseline-uri …/ruleset-vN/<tree>` would. Both results are kept.

The trees hold only what the scorer accepts (`golden.tree_pages`: no values without a CTDL term, no empty records,
which the scorer can leave out since it pairs records by `golden_record_id`). A
value with `location: null` is implied (inferred, not printed on the page). It is scored like any other value.

**An extract output** is what `xtra catalog extract` wrote for the crawl (`$GOLDEN_DATASETS_XTRA_SOURCE`, else the
shared container). Today's xtra writes each extraction run under `extractions/<run>/<class>/<property key>/`, one
`<resource_id>.json` per resource and a `_summary.json`; a run is never overwritten, and its name identifies it. The
Studio scores a run one property at a time with xtra's own `extraction_records` and `run_is_whole`, as `xtra score
extraction match` does, and adds the reports up. Older outputs have `records/` and `extract-report.json`, registered
by their report's ETag; xtra-cli no longer reads the `extraction_report/` layout in between. Outputs the Studio copied before
class folders are kept in xtra's container, at `extract/<output id>/`.

A pair (golden dataset content, extract output) is scored once: asking again returns the score there is.

**Units** (sme-fixes spec §8): xtra's scorer compares each golden value (a "not on the page" marker
`{"value": null, "absent": true}` too) and gives it match · partial · wrong · missing, by xtra's rules (a marker
matches when xtra extracted nothing for the property). The Studio adds `extra` for each extracted value no golden value
used, read beside xtra's report (`xtra_extras.py`); `unsure` comes only from scores made with the Studio's older copy
of the scorer. values.parquet has one row per golden unit
and per extra, with its `unit`, the object `field`s that differ and a `reason`; `counts` gives found (recall: match ÷
golden values), right (precision: match ÷ candidates paired or extra) and the courses exact; `wrong_groups` is "Where
it's wrong".
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa

from . import classes, layout, manifest, model, telemetry, xtra_paths
from . import golden as golden_mod
from .context import Ctx
from .errors import UserError
from .log import FRESH
from .storage import Root, open_root

HUMAN_REVIEWED = golden_mod.HUMAN_REVIEWED
BASES = ("human", "rule")  # the human-reviewed values only; every rule-matched value
TREE = {"human": golden_mod.HUMAN_REVIEWED, "rule": golden_mod.RULE_MATCHED}  # each basis's tree
#: A golden unit's outcome (sme-fixes spec §8.1), worst first; `extra` is an extracted unit with no golden partner.
GOLDEN_OUTCOMES = ("missing", "wrong", "partial", "unsure", "match")
OUTCOMES = (*GOLDEN_OUTCOMES, "extra")
#: Where an older xtra wrote one file per property of each resource; xtra-cli no longer reads it.
EXTRACTION_REPORT = "extraction_report"
#: Where today's xtra writes its extraction runs: `extractions/<run>/<class>/<property>/<resource_id>.json`.
EXTRACTIONS = "extractions"
#: One property's extract report (not xtra's match or score reports, which sit beside it in older outputs).
PROPERTY_REPORT = re.compile(r"extraction-(?!match-|score-)[a-z]+_[A-Za-z_]+-report\.json")
SLOT_NAMES = "this output uses slot names; re-extract with the current xtra-cli"
#: values.parquet: model.SCORE_VALUES plus what a unit is (value · object · absent), the object fields that differ
#: (comma-separated, prefix-free) and why it isn't a match (`reason`, see `reason_for`).
SCORE_VALUES = pa.schema([*model.SCORE_VALUES, ("unit", pa.string()), ("field", pa.string()), ("reason", pa.string())])

#: The target every property is held to: golden exact (match ÷ golden values). Partial is shown beside it, never
#: added to it (approved item 27).
TARGET = 0.9
#: What starts a score: a golden dataset published (an approval, a reset, an expert's verdicts), a new extract output,
#: or someone asking (`golden-datasets score`, the Evals tab).
TRIGGERS = ("golden-published", "new-output", "manual")
BASELINES = {"human": "golden", "rule": "silver"}
#: What the home page's score views keep of a history line (LearningProgram spec §2).
HISTORY_KEYS = ("at", "extract_run", "golden_version", "golden_kind", "trigger", "score", "scored_with", "golden",
                "silver")
#: How "Where it's wrong" groups the units that aren't a match, besides outcome × field: `auto` (the description label
#: for objects; the word diff for a paired value; the value shape for the rest), or one key for all.
WRONG_KEYS = ("auto", "label", "shape", "diff", "subject")
WRONG_EXAMPLES = 12  # courses linked per group


# --- scoring: the pipeline ---------------------------------------------------------------------------
def score(ctx: Ctx, golden: str | None, output: str | None = None, by: str = "", reason: str = "", log=print,
          trigger: str = "manual", properties: list[str] | None = None) -> dict:
    """Score an extract output against a golden dataset, now (the CLI); an existing score of the pair is returned."""
    p = prepare(ctx, golden, output, log)
    return existing(ctx, p) or finish(ctx, begin(ctx, p, by, reason, trigger, properties), p, log)


@dataclass
class Prepared:
    golden: Golden
    output: dict
    records: RecordsStore
    pair: str


def prepare(ctx: Ctx, golden: str | None, output: str | None = None, log=print) -> Prepared:
    """Read the golden dataset and find the extract output (copying it when new); no score yet."""
    gid = golden or latest_golden(ctx)
    if not gid:
        raise UserError(f"{ctx.catalog}: no golden dataset yet; approve a column, or score --{HUMAN_REVIEWED}")
    g = load_golden(ctx, gid)
    out, store = resolve_output(ctx, output, log)
    return Prepared(g, out, store, f"{g.id}@{g.sha256[:16]}|{out['report_etag']}")


def existing(ctx: Ctx, p: Prepared) -> dict | None:
    """The score of this pair (the same golden content and extract output), unless it failed or was interrupted."""
    for doc in all_scores(ctx):
        if doc.get("pair") == p.pair and doc["status"] in ("running", "done"):
            return doc
    return None


def begin(ctx: Ctx, p: Prepared, by: str, reason: str, trigger: str = "manual",
          properties: list[str] | None = None) -> dict:
    """score.json with status `running`, registered in the manifest. `trigger` (TRIGGERS) and `properties` (the
    columns it is for; None: every one) decide which properties get a result and a history line when it is done."""
    ctx.invalidate()  # the server's manifest may be a few seconds old
    sid = _next_score_id(score_ids(ctx))
    path = xtra_paths.score_dir(ctx.catalog, ctx.crawl, p.output["id"], p.golden.id, ctx.cls, sid)
    doc = _new_score(ctx, p, sid, path, by, reason, trigger, properties)
    _write(ctx, doc, if_none_match=True)
    _register_score(ctx, sid, path)
    return doc


def _next_score_id(ids: list[str]) -> str:
    return f"sc-{max((int(i.split('-')[1]) for i in ids), default=0) + 1:04d}"


def _new_score(ctx: Ctx, p: Prepared, sid: str, path: str, by: str, reason: str, trigger: str,
               properties: list[str] | None) -> dict:
    return {"id": sid, "path": path, "status": "running", "pair": p.pair, "created_at": _now(), "finished_at": None,
            "by": by, "reason": reason, "error": None,
            "golden": {"id": p.golden.id, "kind": p.golden.kind, "from": p.golden.where, "as_of": p.golden.as_of,
                       "sha256": p.golden.sha256},
            "output": p.output, "slot_names": None, "scorer": {"xtra_cli_commit": xtra_cli_commit()},
            "commands": commands(ctx, p.golden, p.output), "columns": [], "results": {},
            "trigger": trigger, "properties": sorted(properties) if properties is not None else None}


def _register_score(ctx: Ctx, sid: str, path: str) -> None:
    def change(m: dict) -> None:
        k = manifest.crawl_class(manifest.crawl_entry(manifest.catalog_entry(m, ctx.catalog), ctx.crawl), ctx.cls)
        manifest.add_unique(k["scores"], {"id": sid, "path": path}, key=lambda s: s["id"])

    manifest.update(ctx.root, change)
    ctx.invalidate()


def finish(ctx: Ctx, doc: dict, p: Prepared, log=print) -> dict:
    """Run the scorer on both bases, write values.parquet, and mark the score done (or failed). Only the columns
    the extract output emits are scored (property-rules spec P10); `not_scored` lists the others, and each basis's
    `xtra` keeps the scorer's own numbers over every column."""
    try:
        _score_bases(ctx, doc, p)
    except Exception as e:  # noqa: BLE001 - the score says why it failed
        doc["status"], doc["error"] = "failed", str(e)
        log(f"{doc['id']} failed: {e}")
    doc["finished_at"] = _now()
    if doc["status"] == "done":
        _record_results(ctx, doc, log)
    _write(ctx, doc)
    return doc


def _score_bases(ctx: Ctx, doc: dict, p: Prepared) -> None:
    doc["slot_names"] = uses_slot_names(p.records)
    props = _describe_columns(ctx, doc, p)
    rows: list[dict] = []
    sizes = {}
    for basis in BASES:
        sizes[basis], basis_rows = _score_basis(ctx, doc, p, basis, props)
        rows += basis_rows
    doc["golden"]["values"] = sizes
    doc["columns"] = sorted({r["column"] for r in rows if r["basis"] == "rule"})
    _write_values(ctx, doc, rows)
    doc["status"] = "done"
    if doc["slot_names"]:
        doc["error"] = SLOT_NAMES


def _describe_columns(ctx: Ctx, doc: dict, p: Prepared) -> set[str]:
    """The properties to score, with the candidates per column (Evals: "N candidates"), the columns xtra's extract
    writes at all, and the golden columns left unscored, on the score."""
    found = candidates(p.records)
    props = set(found)
    doc["candidates"] = {column(k): n for k, n in sorted(found.items())}
    doc["xtra_extracts"] = sorted(column(t) for t in xtra_terms(ctx.cls))
    if doc["slot_names"]:  # an old output names no CTDL paths: score every column, as before, and say so
        props |= _golden_properties(p.golden)
    doc["not_scored"] = sorted({column(t) for t in _golden_properties(p.golden) if t not in props})
    return props


def _golden_properties(g: Golden) -> set[str]:
    return {f["ctdl_property"] for tree in g.trees.values() for ents in tree.values() for e in ents
            for f in e["fields"] if f.get("ctdl_property")}


def _score_basis(ctx: Ctx, doc: dict, p: Prepared, basis: str, props: set[str]) -> tuple[int, list[dict]]:
    """One basis's result on the score, and its values' rows; (0, []) with nothing to score on it."""
    whole, left_out = p.golden.trees[basis], p.golden.left_out.get(basis, [])
    pages = only_emitted(whole, props)
    size = sum(1 for ents in pages.values() for e in ents for f in e["fields"])
    if not size:
        doc["results"][basis] = None
        return size, []
    reports = run_scorer(p.records, pages, ctx.catalog, ctx.crawl, f"{p.golden.where} ({basis})")
    rows = value_rows(basis, pages, reports)
    doc["results"][basis] = result(pages, left_out, reports, rows)
    if pages != whole:  # xtra's own numbers, every column of the tree
        doc["results"][basis]["xtra"] = _xtra_numbers(ctx, p, whole, basis)
    return size, rows


def _xtra_numbers(ctx: Ctx, p: Prepared, whole: dict[str, list[dict]], basis: str) -> dict:
    x = run_scorer(p.records, whole, ctx.catalog, ctx.crawl, f"{p.golden.where} ({basis})")["exact"]
    return {"values": x["fields_total"], "exact_match_rate": x["exact_match_rate"]}


def _record_results(ctx: Ctx, doc: dict, log) -> None:
    try:
        doc["recorded"] = record(ctx, doc)
    except Exception as e:  # noqa: BLE001 - the score stands; its history lines are what failed
        doc["record_error"] = str(e)
        log(f"{doc['id']}: results not recorded: {e}")


def record(ctx: Ctx, doc: dict) -> list[str]:
    """A done score's results, per property it is for: `score.json` under the extract output, per tree, and one line
    appended to the property's history (xtra_paths). Returns the properties recorded."""
    want = doc.get("properties")
    term = {column(t): t for _, t in model.properties_of(ctx.cls) if t}
    src, head = xtra(ctx), _history_head(ctx, doc)
    done = []
    for col in doc["columns"]:
        if (want is None or col in want) and col in term:
            _record_column(src, ctx, doc, head, col, term[col])
            done.append(col)
    return done


def _history_head(ctx: Ctx, doc: dict) -> dict:
    out, g = doc["output"], doc["golden"]
    return {"at": doc["finished_at"], "catalog": ctx.catalog, "crawl": ctx.crawl, "class": ctx.cls,
            "extract_run": out["id"], "golden_version": g["id"], "golden_kind": g["kind"],
            "golden_sha256": g["sha256"],
            "trigger": doc.get("trigger") or "manual", "score": doc["id"],
            "scored_with": {"xtra_cli_version": xtra_cli_version(),
                            "xtra_cli_commit": (doc.get("scorer") or {}).get("xtra_cli_commit")},
            "extracted_with": out.get("extracted_with")}


def _record_column(src: Root, ctx: Ctx, doc: dict, head: dict, col: str, term: str) -> None:
    """One property's score.json per tree, and its history line."""
    from common.keys import property_key

    key = property_key(term)
    line = {**head, "property": term, "column": col}
    for basis, tree in BASELINES.items():
        got = ((doc["results"].get(basis) or {}).get("by_column") or {}).get(col)
        if got is not None:
            line[tree] = numbers(got, golden=tree == "golden")
            _write_property_score(src, ctx, doc, key, tree, {**head, "property": term, "column": col}, line[tree])
    src.append(xtra_paths.history(ctx.cls, key, ctx.catalog), (json.dumps(line, ensure_ascii=False) + "\n").encode())


def _write_property_score(src: Root, ctx: Ctx, doc: dict, key: str, tree: str, about: dict, counted: dict) -> None:
    baseline = f"{doc['golden']['id']}-{tree}"
    folder = xtra_paths.property_score_dir(ctx.catalog, ctx.crawl, doc["output"]["id"], baseline, ctx.cls, key)
    src.write_json(f"{folder}/score.json", {**about, "baseline": baseline, **counted})


def interrupt_running(ctx: Ctx) -> list[str]:
    """A score left `running` by a restart becomes `interrupted` (it can be scored again)."""
    out = []
    for doc in all_scores(ctx):
        if doc["status"] == "running":
            doc["status"], doc["finished_at"] = "interrupted", _now()
            _write(ctx, doc)
            out.append(doc["id"])
    return out


def pending(ctx: Ctx) -> dict | None:
    """scores-pending.json, when its time has come."""
    try:
        doc = ctx.root.read_json(layout.pending_score(ctx.catalog, ctx.crawl, ctx.cls))
    except FileNotFoundError:
        return None
    return doc if doc.get("due_at", "") <= _now() else None


def done_pending(ctx: Ctx) -> None:
    try:
        ctx.root.delete(layout.pending_score(ctx.catalog, ctx.crawl, ctx.cls))
    except FileNotFoundError:
        pass


# --- scoring: the scorer and its rows ----------------------------------------------------------------
def run_scorer(records: RecordsStore, pages: dict[str, list[dict]], catalog: str, crawl: str,
               where: str) -> dict[str, dict]:
    """xtra's scorer on these pages, exact and partial: {mode: report}, and `studio`: the extras and "not on the page"
    claims beside them (xtra_extras.py). An extraction run is scored one property at a time, as `xtra score extraction
    match` scores it, and the reports are added up; an older `records/` output in one go."""
    props = {f["ctdl_property"] for ents in pages.values() for e in ents for f in e["fields"]}
    store = GoldenStore(pages, catalog, crawl, where)
    parts = [_score_part(recs, store, pages, prop, whole, catalog, crawl)
             for prop, recs, whole in records.scoring_sets(props)]
    return {mode: combine([part[mode] for part in parts], mode) for mode in ("exact", "partial")} | {
        "studio": {"extras": [e for part in parts for e in part["extras"]],
                   "claims": set().union(*(part["claims"] for part in parts))}}


def _score_part(records, store: GoldenStore, pages: dict[str, list[dict]], prop: str | None, whole: bool,
                catalog: str, crawl: str) -> dict:
    """One property's reports (every property's, with None) and its extras and claims."""
    from implementations.score_extraction_match import match_extraction_run

    from golden_datasets.xtra_extras import extras_and_claims

    only = [prop] if prop else []
    out = {mode: match_extraction_run(records, store, catalog, crawl, mode, whole_catalog=whole, ctdl_properties=only)
           for mode in ("exact", "partial")}
    for mode in out:
        out[mode]["pages"] = [{**pg, "ctdl_property": prop} for pg in out[mode]["pages"]]
    mine = pages if prop is None else {s: [{**e, "fields": [f for f in e["fields"] if f["ctdl_property"] == prop]}
                                           for e in ents] for s, ents in pages.items()}
    out["extras"], out["claims"] = extras_and_claims(records, mine, catalog, crawl, out["exact"])
    return out


def combine(reports: list[dict], mode: str) -> dict:
    """Several of xtra's reports (one per property) as one: counts added up, pages and outliers together (each page
    row says its property). A page counts once in `pages_scored` however many properties scored it."""
    pages = [pg for r in reports for pg in r["pages"]]
    outcomes: Counter = Counter()
    for r in reports:
        outcomes.update(r["outcomes"])
    total = sum(r["fields_total"] for r in reports)
    out = {"mode": mode, "fields_total": total, "outcomes": dict(outcomes), "pages": pages,
           "outliers": [o for r in reports for o in r["outliers"]],
           "malformed": list({m["stem"]: m for r in reports for m in r["malformed"]}.values())}
    for status in ("scored", "skipped", "not_extracted"):
        out[f"pages_{status}"] = len({pg["stem"] for pg in pages if pg["status"] == status})
    out["pages_out_of_scope"] = len({s for r in reports for s in r["out_of_scope"]} - {pg["stem"] for pg in pages})
    if mode == "exact":
        out["exact_match_rate"] = round(outcomes["match"] / total, 4) if total else None
    return out


def value_rows(basis: str, pages: dict[str, list[dict]], reports: dict[str, dict]) -> list[dict]:
    """One row per scored unit: every golden unit (a value, an object or an absent marker) and every extra (an
    extracted unit with no golden partner, sme-fixes spec §8). Every golden unit that isn't an exact match is in the
    exact report's outliers (with its similarity; partial is ≥ the threshold), the extras in its `extras`; the rest
    matched. The counts are checked against both reports."""
    from implementations.score_extraction_match import PARTIAL_THRESHOLD

    exact = reports["exact"]
    studio = reports.get("studio") or {"extras": [], "claims": set()}
    extras = studio["extras"]
    rows = _golden_unit_rows(basis, pages, exact, studio["claims"], PARTIAL_THRESHOLD)
    rows += [_extra_row(basis, pages, e) for e in extras]
    _check_counts(basis, rows, exact, reports["partial"], extras)
    return rows


def _golden_unit_rows(basis: str, pages: dict[str, list[dict]], exact: dict, claims: set[tuple],
                      threshold: float) -> list[dict]:
    outliers = _outliers_by_value(exact)
    scored = {(p["stem"], p.get("ctdl_property")) for p in exact["pages"]}
    rows = []
    for stem, ents in sorted(pages.items()):
        for ei, ent in enumerate(ents):
            rows += [_golden_unit_row(basis, stem, ei, ent, f, outliers, claims, threshold)
                     for f in ent["fields"] if {(stem, None), (stem, f["ctdl_property"])} & scored]
    return rows


def _outliers_by_value(exact: dict) -> dict[tuple, list[dict]]:
    """The exact report's outliers by (page, entity, property, golden value), in report order."""
    by: dict[tuple, list[dict]] = defaultdict(list)
    for o in exact["outliers"]:
        by[(o["stem"], o["entity"], o["ctdl_property"], _text(o["baseline_value"]))].append(o)
    return by


def _golden_unit_row(basis: str, stem: str, ei: int, ent: dict, f: dict, outliers: dict[tuple, list[dict]],
                     claims: set[tuple], threshold: float) -> dict:
    prop, absent = f["ctdl_property"], f.get("absent") is True
    unit = unit_of(f["value"], absent)
    o = outliers[(stem, ei, prop, _text(f["value"]))]
    o = o.pop(0) if o else None
    outcome, sim, got, field_ = _judge_unit(f, o, threshold)
    reason = reason_for(outcome, unit, o, claimed_absent=(stem, ei, prop) in claims)
    return {**_base_row(basis, stem, ei, ent, prop, f), "outcome": outcome, "similarity": sim,
            "golden_value": _text(f["value"]), "extracted_value": got, "unit": unit,
            "field": field_, "reason": reason}


def _judge_unit(f: dict, o: dict | None, threshold: float) -> tuple:
    """(outcome, similarity, extracted value, differing fields) of a golden unit and its outlier, if any."""
    if o is None:
        return "match", 1.0, _text(f["value"]), None
    if o["outcome"] in ("missing", "unsure"):
        return o["outcome"], None, None, None
    sim = o["similarity"]
    return ("partial" if sim >= threshold else "wrong", sim, _text(o["extracted_value"]),
            ",".join(_short(k) for k in _differing(o)) or None)


def _extra_row(basis: str, pages: dict[str, list[dict]], e: dict) -> dict:
    ents = pages.get(e["stem"]) or []
    ent = ents[e["entity"]] if e["entity"] < len(ents) else {"fields": []}
    prop = e["ctdl_property"]
    golden_absent = any(f["ctdl_property"] == prop and f.get("absent") is True for f in ent["fields"])
    return {**_base_row(basis, e["stem"], e["entity"], ent, prop, None), "outcome": "extra", "similarity": None,
            "golden_value": None, "extracted_value": _text(e["extracted_value"]), "unit": e.get("unit"),
            "field": None, "reason": reason_for("extra", e.get("unit") or "value", golden_absent=golden_absent)}


def _base_row(basis: str, stem: str, ei: int, ent: dict, prop: str, f: dict | None) -> dict:
    loc = (f or {}).get("location") or {}
    first = next(iter(ent["fields"]), {})
    return {"basis": basis, "column": column(prop), "ctdl_property": prop,
            "property": (f or first).get("property"), "golden_record_id": ent.get("golden_record_id"),
            "page_stem": stem, "entity": ei, "source_url": (f or first).get("source_url"),
            "golden_css_path": loc.get("css_path"), "golden_char_start": loc.get("char_start"),
            "golden_char_end": loc.get("char_end"), "approval": (f or {}).get("approval"),
            "approved_by": (f or {}).get("approved_by"), "approved_at": (f or {}).get("approved_at")}


def _check_counts(basis: str, rows: list[dict], exact: dict, partial: dict, extras: list[dict]) -> None:
    got = Counter(r["outcome"] for r in rows)
    want = {"match": exact["outcomes"].get("match", 0), "missing": exact["outcomes"].get("missing", 0),
            "unsure": exact["outcomes"].get("unsure", 0), "partial": partial["outcomes"].get("partial", 0),
            "wrong": partial["outcomes"].get("wrong", 0), "extra": len(extras)}
    golden_rows = sum(got[o] for o in GOLDEN_OUTCOMES)
    if golden_rows != exact["fields_total"] or any(got[k] != v for k, v in want.items()):
        raise UserError(f"{basis}: rebuilt counts {dict(got)} of {len(rows)} don't match the scorer's {want} "
                        f"of {exact['fields_total']}")


def result(pages: dict[str, list[dict]], left_out: list[dict], reports: dict[str, dict], rows: list[dict]) -> dict:
    """One basis's result: the scorer's counts, per column too, with found, right and the courses exact."""
    exact = reports["exact"]
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["column"]].append(r)
    implied: Counter = Counter(column(f["ctdl_property"]) for ents in pages.values() for e in ents
                               for f in e["fields"] if is_implied(f))
    total = counts(rows)
    return {"values": exact["fields_total"], "exact_match_rate": exact["exact_match_rate"],
            "outcomes": {o: total[o] for o in OUTCOMES}, "found": total["found"], "right": total["right"],
            "extracted": total["extracted"], "entities_exact": _ratio(total["courses_exact"], total["courses"]),
            "by_column": {col: counts(rs) for col, rs in sorted(by.items())},
            "implied": dict(sorted(implied.items())), "pages_scored": exact["pages_scored"],
            "pages_skipped": exact["pages_skipped"], "pages_out_of_scope": exact["pages_out_of_scope"],
            "malformed": len(exact["malformed"]), "left_out": left_out}


def counts(rows: list[dict]) -> dict:
    """Some rows' numbers: `values` (golden units) and each outcome; `extracted` (match + partial + wrong + extra);
    `found` (recall) = match ÷ values, `right` (precision) = match ÷ extracted; `courses` and `courses_exact` (courses
    whose every unit here matched); `list` when a course has several units or an object (a list property)."""
    c = Counter(r["outcome"] for r in rows)
    golden = sum(c[o] for o in GOLDEN_OUTCOMES)
    extracted = c["match"] + c["partial"] + c["wrong"] + c["extra"]
    by_course: dict[tuple, list[str]] = defaultdict(list)
    for r in rows:
        by_course[(r["page_stem"], r["entity"])].append(r["outcome"])
    return {"values": golden, **{o: c[o] for o in OUTCOMES}, "extracted": extracted,
            "found": _ratio(c["match"], golden), "right": _ratio(c["match"], extracted),
            "courses": len(by_course), "courses_exact": sum(all(o == "match" for o in v) for v in by_course.values()),
            "list": any(len([o for o in v if o != "extra"]) > 1 for v in by_course.values())
            or any(r.get("unit") == "object" for r in rows)}


def numbers(c: dict, golden: bool) -> dict:
    """One property's counts against one tree, with exact and partial apart (both ÷ golden values); for the golden
    tree, whether exact reaches TARGET."""
    values = c.get("values") or 0
    out = {k: c.get(k, 0) for k in ("values", *OUTCOMES)}
    out["exact"] = round(c.get("match", 0) / values, 4) if values else None
    out["partial_share"] = round(c.get("partial", 0) / values, 4) if values else None
    if golden:
        out["meets_target"] = out["exact"] is not None and out["exact"] >= TARGET
    return out


def reason_for(outcome: str, unit: str, o: dict | None = None, claimed_absent: bool = False,
               golden_absent: bool = False) -> str | None:
    """Why a unit isn't a match, in a few words (values.parquet `reason`):
    - wrong / partial: the word diff of the worst differing field (or the value): cut short · extra text · different;
    - missing: `nothing extracted`, `claimed not on the page` (the record's null against a golden value) or
      `a value where golden says not on the page`;
    - unsure: `no claim` (golden says not on the page; the record has no key);
    - extra: `no golden value`, `golden says not on the page`, or `claimed not on the page` (an extracted null)."""
    if outcome in ("wrong", "partial") and unit == "absent":
        return "a value where golden says not on the page"
    if outcome in ("wrong", "partial") and o is not None:
        return _diff_reason(o)
    if outcome == "missing":
        return _missing_reason(unit, claimed_absent)
    if outcome == "unsure":
        return "no claim"
    if outcome == "extra":
        return _extra_reason(unit, golden_absent)
    return None


def _diff_reason(o: dict) -> str:
    bad = _differing(o)
    if bad:
        f = (o.get("object_fields") or {})[bad[0]]
        return diff_kind(f["baseline"], f["extracted"])
    return diff_kind(o.get("baseline_value"), o.get("extracted_value"))


def _missing_reason(unit: str, claimed_absent: bool) -> str:
    if unit == "absent":
        return "a value where golden says not on the page"
    return "claimed not on the page" if claimed_absent else "nothing extracted"


def _extra_reason(unit: str, golden_absent: bool) -> str:
    if unit == "absent":
        return "claimed not on the page"
    return "golden says not on the page" if golden_absent else "no golden value"


def diff_kind(golden, extracted) -> str:
    """How an extracted value differs from the golden one, by words: `cut short` (the extracted words are a run of the
    golden ones), `extra text` (the golden words are a run of the extracted ones) or `different`."""
    a, b = _words(golden), _words(extracted)

    def within(small: list[str], big: list[str]) -> bool:
        return bool(small) and len(small) < len(big) and any(big[i:i + len(small)] == small
                                                              for i in range(len(big) - len(small) + 1))
    if within(b, a):
        return "cut short"
    if within(a, b):
        return "extra text"
    return "different"


def unit_of(value, absent: bool = False) -> str:
    return "absent" if absent else "object" if isinstance(value, dict) else "value"


def _differing(o: dict) -> list[str]:
    """An object's fields that aren't exact, worst first."""
    fields = o.get("object_fields") or {}
    return [k for k, f in sorted(fields.items(), key=lambda kv: kv[1]["similarity"]) if not f["exact"]]


def candidates(records: RecordsStore) -> Counter:
    """column → the candidates an extract output has for it: its values (each item of a list, each object), as xtra's
    scorer reads the records. A property it claims is not on the page (an explicit null) is there with 0."""
    from implementations.score_extraction_match import extracted_values

    if records.run is not None:
        return records.found()
    out: Counter = Counter()
    for key in records.records():
        rec = records.get_json(key)
        if isinstance(rec, dict):
            pool = extracted_values(rec)
            absent = {p for p, v in (rec.get("expected") or {}).items() if v is None and p not in pool}
            for prop, vals in pool.items():
                out[prop] += len(vals)
            for prop in absent:
                out[prop] += 0
    return out


def emitted(records: RecordsStore) -> set[str]:
    """The CTDL properties an extract output emits (as xtra's scorer reads its records): with a value, or claimed not
    on the page (null)."""
    return set(candidates(records))


@functools.cache
def xtra_terms(cls: str = "course") -> frozenset[str]:
    """The CTDL properties xtra's extract writes for a class at all (one extractor file per property, each naming the
    classes it reads): a column outside it is one "xtra doesn't extract". Empty when xtra-cli's extractors can't be
    imported."""
    try:
        from xtra.catalog.extract import extractors

        want = classes.get(cls).ctdl_type
        return frozenset(p for p, x in extractors().items() if any(c.term == want for c in x.classes))
    except Exception:  # noqa: BLE001 - only the wording of an unscored column depends on it
        return frozenset()


def only_emitted(pages: dict[str, list[dict]], props: set[str]) -> dict[str, list[dict]]:
    """A tree with only the values of properties the extract output emits under the same path (P10): a column xtra
    never tries isn't scored against it."""
    out = {}
    for stem, ents in pages.items():
        kept = [{**e, "fields": [f for f in e["fields"] if f.get("ctdl_property") in props]} for e in ents]
        kept = [e for e in kept if e["fields"]]
        if kept:
            out[stem] = kept
    return out


def uses_slot_names(store: RecordsStore) -> bool:
    """True when no record's `expected` has a `ceterms:` key: an extractor older than the slot-name mapping."""
    if store.run is not None:
        return False
    keys = store.records()
    for k in keys:
        if any(p.startswith("ceterms:") for p in (store.get_json(k).get("expected") or {})):
            return False
    return bool(keys)


def commands(ctx: Ctx, g: Golden, output: dict) -> list[str]:
    """The `xtra score` commands for the two results: the human-reviewed tree, then the rule-matched tree (none for
    a draft: it has no files)."""
    if not g.baseline_uris:
        return []
    run = output.get("extraction_run")
    src = output["path"].removesuffix(f"/{EXTRACTIONS}/{run}" if run else "").removesuffix(f"/{ctx.catalog}/{ctx.crawl}")
    pick = f" \\\n  --extraction-run-id {run}" if run else ""
    return [f"xtra score extraction match \\\n  --source-uri {src} \\\n  --baseline-uri {g.baseline_uris[b]} \\\n"
            f"  --catalog-id {ctx.catalog} \\\n  --run-id {ctx.crawl}{pick}" for b in BASES]


@functools.cache
def xtra_cli_commit() -> str | None:
    """The commit of the xtra-cli the scorer comes from (`+dirty` with uncommitted changes there)."""
    import implementations

    here = Path(implementations.__file__).resolve().parents[2]
    try:
        sha = subprocess.run(["git", "-C", str(here), "rev-parse", "HEAD"], capture_output=True, text=True,
                             check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(here), "status", "--porcelain", "--", "."], capture_output=True,
                               text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return sha + ("+dirty" if dirty else "")


@functools.cache
def xtra_cli_version() -> str | None:
    try:
        from xtra.version import get_version

        return get_version()
    except Exception:  # noqa: BLE001 - only the record of what scored it
        return None


# --- golden datasets ---------------------------------------------------------------------------------
@dataclass
class Golden:
    id: str                                  # ruleset-vN, human-reviewed or rs-NNNN
    kind: str                                # version, human-reviewed or draft
    where: str                               # where the trees are (or the extraction, for a draft)
    trees: dict[str, dict[str, list[dict]]]  # basis → the pages of its tree, as the scorer reads them
    left_out: dict[str, list[dict]] = field(default_factory=dict)  # basis → pages its tree leaves out (with why)
    as_of: str = field(default_factory=lambda: _now())
    baseline_uris: dict[str, str] | None = None  # basis → what `xtra score --baseline-uri` reads

    @functools.cached_property
    def sha256(self) -> str:
        return hashlib.sha256(model.canon(self.trees).encode()).hexdigest()


def latest_golden(ctx: Ctx) -> str | None:
    vs = golden_mod.versions(ctx)
    return golden_mod.version_name(max(vs)) if vs else None


def load_golden(ctx: Ctx, gid: str) -> Golden:
    if gid == HUMAN_REVIEWED or golden_mod.VERSION.match(gid):
        return _load_version(ctx, gid)
    if gid in {e["extraction"] for e in ctx.extractions()}:
        return _plan_draft(ctx, gid)
    raise UserError(f"{gid}: not a golden dataset (ruleset-vN, {HUMAN_REVIEWED} or a draft rs-NNNN)")


def _load_version(ctx: Ctx, gid: str) -> Golden:
    """A published version's two trees, read from the golden root (`human-reviewed`: the latest version's)."""
    n, vs = _version_number(ctx, gid)
    root = open_root(vs[n]["to"])
    tree = {b: _read_pages(root, golden_mod.version_prefix(ctx, n, t)) for b, t in TREE.items()}
    uris = {b: f"{root.uri}/{golden_mod.version_root(ctx, n, t)}" for b, t in TREE.items()}
    where = f"{root.uri}/{golden_mod.version_root(ctx, n).rsplit('/', 1)[0]}"
    return Golden(gid, "human-reviewed" if gid == HUMAN_REVIEWED else "version", where, tree,
                  {"human": _human_left_out(tree["rule"]), "rule": []}, baseline_uris=uris)


def _version_number(ctx: Ctx, gid: str) -> tuple[int, dict]:
    vs = golden_mod.versions(ctx)
    if gid == HUMAN_REVIEWED and not vs:
        raise UserError(f"{ctx.catalog}: no golden dataset yet; an expert's first verdict creates one")
    n = max(vs) if gid == HUMAN_REVIEWED else int(golden_mod.VERSION.match(gid).group(1))
    if n not in vs:
        raise UserError(f"{gid}: no such golden dataset (published: "
                        f"{', '.join(golden_mod.version_name(v) for v in sorted(vs)) or 'none'})")
    return n, vs


def _plan_draft(ctx: Ctx, gid: str) -> Golden:
    """An unpublished extraction, planned in memory into the same two trees."""
    from .review import LOADER

    rule, left = golden_mod.tree_pages(golden_mod.plan(LOADER.review(ctx, gid))["pages"], golden_mod.RULE_MATCHED)
    human, _ = golden_mod.tree_pages(rule, golden_mod.HUMAN_REVIEWED)
    return Golden(gid, "draft", f"extraction {gid} (unpublished)", {"human": human, "rule": rule},
                  {"human": _human_left_out(rule), "rule": left})


def _human_left_out(rule: dict[str, list[dict]]) -> list[dict]:
    """The pages with human-reviewed values that the human-reviewed tree leaves out."""
    return golden_mod.tree_pages(rule, golden_mod.HUMAN_REVIEWED)[1]


def _read_pages(root: Root, prefix: str) -> dict[str, list[dict]]:
    """Every `<stem>/<stem>.json` below `prefix` that holds a course."""
    prefix = prefix.strip("/")
    paths = []
    for p in root.list(prefix):
        parts = p[len(prefix) + 1:].split("/")
        if len(parts) == 2 and parts[1] == f"{parts[0]}.json":
            paths.append(p)

    def one(p: str):
        doc = root.read_json(p)
        return p.rsplit("/", 2)[-2], [doc] if isinstance(doc, dict) else doc

    with ThreadPoolExecutor(max_workers=16) as pool:
        return {s: d for s, d in pool.map(one, paths) if d}


# --- extract outputs ---------------------------------------------------------------------------------
def outputs(ctx: Ctx) -> list[dict]:
    """The extract outputs the Studio has seen, oldest first."""
    return list(ctx.crawl_entry().get("extract_outputs", []))


def see_output(ctx: Ctx, log=print) -> tuple[dict | None, bool]:
    """The latest extract output for the crawl (None if xtra hasn't written one), and whether it is new: xtra's newest
    extraction run of the class, else an older output; the first time it is seen, it is registered (read in place:
    xtra-cli owns it, approved item 21)."""
    src = xtra(ctx)
    run = latest_run(src, ctx)
    if run is not None:
        return _see_run(ctx, src, run, log)
    return _see_older(ctx, src, log)


def _see_older(ctx: Ctx, src: Root, log) -> tuple[dict | None, bool]:
    """An older output (`records/` and its report), registered the first time its report's ETag is seen."""
    prefix = f"{ctx.catalog}/{ctx.crawl}"
    seen = _reports_stat(RecordsStore(src, prefix, ctx.catalog, ctx.crawl))
    if seen is None:
        return None, False
    known = next((o for o in outputs(ctx) if o["report_etag"] == seen[1]), None)
    if known:
        return known, False
    ident = _identity(src, prefix, ctx.catalog, ctx.crawl)
    ident["id"] = _unique_id(ident["id"], {o["id"] for o in outputs(ctx)})
    log(f"new extract output {ident['id']}: {ident['records']:,} records at {ident['path']}")
    entry = {**ident, "copy": None, "seen_at": _now()}
    _register_output(ctx, entry)
    return entry, True


def latest_run(src: Root, ctx: Ctx, base: str | None = None) -> str | None:
    """xtra's newest extraction run of the crawl that has this class (xtra's `latest_extraction_run_id`), or None."""
    from implementations.score_extraction_transform import latest_extraction_run_id

    base = f"{ctx.catalog}/{ctx.crawl}" if base is None else base
    store = RecordsStore(src, base, ctx.catalog, ctx.crawl, ctx.cls)
    run = latest_extraction_run_id(store._xtra, ctx.catalog, ctx.crawl)
    return run if run and RecordsStore(src, store.base, ctx.catalog, ctx.crawl, ctx.cls, run).properties() else None


def _see_run(ctx: Ctx, src: Root, run: str, log) -> tuple[dict, bool]:
    """An extraction run as an extract output, registered the first time it is seen. A run is never overwritten, so
    its name identifies it."""
    known = next((o for o in outputs(ctx) if o["report_etag"] == f"{EXTRACTIONS}/{run}"), None)
    if known:
        return known, False
    store = RecordsStore(src, f"{ctx.catalog}/{ctx.crawl}", ctx.catalog, ctx.crawl, ctx.cls, run)
    entry = {**run_identity(store), "copy": None, "seen_at": _now()}
    entry["id"] = _unique_id(entry["id"], {o["id"] for o in outputs(ctx)})
    log(f"new extraction run {entry['id']}: {entry['records']:,} resources at {entry['path']}")
    _register_output(ctx, entry)
    return entry, True


def run_identity(store: RecordsStore) -> dict:
    """An extraction run's entry: its name, where it is, how xtra ran it (from its summaries), its properties."""
    sums = store.summaries()
    one = next(iter(sums.values()), {})
    return {"id": store.run, "extraction_run": store.run, "report_etag": f"{EXTRACTIONS}/{store.run}",
            "path": f"{store.describe_location()}/{EXTRACTIONS}/{store.run}", "last_modified": None,
            "run_id": one.get("run_id"), "discovery_run_id": one.get("discovery_run_id"),
            "only_golden_sample": any(s.get("only_golden_sample") for s in sums.values()),
            "records": max((int(s.get("resources_written") or 0) for s in sums.values()), default=0),
            "records_written": None, "records_mismatch": False, "extracted_with": one.get("xtra_version"),
            "properties": sorted(sums)}


def _unique_id(base_id: str, taken: set[str]) -> str:
    """The id, numbered when another output was written within the same second."""
    out, n = base_id, 1
    while out in taken:
        n += 1
        out = f"{base_id}-{n}"
    return out


def _register_output(ctx: Ctx, entry: dict) -> None:
    def change(m: dict) -> None:
        k = manifest.crawl_entry(manifest.catalog_entry(m, ctx.catalog), ctx.crawl)
        manifest.add_unique(k.setdefault("extract_outputs", []), entry, key=lambda o: o["report_etag"])

    manifest.update(ctx.root, change)
    ctx.invalidate()


def resolve_output(ctx: Ctx, output: str | None, log=print) -> tuple[dict, RecordsStore]:
    """An extract output: None or `latest` (the one xtra wrote last, copied when new), a copy's id, or a folder that
    holds an output (a path or an azure:// URI, read in place): `extraction_report/` and its reports, or `records/`
    and extract-report.json."""
    if output in (None, "latest"):
        entry, _ = see_output(ctx, log)
        if entry is None:
            raise UserError(f"{ctx.catalog}: xtra hasn't written an extract output for crawl {ctx.crawl} "
                            f"in {xtra_source(ctx.root)}")
        output = entry["id"]
    entry = next((o for o in reversed(outputs(ctx)) if o["id"] == output), None)
    if entry:
        return entry, output_store(ctx, entry)
    root = open_root(output)
    run = _run_in(root, ctx)
    if run:
        return run_identity(run), run
    base = "" if RecordsStore(root, "", ctx.catalog, ctx.crawl).reports() else f"{ctx.catalog}/{ctx.crawl}"
    return _identity(root, base, ctx.catalog, ctx.crawl), RecordsStore(root, base, ctx.catalog, ctx.crawl, ctx.cls)


def _run_in(root: Root, ctx: Ctx) -> RecordsStore | None:
    """The newest extraction run in a folder given to score (the crawl folder, or one above it), or None."""
    for base in ("", f"{ctx.catalog}/{ctx.crawl}"):
        found = latest_run(root, ctx, base)
        if found:
            return RecordsStore(root, base, ctx.catalog, ctx.crawl, ctx.cls, found)
    return None


def output_store(ctx: Ctx, entry: dict) -> RecordsStore:
    """A registered extract output's records: its kept copy in xtra-cli's container (`extract/<id>/`), else the
    output where xtra wrote it, if xtra hasn't overwritten it since."""
    src = xtra(ctx)
    if entry.get("copy"):
        return RecordsStore(src, entry["copy"], ctx.catalog, ctx.crawl, ctx.cls)
    prefix = f"{ctx.catalog}/{ctx.crawl}"
    if entry.get("extraction_run"):
        return RecordsStore(src, prefix, ctx.catalog, ctx.crawl, ctx.cls, entry["extraction_run"])
    store = RecordsStore(src, prefix, ctx.catalog, ctx.crawl, ctx.cls)
    seen = _reports_stat(store)
    if seen is None or seen[1] != entry["report_etag"]:
        raise UserError(f"extract output {entry['id']}: xtra has written a newer output over it at "
                        f"{store.describe_location()}; score the latest instead")
    return store


def _reports_stat(store: RecordsStore) -> tuple[list[str], str, datetime] | None:
    """An output's report files, one ETag for all of them, and the latest last-modified time; None with no report."""
    from concurrent.futures import ThreadPoolExecutor

    names = store.reports()
    stat = telemetry.in_this_request(lambda n: store.root.stat("/".join(p for p in (store.base, n) if p)))
    with ThreadPoolExecutor(max_workers=8) as pool:  # a report per property: their stats at once
        stats = list(pool.map(stat, names))
    found = [(n, st) for n, st in zip(names, stats, strict=True) if st is not None]
    if not found:
        return None
    etag = found[0][1].etag if len(found) == 1 and names == ["extract-report.json"] else hashlib.sha256(
        "\n".join(f"{n} {st.etag}" for n, st in found).encode()).hexdigest()[:32]
    modified = max((st.modified or datetime.now(UTC)) for _, st in found).astimezone(UTC)
    return [n for n, _ in found], etag, modified


def _identity(root: Root, base: str, catalog: str, crawl: str) -> dict:
    """What identifies an extract output: its reports' ETag and last-modified time, its counts."""
    store = RecordsStore(root, base, catalog, crawl)
    seen = _reports_stat(store)
    if seen is None:
        raise UserError(f"{store.describe_location()}: no extract report")
    names, etag, modified = seen
    out = _output_fields(store, root.read_json(_join(base, names[0])), names, etag, modified)
    if names != ["extract-report.json"]:
        out["properties"] = sorted(root.read_json(_join(base, n)).get("property") or n for n in names)
    return out


def _output_fields(store: RecordsStore, report: dict, names: list[str], etag: str, modified: datetime) -> dict:
    n = len(store.records())
    written = report.get("records_written") if names == ["extract-report.json"] else None
    return {"id": modified.strftime("%Y-%m-%dT%H-%M-%SZ"), "path": store.describe_location(), "report_etag": etag,
            "last_modified": modified.strftime("%Y-%m-%dT%H:%M:%SZ"), "run_id": report.get("run_id"),
            "discovery_run_id": report.get("discovery_run_id"), "only_golden_sample": report.get("only_golden_sample"),
            "records": n, "records_written": written, "records_mismatch": written is not None and n != written,
            "extracted_with": report.get("xtra_version") or report.get("version")}


def xtra(ctx: Ctx) -> Root:
    """xtra-cli's container: the extract outputs, and the scores the Studio writes under them (approved item 21)."""
    return open_root(xtra_source(ctx.root))


def xtra_source(root: Root) -> str:
    """xtra-cli's container, where it writes extract outputs (xtra_paths.xtra_root)."""
    src = xtra_paths.xtra_root(root)
    if src:
        return src
    raise UserError(f"set {xtra_paths.ENV} to xtra-cli's output root (a folder, or azure://…/xtra-cli-output)")


# --- score documents ---------------------------------------------------------------------------------
def score_ids(ctx: Ctx) -> list[str]:
    return [s["id"] for s in ctx.crawl_class().get("scores", [])]


def score_path(ctx: Ctx, sid: str) -> str:
    """Where a score's score.json and values.parquet are, in xtra-cli's container (xtra_paths.score_dir)."""
    got = next((s for s in ctx.crawl_class().get("scores", []) if s["id"] == sid), None)
    if got is None:
        raise UserError(f"{sid}: no such score")
    return got["path"]


def read(ctx: Ctx, sid: str) -> dict:
    path = score_path(ctx, sid)
    return {**xtra(ctx).read_json(f"{path}/score.json"), "path": path}


def all_scores(ctx: Ctx) -> list[dict]:
    """Every score of the crawl, newest first."""
    ids = score_ids(ctx)
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda s: read(ctx, s), reversed(ids)))


def values(ctx: Ctx, sid: str) -> list[dict]:
    import pyarrow.parquet as pq

    return pq.read_table(xtra(ctx).local_path(f"{score_path(ctx, sid)}/values.parquet")).to_pylist()


def _write(ctx: Ctx, doc: dict, **kw) -> None:
    doc.setdefault("path", score_path(ctx, doc["id"]) if "path" not in doc else doc["path"])
    xtra(ctx).write_json(f"{doc['path']}/score.json", doc, **kw)


def _write_values(ctx: Ctx, doc: dict, rows: list[dict]) -> None:
    import io

    import pyarrow.parquet as pq

    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=SCORE_VALUES), buf, compression="zstd")
    xtra(ctx).write_bytes(f"{doc['path']}/values.parquet", buf.getvalue())


# --- store adapters ----------------------------------------------------------------------------------
class RecordsStore:
    """An extract output under `base` in `root`, as the scorer sees it at `<catalog>/<crawl>/…`: with `run`, today's
    extraction run `extractions/<run>/<class>/<property>/` (read one property at a time through xtra's own
    `extraction_records`); without, an older `records/`. Read-only; records are read once and kept for the next run.

    With a class (`cls`), the scorer sees only that class's records (approved item 23): an older record by its
    `entity_type` (`LearningProgram`), today's files by their `type` (`ceterms:LearningProgram`). A page that holds a
    program and courses then pairs each class's golden records with that class's records only."""

    def __init__(self, root: Root, base: str, catalog: str, crawl: str, cls: str | None = None,
                 run: str | None = None):
        self.root, self.base, self.prefix = root, base.strip("/"), f"{catalog}/{crawl}"
        self.catalog, self.crawl, self.run = catalog, crawl, run
        self.ctdl_class = classes.get(cls) if cls else None
        self._json: dict[str, object] = {}
        self._by_property: dict[str, object] = {}

    def scoring_sets(self, props: set[str]) -> list[tuple[str | None, object, bool]]:
        """(property, its records, whether the run read every page) to score, as `xtra score extraction match` reads
        an extraction run: one per property the run has, however a nested property spaces its steps (xtra's
        `property_path`); an older `records/` output: one for every property."""
        from implementations.score_extraction_match import property_path

        if self.run is None:
            return [(None, self, False)]
        run = {property_path(p) for p in self.properties()}
        return [(p, self.for_property(p), self.whole(p)) for p in sorted(props) if property_path(p) in run]

    @functools.cached_property
    def _xtra(self) -> _Raw:
        return _Raw(self)

    def properties(self) -> list[str]:
        """The properties the extraction run wrote for this store's class."""
        from implementations.score_extraction_transform import extracted_properties

        return extracted_properties(self._xtra, self.catalog, self.crawl, self.run)

    def for_property(self, prop: str):
        """One property's records, as xtra's scorer reads them (kept for the next basis)."""
        from implementations.score_extraction_transform import extraction_records

        if prop not in self._by_property:
            self._by_property[prop] = extraction_records(self._xtra, self.catalog, self.crawl, self.run, prop)
        return self._by_property[prop]

    def whole(self, prop: str) -> bool:
        from implementations.score_extraction_transform import run_is_whole

        return run_is_whole(self._xtra, self.catalog, self.crawl, self.run, prop)

    def summaries(self) -> dict[str, dict]:
        """Each property's `_summary.json` in the run (xtra's counts and how it was run)."""
        from common.keys import EXTRACTION_SUMMARY_FILE
        from implementations.score_extraction_transform import property_folders

        out = {}
        for prop in self.properties():
            for folder in property_folders(self._xtra, self.catalog, self.crawl, self.run, prop):
                out[prop] = self._xtra.get_json(f"{folder}/{EXTRACTION_SUMMARY_FILE}")
        return out

    def found(self) -> Counter:
        """property → the values the run found for it (its summary's `found`; 0 when it found none)."""
        return Counter({p: int(s.get("found") or 0) for p, s in self.summaries().items()})

    def _path(self, key: str) -> str:
        key = key.strip("/")
        if key != self.prefix and not key.startswith(self.prefix + "/"):
            raise FileNotFoundError(key)
        return "/".join(p for p in (self.base, key[len(self.prefix):].strip("/")) if p)

    def _files(self, under: str) -> list[str]:
        try:
            path = self._path(under)
        except FileNotFoundError:
            return []
        cut = len(self.base) + 1 if self.base else 0
        return [f"{self.prefix}/{p[cut:]}" for p in self.root.list(path)]

    @functools.cached_property
    def _built(self):
        """None: an output with `records/`. xtra-cli no longer reads the older `extraction_report/` layout."""
        if self.run is None and self._files(f"{self.prefix}/{EXTRACTION_REPORT}"):
            raise UserError(f"{self.describe_location()}: an older xtra layout (extraction_report/) that xtra-cli no "
                            f"longer reads; score one of its extraction runs (extractions/<run>/) instead")
        return None

    def _built_key(self, key: str) -> bool:
        return key.strip("/").startswith(f"{self.prefix}/records") and self._built is not None

    def list_keys(self, under: str = "") -> list[str]:
        if self._built_key(under):
            return self._built.list_keys(under.strip("/"))
        keys = self._files(under)
        if self.ctdl_class and under.strip("/").startswith(f"{self.prefix}/records"):
            keys = [k for k in keys if not k.endswith(".json") or self.of_class(self.get_json(k))]
        return keys

    def of_class(self, doc) -> bool:
        """A record or an extraction file of this store's class (any, with none; one that names no class: yes)."""
        if self.ctdl_class is None or not isinstance(doc, dict):
            return True
        if doc.get("entity_type") is not None:
            return doc["entity_type"] == self.ctdl_class.entity_type
        if doc.get("type") is not None:
            return doc["type"] == self.ctdl_class.ctdl_type
        return True

    def get_json(self, key: str) -> object:
        if self._built_key(key):
            return self._built.get_json(key.strip("/"))
        if key not in self._json:
            self._json[key] = self.root.read_json(self._path(key))
        return self._json[key]

    def get_text(self, key: str) -> str:
        """A saved page (xtra orders a page's resources by where their values are on it)."""
        return self.root.read_text(self._path(key))

    def describe_location(self) -> str:
        return "/".join(p for p in (self.root.uri, self.base) if p)

    def records(self) -> list[str]:
        return [k for k in self.list_keys(f"{self.prefix}/records") if k.endswith(".json")]

    def reports(self) -> list[str]:
        """The output's report files: `extract-report.json` (older xtra) or one `extraction-<property>-report.json`
        per property extracted (today's xtra), relative to the output. A crawl folder with both (AVC: an older
        run's extract-report.json, then today's extraction_report/) is today's output."""
        folders = self._property_folders()
        if folders:
            return [f"extraction-{f}-report.json" for f in folders]
        if self.root.exists("/".join(p for p in (self.base, "extract-report.json") if p)):
            return ["extract-report.json"]
        # the Studio's copy keeps the records it built and the property reports, not extraction_report/
        return sorted(n for n in (k[len(self.prefix) + 1:] for k in self._files(self.prefix))
                      if PROPERTY_REPORT.fullmatch(n))


    def _property_folders(self) -> list[str]:
        """The property folders of `extraction_report/<resource>/<property>/`, two folder listings deep. Listing every
        file under it took 28 s on Marshall (a file per property of each record) and ran on each visit to Evals."""
        try:
            top = self._path(f"{self.prefix}/{EXTRACTION_REPORT}")
        except FileNotFoundError:
            return []
        return sorted({p for r in self.root.list_dirs(top) for p in self.root.list_dirs(f"{top}/{r}")})


class _Raw:
    """A RecordsStore's files as they are, as xtra's readers see a store: only its class's folder of a run."""

    def __init__(self, store: RecordsStore):
        self.store = store
        self._json: dict[str, object] = {}

    def list_folders(self, under: str) -> list[str]:
        try:
            names = [d.strip("/").rsplit("/", 1)[-1] for d in self.store.root.list_dirs(self.store._path(under))]
        except FileNotFoundError:
            return []
        mine = self.store.ctdl_class and property_key_of(self.store.ctdl_class.ctdl_type)
        if mine and mine in names and under.strip("/").count("/") == 3:  # <catalog>/<crawl>/extractions/<run>
            return [n for n in names if n == mine or not n.startswith("ceterms_")]
        return names

    def get_many(self, keys: list[str]) -> list[bytes]:
        with ThreadPoolExecutor(max_workers=16) as pool:
            return list(pool.map(lambda k: self.store.root.read_bytes(self.store._path(k)), keys))

    def list_keys(self, under: str = "") -> list[str]:
        keys = self.store._files(under)
        if self.store.ctdl_class is None or f"/{EXTRACTIONS}/" in f"/{under.strip('/')}":  # a run: by class folder
            return keys
        return [k for k in keys if not k.endswith(".json") or self.store.of_class(self.get_json(k))]

    def get_json(self, key: str) -> object:
        if key not in self._json:
            self._json[key] = self.store.root.read_json(self.store._path(key))
        return self._json[key]

    def get_text(self, key: str) -> str:
        return self.store.get_text(key)

    def describe_location(self) -> str:
        return self.store.describe_location()


class GoldenStore:
    """A golden dataset's pages {stem: entities}, served from memory at `<catalog>/<crawl>/<stem>/<stem>.json`."""

    def __init__(self, pages: dict[str, list[dict]], catalog: str, crawl: str, where: str):
        self.pages, self.prefix, self.where = pages, f"{catalog}/{crawl}", where

    def list_keys(self, under: str = "") -> list[str]:
        under = under.strip("/")
        return [k for k in (f"{self.prefix}/{s}/{s}.json" for s in sorted(self.pages)) if k.startswith(under)]

    def get_json(self, key: str) -> object:
        parts = key.strip("/").split("/")
        if len(parts) < 2 or parts[-2] not in self.pages:
            raise FileNotFoundError(key)
        return self.pages[parts[-2]]

    def describe_location(self) -> str:
        return self.where


def property_key_of(term: str) -> str:
    from common.keys import property_key

    return property_key(term)


def is_implied(f: dict) -> bool:
    """Implied: inferred, not printed on the page (`location: null`, not `absent`). Scored, and listed per column."""
    return "location" in f and f["location"] is None and f.get("absent") is not True


# --- each property's history (LearningProgram spec §3; approved items 25–28) ------------------------------------
def history_all(root: Root, cls: str, catalogs: list[str], last: int = 7) -> dict[str, dict[str, list[dict]]]:
    """catalog → column → its last `last` history lines (oldest first), for every property of the class with a
    history in xtra-cli's container: one listing of `scores/<class>/`, then one read per file."""
    from common.keys import property_key

    col_of = {property_key(t): column(t) for _, t in model.properties_of(cls) if t}
    want = set(catalogs)
    out: dict[str, dict[str, list[dict]]] = {}
    for path in root.list(f"scores/{cls}"):
        parts = path.split("/")
        if len(parts) != 4 or not parts[3].endswith(".jsonl"):
            continue
        col, catalog = col_of.get(parts[2]), parts[3][: -len(".jsonl")]
        if col is None or catalog not in want:
            continue
        lines = [json.loads(x) for x in root.read_bytes(path).decode().splitlines() if x.strip()][-last:]
        out.setdefault(catalog, {})[col] = [{k: x.get(k) for k in HISTORY_KEYS} for x in lines]
    return out


def history(ctx: Ctx, col: str, last: int | None = None) -> list[dict]:
    """A property's score history in this catalog and class, oldest first (the last `last`)."""
    from common.keys import property_key

    term = dict((column(t), t) for _, t in model.properties_of(ctx.cls) if t).get(col)
    if term is None:
        return []
    try:
        data = xtra(ctx).read_bytes(xtra_paths.history(ctx.cls, property_key(term), ctx.catalog))
    except FileNotFoundError:
        return []
    lines = [json.loads(x) for x in data.decode().splitlines() if x.strip()]
    return lines[-last:] if last else lines


# --- for the Evals tab -------------------------------------------------------------------------------
def goldens(ctx: Ctx) -> list[dict]:
    """What Evals can score against with Rule-matched: each golden dataset version, newest first, then the drafts
    (every extraction, `rs-NNNN`, scored as if it were published), newest first."""
    vs = golden_mod.versions(ctx)
    out = []
    for n in sorted(vs, reverse=True):
        try:
            pub = ctx.read_json(f"{vs[n]['path']}/publication.json", immutable=False)
        except FileNotFoundError:
            pub = {}
        out.append({"id": golden_mod.version_name(n), "kind": "version", "ruleset_version": n,
                    "published_at": pub.get("published_at"), "latest": n == max(vs)})
    for e in sorted(ctx.extractions(), key=lambda e: e["extraction"], reverse=True):
        out.append({"id": e["extraction"], "kind": "draft", "ruleset_version": e["ruleset_version"],
                    "published_at": None, "latest": False})
    return out


def _lineage(ctx: Ctx, doc: dict) -> list[dict]:
    """The lineage of the golden dataset a score read: its version's (for `human-reviewed`, the version it read),
    or a draft's, planned from its extraction."""
    g = doc["golden"]
    m = golden_mod.VERSION.search(g["id"]) or golden_mod.VERSION.search(g.get("from", "").rstrip("/"))
    if m:
        v = golden_mod.versions(ctx).get(int(m.group(1)))
        return ctx.rows(f"{v['path']}/lineage.parquet") if v else []
    if g["kind"] == "draft":
        from .review import LOADER

        return golden_mod.plan(LOADER.review(ctx, g["id"]))["lineage"]
    return []


def studio_targets(ctx: Ctx, doc: dict, rows: list[dict]) -> None:
    """Each scored value's Studio match, through the golden dataset's lineage: `rule_id`, `occurrence_key` and
    `value_index` (the match's), so a note or a verdict on a row in Evals lands on the row the Rules tab shows. A
    course listed twice on a page with the same golden_record_id has one lineage row per listing: the scored values
    take them in order (each tree keeps its records in page order). Values with no lineage get None."""
    by: dict[tuple, list[dict]] = defaultdict(list)
    for r in sorted(_lineage(ctx, doc), key=lambda r: r["value_index"] or 0):
        by[(r["page_stem"], r["golden_record_id"], r["ctdl_property"])].append(r)
    seen: Counter = Counter()
    for r in rows:
        k = (r["page_stem"], r["golden_record_id"], r["ctdl_property"])
        cands = by.get(k, [])
        i = seen[(r["basis"], *k)]
        seen[(r["basis"], *k)] += 1
        hit = cands[min(i, len(cands) - 1)] if cands else None
        r["rule_id"] = hit and hit["rule_id"]
        r["occurrence_key"] = hit and hit["occurrence_key"]
        r["value_index"] = hit and hit["match_value_index"]


def scored_against(ctx: Ctx, output_id: str, golden_id: str) -> bool:
    """Whether a score of this extract output against this golden dataset exists (in any state: a failed one isn't
    retried by itself). From the manifest: a score's path names its output and golden dataset (xtra_paths)."""
    return any(f"/extract/{output_id}/scores/{golden_id}/" in (s.get("path") or "")
               for s in ctx.crawl_class().get("scores", []))


def scored_output(ctx: Ctx, output_id: str) -> bool:
    """Whether this class has scored this extract output against any golden dataset."""
    return any(f"/extract/{output_id}/scores/" in (s.get("path") or "") for s in ctx.crawl_class().get("scores", []))


def changed_columns(ctx: Ctx, golden_id: str) -> list[str] | None:
    """The columns a golden dataset version changed: the ones its publication has that the version before it hadn't;
    None (every column) for a first version, or one that only rewrote its columns."""
    m = golden_mod.VERSION.match(golden_id)
    vs = golden_mod.versions(ctx)
    if not m or int(m.group(1)) not in vs:
        return None
    n = int(m.group(1))

    def cols(v: int) -> set[str]:
        doc = ctx.read_json(f"{vs[v]['path']}/publication.json", immutable=False)
        return set(golden_mod.columns_of(doc.get("properties") or [], ctx.cls))

    before = [v for v in vs if v < n]
    added = cols(n) - (cols(max(before)) if before else set())
    return sorted(added) if before and added else None


# --- Where it's wrong (sme-fixes spec §8.4) ------------------------------------------------------------------------
def wrong_groups(rows: list[dict], key: str = "auto") -> list[dict]:
    """Every unit that isn't a match, grouped by outcome × field (objects) × a grouping key, biggest group first.
    Each group: its count, its courses, one example (golden → extracted, the row's key) and the Studio rows of its
    first courses (`targets`: rule_id, occurrence_key, golden_record_id), which open in the Rules tab."""
    order = {o: i for i, o in enumerate(OUTCOMES)}
    groups = [_wrong_group(*k, rs) for k, rs in _group_wrong(rows, key).items()]
    return sorted(groups, key=lambda g: (-g["units"], order.get(g["outcome"], 9), g["column"], g["key"]))


def _group_wrong(rows: list[dict], key: str) -> dict[tuple, list[dict]]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if r["outcome"] != "match":
            by, k = wrong_key(r, key)
            groups[(r["outcome"], r.get("field") or "", r["column"], by, k)].append(r)
    return groups


def _wrong_group(outcome: str, field_: str, col: str, by: str, k: str, rs: list[dict]) -> dict:
    courses: dict[str, dict] = {}
    for r in rs:
        courses.setdefault(r.get("golden_record_id") or r["page_stem"], r)
    ex = rs[0]
    return {"outcome": outcome, "field": field_ or None, "column": col, "by": by, "key": k,
            "reason": ex.get("reason"), "units": len(rs), "courses": len(courses),
            "example": {"row": ex.get("key"), "golden_record_id": ex.get("golden_record_id"),
                        "golden_value": ex.get("golden_value"), "extracted_value": ex.get("extracted_value"),
                        "rule_id": ex.get("rule_id"), "occurrence_key": ex.get("occurrence_key")},
            "targets": [{"golden_record_id": cid, "rule_id": r.get("rule_id"),
                         "occurrence_key": r.get("occurrence_key")}
                        for cid, r in list(courses.items())[:WRONG_EXAMPLES]]}


def wrong_key(r: dict, key: str = "auto") -> tuple[str, str]:
    """(what it's grouped by, the group's key) for one unit that isn't a match."""
    if key == "subject":
        return "course subject", r.get("subject") or subject(r.get("golden_record_id")) or "—"
    if key == "diff" or (key == "auto" and r["outcome"] in ("wrong", "partial") and r.get("unit") != "object"):
        return "word diff", r.get("reason") or "—"
    if key == "label" or (key == "auto" and r.get("unit") == "object"):
        by_label = _label_key(r, key)
        if by_label is not None:
            return by_label
    return _fallback_key(r)


def _label_key(r: dict, key: str) -> tuple[str, str] | None:
    label = _label(r)
    if label is None:
        return None
    if key == "auto" and r["outcome"] in ("wrong", "partial"):
        return _shape_change(r)
    return "description label", label


def _fallback_key(r: dict) -> tuple[str, str]:
    if r["outcome"] in ("wrong", "partial"):
        return _shape_change(r)
    if r.get("unit") == "absent" or r["outcome"] == "unsure":
        return "reason", r.get("reason") or "—"
    v = r.get("golden_value") if r.get("golden_value") is not None else r.get("extracted_value")
    return "value shape", _shape(v)


def _shape_change(r: dict) -> tuple[str, str]:
    g, x = _field_values(r)
    return "value shape", f"{_shape(g)} → {_shape(x)}"


def _label(r: dict) -> str | None:
    """An object's description label (golden's, else the extracted one's)."""
    for text in (r.get("golden_value"), r.get("extracted_value")):
        obj = _object(text)
        if obj:
            v = obj.get("ceterms:description")
            if v is None and obj:
                v = next(iter(obj.values()))
            return str(v)
    return None


def _field_values(r: dict) -> tuple[str | None, str | None]:
    """The two sides of a row's (worst) differing field, else of its value."""
    g, x = _object(r.get("golden_value")), _object(r.get("extracted_value"))
    name = (r.get("field") or "").split(",")[0]
    if g is not None and name:
        k = next((k for k in g if _short(k) == name), None)
        if k:
            got = (x or {}).get(k)
            return str(g[k]), None if got is None else str(got)
    return r.get("golden_value"), r.get("extracted_value")


def _object(text: str | None) -> dict | None:
    if not text or not text.startswith("{"):
        return None
    try:
        v = json.loads(text)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def _shape(v: str | None) -> str:
    from .strata import shape

    return shape(v) or "(empty)" if v is not None else "nothing"


def subject(golden_record_id: str | None) -> str | None:
    """A course code's subject, for Group by: its leading letters (NS912L → NS)."""
    m = re.match(r"[A-Za-z]+", golden_record_id or "")
    return m.group(0).upper() if m else None


# --- the home page's catalogs table (Evals spec §6.1, §6.2) ------------------------------------------------------
def column_statuses(ctx: Ctx, cache: dict | None = None) -> dict[str, dict]:
    """column → {status, ruleset, human, rule, found, no_rule}: `published` (in the latest golden dataset; `ruleset`
    names it), `needs work` (known wrong values: values its rule finds are marked wrong), or `in review`; `human` /
    `rule`: the column's values in the latest golden dataset as publishing writes it now (an expert reviewed them / its
    approved rule labels them; 0 while the column isn't published), `found`: the values its rules found in the latest
    extraction; `no_rule`: the property has no rule in this catalog yet (shown "—"). From the rules, the annotation
    log and golden.plan.

    `cache` keeps the result until the log moves, a new extraction or publication lands, or a role changes. The key is
    worked out without loading an extraction, so a warm home page loads none; a cold one loads each catalog's latest
    extraction without its parent (statuses don't use it), and the snapshot cache lets them go again."""
    from .review import LOADER

    vs, doc = _latest_publication(ctx)
    log = LOADER.log(ctx)
    log.events(FRESH)  # reads what was appended since (unless just read), so the offset is current
    key = ("column-statuses", ctx.catalog, ctx.cls, ctx.crawl, ctx.latest_extraction(), doc.get("publication"),
           doc.get("published_at"), log.offset, LOADER.generation)  # by class: each class's counts are kept apart
    if cache is not None and key in cache:
        return cache[key]
    out = _statuses(ctx, LOADER.review(ctx, with_parent=False), doc, vs)
    if cache is not None:
        _keep_latest(cache, key, out)
    return out


def _latest_publication(ctx: Ctx) -> tuple[dict, dict]:
    """The golden dataset versions, and the latest one's publication.json ({} with none)."""
    vs = golden_mod.versions(ctx)
    if not vs:
        return vs, {}
    try:
        return vs, ctx.read_json(f"{vs[max(vs)]['path']}/publication.json", immutable=False)
    except FileNotFoundError:
        return vs, {}


def _statuses(ctx: Ctx, rv, doc: dict, vs: dict) -> dict[str, dict]:
    published = set(doc.get("properties") or [])
    counts = _column_counts(ctx, rv, doc)
    return {column_key(r["property"], r["ctdl_property"]): _status_of(rv, r, counts.get(r["property"], {}),
                                                                      published, vs)
            for r in golden_mod.property_rules(rv)}


def _status_of(rv, r: dict, c: dict, published: set[str], vs: dict) -> dict:
    st = rv.rule_status(r["rule_id"])  # cached: property_rules just worked it out
    n = {"human": c.get("human", 0), "rule": c.get("rule", 0), "found": c.get("found", 0),
         "engineer": st.get("engineer_values", 0), "ai": st.get("ai_values", 0), "records": st.get("total", 0)}
    no_rule = rv.snap.rules[r["rule_id"]]["definition"].get("rule_type") == "none"
    if r["property"] in published:
        return {"status": "published", "ruleset": max(vs), **n, "no_rule": no_rule}
    return {"status": "needs work" if r["status"] == "needs work" else "in review", "ruleset": None,
            **n, "no_rule": no_rule}


def _keep_latest(cache: dict, key: tuple, out: dict) -> None:
    for old in [k for k in cache if isinstance(k, tuple) and k[:4] == key[:4]]:  # this catalog's older counts
        del cache[old]
    cache[key] = out


def _column_counts(ctx: Ctx, rv, doc: dict) -> dict[str, Counter]:
    """property → Counter(human, rule, found): the latest golden dataset's values as golden.plan writes them (on
    its publication's extraction, its properties), and the values the latest extraction's rules found (each item
    of a list counts)."""
    from .review import LOADER

    pub_rv = LOADER.review(ctx, doc["extraction"], with_parent=False) \
        if doc.get("extraction") and doc["extraction"] != rv.snap.ext else rv
    out: dict[str, Counter] = {}
    for row in golden_mod.plan(pub_rv, set(doc.get("properties") or []))["lineage"]:
        out.setdefault(row["property"], Counter())[row["approval"]] += 1
    for rid, r in rv.snap.rules.items():
        if r["kind"] == "property" and r.get("property_label"):
            out.setdefault(r["property_label"], Counter())["found"] += rv.snap.values(rid)
    return out


def latest_score(ctx: Ctx, basis: str, cache: dict | None = None) -> dict | None:
    """The newest finished score of xtra's latest extract output against the latest golden dataset, on one basis
    (human: the human-reviewed values, scored as `human-reviewed` or as the latest version; rule: the latest version's
    rule-matched values). None if there's no such score yet. Only score.json files are read (newest first); done ones
    are kept in `cache`."""
    outs, latest = outputs(ctx), latest_golden(ctx)
    if not outs or not latest:
        return None
    want = {HUMAN_REVIEWED, latest} if basis == "human" else {latest}
    for sid in reversed(score_ids(ctx)):
        doc = _score_doc(ctx, sid, cache)
        res = (doc.get("results") or {}).get(basis)
        if doc["status"] == "done" and res and doc["output"]["id"] == outs[-1]["id"] and doc["golden"]["id"] in want:
            return _score_summary(doc, res)
    return None


def _score_doc(ctx: Ctx, sid: str, cache: dict | None) -> dict:
    key = ("score.json", ctx.catalog, ctx.cls, ctx.crawl, sid)  # each class numbers its own scores
    doc = (cache or {}).get(key) or read(ctx, sid)
    if doc["status"] == "done" and cache is not None:
        cache[key] = doc
    return doc


def _score_summary(doc: dict, res: dict) -> dict:
    return {"id": doc["id"], "golden": doc["golden"]["id"], "output": doc["output"]["id"],
            "output_at": doc["output"].get("last_modified"), "values": res["values"],
            "outcomes": res["outcomes"], "by_column": res.get("by_column") or {},
            "implied": sorted(res.get("implied") or {})}


def coverage(columns: dict[str, dict], cls: str = "course") -> int:
    """Properties with a rule in this catalog (§4.9)."""
    labels = column_labels(cls)
    return sum(1 for k, c in columns.items() if k in labels and not c.get("no_rule"))


def columns_in_order(counts: Counter, cls: str = "course") -> list[str]:
    """Required columns first, then Phase 1's and then Phase 2's, each by values experts reviewed across catalogs
    (`counts`, by rule id), then sheet order: the Rules tab's order (§4.8)."""
    from .properties import tier

    rest = [r for r in model.property_rows(cls) if not r["required"]]
    rest.sort(key=lambda r: (tier(r) == "phase2", -counts.get(r["rule_id"], 0), r["sheet_row"]))
    return required_columns(cls) + [column_key(r["label"], r["path"] or None) for r in rest]


def column_labels(cls: str = "course") -> dict[str, str]:
    """Every property's column → its name, in the fixed order (property-rules spec §4.9)."""
    return {column_key(label, t): (column(t).replace(">", " → ") if t else label) for label, t in model.properties_of(cls)}


def column_tiers(cls: str = "course") -> dict[str, str]:
    """column → its tier (`required`, `phase1`, `phase2`): the home page's column groups (LearningProgram spec, item 12)."""
    from .properties import tier

    return {column_key(r["label"], r["path"] or None): tier(r) for r in model.property_rows(cls)}


def required_columns(cls: str = "course") -> list[str]:
    return [column_key(r["label"], r["path"] or None) for r in model.property_rows(cls) if r["required"]]


def column_key(label: str, path: str | None) -> str:
    """A home-table column: the CTDL path without prefixes, or the label for a property with no CTDL term."""
    return column(path) if path else label


# --- CLI ---------------------------------------------------------------------------------------------
def cmd_score(args) -> int:
    ctx = Ctx.from_args(args)
    doc = score(ctx, _golden_asked(args), args.output, by=args.by, reason="golden-datasets score")
    out = doc["output"]
    print(f"{doc['id']}: extract output {out['id']} ({out['records']:,} records) vs {doc['golden']['id']} "
          f"[{doc['status']}]")
    if doc["status"] == "failed":
        print(f"  failed: {doc['error']}")
        return 1
    _print_results(doc)
    return 0


def _golden_asked(args) -> str | None:
    return HUMAN_REVIEWED if args.human_reviewed else args.draft or (
        golden_mod.version_name(args.ruleset) if args.ruleset else None)


def _print_results(doc: dict) -> None:
    out = doc["output"]
    print(_line("human-reviewed", doc["results"].get("human")))
    print(_line("rule-matched", doc["results"].get("rule")))
    if out.get("records_mismatch"):
        print(f"  warning: {out['records']:,} records in the folder, the report says {out['records_written']:,}")
    if doc.get("slot_names"):
        print(f"  warning: {SLOT_NAMES}")


def _line(name: str, r: dict | None) -> str:
    if not r:
        return f"  {name:<15} no values to score"
    o = r["outcomes"]
    rate = "n/a" if r["exact_match_rate"] is None else f"{r['exact_match_rate']:.1%}"
    line = (f"  {name:<15} {rate} exact of {r['values']:,} values · match {o['match']:,} · partial {o['partial']:,} "
            f"· wrong {o['wrong']:,} · missing {o['missing']:,}")
    if "extra" in o:  # a score from before sme-fixes has no extra, unsure, found or right
        pct = lambda x: "n/a" if x is None else f"{x:.1%}"  # noqa: E731
        line += (f" · unsure {o.get('unsure', 0):,} · extra {o['extra']:,}\n  {'':<15} found (recall) "
                 f"{pct(r.get('found'))} · right (precision) {pct(r.get('right'))} of {r.get('extracted', 0):,} "
                 f"candidates")
    return line


# --- small helpers -----------------------------------------------------------------------------------
def column(ctdl_property: str) -> str:
    """The column's name in Evals: the CTDL path without prefixes (`creditValue>minValue`); shown with arrows."""
    return ">".join(t.split(":", 1)[-1] for t in ctdl_property.split(">"))


def _text(v) -> str | None:
    if v is None:
        return None
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def _short(name: str) -> str:
    return name.split(":", 1)[-1]


def _words(v) -> list[str]:
    return str(v or "").casefold().split()


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def _join(*parts: str) -> str:
    return "/".join(p for p in parts if p)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
