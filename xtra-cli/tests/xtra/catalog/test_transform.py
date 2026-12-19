from __future__ import annotations

import csv
import io
import json
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner
from transform_inputs import (
    CATALOG,
    EXTRACTION,
    OWNER,
    RUN,
    TERM,
    write_extraction,
)

from common.keys import transform_class_prefix, transform_run_prefix
from common.object_store import open_store
from xtra.cli import cli

OFFERER = "ce-0a1b2c3d-0000-4000-8000-000000000001"


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """An extraction run the command reads and writes beside."""
    root = tmp_path / "store"
    write_extraction(open_store(str(root)))
    return root


def _invoke(source: Path, *extra: str, crawl_run: str = RUN):
    args = [
        "catalog",
        "transform",
        "--source-uri",
        str(source),
        "--target-uri",
        str(source),
        "--catalog-id",
        CATALOG,
        "--crawl-run-id",
        crawl_run,
        *extra,
    ]
    return CliRunner().invoke(cli, args)


def _golden_args(*extra: str) -> list[str]:
    return [
        "--owned-by",
        OWNER,
        "--extraction-run-id",
        EXTRACTION,
        "--run-id",
        "t1",
        *extra,
    ]


def _rows(source: Path, run: str = "t1") -> dict[str, dict[str, str]]:
    """The CSV's first row of each External Identifier."""
    prefix = transform_class_prefix(CATALOG, RUN, run, TERM)
    text = (source / prefix / "ceterms_Course.csv").read_text(encoding="utf-8")
    rows: dict[str, dict[str, str]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        rows.setdefault(row["External Identifier"], row)
    return rows


def test_transform_writes_the_bulk_upload_csv(source: Path) -> None:
    result = _invoke(source, *_golden_args())
    assert result.exit_code == 0, result.output
    summary = json.loads(result.output)
    assert summary["class"] == TERM
    assert summary["crawl_run_id"] == RUN
    assert summary["run_id"] == summary["transform_run_id"] == "t1"
    assert summary["extraction_run_id"] == EXTRACTION
    assert summary["rows"] == 14
    assert summary["courses"] == 11
    assert summary["courses_with_several_rows"] == 2
    assert summary["courses_without_identifier"] == 0
    row = _rows(source)["ACCT20003"]
    assert "CTID" not in row
    assert row["Owned By"] == OWNER
    assert row["Coded Notation"] == "ACCT 20003"
    folder = source / transform_class_prefix(CATALOG, RUN, "t1", TERM)
    assert sorted(p.name for p in folder.iterdir()) == [
        "_summary.json",
        "ceterms_Course.csv",
    ]


def test_the_newest_extraction_run_and_a_new_transform_run_are_default(
    source: Path,
) -> None:
    runs = source / CATALOG / RUN / "extractions"
    shutil.copytree(runs / EXTRACTION, runs / "2026-12-02T02-11-51Z")
    result = _invoke(source)
    assert result.exit_code == 0, result.output
    summary = json.loads(result.output)
    assert summary["extraction_run_id"] == "2026-12-02T02-11-51Z"
    transformations = source / CATALOG / RUN / "transformations"
    assert len(list(transformations.iterdir())) == 1


def test_a_dry_run_writes_nothing(source: Path) -> None:
    result = _invoke(source, *_golden_args("--dry-run"))
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["dry_run"] is True
    assert not (source / transform_run_prefix(CATALOG, RUN, "t1")).exists()


def test_a_transform_run_that_exists_is_refused(source: Path) -> None:
    assert _invoke(source, *_golden_args()).exit_code == 0
    result = _invoke(source, *_golden_args())
    assert result.exit_code == 1
    assert "already exists" in result.output


def test_offerers_are_used(source: Path) -> None:
    result = _invoke(source, *_golden_args("--offered-by", OFFERER))
    assert result.exit_code == 0, result.output
    assert _rows(source)["ACCT20003"]["Offered By"] == OFFERER


def test_without_an_owner_the_owner_columns_are_blank(source: Path) -> None:
    result = _invoke(
        source, "--extraction-run-id", EXTRACTION, "--run-id", "t1"
    )
    assert result.exit_code == 0, result.output
    row = _rows(source)["ACCT20003"]
    assert (row["Owned By"], row["Offered By"]) == ("", "")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--owned-by", "ce-123"], "is not a CTID"),
        (["--owned-by", OWNER.removeprefix("ce-")], "is not a CTID"),
        (["--owned-by", OWNER, "--offered-by", "org"], "is not a CTID"),
        (["--credit-unit", "x"], "No such option '--credit-unit'"),
        (["--ctid-map", "ctids.csv"], "No such option '--ctid-map'"),
        (["--with-ctdl"], "No such option '--with-ctdl'"),
        (["--with-ai-agent"], "No such option '--with-ai-agent'"),
        (
            ["--registry-base-url", "https://x"],
            "No such option '--registry-base-url'",
        ),
    ],
)
def test_bad_options_are_refused(
    source: Path, args: list[str], message: str
) -> None:
    result = _invoke(source, *args)
    assert result.exit_code == 2
    assert message in result.output


def test_a_class_without_a_transform_is_refused(source: Path) -> None:
    result = _invoke(source, "ceterms:Credential")
    assert result.exit_code == 2
    assert "no transform for ceterms:Credential" in result.output


def test_a_run_without_an_extraction_is_refused(tmp_path: Path) -> None:
    result = _invoke(tmp_path)
    assert result.exit_code == 1
    assert "no extraction run" in result.output


def test_a_run_without_course_files_is_refused(tmp_path: Path) -> None:
    (tmp_path / CATALOG / RUN / "extractions" / EXTRACTION).mkdir(parents=True)
    result = _invoke(tmp_path, "--extraction-run-id", EXTRACTION)
    assert result.exit_code == 1
    assert "no ceterms:Course files" in result.output


def test_explicit_transform_run_id_is_normalized(source: Path) -> None:
    result = _invoke(
        source,
        "--extraction-run-id",
        EXTRACTION,
        "--run-id",
        "2026-12-18T03:33:02Z",
    )
    assert result.exit_code == 0, result.output
    summary = json.loads(result.output)
    run_id = "2026-12-18T03-33-02Z"
    assert summary["run_id"] == summary["transform_run_id"] == run_id
    assert summary["crawl_run_id"] == RUN
    assert (source / transform_run_prefix(CATALOG, RUN, run_id)).is_dir()


def test_derived_run_cannot_be_the_crawl_input(source: Path) -> None:
    result = _invoke(
        source,
        "--extraction-run-id",
        EXTRACTION,
        crawl_run="2026-10-18T21-05-00Z__chrome",
    )
    assert result.exit_code == 2, result.output
    assert "Specify the original crawl run ID" in result.output
