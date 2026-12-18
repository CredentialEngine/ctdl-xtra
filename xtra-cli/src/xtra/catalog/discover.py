"""xtra catalog discover

  xtra catalog discover --catalog-id catalog-example-edu --crawl-run-id 2026-09-17T14-20-01Z

Reads every page a crawl saved and says what is in it. Nothing is fetched
or refetched from the catalog; opt-in OpenAI strategies call the model.
"""

from __future__ import annotations

import json
import logging

import click

from common.clock import is_iso8601_utc, new_run_id, run_id_for_path
from common.keys import discovery_key, discovery_prefix, run_prefix
from common.object_store import open_store
from implementations.clean_html import CleaningError
from implementations.discover import (
    READ_CONCURRENCY,
    DiscoverSettings,
    NoPagesError,
    UnknownStemError,
    run_discovery,
)
from implementations.discover_rules import (
    DEFAULT_SAMPLE_LABEL,
    DEFAULT_SAMPLE_SIZE,
)
from implementations.openai_llm import OpenAIError
from implementations.page_stage import (
    StageError,
    copy_snapshot,
    ensure_cached_pages,
    finish_run,
    input_kind,
    is_cache_mirror,
    is_page_run_id,
    page_keys,
    page_selection,
    reserve_run,
    same_store,
    select_cleaning,
    stage_document,
)
from xtra.click import (
    POSITIVE_INT,
    env_option,
    non_empty_string,
    non_empty_strings,
    openai_options,
    openai_reader,
    resolve_connection,
    resolve_uri,
    source_uri_option,
    storage_connection_options,
    target_uri_option,
)
from xtra.version import get_version

logger = logging.getLogger(__name__)


@click.command(name="discover")
@env_option()
@source_uri_option()
@target_uri_option()
@click.option(
    "--catalog-id",
    required=True,
    callback=non_empty_string,
    help="Catalog folder the crawl wrote, for example catalog-example-edu.",
)
@click.option("--crawl-run-id", help="Original crawl timestamp.")
@click.option(
    "--cleaning-run-id",
    help="Input cleaning ID; default latest, raw for uncleaned HTML.",
)
@click.option(
    "--input-run-id",
    "run_id",
    help="Explicit source representation reference (alternative to --crawl-run-id).",
)
@click.option(
    "--run-id", "current_run_id", help="New discovery timestamp; default now."
)
@click.option(
    "--stem",
    "stems",
    multiple=True,
    callback=non_empty_strings,
    help=(
        "Read only this saved page, by the stem the crawl wrote it under. "
        "Repeatable. Default: every page of the run, which is the only "
        "way the shares and the special patterns mean anything."
    ),
)
@click.option(
    "--sample-label",
    default=DEFAULT_SAMPLE_LABEL,
    show_default=True,
    callback=non_empty_string,
    help="Which label the golden sample is drawn from.",
)
@click.option(
    "--sample-size",
    type=POSITIVE_INT,
    default=DEFAULT_SAMPLE_SIZE,
    show_default=True,
    help=(
        "How many pages the golden sample should reach. Coverage of every "
        "special case comes first and may need more than this."
    ),
)
@openai_options(strategies=("naive", "openai"))
@storage_connection_options()
def main(
    env_name: str | None,
    source_uri: str | None,
    target_uri: str | None,
    catalog_id: str,
    run_id: str,
    stems: tuple[str, ...],
    sample_label: str,
    sample_size: int,
    azure_storage_connection_string: str | None,
    strategy: str | None = None,
    openai_api_key: str | None = None,
    openai_model: str | None = None,
    openai_timeout: int = 120,
    crawl_run_id: str | None = None,
    cleaning_run_id: str | None = None,
    current_run_id: str | None = None,
) -> None:
    """Profile every saved page, group the shapes, and pick a golden sample.

    Writes discovery reports and a stage manifest referencing the saved pages.
    Pass discovery_run_id to extraction. Reports live under the original crawl.

    With --stem it reads only the pages named, which answers why one page
    is labelled the way it is without rereading the crawl. The reports are
    written the same way and say they cover a subset, because every share
    and every rare marker in them is then counted over those pages alone.
    """
    if bool(run_id) == bool(crawl_run_id):
        raise click.UsageError(
            "Specify --crawl-run-id or --input-run-id, not both."
        )
    if run_id and cleaning_run_id:
        raise click.UsageError("--cleaning-run-id requires --crawl-run-id.")
    if run_id is not None and not is_page_run_id(run_id):
        raise click.UsageError("Invalid input run ID.")
    if current_run_id and not is_iso8601_utc(current_run_id):
        raise click.UsageError("--run-id must be a UTC timestamp.")
    reader = openai_reader(
        strategy, openai_api_key, openai_model, openai_timeout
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

    candidate = (
        run_id_for_path(current_run_id) if current_run_id else new_run_id()
    )
    try:
        run_id = (
            select_cleaning(source, catalog_id, crawl_run_id, cleaning_run_id)
            if crawl_run_id
            else run_id_for_path(run_id)
        )
        kind = input_kind(source, catalog_id, run_id)
        # Preserve the old explicit collision refusal for the same input.
        parent = stage_document(source, catalog_id, run_id)
        root = (parent or {}).get("root_crawl_run_id", run_id)
        collision = discovery_key(catalog_id, root, candidate, "summary.json")
        if target.exists(collision):
            raise FileExistsError(collision)
        # Check before reserving so a missing crawl is diagnosed normally.
        page_keys(source, catalog_id, run_id, stems)
        stage = reserve_run(
            source,
            target,
            catalog_id,
            run_id,
            "discover",
            kind,
            strategy or "naive",
            candidate=candidate,
            extra={
                "input_representation": kind,
                "analysis_representation": kind if reader else "html",
                "input_uri": source_uri,
                "output_uri": target_uri,
                **({"model": reader.model} if reader else {}),
            },
        )
        shared_store = same_store(source_uri, target_uri)
        mirror = is_cache_mirror(source, target)
        shared_pages = shared_store or mirror
        reports_run_id = stage["root_crawl_run_id"]
        page_id, selected = page_selection(source, catalog_id, run_id, stems)
        settings = DiscoverSettings(
            catalog_folder=catalog_id,
            run_id=run_id,
            discovery_run_id=stage["stage_run_id"],
            source_uri=source_uri,
            sample_label=sample_label,
            sample_size=sample_size,
            stems=tuple(stems),
            target_uri=target_uri,
        )
        if reader:
            reader.audit.bind(
                target,
                run_prefix(catalog_id, stage["run_id"]) + "/openai",
                command="discover",
                catalog_id=catalog_id,
                input_run_id=run_id,
                discovery_run_id=stage["stage_run_id"],
            )
        try:
            outcome = run_discovery(
                settings,
                source=source,
                target=target,
                version=get_version(),
                reader=reader,
                representation_kind=kind,
                output_run_id=stage["run_id"],
                reports_run_id=reports_run_id,
            )
        finally:
            audit_summary = reader.audit.finish() if reader else None
        if audit_summary is not None:
            outcome.summary["openai_usage"] = audit_summary
        # Reports have one home under the original crawl. An Azure cache
        # mirror is also a readable source; do not duplicate its pages.
        if mirror:
            ensure_cached_pages(
                source,
                target,
                outcome.page_artifact_keys,
                len(outcome.profiles),
            )
        elif not shared_store:
            copy_snapshot(
                source,
                target,
                catalog_id,
                run_id,
                stage["run_id"],
                source_uri,
                target_uri,
                stems=stems,
            )
        new_prefix = discovery_prefix(
            catalog_id, reports_run_id, stage["stage_run_id"]
        )
        finish_run(
            target,
            stage,
            pages=len(outcome.profiles),
            whole_run=stage["whole_run"] and not stems,
            discovery_run_id=stage["stage_run_id"],
            reports_prefix=new_prefix,
            reports_run_id=reports_run_id,
            **(
                {"page_source_run_id": page_id, "page_stems": list(selected)}
                if shared_pages
                else {}
            ),
            output_prefix=run_prefix(catalog_id, stage["run_id"]),
            discovery_exit_code=outcome.exit_code,
            **(
                {"openai_usage": audit_summary}
                if audit_summary is not None
                else {}
            ),
        )
        outcome.summary["input_run_id"] = run_id
        outcome.summary["output_run_id"] = stage["run_id"]
        outcome.summary["output_prefix"] = run_prefix(
            catalog_id, stage["run_id"]
        )
        outcome.summary["reports_prefix"] = new_prefix
        logger.info("COMPLETE discovery stage %s", stage["stage_run_id"])
    except (OpenAIError, CleaningError, StageError, FileNotFoundError) as exc:
        raise click.ClickException(str(exc)) from exc
    except NoPagesError as exc:
        raise click.ClickException(
            f"{exc}. Run xtra catalog crawl for this run id first."
        ) from exc
    except UnknownStemError as exc:
        raise click.ClickException(
            f"{exc}. A stem is the name the crawl saved the page under, "
            "without the .html; it is the `stem` field of the page's "
            ".meta.json, and `html_path` there says where the page is."
        ) from exc
    except FileExistsError as exc:
        raise click.ClickException(
            f"discovery run {candidate} already exists at {exc}. "
            "A discovery run is never overwritten; use a different run time."
        ) from exc

    click.echo(outcome.table)
    click.echo("")
    click.echo(json.dumps(outcome.summary, indent=2))
    if outcome.exit_code:
        click.echo(outcome.reason, err=True)
        raise SystemExit(outcome.exit_code)


if __name__ == "__main__":
    main()
