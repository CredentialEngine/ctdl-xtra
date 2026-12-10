from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from common.clock import is_iso8601_utc
from common.keys import (
    baseline_record_key,
    extract_resource_key,
    extraction_run_prefix,
    extraction_score_key,
    extraction_summary_key,
    page_stem,
    records_prefix,
    run_prefix,
)
from common.object_store import open_store
from xtra.cli import cli

FOLDER = "catalog-example-edu"
RUN = "2026-09-17T14:20:01Z"
URL = "https://catalog.example.edu/engl101"
STEM = page_stem(URL)
COURSE = "ceterms:Course"
EXTRACTION_RUN = "2026-11-30T14:05:09Z"
LATER_RUN = "2026-12-01T09:00:00Z"
SCORING_RUN = "s1"


def extracted(prop: str, value: str) -> dict:
    """One resource file, as xtra catalog extract writes it."""
    return {
        "type": COURSE,
        "resource_id": f"{FOLDER}_ENGL101",
        "ctdl_property": prop,
        "value": value,
        "catalog_id": FOLDER,
        "source_url": URL,
        "source_html": f"/data/{STEM}.html",
        "retrieved_at": None,
        "notes": "strategy=profile_title platform=- css=-",
    }


def extract(
    tmp_path: Path,
    prop: str,
    value: str,
    extraction_run_id: str = EXTRACTION_RUN,
    summary: dict | None = None,
) -> None:
    data = open_store(str(tmp_path / "data"))
    data.put_json(
        extract_resource_key(
            FOLDER, RUN, extraction_run_id, COURSE, prop, f"{FOLDER}_ENGL101"
        ),
        extracted(prop, value),
    )
    if summary is not None:
        data.put_json(
            extraction_summary_key(
                FOLDER, RUN, extraction_run_id, COURSE, prop
            ),
            summary,
        )


def baseline(tmp_path: Path, fields: list[dict], tier: str = "golden") -> None:
    open_store(str(tmp_path / "baseline" / tier)).put_json(
        baseline_record_key(FOLDER, RUN, STEM), [{"fields": fields}]
    )


def seed(tmp_path: Path, baseline_fields: list[dict] | None = None) -> None:
    extract(tmp_path, "ceterms:name", "Composition")
    extract(tmp_path, "ceterms:codedNotation", "ENGL101")
    if baseline_fields is not None:
        baseline(tmp_path, baseline_fields)


def field(prop: str, value: str) -> dict:
    return {"ctdl_property": prop, "value": value, "source_url": "x"}


def match(
    tmp_path: Path,
    *extra: str,
    tier: str = "golden",
    scoring_run_id: str | None = SCORING_RUN,
):
    scoring = (
        () if scoring_run_id is None else ("--scoring-run-id", scoring_run_id)
    )
    return CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--source-uri",
            str(tmp_path / "data"),
            "--baseline-uri",
            str(tmp_path / "baseline" / tier),
            "--catalog-id",
            FOLDER,
            "--run-id",
            RUN,
            *scoring,
            *extra,
        ],
    )


def score_path(
    tmp_path: Path,
    prop: str,
    tier: str = "golden",
    extraction_run_id: str = EXTRACTION_RUN,
    scoring_run_id: str = SCORING_RUN,
) -> Path:
    key = extraction_score_key(
        FOLDER, RUN, extraction_run_id, scoring_run_id, prop, tier
    )
    return tmp_path / "data" / key


def read_score(tmp_path: Path, prop: str, **where) -> dict:
    return json.loads(
        score_path(tmp_path, prop, **where).read_text(encoding="utf-8")
    )


def test_each_property_is_scored_under_the_scoring_run(
    tmp_path: Path,
) -> None:
    seed(
        tmp_path,
        [
            field("ceterms:name", "Composition"),
            field("ceterms:codedNotation", "ENGL 101"),
        ],
    )

    result = match(tmp_path)

    assert result.exit_code == 0, result.output
    name = read_score(tmp_path, "ceterms:name")
    assert name["exact"]["outcomes"] == {
        "match": 1,
        "mismatch": 0,
        "missing": 0,
    }
    assert name["exact"]["ctdl_properties"] == ["ceterms:name"]
    code = read_score(tmp_path, "ceterms:codedNotation")
    assert code["exact"]["outcomes"] == {
        "match": 0,
        "mismatch": 1,
        "missing": 0,
    }
    assert not [
        key
        for key in open_store(str(tmp_path / "data")).list_keys(
            run_prefix(FOLDER, RUN)
        )
        if "extraction-match-" in key
    ]


def test_every_value_exact_needs_no_partial_match(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path, "--property", "ceterms:name")

    assert result.exit_code == 0, result.output
    score = read_score(tmp_path, "ceterms:name")
    assert score["exact"]["exact_match_rate"] == 1.0
    assert score["partial"] is None
    assert "Extraction match (partial" not in result.stderr


def test_a_value_not_exact_is_matched_partially_too(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:codedNotation", "ENGL 101")])

    result = match(tmp_path, "--property", "ceterms:codedNotation")

    assert result.exit_code == 0, result.output
    score = read_score(tmp_path, "ceterms:codedNotation")
    assert score["exact"]["outcomes"]["mismatch"] == 1
    assert score["partial"]["mode"] == "partial"
    assert score["partial"]["outcomes"] == {
        "partial": 1,
        "wrong": 0,
        "missing": 0,
    }
    assert "Extraction match (exact, ceterms:codedNotation)" in result.stderr
    assert "Extraction match (partial, ceterms:codedNotation)" in result.stderr


def test_the_score_says_what_it_was_scored_against(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    assert match(tmp_path).exit_code == 0

    score = read_score(tmp_path, "ceterms:name")
    assert score["ctdl_property"] == "ceterms:name"
    assert score["baseline_uri"] == str(tmp_path / "baseline" / "golden")
    assert score["tier"] == "golden"
    assert score["extraction_run_id"] == EXTRACTION_RUN
    assert score["scoring_run_id"] == SCORING_RUN


def test_golden_and_silver_in_one_scoring_run_keep_their_own_files(
    tmp_path: Path,
) -> None:
    seed(tmp_path)
    baseline(tmp_path, [field("ceterms:name", "Composition")], "golden")
    baseline(tmp_path, [field("ceterms:name", "Rhetoric")], "silver")

    assert match(tmp_path, tier="golden").exit_code == 0
    assert match(tmp_path, tier="silver").exit_code == 0

    golden = read_score(tmp_path, "ceterms:name", tier="golden")
    silver = read_score(tmp_path, "ceterms:name", tier="silver")
    assert golden["exact"]["outcomes"]["match"] == 1
    assert silver["exact"]["outcomes"]["mismatch"] == 1


def test_a_baseline_that_is_neither_golden_nor_silver_is_refused(
    tmp_path: Path,
) -> None:
    seed(tmp_path)
    baseline(tmp_path, [field("ceterms:name", "Composition")], "baseline")

    result = match(tmp_path, tier="baseline")

    assert result.exit_code != 0
    assert "golden" in result.output
    assert "silver" in result.output
    assert "'baseline'" in result.output


def test_without_a_scoring_run_id_the_run_is_named_for_now(
    tmp_path: Path,
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path, scoring_run_id=None)

    assert result.exit_code == 0, result.output
    scoring_run_id = json.loads(result.stdout)["scoring_run_id"]
    assert is_iso8601_utc(scoring_run_id)
    scoring = f"{extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN)}/scoring"
    (folder,) = open_store(str(tmp_path / "data")).list_folders(scoring)
    assert is_iso8601_utc(folder)


def test_a_scoring_run_id_that_cannot_name_a_folder_is_refused(
    tmp_path: Path,
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path, scoring_run_id="../x")

    assert result.exit_code == 2
    assert "can't name a folder" in result.output


def test_without_an_extraction_run_id_the_newest_run_is_scored(
    tmp_path: Path,
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    extract(tmp_path, "ceterms:name", "Composition", LATER_RUN)

    result = match(tmp_path, "--property", "ceterms:name")

    assert result.exit_code == 0, result.output
    later = read_score(tmp_path, "ceterms:name", extraction_run_id=LATER_RUN)
    assert later["extraction_run_id"] == LATER_RUN
    assert not score_path(tmp_path, "ceterms:name").exists()


def test_a_passed_extraction_run_id_is_scored(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    extract(tmp_path, "ceterms:name", "Composition", "trial-1")

    result = match(tmp_path, "--extraction-run-id", "trial-1")

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["extraction_run_id"] == "trial-1"
    score = read_score(tmp_path, "ceterms:name", extraction_run_id="trial-1")
    assert score["exact"]["outcomes"]["match"] == 1
    assert not score_path(tmp_path, "ceterms:name").exists()


def test_a_run_given_its_own_name_is_never_the_newest(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    extract(tmp_path, "ceterms:name", "Composition", "zz-trial")

    assert match(tmp_path).exit_code == 0

    assert score_path(tmp_path, "ceterms:name").exists()


def test_a_page_a_whole_catalog_run_never_wrote_is_missing(
    tmp_path: Path,
) -> None:
    extract(
        tmp_path,
        "ceterms:name",
        "Composition",
        summary={"only_golden_sample": False, "limit": None},
    )
    baseline(tmp_path, [field("ceterms:name", "Composition")])
    open_store(str(tmp_path / "baseline" / "golden")).put_json(
        baseline_record_key(FOLDER, RUN, "never-written-0000000000"),
        [{"fields": [field("ceterms:name", "Rhetoric")]}],
    )

    result = match(tmp_path)

    assert result.exit_code == 0, result.output
    exact = read_score(tmp_path, "ceterms:name")["exact"]
    assert exact["outcomes"] == {"match": 1, "mismatch": 0, "missing": 1}
    assert exact["pages_not_extracted"] == 1


def test_a_limited_run_leaves_unread_pages_out_of_scope(
    tmp_path: Path,
) -> None:
    extract(
        tmp_path,
        "ceterms:name",
        "Composition",
        summary={"only_golden_sample": False, "limit": 5},
    )
    baseline(tmp_path, [field("ceterms:name", "Composition")])
    open_store(str(tmp_path / "baseline" / "golden")).put_json(
        baseline_record_key(FOLDER, RUN, "never-written-0000000000"),
        [{"fields": [field("ceterms:name", "Rhetoric")]}],
    )

    assert match(tmp_path).exit_code == 0

    exact = read_score(tmp_path, "ceterms:name")["exact"]
    assert exact["pages_out_of_scope"] == 1
    assert exact["outcomes"]["missing"] == 0


def test_stdout_is_one_json_document_with_a_score_per_property(
    tmp_path: Path,
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path, "--property", "ceterms:name")

    assert result.exit_code == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["catalog_id"] == FOLDER
    assert payload["extraction_run_id"] == EXTRACTION_RUN
    assert payload["scoring_run_id"] == SCORING_RUN
    assert payload["tier"] == "golden"
    (score,) = payload["scores"]
    assert score["ctdl_property"] == "ceterms:name"
    assert score["exact"]["exact_match_rate"] == 1.0
    assert score["partial"] is None
    assert score["score_key"] == extraction_score_key(
        FOLDER, RUN, EXTRACTION_RUN, SCORING_RUN, "ceterms:name", "golden"
    )
    assert "Extraction match (exact, ceterms:name)" in result.stderr


def test_several_properties_get_a_score_each(tmp_path: Path) -> None:
    seed(
        tmp_path,
        [
            field("ceterms:name", "Composition"),
            field("ceterms:codedNotation", "ENGL101"),
        ],
    )
    extract(tmp_path, "ceterms:description", "Writing")

    result = match(
        tmp_path,
        "--property",
        "ceterms:name",
        "--property",
        "ceterms:codedNotation",
    )

    assert result.exit_code == 0, result.output
    scores = json.loads(result.stdout)["scores"]
    assert [s["ctdl_property"] for s in scores] == [
        "ceterms:name",
        "ceterms:codedNotation",
    ]
    assert score_path(tmp_path, "ceterms:codedNotation").exists()
    assert not score_path(tmp_path, "ceterms:description").exists()


def test_with_no_property_every_property_of_the_run_is_scored(
    tmp_path: Path,
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    extract(tmp_path, "ceterms:description", "Writing", LATER_RUN)

    result = match(tmp_path, "--extraction-run-id", EXTRACTION_RUN)

    assert result.exit_code == 0, result.output
    assert [
        s["ctdl_property"] for s in json.loads(result.stdout)["scores"]
    ] == ["ceterms:codedNotation", "ceterms:name"]


def test_a_property_never_extracted_says_so(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path, "--property", "ceterms:description")

    assert result.exit_code != 0
    assert "no ceterms:description resource files" in result.output


def test_no_extraction_run_says_to_extract_first(tmp_path: Path) -> None:
    baseline(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path)

    assert result.exit_code != 0
    assert "Run xtra catalog extract first" in result.output


def test_files_from_before_extractions_are_not_scored(tmp_path: Path) -> None:
    old = (
        f"{run_prefix(FOLDER, RUN)}/extraction_report/ceterms/ceterms_name/"
        f"{EXTRACTION_RUN.replace(':', '-')}/{FOLDER}_ENGL101.json"
    )
    open_store(str(tmp_path / "data")).put_json(
        old, extracted("ceterms:name", "Composition")
    )
    baseline(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path)

    assert result.exit_code != 0
    assert "Run xtra catalog extract first" in result.output


def test_without_baseline_files_it_fails_loudly(tmp_path: Path) -> None:
    seed(tmp_path)
    (tmp_path / "baseline" / "golden").mkdir(parents=True)

    result = match(tmp_path)

    assert result.exit_code != 0
    assert "no baseline files" in result.output


@pytest.mark.parametrize("flag", ["--exactly", "--partially"])
def test_the_mode_flags_are_gone(tmp_path: Path, flag: str) -> None:
    result = match(tmp_path, flag)

    assert result.exit_code == 2
    assert "No such option" in result.output


def test_source_and_baseline_take_their_own_connection_strings(
    tmp_path: Path, monkeypatch
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    opened: dict[str, str | None] = {}

    def recording_open_store(
        uri, *, azure_storage_connection_string=None, concurrency=1
    ):
        opened[uri] = azure_storage_connection_string
        return open_store(uri)

    monkeypatch.setattr(
        "xtra.score.extraction.match.open_store", recording_open_store
    )

    result = match(
        tmp_path,
        "--source-azure-storage-connection-string",
        "source-secret",
        "--baseline-azure-storage-connection-string",
        "baseline-secret",
    )

    assert result.exit_code == 0, result.output
    assert opened == {
        str(tmp_path / "data"): "source-secret",
        str(tmp_path / "baseline" / "golden"): "baseline-secret",
    }


def test_without_a_baseline_uri_it_says_how_to_set_one(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--env",
            "test",
            "--source-uri",
            str(tmp_path),
            "--catalog-id",
            FOLDER,
            "--run-id",
            RUN,
        ],
    )

    assert result.exit_code != 0
    assert "--baseline-uri" in result.output


def test_nothing_is_written_to_records(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path)

    assert result.exit_code == 0, result.output
    data = open_store(str(tmp_path / "data"))
    assert list(data.list_keys(records_prefix(FOLDER, RUN))) == []


def test_the_extraction_run_keeps_its_resource_files(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    assert match(tmp_path, "--property", "ceterms:name").exit_code == 0

    data = open_store(str(tmp_path / "data"))
    run = extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN)
    assert sorted(key[len(run) + 1 :] for key in data.list_keys(run)) == [
        f"ceterms_Course/ceterms_codedNotation/{FOLDER}_ENGL101.json",
        f"ceterms_Course/ceterms_name/{FOLDER}_ENGL101.json",
        f"scoring/{SCORING_RUN}/ceterms/ceterms_name/golden-score.json",
    ]
