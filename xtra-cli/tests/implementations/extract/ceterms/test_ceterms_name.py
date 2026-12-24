"""ceterms:name, read from a course or a learning program, against headings
and pages from real catalogs.

Every expected value below is one the Golden Dataset Studio's reviewers
accepted, or the title the page prints when they didn't review it.
"""

from __future__ import annotations

import pytest
from extract_doubles import fixture_page, program_page

from implementations.discover_dom import parse
from implementations.extract.ceterms.ceterms_name import (
    PROPERTY,
    READERS,
    STRATEGY_NAME_HEADING,
    is_code_only,
    read,
    split_name,
)
from implementations.extract_course import course_occurrences as occurrences
from implementations.extract_learning_program import program_occurrences
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
    Occurrence,
    Page,
    Reading,
)


def test_the_module_declares_its_ctdl_property() -> None:
    assert PROPERTY == "ceterms:name"


def test_it_is_read_from_courses_and_learning_programs() -> None:
    assert set(READERS["ceterms:LearningProgram"]) == {
        "naive",
        "openai",
        "claude",
    }


def test_course_supports_naive_and_openai() -> None:
    assert set(READERS["ceterms:Course"]) == {"naive", "openai", "claude"}


# --- split_name --------------------------------------------------------------


@pytest.mark.parametrize(
    ("heading", "name"),
    [
        # CourseLeaf classic: code, title and hours on one line.
        ("LAW\xa0604.  Natural Resources.  3 Hours.", "Natural Resources"),
        # A section letter after a hyphen is part of the code, not the name.
        ("NUR 741-A Health Care Practicum", "Health Care Practicum"),
        ("CAHS 690. Teaching Practicum. 1-3 Hours.", "Teaching Practicum"),
        # The publisher wrote hours into the title itself; only the
        # heading's own credits go.
        (
            "PHAR 199.  Orientation to Pharmacy 1-2 Hr.  1,2 Hour.",
            "Orientation to Pharmacy 1-2 Hr",
        ),
        # Acalog: "CODE - Title", with a former number sometimes.
        (
            (
                "COMM 79073\xa0-\xa0(was ACOM 7390) Introduction to Applied "
                "Communication Studies"
            ),
            "Introduction to Applied Communication Studies",
        ),
        (
            "HHPR 17001\xa0-\xa0(Was 1170)  C P R ",
            "C P R",
        ),
        (
            (
                "ECEG 8000V\xa0-\xa0Electrical and Computer Engineering "
                "Master's Thesis"
            ),
            "Electrical and Computer Engineering Master's Thesis",
        ),
        # CourseLeaf detail theme: code, then title, a space between.
        (
            "SOC\xa0200\xa0 \xa0Understanding Society (CT)",
            "Understanding Society (CT)",
        ),
        # Credits in parentheses after the title.
        (
            "PSYC C1000 - Introduction to Psychology (3.0)",
            "Introduction to Psychology",
        ),
        # A period the title itself ends with is kept: only the one
        # before the credits separates.
        (
            "HIST 58033\xa0-\xa0Seminar in United States History.",
            "Seminar in United States History.",
        ),
        # UALR's Law School prints the code after the title.
        ("Administrative Law\xa0-\xa0LAWW 65043", "Administrative Law"),
        (
            "Workers’ Compensation\xa0-\xa0LAWW 64932",
            "Workers’ Compensation",
        ),
        # And its Honors numbers end in a digit after the letter.
        (
            "HNRS 101H1\xa0-\xa0(was SCHL 1101) Scholars Colloquium I",
            "Scholars Colloquium I",
        ),
    ],
)
def test_a_combined_heading_gives_its_title(heading: str, name: str) -> None:
    assert split_name(heading, combined=True) == name


def test_an_empty_title_gives_nothing_not_the_credits() -> None:
    """WVU prints LAW 793 with no title at all."""
    assert split_name("LAW\xa0793.  .  1-6 Hours.", combined=True) == ""


@pytest.mark.parametrize(
    "title",
    [
        "United States History since 1865 - Honors",
        "Skills Lab 922L",
        "19Th Century Literature",
        "Child Development: The First Three Years",
        "LEGAL/ETHIC ASP COUNS & STU PE",
        "African American Women in the U.S.",
        "Early Childhood Education - Pre-K",
    ],
)
def test_a_title_keeps_what_it_prints(title: str) -> None:
    """No splitting on " - " or ":", no trailing digits lost, no recasing."""
    assert split_name(title, combined=True) == title
    assert split_name(title, combined=False) == title


def test_a_title_only_element_is_only_collapsed() -> None:
    assert (
        split_name("  Juvenile   Procedures ", combined=False)
        == "Juvenile Procedures"
    )


def test_a_bare_trailing_number_is_part_of_the_title() -> None:
    assert split_name("MATH 102 Calculus 2", combined=True) == "Calculus 2"


@pytest.mark.parametrize("text", ["AJ 101:", "PSYC 1B", "LAW\xa0604."])
def test_a_code_alone_is_code_only(text: str) -> None:
    assert is_code_only(text)


def test_a_title_is_not_code_only() -> None:
    assert not is_code_only("Skills Lab 922L")


# --- read, on real pages -------------------------------------------------


def names(page: Page) -> list[tuple[str | None, str]]:
    """(name, strategy) per course, or (None, why) when there is none."""
    return [
        (reading.value, reading.reason or reading.strategy)
        for reading in (read(o, page) for o in occurrences(page))
    ]


def test_acalog_reads_the_preview_title() -> None:
    assert names(fixture_page("acalog-course")) == [
        ("Introduction to Applied Communication Studies", "profile_title")
    ]


def test_acalog_reads_a_code_with_a_letter_suffix() -> None:
    """UALR's own rule left all 222 of these empty."""
    assert names(fixture_page("acalog-course-letter-suffix")) == [
        (
            "Electrical and Computer Engineering Master’s Thesis",
            "profile_title",
        )
    ]


def test_acalog_reads_a_title_printed_before_its_code() -> None:
    """UALR's Law School: "Administrative Law - LAWW 65043"."""
    assert names(fixture_page("acalog-course-code-after-title")) == [
        ("Administrative Law", "profile_title")
    ]


def test_acalog_reads_an_honors_number() -> None:
    assert names(fixture_page("acalog-course-honors-number")) == [
        ("Scholars Colloquium II", "profile_title")
    ]


def test_acalog_drops_a_former_number_whatever_its_case() -> None:
    assert names(fixture_page("acalog-course-former-number")) == [
        ("C P R", "profile_title")
    ]


def test_courseleaf_reads_every_block_title() -> None:
    assert [
        value for value, _ in names(fixture_page("courseleaf-courseblocks"))
    ] == [
        "First-Year Seminar",
        "Orientation to Pharmacy 1-2 Hr",
        "Pathophysiology Behind Drug-Induced Diseases",
        "Introduction to Pharmaceutical and Cosmetic Compounding",
        "Introduction to Herbs in Medicine",
        "Research",
        "Honors",
    ]


def test_a_courseleaf_block_with_no_title_has_no_name() -> None:
    assert names(fixture_page("courseleaf-empty-title")) == [
        ("Natural Resources", "profile_title"),
        (None, "empty_title"),
    ]


def test_the_courseleaf_detail_theme_keeps_its_designation() -> None:
    assert names(fixture_page("courseleaf-detail-code")) == [
        ("Understanding Society (CT)", "profile_title"),
        ("Understanding Society Hon (CT)", "profile_title"),
        ("Special Topics", "profile_title"),
    ]


def test_curriqunet_reads_the_title_span_alone() -> None:
    assert names(fixture_page("curriqunet-courses")) == [
        ("Introduction to Psychology", "profile_title"),
        ("Biological Psychology", "profile_title"),
        ("Research Methods", "profile_title"),
    ]


def test_elumen_reads_the_course_header_not_the_hidden_page_heading() -> None:
    assert names(fixture_page("elumen-course")) == [
        ("Introduction to Administration of Justice", "profile_title")
    ]


# Catalogs the Studio never saw, of the same platforms: the profile holds
# each platform's other themes too.


def test_the_courseleaf_detail_theme_with_a_title_of_its_own() -> None:
    """The code is alone in .detail-code; the title is in .detail-title."""
    assert names(fixture_page("courseleaf-detail-title")) == [
        ("Quality Control", "profile_title"),
        ("Project Management", "profile_title"),
    ]


def test_an_elumen_title_printed_as_a_paragraph_beside_the_code() -> None:
    assert names(fixture_page("elumen-course-name-paragraph")) == [
        (
            "Work Experience Education/Internship Digital Marketer",
            "profile_title",
        )
    ]


def test_curriqunet_units_inside_the_title_span_are_dropped() -> None:
    assert names(fixture_page("curriqunet-units-in-title")) == [
        ("Creative Writing", "profile_title"),
        ("British Literature I", "profile_title"),
    ]


# --- read, with no platform: the generic strategies alone ------------------


def test_a_page_with_no_platform_reads_its_title_class() -> None:
    """training-uark runs on Slate, which discovery doesn't fingerprint."""
    assert names(fixture_page("slate-course")) == [
        ("Solar Energy", "title_class")
    ]


def test_elumen_without_its_profile_reads_the_heading_beside_the_code() -> None:
    assert names(fixture_page("elumen-course", platform="")) == [
        ("Introduction to Administration of Justice", "heading_beside_code")
    ]


def test_acalog_without_its_profile_reads_the_first_heading() -> None:
    assert names(fixture_page("acalog-course", platform="")) == [
        ("Introduction to Applied Communication Studies", "first_heading")
    ]


def test_courseleaf_without_its_profile_reads_the_title_class() -> None:
    assert names(fixture_page("courseleaf-empty-title", platform="")) == [
        ("Natural Resources", "title_class"),
        (None, "empty_title"),
    ]


def test_a_block_whose_title_no_class_names_reads_its_code_line() -> None:
    """Marshall's spans hold the title; nothing calls them a title."""
    assert names(fixture_page("courseleaf-detail-code", platform="")) == [
        ("Understanding Society (CT)", "code_line"),
        ("Understanding Society Hon (CT)", "code_line"),
        ("Special Topics", "code_line"),
    ]


# --- read, edge cases --------------------------------------------------------


def _whole_page(html: str, **profile) -> tuple[Occurrence, Page]:
    page = Page(
        stem="s",
        url="https://catalog.example.edu/s",
        soup=parse(html),
        platform="",
        profile=profile,
    )
    (occurrence,) = occurrences(page)
    return occurrence, page


def test_the_page_name_is_the_last_resort_on_a_one_course_page() -> None:
    occurrence, page = _whole_page(
        "<main><p>Text only.</p></main>",
        h1="",
        title="Welding Basics | Example College",
    )
    reading = read(occurrence, page)
    assert (reading.value, reading.strategy) == ("Welding Basics", "page_name")


def test_a_heading_styled_display_none_is_never_the_name() -> None:
    occurrence, page = _whole_page(
        '<main><div style="display: none"><h1>2026-2027 Catalog</h1></div>'
        "<h2>Welding Basics</h2></main>"
    )
    reading = read(occurrence, page)
    assert (reading.value, reading.strategy) == (
        "Welding Basics",
        "first_heading",
    )


def test_the_site_name_is_never_a_course_name() -> None:
    occurrence, page = _whole_page(
        '<head><meta property="og:site_name" content="Example Catalog">'
        "</head><main><h1>Example Catalog</h1></main>"
    )
    reading = read(occurrence, page)
    assert reading.value is None
    assert reading.reason == "rejected:site_name"


def test_a_heading_too_long_to_be_a_title_is_passed_over() -> None:
    long = "word " * 40
    occurrence, page = _whole_page(
        f"<main><h2>{long}</h2><h3>Short Title</h3></main>"
    )
    assert read(occurrence, page).value is None


def test_nothing_to_read_says_so() -> None:
    occurrence, page = _whole_page("<main><p>No heading.</p></main>")
    reading = read(occurrence, page)
    assert reading.value is None
    assert reading.reason == "no_candidate"


def test_a_title_element_holding_only_the_code_is_code_only() -> None:
    page = Page(
        stem="s",
        url="u",
        soup=parse(
            '<main><div class="courseblock"><p class="courseblocktitle">'
            "LAW 793.</p></div></main>"
        ),
        platform="courseleaf",
        profile={},
    )
    (occurrence,) = occurrences(page)
    assert read(occurrence, page).reason == "code_only"


def test_a_code_with_a_section_letter_alone_is_code_only() -> None:
    assert is_code_only("NUR 741-A")
    assert not is_code_only("NUR 741-A Health Care Practicum")


# --- read from a learning program ----------------------------------------------


def _learning_program(name: str) -> Reading:
    page = program_page(name)
    (occurrence,) = program_occurrences(page)
    return read(occurrence, page)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("acalog-program-overview", "Applied Communication Studies, M.A."),
        ("courseleaf-emphasis", "Abdomen-Extended/OBGYN, Emphasis"),
        # The page's h1 sits above the content, which opens on section
        # labels.
        (
            "courseleaf-nature-of-the-program",
            "Pathophysiology, Rehabilitation & Performance, Ph.D.",
        ),
        ("curriqunet-program-summary", "Dance – Performance Art – AA Degree"),
        ("elumen-program-introtext", "Administration of Justice AA"),
    ],
)
def test_a_learning_program_is_named_by_its_heading(
    name: str, expected: str
) -> None:
    reading = _learning_program(name)
    assert reading.value == expected
    assert reading.strategy == STRATEGY_NAME_HEADING


def test_the_learning_program_name_points_at_its_heading() -> None:
    reading = _learning_program("acalog-program-overview")
    assert reading.css_path.endswith("h1:nth-of-type(1)")


def test_a_learning_program_without_a_heading_has_no_name() -> None:
    page = Page(
        stem="s",
        url="https://catalog.example.edu/programs/history",
        soup=parse("<html><body><main><p>Text.</p></main></body></html>"),
        platform="",
        profile={},
    )
    (occurrence,) = program_occurrences(page)
    reading = read(occurrence, page)
    assert reading.value is None
    assert reading.reason == REASON_NO_CANDIDATE
