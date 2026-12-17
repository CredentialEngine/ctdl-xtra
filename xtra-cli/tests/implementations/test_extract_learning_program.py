"""ceterms:LearningProgram, the class: which pages are programs, and what a
program is called. Against trimmed pages from real catalogs, and small
pages that hold one signal each."""

from __future__ import annotations

import pytest
from extract_doubles import PROGRAM_FIXTURES, program_page

from implementations.discover_dom import parse
from implementations.discover_rules import LABEL_COURSE
from implementations.extract_learning_program import (
    LEARNING_PROGRAM,
    LEARNING_PROGRAM_TERM,
    generated_id,
    is_program,
    program_identifier,
    program_name,
    program_occurrences,
    program_resource_id,
)
from implementations.extract_run import Page

PROGRAMS = [
    "acalog-minor-empty-description",
    "acalog-program-overview",
    "acalog-program-prerequisites",
    "acalog-requirements-only",
    "courseleaf-emphasis",
    "courseleaf-major-code",
    "courseleaf-minor-requirements-only",
    "courseleaf-nature-of-the-program",
    "courseleaf-program-prose",
    "courseleaf-program-tab",
    "curriqunet-program-summary",
    "elumen-general-education",
    "elumen-program-introtext",
]
NOT_PROGRAMS = [
    "acalog-department",
    "acalog-program-index",
    "courseleaf-programs-section",
    "elumen-department",
]
COURSE_PAGE = "elumen-course-names-its-program"


def test_every_fixture_is_tested_here() -> None:
    names = {path.stem for path in PROGRAM_FIXTURES.glob("*.html")}
    assert names == {*PROGRAMS, *NOT_PROGRAMS, COURSE_PAGE}


@pytest.mark.parametrize("name", PROGRAMS)
def test_a_program_page_is_a_program(name: str) -> None:
    assert is_program(program_page(name))


@pytest.mark.parametrize("name", NOT_PROGRAMS)
def test_a_page_that_lists_or_houses_programs_is_not_one(name: str) -> None:
    assert not is_program(program_page(name))


def test_a_course_page_that_names_its_program_is_not_one() -> None:
    """Its description says "…part of the … program"; that sentence only
    counts on a page discovery doesn't label a course."""
    assert not is_program(program_page(COURSE_PAGE, labels=[LABEL_COURSE]))


def test_general_education_named_first_counts_on_a_course_labelled_page() -> (
    None
):
    page = program_page("elumen-general-education", labels=[LABEL_COURSE])
    assert is_program(page)


# --- one signal at a time ----------------------------------------------------


def _page(
    body: str,
    *,
    url: str = "https://catalog.example.edu/page/1",
    title: str = "",
    labels: list[str] | None = None,
) -> Page:
    html = (
        f"<html><head><title>{title}</title></head><body>{body}</body></html>"
    )
    return Page(
        stem="page",
        url=url,
        soup=parse(html),
        platform="",
        profile={"labels": labels or []},
    )


def _main(heading: str, *paragraphs: str) -> str:
    text = "".join(f"<p>{p}</p>" for p in paragraphs)
    return f"<main><h1>{heading}</h1>{text}</main>"


PLAIN = "Students study the history of the region over four terms of work."
COURSE_LIST = (
    "<table>"
    "<tr><td>HIST 101</td><td>World History I</td><td>3</td></tr>"
    "<tr><td>HIST 102</td><td>World History II</td><td>3</td></tr>"
    "<tr><td>HIST 210</td><td>Historical Methods</td><td>3</td></tr>"
    "</table>"
)


def test_a_page_with_no_signal_is_not_a_program() -> None:
    assert not is_program(_page(_main("History", PLAIN)))


@pytest.mark.parametrize(
    "page",
    [
        _page(
            '<nav class="breadcrumbs">Home › Undergraduate Programs</nav>'
            + _main("History", PLAIN)
        ),
        _page(_main("History", PLAIN), url="https://x.edu/programs/history/"),
        _page(
            _main("History", PLAIN).replace(
                "</main>", "<h2>Program Requirements</h2></main>"
            )
        ),
        _page(
            _main("History", PLAIN).replace("</main>", COURSE_LIST + "</main>")
        ),
        _page(_main("History, Minor", PLAIN)),
        _page(_main("Public History, Area of Emphasis", PLAIN)),
        _page(_main("General Education Requirements", PLAIN)),
        _page(
            _main(
                "History",
                "In this program, students study the history of the region.",
            )
        ),
        _page(
            _main(
                "History",
                "The Public History program prepares students for work in "
                "museums.",
            )
        ),
    ],
    ids=[
        "breadcrumbs",
        "address",
        "section",
        "course-list",
        "minor",
        "emphasis",
        "general-education",
        "in-this-program",
        "the-program",
    ],
)
def test_each_signal_alone_makes_a_program(page: Page) -> None:
    assert is_program(page)


def test_two_course_rows_are_not_a_course_list() -> None:
    two_rows = COURSE_LIST.replace(
        "<tr><td>HIST 210</td><td>Historical Methods</td><td>3</td></tr>", ""
    )
    page = _page(
        _main("History", PLAIN).replace("</main>", two_rows + "</main>")
    )
    assert not is_program(page)


def test_the_program_sentence_counts_only_in_the_opening_paragraphs() -> None:
    later = "The History program offers a capstone in the final term."
    page = _page(_main("History", PLAIN, PLAIN, PLAIN, later))
    assert not is_program(page)


@pytest.mark.parametrize(
    "page",
    [
        _page(
            _main("Department of History", PLAIN),
            url="https://x.edu/programs/1",
        ),
        _page(
            _main("History", PLAIN).replace(
                "</main>", "<h2>Programs</h2></main>"
            ),
            url="https://x.edu/programs/1",
        ),
        _page(_main("History", PLAIN), url="https://x.edu/department/history"),
    ],
    ids=["unit-heading", "programs-section", "unit-address"],
)
def test_a_listing_signal_overrides_a_program_signal(page: Page) -> None:
    assert not is_program(page)


def test_a_program_named_for_its_department_is_a_program() -> None:
    page = _page(
        _main("Department of History, B.A.", PLAIN),
        url="https://x.edu/programs/1",
    )
    assert is_program(page)


def _index(links: int, *, section: bool = False) -> Page:
    items = "".join(
        f'<li><a href="/programs/{n}">History Program Number {n}</a></li>'
        for n in range(links)
    )
    requirements = "<h2>Program Requirements</h2>" if section else ""
    return _page(
        f"<main><h1>History</h1><p>Choose one.</p><ul>{items}</ul>"
        f"{requirements}</main>"
    )


def test_a_page_of_links_to_programs_is_an_index() -> None:
    assert not is_program(_index(10))
    assert is_program(_index(9, section=True))
    assert is_program(_index(10, section=True))


# --- the program's name and id -------------------------------------------------


def test_the_name_is_the_heading_the_title_repeats() -> None:
    page = _page(
        "<main><h1>Overview</h1><h2>History, B.A.</h2></main>",
        title="History, B.A. | Example Catalog",
    )
    assert program_name(page) == "History, B.A."


def test_the_longest_heading_the_title_contains_wins() -> None:
    page = _page(
        "<main><h2>History</h2><h1>History, B.A.</h1></main>",
        title="History, B.A. | Example Catalog",
    )
    assert program_name(page) == "History, B.A."


def test_a_heading_above_the_content_can_name_the_program() -> None:
    page = program_page("courseleaf-nature-of-the-program")
    assert program_name(page) == (
        "Pathophysiology, Rehabilitation & Performance, Ph.D."
    )


def test_a_heading_that_names_the_catalog_is_not_the_program() -> None:
    page = _page(
        "<h1>Catalogs</h1><main><h2>Nursing, B.S.N.</h2></main>",
        title="Program: Nursing, B.S.N. - Catalogs",
    )
    assert program_name(page) == "Nursing, B.S.N."


def test_without_a_heading_the_title_repeats_the_first_one_is_the_name() -> (
    None
):
    page = _page("<main><h2>History, B.A.</h2></main>", title="Example")
    assert program_name(page) == "History, B.A."


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Anthropology, B.A.", "program-anthropology-b.a."),
        (
            "Dance – Performance Art – AA Degree",
            "program-dance-performance-art-aa-degree",
        ),
        ("Nursing - Bachelor's Degrees", "program-nursing---bachelors-degrees"),
    ],
)
def test_the_generated_id_is_the_normalized_name(
    name: str, expected: str
) -> None:
    assert generated_id(name) == expected


def test_the_generated_id_is_cut_at_100_characters() -> None:
    assert generated_id("word " * 40) == ("program-" + "word-" * 18 + "wo")
    assert len(generated_id("word " * 40)) == 100


def test_a_printed_program_code_is_not_the_identifier() -> None:
    page = program_page("courseleaf-major-code")
    assert program_identifier(page).startswith("program-")


def test_the_identifier_is_otherwise_the_generated_id() -> None:
    page = program_page("acalog-program-overview")
    assert (
        program_identifier(page) == "program-applied-communication-studies-m.a."
    )


def test_a_page_with_no_heading_and_no_code_has_no_id() -> None:
    page = _page("<main><p>Text.</p></main>")
    assert program_identifier(page) is None
    (occurrence,) = program_occurrences(
        _page(_main("", PLAIN), url="https://x.edu/programs/1")
    )
    assert program_resource_id(occurrence, page, "catalog-x") is None


def test_the_resource_id_is_the_catalog_and_the_identifier() -> None:
    page = program_page("courseleaf-emphasis")
    (occurrence,) = program_occurrences(page)
    assert (
        program_resource_id(occurrence, page, "catalog-x")
        == "catalog-x_program-abdomen-extendedobgyn-emphasis"
    )


# --- the occurrence ------------------------------------------------------------


def test_a_program_page_is_one_whole_page_occurrence_of_the_class() -> None:
    page = program_page("courseleaf-program-tab")
    (occurrence,) = program_occurrences(page)
    assert occurrence.is_whole_page
    assert occurrence.term == LEARNING_PROGRAM_TERM
    assert occurrence.element.name == "main"
    assert page.soup.select_one(occurrence.css_path) is occurrence.element


def test_a_page_that_is_not_a_program_has_no_occurrence() -> None:
    assert program_occurrences(program_page("acalog-department")) == []


def test_the_class_reads_every_page_discovery_profiled() -> None:
    assert LEARNING_PROGRAM.term == "ceterms:LearningProgram"
    assert LEARNING_PROGRAM.page_label is None
