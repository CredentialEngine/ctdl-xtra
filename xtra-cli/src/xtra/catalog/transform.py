"""xtra catalog transform

  xtra catalog transform ceterms:Course --catalog-id ID --crawl-run-id TS \
    [--owned-by CTID]

Turns one class of an extraction run into the Publisher's Bulk Upload CSV.
"""

from __future__ import annotations

import json
import re

import click

from common.keys import run_prefix
from common.object_store import open_store
from implementations.score_extraction_transform import latest_extraction_run_id
from implementations.transform_course import Options
from implementations.transform_run import (
    CLASSES,
    READ_CONCURRENCY,
    TransformError,
    TransformRun,
    run_transform,
)
from xtra.click import (
    env_option,
    new_run_folder_name,
    non_empty_string,
    resolve_connection,
    resolve_uri,
    run_folder_name,
    source_uri_option,
    storage_connection_options,
    target_uri_option,
)
from xtra.version import get_version

SUMMARY_KEYS = (
    "class",
    "catalog_folder",
    "crawl_run_id",
    "run_id",
    "extraction_run_id",
    "transform_run_id",
    "dry_run",
    "resource_files",
    "rows",
    "courses",
    "courses_with_several_rows",
    "courses_without_identifier",
)


# The organization options take a CTID: "ce-" and a GUID. xtra makes none.
CTID_RE = re.compile(
    r"ce-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)


def ctid_option(ctx, param, value):
    if value is None:
        return value
    value = value.strip()
    if not CTID_RE.fullmatch(value):
        raise click.BadParameter(f"{value!r} is not a CTID, ce-<GUID>")
    return value.lower()


def ctids_option(ctx, param, value):
    return tuple(ctid_option(ctx, param, item) for item in value or ())


@click.command(name="transform")
@click.argument("term", metavar="CLASS", default="ceterms:Course")
@env_option()
@source_uri_option()
@target_uri_option()
@click.option("--catalog-id", required=True, callback=non_empty_string)
@click.option(
    "--crawl-run-id",
    required=True,
    callback=run_folder_name,
    help="Original crawl run ID whose extractions are read.",
)
@click.option(
    "--extraction-run-id",
    callback=run_folder_name,
    help="The extraction run to read. Default: the newest one.",
)
@click.option(
    "--run-id",
    "transform_run_id",
    callback=new_run_folder_name,
    help="ID of this transformation run. Default: a new UTC run ID.",
)
@click.option(
    "--owned-by",
    default=None,
    callback=ctid_option,
    help=(
        "CTID of the organization that owns the resources. Default: none "
        "(Owned By left blank)."
    ),
)
@click.option(
    "--offered-by",
    multiple=True,
    callback=ctids_option,
    help="CTID of an organization that offers them. Default: the owner.",
)
@click.option("--dry-run", is_flag=True, help="Read and map; write nothing.")
@storage_connection_options()
def main(
    term: str,
    env_name: str | None,
    source_uri: str | None,
    target_uri: str | None,
    catalog_id: str,
    crawl_run_id: str,
    extraction_run_id: str | None,
    transform_run_id: str,
    owned_by: str | None,
    offered_by: tuple[str, ...],
    dry_run: bool,
    azure_storage_connection_string: str | None,
) -> None:
    """Map one CLASS of an extraction run to the Publisher's Bulk Upload
    CSV.

    CLASS is a CTDL class: ceterms:Course, written in the Learning
    Opportunity template's columns with Learning Type Course. Each value
    goes in its column as extracted. The CSV has no CTID column: xtra
    makes no CTIDs. Files of one course are rows with one External
    Identifier. The output goes beside the crawl run's extractions, in
    transformations/<transform run id>/: the CSV, a summary and a manifest
    naming the extraction run read. Every resource is written, whatever it
    lacks or holds.
    """
    if term not in CLASSES:
        raise click.UsageError(
            f"no transform for {term}. Classes: {', '.join(CLASSES)}"
        )
    try:
        original = run_prefix(catalog_id, crawl_run_id) == (
            f"{catalog_id.strip('/')}/{crawl_run_id}"
        )
    except ValueError:
        original = False
    if not original:
        raise click.BadParameter(
            "Specify the original crawl run ID, not a derived run.",
            param_hint="--crawl-run-id",
        )
    source_uri = resolve_uri(source_uri, env_name=env_name, flag="--source-uri")
    target_uri = resolve_uri(target_uri, env_name=env_name, flag="--target-uri")
    azure_storage_connection_string = resolve_connection(
        azure_storage_connection_string, source_uri, target_uri
    )
    source = open_store(
        source_uri,
        azure_storage_connection_string=azure_storage_connection_string,
        concurrency=READ_CONCURRENCY,
    )
    target = open_store(
        target_uri,
        azure_storage_connection_string=azure_storage_connection_string,
    )
    extraction_run_id = extraction_run_id or latest_extraction_run_id(
        source, catalog_id, crawl_run_id
    )
    if not extraction_run_id:
        raise click.ClickException(
            f"no extraction run for {catalog_id} {crawl_run_id}. "
            "Run xtra catalog extract first."
        )
    options = Options(owned_by=owned_by, offered_by=offered_by)
    try:
        report = run_transform(
            source,
            target,
            TransformRun(
                catalog_id=catalog_id,
                crawl_run_id=crawl_run_id,
                extraction_run_id=extraction_run_id,
                transform_run_id=transform_run_id,
                term=term,
                dry_run=dry_run,
            ),
            options,
            version=get_version(),
        )
    except TransformError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(json.dumps({k: report[k] for k in SUMMARY_KEYS}, indent=2))


if __name__ == "__main__":
    main()
