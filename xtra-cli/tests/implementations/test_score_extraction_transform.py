from __future__ import annotations

from pathlib import Path

import pytest
from discovery_doubles import seed_crawl_page

from common.keys import (
    extract_property_prefix,
    extract_resource_key,
    extraction_run_prefix,
    extraction_summary_key,
    extractions_root,
    page_stem,
    record_key,
    records_prefix,
)
from common.object_store import open_store
from implementations.score_extraction_transform import (
    ExtractionReportError,
    css_from_notes,
    extracted_class_properties,
    extracted_properties,
    extraction_records,
    latest_extraction_run_id,
    run_is_whole,
)

FOLDER = "catalog-example-edu"
RUN = "2026-09-17T14:20:01Z"
URL = "https://catalog.example.edu/courses/law/"
STEM = page_stem(URL)
PAGE = (
    "<html><body><main>"
    "<div><h2>LAW 604. Natural Resources.</h2></div>"
    "<div><h2>LAW 793. Externship.</h2></div>"
    "</main></body></html>"
)
FIRST_H2 = (
    "body:nth-of-type(1) > main:nth-of-type(1) > div:nth-of-type(1) > "
    "h2:nth-of-type(1)"
)
SECOND_H2 = FIRST_H2.replace("div:nth-of-type(1)", "div:nth-of-type(2)")


def _value(
    resource_id: str,
    prop: str,
    value: str | None,
    *,
    css: str = "-",
    url: str = URL,
) -> dict:
    return {
        "type": "ceterms:Course",
        "resource_id": resource_id,
        "ctdl_property": prop,
        "value": value,
        "catalog_id": FOLDER,
        "source_url": url,
        "retrieved_at": None,
        "notes": f"strategy=profile_title platform=courseleaf css={css}",
    }


EXTRACTION_RUN = "2026-11-30T14:05:09Z"
LATER_RUN = "2026-12-01T09:00:00Z"
NAME = "ceterms:name"
COURSE = "ceterms:Course"


def _write(store, value: dict, extraction_run_id: str = EXTRACTION_RUN) -> None:
    store.put_json(
        extract_resource_key(
            FOLDER,
            RUN,
            extraction_run_id,
            value["type"],
            value["ctdl_property"],
            value["resource_id"],
        ),
        value,
    )


def _records(store, prop: str = NAME, run: str = EXTRACTION_RUN) -> dict:
    built = extraction_records(store, FOLDER, RUN, run, prop)
    return {key: built.get_json(key) for key in built.list_keys()}


def test_the_css_path_is_read_from_the_notes() -> None:
    notes = f"strategy=s platform=p css={FIRST_H2} reason=empty_title"
    assert css_from_notes(notes) == FIRST_H2
    assert css_from_notes("strategy=s platform=p css=-") == ""
    assert css_from_notes("") == ""


def test_each_resource_of_the_run_is_one_record(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_LAW604", NAME, "Natural Resources"))
    assert _records(store) == {
        record_key(FOLDER, RUN, STEM): {
            "record_id": "c_LAW604",
            "source_url": URL,
            "expected": {NAME: "Natural Resources"},
        }
    }


def test_a_value_not_found_has_no_expected_key(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_LAW793", NAME, None))
    (record,) = _records(store).values()
    assert record["expected"] == {}


def test_a_page_records_follow_the_order_the_page_prints(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    seed_crawl_page(store, FOLDER, RUN, STEM, PAGE, URL)
    # Ids that sort the other way round from the page.
    _write(store, _value("c_B", NAME, "Natural", css=FIRST_H2))
    _write(store, _value("c_A", NAME, "Externship", css=SECOND_H2))
    records = _records(store)
    assert records[record_key(FOLDER, RUN, STEM)]["record_id"] == "c_B"
    assert (
        records[record_key(FOLDER, RUN, f"{STEM}--resource-002")]["record_id"]
        == "c_A"
    )


def test_a_resource_with_invalid_css_is_placed_after_valid_resources(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    seed_crawl_page(store, FOLDER, RUN, STEM, PAGE, URL)
    _write(store, _value("c_A", NAME, "Unplaced", css="["))
    _write(store, _value("c_B", NAME, "Natural", css=FIRST_H2))
    records = _records(store)
    assert records[record_key(FOLDER, RUN, STEM)]["record_id"] == "c_B"
    assert (
        records[record_key(FOLDER, RUN, f"{STEM}--resource-002")]["record_id"]
        == "c_A"
    )


def test_without_the_saved_page_a_page_records_go_by_resource_id(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_B", NAME, "Natural", css=FIRST_H2))
    _write(store, _value("c_A", NAME, "Externship", css=SECOND_H2))
    records = _records(store)
    assert records[record_key(FOLDER, RUN, STEM)]["record_id"] == "c_A"


def test_resources_of_other_pages_are_other_records(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    other = "https://catalog.example.edu/courses/bio/"
    _write(store, _value("c_LAW604", NAME, "Natural Resources"))
    _write(store, _value("c_BIO101", NAME, "Biology", url=other))
    assert sorted(_records(store)) == sorted(
        [
            record_key(FOLDER, RUN, STEM),
            record_key(FOLDER, RUN, page_stem(other)),
        ]
    )


def test_only_the_propertys_resource_files_are_read(tmp_path: Path) -> None:
    """Not its index or summary, the run's scores, another run, or another
    property."""
    store = open_store(str(tmp_path))
    _write(store, _value("c_LAW604", NAME, "Natural Resources"))
    folder = extract_property_prefix(FOLDER, RUN, EXTRACTION_RUN, COURSE, NAME)
    store.put_text(f"{folder}/_index.jsonl", "not json")
    store.put_text(f"{folder}/_summary.json", "not json")
    run = extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN)
    store.put_text(
        f"{run}/scoring/s1/ceterms/ceterms_name/golden-score.json", "not json"
    )
    _write(store, _value("c_BIO101", NAME, "Biology"), LATER_RUN)
    store.put_text(
        extract_resource_key(
            FOLDER, RUN, EXTRACTION_RUN, COURSE, "ceterms:description", "c_X"
        ),
        "not json",
    )
    (record,) = _records(store).values()
    assert record["record_id"] == "c_LAW604"


def test_a_property_is_read_from_every_class_it_was_extracted_from(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    other = "https://catalog.example.edu/programs/law/"
    _write(store, _value("c_LAW604", NAME, "Natural Resources"))
    _write(
        store,
        {
            **_value("c_PLAW", NAME, "Law", url=other),
            "type": "ceterms:LearningProgram",
        },
    )
    assert sorted(r["record_id"] for r in _records(store).values()) == [
        "c_LAW604",
        "c_PLAW",
    ]
    assert extracted_class_properties(store, FOLDER, RUN, EXTRACTION_RUN) == [
        (COURSE, NAME),
        ("ceterms:LearningProgram", NAME),
    ]
    records = extraction_records(
        store, FOLDER, RUN, EXTRACTION_RUN, NAME, ctdl_class=COURSE
    )
    assert [
        records.get_json(key)["record_id"] for key in records.list_keys()
    ] == ["c_LAW604"]


@pytest.mark.parametrize(
    "source_path",
    [
        "/store/pages/{stem}.html",
        r"D:\ctdl-xtra\pages\{stem}.html",
        "file:///store/pages/{stem}.html",
        "azure://https://account.blob.core.windows.net/container/pages/{stem}.html",
    ],
    ids=["posix", "windows", "file-uri", "azure-uri"],
)
def test_two_saved_copies_of_one_address_stay_two_pages(
    tmp_path: Path, source_path: str
) -> None:
    # A crawl can save one address twice, under two stems; each copy's
    # resource belongs to the page it was read from.
    store = open_store(str(tmp_path))
    for resource_id, stem in (("c_PLAW", "copy-a"), ("c_PLAW-2", "copy-b")):
        _write(
            store,
            {
                **_value(resource_id, NAME, "Law"),
                "source_html": source_path.format(stem=stem),
            },
        )
    assert sorted(_records(store)) == [
        record_key(FOLDER, RUN, "copy-a"),
        record_key(FOLDER, RUN, "copy-b"),
    ]


def test_without_its_saved_page_a_resource_goes_by_its_address(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_LAW604", NAME, "Natural Resources"))
    assert sorted(_records(store)) == [record_key(FOLDER, RUN, STEM)]


def test_the_records_read_like_records(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_LAW604", NAME, "Natural Resources"))
    built = extraction_records(store, FOLDER, RUN, EXTRACTION_RUN, NAME)
    assert built.list_keys(records_prefix(FOLDER, RUN)) == [
        record_key(FOLDER, RUN, STEM)
    ]
    assert built.list_keys("elsewhere/") == []
    with pytest.raises(FileNotFoundError):
        built.get_json("elsewhere/x.json")
    assert "2026-11-30T14-05-09Z" in built.describe_location()


class _CountingReads:
    """The store, counting the batches files are read in."""

    def __init__(self, store) -> None:
        self.store = store
        self.batches: list[int] = []

    def get_many(self, keys: list[str]) -> list[bytes]:
        self.batches.append(len(keys))
        return self.store.get_many(keys)

    def __getattr__(self, name: str):
        return getattr(self.store, name)


def test_files_are_read_in_batches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One call per batch is what lets Azure download it in parallel."""
    monkeypatch.setattr(
        "implementations.score_extraction_transform.READ_BATCH", 2
    )
    store = _CountingReads(open_store(str(tmp_path)))
    for resource_id in ("c_A", "c_B", "c_C"):
        _write(store, _value(resource_id, NAME, "x"))
    assert len(_records(store)) == 3
    assert store.batches == [2, 1]


def test_a_run_without_resource_files_says_so(tmp_path: Path) -> None:
    with pytest.raises(ExtractionReportError, match="xtra catalog extract"):
        extraction_records(
            open_store(str(tmp_path)), FOLDER, RUN, EXTRACTION_RUN, NAME
        )


class _NoFullListing:
    """The store, refusing to list every file."""

    def __init__(self, store) -> None:
        self.store = store

    def list_keys(self, under: str = "") -> list[str]:
        raise AssertionError(f"listed every file under {under}")

    def __getattr__(self, name: str):
        return getattr(self.store, name)


def test_the_latest_run_is_the_newest_folder_named_for_its_start(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_A", NAME, "x"))
    _write(store, _value("c_A", NAME, "x"), LATER_RUN)
    _write(store, _value("c_A", NAME, "x"), "trial-1")
    store.put_json(f"{extractions_root(FOLDER, RUN)}/c_OLD.json", {})
    assert (
        latest_extraction_run_id(_NoFullListing(store), FOLDER, RUN)
        == "2026-12-01T09-00-00Z"
    )


def test_no_extraction_run_has_no_latest(tmp_path: Path) -> None:
    assert (
        latest_extraction_run_id(open_store(str(tmp_path)), FOLDER, RUN) is None
    )


def test_the_extracted_properties_are_those_in_the_run(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _write(store, _value("c_A", NAME, "x"))
    _write(store, _value("c_A", "ceterms:codedNotation", "x"))
    _write(store, _value("c_A", "ceterms:description", "x"), LATER_RUN)
    run = extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN)
    store.put_json(
        f"{run}/scoring/s1/ceterms/ceterms_name/golden-score.json", {}
    )
    assert extracted_properties(
        _NoFullListing(store), FOLDER, RUN, EXTRACTION_RUN
    ) == ["ceterms:codedNotation", NAME]


def _summary(store, term: str = COURSE, **fields) -> None:
    store.put_json(
        extraction_summary_key(FOLDER, RUN, EXTRACTION_RUN, term, NAME),
        {"only_golden_sample": False, "limit": None, **fields},
    )


def test_a_run_that_read_every_page_is_whole(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _summary(store)
    assert run_is_whole(store, FOLDER, RUN, EXTRACTION_RUN, NAME)


@pytest.mark.parametrize("fields", [{"only_golden_sample": True}, {"limit": 5}])
def test_a_narrowed_run_is_not_whole(tmp_path: Path, fields: dict) -> None:
    store = open_store(str(tmp_path))
    _summary(store, **fields)
    assert not run_is_whole(store, FOLDER, RUN, EXTRACTION_RUN, NAME)


def test_a_run_with_no_summary_is_not_known_to_be_whole(
    tmp_path: Path,
) -> None:
    """A run that failed, or is still writing."""
    store = open_store(str(tmp_path))
    _write(store, _value("c_A", NAME, "x"))
    assert not run_is_whole(store, FOLDER, RUN, EXTRACTION_RUN, NAME)


def test_a_class_folder_with_no_summary_makes_the_run_not_whole(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _summary(store)
    _write(
        store, {**_value("c_P", NAME, "x"), "type": "ceterms:LearningProgram"}
    )
    assert not run_is_whole(store, FOLDER, RUN, EXTRACTION_RUN, NAME)
    _summary(store, "ceterms:LearningProgram")
    assert run_is_whole(store, FOLDER, RUN, EXTRACTION_RUN, NAME)
