"""Turn extraction_report/ files into the records scoring reads.

`xtra catalog extract` writes one file per property of one resource,
under extraction_report/<prefix>/<property key>/{resource_id}.json.
Scoring matches a page's baseline entities against the page's records, in
page order. This builds those records in memory, without writing any:

- every property of one resource_id is one record, its `expected` the
  present values by `ctdl_property`;
- a record's page is the stem of its `source_url`, the name the crawl
  saved the page under;
- a page's records are in page order, found again from the element each
  value was read from (the `css=` in its notes) in the saved page.

The result is a read-only store that `match_extraction_run` reads as it
reads records/.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterator, Sequence
from typing import Any

from common.keys import (
    EXTRACTION_REPORT_DIR,
    extract_property_prefix,
    page_html_key,
    page_stem,
    property_extract_report_key,
    record_key,
    records_prefix,
    run_prefix,
)
from implementations.discover_dom import parse

# Where the notes say the value's element is: "... css=<path> reason=...".
_CSS_NOTE = " css="
_REASON_NOTE = " reason="

# extraction_report/ files are read this many at a time, this many in
# parallel. One read at a time spends a round trip on each: 132,000 files
# took 100 minutes on Azure.
READ_BATCH = 500
READ_CONCURRENCY = 16


class ExtractionReportError(Exception):
    """The run has no extraction_report/ files to score."""


class ExtractionRecords:
    """Records built from extraction_report/, read the way records/ is."""

    def __init__(self, records: dict[str, dict[str, Any]], location: str):
        self._records = records
        self._location = location

    def list_keys(self, prefix: str = "") -> list[str]:
        return sorted(key for key in self._records if key.startswith(prefix))

    def get_json(self, key: str) -> dict[str, Any]:
        if key not in self._records:
            raise FileNotFoundError(key)
        return self._records[key]

    def describe_location(self) -> str:
        return self._location


def css_from_notes(notes: str) -> str:
    """The css path in a value's notes, or "" when they hold none."""
    text = f" {notes or ''}"
    start = text.find(_CSS_NOTE)
    if start < 0:
        return ""
    path = text[start + len(_CSS_NOTE) :]
    end = path.find(_REASON_NOTE)
    path = path if end < 0 else path[:end]
    return "" if path == "-" else path.strip()


def extraction_records(
    store: Any,
    catalog_id: str,
    run_id: str,
    ctdl_properties: Sequence[str] = (),
) -> ExtractionRecords:
    """The run's extraction_report/ files as records, for scoring.

    With `ctdl_properties`, only those properties' folders are read: the
    others' values would be set aside unscored anyway.
    """
    root = f"{run_prefix(catalog_id, run_id)}/{EXTRACTION_REPORT_DIR}/"
    folders = [
        extract_property_prefix(catalog_id, run_id, prop)
        for prop in ctdl_properties
    ] or [root]
    # Only <prefix>/<property key>/{resource_id}.json: anything else under
    # extraction_report/ wasn't written by an extractor.
    keys = sorted(
        {
            key
            for folder in folders
            for key in store.list_keys(folder)
            if key.endswith(".json") and key[len(root) :].count("/") == 2
        }
    )
    if not keys:
        wanted = f" of {', '.join(ctdl_properties)}" if ctdl_properties else ""
        raise ExtractionReportError(
            f"no {EXTRACTION_REPORT_DIR}/ files{wanted} for {catalog_id} "
            f"{run_id}. Run xtra catalog extract first."
        )

    resources: dict[str, dict[str, Any]] = {}
    for value in _read_all(store, keys):
        resource_id = value.get("resource_id")
        if not resource_id or not value.get("source_url"):
            continue
        resource = resources.setdefault(
            resource_id,
            {
                "record_id": resource_id,
                "source_url": value["source_url"],
                "expected": {},
                "_css": "",
            },
        )
        if value.get("value") is not None:
            resource["expected"][value["ctdl_property"]] = value["value"]
        resource["_css"] = resource["_css"] or css_from_notes(
            value.get("notes") or ""
        )

    by_stem: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for resource in resources.values():
        by_stem[page_stem(resource["source_url"])].append(resource)

    records: dict[str, dict[str, Any]] = {}
    for stem, on_page in by_stem.items():
        ordered = _in_page_order(store, catalog_id, run_id, stem, on_page)
        for index, resource in enumerate(ordered, start=1):
            record_id = stem if index == 1 else f"{stem}--resource-{index:03d}"
            resource = {k: v for k, v in resource.items() if k != "_css"}
            records[record_key(catalog_id, run_id, record_id)] = resource
    return ExtractionRecords(
        records,
        f"{store.describe_location()} {EXTRACTION_REPORT_DIR}/ as "
        f"{records_prefix(catalog_id, run_id)}/",
    )


def _read_all(store: Any, keys: list[str]) -> Iterator[dict[str, Any]]:
    """Each file's JSON, read in batches the store downloads in parallel."""
    for start in range(0, len(keys), READ_BATCH):
        for content in store.get_many(keys[start : start + READ_BATCH]):
            yield json.loads(content)


def whole_catalog_extracted(store: Any, catalog_id: str, run_id: str) -> bool:
    """True when every property extracted read every page it was given.

    Then a baseline page with no extraction_report/ file is one the
    extractor missed, not one it was never asked for. A report narrowed
    by --only-golden-sample or --limit, or written before it said
    whether it was limited, can't tell the two apart.
    """
    root = f"{run_prefix(catalog_id, run_id)}/{EXTRACTION_REPORT_DIR}/"
    # One file per property folder is enough to know which property it is.
    first_file: dict[str, str] = {}
    for key in store.list_keys(root):
        name = key[len(root) :]
        if key.endswith(".json") and name.count("/") == 2:
            first_file.setdefault(name.rsplit("/", 1)[0], key)
    if not first_file:
        return False
    for key in first_file.values():
        prop = store.get_json(key).get("ctdl_property")
        try:
            report = store.get_json(
                property_extract_report_key(catalog_id, run_id, prop)
            )
        except FileNotFoundError:
            return False
        if report.get("only_golden_sample") or "limit" not in report:
            return False
        if report["limit"] is not None:
            return False
    return True


def _in_page_order(
    store: Any,
    catalog_id: str,
    run_id: str,
    stem: str,
    resources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """The page's resources in the order the page prints them.

    One resource needs no page. Otherwise each is placed by its value's
    element in the saved page; a resource whose element can't be found,
    or a page that isn't saved, goes after the rest, by resource id.
    """
    by_id = sorted(resources, key=lambda r: r["record_id"])
    if len(by_id) < 2:
        return by_id
    try:
        soup = parse(store.get_text(page_html_key(catalog_id, run_id, stem)))
    except FileNotFoundError:
        return by_id
    position = {id(tag): i for i, tag in enumerate(soup.find_all(True))}
    unplaced = len(position)

    def place(resource: dict[str, Any]) -> int:
        css = resource["_css"]
        try:
            tag = soup.select_one(css) if css else None
        except Exception:  # a hand-edited path; soupsieve's own error type
            tag = None
        return position.get(id(tag), unplaced) if tag is not None else unplaced

    return sorted(by_id, key=place)
