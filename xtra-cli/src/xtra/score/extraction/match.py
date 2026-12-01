"""xtra score extraction match

  xtra score extraction match --exactly --source-uri URI --baseline-uri URI \
    --source-azure-storage-connection-string CS \
    --baseline-azure-storage-connection-string CS \
    --catalog-id ID --run-id TS

  xtra score extraction match --partially --source-uri URI --baseline-uri URI \
    --source-azure-storage-connection-string CS \
    --baseline-azure-storage-connection-string CS \
    --catalog-id ID --run-id TS [--property ceterms:description ...]

Matches the extraction_report/ files of one extraction run, the ones
`xtra catalog extract` writes, against a baseline, without extracting
again. --exactly counts the values identical to the baseline.
--partially sets those aside and measures how close the rest come. Both
report found (recall: match / baseline units) and right (precision: match /
extracted units), per property and overall, summed over every entity, and
list the extras (extracted units with no baseline partner) and the unsure
ones (the baseline says "not on the page", the record says nothing). The
table on stderr prints found and right per property.
--property, repeatable, scores only those properties of the baseline.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence

import click

from common.keys import extraction_match_report_key
from common.object_store import ObjectStore, open_store
from implementations.score_extraction_match import (
    MODE_EXACT,
    MODE_PARTIAL,
    ExtractionMatchError,
    format_table,
    match_extraction_run,
)
from implementations.score_extraction_transform import (
    READ_CONCURRENCY,
    ExtractionReportError,
    extraction_records,
    whole_catalog_extracted,
)
from xtra.click import (
    baseline_uri_option,
    env_option,
    resolve_baseline,
    resolve_connection,
    resolve_uri,
    source_uri_option,
)

logger = logging.getLogger(__name__)


def match_and_report(
    store: ObjectStore,
    baseline: ObjectStore,
    *,
    catalog_id: str,
    run_id: str,
    mode: str,
    ctdl_properties: Sequence[str] = (),
) -> dict:
    """Match the run's records, write the report beside them, show the table.

    The table goes to stderr so stdout stays one JSON document. Raises
    ClickException when nothing could be matched.
    """
    try:
        records = extraction_records(store, catalog_id, run_id, ctdl_properties)
        report = match_extraction_run(
            records,
            baseline,
            catalog_id,
            run_id,
            mode,
            whole_catalog=whole_catalog_extracted(store, catalog_id, run_id),
            ctdl_properties=ctdl_properties,
        )
    except (ExtractionReportError, ExtractionMatchError) as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - storage SDKs raise their own types
        raise click.ClickException(f"matching failed: {exc}") from exc

    store.put_json(
        extraction_match_report_key(catalog_id, run_id, mode, ctdl_properties),
        report,
    )
    click.echo(format_table(report), err=True)
    return report


def match_summary(report: dict) -> dict:
    """The few numbers worth printing: counts, found and right, and the
    exact rate if any."""
    summary = {
        "mode": report["mode"],
        "ctdl_properties": report["ctdl_properties"],
        "fields_total": report["fields_total"],
        "outcomes": report["outcomes"],
        "found": report["found"],
        "right": report["right"],
        "extras": report["extras"]["count"],
        "unsure": report["unsure"],
        "entities_exact": report["entities_exact"],
        "pages_scored": report["pages_scored"],
        "pages_skipped": report["pages_skipped"],
        "pages_not_extracted": report["pages_not_extracted"],
        "pages_out_of_scope": report["pages_out_of_scope"],
        "outliers": len(report["outliers"]),
    }
    if "exact_match_rate" in report:
        summary["exact_match_rate"] = report["exact_match_rate"]
    if "excluded_exact" in report:
        summary["excluded_exact"] = report["excluded_exact"]
    return summary


@click.command(name="match")
@click.option(
    "--exactly",
    is_flag=True,
    help="Count the extracted values identical to the baseline.",
)
@click.option(
    "--partially",
    is_flag=True,
    help=(
        "Set the exact matches aside and measure how close the other "
        "values come to the baseline."
    ),
)
@env_option()
@source_uri_option()
@baseline_uri_option()
@click.option("--catalog-id", required=True)
@click.option(
    "--run-id",
    required=True,
    help="Extraction run id, the one the baseline files are filed under.",
)
@click.option(
    "--property",
    "ctdl_properties",
    multiple=True,
    help=(
        "Score only this property, e.g. ceterms:description. Repeat it to "
        "score several. The report gets its own file, named for them."
    ),
)
@click.option(
    "--source-azure-storage-connection-string",
    required=False,
    help=(
        "Azure Blob Storage connection string for --source-uri. "
        "UseDevelopmentStorage=true for the Azurite emulator."
    ),
)
@click.option(
    "--baseline-azure-storage-connection-string",
    required=False,
    help=(
        "Azure Blob Storage connection string for --baseline-uri. The "
        "baseline may live in a different storage account than the source."
    ),
)
def main(
    exactly: bool,
    partially: bool,
    env_name: str | None,
    source_uri: str | None,
    baseline_uri: str | None,
    catalog_id: str,
    run_id: str,
    ctdl_properties: tuple[str, ...],
    source_azure_storage_connection_string: str | None,
    baseline_azure_storage_connection_string: str | None,
) -> None:
    """Match an extraction run against a baseline.

    Reads the extraction_report/ files of the run from --source-uri,
    and the baseline files of the same catalog and run from --baseline-uri.
    Each URI takes its own connection string, so the two can live in
    different storage accounts. The report is written beside the records.
    """
    if exactly == partially:
        raise click.UsageError(
            "Specify exactly one of --exactly or --partially."
        )
    mode = MODE_EXACT if exactly else MODE_PARTIAL

    source_uri = resolve_uri(source_uri, env_name=env_name, flag="--source-uri")
    baseline_uri = resolve_baseline(baseline_uri, env_name=env_name)
    store = open_store(
        source_uri,
        azure_storage_connection_string=resolve_connection(
            source_azure_storage_connection_string, env_name=env_name
        ),
        concurrency=READ_CONCURRENCY,
    )
    baseline = open_store(
        baseline_uri,
        azure_storage_connection_string=resolve_connection(
            baseline_azure_storage_connection_string, env_name=env_name
        ),
    )

    report = match_and_report(
        store,
        baseline,
        catalog_id=catalog_id,
        run_id=run_id,
        mode=mode,
        ctdl_properties=ctdl_properties,
    )
    click.echo(
        json.dumps(
            {
                "catalog_id": catalog_id,
                "run_id": run_id,
                **match_summary(report),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
