"""A course's or a learning program's credits, against pages from real
catalogs.

The fixtures are trimmed crawl pages. The inline pages below keep only the
markup and text that matter, copied from the page named above each.
"""

from __future__ import annotations

import pytest
from extract_doubles import fixture_page, program_page

from implementations.discover_dom import parse
from implementations.extract_course import course_code, course_occurrences
from implementations.extract_credit import (
    REASON_CLOCK_HOURS,
    REASON_RANGE,
    REASON_SINGLE,
    STRATEGY_AMOUNT_HOURS,
    STRATEGY_AMOUNT_UNIT,
    STRATEGY_CLOCK_HOURS,
    STRATEGY_LABEL,
    STRATEGY_PLATFORM_SPOT,
    STRATEGY_REQUIRED_TOTAL,
    STRATEGY_REQUIRES_STATEMENT,
    STRATEGY_TITLE_TAIL,
    STRATEGY_TOTAL_LINE,
    STRATEGY_TOTAL_STATEMENT,
    course_credits,
    credit_number,
    learning_program_credits,
    read_part,
)
from implementations.extract_learning_program import program_occurrences
from implementations.extract_run import REASON_NO_CANDIDATE, Page


def credits_of(page: Page) -> dict:
    """{code: (value, min, max, unit)} for every course on the page."""
    out = {}
    for occurrence in course_occurrences(page):
        reading = course_credits(occurrence, page)
        out[course_code(occurrence, page)] = (
            None
            if reading is None
            else (reading.value, reading.min, reading.max, reading.unit)
        )
    return out


def one_course(html: str, platform: str = ""):
    page = Page(
        stem="s",
        url="https://x.edu/c",
        soup=parse(html),
        platform=platform,
        profile={},
    )
    [occurrence] = course_occurrences(page)
    return course_credits(occurrence, page), occurrence, page


@pytest.mark.parametrize(
    ("printed", "number"),
    [
        ("3", 3),
        ("3.0", 3),
        ("0.5", 0.5),
        (".5", 0.5),
        ("2.5", 2.5),
        ("Three", 3),
        ("twelve", 12),
        (4, 4),
        ("three hours", None),
        (True, None),
    ],
)
def test_a_printed_amount_is_a_number_that_keeps_its_fraction(
    printed, number
) -> None:
    assert credit_number(printed) == number


def test_courseleaf_title_tails_wvu() -> None:
    # https://catalog.wvu.edu/undergraduate/schoolofpharmacy/
    got = credits_of(fixture_page("courseleaf-courseblocks"))
    assert got["PHAR 191"] == (None, "1", "3", "Hours")  # 1-3 Hours.
    assert got["PHAR 199"] == (
        None,
        "1",
        "2",
        "Hour",
    )  # 1,2 Hour.: a choice is a range
    assert got["PHAR 410"] == ("3", None, None, "Hours")


def test_curriqunet_parentheses_have_the_unit_credit_ccsf() -> None:
    # https://ccsf.curricunet.com/catalog/iq/courses/3/144
    got = credits_of(fixture_page("curriqunet-courses"))
    assert set(got.values()) == {("3.0", None, None, "credit")}


def test_elumen_header_line_avc() -> None:
    # https://avc.elumenapp.com/catalog/2026-27/course/aj101
    assert credits_of(fixture_page("elumen-course")) == {
        "AJ 101": ("3.0", None, None, "Units")
    }


def test_acalog_words_ualr() -> None:
    # https://catalog.ualr.edu/preview_course_nopop.php?catoid=42&coid=131071
    assert credits_of(fixture_page("acalog-course")) == {
        "COMM 79073": ("Three", None, None, "credit hours")
    }


def test_acalog_law_label_is_not_the_course_number_ualr() -> None:
    # "Administrative Law - LAWW 65043 Credits Hours: 3"
    page = fixture_page("acalog-course-code-after-title")
    [occurrence] = course_occurrences(page)
    reading = course_credits(occurrence, page)
    assert (reading.value, reading.unit, reading.strategy) == (
        "3",
        "Credits Hours",
        STRATEGY_LABEL,
    )


def test_a_course_that_prints_no_credits_has_none_atu() -> None:
    # https://catalog.atu.edu/courses/bas/: credits are only in the code
    assert set(
        credits_of(fixture_page("courseleaf-detail-title")).values()
    ) == {None}


@pytest.mark.parametrize(
    ("source", "html", "platform", "expected", "strategy"),
    [
        (
            "Marshall THE 486",
            (
                '<div class="courseblock"><p class="courseblocktitle">THE 486 Independent Study'
                '<span class="credits"><strong>1-4 Credit hours </strong></span></p></div>'
            ),
            "courseleaf",
            (None, "1", "4", "Credit hours"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "WVU CE 361",
            (
                '<div class="courseblock"><p class="courseblocktitle"><strong>'
                "CE 361.&nbsp; Structural Analysis 1.&nbsp; 3,4 Hours.</strong></p></div>"
            ),
            "courseleaf",
            (None, "3", "4", "Hours"),
            STRATEGY_TITLE_TAIL,
        ),
        (
            "AVC AERO 199",
            (
                "<main><h1>AERO 199: Work Experience Education</h1>"
                '<p class="header-x-meta">1.0 - 8.0 Units</p></main>'
            ),
            "elumen",
            (None, "1.0", "8.0", "Units"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "AVC AJ 911",
            '<main><h1>AJ 911: Beginning Health and Fitness</h1><p class="header-x-meta">0.0 Units</p></main>',
            "elumen",
            ("0.0", None, None, "Units"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "CCSF ADMJ 71",
            (
                '<div class="course-summary-wrapper"><span class="course-subject">ADMJ</span> - '
                '<span class="course-number">71</span> Student Campus Patrol Work Experience '
                '<span class="course-unit-range">(1.0-3.0)</span></div>'
            ),
            "curriqunet",
            (None, "1.0", "3.0", "credit"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "UALR GEOL 49901",
            (
                "<main><h1>GEOL 49901 - Special Topics</h1>"
                "<p>One, two, three, or four credit hours.</p></main>"
            ),
            "acalog",
            (None, "One", "four", "credit hours"),
            STRATEGY_AMOUNT_UNIT,
        ),
        (
            "Pueblo ART 1112",
            (
                "<main><h1>ART 1112 - Art History Renaissance to 1900: GT-AH1</h1>"
                "<strong>Credit(s):</strong> 3<strong>Lecture Hour(s):</strong> 3</main>"
            ),
            "acalog",
            ("3", None, None, "Credit(s)"),
            STRATEGY_LABEL,
        ),
        (
            "BCC LRNRE 286",
            (
                '<div class="courseblock"><b>LRNRE 286 Study Strategies and Learning Differences</b>'
                ".5 - 2 Units, 1.5 - 6 hours lab, (P/NP)</div>"
            ),
            "",
            (None, ".5", "2", "Units"),
            STRATEGY_AMOUNT_UNIT,
        ),
        (
            "Atlantic Cape AVIT 101",
            (
                "<main><h1>AVIT101: Experiential Flight</h1>"
                "<p>Credits 1</p><p>Lab/Clinical/Field Study Hours 1</p><p>Lecture Hours 1</p></main>"
            ),
            "",
            ("1", None, None, "Credits"),
            STRATEGY_LABEL,
        ),
        (
            "ATU AGPS 3044: contact hours, a known miss",
            (
                "<main><h1>AGPS 3044 Plant Propagation</h1>"
                "<p>Lecture three hours, laboratory two hours.</p></main>"
            ),
            "",
            ("three", None, None, "hours"),
            STRATEGY_AMOUNT_HOURS,
        ),
    ],
)
def test_real_credit_text(source, html, platform, expected, strategy) -> None:
    reading, _, _ = one_course(html, platform)
    assert (
        reading.value,
        reading.min,
        reading.max,
        reading.unit,
    ) == expected, source
    assert reading.strategy == strategy, source


def test_a_number_too_big_for_credits_is_not_read() -> None:
    # UALR MATH 40036 prints no credits; its description has "(420 hours)".
    reading, _, _ = one_course(
        "<main><h1>MATH 40036 - Internship</h1><p>A field component of a minimum of "
        "12 weeks (420 hours) of internship in a classroom setting.</p></main>"
    )
    assert reading is None


def test_each_part_says_why_it_is_empty() -> None:
    _, occurrence, page = one_course(
        '<div class="courseblock"><p class="courseblocktitle">'
        "WMAN 696.  Graduate Seminar.  1-3 Hours.</p></div>",
        "courseleaf",
    )
    value = read_part(occurrence, page, "value")
    low = read_part(occurrence, page, "min")
    assert (value.value, value.reason, value.raw_text) == (
        None,
        REASON_RANGE,
        "1-3 Hours.",
    )
    assert (low.value, low.reason) == ("1", "")

    _, occurrence, page = one_course(
        '<div class="courseblock"><p class="courseblocktitle">LAW 683.  Essay Writing Workshop 2.  1 Hour.</p></div>',
        "courseleaf",
    )
    assert read_part(occurrence, page, "max").reason == REASON_SINGLE

    _, occurrence, page = one_course(
        "<main><h1>BAS 4253 Something</h1><p>No numbers.</p></main>"
    )
    assert read_part(occurrence, page, "value").reason == REASON_NO_CANDIDATE


# --- a learning program's credits ------------------------------------------


def one_learning_program(body: str):
    page = Page(
        stem="s",
        url="https://catalog.example.edu/programs/history",
        soup=parse(f"<html><body><main>{body}</main></body></html>"),
        platform="",
        profile={},
    )
    [occurrence] = program_occurrences(page)
    return learning_program_credits(occurrence, page), occurrence, page


def _parts(reading) -> tuple:
    return (reading.value, reading.min, reading.max, reading.unit)


@pytest.mark.parametrize(
    ("name", "expected", "strategy"),
    [
        # "120 minimum total hours" in the requirements' prose.
        (
            "acalog-requirements-only",
            ("120", None, None, "hours"),
            STRATEGY_TOTAL_STATEMENT,
        ),
        # The requirements table's last row, "Total Hours 122".
        (
            "courseleaf-major-code",
            ("122", None, None, "Hours"),
            STRATEGY_TOTAL_LINE,
        ),
        # "Total : 30.0" under a table whose column heading is "UNITS".
        (
            "curriqunet-program-summary",
            ("30.0", None, None, "UNITS"),
            STRATEGY_TOTAL_LINE,
        ),
        # The heading's "(Total 18)", counted in the terms' "Credits".
        (
            "elumen-program-introtext",
            ("18", None, None, "Credits"),
            STRATEGY_TOTAL_STATEMENT,
        ),
        # "This degree program requires a minimum of 32 credit hours".
        (
            "courseleaf-program-tab",
            ("32", None, None, "credit hours"),
            STRATEGY_REQUIRES_STATEMENT,
        ),
    ],
)
def test_real_learning_program_totals(name, expected, strategy) -> None:
    page = program_page(name)
    [occurrence] = program_occurrences(page)
    reading = learning_program_credits(occurrence, page)
    assert _parts(reading) == expected
    assert reading.strategy == strategy


def test_a_learning_program_page_without_a_total_has_none() -> None:
    page = program_page("acalog-program-overview")
    [occurrence] = program_occurrences(page)
    assert learning_program_credits(occurrence, page) is None


def test_a_range_total_is_the_minimum_and_the_maximum() -> None:
    reading, _, _ = one_learning_program(
        "<table><tr><td>Total Credit Hours</td><td>32-36</td></tr></table>"
    )
    assert _parts(reading) == (None, "32", "36", "Credit Hours")


def test_what_the_whole_learning_program_requires_outranks_any_total() -> None:
    reading, _, _ = one_learning_program(
        "<p>A minimum of 120 credit hours are required for this major.</p>"
        "<table><tr><td>Total Credit Hours</td><td>121</td></tr></table>"
    )
    assert _parts(reading) == ("120", None, None, "credit hours")
    assert reading.strategy == STRATEGY_REQUIRED_TOTAL


def test_the_largest_total_is_the_whole_learning_programs() -> None:
    # A part's total is printed too: the major's courses, a term's plan.
    reading, _, _ = one_learning_program(
        "<p>Students must complete 73 credit hours in music.</p>"
        "<table><tr><td>Total Credit Hours</td><td>18</td></tr></table>"
        "<table><tr><td>Total Credit Hours</td><td>121</td></tr></table>"
    )
    assert reading.value == "121"


def test_hours_of_a_part_are_not_a_total() -> None:
    reading, _, _ = one_learning_program(
        "<p>The concentration requires 9 hours of art history.</p>"
    )
    assert reading is None


def test_hours_of_coursework_are_the_whole() -> None:
    reading, _, _ = one_learning_program(
        "<p>The certificate consists of 17-20 hours of coursework.</p>"
    )
    assert _parts(reading) == (None, "17", "20", "hours")


def test_a_number_and_total_in_neighbouring_cells_are_not_a_statement() -> None:
    reading, _, _ = one_learning_program(
        "<table><tr><td>HIST 101</td><td>3</td></tr>"
        "<tr><td>Total Credit Hours</td><td>9</td></tr></table>"
    )
    assert reading.value == "9"
    assert reading.strategy == STRATEGY_TOTAL_LINE


def test_clock_hours_give_the_unit_and_no_credit_amount() -> None:
    # A noncredit certificate's table counts HOURS: "Total : 1020.0".
    reading, occurrence, page = one_learning_program(
        "<div>HOURS</div><div>Total : 1020.0</div>"
    )
    assert _parts(reading) == (None, None, None, "HOURS")
    assert reading.strategy == STRATEGY_CLOCK_HOURS
    assert read_part(occurrence, page, "unit").value == "HOURS"
    value = read_part(occurrence, page, "value")
    assert (value.value, value.reason) == (None, REASON_CLOCK_HOURS)


def test_a_clock_hour_range_is_no_credit_amount_either() -> None:
    reading, _, _ = one_learning_program(
        "<div>HOURS</div><div>Total : 175.0- 350.0</div>"
    )
    assert _parts(reading) == (None, None, None, "HOURS")


def test_a_credit_total_outranks_clock_hours() -> None:
    reading, _, _ = one_learning_program(
        "<div>UNITS</div><div>Total : 9.5</div><div>Total : 1020.0</div>"
    )
    assert _parts(reading) == ("9.5", None, None, "UNITS")


def test_a_semester_total_is_not_a_total_line() -> None:
    reading, _, _ = one_learning_program(
        "<table><tr><td>Semester Total</td><td>15</td></tr></table>"
    )
    assert reading is None


def test_each_part_of_a_learning_programs_credits_is_read() -> None:
    _, occurrence, page = one_learning_program(
        "<p>The degree requires a total of 121-123 hours.</p>"
    )
    value = read_part(occurrence, page, "value")
    assert (value.value, value.reason) == (None, REASON_RANGE)
    assert read_part(occurrence, page, "min").value == "121"
    assert read_part(occurrence, page, "max").value == "123"
    assert read_part(occurrence, page, "unit").value == "hours"


def test_hours_of_courses_are_the_whole() -> None:
    reading, _, _ = one_learning_program(
        "<p>A minor in Criminal Justice consists of 15 credit hours of "
        "courses that include CJ 200.</p>"
    )
    assert _parts(reading) == ("15", None, None, "credit hours")


def test_a_required_minimum_takes_the_total_range_that_starts_there() -> None:
    reading, _, _ = one_learning_program(
        "<p>A minimum of 120 hours is required for graduation.</p>"
        "<table><tr><td>Total Credit Hours</td><td>120-124</td></tr></table>"
    )
    assert _parts(reading) == (None, "120", "124", "Credit Hours")


def test_a_required_minimum_stands_when_no_range_starts_there() -> None:
    reading, _, _ = one_learning_program(
        "<p>A minimum of 120 credit hours are required for this major.</p>"
        "<table><tr><td>Total Credit Hours</td><td>121-123</td></tr></table>"
    )
    assert _parts(reading) == ("120", None, None, "credit hours")
