"""What the Studio shows beside xtra's score: extras and "not on the page" claims.

xtra's scorer (xtra-cli `implementations/score_extraction_match.py`) scores every golden value against the record it
pairs with, and lists each value that isn't an exact match in its report's `outliers`. The Studio also shows two things
xtra's report doesn't list:

- **extras**: extracted values with no golden partner, for a property the golden record covers (they lower `right`);
- **claims**: properties a record explicitly says are not on the page (a `null` in its `expected`), which explain a
  missing value ("claimed not on the page").

Both are read here from the same records, paired the way xtra pairs them (its `_record_keys_by_stem`: a page's records
in page order, golden record N with record N) and with xtra's own reading of a record (`extracted_values`). xtra's
outcomes are taken as they are: an extracted value is an extra only when xtra's report shows no golden value used it.
The Studio follows xtra; when xtra's scorer changes, this follows it.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def extras_and_claims(records: object, pages: dict[str, list[dict]], catalog: str, crawl: str,
                      exact: dict) -> tuple[list[dict], set[tuple[str, int, str]]]:
    """(extras, claims) of one exact report: each extra {stem, entity, ctdl_property, extracted_value, unit}, and the
    (stem, entity, property) a record claims are not on the page."""
    from implementations import score_extraction_match as xm

    keys_by_stem = xm._record_keys_by_stem(records, catalog, crawl)
    outliers: dict[tuple, list[dict]] = defaultdict(list)
    for o in exact["outliers"]:
        outliers[(o["stem"], o["entity"], o["ctdl_property"])].append(o)
    extras: list[dict] = []
    claims: set[tuple[str, int, str]] = set()
    for page in exact["pages"]:
        if page["status"] == xm.STATUS_SCORED:
            recs = [records.get_json(k) for k in keys_by_stem.get(page["stem"], [])]
            for i, ent in enumerate(pages.get(page["stem"]) or []):
                if i < len(recs) and isinstance(recs[i], dict):
                    _entity(page["stem"], i, ent, recs[i], outliers, extras, claims)
    return extras, claims


def _entity(stem: str, i: int, ent: dict, record: dict, outliers: dict, extras: list[dict], claims: set) -> None:
    """One golden record against its record: the unused values of each property it covers, and its null claims."""
    from implementations import score_extraction_match as xm

    pool = xm.extracted_values(record)
    nulls = {p for p, v in (record.get("expected") or {}).items() if v is None}
    fields: dict[str, list[dict]] = defaultdict(list)
    for f in ent["fields"]:
        fields[f["ctdl_property"]].append(f)
    for prop, fs in fields.items():
        if prop not in pool and any(prop == n or prop.startswith(n + ">") for n in nulls):
            claims.add((stem, i, prop))
        left = _unused(prop, fs, list(pool.get(prop) or []), outliers[(stem, i, prop)])
        extras += [{"stem": stem, "entity": i, "ctdl_property": prop, "extracted_value": v,
                    "unit": "object" if isinstance(v, dict) else "value"} for v in left]


def _unused(prop: str, fields: list[dict], candidates: list[Any], outliers: list[dict]) -> list[Any]:
    """The candidates no golden value used, by xtra's report: an outlier used the value it shows (none when missing);
    an exact match used a value identical to its golden one (an absent golden value matches only when none was free,
    so it used nothing)."""
    from implementations import score_extraction_match as xm

    left = list(candidates)
    for o in outliers:
        if o["outcome"] != xm.OUTCOME_MISSING and o["extracted_value"] is not None:
            _take(left, lambda c, v=o["extracted_value"]: c is v or c == v)
    for f in _matched(fields, outliers):
        if not xm.is_absent(f):
            _take(left, lambda c, want=f["value"]: xm.is_exact(want, c, prop))
    return left


def _matched(fields: list[dict], outliers: list[dict]) -> list[dict]:
    """The golden fields xtra matched exactly: those its outliers don't name (by golden value, once each)."""
    named = [o["baseline_value"] for o in outliers]
    out = []
    for f in fields:
        if f["value"] in named:
            named.remove(f["value"])
        else:
            out.append(f)
    return out


def _take(left: list[Any], test) -> None:
    """Remove the first candidate that passes the test."""
    for j, c in enumerate(left):
        if test(c):
            del left[j]
            return
