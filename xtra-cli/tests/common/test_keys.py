from __future__ import annotations

import pytest

from common.keys import (
    STEM_DIGEST_LENGTH,
    STEM_SLUG_LIMIT,
    catalog_folder_name,
    crawl_key,
    dedupe_key,
    extract_property_prefix,
    extract_resource_key,
    extraction_class_prefix,
    extraction_index_key,
    extraction_run_prefix,
    extraction_score_key,
    extraction_summary_key,
    failed_meta_key,
    manifest_key,
    navigation_key,
    page_html_key,
    page_meta_key,
    page_stem,
    pages_prefix,
    property_from_key,
    property_key,
    record_key,
    run_prefix,
    skipped_meta_key,
    stage_run_ref,
    transform_class_prefix,
    transform_csv_name,
    transform_run_prefix,
)

CATALOG = "catalog-example-edu"
RUN = "2026-09-14T18:12:00Z"
RUN_PATH = "2026-09-14T18-12-00Z"


@pytest.mark.parametrize(
    ("url", "folder"),
    [
        ("https://catalog.atlanticcape.edu/", "catalog-atlanticcape-edu"),
        ("https://catalog.brookdalecc.edu", "catalog-brookdalecc-edu"),
        (
            "https://catalog.bergen.edu/content.php?catoid=13&navoid=664",
            "catalog-bergen-edu-content-php-catoid-13-navoid-664",
        ),
        (
            "https://www.example.edu/academics/catalog/2026-2027/",
            "www-example-edu-academics-catalog-2026-2027",
        ),
        (
            "HTTP://Catalog.Example.EDU/Courses/#top",
            "catalog-example-edu-courses",
        ),
    ],
)
def test_catalog_folder_name_examples(url: str, folder: str) -> None:
    assert catalog_folder_name(url) == folder


def test_catalog_folder_name_is_the_same_for_http_and_https() -> None:
    assert catalog_folder_name("http://catalog.example.edu/") == (
        catalog_folder_name("https://catalog.example.edu/")
    )


def test_dedupe_key_drops_scheme_and_fragment_and_keeps_query() -> None:
    assert dedupe_key("HTTP://X.EDU/a?b=1#frag") == "x.edu/a?b=1"
    assert dedupe_key("https://x.edu/a?b=1") == "x.edu/a?b=1"
    assert dedupe_key("https://x.edu") == "x.edu/"
    assert dedupe_key("https://x.edu/") == "x.edu/"
    # A non-default port is part of the identity; 443 on https is not.
    assert dedupe_key("https://x.edu:8443/a") == "x.edu:8443/a"
    assert dedupe_key("https://x.edu:443/a") == "x.edu/a"


def test_page_stem_is_readable_short_and_deterministic() -> None:
    url = "https://catalog.example.edu/english/engl101"
    stem = page_stem(url)
    assert stem == page_stem(url)
    assert stem.startswith("catalog-example-edu-english-engl101-")
    assert len(stem) <= STEM_SLUG_LIMIT + 1 + STEM_DIGEST_LENGTH


def test_page_stem_separates_urls_that_share_the_first_80_characters() -> None:
    """Truncation alone would collide, so the digest carries the difference."""
    shared = "https://catalog.example.edu/programs/" + ("a" * 80)
    first = page_stem(shared + "/one")
    second = page_stem(shared + "/two")
    assert first[:STEM_SLUG_LIMIT] == second[:STEM_SLUG_LIMIT]
    assert first != second
    assert len(first) == STEM_SLUG_LIMIT + 1 + STEM_DIGEST_LENGTH


def test_page_stem_never_ends_the_slug_with_a_hyphen() -> None:
    stem = page_stem("https://catalog.example.edu/" + "a" * 79 + "/x")
    assert "--" not in stem


def test_run_prefix_uses_the_hyphen_form_of_the_run_id() -> None:
    assert run_prefix(CATALOG, RUN) == f"{CATALOG}/{RUN_PATH}"
    assert run_prefix(f"/{CATALOG}/", RUN) == f"{CATALOG}/{RUN_PATH}"
    assert run_prefix(CATALOG, RUN_PATH) == f"{CATALOG}/{RUN_PATH}"


def test_run_object_keys() -> None:
    assert crawl_key(CATALOG, RUN).endswith("/crawl.json")
    assert page_html_key(CATALOG, RUN, "stem").endswith("/pages/stem.html")
    assert page_meta_key(CATALOG, RUN, "stem").endswith("/pages/stem.meta.json")
    assert record_key(CATALOG, RUN, "id").endswith("/records/id.json")
    assert "pack" not in crawl_key(CATALOG, RUN)
    assert ".zip" not in crawl_key(CATALOG, RUN)


def test_the_crawler_no_longer_has_slots_or_page_text_keys() -> None:
    from common import keys

    assert not hasattr(keys, "slots_key")
    assert not hasattr(keys, "page_text_key")


def test_failed_and_skipped_urls_sit_in_subfolders_of_pages() -> None:
    """Discovery reads only the .meta.json files directly under pages/."""
    pages = pages_prefix(CATALOG, RUN)
    assert pages == f"{CATALOG}/{RUN_PATH}/pages"
    assert page_meta_key(CATALOG, RUN, "x") == f"{pages}/x.meta.json"
    assert failed_meta_key(CATALOG, RUN, "x") == f"{pages}/failed/x.meta.json"
    assert skipped_meta_key(CATALOG, RUN, "x") == (
        f"{pages}/skipped/x.meta.json"
    )
    assert manifest_key(CATALOG, RUN) == f"{CATALOG}/{RUN_PATH}/manifest.json"


def test_the_navigation_map_sits_beside_crawl_json() -> None:
    assert navigation_key(CATALOG, RUN) == (
        f"{CATALOG}/{RUN_PATH}/navigation.json"
    )
    assert navigation_key(CATALOG, RUN_PATH) == navigation_key(CATALOG, RUN)


def test_the_old_run_records_are_gone() -> None:
    from common import keys

    for name in (
        "outcomes_prefix",
        "quarantine_prefix",
        "checkpoints_prefix",
        "checkpoint_key",
        "state_key",
        "failed_key",
    ):
        assert not hasattr(keys, name), name


@pytest.mark.parametrize(
    ("prop", "key"),
    [
        ("ceterms:name", "ceterms_name"),
        ("ceterms:codedNotation", "ceterms_codedNotation"),
        ("ceasn:name", "ceasn_name"),
        (
            "ceterms:creditValue.schema:value",
            "ceterms_creditValue__schema_value",
        ),
    ],
)
def test_a_property_key_is_named_the_way_ce_names_its_schema_files(
    prop: str, key: str
) -> None:
    """Schema-Development writes Split/properties/ceterms_name.jsonld."""
    assert property_key(prop) == key


EXTRACTION_RUN = "2026-11-30T14:05:09Z"
EXTRACTION_RUN_PATH = "2026-11-30T14-05-09Z"
SCORING_RUN = "2026-12-01T09:00:00Z"
SCORING_RUN_PATH = "2026-12-01T09-00-00Z"
COURSE = "ceterms:Course"


def test_every_property_of_an_extraction_run_is_under_its_id() -> None:
    """The folder takes the run id's hyphen form, as discovery runs do."""
    assert extraction_run_prefix(CATALOG, RUN, EXTRACTION_RUN) == (
        f"{CATALOG}/{RUN_PATH}/extractions/{EXTRACTION_RUN_PATH}"
    )


def test_a_run_id_passed_in_names_its_folder_as_it_is() -> None:
    assert extraction_run_prefix(CATALOG, RUN, "trial-1") == (
        f"{CATALOG}/{RUN_PATH}/extractions/trial-1"
    )


def test_a_property_files_sit_in_the_folder_of_its_class_and_key() -> None:
    prefix = extract_property_prefix(
        CATALOG, RUN, EXTRACTION_RUN, COURSE, "ceterms:name"
    )
    assert prefix == (
        f"{CATALOG}/{RUN_PATH}/extractions/{EXTRACTION_RUN_PATH}/"
        "ceterms_Course/ceterms_name"
    )
    assert extract_resource_key(
        CATALOG, RUN, EXTRACTION_RUN, COURSE, "ceterms:name", "c_A1"
    ) == (f"{prefix}/c_A1.json")


def test_the_index_and_summary_sort_before_the_resource_files() -> None:
    keys = (CATALOG, RUN, EXTRACTION_RUN, COURSE, "ceterms:name")
    prefix = extract_property_prefix(*keys)
    index = extraction_index_key(*keys)
    summary = extraction_summary_key(*keys)
    assert index == f"{prefix}/_index.jsonl"
    assert summary == f"{prefix}/_summary.json"
    resource = extract_resource_key(*keys, f"{CATALOG}_A1")
    assert sorted([resource, summary, index]) == [index, summary, resource]


@pytest.mark.parametrize(
    ("tier", "name"),
    [("golden", "golden-score.json"), ("silver", "silver-score.json")],
)
def test_a_score_is_in_the_scoring_run_under_its_property(
    tier: str, name: str
) -> None:
    run = extraction_run_prefix(CATALOG, RUN, EXTRACTION_RUN)
    assert extraction_score_key(
        CATALOG,
        RUN,
        EXTRACTION_RUN,
        SCORING_RUN,
        "ceterms:Course",
        "ceterms:name",
        tier,
    ) == (
        f"{run}/scoring/{SCORING_RUN_PATH}/ceterms_Course/ceterms_name/{name}"
    )


@pytest.mark.parametrize(
    "prop",
    ["ceterms:name", "ceterms:creditValue.schema:value"],
)
def test_a_property_key_reads_back_as_its_property(prop: str) -> None:
    assert property_from_key(property_key(prop)) == prop


def test_preprocessing_run_paths_are_under_the_original_crawl():
    assert (
        run_prefix(CATALOG, RUN + "__chrome")
        == f"{CATALOG}/{RUN_PATH}/cleaned/chrome"
    )
    assert (
        run_prefix(CATALOG, RUN + "__chrome__md")
        == f"{CATALOG}/{RUN_PATH}/cleaned/chrome__md"
    )
    assert page_html_key(CATALOG, RUN + "__chrome", "page") == (
        f"{CATALOG}/{RUN_PATH}/cleaned/chrome/pages/page.html"
    )
    with pytest.raises(ValueError, match="Invalid preprocessing run ID"):
        run_prefix(CATALOG, RUN + "__../outside")


def test_discovery_and_extraction_references_share_original_crawl():
    stamp = "2026-12-17T03-33-02Z"
    discovery = stage_run_ref(RUN, "discover", stamp)
    extraction = stage_run_ref(RUN, "extract", stamp)
    root = f"{CATALOG}/{RUN_PATH}"
    assert run_prefix(CATALOG, discovery) == f"{root}/discovery/{stamp}"
    expected = f"{root}/extractions/{stamp}"
    assert run_prefix(CATALOG, extraction) == expected
    assert extraction_run_prefix(CATALOG, RUN, stamp) == expected
    assert extraction_run_prefix(CATALOG, extraction, stamp) == expected


def test_an_extraction_class_is_a_folder_of_its_extraction_run() -> None:
    run = extraction_run_prefix(CATALOG, RUN, EXTRACTION_RUN)
    assert extraction_class_prefix(CATALOG, RUN, EXTRACTION_RUN, COURSE) == (
        f"{run}/ceterms_Course"
    )


def test_a_transform_run_sits_beside_the_extractions_of_its_crawl() -> None:
    prefix = transform_run_prefix(CATALOG, RUN, SCORING_RUN)
    assert prefix == (
        f"{run_prefix(CATALOG, RUN)}/transformations/{SCORING_RUN_PATH}"
    )
    assert transform_class_prefix(CATALOG, RUN, SCORING_RUN, COURSE) == (
        f"{prefix}/ceterms_Course"
    )


def test_a_transform_writes_a_csv_per_class() -> None:
    assert transform_csv_name(COURSE) == "ceterms_Course.csv"
