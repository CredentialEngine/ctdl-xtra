"""Turn extractions/ files into the records scoring reads.

`xtra catalog extract` writes one file per property of one resource,
under extractions/<extraction run id>/<class key>/<property key>/
{resource_id}.json.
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
from collections.abc import Iterator
from typing import Any

from soupsieve import SelectorSyntaxError

from common.clock import is_iso8601_utc
from common.keys import (
    EXTRACTION_SCORING_DIR,
    EXTRACTION_SUMMARY_FILE,
    extraction_run_prefix,
    extractions_root,
    normalize_property_path,
    page_html_key,
    page_stem,
    property_from_key,
    property_key,
    record_key,
    records_prefix,
    split_stage_run_ref,
)
from implementations.discover_dom import parse

# Where the notes say the value's element is: "... css=<path> reason=...".
_CSS_NOTE = " css="
_REASON_NOTE = " reason="

# extractions/ files are read this many at a time, this many in
# parallel. One read at a time spends a round trip on each: 132,000 files
# took 100 minutes on Azure.
READ_BATCH = 500
READ_CONCURRENCY = 16


class ExtractionReportError(Exception):
    """The run has no extractions/ files to score."""


class ExtractionRecords:
    """Records built from extractions/, read the way records/ is."""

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


def latest_extraction_run_id(
    store: Any, catalog_id: str, run_id: str
) -> str | None:
    """The newest extraction run named for when it started.

    The newest is the last to start, whether or not it finished. A run
    given its own name is never the newest. Only folders are listed:
    never the files of every run.
    """
    ref = split_stage_run_ref(run_id)
    if ref and ref[1] == "extract":
        return ref[2]
    runs = [
        name
        for name in store.list_folders(extractions_root(catalog_id, run_id))
        if is_iso8601_utc(name)
    ]
    return max(runs) if runs else None


def _class_folders(
    store: Any, catalog_id: str, run_id: str, extraction_run_id: str
) -> list[str]:
    run = extraction_run_prefix(catalog_id, run_id, extraction_run_id)
    return [
        f"{run}/{name}"
        for name in store.list_folders(run)
        if name not in {EXTRACTION_SCORING_DIR, "openai", "claude"}
    ]


def property_folders(
    store: Any,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str,
    prop: str,
    *,
    ctdl_class: str | None = None,
) -> list[str]:
    """The property's folders, optionally restricted to one class."""
    key = property_key(prop)
    return [
        f"{folder}/{key}"
        for folder in _class_folders(
            store, catalog_id, run_id, extraction_run_id
        )
        if (
            ctdl_class is None
            or folder.rsplit("/", 1)[-1] == property_key(ctdl_class)
        )
        and key in store.list_folders(folder)
    ]


def extracted_class_properties(
    store: Any, catalog_id: str, run_id: str, extraction_run_id: str
) -> list[tuple[str, str]]:
    """The class/property pairs actually extracted, not a cross product."""
    return sorted(
        (
            property_from_key(folder.rsplit("/", 1)[-1]),
            property_from_key(key),
        )
        for folder in _class_folders(
            store, catalog_id, run_id, extraction_run_id
        )
        for key in store.list_folders(folder)
    )


def extracted_properties(
    store: Any, catalog_id: str, run_id: str, extraction_run_id: str
) -> list[str]:
    """Every property in the extraction run, as a CTDL term."""
    return sorted(
        {
            property_from_key(key)
            for folder in _class_folders(
                store, catalog_id, run_id, extraction_run_id
            )
            for key in store.list_folders(folder)
        }
    )


def extraction_records(
    store: Any,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str,
    prop: str,
    *,
    ctdl_class: str | None = None,
) -> ExtractionRecords:
    """One property's resource files in one extraction run, as records.

    Only the property's own <resource_id>.json files are read, restricted
    to the selected class when provided: not its index or summary, and
    nothing of another property.
    """
    folders = property_folders(
        store,
        catalog_id,
        run_id,
        extraction_run_id,
        prop,
        ctdl_class=ctdl_class,
    )
    keys = sorted(
        key
        for folder in folders
        for key in store.list_keys(folder)
        if _is_resource_file(key[len(folder) + 1 :])
    )
    run = extraction_run_prefix(catalog_id, run_id, extraction_run_id)
    # A completed class/property extraction can legitimately have zero
    # resources. Its summary distinguishes that from an unexecuted property.
    if not keys and not (
        ctdl_class is not None
        and folders
        and all(
            store.exists(f"{folder}/{EXTRACTION_SUMMARY_FILE}")
            for folder in folders
        )
    ):
        raise ExtractionReportError(
            f"no {prop} resource files in {run}. "
            "Run xtra catalog extract first."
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
                "_stem": _source_stem(value),
            },
        )
        if value.get("value") is not None:
            resource["expected"][
                normalize_property_path(value["ctdl_property"])
            ] = value["value"]
        resource["_css"] = resource["_css"] or css_from_notes(
            value.get("notes") or ""
        )

    by_stem: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for resource in resources.values():
        by_stem[resource["_stem"]].append(resource)

    records: dict[str, dict[str, Any]] = {}
    for stem, on_page in by_stem.items():
        ordered = _in_page_order(store, catalog_id, run_id, stem, on_page)
        for index, resource in enumerate(ordered, start=1):
            record_id = stem if index == 1 else f"{stem}--resource-{index:03d}"
            resource = {
                k: v for k, v in resource.items() if k not in ("_css", "_stem")
            }
            records[record_key(catalog_id, run_id, record_id)] = resource
    return ExtractionRecords(
        records,
        f"{store.describe_location()} {prop} in {run}/ as "
        f"{records_prefix(catalog_id, run_id)}/",
    )


def _source_stem(value: dict[str, Any]) -> str:
    """The saved page the resource was read from. Two pages a crawl saved
    under different stems can end on the same address, so the stem comes
    from `source_html` when the file names it, else from the address."""
    source_html = str(value.get("source_html") or "")
    # Saved paths may come from Windows even when scoring on another OS.
    name = source_html.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    if name.endswith(".html"):
        return name[: -len(".html")]
    return page_stem(value["source_url"])


def _is_resource_file(name: str) -> bool:
    """A resource file: <resource_id>.json directly in the folder."""
    return (
        name.endswith(".json") and "/" not in name and not name.startswith("_")
    )


def _read_all(store: Any, keys: list[str]) -> Iterator[dict[str, Any]]:
    """Each file's JSON, read in batches the store downloads in parallel."""
    for start in range(0, len(keys), READ_BATCH):
        for content in store.get_many(keys[start : start + READ_BATCH]):
            yield json.loads(content)


def run_is_whole(
    store: Any,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str,
    prop: str,
    *,
    ctdl_class: str | None = None,
) -> bool:
    """True when the property was read from every page it was given.

    Then a baseline page with no resource file is one the extractor missed,
    not one it was never asked for. An extraction narrowed by
    --only-golden-sample or --limit can't tell the two apart, nor can one
    with no summary: one that failed, or is still writing.
    """
    folders = property_folders(
        store,
        catalog_id,
        run_id,
        extraction_run_id,
        prop,
        ctdl_class=ctdl_class,
    )
    if not folders:
        return False
    for folder in folders:
        try:
            summary = store.get_json(f"{folder}/{EXTRACTION_SUMMARY_FILE}")
        except FileNotFoundError:
            return False
        if (
            summary.get("only_golden_sample")
            or "limit" not in summary
            or summary["limit"] is not None
        ):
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
        except SelectorSyntaxError:  # a hand-edited path
            tag = None
        return position.get(id(tag), unplaced) if tag is not None else unplaced

    return sorted(by_id, key=place)
