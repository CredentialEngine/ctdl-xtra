"""xtra score extraction match

  xtra score extraction match --source-uri URI --target-uri URI --baseline-uri URI \
    --source-azure-storage-connection-string CS \
    --target-azure-storage-connection-string CS \
    --baseline-azure-storage-connection-string CS \
    --catalog-id ID --crawl-run-id TS [--extraction-run-id ID] \
    [--run-id ID] [--exact] [--partial] [--class ceterms:Course ...] \
    [--properties ceterms:description ...]

Matches the properties of one extraction run, the folders `xtra catalog
extract` writes, against a baseline, without extracting again. Each
property is matched exactly first, counting the values identical to the
baseline. Unless every value matched, it is then matched partially: the
exact matches set aside, measuring how close the rest come. Neither
averages: the report is counts plus the outliers, worst first.
--class and --properties are repeatable filters; without them, every
class/property pair in the run is scored. Each score goes under the
scoring run, named for the baseline's tier:
extractions/<extraction run id>/scoring/<scoring run id>/ceterms_Course/
ceterms_name/golden-score.json. The tier is the baseline URI's last
segment.
"""

from __future__ import annotations

import json
import logging

import click

from common.clock import run_id_for_path
from common.keys import (
    extraction_score_key,
    normalize_property_path,
    split_stage_run_ref,
)
from common.object_store import ObjectStore, open_store
from common.storage_cache import (
    baseline_cache_dir,
    refresh_storage_reads,
    storage_cache_enabled,
)
from common.storage_uri import normalize_storage_uri
from implementations.page_stage import StageError, extraction_stage_document
from implementations.score_baseline_cache import (
    CachedBaseline,
    load_cached_baseline,
)
from implementations.score_extraction_match import (
    MODE_EXACT,
    MODE_PARTIAL,
    OUTCOME_MATCH,
    ExtractionMatchError,
    match_extraction_run,
)
from implementations.score_extraction_transform import (
    READ_CONCURRENCY,
    ExtractionReportError,
    extracted_class_properties,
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
    target_uri_option,
)

logger = logging.getLogger(__name__)

SCORE_SCHEMA = "xtra-extraction-score-1"

# The baselines a report can be scored against, named by the last segment
# of the baseline URI: .../versions/ruleset-v8/golden.
TIERS = ("golden", "silver")


def baseline_tier(baseline_uri: str) -> str:
    """golden or silver, from the baseline URI, or a UsageError."""
    tier = baseline_uri.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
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
    source: ObjectStore,
    target: ObjectStore,
    baseline: ObjectStore | CachedBaseline,
    *,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str,
    scoring_run_id: str,
    ctdl_class: str,
    prop: str,
    baseline_uri: str,
    baseline_run_id: str | None = None,
    modes: tuple[str, ...] = (MODE_EXACT, MODE_PARTIAL),
) -> dict:
    """Match one property exactly, then partially unless every value
    matched; write both into one score.

    Raises ClickException when nothing could be matched.
    """
    tier = baseline_tier(baseline_uri)
    try:
        records = extraction_records(
            source,
            catalog_id,
            run_id,
            extraction_run_id,
            prop,
            ctdl_class=ctdl_class,
        )
        whole = run_is_whole(
            source,
            catalog_id,
            run_id,
            extraction_run_id,
            prop,
            ctdl_class=ctdl_class,
        )
        if baseline_run_id is not None:
            manifest = extraction_stage_document(
                source, catalog_id, run_id, extraction_run_id
            )
            whole = whole and bool(manifest and manifest.get("whole_run"))

        def match(mode: str) -> dict:
            return match_extraction_run(
                records,
                baseline,
                catalog_id,
                run_id,
                mode,
                whole_catalog=whole,
                ctdl_properties=[prop],
                baseline_run_id=baseline_run_id,
                ctdl_class=ctdl_class,
            )

        exact = match(MODE_EXACT) if MODE_EXACT in modes else None
        partial = (
            match(MODE_PARTIAL)
            if MODE_PARTIAL in modes and (exact is None or not all_exact(exact))
            else None
        )
    except (ExtractionReportError, ExtractionMatchError) as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - storage SDKs raise their own types
        raise click.ClickException(f"matching failed: {exc}") from exc

    score = {
        "schema": SCORE_SCHEMA,
        "ctdl_class": ctdl_class,
        "ctdl_property": prop,
        "catalog_folder": catalog_id,
        "run_id": run_id_for_path(run_id),
        "extraction_run_id": run_id_for_path(extraction_run_id),
        "scoring_run_id": run_id_for_path(scoring_run_id),
        "baseline_uri": baseline_uri,
        "tier": tier,
        "exact": exact,
        "partial": partial,
    }
    if baseline_run_id is not None:
        score["baseline_run_id"] = run_id_for_path(baseline_run_id)
    key = extraction_score_key(
        catalog_id,
        run_id,
        extraction_run_id,
        scoring_run_id,
        ctdl_class,
        prop,
        tier,
    )
    target.put_json(key, score)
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
        "ctdl_class": score["ctdl_class"],
        "ctdl_property": score["ctdl_property"],
        "score_key": score["score_key"],
        "exact": (
            None if score["exact"] is None else match_summary(score["exact"])
        ),
        "partial": None if partial is None else match_summary(partial),
    }


def format_score_table(scores: list[dict]) -> str:
    """One row per requested property, including empty baseline scopes.

    Exact outcomes are the primary results. Partial outcomes are computed
    only for properties whose exact match was incomplete, as before.
    """
    show_exact = any(score["exact"] is not None for score in scores)
    show_partial = any(score["partial"] is not None for score in scores)
    headers = ["Property", "Fields"]
    if show_exact:
        headers += ["Match", "Mismatch", "Missing", "Exact %"]
    if show_partial:
        if not show_exact:
            headers += ["Exact excluded", "Partial", "Wrong", "Missing"]
        else:
            headers += ["Partial", "Wrong"]
    headers += ["Pages", "Outside"]
    rows = []
    for score in scores:
        exact = score["exact"]
        partial = score["partial"]
        report = exact if exact is not None else partial
        row = [score["ctdl_property"], str(report["fields_total"])]
        if exact is not None:
            counts = exact["outcomes"]
            rate = exact["exact_match_rate"]
            row += [
                str(counts["match"]),
                str(counts["mismatch"]),
                str(counts["missing"]),
                "n/a" if rate is None else f"{rate:.2%}",
            ]
        if show_partial:
            if not show_exact:
                row.append(str(partial["excluded_exact"]))
            keys = (
                ("partial", "wrong")
                if show_exact
                else ("partial", "wrong", "missing")
            )
            row += (
                [str(partial["outcomes"][key]) for key in keys]
                if partial is not None
                else ["-"] * len(keys)
            )
        row += [str(report["pages_scored"]), str(report["pages_out_of_scope"])]
        rows.append(row)
    widths = [
        max(len(cell) for cell in column)
        for column in zip(headers, *rows, strict=True)
    ]

    def line(row: list[str]) -> str:
        return (
            row[0].ljust(widths[0])
            + "  "
            + " ".join(
                cell.rjust(width)
                for cell, width in zip(row[1:], widths[1:], strict=True)
            )
        )

    lines = [line(headers), line(["-" * width for width in widths])]
    lines.extend(line(row) for row in rows)
    lines += [
        "",
        "Pages = pages scored; Outside = baseline pages outside extraction scope.",
    ]
    if show_exact:
        lines.append("n/a = no baseline fields.")
    if show_partial:
        lines.append(
            "Partial/Wrong: non-exact fields only (80% similarity threshold); - = not evaluated."
        )
    return "\n".join(lines)


@click.command(name="match")
@env_option()
@source_uri_option()
@target_uri_option()
@baseline_uri_option()
@click.option("--catalog-id", required=True)
@click.option(
    "--crawl-run-id",
    "run_id",
    required=True,
    help="Original crawl run ID.",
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
    "--run-id",
    "scoring_run_id",
    callback=new_run_folder_name,
    help=(
        "The scoring run to write into. Default: a new run, named for when "
        "it started."
    ),
)
@click.option(
    "--class",
    "ctdl_classes",
    multiple=True,
    help="Score only this CTDL class. Repeat to select several.",
)
@click.option(
    "--properties",
    "--property",
    "ctdl_properties",
    multiple=True,
    help="Score selected properties. Repeat or separate with commas.",
)
@click.option(
    "--source-azure-storage-connection-string",
    required=False,
    help=(
        "Required when --source-uri uses Azure. "
        "UseDevelopmentStorage=true for the Azurite emulator."
    ),
)
@click.option(
    "--target-azure-storage-connection-string",
    required=False,
    help="Required when --target-uri uses Azure.",
)
@click.option(
    "--baseline-azure-storage-connection-string",
    required=False,
    help=(
        "Required when --baseline-uri uses Azure. The "
        "baseline may live in a different storage account than the source."
    ),
)
@click.option(
    "--refresh-baseline",
    is_flag=True,
    help="Re-download the Azure baseline instead of using its local cache.",
)
@click.option("--exact", is_flag=True, help="Score exact matches only.")
@click.option(
    "--partial", is_flag=True, help="Score similarity of non-exact values only."
)
@click.option(
    "--json",
    "json_output",
    is_flag=True,
    help="Print the machine-readable JSON summary instead of the table.",
)
def main(
    env_name: str | None,
    source_uri: str | None,
    target_uri: str | None,
    baseline_uri: str | None,
    catalog_id: str,
    run_id: str,
    extraction_run_id: str | None,
    scoring_run_id: str,
    ctdl_properties: tuple[str, ...],
    ctdl_classes: tuple[str, ...],
    source_azure_storage_connection_string: str | None,
    target_azure_storage_connection_string: str | None,
    baseline_azure_storage_connection_string: str | None,
    json_output: bool,
    refresh_baseline: bool,
    exact: bool,
    partial: bool,
) -> None:
    """Score each property of an extraction run against a baseline.

    Reads the extraction run from --source-uri, and the baseline files of
    the same catalog and run from --baseline-uri, which ends in golden or
    silver. Writes the score files to --target-uri. Each URI takes its own
    connection string when using Azure, so all three can live in different
    storage accounts. Use --exact or --partial to select a mode; the default
    runs both. Results go into one score:
    extractions/<extraction run id>/scoring/<scoring run id>/<class key>/
    <property key>/<tier>-score.json.
    """
    run_id = run_id_for_path(run_id)
    baseline_uri = resolve_baseline(baseline_uri, env_name=env_name)
    baseline_tier(baseline_uri)

    source_uri = resolve_uri(source_uri, env_name=env_name, flag="--source-uri")
    target_uri = resolve_uri(target_uri, env_name=env_name, flag="--target-uri")
    source_connection = resolve_connection(
        source_azure_storage_connection_string,
        source_uri,
        flag="--source-azure-storage-connection-string",
    )
    target_connection = resolve_connection(
        target_azure_storage_connection_string,
        target_uri,
        flag="--target-azure-storage-connection-string",
    )
    baseline_connection = resolve_connection(
        baseline_azure_storage_connection_string,
        baseline_uri,
        flag="--baseline-azure-storage-connection-string",
    )
    source = open_store(
        source_uri,
        azure_storage_connection_string=source_connection,
        concurrency=READ_CONCURRENCY,
    )

    target = open_store(
        target_uri,
        azure_storage_connection_string=target_connection,
    )

    ref = split_stage_run_ref(run_id)
    if ref and ref[1] == "extract" and extraction_run_id not in (None, ref[2]):
        raise click.ClickException(
            "The supplied extraction run ID does not match --run-id"
        )
    extraction_run_id = extraction_run_id or latest_extraction_run_id(
        source, catalog_id, run_id
    )
    if extraction_run_id is None:
        raise click.ClickException(
            f"no extraction run for {catalog_id} {run_id}. "
            "Run xtra catalog extract first."
        )
    baseline_run_id = None
    try:
        manifest = extraction_stage_document(
            source, catalog_id, run_id, extraction_run_id
        )
    except StageError as exc:
        raise click.ClickException(str(exc)) from exc
    if manifest:
        baseline_run_id = run_id_for_path(manifest["root_crawl_run_id"])
    pairs = extracted_class_properties(
        source, catalog_id, run_id, extraction_run_id
    )
    available_classes = tuple(dict.fromkeys(term for term, _ in pairs))
    classes = tuple(dict.fromkeys(ctdl_classes)) or available_classes
    props = tuple(
        dict.fromkeys(
            normalize_property_path(p)
            for option in ctdl_properties
            for p in option.split(",")
        )
    )
    for term in classes:
        if term not in available_classes:
            raise click.ClickException(
                f"no {term} resources in extraction run {extraction_run_id}"
            )
    selected = [
        (term, prop)
        for term in classes
        for prop in (props or tuple(p for t, p in pairs if t == term))
        if (term, prop) in pairs
    ]
    for prop in props:
        if not any(p == prop for _, p in selected):
            raise click.ClickException(
                f"no {prop} resource files for selected classes in "
                f"extraction run {extraction_run_id}"
            )
    if not selected:
        raise click.ClickException(
            f"extraction run {extraction_run_id} of {catalog_id} {run_id} "
            "has no properties. Run xtra catalog extract first."
        )

    def open_baseline() -> ObjectStore:
        def open_remote() -> ObjectStore:
            return open_store(
                baseline_uri,
                azure_storage_connection_string=baseline_connection,
                concurrency=READ_CONCURRENCY,
            )

        if refresh_baseline:
            with refresh_storage_reads():
                return open_remote()
        return open_remote()

    try:
        if normalize_storage_uri(baseline_uri).lower().startswith("azure://"):
            baseline = load_cached_baseline(
                cache_dir=baseline_cache_dir(),
                baseline_uri=normalize_storage_uri(baseline_uri),
                catalog_id=catalog_id,
                run_id=baseline_run_id or run_id,
                open_remote=open_baseline,
                refresh=refresh_baseline,
                persistent=storage_cache_enabled(),
            )
        else:
            baseline = open_baseline()
    except Exception as exc:  # storage SDKs raise their own types
        raise click.ClickException(f"baseline loading failed: {exc}") from exc
    modes = (
        tuple(
            mode
            for enabled, mode in ((exact, MODE_EXACT), (partial, MODE_PARTIAL))
            if enabled
        )
        if exact or partial
        else (MODE_EXACT, MODE_PARTIAL)
    )
    scores = [
        score_property(
            source,
            target,
            baseline,
            catalog_id=catalog_id,
            run_id=run_id,
            extraction_run_id=extraction_run_id,
            scoring_run_id=scoring_run_id,
            ctdl_class=term,
            prop=prop,
            baseline_uri=baseline_uri,
            baseline_run_id=baseline_run_id,
            modes=modes,
        )
        for term, prop in selected
    ]
    summary = {
        "catalog_id": catalog_id,
        "run_id": run_id_for_path(run_id),
        "extraction_run_id": run_id_for_path(extraction_run_id),
        "scoring_run_id": run_id_for_path(scoring_run_id),
        "tier": baseline_tier(baseline_uri),
        "target_uri": target_uri,
        "modes": list(modes),
        "scores": [score_summary(score) for score in scores],
    }
    if json_output:
        click.echo(json.dumps(summary, indent=2))
    else:
        click.echo(f"Extraction match ({summary['tier']}) | {catalog_id}")
        click.echo(f"Extraction run: {summary['extraction_run_id']}")
        click.echo(f"Scoring run:    {summary['scoring_run_id']}")
        click.echo("")
        for term in dict.fromkeys(score["ctdl_class"] for score in scores):
            click.echo(f"Class: {term}")
            click.echo(
                format_score_table(
                    [s for s in scores if s["ctdl_class"] == term]
                )
            )
            click.echo("")
        click.echo(
            f"\nDetailed JSON scores and outliers saved to {target_uri}, under:"
        )
        click.echo(
            scores[0]["score_key"].split("/scoring/", 1)[0]
            + f"/scoring/{summary['scoring_run_id']}/"
        )


if __name__ == "__main__":
    main()
