"""Shared CLI options for the independent page processing commands."""

from __future__ import annotations

import json
from contextlib import nullcontext

import click

from common.object_store import open_store
from implementations.clean_html import FILTERS, Cleaner, CleaningError
from implementations.openai_llm import OpenAIError
from implementations.page_stage import (
    StageError,
    cleaning_plan,
    is_page_run_id,
    offline_renderer,
    run_page_stage,
    select_cleaning,
)
from xtra.click import (
    env_option,
    non_empty_string,
    non_empty_strings,
    openai_options,
    openai_reader,
    resolve_connection,
    resolve_uri,
    source_uri_option,
    storage_connection_options,
    strategy_options,
    target_uri_option,
)


def make_command(name: str) -> click.Command:
    descriptions = {
        "clean": "Remove site chrome or convert saved HTML to Markdown; write a named run.",
        "image": "Render saved HTML into PNG images offline and write a new image run.",
        "markdown": "Convert saved HTML or page images to Markdown in a new run.",
    }

    def main(
        env_name,
        source_uri,
        target_uri,
        catalog_id,
        stems,
        azure_storage_connection_string,
        strategy=None,
        run_id=None,
        crawl_run_id=None,
        cleaning_run_id=None,
        openai_api_key=None,
        openai_model=None,
        openai_timeout=120,
        content_selector=None,
        width=1400,
        height=1800,
        browser_executable=None,
    ):
        if name != "clean":
            if bool(run_id) == bool(crawl_run_id):
                raise click.UsageError(
                    "Specify --crawl-run-id or --input-run-id, not both."
                )
            if run_id and cleaning_run_id:
                raise click.UsageError(
                    "--cleaning-run-id requires --crawl-run-id."
                )
            if run_id is not None and not is_page_run_id(run_id):
                raise click.UsageError("Invalid --input-run-id.")
        if "/" in catalog_id or "\\" in catalog_id or catalog_id in {".", ".."}:
            raise click.UsageError("--catalog-id must name one catalog folder")
        strategy = strategy or (
            "site-chrome-removal" if name == "clean" else "deterministic"
        )
        reader = openai_reader(
            strategy, openai_api_key, openai_model, openai_timeout
        )
        # Markdown is a content representation, not a DOM deletion strategy.
        command = (
            "markdown" if name == "clean" and strategy == "markdown" else name
        )
        if name == "clean" and strategy == "markdown" and content_selector:
            raise click.UsageError(
                "--content-selector is for HTML chrome removal, not Markdown conversion"
            )
        cleaner = (
            Cleaner(strategy, reader, content_selector)
            if command == "clean"
            else None
        )
        source_uri = resolve_uri(
            source_uri, env_name=env_name, flag="--source-uri"
        )
        target_uri = resolve_uri(
            target_uri, env_name=env_name, flag="--target-uri"
        )
        connection = resolve_connection(
            azure_storage_connection_string, source_uri, target_uri
        )
        source = open_store(
            source_uri, azure_storage_connection_string=connection
        )
        target = open_store(
            target_uri, azure_storage_connection_string=connection
        )
        render = (
            offline_renderer(
                width=width, height=height, executable=browser_executable
            )
            if name == "image"
            else nullcontext()
        )
        settings = (
            {
                "viewport_width": width,
                "viewport_height": height,
                "offline": True,
            }
            if name == "image"
            else cleaner.metadata()
            if cleaner
            else {}
        )
        try:
            replacement_id = None
            if name == "clean":
                run_id, replacement_id = cleaning_plan(
                    source,
                    catalog_id,
                    crawl_run_id,
                    cleaning_run_id,
                    command,
                    strategy,
                )
            elif crawl_run_id:
                run_id = select_cleaning(
                    source, catalog_id, crawl_run_id, cleaning_run_id
                )
            with render as renderer:
                result = run_page_stage(
                    source,
                    target,
                    catalog=catalog_id,
                    input_id=run_id,
                    source_uri=source_uri,
                    target_uri=target_uri,
                    command=command,
                    strategy="playwright" if name == "image" else strategy,
                    cleaner=cleaner,
                    reader=reader,
                    renderer=renderer,
                    stems=stems,
                    settings=settings,
                    replacement_id=replacement_id,
                )
        except (
            StageError,
            CleaningError,
            OpenAIError,
            FileNotFoundError,
            ValueError,
        ) as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(json.dumps(result, indent=2))

    # All options use the same storage, environment and strategy conventions
    # as discovery/extraction. Conversion type belongs to the command name.
    main = storage_connection_options()(main)
    main = click.option(
        "--stem",
        "stems",
        multiple=True,
        callback=non_empty_strings,
        help="Process only these saved page stems (repeatable).",
    )(main)
    if name == "clean":
        main = click.option(
            "--crawl-run-id", required=True, help="Original crawl timestamp."
        )(main)
        main = click.option(
            "--cleaning-run-id",
            help="Input cleaning (e.g. 00_chrome). Default: latest; raw selects original pages.",
        )(main)
    else:
        main = click.option("--crawl-run-id", help="Original crawl timestamp.")(
            main
        )
        main = click.option(
            "--cleaning-run-id",
            help="Input representation; default latest numbered cleaning.",
        )(main)
        main = click.option(
            "--input-run-id",
            "run_id",
            help="Explicit source representation reference.",
        )(main)
    main = click.option(
        "--catalog-id", required=True, callback=non_empty_string
    )(main)
    main = target_uri_option()(main)
    main = source_uri_option()(main)
    main = env_option()(main)
    if name == "image":
        main = strategy_options("playwright", "deterministic")(main)
        main = click.option(
            "--width",
            type=click.IntRange(320, 4000),
            default=1400,
            show_default=True,
        )(main)
        main = click.option(
            "--height",
            type=click.IntRange(320, 4000),
            default=1800,
            show_default=True,
        )(main)
        main = click.option(
            "--browser-executable",
            type=click.Path(exists=True, dir_okay=False),
            help="Optional local Chromium executable.",
        )(main)
    else:
        main = openai_options(
            strategies=FILTERS
            if name == "clean"
            else ("openai", "deterministic")
        )(main)
        if name == "clean":
            main = click.option(
                "--content-selector",
                callback=non_empty_string,
                help="Keep one nonempty body element matching this selector.",
            )(main)
    return click.command(name=name, help=descriptions[name])(main)
