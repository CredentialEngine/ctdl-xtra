"""A course's credits, against pages from real catalogs.

The fixtures are trimmed crawl pages. The inline pages below keep only the
markup and text that matter, copied from the page named above each.
"""

from __future__ import annotations

import pytest
from extract_doubles import fixture_page

from implementations.discover_dom import parse
from implementations.extract_course import course_code, course_occurrences
from implementations.extract_credit import (
    REASON_RANGE,
    REASON_SINGLE,
    STRATEGY_AMOUNT_HOURS,
    STRATEGY_AMOUNT_UNIT,
    STRATEGY_LABEL,
    STRATEGY_PLATFORM_SPOT,
    STRATEGY_TITLE_TAIL,
    course_credits,
    credit_number,
    read_part,
)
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
    assert got["PHAR 191"] == (None, 1, 3, "Hours")  # 1-3 Hours.
    assert got["PHAR 199"] == (
        None,
        1,
        2,
        "Hour",
    )  # 1,2 Hour.: a choice is a range
    assert got["PHAR 410"] == (3, None, None, "Hours")


def test_curriqunet_parentheses_have_the_unit_credit_ccsf() -> None:
    # https://ccsf.curricunet.com/catalog/iq/courses/3/144
    got = credits_of(fixture_page("curriqunet-courses"))
    assert set(got.values()) == {(3, None, None, "credit")}


def test_elumen_header_line_avc() -> None:
    # https://avc.elumenapp.com/catalog/2026-27/course/aj101
    assert credits_of(fixture_page("elumen-course")) == {
        "AJ 101": (3, None, None, "Units")
    }


def test_acalog_words_ualr() -> None:
    # https://catalog.ualr.edu/preview_course_nopop.php?catoid=42&coid=131071
    assert credits_of(fixture_page("acalog-course")) == {
        "COMM 79073": (3, None, None, "credit hours")
    }


def test_acalog_law_label_is_not_the_course_number_ualr() -> None:
    # "Administrative Law - LAWW 65043 Credits Hours: 3"
    page = fixture_page("acalog-course-code-after-title")
    [occurrence] = course_occurrences(page)
    reading = course_credits(occurrence, page)
    assert (reading.value, reading.unit, reading.strategy) == (
        3,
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
            '<div class="courseblock"><p class="courseblocktitle">THE 486 Independent Study'
            '<span class="credits"><strong>1-4 Credit hours </strong></span></p></div>',
            "courseleaf",
            (None, 1, 4, "Credit hours"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "WVU CE 361",
            '<div class="courseblock"><p class="courseblocktitle"><strong>'
            "CE 361.&nbsp; Structural Analysis 1.&nbsp; 3,4 Hours.</strong></p></div>",
            "courseleaf",
            (None, 3, 4, "Hours"),
            STRATEGY_TITLE_TAIL,
        ),
        (
            "AVC AERO 199",
            "<main><h1>AERO 199: Work Experience Education</h1>"
            '<p class="header-x-meta">1.0 - 8.0 Units</p></main>',
            "elumen",
            (None, 1, 8, "Units"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "AVC AJ 911",
            '<main><h1>AJ 911: Beginning Health and Fitness</h1><p class="header-x-meta">0.0 Units</p></main>',
            "elumen",
            (0, None, None, "Units"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "CCSF ADMJ 71",
            '<div class="course-summary-wrapper"><span class="course-subject">ADMJ</span> - '
            '<span class="course-number">71</span> Student Campus Patrol Work Experience '
            '<span class="course-unit-range">(1.0-3.0)</span></div>',
            "curriqunet",
            (None, 1, 3, "credit"),
            STRATEGY_PLATFORM_SPOT,
        ),
        (
            "UALR GEOL 49901",
            "<main><h1>GEOL 49901 - Special Topics</h1>"
            "<p>One, two, three, or four credit hours.</p></main>",
            "acalog",
            (None, 1, 4, "credit hours"),
            STRATEGY_AMOUNT_UNIT,
        ),
        (
            "Pueblo ART 1112",
            "<main><h1>ART 1112 - Art History Renaissance to 1900: GT-AH1</h1>"
            "<strong>Credit(s):</strong> 3<strong>Lecture Hour(s):</strong> 3</main>",
            "acalog",
            (3, None, None, "Credit(s)"),
            STRATEGY_LABEL,
        ),
        (
            "BCC LRNRE 286",
            '<div class="courseblock"><b>LRNRE 286 Study Strategies and Learning Differences</b>'
            ".5 - 2 Units, 1.5 - 6 hours lab, (P/NP)</div>",
            "",
            (None, 0.5, 2, "Units"),
            STRATEGY_AMOUNT_UNIT,
        ),
        (
            "Atlantic Cape AVIT 101",
            "<main><h1>AVIT101: Experiential Flight</h1>"
            "<p>Credits 1</p><p>Lab/Clinical/Field Study Hours 1</p><p>Lecture Hours 1</p></main>",
            "",
            (1, None, None, "Credits"),
            STRATEGY_LABEL,
        ),
        (
            "ATU AGPS 3044: contact hours, a known miss",
            "<main><h1>AGPS 3044 Plant Propagation</h1>"
            "<p>Lecture three hours, laboratory two hours.</p></main>",
            "",
            (3, None, None, "hours"),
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
    assert (low.value, low.reason) == (1, "")

    _, occurrence, page = one_course(
        '<div class="courseblock"><p class="courseblocktitle">LAW 683.  Essay Writing Workshop 2.  1 Hour.</p></div>',
        "courseleaf",
    )
    assert read_part(occurrence, page, "max").reason == REASON_SINGLE

    _, occurrence, page = one_course(
        "<main><h1>BAS 4253 Something</h1><p>No numbers.</p></main>"
    )
    assert read_part(occurrence, page, "value").reason == REASON_NO_CANDIDATE
