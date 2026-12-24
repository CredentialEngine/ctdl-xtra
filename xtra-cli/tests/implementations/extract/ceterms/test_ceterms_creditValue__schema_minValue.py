"""ceterms:creditValue.schema:minValue, read from courses on real catalog pages."""

from __future__ import annotations

from extract_doubles import fixture_page

from implementations.extract.ceterms.ceterms_creditValue__schema_minValue import (
    PROPERTY,
    READERS,
    read,
)
from implementations.extract_course import course_code, course_occurrences


def values(name: str) -> dict:
    page = fixture_page(name)
    return {
        course_code(o, page): read(o, page).value
        for o in course_occurrences(page)
    }


def test_the_module_declares_its_ctdl_property() -> None:
    assert PROPERTY == "ceterms:creditValue.schema:minValue"


def test_it_is_read_from_courses_and_learning_programs() -> None:
    assert set(READERS["ceterms:LearningProgram"]) == {
        "naive",
        "openai",
        "claude",
    }


def test_course_supports_naive_and_openai() -> None:
    assert set(READERS["ceterms:Course"]) == {"naive", "openai", "claude"}


def test_wvu_titles() -> None:
    # PHAR 191 "1-3 Hours.", PHAR 199 "1,2 Hour.", PHAR 410 "3 Hours."
    got = values("courseleaf-courseblocks")
    assert (got["PHAR 191"], got["PHAR 199"], got["PHAR 410"]) == (
        "1",
        "1",
        None,
    )


def test_one_course_pages() -> None:
    # AVC AJ 101 "3.0 Units", UALR COMM 79073 "Three credit hours."
    assert values("elumen-course") == {"AJ 101": None}
    assert values("acalog-course") == {"COMM 79073": None}
