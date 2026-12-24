"""ceterms:identifier, read from a course or a learning program, against
pages from real catalogs.

Every expected course value below is the code the page prints without its
spaces, which is what the Golden Dataset Studio's reviewers accepted on
each of these platforms. A learning program's is the code it prints, else
`program-` and its normalized name, as the reviewers accepted too.
"""

from __future__ import annotations

import pytest
from extract_doubles import fixture_page, program_page

from implementations.discover_dom import parse
from implementations.extract.ceterms.ceterms_identifier import (
    PROPERTY,
    READERS,
    STRATEGY_GENERATED_ID,
    read,
)
from implementations.extract_course import (
    address_identifier,
    course_occurrences,
    course_resource_id,
)
from implementations.extract_learning_program import (
    program_occurrences,
    program_resource_id,
)
from implementations.extract_run import REASON_NO_CANDIDATE, Page


def test_the_module_declares_its_ctdl_property() -> None:
    assert PROPERTY == "ceterms:identifier"


def test_course_supports_naive_and_openai() -> None:
    assert set(READERS["ceterms:Course"]) == {"naive", "openai", "claude"}


def test_it_is_read_from_courses_and_learning_programs() -> None:
    assert set(READERS["ceterms:LearningProgram"]) == {
        "naive",
        "openai",
        "claude",
    }


def identifiers(page: Page) -> list[str | None]:
    return [read(o, page).value for o in course_occurrences(page)]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        # Acalog: "COMM 79073 - (was ACOM 7390) Introduction to…"; the
        # former number is not the course's code.
        ("acalog-course", ["COMM79073"]),
        ("acalog-course-former-number", ["HHPR17001"]),
        ("acalog-course-letter-suffix", ["ECEG8000V"]),
        # "Administrative Law - LAWW 65043": the code after the title.
        ("acalog-course-code-after-title", ["LAWW65043"]),
        # "HNRS 103H1": a digit after the letter is still the code's.
        ("acalog-course-honors-number", ["HNRS103H1"]),
        # CourseLeaf: "PHAR 191.  Title.  1 Hour." in each block.
        (
            "courseleaf-courseblocks",
            [
                "PHAR191",
                "PHAR199",
                "PHAR410",
                "PHAR415",
                "PHAR420",
                "PHAR497",
                "PHAR498",
            ],
        ),
        ("courseleaf-detail-code", ["SOC200", "SOC200H", "SOC280"]),
        # CurriQunet: the subject and number are spans of their own.
        ("curriqunet-courses", ["PSYCC1000", "PSYC1B", "PSYC2"]),
        ("curriqunet-units-in-title", ["ENGL6", "ENGL8"]),
        # eLumen: "AJ 101:" above the title; the colon is not the code's.
        ("elumen-course", ["AJ101"]),
        ("elumen-course-name-paragraph", ["APPRB48G"]),
    ],
)
def test_the_code_without_its_spaces(name: str, expected: list[str]) -> None:
    assert identifiers(fixture_page(name)) == expected


def _page(html: str, url: str = "https://catalog.example.edu/s") -> Page:
    return Page(
        stem="s",
        url=url,
        soup=parse(html),
        platform="",
        profile={},
    )


def test_only_whitespace_goes_a_section_hyphen_stays() -> None:
    page = _page("<main><h1>NUR\xa0741-A  Health Care Practicum</h1></main>")
    assert identifiers(page) == ["NUR741-A"]


def test_a_course_with_no_code_and_no_course_in_its_address_has_none() -> None:
    page = _page("<main><h1>Solar Energy</h1></main>")
    (reading,) = (read(o, page) for o in course_occurrences(page))
    assert (reading.value, reading.reason) == (None, "no_candidate")


def test_it_is_the_code_the_resource_id_is_made_of() -> None:
    page = fixture_page("courseleaf-courseblocks")
    for occurrence in course_occurrences(page):
        resource_id = course_resource_id(occurrence, page, "c")
        assert resource_id == f"c_{read(occurrence, page).value}"


TRAINING = "https://training.example.edu/portal/training?cmd=catalog&course="


def test_a_course_with_no_code_is_known_by_its_page_address() -> None:
    page = _page(
        "<main><h1>Python Programming for Data Science 2</h1></main>",
        url=f"{TRAINING}109497",
    )
    (occurrence,) = course_occurrences(page)
    reading = read(occurrence, page)
    assert (reading.value, reading.strategy) == ("109497", "page_address")
    assert course_resource_id(occurrence, page, "c") == "c_109497"


def test_a_printed_code_comes_before_the_address() -> None:
    page = _page(
        "<main><h1>ABCD 7001 - Example Concepts</h1></main>",
        url=f"{TRAINING}109497",
    )
    assert identifiers(page) == ["ABCD7001"]


def test_a_block_on_a_page_of_courses_is_not_named_by_the_address() -> None:
    """Every block shares the page's address, so it names none of them."""
    page = fixture_page("courseleaf-courseblocks")
    page = Page(
        stem=page.stem,
        url=f"{TRAINING}109497",
        soup=page.soup,
        platform=page.platform,
        profile=page.profile,
    )
    for occurrence in course_occurrences(page):
        assert address_identifier(occurrence, page) is None


# --- read from a learning program ----------------------------------------------


def _learning_program(page: Page):
    (occurrence,) = program_occurrences(page)
    return read(occurrence, page)


def test_a_printed_program_code_is_not_the_learning_programs_identifier() -> (
    None
):
    reading = _learning_program(program_page("courseleaf-major-code"))
    assert reading.value.startswith("program-")
    assert reading.strategy == STRATEGY_GENERATED_ID


def test_otherwise_it_is_program_and_the_normalized_name() -> None:
    reading = _learning_program(program_page("acalog-program-overview"))
    assert reading.value == "program-applied-communication-studies-m.a."
    assert reading.raw_text == "Applied Communication Studies, M.A."
    assert reading.strategy == STRATEGY_GENERATED_ID


@pytest.mark.parametrize(
    "name",
    ["acalog-program-overview", "courseleaf-major-code", "courseleaf-emphasis"],
)
def test_the_identifier_is_the_one_the_resource_id_is_made_from(
    name: str,
) -> None:
    page = program_page(name)
    (occurrence,) = program_occurrences(page)
    assert program_resource_id(occurrence, page, "catalog-x") == (
        f"catalog-x_{read(occurrence, page).value}"
    )


def test_a_learning_program_with_no_code_and_no_name_has_no_identifier() -> (
    None
):
    page = Page(
        stem="s",
        url="https://catalog.example.edu/programs/history",
        soup=parse("<html><body><main><p>Text.</p></main></body></html>"),
        platform="",
        profile={},
    )
    reading = _learning_program(page)
    assert (reading.value, reading.reason) == (None, REASON_NO_CANDIDATE)
