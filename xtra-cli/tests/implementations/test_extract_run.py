from __future__ import annotations

import json
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from discovery_doubles import seed_crawl_page

from common.keys import (
    discovery_key,
    extract_resource_key,
    extraction_index_key,
    extraction_run_prefix,
    extraction_summary_key,
    page_html_key,
    page_meta_key,
    run_prefix,
)
from common.object_store import open_store
from common.storage_uri import object_uri
from implementations.discover import PAGES_FILE, SUMMARY_FILE, sample_file_name
from implementations.extract_run import (
    CtdlClass,
    ExtractionError,
    Extractor,
    Occurrence,
    Page,
    Reading,
    css_path,
    inside_chrome,
    page_platform,
    printed_text,
    reading_notes,
    resource_value,
    run_extraction,
    unique_resource_id,
)

FOLDER = "catalog-example-edu"
RUN = "2026-09-17T14:20:01Z"
DISCOVERY = "2026-09-18T10-00-00Z"
PROP = "ex:thing"  # made up: nothing in the shared code is about names
COURSE = "ceterms:Course"


def test_the_page_platform_wins_over_the_site() -> None:
    assert page_platform("acalog", "courseleaf") == "acalog"


def test_a_page_with_no_platform_takes_the_site_platform() -> None:
    assert page_platform("", "courseleaf") == "courseleaf"


def test_no_platform_anywhere_is_empty() -> None:
    assert page_platform("", "") == ""


def test_a_repeated_resource_id_is_numbered_from_its_second_use() -> None:
    seen: dict[str, int] = {}
    ids = [unique_resource_id(i, seen) for i in ("a_X1", "a_X2", "a_X1")]
    assert ids == ["a_X1", "a_X2", "a_X1-2"]
    assert unique_resource_id("a_X1", seen) == "a_X1-3"


def _reading(value: str | None, reason: str = "") -> Reading:
    return Reading(
        value=value,
        raw_text="RAW 101. raw text.",
        strategy="profile_title",
        css_path="div > h1",
        reason=reason,
    )


def _value(reading: Reading) -> dict:
    return resource_value(
        term="ceterms:Course",
        resource_id="catalog-example-edu_RAW101",
        prop=PROP,
        reading=reading,
        catalog_id=FOLDER,
        source_url="https://catalog.example.edu/x",
        source_html="/data/catalog-example-edu/r/pages/x.html",
        retrieved_at="2026-09-17T14:20:05Z",
        notes="strategy=profile_title",
    )


def test_a_value_is_written_with_its_class_resource_and_page() -> None:
    assert _value(_reading("Thing")) == {
        "type": "ceterms:Course",
        "resource_id": "catalog-example-edu_RAW101",
        "ctdl_property": PROP,
        "value": "Thing",
        "raw_text": "RAW 101. raw text.",
        "catalog_id": FOLDER,
        "source_url": "https://catalog.example.edu/x",
        "source_html": "/data/catalog-example-edu/r/pages/x.html",
        "retrieved_at": "2026-09-17T14:20:05Z",
        "notes": "strategy=profile_title",
    }


def test_a_value_not_found_is_written_as_null() -> None:
    written = _value(_reading(None, reason="empty_title"))
    assert written["value"] is None
    assert "presence" not in written


def test_notes_say_how_the_value_was_read_and_why_it_was_not() -> None:
    assert reading_notes(_reading(None, "empty_title"), "courseleaf") == (
        "strategy=profile_title platform=courseleaf css=div > h1 "
        "reason=empty_title"
    )


def test_printed_text_skips_scripts_and_reads_a_break_as_a_space() -> None:
    soup = BeautifulSoup(
        "<h1>Intro<br>to <script>x()</script>Law&nbsp;</h1>", "html.parser"
    )
    assert printed_text(soup.h1) == "Intro to Law"


def test_an_element_inside_the_site_navigation_is_chrome() -> None:
    soup = BeautifulSoup(
        "<nav><ul><li><h2>Menu</h2></li></ul></nav><main><h2>T</h2></main>",
        "html.parser",
    )
    menu, title = soup.find_all("h2")
    assert inside_chrome(menu)
    assert not inside_chrome(title)


def test_a_css_path_finds_the_same_element_again() -> None:
    soup = BeautifulSoup(
        "<html><body><div><p>a</p><p>b</p></div></body></html>", "html.parser"
    )
    second = soup.find_all("p")[1]
    assert soup.select_one(css_path(second)) is second


# --- run_extraction, with a fake extractor ---------------------------------


def _three_occurrences(page: Page) -> list[Occurrence]:
    """Occurrences "1", "2" and "3", told apart by their css path."""
    return [
        Occurrence(element=page.soup, css_path=n, is_whole_page=n == "1")
        for n in ("1", "2", "3")
    ]


def _read_title(occurrence: Occurrence, page: Page) -> Reading:
    title = page.soup.title.get_text() if page.soup.title else ""
    if occurrence.css_path == "2":
        return Reading(None, None, "", "body", reason="no_candidate")
    return Reading(title, title, "fake", "title")


def _id_unless_third(
    occurrence: Occurrence, page: Page, catalog_id: str
) -> str | None:
    if occurrence.css_path == "3":
        return None
    return f"{catalog_id}_{page.stem.upper()}{occurrence.css_path}"


FAKE_COURSE = CtdlClass(
    term="ceterms:Course",
    page_label="Course",
    occurrences=_three_occurrences,
    resource_id=_id_unless_third,
)
FAKE = Extractor(prop=PROP, classes=(FAKE_COURSE,), read=_read_title)


def _seed(store, profiles: list[dict], *, sample: list[str] | None = None):
    for profile in profiles:
        if profile.pop("_missing", False):
            continue
        seed_crawl_page(
            store,
            FOLDER,
            RUN,
            profile["stem"],
            f"<html><head><title>{profile['stem']}</title></head></html>",
            profile["url"],
        )
    store.put_text(
        discovery_key(FOLDER, RUN, DISCOVERY, PAGES_FILE),
        "\n".join(json.dumps(p) for p in profiles),
        "application/x-ndjson",
    )
    store.put_json(
        discovery_key(FOLDER, RUN, DISCOVERY, SUMMARY_FILE),
        {"platform": {"name": "courseleaf"}, "sample_label": "Course"},
    )
    if sample is not None:
        store.put_json(
            discovery_key(FOLDER, RUN, DISCOVERY, sample_file_name("Course")),
            {"pages": [{"stem": stem} for stem in sample]},
        )


def _profile(stem: str, labels: list[str], **extra) -> dict:
    return {
        "stem": stem,
        "url": f"https://catalog.example.edu/{stem}",
        "labels": labels,
        "platform": "",
        **extra,
    }


EXTRACTION_RUN = "2026-11-30T14:05:09Z"


def _run(store, extractor: Extractor = FAKE, **options) -> dict:
    uri = store.describe_location()
    return run_extraction(
        store,
        store,
        extractor,
        catalog_id=FOLDER,
        run_id=RUN,
        discovery_run_id=DISCOVERY,
        **{
            "extraction_run_id": EXTRACTION_RUN,
            "source_uri": uri,
            "target_uri": uri,
            "version": "test",
            **options,
        },
    )


def _key(
    resource_id: str,
    extraction_run_id: str = EXTRACTION_RUN,
    term: str = COURSE,
    prop: str = PROP,
) -> str:
    return extract_resource_key(
        FOLDER, RUN, extraction_run_id, term, prop, resource_id
    )


def _written(store, resource_id: str, term: str = COURSE) -> dict:
    return store.get_json(_key(resource_id, term=term))


def test_values_go_in_the_run_under_their_class_and_property() -> None:
    assert _key("x_A1") == (
        f"{run_prefix(FOLDER, RUN)}/extractions/2026-11-30T14-05-09Z/"
        "ceterms_Course/ex_thing/x_A1.json"
    )


def test_only_pages_labelled_with_the_class_are_read(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(
        store,
        [
            _profile("a", ["Course"]),
            _profile("b", ["Credential"]),
        ],
    )
    report = _run(store)
    assert report["pages_read"] == 1
    assert _written(store, f"{FOLDER}_A1")["value"] == "a"
    assert not store.exists(_key(f"{FOLDER}_B1"))


def test_each_identified_resource_is_written_found_or_not(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    report = _run(store)
    assert report["occurrences"] == 3
    assert report["resources_written"] == 2
    assert report["found"] == 1
    assert report["not_found"] == 1
    assert report["not_found_by_reason"] == {"no_candidate": 1}
    assert _written(store, f"{FOLDER}_A1")["value"] == "a"
    assert _written(store, f"{FOLDER}_A2")["value"] is None


def test_a_resource_with_no_id_is_counted_not_written(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    report = _run(store)
    assert report["no_resource_id"] == 1
    (example,) = report["no_resource_id_examples"]
    assert example["url"] == "https://catalog.example.edu/a"
    assert not store.exists(_key(f"{FOLDER}_A3"))


def test_a_repeated_resource_id_gets_a_suffix(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("b", ["Course"])])
    same_id = CtdlClass(
        "ceterms:Course",
        "Course",
        lambda page: [Occurrence(page.soup, "body", True)],
        lambda occurrence, page, catalog_id: f"{catalog_id}_SAME1",
    )
    report = _run(store, Extractor(PROP, (same_id,), _read_title))
    assert report["repeated_resource_ids"] == 1
    assert _written(store, f"{FOLDER}_SAME1")["value"] == "a"
    assert _written(store, f"{FOLDER}_SAME1-2")["value"] == "b"
    assert _written(store, f"{FOLDER}_SAME1-2")["resource_id"] == (
        f"{FOLDER}_SAME1-2"
    )


def test_the_site_platform_stands_in_for_a_page_without_one(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    assert set(_run(store)["by_platform"]) == {"courseleaf"}


def test_a_missing_page_is_skipped_and_named(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("gone", ["Course"], _missing=True)])
    report = _run(store)
    assert report["skipped"] == [
        {
            "stem": "gone",
            "url": "https://catalog.example.edu/gone",
            "reason": "page_missing",
        }
    ]


def test_each_value_says_when_its_page_was_fetched(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("b", ["Course"])])
    store.delete([page_meta_key(FOLDER, RUN, "b")])
    _run(store)
    assert _written(store, f"{FOLDER}_A1")["retrieved_at"] == (
        "2026-09-17T14:20:05Z"
    )
    assert _written(store, f"{FOLDER}_B1")["retrieved_at"] is None


def _read_url(occurrence: Occurrence, page: Page) -> Reading:
    return Reading(page.url, page.url, "fake", "body")


def test_a_redirected_page_is_read_at_the_address_it_ended_on(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(
        store, [_profile("a", ["Course"], url="http://catalog.example.edu/a")]
    )
    meta_key = page_meta_key(FOLDER, RUN, "a")
    store.put_json(
        meta_key,
        {
            **store.get_json(meta_key),
            "final_url": "https://catalog.example.edu/a",
        },
    )
    _run(store, Extractor(PROP, (FAKE_COURSE,), _read_url))
    written = _written(store, f"{FOLDER}_A1")
    assert written["value"] == "https://catalog.example.edu/a"
    assert written["source_url"] == "https://catalog.example.edu/a"


def test_a_page_without_a_meta_file_is_read_at_the_address_discovery_gave(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    store.delete([page_meta_key(FOLDER, RUN, "a")])
    _run(store, Extractor(PROP, (FAKE_COURSE,), _read_url))
    assert _written(store, f"{FOLDER}_A1")["value"] == (
        "https://catalog.example.edu/a"
    )


class _CountingReads:
    """The store, counting the files asked for in each batch."""

    def __init__(self, store) -> None:
        self.store = store
        self.batches: list[int] = []

    def get_found(self, keys: list[str]) -> list[bytes | None]:
        self.batches.append(len(keys))
        return self.store.get_found(keys)

    def __getattr__(self, name: str):
        return getattr(self.store, name)


def test_pages_are_read_in_batches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One call per batch, a page and its meta file, is what lets Azure
    download them in parallel."""
    monkeypatch.setattr("implementations.extract_run.READ_BATCH", 2)
    store = _CountingReads(open_store(str(tmp_path)))
    _seed(store, [_profile(stem, ["Course"]) for stem in ("a", "b", "c")])
    assert _run(store)["pages_read"] == 3
    assert store.batches == [4, 2]


def test_progress_names_the_class_and_property(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr("implementations.extract_run.READ_BATCH", 2)
    store = open_store(str(tmp_path))
    _seed(store, [_profile(stem, ["Course"]) for stem in ("a", "b", "c")])
    with caplog.at_level("INFO", logger="implementations.extract_run"):
        _run(store)

    context = f"class={COURSE} property={PROP}"
    messages = caplog.messages
    assert any(f"READ {context} | 3 pages" in m for m in messages)
    assert any(f"EXTRACT {context} | 2/3 pages" in m for m in messages)
    assert any(f"EXTRACT {context} | 3/3 pages" in m for m in messages)
    assert any(f"DONE {context} | 3 found, 3 not found" in m for m in messages)


def test_the_golden_sample_and_the_limit_narrow_the_pages(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(
        store,
        [_profile(stem, ["Course"]) for stem in ("a", "b", "c")],
        sample=["b", "c"],
    )
    assert _run(store, only_golden_sample=True)["pages_read"] == 2
    assert _run(store, only_golden_sample=True, limit=1)["pages_read"] == 1


def test_the_report_says_whether_the_pages_were_limited(
    tmp_path: Path,
) -> None:
    """Scoring counts a baseline page extract never wrote as missing only
    when extract read every page it was given."""
    store = open_store(str(tmp_path))
    _seed(store, [_profile(stem, ["Course"]) for stem in ("a", "b")])
    assert _run(store)["limit"] is None
    assert _run(store, limit=1)["limit"] == 1


def test_the_summary_is_written_in_the_property_folder(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    report = _run(store)
    assert report["summary_keys"] == [
        extraction_summary_key(FOLDER, RUN, EXTRACTION_RUN, COURSE, PROP)
    ]
    assert report["index_keys"] == [
        extraction_index_key(FOLDER, RUN, EXTRACTION_RUN, COURSE, PROP)
    ]
    assert not store.exists(
        f"{run_prefix(FOLDER, RUN)}/extraction-ex_thing-report.json"
    )
    (key,) = report["summary_keys"]
    saved = store.get_json(key)
    assert saved["extraction_run_id"] == EXTRACTION_RUN.replace(":", "-")
    assert saved["index"] == object_uri(
        str(tmp_path),
        extraction_index_key(FOLDER, RUN, EXTRACTION_RUN, COURSE, PROP),
    )
    assert "files_cleared" not in saved
    assert saved["schema"] == "xtra-extraction-report-1"
    assert saved["property"] == PROP
    assert saved["class"] == ["ceterms:Course"]
    assert saved["by_class"] == {
        "ceterms:Course": {"occurrences": 3, "found": 1}
    }
    assert saved["resources_written"] == 2


def test_running_again_writes_the_same_files(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    _run(store)
    first = _written(store, f"{FOLDER}_A1")
    _run(store)
    assert _written(store, f"{FOLDER}_A1") == first
    assert not store.exists(_key(f"{FOLDER}_A1-2"))


def test_a_discovery_run_without_pages_jsonl_cannot_be_read(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    with pytest.raises(ExtractionError, match="pages.jsonl"):
        _run(store)


def test_each_class_reads_its_own_pages(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("p", ["Program"])])
    program = CtdlClass(
        "ceterms:LearningProgram",
        "Program",
        lambda page: [Occurrence(page.soup, "body", True)],
        lambda occurrence, page, catalog_id: f"{catalog_id}_PROGRAM",
    )
    report = _run(store, Extractor(PROP, (FAKE_COURSE, program), _read_title))
    assert report["pages_read"] == 2
    assert set(report["by_class"]) == {
        "ceterms:Course",
        "ceterms:LearningProgram",
    }
    program_file = _written(
        store, f"{FOLDER}_PROGRAM", "ceterms:LearningProgram"
    )
    assert program_file["type"] == "ceterms:LearningProgram"


def _every_page_class() -> CtdlClass:
    return CtdlClass(
        "ceterms:LearningProgram",
        None,
        lambda page: [Occurrence(page.soup, "body", True)],
        lambda occurrence, page, catalog_id: (
            f"{catalog_id}_{page.stem.upper()}"
        ),
    )


def test_a_class_with_no_label_reads_every_page(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("b", [])])
    report = _run(store, Extractor(PROP, (_every_page_class(),), _read_title))
    assert report["pages_read"] == 2


def test_a_class_with_no_label_uses_the_selected_discovery_sample(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("b", [])], sample=["a"])
    report = _run(
        store,
        Extractor(PROP, (_every_page_class(),), _read_title),
        only_golden_sample=True,
    )
    assert report["pages_read"] == 1


def test_a_class_not_in_the_golden_sample_has_no_pages(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(
        store,
        [_profile("a", ["Course"]), _profile("b", ["Credential"])],
        sample=["a"],
    )
    credential = CtdlClass(
        "ceterms:Credential",
        "Credential",
        lambda page: [Occurrence(page.soup, "body", True)],
        lambda occurrence, page, catalog_id: f"{catalog_id}_CREDENTIAL",
    )
    report = _run(
        store,
        Extractor(PROP, (credential,), _read_title),
        only_golden_sample=True,
    )
    assert report["pages_read"] == 0
    assert report["resources_written"] == 0


def test_an_occurrence_has_no_term_unless_given() -> None:
    soup = BeautifulSoup("<p></p>", "html.parser")
    assert Occurrence(soup, "body", True).term == ""


def test_each_class_folder_gets_its_own_index_and_the_summary(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("p", ["Program"])])
    program = CtdlClass(
        "ceterms:LearningProgram",
        "Program",
        lambda page: [Occurrence(page.soup, "body", True)],
        lambda occurrence, page, catalog_id: f"{catalog_id}_PROGRAM",
    )
    report = _run(store, Extractor(PROP, (FAKE_COURSE, program), _read_title))
    assert len(_index(store)) == 2
    assert _index(store, term="ceterms:LearningProgram") == [
        {
            "resource": object_uri(
                str(tmp_path),
                _key(f"{FOLDER}_PROGRAM", term="ceterms:LearningProgram"),
            ),
            "source_html": object_uri(
                str(tmp_path), page_html_key(FOLDER, RUN, "p")
            ),
        }
    ]
    assert len(report["summary_keys"]) == 2
    for key in report["summary_keys"]:
        assert store.get_json(key)["by_class"] == report["by_class"]


class _CountingUploads:
    """The store, counting the batches resource files are uploaded in."""

    def __init__(self, store) -> None:
        self.store = store
        self.batches: list[int] = []

    def put_many_json(self, payloads: dict[str, object]) -> None:
        if payloads:
            self.batches.append(len(payloads))
        self.store.put_many_json(payloads)

    def __getattr__(self, name: str):
        return getattr(self.store, name)


def test_resources_from_several_pages_are_uploaded_in_one_batch(
    tmp_path: Path,
) -> None:
    """A page of one course is common; uploading per page would be serial."""
    store = _CountingUploads(open_store(str(tmp_path)))
    _seed(store, [_profile("a", ["Course"]), _profile("b", ["Course"])])
    report = _run(store)
    assert store.batches == [report["resources_written"]] == [4]
    assert _written(store, f"{FOLDER}_B2")["value"] is None


def test_a_full_batch_is_uploaded_before_the_next_page_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("implementations.extract_run.WRITE_BATCH", 2)
    store = _CountingUploads(open_store(str(tmp_path)))
    _seed(
        store,
        [_profile(stem, ["Course"]) for stem in ("a", "b", "c")],
    )
    _run(store)
    assert store.batches == [2, 2, 2]


def test_each_resource_names_the_saved_page_it_was_read_from(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    _run(store)
    written = _written(store, f"{FOLDER}_A1")
    assert written["source_html"] == object_uri(
        str(tmp_path), page_html_key(FOLDER, RUN, "a")
    )
    assert written["source_url"] == "https://catalog.example.edu/a"


def _index(
    store, extraction_run_id: str = EXTRACTION_RUN, term: str = COURSE
) -> list[dict]:
    text = store.get_text(
        extraction_index_key(FOLDER, RUN, extraction_run_id, term, PROP)
    )
    return [json.loads(line) for line in text.splitlines()]


def test_the_index_has_a_row_for_each_resource_file(tmp_path: Path) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"]), _profile("b", ["Course"])])
    _run(store)
    page = {
        stem: object_uri(str(tmp_path), page_html_key(FOLDER, RUN, stem))
        for stem in ("a", "b")
    }
    assert _index(store) == [
        {
            "resource": object_uri(str(tmp_path), _key(f"{FOLDER}_{rid}")),
            "source_html": page[rid[0].lower()],
        }
        for rid in ("A1", "A2", "B1", "B2")
    ]


def test_another_property_in_the_same_run_leaves_the_first_alone(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    _run(store)
    first = store.list_keys(extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN))
    _run(store, Extractor("ex:other", (FAKE_COURSE,), _read_title))
    after = store.list_keys(extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN))
    assert set(first) < set(after)
    assert _written(store, f"{FOLDER}_A1")["ctdl_property"] == PROP
    other = store.get_json(_key(f"{FOLDER}_A1", prop="ex:other"))
    assert other["ctdl_property"] == "ex:other"


def test_extracting_a_property_again_into_its_run_deletes_nothing(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    stale = _key(f"{FOLDER}_GONE1")
    store.put_json(stale, {"resource_id": f"{FOLDER}_GONE1"})
    _run(store)
    assert store.exists(stale)
    assert len(_index(store)) == 2


def test_a_second_run_leaves_the_first_runs_folder_alone(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    _run(store)
    first = extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN)
    before = store.list_keys(first)
    _run(store, extraction_run_id="2026-12-01T09:00:00Z")
    assert store.list_keys(first) == before
    assert len(_index(store, "2026-12-01T09:00:00Z")) == 2


class _FailingUploads(_CountingUploads):
    def put_many_json(self, payloads: dict[str, object]) -> None:
        raise RuntimeError("1 of 2 objects could not be written")


def test_a_run_that_fails_writes_no_index_and_no_summary(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    _seed(store, [_profile("a", ["Course"])])
    with pytest.raises(RuntimeError):
        run_extraction(
            store,
            _FailingUploads(store),
            FAKE,
            catalog_id=FOLDER,
            run_id=RUN,
            discovery_run_id=DISCOVERY,
            extraction_run_id=EXTRACTION_RUN,
            source_uri=str(tmp_path),
            target_uri=str(tmp_path),
        )
    assert not store.exists(
        extraction_index_key(FOLDER, RUN, EXTRACTION_RUN, COURSE, PROP)
    )
    assert not store.exists(
        extraction_summary_key(FOLDER, RUN, EXTRACTION_RUN, COURSE, PROP)
    )


def test_a_run_that_cannot_read_discovery_writes_nothing(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path))
    with pytest.raises(ExtractionError):
        _run(store)
    assert not store.list_keys(
        extraction_run_prefix(FOLDER, RUN, EXTRACTION_RUN)
    )
