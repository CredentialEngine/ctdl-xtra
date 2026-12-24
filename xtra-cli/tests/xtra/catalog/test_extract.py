from __future__ import annotations

import json
import re
from pathlib import Path

import click
import pytest
from click.testing import CliRunner
from discovery_doubles import seed_crawl_page
from extract_doubles import (
    COURSE_FIXTURES,
    PROGRAM_FIXTURES,
    fixture_html,
    fixture_url,
)

from common.clock import is_iso8601_utc, run_id_for_path
from common.keys import (
    baseline_record_key,
    extract_resource_key,
    extraction_index_key,
    extraction_score_key,
    extraction_summary_key,
    extractions_root,
    page_html_key,
    page_stem,
    records_prefix,
)
from common.object_store import open_store
from xtra.catalog.extract import (
    CLASSES,
    PROPERTY_PATH_RE,
    RegistryError,
    choose_classes,
    choose_extractor,
    extractors,
    property_filters,
    property_registry,
    supported_properties,
)
from xtra.cli import cli

FOLDER = "catalog-example-edu"
RUN = "2026-09-17T14:20:01Z"
NAME = "ceterms:name"
CODED_NOTATION = "ceterms:codedNotation"
DESCRIPTION = "ceterms:description"
COURSE = "ceterms:Course"
LEARNING_PROGRAM = "ceterms:LearningProgram"

# --- the registry ------------------------------------------------------------


def test_the_registry_finds_the_name_extractor() -> None:
    extractor = extractors()[NAME]
    assert [c.term for c in extractor.classes] == [COURSE]
    assert extractor.classes[0].page_label == "Course"


def test_every_registered_property_is_a_ctdl_property() -> None:
    for prop in extractors():
        assert PROPERTY_PATH_RE.fullmatch(prop)


def test_every_class_is_keyed_by_its_own_term() -> None:
    for term, ctdl_class in CLASSES.items():
        assert ctdl_class.term == term


READS = "def bind(prop, ctdl_class, context):\n    return None\n"
DECLARATION = "READERS = {'ceterms:Course': {'naive': bind}}\n"
COURSE_NAME = f"PROPERTY = 'ceterms:name'\n{READS}{DECLARATION}"


def _package(root: Path, name: str, files: dict[str, str]) -> None:
    """A throwaway extractor tree: {"ceterms/ceterms_name.py": body}."""
    (root / name).mkdir()
    (root / name / "__init__.py").write_text("")
    for relative, body in files.items():
        path = root / name / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        folder = path.parent
        while folder != root / name:
            (folder / "__init__.py").touch()
            folder = folder.parent
        path.write_text(body)


def _registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, files
) -> dict:
    _package(tmp_path, name, files)
    monkeypatch.syspath_prepend(str(tmp_path))
    return property_registry(name)


def test_a_property_file_lives_in_its_vocabulary_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = _registry(
        tmp_path,
        monkeypatch,
        "vocabularies",
        {"ceterms/ceterms_name.py": COURSE_NAME},
    )
    assert list(registry) == ["ceterms:name"]


def test_a_file_has_to_be_named_for_the_property_it_declares(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="named ceterms_name"):
        _registry(
            tmp_path,
            monkeypatch,
            "misnamed_extractors",
            {"ceterms/name.py": COURSE_NAME},
        )


def test_a_file_has_to_be_in_the_folder_of_its_prefix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="belongs in ceterms/"):
        _registry(
            tmp_path,
            monkeypatch,
            "wrong_vocabulary",
            {"schema/ceterms_name.py": COURSE_NAME},
        )


def test_a_property_file_outside_a_vocabulary_folder_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="outside a vocabulary folder"):
        _registry(
            tmp_path,
            monkeypatch,
            "loose",
            {"ceterms_name.py": COURSE_NAME},
        )


def test_nothing_nests_deeper_than_the_vocabulary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="nothing deeper"):
        _registry(
            tmp_path,
            monkeypatch,
            "nested",
            {"ceterms/ceterms_Course/ceterms_name.py": COURSE_NAME},
        )


def test_a_property_file_has_to_declare_its_property(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="declares no PROPERTY"):
        _registry(
            tmp_path,
            monkeypatch,
            "undeclared",
            {"ceterms/ceterms_name.py": READS},
        )


def test_a_declared_property_has_to_be_a_ctdl_property(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="is not a CTDL property"):
        _registry(
            tmp_path,
            monkeypatch,
            "not_a_property",
            {"ceterms/ceterms_name.py": f"PROPERTY = 'name'\n{READS}"},
        )


def test_a_property_file_has_to_declare_its_class(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(RegistryError, match="declares no READERS"):
        _registry(
            tmp_path,
            monkeypatch,
            "no_class",
            {"ceterms/ceterms_name.py": f"PROPERTY = 'ceterms:name'\n{READS}"},
        )


@pytest.mark.parametrize(
    ("declared", "message"),
    [
        ("'ceterms:Course'", "must map classes to strategy readers"),
        ("{}", "must map classes to strategy readers"),
        (
            "{'ceterms:Nope': {'naive': bind}}",
            "names unknown class ceterms:Nope",
        ),
        ("{'ceterms:Course': {}}", "must map strategies to reader factories"),
        (
            "{'ceterms:Course': {'naive': 3}}",
            "must map strategies to reader factories",
        ),
    ],
)
def test_readers_map_known_classes_to_strategy_factories(
    tmp_path, monkeypatch, declared, message
):
    body = f"PROPERTY = 'ceterms:name'\n{READS}READERS = {declared}\n"
    with pytest.raises(RegistryError, match=message):
        _registry(
            tmp_path,
            monkeypatch,
            f"class_{abs(hash(declared))}",
            {"ceterms/ceterms_name.py": body},
        )


def test_a_property_path_is_named_with_double_underscores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = _registry(
        tmp_path,
        monkeypatch,
        "paths",
        {
            "ceterms/ceterms_creditValue__schema_value.py": (
                "PROPERTY = 'ceterms:creditValue.schema:value'\n"
                f"{READS}{DECLARATION}"
            )
        },
    )
    assert list(registry) == ["ceterms:creditValue.schema:value"]


# --- choosing from the command line ----------------------------------------


def test_a_registered_property_is_chosen() -> None:
    assert choose_extractor(extractors(), NAME).prop == NAME


@pytest.mark.parametrize(
    ("prop", "message"),
    [
        ("name", "is not a CTDL property"),
        (
            "ceterms:nope",
            (
                "Properties: ceterms:codedNotation, "
                "ceterms:creditValue.ceterms:creditUnitType, ceterms:creditValue.schema:maxValue, "
                "ceterms:creditValue.schema:minValue, ceterms:creditValue.schema:value, "
                "ceterms:description, ceterms:identifier, "
                "ceterms:inCatalog, ceterms:inLanguage, ceterms:lifeCycleStatusType, ceterms:name"
            ),
        ),
    ],
)
def test_an_unknown_property_names_what_there_is(
    prop: str, message: str
) -> None:
    with pytest.raises(click.UsageError, match=message):
        choose_extractor(extractors(), prop)


def test_single_property_without_class_selects_all_supported_classes():
    pairs = choose_classes(property_registry(), (), "naive", DESCRIPTION)
    assert [(term, prop) for term, prop, _ in pairs] == [
        (COURSE, DESCRIPTION),
        (LEARNING_PROGRAM, DESCRIPTION),
    ]


@pytest.mark.parametrize("strategy", ["naive", "openai", "claude"])
def test_no_filters_select_every_registered_pair(strategy):
    registry = property_registry()
    pairs = choose_classes(registry, (), strategy)
    assert {(term, prop) for term, prop, _ in pairs} == {
        (term, prop)
        for prop, classes in registry.items()
        for term, strategies in classes.items()
        if strategy in strategies
    }


def test_multiple_class_and_property_filters_select_supported_pairs():
    pairs = choose_classes(
        property_registry(),
        (COURSE, LEARNING_PROGRAM),
        "naive",
        (NAME, CODED_NOTATION, DESCRIPTION),
    )
    assert {(term, prop) for term, prop, _ in pairs} == {
        (COURSE, NAME),
        (COURSE, CODED_NOTATION),
        (COURSE, DESCRIPTION),
        (LEARNING_PROGRAM, NAME),
        (LEARNING_PROGRAM, DESCRIPTION),
    }


def test_property_filter_parses_repeated_and_comma_separated_options():
    assert property_filters(None, (NAME + "," + DESCRIPTION, NAME)) == (
        NAME,
        DESCRIPTION,
    )
    with pytest.raises(click.UsageError, match="not both"):
        property_filters(NAME, (DESCRIPTION,))


@pytest.mark.parametrize("term", [COURSE, LEARNING_PROGRAM])
def test_a_class_narrows_the_run_to_it(term):
    pairs = choose_classes(property_registry(), (term,), "naive", DESCRIPTION)
    assert [(cls, prop) for cls, prop, _ in pairs] == [(term, DESCRIPTION)]


def test_repeated_class_options_are_deduplicated():
    pairs = choose_classes(
        property_registry(),
        (LEARNING_PROGRAM, COURSE, COURSE),
        "naive",
        DESCRIPTION,
    )
    assert [(term, prop) for term, prop, _ in pairs] == [
        (LEARNING_PROGRAM, DESCRIPTION),
        (COURSE, DESCRIPTION),
    ]


def test_unsupported_property_class_pair_is_rejected():
    with pytest.raises(click.UsageError, match="does not support --with-naive"):
        choose_classes(
            property_registry(), (LEARNING_PROGRAM,), "naive", CODED_NOTATION
        )


def test_help_lists_the_extractors_with_their_class() -> None:
    result = CliRunner().invoke(cli, ["catalog", "extract", "--help"])
    assert result.exit_code == 0
    assert "[OPTIONS] [PROPERTY]" in result.output
    assert "--with-naive" in result.output
    assert "--with-claude" in result.output
    assert "--properties" in result.output
    assert "--with-deterministic" not in result.output
    assert "Additional OpenAI-only extractors" not in result.output
    assert "ceterms:requires" in result.output
    assert "ceterms:LearningProgram" in result.output
    assert "ceasn:competencyText" in result.output
    assert "strategies: naive, openai, claude" in " ".join(
        result.output.split()
    )


def test_registry_selects_properties_by_class_and_strategy():
    registry = property_registry()
    naive = supported_properties(registry, "ceterms:Course", "naive")
    openai = supported_properties(registry, "ceterms:Course", "openai")
    assert len(naive) == 11
    assert set(openai) == set(naive) | {"ceterms:requires"}
    assert set(
        supported_properties(registry, "ceterms:Credential", "openai")
    ) == {
        "ceterms:name",
        "ceterms:description",
        "ceterms:inLanguage",
        "ceterms:inCatalog",
    }
    assert not supported_properties(registry, "ceterms:Credential", "naive")
    program_naive = supported_properties(registry, LEARNING_PROGRAM, "naive")
    assert set(program_naive) == {
        NAME,
        DESCRIPTION,
        "ceterms:identifier",
        "ceterms:creditValue.schema:value",
        "ceterms:creditValue.schema:minValue",
        "ceterms:creditValue.schema:maxValue",
        "ceterms:creditValue.ceterms:creditUnitType",
        "ceterms:inCatalog",
        "ceterms:inLanguage",
        "ceterms:lifeCycleStatusType",
    }
    program_llm = (set(program_naive) - {"ceterms:lifeCycleStatusType"}) | {
        CODED_NOTATION
    }
    assert set(supported_properties(registry, LEARNING_PROGRAM, "openai")) == (
        program_llm
    )
    assert set(supported_properties(registry, LEARNING_PROGRAM, "claude")) == (
        program_llm
    )


def test_removed_deterministic_strategy_is_not_an_alias():
    result = CliRunner().invoke(
        cli, ["catalog", "extract", "--with-deterministic"]
    )
    assert result.exit_code == 2
    assert "No such option" in result.output
    assert "--with-deterministic" in result.output


def test_unsupported_property_strategy_is_reported_before_storage():
    result = CliRunner().invoke(
        cli,
        [
            "catalog",
            "extract",
            "ceterms:requires",
            "--with-naive",
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            RUN,
        ],
    )
    assert result.exit_code == 2
    assert "does not support --with-naive" in result.output


# --- end to end --------------------------------------------------------------


def _stem(name: str) -> str:
    return page_stem(fixture_url(name))


def _seed(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    for path in sorted(COURSE_FIXTURES.glob("*.html")):
        url = fixture_url(path.stem)
        seed_crawl_page(
            store, FOLDER, RUN, page_stem(url), fixture_html(path.stem), url
        )


def _invoke(tmp_path: Path, *args: str):
    return CliRunner().invoke(
        cli,
        [
            "catalog",
            *args,
            "--source-uri",
            str(tmp_path),
            "--target-uri",
            str(tmp_path),
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            RUN,
        ],
    )


def _extract_names(tmp_path: Path):
    return _invoke(tmp_path, "extract", NAME, "--class", COURSE)


@pytest.fixture
def discovered(tmp_path: Path) -> Path:
    _seed(tmp_path)
    assert _invoke(tmp_path, "discover").exit_code == 0
    return tmp_path


def _run_ids(tmp_path: Path) -> list[str]:
    return open_store(str(tmp_path)).list_folders(extractions_root(FOLDER, RUN))


def _written(tmp_path: Path, code: str, run_id: str | None = None) -> dict:
    return open_store(str(tmp_path)).get_json(
        extract_resource_key(
            FOLDER,
            RUN,
            run_id or _run_ids(tmp_path)[-1],
            COURSE,
            NAME,
            f"{FOLDER}_{code}",
        )
    )


def test_every_course_on_a_page_gets_its_name(discovered: Path) -> None:
    result = _extract_names(discovered)
    assert result.exit_code == 0, result.output
    assert _written(discovered, "PHAR191") == {
        "type": "ceterms:Course",
        "resource_id": f"{FOLDER}_PHAR191",
        "ctdl_property": "ceterms:name",
        "value": "First-Year Seminar",
        "raw_text": _written(discovered, "PHAR191")["raw_text"],
        "catalog_id": FOLDER,
        "source_url": fixture_url("courseleaf-courseblocks"),
        "source_html": str(
            discovered.absolute()
            / page_html_key(FOLDER, RUN, _stem("courseleaf-courseblocks"))
        ),
        "retrieved_at": _written(discovered, "PHAR191")["retrieved_at"],
        "notes": _written(discovered, "PHAR191")["notes"],
    }
    assert _written(discovered, "PHAR199")["value"] == (
        "Orientation to Pharmacy 1-2 Hr"
    )


def test_each_extraction_gets_a_run_folder_named_for_when_it_started(
    discovered: Path,
) -> None:
    _extract_names(discovered)
    (run_id,) = _run_ids(discovered)
    assert is_iso8601_utc(run_id)
    assert extract_resource_key(
        FOLDER, RUN, run_id, COURSE, NAME, "x"
    ).endswith(f"/extractions/{run_id}/ceterms_Course/ceterms_name/x.json")


def test_a_passed_extraction_run_id_names_the_run(discovered: Path) -> None:
    result = _invoke(
        discovered, "extract", NAME, "--class", COURSE, "--run-id", "trial-1"
    )
    assert result.exit_code == 0, result.output
    assert _run_ids(discovered) == ["trial-1"]
    assert json.loads(result.stdout)["extraction_run_id"] == "trial-1"
    assert _written(discovered, "PHAR191", "trial-1")["value"] == (
        "First-Year Seminar"
    )


def test_a_passed_timestamp_gets_the_hyphen_form(discovered: Path) -> None:
    result = _invoke(
        discovered,
        "extract",
        NAME,
        "--class",
        COURSE,
        "--run-id",
        "2026-12-01T09:00:00Z",
    )
    assert result.exit_code == 0, result.output
    assert _run_ids(discovered) == ["2026-12-01T09-00-00Z"]


@pytest.mark.parametrize("run_id", ["a/b", "", "-x", "a b"])
def test_an_extraction_run_id_that_cannot_name_a_folder_is_refused(
    discovered: Path, run_id: str
) -> None:
    result = _invoke(discovered, "extract", NAME, "--run-id", run_id)
    assert result.exit_code == 2
    assert "can't name a folder" in result.output
    assert _run_ids(discovered) == []


def test_stdout_is_one_json_summary(discovered: Path) -> None:
    result = _invoke(discovered, "extract", NAME, "--class", COURSE)
    summary = json.loads(result.stdout)
    assert summary["property"] == "ceterms:name"
    assert summary["class"] == ["ceterms:Course"]
    assert summary["not_found_by_reason"] == {"empty_title": 1}
    assert summary["no_resource_id"] == 0
    (run_id,) = _run_ids(discovered)
    assert summary["extraction_run_id"] == run_id_for_path(run_id)
    assert summary["summary_keys"] == [
        extraction_summary_key(FOLDER, RUN, run_id, COURSE, NAME)
    ]
    assert summary["index_keys"] == [
        extraction_index_key(FOLDER, RUN, run_id, COURSE, NAME)
    ]
    assert "report_key" not in summary
    assert "files_cleared" not in summary


@pytest.mark.parametrize(
    ("term", "other"), [(COURSE, LEARNING_PROGRAM), (LEARNING_PROGRAM, COURSE)]
)
def test_the_class_option_extracts_only_that_class(
    discovered: Path, term: str, other: str
) -> None:
    result = _invoke(discovered, "extract", DESCRIPTION, "--class", term)
    assert result.exit_code == 0, result.output
    summary = json.loads(result.stdout)
    (run_id,) = _run_ids(discovered)
    assert summary["class"] == [term]
    assert summary["summary_keys"] == [
        extraction_summary_key(FOLDER, RUN, run_id, term, DESCRIPTION)
    ]
    store = open_store(str(discovered))
    assert store.exists(
        extraction_summary_key(FOLDER, RUN, run_id, term, DESCRIPTION)
    )
    assert not store.exists(
        extraction_summary_key(FOLDER, RUN, run_id, other, DESCRIPTION)
    )


def test_repeated_class_options_extract_both_classes(discovered: Path) -> None:
    result = _invoke(
        discovered,
        "extract",
        DESCRIPTION,
        "--class",
        COURSE,
        "--class",
        LEARNING_PROGRAM,
    )
    assert result.exit_code == 0, result.output
    summary = json.loads(result.stdout)
    assert summary["class"] == [COURSE, LEARNING_PROGRAM]
    assert len(summary["summary_keys"]) == 2


def test_a_class_the_property_is_not_read_from_is_a_usage_error(
    discovered: Path,
) -> None:
    result = _invoke(
        discovered, "extract", CODED_NOTATION, "--class", LEARNING_PROGRAM
    )
    assert result.exit_code == 2
    assert (
        "does not support --with-naive for ceterms:LearningProgram"
        in result.output
    )
    assert _run_ids(discovered) == []


def test_the_report_counts_by_strategy_class_and_platform(
    discovered: Path,
) -> None:
    _extract_names(discovered)
    (run_id,) = _run_ids(discovered)
    report = open_store(str(discovered)).get_json(
        extraction_summary_key(FOLDER, RUN, run_id, COURSE, NAME)
    )
    assert report["found"] + report["not_found"] == report["resources_written"]
    assert (
        report["resources_written"] + report["no_resource_id"]
        == report["occurrences"]
    )
    # Every course is read by its platform's title element, except the
    # training portal's page, which the platform's markup doesn't cover.
    assert report["by_strategy"] == {
        "profile_title": report["found"] - 1,
        "title_class": 1,
    }
    assert {"courseleaf", "curriqunet", "elumen"} <= set(report["by_platform"])


def test_a_course_with_no_title_is_written_absent(discovered: Path) -> None:
    _extract_names(discovered)
    written = _written(discovered, "LAW793")
    assert written["value"] is None
    assert "reason=empty_title" in written["notes"]


def test_running_again_writes_the_same_files(discovered: Path) -> None:
    _extract_names(discovered)
    first = _written(discovered, "PSYCC1000")
    _extract_names(discovered)
    assert _written(discovered, "PSYCC1000") == first


def test_nothing_is_written_to_records(discovered: Path) -> None:
    _extract_names(discovered)
    store = open_store(str(discovered))
    assert list(store.list_keys(records_prefix(FOLDER, RUN))) == []


def _baseline_names(names: list[str], url: str) -> list[dict]:
    return [
        {
            "fields": [
                {"ctdl_property": "ceterms:name", "value": n, "source_url": url}
            ]
        }
        for n in names
    ]


def test_scoring_reads_the_extraction_report(
    discovered: Path, tmp_path_factory
) -> None:
    """Pages of one course and of several, paired in page order."""
    _extract_names(discovered)
    baseline = tmp_path_factory.mktemp("baseline") / "golden"
    store = open_store(str(baseline))
    store.put_json(
        baseline_record_key(FOLDER, RUN, _stem("elumen-course")),
        _baseline_names(
            ["Introduction to Administration of Justice"],
            fixture_url("elumen-course"),
        ),
    )
    store.put_json(
        baseline_record_key(FOLDER, RUN, _stem("courseleaf-courseblocks")),
        _baseline_names(
            ["First-Year Seminar", "Orientation to Pharmacy 1-2 Hr"],
            fixture_url("courseleaf-courseblocks"),
        ),
    )
    result = CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--run-id",
            "s1",
            "--source-uri",
            str(discovered),
            "--target-uri",
            str(discovered),
            "--baseline-uri",
            str(baseline),
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            RUN,
        ],
    )
    assert result.exit_code == 0, result.output
    (run_id,) = _run_ids(discovered)
    score = open_store(str(discovered)).get_json(
        extraction_score_key(
            FOLDER, RUN, run_id, "s1", "ceterms:Course", NAME, "golden"
        )
    )
    assert score["exact"]["by_property"]["ceterms:name"]["match"] == 3
    assert score["exact"]["by_property"]["ceterms:name"]["mismatch"] == 0
    assert score["partial"] is None


def test_without_discovery_it_says_to_run_discover_first(
    tmp_path: Path,
) -> None:
    result = _extract_names(tmp_path)
    assert result.exit_code != 0
    assert "Run xtra catalog discover first" in result.output


# --- nothing fitted to one catalog -------------------------------------------

SRC = Path(__file__).resolve().parents[3] / "src"
EXTRACTION_CODE = [
    SRC / "implementations" / "extract_run.py",
    SRC / "implementations" / "extract_course.py",
    SRC / "implementations" / "extract_learning_program.py",
    SRC / "implementations" / "extract_platform.py",
    SRC / "xtra" / "catalog" / "extract.py",
    *sorted((SRC / "implementations" / "extract").rglob("*.py")),
]


def test_no_extraction_code_names_a_catalog_it_was_tested_on() -> None:
    """The fixtures come from real catalogs; the code must not know them."""
    hosts = {
        fixture_url(path.stem, folder).split("/")[2]
        for folder in (COURSE_FIXTURES, PROGRAM_FIXTURES)
        for path in folder.glob("*.html")
    }
    # Words of an address that name no college: the vendors that host
    # catalogs (a platform may be named in the code) and the generic parts.
    generic = {
        "catalog",
        "training",
        "www",
        "edu",
        "com",
        "elumenapp",
        "curriqunet",
        "curricunet",
        "courseleaf",
    }
    words = (
        hosts
        | {label for host in hosts for label in host.split(".")[:-1]} - generic
    )
    for path in EXTRACTION_CODE:
        text = path.read_text(encoding="utf-8").lower()
        named = sorted(
            word
            for word in words
            if re.search(rf"\b{re.escape(word.lower())}\b", text)
        )
        assert named == [], f"{path.name} names {named}"


@pytest.mark.parametrize("strategy", ["naive", "openai"])
def test_class_wide_learning_program(tmp_path, monkeypatch, strategy):
    from implementations.openai_llm import OpenAIReader

    calls = []

    def complete(self, task, data, schema, **kwargs):
        calls.append(data["property"])
        return {"value": None, "evidence": None}

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    store = open_store(str(tmp_path))
    name = "acalog-program-overview"
    url = fixture_url(name, PROGRAM_FIXTURES)
    seed_crawl_page(
        store,
        FOLDER,
        RUN,
        page_stem(url),
        fixture_html(name, PROGRAM_FIXTURES),
        url,
    )
    course = "elumen-course"
    course_url = fixture_url(course)
    seed_crawl_page(
        store,
        FOLDER,
        RUN,
        page_stem(course_url),
        fixture_html(course),
        course_url,
    )
    discovery = _invoke(tmp_path, "discover")
    assert discovery.exit_code == 0, discovery.output
    options = (
        ["--with-naive"]
        if strategy == "naive"
        else ["--with-openai", "--openai-api-key", "test-key"]
    )
    result = _invoke(tmp_path, "extract", "--class", LEARNING_PROGRAM, *options)
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert report["class"] == [LEARNING_PROGRAM]
    assert report["properties"] == list(
        supported_properties(property_registry(), LEARNING_PROGRAM, strategy)
    )
    assert all(
        row["resources_written"] == 1 for row in report["property_reports"]
    )
    assert len(report["summary_keys"]) == len(report["properties"])
    if strategy == "openai":
        assert set(calls) == set(report["properties"])
        assert len(calls) == len(report["properties"])
    else:
        assert calls == []
    resource_ids = set()
    for key in report["index_keys"]:
        rows = [json.loads(line) for line in store.get_bytes(key).splitlines()]
        assert len(rows) == 1
        resource_ids.add(Path(rows[0]["resource"]).stem)
    assert len(resource_ids) == 1


def test_cli_multiple_classes_and_properties(discovered: Path):
    result = _invoke(
        discovered,
        "extract",
        "--class",
        COURSE,
        "--class",
        LEARNING_PROGRAM,
        "--properties",
        NAME + "," + DESCRIPTION,
        "--properties",
        CODED_NOTATION,
    )
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert set(report["properties"]) == {NAME, DESCRIPTION, CODED_NOTATION}
    assert {
        (row["class"][0], row["property"]) for row in report["property_reports"]
    } == {
        (COURSE, NAME),
        (COURSE, DESCRIPTION),
        (COURSE, CODED_NOTATION),
        (LEARNING_PROGRAM, NAME),
        (LEARNING_PROGRAM, DESCRIPTION),
    }
    assert len(report["summary_keys"]) == 5
    assert len(_run_ids(discovered)) == 1
