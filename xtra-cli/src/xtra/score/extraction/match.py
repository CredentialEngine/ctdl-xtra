"""xtra score extraction match

  xtra score extraction match --source-uri URI --baseline-uri URI \
    --source-azure-storage-connection-string CS \
    --baseline-azure-storage-connection-string CS \
    --catalog-id ID --run-id TS [--extraction-run-id ID] \
    [--scoring-run-id ID] [--property ceterms:description ...]

Matches the properties of one extraction run, the folders `xtra catalog
extract` writes, against a baseline, without extracting again. Each
property is matched exactly first, counting the values identical to the
baseline. Unless every value matched, it is then matched partially: the
exact matches set aside, measuring how close the rest come. Neither
averages: the report is counts plus the outliers, worst first.
--property, repeatable, scores only those properties; without it, every
property in the run is scored. Each property's score goes under the
scoring run, named for the baseline's tier:
extractions/<extraction run id>/scoring/<scoring run id>/ceterms/
ceterms_name/golden-score.json. The tier is the baseline URI's last
segment.
"""

from __future__ import annotations

import json
import logging

import click

from common.clock import run_id_for_json
from common.keys import extraction_score_key
from common.object_store import ObjectStore, open_store
from implementations.score_extraction_match import (
    MODE_EXACT,
    MODE_PARTIAL,
    OUTCOME_MATCH,
    ExtractionMatchError,
    format_table,
    match_extraction_run,
)
from implementations.score_extraction_transform import (
    READ_CONCURRENCY,
    ExtractionReportError,
    extracted_properties,
    extraction_records,
    latest_extraction_run_id,
    run_is_whole,
)
from xtra.click import (
    baseline_uri_option,
    env_option,
    new_run_folder_name,
    resolve_baseline,
    resolve_connection,
    resolve_uri,
    run_folder_name,
    source_uri_option,
)

logger = logging.getLogger(__name__)

SCORE_SCHEMA = "xtra-extraction-score-1"

# The baselines a report can be scored against, named by the last segment
# of the baseline URI: .../versions/ruleset-v8/golden.
TIERS = ("golden", "silver")


def baseline_tier(baseline_uri: str) -> str:
    """golden or silver, from the baseline URI, or a UsageError."""
    tier = baseline_uri.rstrip("/").rsplit("/", 1)[-1]
    if tier not in TIERS:
        raise click.UsageError(
            f"--baseline-uri has to end in {' or '.join(TIERS)} to say which "
            f"baseline it is; it ends in {tier!r}"
        )
    return tier


def all_exact(report: dict) -> bool:
    """True when every baseline value was matched exactly."""
    return report["outcomes"][OUTCOME_MATCH] == report["fields_total"]


def score_property(
    store: ObjectStore,
    baseline: ObjectStore,
    *,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str,
    scoring_run_id: str,
    prop: str,
    baseline_uri: str,
) -> dict:
    """Match one property exactly, then partially unless every value
    matched; write both into one score, show the tables.

    The tables go to stderr so stdout stays one JSON document. Raises
    ClickException when nothing could be matched.
    """
    tier = baseline_tier(baseline_uri)
    try:
        records = extraction_records(
            store, catalog_id, run_id, extraction_run_id, prop
        )
        whole = run_is_whole(store, catalog_id, run_id, extraction_run_id, prop)

        def match(mode: str) -> dict:
            return match_extraction_run(
                records,
                baseline,
                catalog_id,
                run_id,
                mode,
                whole_catalog=whole,
                ctdl_properties=[prop],
            )

        exact = match(MODE_EXACT)
        partial = None if all_exact(exact) else match(MODE_PARTIAL)
    except (ExtractionReportError, ExtractionMatchError) as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - storage SDKs raise their own types
        raise click.ClickException(f"matching failed: {exc}") from exc

    score = {
        "schema": SCORE_SCHEMA,
        "ctdl_property": prop,
        "catalog_folder": catalog_id,
        "run_id": run_id,
        "extraction_run_id": run_id_for_json(extraction_run_id),
        "scoring_run_id": run_id_for_json(scoring_run_id),
        "baseline_uri": baseline_uri,
        "tier": tier,
        "exact": exact,
        "partial": partial,
    }
    key = extraction_score_key(
        catalog_id, run_id, extraction_run_id, scoring_run_id, prop, tier
    )
    store.put_json(key, score)
    click.echo(format_table(exact), err=True)
    if partial is not None:
        click.echo("", err=True)
        click.echo(format_table(partial), err=True)
    return {**score, "score_key": key}


def match_summary(report: dict) -> dict:
    """The few numbers worth printing: counts, and the exact rate if any."""
    summary = {
        "fields_total": report["fields_total"],
        "outcomes": report["outcomes"],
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


def score_summary(score: dict) -> dict:
    """One property's score as printed: where it is, and both matches."""
    partial = score["partial"]
    return {
        "ctdl_property": score["ctdl_property"],
        "score_key": score["score_key"],
        "exact": match_summary(score["exact"]),
        "partial": None if partial is None else match_summary(partial),
    }


@click.command(name="match")
@env_option()
@source_uri_option()
@baseline_uri_option()
@click.option("--catalog-id", required=True)
@click.option(
    "--run-id",
    required=True,
    help="Crawl run id, the one the baseline files are filed under.",
)
@click.option(
    "--extraction-run-id",
    callback=run_folder_name,
    help=(
        "The extraction run to score. Default: the newest run named for "
        "when it started."
    ),
)
@click.option(
    "--scoring-run-id",
    callback=new_run_folder_name,
    help=(
        "The scoring run to write into. Default: a new run, named for when "
        "it started."
    ),
)
@click.option(
    "--property",
    "ctdl_properties",
    multiple=True,
    help=(
        "Score only this property, e.g. ceterms:description. Repeat it to "
        "score several, each into its own score. Default: every property "
        "in the extraction run."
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
    env_name: str | None,
    source_uri: str | None,
    baseline_uri: str | None,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str | None,
    scoring_run_id: str,
    ctdl_properties: tuple[str, ...],
    source_azure_storage_connection_string: str | None,
    baseline_azure_storage_connection_string: str | None,
) -> None:
    """Score each property of an extraction run against a baseline.

    Reads the extraction run from --source-uri, and the baseline files of
    the same catalog and run from --baseline-uri, which ends in golden or
    silver. Each URI takes its own connection string, so the two can live
    in different storage accounts. Each property is matched exactly, then
    partially unless every value matched, and both go into one score:
    extractions/<extraction run id>/scoring/<scoring run id>/<prefix>/
    <property key>/<tier>-score.json.
    """
    baseline_uri = resolve_baseline(baseline_uri, env_name=env_name)
    baseline_tier(baseline_uri)

    source_uri = resolve_uri(source_uri, env_name=env_name, flag="--source-uri")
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

    extraction_run_id = extraction_run_id or latest_extraction_run_id(
        store, catalog_id, run_id
    )
    if extraction_run_id is None:
        raise click.ClickException(
            f"no extraction run for {catalog_id} {run_id}. "
            "Run xtra catalog extract first."
        )
    props = list(ctdl_properties) or extracted_properties(
        store, catalog_id, run_id, extraction_run_id
    )
    if not props:
        raise click.ClickException(
            f"extraction run {extraction_run_id} of {catalog_id} {run_id} "
            "has no properties. Run xtra catalog extract first."
        )
    scores = [
        score_property(
            store,
            baseline,
            catalog_id=catalog_id,
            run_id=run_id,
            extraction_run_id=extraction_run_id,
            scoring_run_id=scoring_run_id,
            prop=prop,
            baseline_uri=baseline_uri,
        )
        for prop in props
    ]
    click.echo(
        json.dumps(
            {
                "catalog_id": catalog_id,
                "run_id": run_id,
                "extraction_run_id": run_id_for_json(extraction_run_id),
                "scoring_run_id": run_id_for_json(scoring_run_id),
                "tier": baseline_tier(baseline_uri),
                "scores": [score_summary(score) for score in scores],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
