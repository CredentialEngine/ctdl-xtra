"""xtra catalog extract

  xtra catalog extract ceterms:name --catalog-id ID --crawl-run-id TS
  xtra catalog extract ceterms:description --class ceterms:LearningProgram \
    --catalog-id ID --crawl-run-id TS

Extracts registered class/property pairs for the selected strategy,
optionally filtered by class or property, from pages discovery labelled, and writes one file per resource
under extractions/, beside records/. The property picks the
extractor, and each extractor is one file in its vocabulary's folder, named
the way CE's split schema names its files (Schema-Development,
Split/properties/ceterms_name.jsonld). The output is named the same way:

  ceterms:name -> implementations/extract/ceterms/ceterms_name.py
               -> extractions/{extraction_run_id}/ceterms_Course/
                  ceterms_name/{resource_id}.json

ceterms/ holds properties in the ceterms vocabulary
(https://credreg.net/ctdl/terms/), ceasn/ those in ceasn
(https://credreg.net/ctdlasn/terms); ceasn/ contains competency and framework properties.

The file declares PROPERTY and READERS (supported classes and strategies).
Adding a property is adding its file. A class is defined once, in
implementations/, and listed in CLASSES. --class reads only the classes
named, of those the property declares.
"""

from __future__ import annotations

import importlib
import json
import logging
import pkgutil
import re
from dataclasses import replace
from decimal import Decimal
from types import ModuleType

import click

from common.clock import is_iso8601_utc, run_id_for_path
from common.keys import (
    extraction_run_prefix,
    property_key,
    run_prefix,
    stage_run_ref,
)
from common.object_store import open_store
from implementations.claude_llm import ClaudeError
from implementations.clean_html import CleaningError
from implementations.discover import latest_discovery_run_id
from implementations.extract_entities import ENTITY_CLASSES
from implementations.extract_run import (
    READ_CONCURRENCY,
    WRITE_CONCURRENCY,
    ExtractionError,
    run_extraction,
)
from implementations.openai_llm import OpenAIError
from implementations.page_stage import (
    StageError,
    finish_run,
    input_kind,
    page_selection,
    reserve_run,
    same_store,
    select_cleaning,
    select_extraction_pages,
    stage_document,
    stage_key,
)
from xtra.click import (
    POSITIVE_INT,
    claude_options,
    claude_reader,
    env_option,
    new_run_folder_name,
    non_empty_string,
    openai_options,
    openai_reader,
    resolve_connection,
    resolve_uri,
    run_folder_name,
    source_uri_option,
    storage_connection_options,
    strategy_options,
    target_uri_option,
)
from xtra.version import get_version

logger = logging.getLogger(__name__)

PROPERTY_RE = re.compile(r"[a-z][a-z0-9]*:[A-Za-z][A-Za-z0-9]*")
PROPERTY_PATH_RE = re.compile(
    rf"{PROPERTY_RE.pattern}(?:\.{PROPERTY_RE.pattern})*"
)


# Where the extractors are: one folder per prefix, one file per property.
EXTRACTORS_PACKAGE = "implementations.extract"

# Every class a property can name in READERS.
CLASSES = {c.term: c for c in ENTITY_CLASSES}


class RegistryError(Exception):
    """An extractor module breaks the naming or shape the registry needs."""


def property_registry(package: str = EXTRACTORS_PACKAGE, classes=CLASSES):
    """Discover property files and their supported class/strategy readers."""
    root = importlib.import_module(package)
    found = {}
    for vocabulary in pkgutil.iter_modules(root.__path__):
        if not vocabulary.ispkg:
            raise RegistryError(
                f"{package}.{vocabulary.name} is outside a vocabulary "
                "folder. Put it in the folder of its prefix, e.g. "
                "ceterms/ceterms_name.py"
            )
        vocabulary_module = importlib.import_module(
            f"{package}.{vocabulary.name}"
        )
        for info in pkgutil.iter_modules(vocabulary_module.__path__):
            name = f"{vocabulary_module.__name__}.{info.name}"
            if info.ispkg:
                raise RegistryError(
                    f"{name} is a folder. A vocabulary holds one file "
                    "per property and nothing deeper"
                )
            module = importlib.import_module(name)
            prop = _declared(module, "PROPERTY", PROPERTY_PATH_RE)
            _named_for(module, info.name, prop)
            prefix = prop.split(":", 1)[0]
            if prefix != vocabulary.name:
                raise RegistryError(
                    f"{name} declares {prop}, so it belongs in {prefix}/"
                )
            if prop in found:
                raise RegistryError(f"two extractors declare {prop}")
            readers = _required(module, "READERS")
            if not isinstance(readers, dict) or not readers:
                raise RegistryError(
                    f"{name}.READERS must map classes to strategy readers"
                )
            for term, strategies in readers.items():
                if term not in classes:
                    raise RegistryError(
                        f"{name}.READERS names unknown class {term}. Classes: {', '.join(sorted(classes))}"
                    )
                if (
                    not isinstance(strategies, dict)
                    or not strategies
                    or not all(
                        isinstance(strategy, str)
                        and strategy
                        and callable(bind)
                        for strategy, bind in strategies.items()
                    )
                ):
                    raise RegistryError(
                        f"{name}.READERS[{term!r}] must map strategies to reader factories"
                    )
            found[prop] = readers
    return dict(sorted(found.items()))


def supported_properties(registry, ctdl_class, strategy):
    """Properties implemented for the explicitly selected class and strategy."""
    return {
        prop: readers[ctdl_class][strategy]
        for prop, readers in registry.items()
        if strategy in readers.get(ctdl_class, {})
    }


def extractors(
    package=EXTRACTORS_PACKAGE,
    classes=CLASSES,
    *,
    strategy="naive",
    ctdl_class="ceterms:Course",
    context=None,
):
    """Bind the supported property readers, useful for direct tests as well."""
    registry = property_registry(package, classes)
    return {
        prop: bind(prop, classes[ctdl_class], context)
        for prop, bind in supported_properties(
            registry, ctdl_class, strategy
        ).items()
    }


def _required(module: ModuleType, name: str):
    if not hasattr(module, name):
        raise RegistryError(f"{module.__name__} declares no {name}")
    return getattr(module, name)


def _declared(module: ModuleType, name: str, pattern: re.Pattern[str]) -> str:
    value = _required(module, name)
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise RegistryError(
            f"{module.__name__}.{name} = {value!r} is not a CTDL property"
        )
    return value


def _named_for(module: ModuleType, name: str, prop: str) -> None:
    if name != property_key(prop):
        raise RegistryError(
            f"{module.__name__} declares {prop}, so it has to be named "
            f"{property_key(prop)}"
        )


def _available(registry):
    return [
        (prop, f"(class: {term}; strategies: {', '.join(strategies)})")
        for prop, readers in registry.items()
        for term, strategies in readers.items()
    ]


def choose_extractor(registry, prop: str):
    """The extractor for the property, or a UsageError naming what exists."""
    if not PROPERTY_PATH_RE.fullmatch(prop):
        raise click.UsageError(
            f"{prop!r} is not a CTDL property, e.g. ceterms:name"
        )
    extractor = registry.get(prop)
    if extractor is None:
        raise click.UsageError(
            f"no extractor for {prop}. Properties: {', '.join(registry)}"
        )
    return extractor


def choose_classes(registry, terms, strategy, properties=()):
    """Select the implemented pairs at the intersection of both filters."""
    classes = tuple(dict.fromkeys(terms)) or tuple(CLASSES)
    if isinstance(properties, str):
        properties = (properties,)
    properties = tuple(dict.fromkeys(properties))
    for prop in properties:
        choose_extractor(registry, prop)

    selected = [
        (term, prop, bind)
        for term in classes
        for prop, bind in supported_properties(registry, term, strategy).items()
        if not properties or prop in properties
    ]
    matched = {prop for _, prop, _ in selected}
    for prop in properties:
        if prop not in matched:
            raise click.UsageError(
                f"{prop} does not support --with-{strategy} for "
                + ", ".join(classes)
            )
    if not selected:
        raise click.UsageError(
            f"No registered extractors with --with-{strategy} for "
            + ", ".join(classes)
        )
    return selected


def property_filters(prop, property_options):
    """Allow repeated or comma-separated --properties; keep positional shorthand."""
    if prop is not None and property_options:
        raise click.UsageError(
            "Use either positional PROPERTY or --properties, not both."
        )
    if prop is not None:
        return (prop,)
    return tuple(
        dict.fromkeys(
            item.strip()
            for option in property_options
            for item in option.split(",")
        )
    )


class _ExtractionCommand(click.Command):
    """Lists the extractors under the help, read when help is asked."""

    def format_epilog(self, ctx, formatter) -> None:
        super().format_epilog(ctx, formatter)
        with formatter.section("Extractors"):
            formatter.write_dl(_available(property_registry()))


@click.command(name="extract", cls=_ExtractionCommand)
@click.argument("prop", metavar="[PROPERTY]", required=False)
@env_option()
@source_uri_option()
@target_uri_option()
@click.option("--catalog-id", required=True, callback=non_empty_string)
@click.option("--crawl-run-id", required=True, help="Original crawl timestamp.")
@click.option(
    "--cleaned-run-id",
    "--crawl-cleaned-run-id",
    help="Select crawl pages: a saved output, raw or latest (default).",
)
@click.option(
    "--discovery-run-id",
    default=None,
    callback=run_folder_name,
    help="Which discovery run to read. For a preprocessing run, reuse a discovery run from its original crawl.",
)
@click.option(
    "--run-id",
    "extraction_run_id",
    callback=new_run_folder_name,
    help="Current extraction run ID; default now.",
)
@click.option(
    "--class",
    "class_terms",
    type=click.Choice(tuple(CLASSES)),
    multiple=True,
    help=("Filter by CTDL class. Repeat for several. Default: all classes."),
)
@click.option(
    "--properties",
    "property_options",
    multiple=True,
    help="Filter by CTDL property. Repeat or separate with commas. Default: all properties.",
)
@click.option(
    "--only-golden-sample",
    is_flag=True,
    help="Extract only the pages in the golden sample for review.",
)
@click.option(
    "--limit",
    type=POSITIVE_INT,
    default=None,
    help="Read at most this many pages. Use 5 while testing.",
)
@strategy_options("naive", "openai", "claude")
@openai_options(strategies=())
@claude_options()
@storage_connection_options()
def main(
    prop: str | None,
    env_name: str | None,
    source_uri: str | None,
    target_uri: str | None,
    catalog_id: str,
    crawl_run_id: str,
    discovery_run_id: str | None,
    extraction_run_id: str,
    class_terms: tuple[str, ...],
    property_options: tuple[str, ...],
    only_golden_sample: bool,
    limit: int | None,
    azure_storage_connection_string: str | None,
    strategy: str | None = None,
    openai_api_key: str | None = None,
    openai_model: str | None = None,
    openai_timeout: int = 120,
    claude_api_key: str | None = None,
    claude_model: str | None = None,
    claude_timeout: int = 120,
    cleaned_run_id: str | None = None,
) -> None:
    """Extract registered class/property pairs for the selected strategy.

    Filter by repeatable --class and --properties (or positional PROPERTY).
    Omitting either filter selects all supported values of that kind.
    Omitting both extracts all registered pairs in one extraction run.
    For each selected class, reads its pages and each
    resource on them (a page of course blocks has one per block). The files go under
    the extraction run: extractions/<extraction run id>/<class key>/
    <property key>/{resource_id}.json. Extracting into a run that already
    has the property overwrites its files and deletes none. The class says
    how a resource is identified: a course by its catalog and code,
    catalog-example-edu_ABA610. A resource with no id is not written, only
    counted; a repeated id gets -2, -3. A value not found is written,
    marked absent. Use --crawl-run-id and --discovery-run-id to create
    an extraction folder under the original crawl. Once files are written, _index.jsonl lists them
    with the saved page each was read from, and _summary.json holds the
    counts.
    """
    if discovery_run_id is not None:
        discovery_run_id = run_id_for_path(discovery_run_id)
    strategy = strategy or "naive"
    try:
        registry = property_registry()
    except RegistryError as exc:
        raise click.ClickException(str(exc)) from exc

    filters = property_filters(prop, property_options)
    selections = choose_classes(registry, class_terms, strategy, filters)
    # Keep the positional single-property report shape for existing callers.
    all_properties = prop is None
    properties = list(dict.fromkeys(name for _, name, _ in selections))
    selected_classes = list(dict.fromkeys(term for term, _, _ in selections))

    # Provider configuration and accounting are shared runtime services.
    reader = (
        claude_reader(strategy, claude_api_key, claude_model, claude_timeout)
        if strategy == "claude"
        else openai_reader(
            strategy, openai_api_key, openai_model, openai_timeout
        )
    )
    usage_key = f"{strategy}_usage"

    selected = []
    for term, property_name, bind in selections:
        context = (
            replace(reader, audit=type(reader.audit)()) if reader else None
        )
        extractor = bind(property_name, CLASSES[term], context)
        selected.append((extractor, context))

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
        concurrency=WRITE_CONCURRENCY,
    )

    try:
        crawl_run_id = run_id_for_path(crawl_run_id)
        page_source = source
        page_source_uri = source_uri
        parent_store = source
        discovery_ref = None
        discovery_doc = None
        if is_iso8601_utc(extraction_run_id):
            discovery_run_id = discovery_run_id or latest_discovery_run_id(
                source, catalog_id, crawl_run_id
            )
            if discovery_run_id and is_iso8601_utc(discovery_run_id):
                discovery_ref = stage_run_ref(
                    crawl_run_id, "discover", discovery_run_id
                )
                if source.exists(stage_key(catalog_id, discovery_ref)):
                    discovery_doc = stage_document(
                        source, catalog_id, discovery_ref
                    )
            evidence_uri = (discovery_doc or {}).get("page_source_uri")
            if evidence_uri and not same_store(source_uri, evidence_uri):
                page_source_uri = evidence_uri
                page_source = open_store(
                    evidence_uri,
                    azure_storage_connection_string=resolve_connection(
                        azure_storage_connection_string, evidence_uri
                    ),
                    concurrency=READ_CONCURRENCY,
                )
                run_id = select_cleaning(
                    page_source, catalog_id, crawl_run_id, cleaned_run_id
                )
                if run_id == discovery_doc["input_run_id"]:
                    run_id = discovery_ref
                else:
                    parent_store = page_source
            else:
                run_id = select_extraction_pages(
                    source,
                    catalog_id,
                    crawl_run_id,
                    cleaned_run_id,
                    discovery_run_id,
                )
        else:
            run_id = select_cleaning(
                source, catalog_id, crawl_run_id, cleaned_run_id
            )
        input_doc = stage_document(parent_store, catalog_id, run_id)
        resolved_page_input = (
            input_doc["input_run_id"]
            if input_doc and input_doc["command"] == "discover"
            else run_id
        )
        resolved_cleaned_run_id = (
            resolved_page_input.partition("__")[2] or "raw"
        )
        kind = input_kind(parent_store, catalog_id, run_id)
        if page_source is not source and run_id == discovery_ref:
            page_run_id, _ = page_selection(
                page_source, catalog_id, input_doc["page_source_run_id"]
            )
        else:
            page_run_id, _ = page_selection(page_source, catalog_id, run_id)
        page_doc = stage_document(page_source, catalog_id, page_run_id)
        html_run_id = (page_doc or {}).get("html_source_run_id")
        analysis_representation = (
            kind
            if any(e.uses_saved_representation for e, _ in selected)
            else "html"
        )
        standalone = (
            input_doc is not None and input_doc["command"] == "discover"
        )
        discovery_source_run_id = None
        reuse_original = bool(
            input_doc and input_doc["command"] in {"clean", "markdown", "image"}
        )
        if reuse_original or parent_store is not source:
            discovery_source_run_id = crawl_run_id
            discovery_run_id = discovery_run_id or latest_discovery_run_id(
                source, catalog_id, discovery_source_run_id
            )
            standalone = True
        elif standalone:
            expected = input_doc["discovery_run_id"]
            if discovery_run_id and discovery_run_id != run_id_for_path(
                expected
            ):
                raise StageError(
                    "The supplied discovery run ID does not match --run-id"
                )
            discovery_run_id = run_id_for_path(expected)
            discovery_source_run_id = input_doc.get("reports_run_id")
        else:
            discovery_run_id = discovery_run_id or latest_discovery_run_id(
                source, catalog_id, run_id
            )
        if not discovery_run_id:
            raise StageError(
                f"no discovery run for {catalog_id} {run_id}. Run xtra catalog discover first."
            )
        stage = None
        output_run_id = None
        # Each derived-input extraction command creates one immutable stage.
        # Explicit legacy --extraction-run-id still supports the prior grouping
        # contract only when invoked with the legacy input layout.
        if standalone:
            if not is_iso8601_utc(extraction_run_id):
                raise StageError(
                    "--run-id must be a UTC timestamp for a derived-input extraction."
                )
            stage = reserve_run(
                parent_store,
                target,
                catalog_id,
                run_id,
                "extract",
                "records",
                strategy,
                candidate=extraction_run_id,
                extra={
                    "input_representation": kind,
                    "crawl_cleaned_run_id": resolved_cleaned_run_id,
                    "analysis_representation": analysis_representation,
                    "input_uri": (
                        page_source_uri
                        if parent_store is not source
                        else source_uri
                    ),
                    "output_uri": target_uri,
                    **(
                        {"properties": properties}
                        if all_properties
                        else {"property": prop}
                    ),
                    "class": (
                        selected_classes[0]
                        if len(selected_classes) == 1
                        else selected_classes
                    ),
                    "discovery_run_id": discovery_run_id,
                    **(
                        {"discovery_source_run_id": discovery_source_run_id}
                        if discovery_source_run_id
                        else {}
                    ),
                    **({"model": reader.model} if reader else {}),
                },
            )
            extraction_run_id = stage["stage_run_id"]
            output_run_id = stage["run_id"]
        reports = []
        for extractor, property_reader in selected:
            ctdl_class = extractor.classes[0].term
            if property_reader:
                audit_root = (
                    extraction_run_prefix(
                        catalog_id, output_run_id or run_id, extraction_run_id
                    )
                    + f"/{strategy}"
                )
                property_reader.audit.bind(
                    target,
                    f"{audit_root}/{property_key(ctdl_class)}/{property_key(extractor.prop)}",
                    command="extract",
                    catalog_id=catalog_id,
                    input_run_id=run_id,
                    extraction_run_id=extraction_run_id,
                    property=extractor.prop,
                    ctdl_class=ctdl_class,
                )
            try:
                report = run_extraction(
                    source,
                    target,
                    extractor,
                    catalog_id=catalog_id,
                    run_id=run_id,
                    discovery_run_id=discovery_run_id,
                    extraction_run_id=extraction_run_id,
                    source_uri=page_source_uri,
                    page_source=page_source,
                    target_uri=target_uri,
                    only_golden_sample=only_golden_sample,
                    limit=limit,
                    version=get_version(),
                    representation_kind=kind,
                    output_run_id=output_run_id,
                    discovery_source_run_id=discovery_source_run_id,
                    page_run_id=page_run_id,
                    html_run_id=html_run_id,
                    restrict_to_saved_pages=reuse_original,
                )
            finally:
                audit_summary = (
                    property_reader.audit.finish() if property_reader else None
                )
            if audit_summary is not None:
                report[usage_key] = audit_summary
            reports.append(report)
        if all_properties or len(selected) > 1:
            # Keep separate property reports; aggregate only API usage.
            report = {
                **(
                    {"properties": properties}
                    if all_properties
                    else {"property": prop}
                ),
                "strategy": strategy,
                "property_reports": reports,
                "class": selected_classes,
                "catalog_folder": catalog_id,
                "run_id": run_id,
                "discovery_run_id": discovery_run_id,
                "extraction_run_id": extraction_run_id,
                "summary_keys": [k for r in reports for k in r["summary_keys"]],
                "index_keys": [k for r in reports for k in r["index_keys"]],
                "input_representation": kind,
                "analysis_representation": analysis_representation,
            }
            if discovery_source_run_id:
                report["discovery_source_run_id"] = discovery_source_run_id
            if reader:
                usage_rows = [r[usage_key] for r in reports]
                count_keys = (
                    "calls",
                    "responses_received",
                    "calls_with_usage",
                    "calls_without_usage",
                    "calls_with_estimated_cost",
                    "calls_without_estimated_cost",
                    "input_tokens",
                    "cached_input_tokens",
                    "output_tokens",
                    "reasoning_tokens",
                    "total_tokens",
                    "audit_write_errors",
                )
                audit_summary = {
                    k: sum(r[k] for r in usage_rows) for k in count_keys
                }
                subtotal = sum(
                    (
                        Decimal(str(r["known_cost_subtotal_usd"]))
                        for r in usage_rows
                    ),
                    Decimal(0),
                )
                audit_summary["known_cost_subtotal_usd"] = float(subtotal)
                audit_summary["estimated_total_cost_usd"] = (
                    float(subtotal)
                    if not audit_summary["calls_without_estimated_cost"]
                    else None
                )
                audit_summary["property_summary_keys"] = [
                    r["summary_key"] for r in usage_rows
                ]
                report[usage_key] = audit_summary
        report["crawl_cleaned_run_id"] = resolved_cleaned_run_id
        if stage:
            finish_run(
                target,
                stage,
                output_prefix=run_prefix(catalog_id, stage["run_id"]),
                whole_run=stage["whole_run"]
                and not only_golden_sample
                and limit is None,
                extraction_run_id=extraction_run_id,
                extraction_prefix=extraction_run_prefix(
                    catalog_id, output_run_id, extraction_run_id
                ),
                summary_keys=report["summary_keys"],
                index_keys=report["index_keys"],
                evidence_run_id=page_run_id,
                evidence_uri=page_source_uri,
                **(
                    {usage_key: audit_summary}
                    if audit_summary is not None
                    else {}
                ),
            )
            report["input_run_id"] = run_id
            report["output_run_id"] = stage["run_id"]
            report["output_prefix"] = run_prefix(catalog_id, stage["run_id"])
    except (
        ExtractionError,
        OpenAIError,
        ClaudeError,
        CleaningError,
        StageError,
        FileNotFoundError,
    ) as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "property",
                    "properties",
                    "property_reports",
                    "strategy",
                    "class",
                    "catalog_folder",
                    "run_id",
                    "discovery_run_id",
                    "crawl_cleaned_run_id",
                    "discovery_source_run_id",
                    "extraction_run_id",
                    "pages_read",
                    "occurrences",
                    "found",
                    "not_found",
                    "resources_written",
                    "no_resource_id",
                    "repeated_resource_ids",
                    "by_strategy",
                    "not_found_by_reason",
                    "summary_keys",
                    "index_keys",
                    "input_representation",
                    "analysis_representation",
                    "input_run_id",
                    "output_run_id",
                    "output_prefix",
                    "openai_usage",
                    "claude_usage",
                )
                if key in report
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
