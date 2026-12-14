"""What every one-property extraction shares.

An extractor reads one CTDL property from one occurrence of a class on a
page: `ceterms:name` from one course block. A property declares the classes
it is read from, and each class says how one of its resources is
identified. Everything around that is here and written once: which pages
each class is read from, which resource each occurrence is, the file each
value is written to, and the run report. Nothing here knows which property
it is extracting.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

from common.clock import run_id_for_json
from common.keys import (
    discovery_key,
    extract_resource_key,
    extraction_index_key,
    extraction_summary_key,
    page_html_key,
    page_meta_key,
)
from common.storage_uri import object_uri
from implementations.discover import (
    PAGES_FILE,
    SUMMARY_FILE,
    git_commit,
    sample_file_name,
)
from implementations.discover_dom import is_chrome, parse
from implementations.discover_rules import collapse

logger = logging.getLogger(__name__)

REPORT_SCHEMA = "xtra-extraction-report-1"
REASON_PAGE_MISSING = "page_missing"
REASON_NO_RESOURCE_ID = "no_resource_id"
# An extractor found nothing to read its value from.
REASON_NO_CANDIDATE = "no_candidate"

# How many misses the report quotes. The counts cover the rest.
NOT_FOUND_EXAMPLES = 50
# Resource files that are written in one batch, to avoid too many small uploads.
WRITE_BATCH = 500
WRITE_CONCURRENCY = 16
# Pages read in one batch, which Azure downloads in parallel.
READ_BATCH = 100
READ_CONCURRENCY = 16

# Text a browser never shows, so a value never comes from it.
UNPRINTED = frozenset({"script", "style", "template", "noscript"})

HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")

# Text only a screen reader gets: some catalogs print their year as an h1
# no one sees, above the course's real title.
HIDDEN_CLASS_RE = re.compile(
    r"sr-only|visually-?hidden|screen-?reader", re.IGNORECASE
)
# Text no one sees at all: Acalog writes
# <span style="display: none !important"> </span> after a course link.
DISPLAY_NONE_RE = re.compile(r"display\s*:\s*none", re.IGNORECASE)


class ExtractionError(Exception):
    """The extraction cannot run at all, as opposed to a page reading badly."""


@dataclass(frozen=True)
class Page:
    """One saved page, with what discovery said about it."""

    stem: str
    url: str
    soup: BeautifulSoup
    platform: str
    profile: dict[str, Any]
    retrieved_at: str | None = None

    @property
    def site_name(self) -> str:
        meta = self.soup.find("meta", attrs={"property": "og:site_name"})
        content = meta.get("content") if isinstance(meta, Tag) else ""
        return collapse(content or "")


@dataclass(frozen=True)
class Occurrence:
    """One thing of the class the page prints: one course, one block.

    `term` is the CTDL class the occurrence is of, so a property read from
    more than one class can tell them apart.
    """

    element: Tag
    css_path: str
    is_whole_page: bool
    term: str = ""


@dataclass(frozen=True)
class Reading:
    """What an extractor read from one occurrence, and how.

    `value` is None when nothing was found, and `reason` then says why.
    """

    value: Any
    raw_text: str | None
    strategy: str
    css_path: str
    reason: str = ""


@dataclass(frozen=True)
class CtdlClass:
    """A class a property can be read from: which pages hold it, where
    each one is on a page, and how one is identified.

    `page_label` is the discovery label of the class's pages. None means
    every page discovery profiled, and `occurrences` then decides which
    of them hold the class.

    `resource_id` is None when the occurrence can't be identified; the
    value is then not written, only counted.
    """

    term: str
    page_label: str | None
    occurrences: Callable[[Page], list[Occurrence]]
    resource_id: Callable[[Occurrence, Page, str], str | None]


@dataclass(frozen=True)
class Extractor:
    """One property, read from every class it declares."""

    prop: str
    classes: tuple[CtdlClass, ...]
    read: Callable[[Occurrence, Page], Reading]


@dataclass
class _Tally:
    """The run report's counts, gathered as the pages are read."""

    pages_considered: int = 0
    pages_read: int = 0
    occurrences: int = 0
    found: int = 0
    not_found: int = 0
    resources_written: int = 0
    no_resource_id: int = 0
    repeated_resource_ids: int = 0
    by_strategy: dict[str, int] = field(default_factory=dict)
    by_class: dict[str, dict[str, int]] = field(default_factory=dict)
    by_platform: dict[str, dict[str, int]] = field(default_factory=dict)
    not_found_by_reason: dict[str, int] = field(default_factory=dict)
    not_found_examples: list[dict[str, Any]] = field(default_factory=list)
    no_resource_id_examples: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    # How many times each resource id has been written in this run, so a
    # repeat gets "-2", "-3" in the order the pages are read.
    seen_ids: dict[str, int] = field(default_factory=dict)
    # One row per resource file uploaded, in upload order, for the index,
    # by class.
    index_rows: dict[str, list[dict[str, str]]] = field(default_factory=dict)


def page_platform(own: str, site: str) -> str:
    """The page's own fingerprint, else the site's, else none."""
    return own or site or ""


def printed_text(tag: Tag) -> str:
    """The text a reader sees in this element, whitespace collapsed.

    Scripts and styles are left out. A <br> is a space, so a title
    broken over two lines doesn't run its words together.
    """
    parts: list[str] = []
    for node in tag.descendants:
        if isinstance(node, Tag):
            if node.name == "br":
                parts.append(" ")
            continue
        if not isinstance(node, NavigableString) or isinstance(node, Comment):
            continue
        if any(parent.name in UNPRINTED for parent in node.parents):
            continue
        parts.append(str(node))
    return collapse("".join(parts))


def inside_chrome(tag: Tag) -> bool:
    """True when the element, or anything around it, is site furniture."""
    return is_chrome(tag) or any(
        is_chrome(parent) for parent in tag.parents if isinstance(parent, Tag)
    )


def class_text(tag: Tag) -> str:
    """The element's class words, as one string to search."""
    return " ".join(tag.get("class") or [])


def shown(tag: Tag) -> bool:
    """Not site furniture, not text only a screen reader gets, and not
    inside anything styled `display: none`."""
    if inside_chrome(tag):
        return False
    return not any(
        HIDDEN_CLASS_RE.search(class_text(node))
        or DISPLAY_NONE_RE.search(node.get("style") or "")
        for node in (tag, *tag.parents)
        if isinstance(node, Tag)
    )


def css_path(tag: Tag) -> str:
    """A selector that finds this one element again in the saved page."""
    steps: list[str] = []
    node: Tag | None = tag
    while isinstance(node, Tag) and node.name not in ("[document]", "html"):
        parent = node.parent
        siblings = (
            [s for s in parent.find_all(node.name, recursive=False)]
            if isinstance(parent, Tag)
            else [node]
        )
        position = next(
            (i for i, s in enumerate(siblings, start=1) if s is node), 1
        )
        steps.append(f"{node.name}:nth-of-type({position})")
        node = parent
    return " > ".join(reversed(steps))


def unique_resource_id(resource_id: str, seen: dict[str, int]) -> str:
    """The id, or the id with "-2", "-3" for its second and later use."""
    count = seen.get(resource_id, 0) + 1
    seen[resource_id] = count
    return resource_id if count == 1 else f"{resource_id}-{count}"


def resource_value(
    *,
    term: str,
    resource_id: str,
    prop: str,
    reading: Reading,
    catalog_id: str,
    source_url: str,
    source_html: str,
    retrieved_at: str | None,
    notes: str,
) -> dict[str, Any]:
    """The file one property of one resource is written as.

    A value not found is still written, as null, so the file says the
    property was looked for on that resource; its notes say why.
    `raw_text` is the text the value was read from, as printed.
    """
    return {
        "type": term,
        "resource_id": resource_id,
        "ctdl_property": prop,
        "value": reading.value,
        "raw_text": reading.raw_text,
        "catalog_id": catalog_id,
        "source_url": source_url,
        "source_html": source_html,
        "retrieved_at": retrieved_at,
        "notes": notes,
    }


def reading_notes(reading: Reading, platform: str) -> str:
    """How the value was read, for a reviewer looking at the file."""
    notes = (
        f"strategy={reading.strategy or '-'} platform={platform or '-'} "
        f"css={reading.css_path or '-'}"
    )
    return f"{notes} reason={reading.reason}" if reading.reason else notes


def read_profiles(
    source: Any, catalog_id: str, run_id: str, discovery_run_id: str
) -> list[dict[str, Any]]:
    """Discovery's pages.jsonl, one profile per saved page."""
    key = discovery_key(catalog_id, run_id, discovery_run_id, PAGES_FILE)
    try:
        text = source.get_text(key)
    except FileNotFoundError as exc:
        raise ExtractionError(
            f"discovery run {discovery_run_id} has no {PAGES_FILE}. "
            "Run xtra catalog discover again."
        ) from exc
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def site_platform(
    source: Any, catalog_id: str, run_id: str, discovery_run_id: str
) -> str:
    """The platform most of the site's pages fingerprint as, or ""."""
    key = discovery_key(catalog_id, run_id, discovery_run_id, SUMMARY_FILE)
    try:
        summary = source.get_json(key)
    except (FileNotFoundError, ValueError):
        return ""
    platform = summary.get("platform") if isinstance(summary, dict) else None
    return (platform or {}).get("name") or ""


def _golden_stems(
    source: Any,
    catalog_id: str,
    run_id: str,
    discovery_run_id: str,
    label: str,
) -> set[str]:
    sample = source.get_json(
        discovery_key(
            catalog_id, run_id, discovery_run_id, sample_file_name(label)
        )
    )
    return {page["stem"] for page in sample.get("pages") or []}


def _pages(
    source: Any, catalog_id: str, run_id: str, profiles: list[dict[str, Any]]
) -> Iterator[tuple[dict[str, Any], str | None, dict[str, Any]]]:
    """Each profile with its page's HTML and its meta file.

    Pages are read READ_BATCH at a time, and the next batch downloads while
    this one is extracted, so reading and parsing overlap.
    """
    batches = [
        profiles[start : start + READ_BATCH]
        for start in range(0, len(profiles), READ_BATCH)
    ]
    if not batches:
        return
    with ThreadPoolExecutor(max_workers=1) as reader:
        upcoming = reader.submit(
            _read_pages, source, catalog_id, run_id, batches[0]
        )
        for number, batch in enumerate(batches):
            pages = upcoming.result()
            if number + 1 < len(batches):
                upcoming = reader.submit(
                    _read_pages, source, catalog_id, run_id, batches[number + 1]
                )
            for profile, (html, meta) in zip(batch, pages, strict=True):
                yield profile, html, meta


def _read_pages(
    source: Any, catalog_id: str, run_id: str, profiles: list[dict[str, Any]]
) -> list[tuple[str | None, dict[str, Any]]]:
    """Each page's saved HTML and its meta file, read in one batch.

    The HTML is None for a page that was not saved, and the meta file empty
    when it is missing or unreadable.
    """
    stems = [profile["stem"] for profile in profiles]
    contents = source.get_found(
        [page_html_key(catalog_id, run_id, stem) for stem in stems]
        + [page_meta_key(catalog_id, run_id, stem) for stem in stems]
    )
    htmls, metas = contents[: len(stems)], contents[len(stems) :]
    return [
        (None if html is None else html.decode("utf-8"), _meta(meta))
        for html, meta in zip(htmls, metas, strict=True)
    ]


def _meta(body: bytes | None) -> dict[str, Any]:
    if body is None:
        return {}
    try:
        meta = json.loads(body)
    except ValueError:
        return {}
    return meta if isinstance(meta, dict) else {}


def run_extraction(
    source: Any,
    target: Any,
    extractor: Extractor,
    *,
    catalog_id: str,
    run_id: str,
    discovery_run_id: str,
    extraction_run_id: str,
    source_uri: str,
    target_uri: str,
    only_golden_sample: bool = False,
    limit: int | None = None,
    version: str = "",
) -> dict[str, Any]:
    """Read one property from every page discovery gave one of its classes
    to.

    Discovery and pages are read from `source`. The values are written to
    `target`, one file per resource, under the extraction run's id:
    extractions/<extraction run id>/<class key>/<property key>/. Other
    properties of the run are left as they are; a file of this property
    is overwritten. Once every file is uploaded, each class folder gets its
    _index.jsonl and then _summary.json, so a run that fails has neither. `source_uri` and
    `target_uri` are the URIs the stores were opened from, for the
    locations written into the files. Returns the summary.
    """
    all_profiles = read_profiles(source, catalog_id, run_id, discovery_run_id)
    site = site_platform(source, catalog_id, run_id, discovery_run_id)
    tally = _Tally()
    pending: dict[str, object] = {}
    for ctdl_class in extractor.classes:
        if ctdl_class.page_label is None:
            profiles = list(all_profiles)
        else:
            profiles = [
                profile
                for profile in all_profiles
                if ctdl_class.page_label in (profile.get("labels") or [])
            ]
        if only_golden_sample and ctdl_class.page_label is None:
            logger.warning(
                "%s has no discovery label, so no golden sample: reading every page",
                ctdl_class.term,
            )
        elif only_golden_sample:
            wanted = _golden_stems(
                source,
                catalog_id,
                run_id,
                discovery_run_id,
                ctdl_class.page_label,
            )
            profiles = [p for p in profiles if p["stem"] in wanted]
        if limit is not None:
            profiles = profiles[:limit]
        logger.info(
            "READ %s pages %s in discovery %s",
            len(profiles),
            f"labelled {ctdl_class.page_label}"
            if ctdl_class.page_label
            else f"for {ctdl_class.term}",
            discovery_run_id,
        )
        tally.pages_considered += len(profiles)
        for profile, html, meta in _pages(source, catalog_id, run_id, profiles):
            _extract_page(
                target,
                extractor,
                ctdl_class,
                profile,
                html,
                meta,
                site=site,
                catalog_id=catalog_id,
                run_id=run_id,
                extraction_run_id=extraction_run_id,
                source_uri=source_uri,
                tally=tally,
                pending=pending,
            )
            if len(pending) >= WRITE_BATCH:
                _write(target, pending, tally, target_uri)
    _write(target, pending, tally, target_uri)

    index_keys: list[str] = []
    summary_keys: list[str] = []
    for ctdl_class in extractor.classes:
        keys = (catalog_id, run_id, extraction_run_id, ctdl_class.term)
        index_key = extraction_index_key(*keys, extractor.prop)
        _put_index(target, index_key, tally.index_rows.get(ctdl_class.term, []))
        report = _report(
            tally,
            extractor,
            catalog_id=catalog_id,
            run_id=run_id,
            discovery_run_id=discovery_run_id,
            extraction_run_id=extraction_run_id,
            index_uri=object_uri(target_uri, index_key),
            only_golden_sample=only_golden_sample,
            limit=limit,
            version=version,
        )
        key = extraction_summary_key(*keys, extractor.prop)
        target.put_json(key, report)
        index_keys.append(index_key)
        summary_keys.append(key)
    logger.info(
        "DONE %s found, %s not found, in %s occurrences on %s pages",
        tally.found,
        tally.not_found,
        tally.occurrences,
        tally.pages_read,
    )
    return {
        **report,
        "summary_keys": summary_keys,
        "index_keys": index_keys,
    }


def _put_index(target: Any, key: str, rows: list[dict[str, str]]) -> None:
    target.put_text(
        key,
        "".join(json.dumps(row) + "\n" for row in rows),
        "application/x-ndjson",
    )


def _write(
    target: Any, pending: dict[str, Any], tally: _Tally, target_uri: str
) -> None:
    """Upload the resource files read so far, in one batch, and empty it.

    Each file uploaded gets its row in its class's index.
    """
    target.put_many_json(pending)
    for key, value in pending.items():
        tally.index_rows.setdefault(value["type"], []).append(
            {
                "resource": object_uri(target_uri, key),
                "source_html": value["source_html"],
            }
        )
    pending.clear()


def _extract_page(
    target: Any,
    extractor: Extractor,
    ctdl_class: CtdlClass,
    profile: dict[str, Any],
    html: str | None,
    meta: dict[str, Any],
    *,
    site: str,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str,
    source_uri: str,
    tally: _Tally,
    pending: dict[str, Any],
) -> None:
    """Read the page's resources into `pending`, for _write to upload.

    The page's address is the one the crawl ended on after redirects, so a
    page asked for over http and served over https is written as https.
    Without a meta file it is the address discovery asked for.
    """
    stem = profile["stem"]
    url = meta.get("final_url") or profile.get("url") or ""
    if html is None:
        tally.skipped.append(
            {"stem": stem, "url": url, "reason": REASON_PAGE_MISSING}
        )
        return
    tally.pages_read += 1
    source_html = object_uri(
        source_uri, page_html_key(catalog_id, run_id, stem)
    )
    page = Page(
        stem=stem,
        url=url,
        soup=parse(html),
        platform=page_platform(profile.get("platform") or "", site),
        profile=profile,
        retrieved_at=meta.get("retrieved_at"),
    )
    platform_counts = tally.by_platform.setdefault(
        page.platform or "-", {"occurrences": 0, "found": 0}
    )
    class_counts = tally.by_class.setdefault(
        ctdl_class.term, {"occurrences": 0, "found": 0}
    )
    for occurrence in ctdl_class.occurrences(page):
        tally.occurrences += 1
        platform_counts["occurrences"] += 1
        class_counts["occurrences"] += 1
        resource_id = ctdl_class.resource_id(occurrence, page, catalog_id)
        if resource_id is None:
            tally.no_resource_id += 1
            if len(tally.no_resource_id_examples) < NOT_FOUND_EXAMPLES:
                tally.no_resource_id_examples.append(
                    {
                        "class": ctdl_class.term,
                        "url": url,
                        "css": occurrence.css_path,
                        "reason": REASON_NO_RESOURCE_ID,
                    }
                )
            continue
        unique_id = unique_resource_id(resource_id, tally.seen_ids)
        if unique_id != resource_id:
            tally.repeated_resource_ids += 1

        reading = extractor.read(occurrence, page)
        pending[
            extract_resource_key(
                catalog_id,
                run_id,
                extraction_run_id,
                ctdl_class.term,
                extractor.prop,
                unique_id,
            )
        ] = resource_value(
            term=ctdl_class.term,
            resource_id=unique_id,
            prop=extractor.prop,
            reading=reading,
            catalog_id=catalog_id,
            source_url=url,
            source_html=source_html,
            retrieved_at=page.retrieved_at,
            notes=reading_notes(reading, page.platform),
        )
        tally.resources_written += 1
        if reading.value is not None:
            tally.found += 1
            platform_counts["found"] += 1
            class_counts["found"] += 1
            tally.by_strategy[reading.strategy] = (
                tally.by_strategy.get(reading.strategy, 0) + 1
            )
        else:
            tally.not_found += 1
            tally.not_found_by_reason[reading.reason] = (
                tally.not_found_by_reason.get(reading.reason, 0) + 1
            )
            if len(tally.not_found_examples) < NOT_FOUND_EXAMPLES:
                tally.not_found_examples.append(
                    {
                        "resource_id": unique_id,
                        "class": ctdl_class.term,
                        "url": url,
                        "reason": reading.reason,
                        "raw_text": reading.raw_text,
                    }
                )
        logger.debug(
            "EXTRACT %s %s %r", unique_id, reading.strategy, reading.value
        )


def _report(
    tally: _Tally,
    extractor: Extractor,
    *,
    catalog_id: str,
    run_id: str,
    discovery_run_id: str,
    extraction_run_id: str,
    index_uri: str,
    only_golden_sample: bool,
    limit: int | None,
    version: str,
) -> dict[str, Any]:
    return {
        "schema": REPORT_SCHEMA,
        "property": extractor.prop,
        "class": [c.term for c in extractor.classes],
        "catalog_folder": catalog_id,
        "run_id": run_id,
        "discovery_run_id": discovery_run_id,
        "extraction_run_id": run_id_for_json(extraction_run_id),
        "index": index_uri,
        "only_golden_sample": only_golden_sample,
        "limit": limit,
        "pages_considered": tally.pages_considered,
        "pages_read": tally.pages_read,
        "occurrences": tally.occurrences,
        "found": tally.found,
        "not_found": tally.not_found,
        "resources_written": tally.resources_written,
        "no_resource_id": tally.no_resource_id,
        "repeated_resource_ids": tally.repeated_resource_ids,
        "by_strategy": dict(sorted(tally.by_strategy.items())),
        "by_class": dict(sorted(tally.by_class.items())),
        "by_platform": dict(sorted(tally.by_platform.items())),
        "not_found_by_reason": dict(sorted(tally.not_found_by_reason.items())),
        "not_found_examples": tally.not_found_examples,
        "no_resource_id_examples": tally.no_resource_id_examples,
        "skipped": tally.skipped,
        "git_commit": git_commit(),
        "xtra_version": version,
    }
