"""One transform of one class of an extraction run into a Bulk Upload CSV.

Reads extractions/<extraction run>/<class key>/<property key>/*.json, the
files `xtra catalog extract` writes, joins a resource's files by their name
(the resource id), and hands each resource's values to the class's module
(transform_course for ceterms:Course), which makes its template row.

Writes, under <catalog>/<crawl run>/transformations/<transform run>/:

  <class key>/<class key>.csv        one row a resource, in the template's
                                     columns; rows of one course together,
                                     most complete first
  <class key>/_summary.json          the counts
  _manifest.json                     the extraction run read, and each
                                     course: identifier, resource ids

Every resource is written, whatever it lacks. The CSV has no CTID column.
"""

from __future__ import annotations

import csv
import io
import json
import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from common.clock import run_id_for_path
from common.keys import (
    TRANSFORM_MANIFEST_FILE,
    TRANSFORM_SUMMARY_FILE,
    extraction_class_prefix,
    property_from_key,
    transform_class_prefix,
    transform_csv_name,
    transform_run_prefix,
)
from implementations import transform_course
from implementations.discover import git_commit

logger = logging.getLogger(__name__)

SUMMARY_SCHEMA = "xtra-transform-report-2"
READ_BATCH = 500
READ_CONCURRENCY = 16

# The classes a transform knows, by term.
CLASSES = {transform_course.TERM: transform_course}


class TransformError(Exception):
    """The transform cannot run at all."""


@dataclass
class Course:
    """The rows of one course: one per resource, sharing an External
    Identifier."""

    identifier: str | None
    rows: list[tuple[str, dict[str, Any]]] = field(default_factory=list)


def read_resources(
    source: Any,
    catalog_id: str,
    crawl_run_id: str,
    extraction_run_id: str,
    term: str,
) -> tuple[dict[str, dict[str, dict[str, Any]]], list[dict[str, Any]]]:
    """Every resource of the class: its id, then each property's file by
    property ("ceterms:creditValue.schema:value"). Files that cannot be
    read are reported, not raised."""
    prefix = extraction_class_prefix(
        catalog_id, crawl_run_id, extraction_run_id, term
    )
    keys = [
        key
        for key in source.list_keys(under=prefix)
        if _is_resource_file(key[len(prefix) + 1 :])
    ]
    if not keys:
        raise TransformError(
            f"no {term} files under {prefix}. Check --catalog-id, "
            "--crawl-run-id and --extraction-run-id."
        )
    resources: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    unreadable: list[dict[str, Any]] = []
    for start in range(0, len(keys), READ_BATCH):
        batch = keys[start : start + READ_BATCH]
        for key, body in zip(batch, source.get_found(batch), strict=True):
            folder, name = key[len(prefix) + 1 :].split("/")
            resource_id = name[: -len(".json")]
            try:
                file = json.loads(body) if body is not None else None
            except ValueError as exc:
                unreadable.append({"file": key, "error": str(exc)})
                continue
            if not isinstance(file, dict):
                unreadable.append({"file": key, "error": "not a JSON object"})
                continue
            resources[resource_id][property_from_key(folder)] = file
        logger.info("READ %s of %s files", start + len(batch), len(keys))
    return dict(resources), unreadable


def _is_resource_file(rest: str) -> bool:
    """property folder/resource file, never a folder's _index or _summary."""
    parts = rest.split("/")
    return (
        len(parts) == 2
        and parts[1].endswith(".json")
        and not parts[1].startswith("_")
    )


def group_courses(
    resources: dict[str, dict[str, dict[str, Any]]],
    module: Any,
    options: Any,
) -> list[Course]:
    """Each resource's template row, grouped into courses: by External
    Identifier, else a course of its own. Most complete file first,
    courses in identifier order."""
    courses: dict[tuple[str, str], Course] = {}
    order = sorted(
        resources.items(),
        key=lambda item: (-module.found_count(item[1]), item[0]),
    )
    for resource_id, values in order:
        row = module.to_row(values, options)
        course = courses.setdefault(
            course_key(row, resource_id),
            Course(identifier=row["External Identifier"]),
        )
        course.rows.append((resource_id, row))
    return sorted(
        courses.values(),
        key=lambda c: (
            c.identifier is None,
            c.identifier or "",
            c.rows[0][0],
        ),
    )


def course_key(row: dict[str, Any], resource_id: str) -> tuple[str, str]:
    """What makes rows one course: the External Identifier, else the
    resource itself."""
    if row["External Identifier"]:
        return ("identifier", row["External Identifier"])
    return ("resource", resource_id)


def bulk_upload_csv(courses: list[Course], columns: list[str]) -> str:
    """Every row, course by course, in the template's columns."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for course in courses:
        for _, row in course.rows:
            writer.writerow(["" if row[c] is None else row[c] for c in columns])
    return buffer.getvalue()


def summary(
    courses: list[Course],
    resources: dict[str, dict[str, dict[str, Any]]],
    unreadable: list[dict[str, Any]],
    module: Any,
) -> dict[str, Any]:
    """The counts the report and the command print."""
    extracted: Counter[str] = Counter()
    ignored: set[str] = set()
    for values in resources.values():
        for prop in values:
            if prop not in module.PROPERTIES:
                ignored.add(prop)
            elif module.value_of(values, prop) is not None:
                extracted[prop] += 1
    return {
        "resource_files": len(resources),
        "unreadable_files": unreadable,
        "rows": sum(len(c.rows) for c in courses),
        "courses": len(courses),
        "courses_with_several_rows": sum(1 for c in courses if len(c.rows) > 1),
        "courses_without_identifier": sum(
            1 for c in courses if c.identifier is None
        ),
        "extracted_values_by_property": dict(sorted(extracted.items())),
        "ignored_properties": sorted(ignored),
    }


@dataclass(frozen=True)
class TransformRun:
    catalog_id: str
    crawl_run_id: str
    extraction_run_id: str
    transform_run_id: str
    term: str
    dry_run: bool = False


def run_transform(
    source: Any,
    target: Any,
    run: TransformRun,
    options: Any,
    *,
    version: str = "",
) -> dict[str, Any]:
    """Transform one class of an extraction run and, unless dry_run, write
    the output. Returns the summary."""
    module = CLASSES.get(run.term)
    if module is None:
        raise TransformError(
            f"no transform for {run.term}. Classes: {', '.join(CLASSES)}"
        )
    out_prefix = transform_run_prefix(
        run.catalog_id, run.crawl_run_id, run.transform_run_id
    )
    if not run.dry_run and target.list_keys(under=out_prefix):
        raise TransformError(
            f"transform run {run.transform_run_id} already exists at "
            f"{out_prefix}. Pass another --run-id."
        )
    resources, unreadable = read_resources(
        source,
        run.catalog_id,
        run.crawl_run_id,
        run.extraction_run_id,
        run.term,
    )
    courses = group_courses(resources, module, options)
    report = {
        "schema": SUMMARY_SCHEMA,
        "class": run.term,
        "catalog_folder": run.catalog_id,
        "crawl_run_id": run_id_for_path(run.crawl_run_id),
        "run_id": run_id_for_path(run.transform_run_id),
        "extraction_run_id": run_id_for_path(run.extraction_run_id),
        "transform_run_id": run_id_for_path(run.transform_run_id),
        "dry_run": run.dry_run,
        "options": {
            "owned_by": options.owned_by,
            "offered_by": list(options.offered_by)
            or (["same as owner"] if options.owned_by else []),
        },
        **summary(courses, resources, unreadable, module),
        "git_commit": git_commit(),
        "xtra_version": version,
    }
    if run.dry_run:
        return report
    class_prefix = transform_class_prefix(
        run.catalog_id, run.crawl_run_id, run.transform_run_id, run.term
    )
    target.put_text(
        f"{class_prefix}/{transform_csv_name(run.term)}",
        bulk_upload_csv(courses, list(module.COLUMNS)),
        "text/csv; charset=utf-8",
    )
    target.put_json(f"{class_prefix}/{TRANSFORM_SUMMARY_FILE}", report)
    target.put_json(
        f"{out_prefix}/{TRANSFORM_MANIFEST_FILE}", manifest(courses, run)
    )
    return report


def manifest(courses: list[Course], run: TransformRun) -> dict[str, Any]:
    """The extraction run read, and each course's rows: its identifier and
    the files it was read from."""
    return {
        "class": run.term,
        "catalog_folder": run.catalog_id,
        "crawl_run_id": run_id_for_path(run.crawl_run_id),
        "run_id": run_id_for_path(run.transform_run_id),
        "extraction_run_id": run_id_for_path(run.extraction_run_id),
        "transform_run_id": run_id_for_path(run.transform_run_id),
        "csv": transform_csv_name(run.term),
        "courses": [
            {
                "identifier": c.identifier,
                "resource_ids": [resource_id for resource_id, _ in c.rows],
            }
            for c in courses
        ],
    }
