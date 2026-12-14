"""xtra catalog extract

  xtra catalog extract ceterms:name --catalog-id ID --run-id TS
  xtra catalog extract ceterms:description --class ceterms:LearningProgram \
    --catalog-id ID --run-id TS

Extracts one CTDL property from every page discovery gave one of its
classes to, and writes one file per resource under extractions/, beside
records/. One command for every property: the property picks the
extractor, and each extractor is one file in its vocabulary's folder, named
the way CE's split schema names its files (Schema-Development,
Split/properties/ceterms_name.jsonld). The output is named the same way:

  ceterms:name -> implementations/extract/ceterms/ceterms_name.py
               -> extractions/{extraction_run_id}/ceterms_Course/
                  ceterms_name/{resource_id}.json

ceterms/ holds properties in the ceterms vocabulary
(https://credreg.net/ctdl/terms/), ceasn/ those in ceasn
(https://credreg.net/ctdlasn/terms); ceasn/ is empty for now, a place
held to show the layout.

The file declares PROPERTY, CLASS (the classes it is read from) and read.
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
from types import ModuleType

import click

from common.keys import property_key
from common.object_store import open_store
from implementations.discover import latest_discovery_run_id
from implementations.extract_course import COURSE
from implementations.extract_learning_program import LEARNING_PROGRAM
from implementations.extract_run import (
    READ_CONCURRENCY,
    WRITE_CONCURRENCY,
    CtdlClass,
    ExtractionError,
    Extractor,
    run_extraction,
)
from xtra.click import (
    POSITIVE_INT,
    env_option,
    new_run_folder_name,
    non_empty_string,
    resolve_connection,
    resolve_uri,
    source_uri_option,
    storage_connection_options,
    target_uri_option,
)
from xtra.version import get_version

logger = logging.getLogger(__name__)

PROPERTY_RE = re.compile(r"[a-z][a-z0-9]*:[A-Za-z][A-Za-z0-9]*")
PROPERTY_PATH_RE = re.compile(
    rf"{PROPERTY_RE.pattern}(?:\s*>\s*{PROPERTY_RE.pattern})*"
)


# Where the extractors are: one folder per prefix, one file per property.
EXTRACTORS_PACKAGE = "implementations.extract"

# Every class a property can name in its CLASS tuple.
CLASSES: dict[str, CtdlClass] = {c.term: c for c in (COURSE, LEARNING_PROGRAM)}


class RegistryError(Exception):
    """An extractor module breaks the naming or shape the registry needs."""


def extractors(
    package: str = EXTRACTORS_PACKAGE, classes: dict[str, CtdlClass] = CLASSES
) -> dict[str, Extractor]:
    """Every property with an extractor, from the file tree.

    Each subpackage is a vocabulary, named for its prefix (ceterms). Each
    module in it is a property and declares PROPERTY, CLASS and read. A
    file has to be named for the property it declares (ceterms_name), so
    the tree and the properties can't drift, and nothing nests deeper than
    the vocabulary.
    """
    root = importlib.import_module(package)
    found: dict[str, Extractor] = {}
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
            found[prop] = Extractor(
                prop=prop,
                classes=_classes(module, classes),
                read=_required(module, "read"),
            )
    return dict(sorted(found.items()))


def _classes(
    module: ModuleType, classes: dict[str, CtdlClass]
) -> tuple[CtdlClass, ...]:
    declared = _required(module, "CLASS")
    if (
        not isinstance(declared, tuple)
        or not declared
        or not all(isinstance(term, str) for term in declared)
    ):
        raise RegistryError(
            f"{module.__name__}.CLASS = {declared!r} is not a tuple of "
            "CTDL classes"
        )
    unknown = [term for term in declared if term not in classes]
    if unknown:
        raise RegistryError(
            f"{module.__name__}.CLASS names {', '.join(unknown)}. "
            f"Classes: {', '.join(sorted(classes))}"
        )
    return tuple(classes[term] for term in declared)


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


def _available(registry: dict[str, Extractor]) -> list[tuple[str, str]]:
    """One row per property, for click to lay out without rewrapping."""
    return [
        (prop, f"(class: {', '.join(c.term for c in e.classes)})")
        for prop, e in registry.items()
    ]


def choose_extractor(registry: dict[str, Extractor], prop: str) -> Extractor:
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


def choose_classes(extractor: Extractor, terms: tuple[str, ...]) -> Extractor:
    """The extractor narrowed to the classes named, in the order the
    property declares them; every class it declares when none is named.
    A UsageError for a class the property isn't read from."""
    if not terms:
        return extractor
    declared = [c.term for c in extractor.classes]
    unknown = [term for term in dict.fromkeys(terms) if term not in declared]
    if unknown:
        raise click.UsageError(
            f"{extractor.prop} is not read from {', '.join(unknown)}. "
            f"Classes: {', '.join(declared)}"
        )
    return replace(
        extractor,
        classes=tuple(c for c in extractor.classes if c.term in terms),
    )


class _ExtractionCommand(click.Command):
    """Lists the extractors under the help, read when help is asked."""

    def format_epilog(self, ctx, formatter) -> None:
        super().format_epilog(ctx, formatter)
        with formatter.section("Extractors"):
            formatter.write_dl(_available(extractors()))


@click.command(name="extract", cls=_ExtractionCommand)
@click.argument("prop", metavar="PROPERTY")
@env_option()
@source_uri_option()
@target_uri_option()
@click.option("--catalog-id", required=True, callback=non_empty_string)
@click.option(
    "--run-id",
    required=True,
    callback=non_empty_string,
    help="Crawl run id from catalog crawl.",
)
@click.option(
    "--discovery-run-id",
    default=None,
    help="Which discovery run to read. Default: the newest one.",
)
@click.option(
    "--extraction-run-id",
    callback=new_run_folder_name,
    help=(
        "The extraction run to write into, so several properties can share "
        "one. Default: a new run, named for when it started."
    ),
)
@click.option(
    "--class",
    "class_terms",
    metavar="CLASS",
    multiple=True,
    help=(
        "Extract only this class, e.g. ceterms:LearningProgram. Repeat it to "
        "extract several. Default: every class the property declares."
    ),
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
@storage_connection_options()
def main(
    prop: str,
    env_name: str | None,
    source_uri: str | None,
    target_uri: str | None,
    catalog_id: str,
    run_id: str,
    discovery_run_id: str | None,
    extraction_run_id: str,
    class_terms: tuple[str, ...],
    only_golden_sample: bool,
    limit: int | None,
    azure_storage_connection_string: str | None,
) -> None:
    """Extract one CTDL PROPERTY into extractions/.

    PROPERTY is a CTDL property: ceterms:name. For each class it declares,
    or each --class named, reads the pages of the class and each resource
    on them (a page of course blocks has one per block). The files go under
    the extraction run: extractions/<extraction run id>/<class key>/
    <property key>/{resource_id}.json. Extracting into a run that already
    has the property overwrites its files and deletes none. The class says
    how a resource is identified: a course by its catalog and code,
    catalog-example-edu_ABA610. A resource with no id is not written, only
    counted; a repeated id gets -2, -3. A value not found is written,
    marked absent. Once every file is written, _index.jsonl lists them
    with the saved page each was read from, and _summary.json holds the
    counts.
    """
    try:
        registry = extractors()
    except RegistryError as exc:
        raise click.ClickException(str(exc)) from exc
    extractor = choose_classes(choose_extractor(registry, prop), class_terms)

    source_uri = resolve_uri(source_uri, env_name=env_name, flag="--source-uri")
    target_uri = resolve_uri(target_uri, env_name=env_name, flag="--target-uri")
    azure_storage_connection_string = resolve_connection(
        azure_storage_connection_string, env_name=env_name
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

    discovery_run_id = discovery_run_id or latest_discovery_run_id(
        source, catalog_id, run_id
    )
    if not discovery_run_id:
        raise click.ClickException(
            f"no discovery run for {catalog_id} {run_id}. "
            "Run xtra catalog discover first."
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
            source_uri=source_uri,
            target_uri=target_uri,
            only_golden_sample=only_golden_sample,
            limit=limit,
            version=get_version(),
        )
    except ExtractionError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "property",
                    "class",
                    "catalog_folder",
                    "run_id",
                    "discovery_run_id",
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
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
