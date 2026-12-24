"""ceterms:inLanguage, read from a course or a learning program: what it
says it is taught in, else what the page's markup declares."""

from __future__ import annotations

import pytest
from extract_doubles import fixture_page, program_page

from implementations.discover_dom import parse
from implementations.extract.ceterms.ceterms_inLanguage import (
    PROPERTY,
    READERS,
    read,
    tag_language,
)
from implementations.extract_course import course_occurrences
from implementations.extract_learning_program import program_occurrences
from implementations.extract_run import Page, Reading


def test_the_module_declares_its_ctdl_property() -> None:
    assert PROPERTY == "ceterms:inLanguage"


def test_course_supports_all_three_strategies() -> None:
    assert set(READERS["ceterms:Course"]) == {"naive", "openai", "claude"}


def test_learning_program_supports_all_three_strategies() -> None:
    assert set(READERS["ceterms:LearningProgram"]) == {
        "naive",
        "openai",
        "claude",
    }


def readings(page: Page) -> list[Reading]:
    return [read(o, page) for o in course_occurrences(page)]


def _page(html: str) -> Page:
    return Page(
        stem="s",
        url="https://catalog.example.edu/s",
        soup=parse(html),
        platform="",
        profile={},
    )


def _course(description: str, lang: str = ' lang="en"') -> Page:
    return _page(
        f"<!DOCTYPE html><html{lang}><body><main>"
        f"<h1>SPAN 203 Advanced Spanish</h1><p>{description}</p>"
        "</main></body></html>"
    )


@pytest.mark.parametrize(
    "name",
    [
        "acalog-course",
        "courseleaf-courseblocks",
        "curriqunet-courses",
        "elumen-course",
    ],
)
def test_a_page_that_declares_english_gives_every_course_english(
    name: str,
) -> None:
    found = readings(fixture_page(name))
    assert found
    assert {(r.value, r.strategy) for r in found} == {
        ("English", "markup_lang")
    }


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("The course will be conducted entirely in Spanish.", "Spanish"),
        ("Course taught in Japanese. Pre-req: JPN 204.", "Japanese"),
        ("Conducted in Italian.", "Italian"),
        ("Course conducted primarily in Italian.", "Italian"),
        ("This course, conducted entirely in German, is for", "German"),
        ("This course is taught in ASL only.", "American Sign Language"),
        ("Course is taught in Mandarin.", "Mandarin Chinese"),
        ("Taught in English, this course examines Japanese film.", "English"),
        ("The course will be conducted 90 percent in Spanish.", "Spanish"),
        ("Taught 75% in French.", "French"),
    ],
)
def test_a_course_that_says_what_it_is_taught_in(
    description: str, expected: str
) -> None:
    (reading,) = readings(_course(description))
    assert (reading.value, reading.strategy) == (expected, "stated")


@pytest.mark.parametrize(
    "description",
    [
        # About a language, not taught in it.
        "Introduction to Spanish grammar and conversation.",
        "Oral practice in Spanish and readings in French.",
        "Students read texts in German translation.",
        # Half or less is not the primary language.
        "The course will be conducted 30 percent in Spanish.",
        "Taught 50% in French.",
    ],
)
def test_a_course_about_a_language_is_not_taught_in_it(
    description: str,
) -> None:
    (reading,) = readings(_course(description))
    assert (reading.value, reading.strategy) == ("English", "markup_lang")


def test_each_course_on_a_page_says_its_own() -> None:
    page = _page(
        '<html lang="en"><body><main>'
        '<div class="courseblock"><p>FREN 301 Composition.</p>'
        "<p>Taught in French.</p></div>"
        '<div class="courseblock"><p>FCLT 210 Chinese Civilization.</p>'
        "<p>A survey of Chinese institutions.</p></div>"
        "</main></body></html>"
    )
    assert [r.value for r in readings(page)] == ["French", "English"]


def test_the_nearest_lang_around_the_course_wins() -> None:
    page = _page(
        '<html lang="en"><body><main lang="fr-CA">'
        "<h1>FREN 101 Introduction</h1></main></body></html>"
    )
    assert [r.value for r in readings(page)] == ["French"]


def test_a_content_language_header_when_no_lang_is_declared() -> None:
    page = _page(
        '<html><head><meta http-equiv="Content-Language" content="es, en">'
        "</head><body><main><h1>SPAN 101 Elementary Spanish</h1></main>"
        "</body></html>"
    )
    (reading,) = readings(page)
    assert (reading.value, reading.strategy) == ("Spanish", "content_language")


def test_a_page_that_declares_no_language_gives_none() -> None:
    (reading,) = readings(_course("Introduction to Spanish.", lang=""))
    assert (reading.value, reading.reason) == (None, "no_candidate")


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("en", "English"),
        ("en-US", "English"),
        ("EN_gb", "English"),
        ("zh-Hant", "Chinese"),
        ("x-klingon", "x-klingon"),
        ("  ", None),
    ],
)
def test_a_language_tag_by_its_english_name(
    tag: str, expected: str | None
) -> None:
    assert tag_language(tag) == expected


# --- read from a learning program ----------------------------------------------


def _learning_program(page: Page) -> Reading:
    (occurrence,) = program_occurrences(page)
    return read(occurrence, page)


def _program_page(body: str) -> Page:
    return Page(
        stem="s",
        url="https://catalog.example.edu/programs/spanish-ba",
        soup=parse(
            f'<html lang="en"><body><main><h1>Spanish, B.A.</h1>{body}'
            "<h2>Program Requirements</h2></main></body></html>"
        ),
        platform="",
        profile={},
    )


@pytest.mark.parametrize(
    "name", ["acalog-program-overview", "courseleaf-major-code"]
)
def test_a_learning_program_on_a_page_that_declares_english_is_english(
    name: str,
) -> None:
    reading = _learning_program(program_page(name))
    assert (reading.value, reading.strategy) == ("English", "markup_lang")


def test_a_learning_program_that_says_what_it_is_taught_in() -> None:
    reading = _learning_program(
        _program_page(
            "<p>The program is taught entirely in Spanish, from the first"
            " semester to the capstone.</p>"
        )
    )
    assert (reading.value, reading.strategy) == ("Spanish", "stated")


def test_a_course_the_learning_program_lists_says_nothing_of_its_language() -> (
    None
):
    reading = _learning_program(
        _program_page(
            "<p>Students build fluency in reading, writing and speaking"
            " across the Spanish-speaking world.</p>"
            "<p>Graduates go on to careers in teaching and translation"
            " and to graduate study.</p>"
            "<p>Students complete a capstone project in their final year"
            " of study.</p>"
            "<p>SPAN 301 Advanced Composition. This course is taught"
            " entirely in Spanish.</p>"
        )
    )
    assert (reading.value, reading.strategy) == ("English", "markup_lang")


def test_a_requirement_about_the_learning_programs_courses_is_not_its_language() -> (
    None
):
    reading = _learning_program(
        _program_page(
            "<p>Select 6 hours above 204 of the following. One of the"
            " courses must be taught in Spanish.</p>"
        )
    )
    assert (reading.value, reading.strategy) == ("English", "markup_lang")
