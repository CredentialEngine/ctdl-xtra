from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest
from transform_inputs import (
    ACCT20003_DESCRIPTION,
    CATALOG,
    EXTRACTION,
    OWNER,
    RUN,
    TERM,
    page,
    write_extraction,
)

from common.keys import (
    extract_resource_key,
    transform_class_prefix,
    transform_run_prefix,
)
from common.object_store import open_store
from implementations import transform_course
from implementations.transform_course import Options
from implementations.transform_run import (
    SUMMARY_SCHEMA,
    Course,
    TransformError,
    TransformRun,
    bulk_upload_csv,
    group_courses,
    run_transform,
)

OPTIONS = Options(owned_by=OWNER)


def _run(transform_run_id: str = "t1", **kwargs) -> TransformRun:
    return TransformRun(
        catalog_id=CATALOG,
        crawl_run_id=RUN,
        extraction_run_id=EXTRACTION,
        transform_run_id=transform_run_id,
        term=TERM,
        **kwargs,
    )


def _class_folder(target: Path, transform_run_id: str = "t1") -> Path:
    return target / transform_class_prefix(CATALOG, RUN, transform_run_id, TERM)


def _rows(target: Path) -> list[dict[str, str]]:
    text = (_class_folder(target) / "ceterms_Course.csv").read_text(
        encoding="utf-8"
    )
    return list(csv.DictReader(io.StringIO(text)))


def _rows_of(target: Path, identifier: str) -> list[dict[str, str]]:
    return [r for r in _rows(target) if r["External Identifier"] == identifier]


def _manifest(target: Path) -> dict:
    path = target / transform_run_prefix(CATALOG, RUN, "t1") / "_manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def source(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("source")
    write_extraction(open_store(str(folder)))
    return folder


@pytest.fixture(scope="module")
def written(source, tmp_path_factory) -> tuple[Path, dict]:
    target = tmp_path_factory.mktemp("target")
    report = run_transform(
        open_store(str(source)),
        open_store(str(target)),
        _run(),
        OPTIONS,
        version="test",
    )
    return target, report


def test_a_course_is_a_template_row_as_extracted(written) -> None:
    target, _ = written
    assert _rows_of(target, "ACCT20003") == [
        {
            "Owned By": OWNER,
            "Offered By": "same as owner",
            "External Identifier": "ACCT20003",
            "Learning Type": "Course",
            "Learning Opportunity Name": "Principles of Accounting I",
            "Description": ACCT20003_DESCRIPTION,
            "Subject Webpage": "",
            "Life Cycle Status Type": "Active",
            "Language": "English",
            "Coded Notation": "ACCT 20003",
            "In Catalog": page(43, 135141),
            "Credit Unit Type": "credit hours",
            "Credit Value": "3",
            "Credit Unit Min Value": "",
            "Credit Unit Max Value": "",
            "Is Non-Credit": "",
        }
    ]


def test_the_run_writes_the_csv_summary_and_manifest_only(written) -> None:
    target, _ = written
    run = target / CATALOG / RUN
    assert sorted(p.name for p in run.iterdir()) == ["transformations"]
    folder = run / "transformations" / "t1"
    assert sorted(p.name for p in folder.iterdir()) == [
        "_manifest.json",
        "ceterms_Course",
    ]
    assert sorted(p.name for p in _class_folder(target).iterdir()) == [
        "_summary.json",
        "ceterms_Course.csv",
    ]


def test_the_report_counts_rows_and_courses(written) -> None:
    _, report = written
    assert report["schema"] == SUMMARY_SCHEMA
    assert report["crawl_run_id"] == RUN
    assert report["run_id"] == report["transform_run_id"] == "t1"
    assert report["extraction_run_id"] == EXTRACTION
    assert report["resource_files"] == 14
    assert report["rows"] == 14
    assert report["courses"] == 11
    assert report["courses_with_several_rows"] == 2
    assert report["courses_without_identifier"] == 0
    assert report["extracted_values_by_property"]["ceterms:name"] == 14
    assert report["extracted_values_by_property"]["ceterms:description"] == 12
    assert report["unreadable_files"] == []
    assert report["ignored_properties"] == []
    assert report["options"]["owned_by"] == OWNER
    assert report["options"]["offered_by"] == ["same as owner"]
    assert report["xtra_version"] == "test"


def test_every_unit_word_goes_in_as_printed(written) -> None:
    target, _ = written
    units = {
        identifier: _rows_of(target, identifier)[0]["Credit Unit Type"]
        for identifier in ("ACCT49861", "ASTR20103", "HHPR45003", "LAWW60001")
    }
    assert units == {
        "ACCT49861": "credit hours",
        "ASTR20103": "hours",
        "HHPR45003": "credits",
        "LAWW60001": "Credits Hours",
    }
    no_credit = _rows_of(target, "ACCT41163")[0]
    assert no_credit["Credit Unit Type"] == no_credit["Credit Value"] == ""


def test_a_credit_range_is_written_as_extracted(written) -> None:
    target, _ = written
    row = _rows_of(target, "ACCT49861")[0]
    assert (row["Credit Unit Min Value"], row["Credit Unit Max Value"]) == (
        "2",
        "3",
    )


def test_courses_without_a_description_are_written(
    written,
) -> None:
    target, _ = written
    assert _rows_of(target, "ASCI90001")[0]["Description"] == ""
    assert _rows_of(target, "ADPR49002")[0]["Description"] == "Was ADVT 4290."


def test_text_is_written_as_extracted(written) -> None:
    target, _ = written
    name = _rows_of(target, "INTR48003")[0]["Learning Opportunity Name"]
    assert name == "Advanced Transliteration: English – English"


def test_files_of_one_course_are_rows_together_most_complete_first(
    written,
) -> None:
    target, _ = written
    anthropology = _rows_of(target, "ANTH11534")
    assert {r["External Identifier"] for r in anthropology} == {"ANTH11534"}
    assert anthropology[0]["Description"].startswith("Was ANTH 1415.")
    assert anthropology[1]["Description"] == ""
    assert len(_rows_of(target, "CRJU31803")) == 3


def test_the_rows_are_in_identifier_order(written) -> None:
    target, _ = written
    rows = _rows(target)
    assert list(rows[0]) == list(transform_course.COLUMNS)
    identifiers = [row["External Identifier"] for row in rows]
    assert identifiers == sorted(identifiers)


def test_the_manifest_names_the_extraction_and_each_course(written) -> None:
    target, _ = written
    manifest = _manifest(target)
    assert manifest["crawl_run_id"] == RUN
    assert manifest["run_id"] == "t1"
    assert manifest["extraction_run_id"] == EXTRACTION
    assert manifest["transform_run_id"] == "t1"
    assert manifest["csv"] == "ceterms_Course.csv"
    by_id = {c["identifier"]: c for c in manifest["courses"]}
    assert by_id["ACCT20003"] == {
        "identifier": "ACCT20003",
        "resource_ids": ["catalog-ualr-edu_ACCT20003"],
    }
    assert by_id["ANTH11534"]["resource_ids"] == [
        "catalog-ualr-edu_ANTH11534-2",
        "catalog-ualr-edu_ANTH11534",
    ]


def test_without_an_owner_the_owner_columns_are_blank(
    source, tmp_path: Path
) -> None:
    report = run_transform(
        open_store(str(source)),
        open_store(str(tmp_path)),
        _run(),
        Options(),
    )
    row = _rows_of(tmp_path, "ACCT20003")[0]
    assert (row["Owned By"], row["Offered By"]) == ("", "")
    assert report["options"]["offered_by"] == []


def test_a_transform_run_is_never_written_twice(source, written) -> None:
    target, _ = written
    with pytest.raises(TransformError, match="already exists"):
        run_transform(
            open_store(str(source)), open_store(str(target)), _run(), OPTIONS
        )


def test_a_dry_run_writes_nothing(source, tmp_path: Path) -> None:
    report = run_transform(
        open_store(str(source)),
        open_store(str(tmp_path)),
        _run(dry_run=True),
        OPTIONS,
    )
    assert report["courses"] == 11
    assert list(tmp_path.iterdir()) == []


def test_an_unknown_class_is_refused(source, tmp_path: Path) -> None:
    run = TransformRun(CATALOG, RUN, EXTRACTION, "t1", "ceterms:Credential")
    with pytest.raises(TransformError, match="no transform for"):
        run_transform(
            open_store(str(source)), open_store(str(tmp_path)), run, OPTIONS
        )


def test_a_run_without_files_of_the_class_is_refused(tmp_path: Path) -> None:
    with pytest.raises(TransformError, match="no ceterms:Course files"):
        run_transform(
            open_store(str(tmp_path)),
            open_store(str(tmp_path)),
            _run(),
            OPTIONS,
        )


def _put(store, resource_id: str, prop: str, body: object) -> None:
    key = extract_resource_key(
        CATALOG, RUN, EXTRACTION, TERM, prop, resource_id
    )
    if isinstance(body, str):
        store.put_text(key, body, "application/json")
    else:
        store.put_json(key, body)


def test_unreadable_files_are_reported_and_no_identifier_is_written(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path / "source"))
    url = "https://catalog.example.edu/c/1"
    _put(store, "c1", "ceterms:name", {"value": "No id", "source_url": url})
    _put(store, "c1", "ceterms:description", "{not json")
    _put(store, "c1", "ceterms:codedNotation", ["a list"])
    _put(store, "c1", "ceterms:keyword", {"value": "extra", "source_url": url})
    target = tmp_path / "target"
    report = run_transform(store, open_store(str(target)), _run(), OPTIONS)
    assert report["courses"] == 1
    assert report["courses_without_identifier"] == 1
    errors = {
        f["file"].split("/")[-2]: f["error"] for f in report["unreadable_files"]
    }
    assert errors["ceterms_codedNotation"] == "not a JSON object"
    assert "Expecting property name" in errors["ceterms_description"]
    assert report["ignored_properties"] == ["ceterms:keyword"]
    entry = _manifest(target)["courses"][0]
    assert entry["identifier"] is None
    (row,) = _rows(target)
    assert row["Learning Opportunity Name"] == "No id"
    assert row["External Identifier"] == ""


def test_the_csv_writes_every_row_of_every_course() -> None:
    first = Course(identifier="1")
    first.rows = [("r1", {"A": "x", "B": None}), ("r2", {"A": "w", "B": "v"})]
    second = Course(identifier=None)
    second.rows = [("r3", {"A": "y", "B": "z"})]
    assert bulk_upload_csv([first, second], ["A", "B"]) == (
        "A,B\nx,\nw,v\ny,z\n"
    )


def _files(**by_property: str) -> dict[str, dict[str, str]]:
    return {
        f"ceterms:{prop}": {"value": value}
        for prop, value in by_property.items()
    }


def test_rows_are_one_course_by_identifier_else_each_alone() -> None:
    resources = {
        "a1": _files(identifier="A", name="A", description="long"),
        "a2": _files(identifier="A", name="A"),
        "b1": _files(identifier="B", name="B"),
        "x1": _files(name="No id"),
        "x2": _files(name="No id"),
    }
    courses = group_courses(resources, transform_course, Options())
    assert [[r for r, _ in c.rows] for c in courses] == [
        ["a1", "a2"],
        ["b1"],
        ["x1"],
        ["x2"],
    ]
    assert [c.identifier for c in courses] == ["A", "B", None, None]
    assert all("CTID" not in row for c in courses for _, row in c.rows)


def test_spelled_out_credit_is_preserved_in_csv(tmp_path: Path) -> None:
    source = open_store(str(tmp_path / "source"))
    target = tmp_path / "target"
    _put(source, "c1", "ceterms:identifier", {"value": "C1"})
    _put(source, "c1", "ceterms:creditValue.schema:value", {"value": "three"})
    _put(
        source,
        "c1",
        "ceterms:creditValue.ceterms:creditUnitType",
        {"value": "credit hours"},
    )
    report = run_transform(source, open_store(str(target)), _run(), OPTIONS)
    row = _rows_of(target, "C1")[0]
    assert row["Credit Value"] == "three"
    assert row["Credit Unit Type"] == "credit hours"
    assert report["ignored_properties"] == []
