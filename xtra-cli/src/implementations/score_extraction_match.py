"""Match extracted records against a baseline.

A baseline file is a list of entities, each a list of
{ctdl_property, value, source_url} fields. The script does not care whether
the baseline is verified; it only compares what was extracted with it.

Two modes, never blended:

- exact: a field matches only when the extracted value is identical to the
  baseline value. The share of exact matches is what extraction aims for.
- partial: the exact matches are set aside and only the rest is looked at,
  each by text similarity. A similarity of PARTIAL_THRESHOLD or more is
  partial, anything lower is wrong. This tells how much non-exactness the
  extractor shows, and exact matches cannot hide it.

- Text similarity - for similarity algorithm See `similarity()`.

Nothing is averaged. A report carries counts, and every field that is not
an exact match is listed in `outliers`, worst first.

A baseline field with `"location": null` is implied: inferred, not printed
on the page (inCatalog is the page's address, lifeCycleStatusType is Active
for a listed course). It is scored like any other field and also counted
under `implied`.

A baseline field with `"absent": true` and a null value says the property
has no value for the resource. It matches when nothing was extracted for it,
and is a mismatch when something was.

A property the extractor never emitted counts as missing, and a property the
baseline does not have is listed as an extra and never costs anything.

A baseline entity with a `golden_record_id` pairs with the record extract
named the same (`<catalog>_<id>`), so a page's baseline can leave out a
resource it has no values for. A baseline without ids pairs by position.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict, deque
from collections.abc import Sequence
from typing import Any

from rapidfuzz import fuzz

from common.clock import run_id_for_path
from common.keys import (
    baseline_run_prefix,
    extract_report_key,
    normalize_property_path,
    records_prefix,
)
from implementations.extract_credit import credit_number

REPORT_SCHEMA = "xtra-extraction-match-report-1"

MODE_EXACT = "exact"
MODE_PARTIAL = "partial"
MODES = (MODE_EXACT, MODE_PARTIAL)

PARTIAL_THRESHOLD = 0.8

OUTCOME_MATCH = "match"
OUTCOME_MISMATCH = "mismatch"
OUTCOME_PARTIAL = "partial"
OUTCOME_WRONG = "wrong"
OUTCOME_MISSING = "missing"
MODE_OUTCOMES = {
    MODE_EXACT: (OUTCOME_MATCH, OUTCOME_MISMATCH, OUTCOME_MISSING),
    MODE_PARTIAL: (OUTCOME_PARTIAL, OUTCOME_WRONG, OUTCOME_MISSING),
}

STATUS_SCORED = "scored"
STATUS_SKIPPED = "skipped"
# Extract read the whole catalog and wrote nothing for this baseline page.
STATUS_NOT_EXTRACTED = "not_extracted"

CREDIT_VALUE = "ceterms:creditValue"
CREDIT_MIN = "ceterms:creditMinValue"
CREDIT_MAX = "ceterms:creditMaxValue"
CREDIT_UNIT = "ceterms:creditUnitType"
SUBJECT_WEBPAGE = "ceterms:subjectWebpage"
NAME = "ceterms:name"

# How the keys of a nested creditValue profile read as baseline properties.
# A single printed credit is both the minimum and the maximum.
CREDIT_PROFILE_KEYS = {
    "ceterms:value": (CREDIT_MIN, CREDIT_MAX),
    "ceterms:minValue": (CREDIT_MIN,),
    "ceterms:maxValue": (CREDIT_MAX,),
    "ceterms:unitText": (CREDIT_UNIT,),
}


_NUMBER_RE = re.compile(r"^[+-]?\d+(\.\d+)?$")
_SPACE_RE = re.compile(r"\s+")
_NOT_ALNUM_RE = re.compile(r"[\W_]+")
_TRAILING_PUNCTUATION = " .,;:"


class ExtractionMatchError(Exception):
    """Matching could not run at all, as opposed to a page matching badly."""


def extracted_values(record: dict) -> dict[str, list[Any]]:
    """What the record's `expected` says, as {ctdl property: [values]}.

    `expected` is a flat {ceterms property: value} object. Credits are read
    the way the baseline prints them, so a creditValue of 3 can satisfy a
    baseline creditMinValue of 3. A record without `expected` has no values.
    """
    pool: dict[str, list[Any]] = {}

    def add(prop: str, value: Any) -> None:
        pool.setdefault(normalize_property_path(prop), []).append(value)

    for prop, value in (record.get("expected") or {}).items():
        if value is None:
            continue
        for item in value if isinstance(value, list) else [value]:
            _add_profile(prop, item, add)

    if record.get("source_url") and SUBJECT_WEBPAGE not in pool:
        add(SUBJECT_WEBPAGE, record["source_url"])
    return pool


def _add_profile(prop: str, item: Any, add) -> None:
    if not isinstance(item, dict):
        add(prop, item)
        if prop == CREDIT_VALUE:
            add(CREDIT_MIN, item)
            add(CREDIT_MAX, item)
        return
    if prop == CREDIT_VALUE:
        for key, targets in CREDIT_PROFILE_KEYS.items():
            if item.get(key) is not None:
                for target in targets:
                    add(target, item[key])
    elif item.get(NAME) is not None:
        add(prop, item[NAME])


def as_number(value: Any) -> float | None:
    """The number a value prints, or None for text."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and _NUMBER_RE.match(value.strip()):
        return float(value.strip())
    return None


def normalize(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = _SPACE_RE.sub(" ", text).strip()
    return text.rstrip(_TRAILING_PUNCTUATION)


_PATH_STEP_RE = re.compile(r"\s*>\s*")


def property_path(prop: str) -> str:
    """A nested property without spaces between its steps. An extraction
    folder names it "ceterms:creditValue > schema:value", its extractor and
    the baseline "ceterms:creditValue>schema:value"."""
    return _PATH_STEP_RE.sub(">", prop.strip())


def is_implied(field: dict) -> bool:
    """The golden data says the value is not on the page (location: null)."""
    return "location" in field and field["location"] is None


def is_absent(field: dict) -> bool:
    """The golden data says the property has no value for the resource: a
    single credit amount has no minValue or maxValue."""
    return bool(field.get("absent")) and field["value"] is None


# Credit amounts compare as numbers: golden keeps "3.0" and "Three" as
# printed, the extractors write 3.
CREDIT_NUMBER_PROPERTIES = frozenset(
    {
        "ceterms:creditValue.schema:value",
        "ceterms:creditValue.schema:minValue",
        "ceterms:creditValue.schema:maxValue",
    }
)


def is_exact(baseline: Any, candidate: Any, prop: str = "") -> bool:
    """Identical as printed, ignoring case: "Credit Hours" is "credit
    hours". No spacing or punctuation leniency, except that a credit
    amount is the same number however it is printed."""
    if prop in CREDIT_NUMBER_PROPERTIES:
        number = credit_number(baseline)
        if number is not None and number == credit_number(candidate):
            return True
    return (
        baseline == candidate
        or str(baseline).casefold() == str(candidate).casefold()
    )


def similarity(baseline: Any, candidate: Any) -> float:
    """0..1: how close one extracted value is to one baseline value.

    Numbers compare as numbers: 1.0 when equal, else 0.0. Text is scored
    with rapidfuzz `fuzz.ratio` (normalized Indel similarity,
    2 * LCS / (len(a) + len(b))) on the normalized values and on the
    same values with punctuation and spaces stripped, keeping the higher.
    """
    baseline_number = as_number(baseline)
    candidate_number = as_number(candidate)
    if baseline_number is not None and candidate_number is not None:
        return 1.0 if baseline_number == candidate_number else 0.0

    left, right = normalize(baseline), normalize(candidate)
    if left == right:
        return 1.0
    squashed = fuzz.ratio(
        _NOT_ALNUM_RE.sub("", left), _NOT_ALNUM_RE.sub("", right)
    )
    return max(fuzz.ratio(left, right), squashed) / 100


def outcome_for(mode: str, exact: bool, score: float) -> str:
    if mode == MODE_EXACT:
        return OUTCOME_MATCH if exact else OUTCOME_MISMATCH
    return OUTCOME_PARTIAL if score >= PARTIAL_THRESHOLD else OUTCOME_WRONG


def match_entity(
    baseline_fields: list[dict], record: dict | None, mode: str
) -> dict:
    """Match one baseline entity against its record, or against nothing.

    Exact pairs are taken first. What is left is paired by similarity, best
    pair first, so each extracted value answers only one baseline value. In
    partial mode the exact pairs are counted but left out of `fields`.
    Implied baseline fields are scored, and counted.
    """
    baseline_fields = [
        dict(f, ctdl_property=normalize_property_path(f["ctdl_property"]))
        for f in baseline_fields
    ]
    implied = sum(1 for f in baseline_fields if is_implied(f))
    pool = extracted_values(record) if record else {}

    by_property: dict[str, list[int]] = {}
    for index, field in enumerate(baseline_fields):
        by_property.setdefault(field["ctdl_property"], []).append(index)

    results: list[dict | None] = [None] * len(baseline_fields)
    for prop, indexes in by_property.items():
        candidates = pool.get(prop) or []
        taken_baseline: set[int] = set()
        taken_candidate: set[int] = set()

        for i in indexes:
            for j, candidate in enumerate(candidates):
                if j not in taken_candidate and is_exact(
                    baseline_fields[i]["value"], candidate, prop
                ):
                    taken_baseline.add(i)
                    taken_candidate.add(j)
                    results[i] = _field_result(
                        baseline_fields[i], 1.0, candidate, True, mode
                    )
                    break

        # An absent value matches an extractor that found none too, and is
        # a mismatch against one that claimed a value the page lacks. With no
        # record at all, nothing was extracted to agree with it: missing.
        for i in indexes:
            if record is None or not is_absent(baseline_fields[i]):
                continue
            taken_baseline.add(i)
            j = next(
                (j for j in range(len(candidates)) if j not in taken_candidate),
                None,
            )
            if j is None:
                results[i] = _field_result(
                    baseline_fields[i], 1.0, None, True, mode
                )
            else:
                taken_candidate.add(j)
                results[i] = _field_result(
                    baseline_fields[i], 0.0, candidates[j], False, mode
                )

        pairs = sorted(
            (
                (similarity(baseline_fields[i]["value"], candidate), i, j)
                for i in indexes
                if i not in taken_baseline
                for j, candidate in enumerate(candidates)
                if j not in taken_candidate
            ),
            key=lambda pair: (-pair[0], pair[1], pair[2]),
        )
        for score, i, j in pairs:
            if i in taken_baseline or j in taken_candidate:
                continue
            taken_baseline.add(i)
            taken_candidate.add(j)
            results[i] = _field_result(
                baseline_fields[i], score, candidates[j], False, mode
            )

    exact_count = sum(1 for r in results if r and r["exact"])
    fields = [
        result or _missing_result(baseline_fields[i])
        for i, result in enumerate(results)
    ]
    if mode == MODE_PARTIAL:
        fields = [f for f in fields if not f["exact"]]
    for field in fields:
        del field["exact"]
    return {
        "record_id": record.get("record_id") if record else None,
        "fields": fields,
        "excluded_exact": exact_count if mode == MODE_PARTIAL else 0,
        "implied": implied,
        "unscored_extras": sorted(set(pool) - set(by_property)),
    }


def _field_result(
    field: dict, score: float, extracted: Any, exact: bool, mode: str
) -> dict:
    return {
        "ctdl_property": field["ctdl_property"],
        "baseline_value": field["value"],
        "extracted_value": extracted,
        "similarity": round(score, 4),
        "outcome": outcome_for(mode, exact, score),
        "exact": exact,
    }


def _missing_result(field: dict) -> dict:
    return {
        "ctdl_property": field["ctdl_property"],
        "baseline_value": field["value"],
        "extracted_value": None,
        "similarity": None,
        "outcome": OUTCOME_MISSING,
        "exact": False,
    }


def baseline_entities(payload: object) -> list[list[dict]]:
    """Each entity's usable fields. Raises ValueError for a malformed file."""
    entities = [payload] if isinstance(payload, dict) else payload
    if not isinstance(entities, list) or not entities:
        raise ValueError("a baseline file is a non-empty list of entities")
    out: list[list[dict]] = []
    for entity in entities:
        fields = entity.get("fields") if isinstance(entity, dict) else None
        if not isinstance(fields, list) or not fields:
            raise ValueError("every baseline entity needs a list of fields")
        for field in fields:
            if (
                not isinstance(field, dict)
                or not field.get("ctdl_property")
                or "value" not in field
            ):
                raise ValueError(
                    "every baseline field needs ctdl_property and value"
                )
        out.append(
            [
                dict(
                    f, ctdl_property=normalize_property_path(f["ctdl_property"])
                )
                for f in fields
            ]
        )
    return out


def baseline_entity_classes(payload: object) -> list[str]:
    """Class per baseline entity, aligned with fields and golden IDs.

    Older golden/silver course files have no class metadata. They belong
    to Course, never to another class merely because properties overlap.
    New baselines should declare ctdl_class explicitly.
    """
    entities = [payload] if isinstance(payload, dict) else payload
    if not isinstance(entities, list):
        raise TypeError("a baseline file is a list of entities")
    classes = []
    for entity in entities:
        term = entity.get("ctdl_class", entity.get("type", "ceterms:Course"))
        if not isinstance(term, str) or not term.strip():
            raise ValueError("baseline entity class must be a CTDL class")
        classes.append(term.strip())
    return classes


def baseline_ids(payload: object) -> list[str | None]:
    """Each entity's `golden_record_id`, or None where it has none."""
    entities = [payload] if isinstance(payload, dict) else payload
    if not isinstance(entities, list):
        return []
    return [
        entity.get("golden_record_id")
        if isinstance(entity, dict)
        and isinstance(entity.get("golden_record_id"), str)
        and entity["golden_record_id"].strip()
        else None
        for entity in entities
    ]


# A repeat of one id: extract's "-2", "-3" (in the order it reads pages, across
# the catalog) and the golden data's "~2" (one code naming two courses).
_REPEAT_RE = re.compile(r"(?:-|~)\d+$")


def join_key(record_id: str, catalog_id: str = "") -> str:
    """The id a baseline entity and a record are paired on: without
    extract's `<catalog_id>_` prefix and whitespace, upper-cased.
    "BMR 785" and "catalog-example-edu_BMR785" are both BMR785."""
    prefix = f"{catalog_id}_"
    if catalog_id and record_id.startswith(prefix):
        record_id = record_id[len(prefix) :]
    return _SPACE_RE.sub("", record_id).upper()


def base_key(key: str) -> str:
    """A join key with its repeat marker set aside: BMR785-2 is BMR785."""
    return _REPEAT_RE.sub("", key)


def pairs_by_id(
    entity_ids: Sequence[str | None],
    records: list[dict],
    catalog_id: str,
) -> list[dict | None] | None:
    """Each baseline entity's record, paired by id, or None when the page
    can't be paired that way.

    Ids pair when every entity has one and every record is one extract
    named (`<catalog_id>_<id>`). Equal keys pair first. What is left pairs on
    the key without its repeat marker, n-th entity with n-th record in page
    order, since a repeat's number says when extract read it, not which
    course it is. An entity left over has no record.
    """
    prefix = f"{catalog_id}_"
    if (
        not catalog_id
        or not entity_ids
        or any(i is None for i in entity_ids)
        or not all(
            str(r.get("record_id") or "").startswith(prefix) for r in records
        )
    ):
        return None

    keys = [join_key(str(i)) for i in entity_ids]
    record_keys = [join_key(r["record_id"], catalog_id) for r in records]
    paired: list[dict | None] = [None] * len(keys)
    taken: set[int] = set()

    for key_of in (lambda key: key, base_key):
        # Each key's records, in page order.
        by_key: dict[str, deque[int]] = defaultdict(deque)
        for j, record_key in enumerate(record_keys):
            if j not in taken:
                by_key[key_of(record_key)].append(j)
        for i, key in enumerate(keys):
            waiting = by_key.get(key_of(key))
            if paired[i] is None and waiting:
                j = waiting.popleft()
                taken.add(j)
                paired[i] = records[j]
    return paired


def match_page(
    entities: list[list[dict]],
    records: list[dict],
    mode: str,
    *,
    entity_ids: Sequence[str | None] = (),
    catalog_id: str = "",
) -> dict:
    """Pair baseline entities with the page's records and match each pair.

    Entities that name their records (`entity_ids`) pair with them by id
    (`pairs_by_id`). Otherwise by position: the first baseline entity belongs
    to the page's own record and the rest to the extra-entity records, in
    record id order. An entity with no record to pair with matches as
    all-missing.
    """
    paired = (
        pairs_by_id(entity_ids, records, catalog_id)
        if len(entity_ids) == len(entities)
        else None
    )
    if paired is None:
        paired = [
            records[index] if index < len(records) else None
            for index in range(len(entities))
        ]
    return {
        "entities": [
            match_entity(fields, record, mode)
            for fields, record in zip(entities, paired, strict=True)
        ]
    }


def _counts(outcomes: tuple[str, ...], fields: list[dict]) -> dict[str, int]:
    return {
        outcome: sum(1 for f in fields if f["outcome"] == outcome)
        for outcome in outcomes
    }


def _outlier_order(outlier: dict) -> tuple:
    similarity_ = outlier["similarity"]
    return (
        outlier["outcome"] != OUTCOME_MISSING,
        0.0 if similarity_ is None else similarity_,
        outlier["stem"],
        outlier["entity"],
        outlier["ctdl_property"],
    )


def summarize(
    *,
    mode: str,
    catalog_folder: str,
    run_id: str,
    pages: list[dict],
    out_of_scope: list[str],
    malformed: list[dict],
    ctdl_properties: Sequence[str] = (),
) -> dict:
    """The report: counts by outcome, by property and by page, then outliers.

    No score is averaged anywhere. `outliers` lists every field that is not
    an exact match, worst first, so problems surface instead of dissolving
    into a mean.
    """
    outcomes = MODE_OUTCOMES[mode]
    all_fields: list[dict] = []
    by_property: dict[str, list[dict]] = {}
    outliers: list[dict] = []
    page_rows: list[dict] = []
    excluded_exact = 0
    implied = 0

    for page in pages:
        page_fields: list[dict] = []
        for index, entity in enumerate(page["entities"]):
            excluded_exact += entity["excluded_exact"]
            implied += entity["implied"]
            for field in entity["fields"]:
                page_fields.append(field)
                by_property.setdefault(field["ctdl_property"], []).append(field)
                if field["outcome"] != OUTCOME_MATCH:
                    outliers.append(
                        {
                            "stem": page["stem"],
                            "entity": index,
                            "record_id": entity["record_id"],
                            **field,
                        }
                    )
        all_fields += page_fields
        counts = _counts(outcomes, page_fields)
        page_rows.append(
            {
                "stem": page["stem"],
                "status": page["status"],
                "fields": len(page_fields),
                "outcomes": counts,
                "not_exact": len(page_fields) - counts.get(OUTCOME_MATCH, 0),
            }
        )

    report: dict[str, Any] = {
        "schema": REPORT_SCHEMA,
        "mode": mode,
        "catalog_folder": catalog_folder,
        "run_id": run_id_for_path(run_id),
        "ctdl_properties": list(ctdl_properties),
        "pages_scored": sum(1 for p in pages if p["status"] == STATUS_SCORED),
        "pages_skipped": sum(1 for p in pages if p["status"] == STATUS_SKIPPED),
        "pages_not_extracted": sum(
            1 for p in pages if p["status"] == STATUS_NOT_EXTRACTED
        ),
        "pages_out_of_scope": len(out_of_scope),
        "fields_total": len(all_fields),
        "outcomes": _counts(outcomes, all_fields),
        "implied": implied,
    }
    if mode == MODE_EXACT:
        matched = report["outcomes"][OUTCOME_MATCH]
        report["exact_match_rate"] = (
            round(matched / len(all_fields), 4) if all_fields else None
        )
    else:
        report["partial_threshold"] = PARTIAL_THRESHOLD
        report["excluded_exact"] = excluded_exact
    report.update(
        {
            "by_property": {
                prop: {"fields": len(fields), **_counts(outcomes, fields)}
                for prop, fields in sorted(by_property.items())
            },
            "pages": sorted(
                page_rows, key=lambda p: (-p["not_exact"], p["stem"])
            ),
            "outliers": sorted(outliers, key=_outlier_order),
            "out_of_scope": sorted(out_of_scope),
            "malformed": sorted(malformed, key=lambda m: m["stem"]),
        }
    )
    return report


def match_extraction_run(
    records_store: object,
    baseline_store: object,
    catalog_folder: str,
    run_id: str,
    mode: str,
    *,
    whole_catalog: bool = False,
    ctdl_properties: Sequence[str] = (),
    baseline_run_id: str | None = None,
    ctdl_class: str | None = None,
) -> dict:
    """Match every baseline page of one run against the records it wrote.

    A baseline page whose extract was considered but skipped is all missing,
    since that is an extractor miss. So is one extract wrote nothing for
    when it read the whole catalog (`whole_catalog`): discovery gave the
    page another label, or its course had no code to name it by. Otherwise
    a page with no records may simply have been left out, by
    --only-golden-sample or --limit, and is listed and not counted.

    With `ctdl_properties`, only the baseline fields of those properties are
    matched, however a nested property spaces its steps (`property_path`).
    Entities keep their places, so pairing with records is unchanged.
    """
    ctdl_properties = tuple(normalize_property_path(p) for p in ctdl_properties)
    baseline_run_id = baseline_run_id or run_id
    baseline_stems = _baseline_stems(
        baseline_store, catalog_folder, baseline_run_id
    )
    wanted = {property_path(p) for p in ctdl_properties}
    if not baseline_stems:
        raise ExtractionMatchError(
            f"no baseline files for {catalog_folder} {baseline_run_id} in "
            f"{baseline_store.describe_location()}"
        )

    record_keys = _record_keys_by_stem(records_store, catalog_folder, run_id)
    skipped = _skipped_stems(records_store, catalog_folder, run_id)

    pages: list[dict] = []
    out_of_scope: list[str] = []
    malformed: list[dict] = []
    for stem, baseline_key in sorted(baseline_stems.items()):
        try:
            payload = baseline_store.get_json(baseline_key)
            entities = baseline_entities(payload)
            entity_ids = baseline_ids(payload)
            if ctdl_class is not None:
                selected = [
                    (fields, entity_id)
                    for fields, entity_id, term in zip(
                        entities,
                        entity_ids,
                        baseline_entity_classes(payload),
                        strict=True,
                    )
                    if term == ctdl_class
                ]
                if not selected:
                    # Other classes do not contribute to this class's
                    # fields, missing pages, or out-of-scope denominator.
                    continue
                entities = [fields for fields, _ in selected]
                entity_ids = [entity_id for _, entity_id in selected]
        except (FileNotFoundError, TypeError, ValueError) as exc:
            malformed.append({"stem": stem, "detail": str(exc)})
            continue
        if wanted:
            entities = [
                [
                    f
                    for f in fields
                    if property_path(f["ctdl_property"]) in wanted
                ]
                for fields in entities
            ]

        keys = record_keys.get(stem)
        if keys:
            status = STATUS_SCORED
            records = [records_store.get_json(key) for key in keys]
        elif stem in skipped:
            status = STATUS_SKIPPED
            records = []
        elif whole_catalog:
            status = STATUS_NOT_EXTRACTED
            records = []
        else:
            out_of_scope.append(stem)
            continue
        pages.append(
            {
                "stem": stem,
                "status": status,
                **match_page(
                    entities,
                    records,
                    mode,
                    entity_ids=entity_ids,
                    catalog_id=catalog_folder,
                ),
            }
        )

    report = summarize(
        mode=mode,
        catalog_folder=catalog_folder,
        run_id=run_id,
        pages=pages,
        out_of_scope=out_of_scope,
        malformed=malformed,
        ctdl_properties=ctdl_properties,
    )
    if ctdl_class is not None:
        report["ctdl_class"] = ctdl_class
    return report


def _baseline_stems(
    baseline_store: object, catalog_folder: str, run_id: str
) -> dict[str, str]:
    """{stem: key} for every <run>/<stem>/<stem>.json in the baseline store."""
    prefix = baseline_run_prefix(catalog_folder, run_id)
    stems: dict[str, str] = {}
    for key in baseline_store.list_keys(prefix):
        parts = key[len(prefix) + 1 :].split("/")
        if len(parts) == 2 and parts[1] == f"{parts[0]}.json":
            stems[parts[0]] = key
    return stems


def _record_keys_by_stem(
    records_store: object, catalog_folder: str, run_id: str
) -> dict[str, list[str]]:
    """Record keys per page, the page's own record first.

    A stem never holds two hyphens in a row, so the text before the first
    "--" is the page the record came from.
    """
    prefix = records_prefix(catalog_folder, run_id)
    by_stem: dict[str, list[str]] = {}
    for key in records_store.list_keys(prefix):
        name = key[len(prefix) + 1 :]
        if "/" in name or not name.endswith(".json"):
            continue
        by_stem.setdefault(name[: -len(".json")].split("--", 1)[0], []).append(
            key
        )
    # "--" sorts before ".", so a plain sort would put the extra-entity
    # records ahead of the page's own. The resource number is compared as
    # a number: as text, --resource-1000 sorts before --resource-101.
    return {
        stem: sorted(keys, key=_page_order) for stem, keys in by_stem.items()
    }


_RESOURCE_NUMBER_RE = re.compile(r"--resource-(\d+)\.json$")


def _page_order(key: str) -> tuple[int, int, str]:
    number = _RESOURCE_NUMBER_RE.search(key)
    return (key.count("--"), int(number.group(1)) if number else 0, key)


def _skipped_stems(
    records_store: object, catalog_folder: str, run_id: str
) -> set[str]:
    try:
        report = records_store.get_json(
            extract_report_key(catalog_folder, run_id)
        )
    except (FileNotFoundError, json.JSONDecodeError):
        return set()
    return {item["stem"] for item in report.get("skipped") or []}
