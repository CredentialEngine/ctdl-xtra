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
PROGRAM = "ceterms:LearningProgram"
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
    scoring = () if scoring_run_id is None else ("--run-id", scoring_run_id)
    return CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--source-uri",
            str(tmp_path / "data"),
            "--target-uri",
            str(tmp_path / "data"),
            "--baseline-uri",
            str(tmp_path / "baseline" / tier),
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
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
    term: str = COURSE,
) -> Path:
    key = extraction_score_key(
        FOLDER, RUN, extraction_run_id, scoring_run_id, term, prop, tier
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
    assert "Partial" not in result.output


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
    header = next(
        line
        for line in result.output.splitlines()
        if line.startswith("Property")
    )
    assert " ".join(header.split()) == (
        "Property Fields Match Mismatch Missing Exact % Partial Wrong "
        "Pages Outside"
    )
    row = next(
        line
        for line in result.output.splitlines()
        if line.startswith("ceterms:codedNotation")
    )
    assert row.split() == [
        "ceterms:codedNotation",
        "1",  # Fields
        "0",  # Match
        "1",  # Mismatch
        "0",  # Missing
        "0.00%",  # Exact %
        "1",  # Partial
        "0",  # Wrong
        "1",  # Pages
        "0",  # Outside
    ]


def test_the_score_says_what_it_was_scored_against(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    assert match(tmp_path).exit_code == 0

    score = read_score(tmp_path, "ceterms:name")
    assert score["ctdl_property"] == "ceterms:name"
    assert score["baseline_uri"] == str(tmp_path / "baseline" / "golden")
    assert score["tier"] == "golden"
    assert score["extraction_run_id"] == EXTRACTION_RUN.replace(":", "-")
    assert score["scoring_run_id"] == SCORING_RUN.replace(":", "-")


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

    result = match(tmp_path, "--json", scoring_run_id=None)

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
    assert later["extraction_run_id"] == LATER_RUN.replace(":", "-")
    assert not score_path(tmp_path, "ceterms:name").exists()


def test_a_passed_extraction_run_id_is_scored(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    extract(tmp_path, "ceterms:name", "Composition", "trial-1")

    result = match(tmp_path, "--json", "--extraction-run-id", "trial-1")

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


def test_json_option_prints_one_json_document_with_a_score_per_property(
    tmp_path: Path,
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])

    result = match(tmp_path, "--json", "--property", "ceterms:name")

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["catalog_id"] == FOLDER
    assert payload["extraction_run_id"] == EXTRACTION_RUN.replace(":", "-")
    assert payload["scoring_run_id"] == SCORING_RUN.replace(":", "-")
    assert payload["tier"] == "golden"
    (score,) = payload["scores"]
    assert score["ctdl_property"] == "ceterms:name"
    assert score["exact"]["exact_match_rate"] == 1.0
    assert score["partial"] is None
    assert score["score_key"] == extraction_score_key(
        FOLDER,
        RUN,
        EXTRACTION_RUN,
        SCORING_RUN,
        COURSE,
        "ceterms:name",
        "golden",
    )
    assert "Extraction match" not in result.output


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
        "--json",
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

    result = match(tmp_path, "--json", "--extraction-run-id", EXTRACTION_RUN)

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


def test_source_target_and_baseline_take_their_own_connection_strings(
    tmp_path: Path, monkeypatch
) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    opened: dict[str, str | None] = {}
    target_uri = "azure://https://example.blob.core.windows.net/scores"

    def recording_open_store(
        uri, *, azure_storage_connection_string=None, concurrency=1
    ):
        opened[uri] = azure_storage_connection_string
        if uri == target_uri:
            return open_store(str(tmp_path / "scores"))
        return open_store(uri)

    monkeypatch.setattr(
        "xtra.score.extraction.match.open_store", recording_open_store
    )

    result = match(
        tmp_path,
        "--source-azure-storage-connection-string",
        "source-secret",
        "--target-uri",
        target_uri,
        "--target-azure-storage-connection-string",
        "target-secret",
        "--baseline-azure-storage-connection-string",
        "baseline-secret",
        "--property",
        "ceterms:name",
        "--json",
    )

    assert result.exit_code == 0, result.output
    assert opened == {
        str(tmp_path / "data"): "source-secret",
        target_uri: "target-secret",
        str(tmp_path / "baseline" / "golden"): "baseline-secret",
    }
    summary = json.loads(result.output)
    assert summary["target_uri"] == target_uri
    key = summary["scores"][0]["score_key"]
    assert (tmp_path / "scores" / key).is_file()
    assert not (tmp_path / "data" / key).exists()


def test_separate_local_target_only_receives_scores(tmp_path: Path) -> None:
    seed(tmp_path, [field("ceterms:name", "Composition")])
    source = open_store(str(tmp_path / "data"))
    baseline_store = open_store(str(tmp_path / "baseline" / "golden"))
    original_keys = source.list_keys()
    baseline_keys = baseline_store.list_keys()
    target = tmp_path / "scores"

    result = match(tmp_path, "--target-uri", str(target), "--json")

    assert result.exit_code == 0, result.output
    assert source.list_keys() == original_keys
    assert baseline_store.list_keys() == baseline_keys
    scores = json.loads(result.output)["scores"]
    assert sorted(open_store(str(target)).list_keys()) == sorted(
        score["score_key"] for score in scores
    )
    assert len(scores) == 2
    for score in scores:
        saved = json.loads((target / score["score_key"]).read_text())
        assert saved["ctdl_property"] == score["ctdl_property"]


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
            "--crawl-run-id",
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
        f"scoring/{SCORING_RUN}/ceterms_Course/ceterms_name/golden-score.json",
    ]


def test_default_table_has_one_aligned_row_per_property_even_without_fields(
    tmp_path: Path,
) -> None:
    seed(
        tmp_path,
        [
            field("ceterms:name", "Composition"),
            field("ceterms:codedNotation", "ENGL 101"),
        ],
    )
    extract(tmp_path, "ceterms:description", "Writing")
    extract(tmp_path, "ceterms:creditValue.ceterms:creditUnitType", "credit")
    result = match(tmp_path)
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    header = next(line for line in lines if line.startswith("Property"))
    assert len([line for line in lines if line.startswith("Property")]) == 1
    rows = [line for line in lines if line.startswith("ceterms:")]
    assert len(rows) == 4
    assert all(len(row) == len(header) for row in rows)
    assert all(row[header.index("Outside") :].strip() == "0" for row in rows)
    by_property = {row.split("  ", 1)[0]: row for row in rows}
    assert "100.00%" in by_property["ceterms:name"]
    assert "0.00%" in by_property["ceterms:codedNotation"]
    assert "n/a" in by_property["ceterms:description"]
    assert "n/a" in by_property["ceterms:creditValue.ceterms:creditUnitType"]
    assert '"scores":' not in result.output
    assert (
        read_score(tmp_path, "ceterms:description")["exact"]["fields_total"]
        == 0
    )
    assert (
        read_score(tmp_path, "ceterms:creditValue.ceterms:creditUnitType")[
            "exact"
        ]["exact_match_rate"]
        is None
    )


def test_azure_baseline_downloads_once_and_scores_offline_on_next_invocation(
    tmp_path: Path, monkeypatch
) -> None:
    from unittest.mock import Mock

    from common.storage_cache import baseline_cache_dir

    seed(
        tmp_path,
        [
            field("ceterms:name", "Composition"),
            field("ceterms:codedNotation", "ENGL 101"),
        ],
    )
    remote = open_store(str(tmp_path / "baseline" / "golden"))
    remote.put_json(
        baseline_record_key(FOLDER, RUN, "outside"),
        [{"fields": [field("ceterms:name", "Other")]}],
    )
    uri = "azure://https://example.blob.core.windows.net/baselines/versions/v16/golden"
    remote.list_keys = Mock(wraps=remote.list_keys)
    remote.get_many = Mock(wraps=remote.get_many)
    remote.get_json = Mock(
        side_effect=AssertionError("scoring must use snapshot")
    )
    calls = []

    def fake_open(
        uri_arg, *, azure_storage_connection_string=None, concurrency=1
    ):
        if uri_arg == uri:
            calls.append((azure_storage_connection_string, concurrency))
            if len(calls) > 1:
                raise AssertionError("must not reopen Azure")
            return remote
        return open_store(uri_arg)

    monkeypatch.setattr("xtra.score.extraction.match.open_store", fake_open)
    args = ("--baseline-uri", uri, "--json")
    first = match(
        tmp_path, *args, "--baseline-azure-storage-connection-string", "secret"
    )
    assert first.exit_code == 0, first.output
    assert len(calls) == 1 and calls[0][0] == "secret" and calls[0][1] > 1
    assert remote.list_keys.call_count == remote.get_many.call_count == 1
    assert len(remote.get_many.call_args.args[0]) == 2
    assert len(list(baseline_cache_dir().rglob(".xtra-baseline.zip"))) == 1
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "ignored")
    missing = match(tmp_path, *args)
    assert missing.exit_code == 2
    assert (
        "--baseline-azure-storage-connection-string is required"
        in missing.output
    )
    second = match(
        tmp_path, *args, "--baseline-azure-storage-connection-string", "secret"
    )
    assert second.exit_code == 0, second.output
    assert json.loads(first.stdout) == json.loads(second.stdout)
    assert (
        read_score(tmp_path, "ceterms:codedNotation")["partial"]["outcomes"][
            "partial"
        ]
        == 1
    )
    assert len(calls) == 1


def test_storage_cache_disabled_bypasses_existing_baseline_snapshot(
    tmp_path: Path, monkeypatch
) -> None:
    from unittest.mock import Mock

    seed(tmp_path, [field("ceterms:name", "Composition")])
    remote = open_store(str(tmp_path / "baseline" / "golden"))
    uri = "azure://https://example.blob.core.windows.net/baselines/versions/v16/golden"
    opener = Mock(return_value=remote)

    def fake_open(
        uri_arg, *, azure_storage_connection_string=None, concurrency=1
    ):
        if uri_arg == uri:
            return opener()
        return open_store(uri_arg)

    monkeypatch.setattr("xtra.score.extraction.match.open_store", fake_open)
    args = (
        "--baseline-uri",
        uri,
        "--baseline-azure-storage-connection-string",
        "secret",
        "--json",
        "--property",
        "ceterms:name",
    )
    assert match(tmp_path, *args).exit_code == 0
    assert (
        read_score(tmp_path, "ceterms:name")["exact"]["exact_match_rate"] == 1.0
    )
    baseline(tmp_path, [field("ceterms:name", "Different")])
    monkeypatch.setenv("XTRA_STORAGE_CACHE", "0")
    assert match(tmp_path, *args).exit_code == 0
    assert (
        read_score(tmp_path, "ceterms:name")["exact"]["exact_match_rate"] == 0.0
    )
    assert opener.call_count == 2


def test_legacy_credit_paths_score_in_class_wide_run(tmp_path: Path) -> None:
    value = "ceterms:creditValue.schema:value"
    unit = "ceterms:creditValue.ceterms:creditUnitType"
    seed(
        tmp_path,
        [
            field("ceterms:creditValue>schema:value", "Three"),
            field(
                "ceterms:creditValue > ceterms:creditUnitType", "credit hours"
            ),
        ],
    )
    extract(tmp_path, "ceterms:creditValue > schema:value", 3)
    extract(tmp_path, unit, "credit hours")
    result = match(tmp_path)
    assert result.exit_code == 0, result.output
    for prop in (value, unit):
        score = read_score(tmp_path, prop)
        assert score["exact"]["fields_total"] == 1
        assert score["exact"]["exact_match_rate"] == 1.0
        assert prop in result.output


@pytest.mark.parametrize(
    ("uri", "tier"),
    [
        (r"D:\data\golden", "golden"),
        (r"D:\data\silver" + "\\", "silver"),
        ("/data/golden/", "golden"),
        ("file:///D:/data/silver", "silver"),
        (
            "azure://https://account.blob.core.windows.net/baselines/golden",
            "golden",
        ),
    ],
)
def test_baseline_tier_supports_local_paths_and_storage_uris(uri, tier):
    from xtra.score.extraction.match import baseline_tier

    assert baseline_tier(uri) == tier


@pytest.mark.parametrize(
    "flag, mode", [("--exact", "exact"), ("--partial", "partial")]
)
def test_select_one_scoring_mode(tmp_path, flag, mode):
    seed(
        tmp_path,
        [
            field("ceterms:name", "Composition."),
            field("ceterms:codedNotation", "ENGL101"),
        ],
    )
    result = match(tmp_path, flag, "--json")
    assert result.exit_code == 0, result.output
    summary = json.loads(result.output)
    assert summary["modes"] == [mode]
    score = read_score(tmp_path, "ceterms:name")
    assert score[mode]["mode"] == mode
    assert score["partial" if mode == "exact" else "exact"] is None
    if mode == "partial":
        exact_code = read_score(tmp_path, "ceterms:codedNotation")
        assert exact_code["partial"]["excluded_exact"] == 1
        assert exact_code["partial"]["fields_total"] == 0


def test_partial_only_table_does_not_show_exact_percentage(tmp_path):
    seed(tmp_path, [field("ceterms:name", "Composition.")])
    result = match(tmp_path, "--partial")
    assert result.exit_code == 0, result.output
    header = next(
        line
        for line in result.output.splitlines()
        if line.startswith("Property")
    )
    assert "Exact excluded" in header
    assert "Exact %" not in header
    assert "P-miss" not in header


@pytest.mark.parametrize(
    ("uri_option", "uri", "required_flag"),
    [
        (
            "--source-uri",
            "azure://https://example.blob.core.windows.net/output",
            "--source-azure-storage-connection-string",
        ),
        (
            "--target-uri",
            "azure://https://example.blob.core.windows.net/scores",
            "--target-azure-storage-connection-string",
        ),
        (
            "--baseline-uri",
            "azure://https://example.blob.core.windows.net/baselines/golden",
            "--baseline-azure-storage-connection-string",
        ),
    ],
)
def test_azure_scoring_requires_each_connection_string(
    tmp_path, monkeypatch, uri_option, uri, required_flag
):
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "must-not-be-used")
    result = match(tmp_path, uri_option, uri)
    assert result.exit_code == 2, result.output
    assert f"{required_flag} is required" in result.output


def seed_mixed_classes(tmp_path: Path, *, typed_program_baseline=True) -> None:
    """Two classes on the same page and even the same ID must not mix."""
    prop = "ceterms:name"
    extract(tmp_path, prop, "Composition")
    data = open_store(str(tmp_path / "data"))
    data.put_json(
        extract_resource_key(
            FOLDER, RUN, EXTRACTION_RUN, PROGRAM, prop, f"{FOLDER}_ENGL101"
        ),
        {**extracted(prop, "Writing Program"), "type": PROGRAM},
    )
    entities = [
        {
            "golden_record_id": "ENGL101",
            "ctdl_class": COURSE,
            "fields": [field(prop, "Composition")],
        }
    ]
    if typed_program_baseline:
        entities.append(
            {
                "golden_record_id": "ENGL101",
                "ctdl_class": PROGRAM,
                "fields": [field(prop, "Writing Program")],
            }
        )
    open_store(str(tmp_path / "baseline" / "golden")).put_json(
        baseline_record_key(FOLDER, RUN, STEM), entities
    )


def test_scores_are_independent_by_class_even_on_the_same_page(tmp_path):
    seed_mixed_classes(tmp_path)
    result = match(tmp_path)
    assert result.exit_code == 0, result.output
    assert result.output.count("Class: ") == 2
    assert f"Class: {COURSE}" in result.output
    assert f"Class: {PROGRAM}" in result.output
    for term in (COURSE, PROGRAM):
        score = read_score(tmp_path, "ceterms:name", term=term)
        assert score["ctdl_class"] == term
        assert score["exact"]["fields_total"] == 1
        assert score["exact"]["outcomes"] == {
            "match": 1,
            "mismatch": 0,
            "missing": 0,
        }


def test_class_and_property_filters_select_actual_pairs(tmp_path):
    seed_mixed_classes(tmp_path)
    extract(tmp_path, "ceterms:description", "Writing")
    result = match(
        tmp_path,
        "--json",
        "--class",
        COURSE,
        "--class",
        PROGRAM,
        "--properties",
        "ceterms:name,ceterms:description",
    )
    assert result.exit_code == 0, result.output
    scores = json.loads(result.output)["scores"]
    assert [(s["ctdl_class"], s["ctdl_property"]) for s in scores] == [
        (COURSE, "ceterms:name"),
        (COURSE, "ceterms:description"),
        (PROGRAM, "ceterms:name"),
    ]
    result = match(tmp_path, "--json", "--class", PROGRAM)
    assert result.exit_code == 0, result.output
    assert [s["ctdl_class"] for s in json.loads(result.output)["scores"]] == [
        PROGRAM
    ]


def test_untyped_legacy_course_baseline_is_not_a_program_baseline(tmp_path):
    seed_mixed_classes(tmp_path, typed_program_baseline=False)
    baseline(tmp_path, [field("ceterms:name", "Composition")])
    result = match(tmp_path)
    assert result.exit_code == 0, result.output
    assert read_score(tmp_path, "ceterms:name")["exact"]["fields_total"] == 1
    report = read_score(tmp_path, "ceterms:name", term=PROGRAM)["exact"]
    assert report["fields_total"] == 0
    assert report["pages_scored"] == report["pages_out_of_scope"] == 0
    assert report["exact_match_rate"] is None


def test_other_class_unextracted_page_is_not_counted_missing(tmp_path):
    seed_mixed_classes(tmp_path)
    data = open_store(str(tmp_path / "data"))
    data.put_json(
        extraction_summary_key(
            FOLDER, RUN, EXTRACTION_RUN, COURSE, "ceterms:name"
        ),
        {"only_golden_sample": False, "limit": None},
    )
    open_store(str(tmp_path / "baseline" / "golden")).put_json(
        baseline_record_key(FOLDER, RUN, "other-program"),
        [{"ctdl_class": PROGRAM, "fields": [field("ceterms:name", "Other")]}],
    )
    result = match(tmp_path, "--class", COURSE)
    assert result.exit_code == 0, result.output
    report = read_score(tmp_path, "ceterms:name")["exact"]
    assert report["fields_total"] == 1
    assert report["pages_not_extracted"] == report["pages_out_of_scope"] == 0


def test_completed_class_property_with_no_resources_can_be_scored(tmp_path):
    seed_mixed_classes(tmp_path)
    data = open_store(str(tmp_path / "data"))
    prop = "ceterms:name"
    data.delete(
        [
            extract_resource_key(
                FOLDER, RUN, EXTRACTION_RUN, PROGRAM, prop, f"{FOLDER}_ENGL101"
            )
        ]
    )
    data.put_json(
        extraction_summary_key(FOLDER, RUN, EXTRACTION_RUN, PROGRAM, prop),
        {"only_golden_sample": False, "limit": None},
    )
    result = match(tmp_path, "--class", PROGRAM)
    assert result.exit_code == 0, result.output
    report = read_score(tmp_path, prop, term=PROGRAM)["exact"]
    assert report["outcomes"] == {"match": 0, "mismatch": 0, "missing": 1}
