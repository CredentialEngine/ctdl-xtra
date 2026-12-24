"""ceterms:description, read from a course or a program, against pages from
real catalogs.

The expected values follow what the Golden Dataset Studio's reviewers
accepted: the description as the page shows it, without the requisite
statements that open it.
"""

from __future__ import annotations

import pytest
from extract_doubles import fixture_page, program_page

from implementations.discover_dom import parse
from implementations.extract.ceterms.ceterms_description import (
    PROPERTY,
    READERS,
    REASON_REQUIREMENTS_ONLY,
    STRATEGY_DESCRIPTION_ELEMENT,
    STRATEGY_DESCRIPTION_LABEL,
    STRATEGY_FIRST_PROSE,
    drop_lead_statements,
    read,
    shown_text,
)
from implementations.extract_course import course_occurrences as occurrences
from implementations.extract_learning_program import program_occurrences
from implementations.extract_run import Page


def test_the_module_declares_its_ctdl_property() -> None:
    assert PROPERTY == "ceterms:description"


def test_course_supports_naive_and_openai() -> None:
    assert set(READERS["ceterms:Course"]) == {"naive", "openai", "claude"}


def test_it_is_read_from_courses_and_programs() -> None:
    assert set(READERS["ceterms:LearningProgram"]) == {
        "naive",
        "openai",
        "claude",
    }


# --- shown_text --------------------------------------------------------------


def _shown(html: str) -> str:
    soup = parse(f"<body>{html}</body>")
    return shown_text(soup.body.contents[0])


def test_whitespace_collapses_as_a_browser_shows_it() -> None:
    assert (
        _shown("<p>  Introduction to\n   Computer  Aided Drafting. </p>")
        == "Introduction to Computer Aided Drafting."
    )


def test_a_pre_wrap_keeps_its_newlines_and_spaces() -> None:
    # eLumen: what the reviewers accepted, newline and double space kept.
    assert (
        _shown(
            '<div style="white-space: pre-wrap;">\n<p>Topics in logic. '
            "\n(C-ID: PHIL 100)  (UC, CSU, AVC)</p>\n</div>"
        )
        == "Topics in logic. \n(C-ID: PHIL 100)  (UC, CSU, AVC)"
    )


def test_a_br_is_a_line_break_and_paragraphs_a_blank_line() -> None:
    assert (
        _shown(
            "<div><p>First paragraph.<br>Its second line.</p><p>Second.</p></div>"
        )
        == "First paragraph.\nIts second line.\n\nSecond."
    )


def test_hidden_text_is_left_out() -> None:
    assert (
        _shown(
            '<p>Continuation of <a>SCWK 80755</a><span style="display: none'
            ' !important"> </span>. <span class="sr-only">Opens a window</span>'
            "</p>"
        )
        == "Continuation of SCWK 80755."
    )


# --- drop_lead_statements ----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "description"),
    [
        # WVU's CourseLeaf: on the same line, a sentence each.
        (
            "PR: PHAR 191 and PR or CONC: PHAR 192. Supervised practice.",
            "Supervised practice.",
        ),
        (
            "Prerequisite: Completion of PSY 101. This course provides.",
            "This course provides.",
        ),
        # eLumen: each statement a line of its own, however many sentences.
        (
            (
                "LIMITATION ON ENROLLMENT: Must have a job. Must attend an "
                "orientation.\n\nWork Experience Education is supervised employment."
            ),
            "Work Experience Education is supervised employment.",
        ),
        (
            (
                "Limitation on Enrollment: Formal admission. \nPrerequisite: "
                "Completion of RADT 202 \nThis course provides clinical practice."
            ),
            "This course provides clinical practice.",
        ),
        (
            "Advisory: Completion of DA 125.\xa0This course continues tap dance.",
            "This course continues tap dance.",
        ),
        (
            "Co-Req: CIET 115. A practical study of steel.",
            "A practical study of steel.",
        ),
        # No sentence mark ends the statement: the description starts at
        # its own first sentence.
        (
            (
                "PR: Consent Study of place as a psychological and social "
                "phenomenon. (equivalent to RPTR 570)."
            ),
            (
                "Study of place as a psychological and social phenomenon. "
                "(equivalent to RPTR 570)."
            ),
        ),
        (
            (
                "PR:ELET 420 Microcomputer operating systems, assembly languages, "
                "application of software."
            ),
            (
                "Microcomputer operating systems, assembly languages, "
                "application of software."
            ),
        ),
        (
            (
                "Advisory: Placement by Multiple Measures This honors course, "
                "intended for students in the Honors Program, is an introduction."
                "\n\nNote: Duplicate credit will not be awarded."
            ),
            (
                "This honors course, intended for students in the Honors Program, "
                "is an introduction.\n\nNote: Duplicate credit will not be awarded."
            ),
        ),
        # A course name in the statement isn't where the description starts.
        (
            (
                "Advisory: Completion of Intermediate Algebra or higher or "
                "placement by multiple measures.\nThis course is a survey."
            ),
            "This course is a survey.",
        ),
        (
            (
                "PR: Admission to the Honors College in good academic standing "
                "and have completed HONR 201. This course is a forum."
            ),
            "This course is a forum.",
        ),
        # A requisite statement and nothing else: no description.
        ("Pre-req: Admitted Honors College.", ""),
        # Statements after the description are part of it.
        (
            "Economic policies.\n\nPrerequisite: Placement.",
            "Economic policies.\n\nPrerequisite: Placement.",
        ),
        # A description that opens with words and a colon of its own.
        (
            "Progressive Prosecution: Law & Policy is a seminar course.",
            "Progressive Prosecution: Law & Policy is a seminar course.",
        ),
    ],
)
def test_the_requisite_statements_that_open_it_are_dropped(
    text: str, description: str
) -> None:
    assert drop_lead_statements(text) == description


# --- read, page by page ------------------------------------------------------


def descriptions(page: Page) -> list[tuple[str | None, str]]:
    return [((r := read(o, page)).value, r.strategy) for o in occurrences(page)]


def test_courseleaf_reads_each_block_description_without_its_pr() -> None:
    read_ = descriptions(fixture_page("courseleaf-courseblocks"))
    assert {strategy for _, strategy in read_} == {"profile_description"}
    assert read_[1][0] == (
        "Orientation to degree programs and requirements, departmental "
        "resources, curriculum options, student responsibilities, and "
        "opportunities."
    )
    # "PR: BIOL 115 and BIOL 115L with a minimum grade of C- and PR or
    # CONC: BIOL 117 … C-. Focused study …"
    assert read_[2][0].startswith("Focused study of the adverse effects")


def test_the_courseleaf_detail_theme_reads_its_first_courseblockextra() -> None:
    assert descriptions(fixture_page("courseleaf-detail-code")) == [
        (
            (
                "Introduction to the study of human society. This class "
                "emphasizes critical thinking skills."
            ),
            "profile_description",
        ),
        (
            (
                "Introduction to the study of human society for the honors "
                "student. This course emphasizes critical thinking skills."
            ),
            "profile_description",
        ),
        (
            "Selected topics not covered in regular course offerings.",
            "profile_description",
        ),
    ]


def test_curriqunet_reads_its_catalog_description() -> None:
    read_ = descriptions(fixture_page("curriqunet-courses"))
    assert [strategy for _, strategy in read_] == ["profile_description"] * 3
    assert read_[0][0].startswith(
        "This course is an introduction to psychology"
    )


def test_another_curriqunet_catalog_is_read_by_its_class_words() -> None:
    # Butte names it course-description-value, not CCSF's
    # course-catalog-description, and its requisite row is passed over.
    read_ = descriptions(fixture_page("curriqunet-units-in-title"))
    assert [strategy for _, strategy in read_] == ["description_class"] * 2
    assert read_[0][0] == (
        "This course is an introduction to the craft of creative writing "
        "through the study and analysis of works by established literary "
        "writers. Students will practice writing in various genres and will "
        "be introduced to the workshop method. Graded only. (C-ID ENGL 200)."
    )


def test_elumen_reads_its_intro_text() -> None:
    ((value, strategy),) = descriptions(fixture_page("elumen-course"))
    assert strategy == "profile_description"
    assert value.startswith(
        "This course introduces students to the characteristics of the "
        "criminal justice system"
    )


def test_acalog_reads_the_prose_after_the_credit_line() -> None:
    assert descriptions(fixture_page("acalog-course")) == [
        (
            (
                "Was ACOM 7390. Applied communication theories, terminology, "
                "program writing, presentation responsibilities; emphasis on "
                "research skills necessary for the field."
            ),
            "first_prose",
        )
    ]


@pytest.mark.parametrize(
    "name",
    [
        "courseleaf-courseblocks",
        "courseleaf-detail-code",
        "courseleaf-detail-title",
        "elumen-course",
        "acalog-course",
    ],
)
def test_without_its_platform_a_page_reads_the_same(name: str) -> None:
    """The generic strategies find what the platform's profile finds.

    Not CurriQunet: without its platform, ceterms:Course finds no blocks
    there and reads the page as one course.
    """
    with_profile = [v for v, _ in descriptions(fixture_page(name))]
    without = [v for v, _ in descriptions(fixture_page(name, platform=""))]
    assert without == with_profile


# --- read, generic pages -----------------------------------------------------


def _page(html: str, platform: str = "") -> Page:
    return Page(
        stem="s", url="u", soup=parse(html), platform=platform, profile={}
    )


def _read_whole_page(html: str):
    page = _page(html)
    (occurrence,) = occurrences(page)
    return read(occurrence, page)


def test_a_description_heading_gives_what_follows_it() -> None:
    reading = _read_whole_page(
        "<main><h1>ART 101 Drawing</h1><h3>Description</h3>"
        "<p>Basic drawing techniques.</p><h3>Outcomes</h3><p>Draw.</p></main>"
    )
    assert (reading.value, reading.strategy) == (
        "Basic drawing techniques.",
        "description_label",
    )


def test_credit_and_label_lines_before_the_prose_are_passed_over() -> None:
    reading = _read_whole_page(
        "<main><h1>BIOL 101 - Biology</h1><hr>Three hours lecture. Two hours "
        "laboratory per week. Four credit hours.<br><br>"
        "<strong>Offered:</strong> Spring even years.<br><br>"
        "A survey of living things.<br><br>"
        "<strong>Prerequisites:</strong> None<br><hr>"
        '<a class="portfolio_link">Add to Bookmarks (opens a new window)</a>'
        "</main>"
    )
    assert (reading.value, reading.strategy) == (
        "A survey of living things.",
        "first_prose",
    )


def test_a_course_with_only_a_prerequisite_has_no_description() -> None:
    reading = _read_whole_page(
        "<main><h1>ASCI 90006 - Dissertation</h1><hr>Six credit hours."
        "<br><br><strong>Prerequisites:</strong> Advisor consent.<br><hr>"
        "<a>Add to Bookmarks (opens a new window)</a></main>"
    )
    assert reading.value is None
    assert reading.reason == "no_candidate"


def test_a_description_element_holding_only_a_requisite_is_the_answer() -> None:
    page = _page(
        '<main><div class="courseblock"><p class="courseblocktitle">'
        "LAW 793. Topics. 3 Hours.</p>"
        '<div class="courseblockextra">Pre-req: Consent.</div>'
        "<p>Not the description.</p></div></main>",
        platform="courseleaf",
    )
    (occurrence,) = occurrences(page)
    reading = read(occurrence, page)
    assert reading.value is None
    assert reading.reason == "requisites_only"


def test_an_empty_description_element_is_no_description() -> None:
    page = _page(
        '<main><div class="courseblock"><p class="courseblocktitle">'
        'LAW 793. Topics. 3 Hours.</p><p class="courseblockdesc"> </p>'
        "</div></main>",
        platform="courseleaf",
    )
    (occurrence,) = occurrences(page)
    assert read(occurrence, page).reason == "empty_description"


def test_nothing_to_read_says_so() -> None:
    reading = _read_whole_page("<main><h1>ART 101 Drawing</h1></main>")
    assert reading.value is None
    assert reading.reason == "no_candidate"


# --- the narrative of a description element ---------------------------------
# A description element can hold a whole program page: the description, then
# headed sections and lists of outcomes. Only the opening narrative is the
# description.


def test_a_description_element_ends_at_its_next_heading() -> None:
    reading = _read_whole_page(
        '<main><h1>ART 101 Drawing</h1><div id="long_desc">'
        '<p class="lead">Basic drawing techniques.</p><p>Charcoal and ink.</p>'
        "<h2>Course Outcomes</h2><p>Draw a figure.</p></div></main>"
    )
    assert (reading.value, reading.strategy) == (
        "Basic drawing techniques.\n\nCharcoal and ink.",
        "description_class",
    )


def test_a_tagline_heading_before_the_narrative_is_passed_over() -> None:
    reading = _read_whole_page(
        '<main><h1>ART 101 Drawing</h1><div id="long_desc">'
        "<style>p { font-size: 18px; }</style>"
        "<h2>Build the Skills That Support Growth</h2>"
        "<p>Basic drawing techniques.</p><h2>Included</h2><p>Paper.</p>"
        "</div></main>"
    )
    assert reading.value == "Basic drawing techniques."


def test_a_description_element_ends_before_a_list_and_its_lead_in() -> None:
    reading = _read_whole_page(
        '<main><h1>ART 101 Drawing</h1><div id="long_desc">'
        "<p>Basic drawing techniques.</p>"
        "<p>By the end of the course, students will:</p>"
        "<ul><li>Draw a figure.</li></ul></div></main>"
    )
    assert reading.value == "Basic drawing techniques."


def test_a_short_title_line_leading_into_a_list_is_left_out() -> None:
    reading = _read_whole_page(
        '<main><h1>LEAD 100 Leadership</h1><div id="long_desc">'
        "<div>A six-part developmental pathway for new managers.</div>"
        "<p>Courses in the Series</p>"
        "<ul><li>Leading Self</li></ul></div></main>"
    )
    assert reading.value == "A six-part developmental pathway for new managers."


def test_a_description_heading_inside_the_element_starts_the_narrative() -> (
    None
):
    reading = _read_whole_page(
        '<main><h1>PT 101 Play Therapy</h1><div id="long_desc">'
        "<h2>APT Approved Provider #: 15-403</h2><h2>Objectives</h2>"
        "<p>After this workshop, you will be able to:</p>"
        "<h2>Description</h2><p>Involving parents is a challenge.</p>"
        "</div></main>"
    )
    assert reading.value == "Involving parents is a challenge."


def test_a_description_element_without_headings_or_lists_is_read_whole() -> (
    None
):
    reading = _read_whole_page(
        '<main><h1>ART 101 Drawing</h1><div id="long_desc">'
        "<p>Basic drawing techniques.</p><p>Charcoal and ink.</p></div></main>"
    )
    assert reading.value == "Basic drawing techniques.\n\nCharcoal and ink."


# --- read from a program -------------------------------------------------------


def _program(page: Page):
    (occurrence,) = program_occurrences(page)
    return read(occurrence, page)


def test_a_course_occurrence_is_still_read_as_a_course() -> None:
    page = fixture_page("elumen-course")
    (occurrence,) = occurrences(page)
    assert read(occurrence, page).strategy != STRATEGY_DESCRIPTION_ELEMENT


def test_an_element_naming_the_program_summary_is_read_under_its_label() -> (
    None
):
    """The summary's heading in a wrapper, the text after it, and the
    learning outcomes after that. The value is the reviewers', non-breaking
    spaces and all."""
    reading = _program(program_page("curriqunet-program-summary"))
    assert reading.strategy == STRATEGY_DESCRIPTION_LABEL
    assert reading.value == (
        "The Dance Program has been an integral part of City College of San "
        "Francisco’s Physical Education Department since its inception over "
        "70 years ago. Due to the integrity, diversity, and excellence in "
        "teaching, this program has steadily grown.\xa0\n\n"
        "The Associate of Arts Degree in Dance-Performance Art allows "
        "students to develop skills to pursue careers in choreography, dance "
        "performance, dance education and criticism, as well as fulfills "
        "most of the lower division requirements for many four-year "
        "institutions. Faculty are dedicated to creating a discipline that "
        "carries over to all aspects of life-long health, nurturing the "
        "“whole” dancer in mind, body, and spirit. The curriculum provides a "
        "comprehensive study of dance history, theory, choreography, "
        "technique, conditioning, and performance. Additional classes such "
        "as anatomy and nutrition are included to support the student’s "
        "development.\n\n"
        "The program highlights dance technique (ballet, modern, hip hop, "
        "contemporary, tap and\xa0jazz) and performance, while providing the "
        "student with all the tools necessary to become a healthy and "
        "well-rounded dancer. The student will also have ample performance, "
        "choreography, and production opportunities, in addition to "
        "exploring the sciences and history as part of our diverse program. "
        "Special focus is given to prepare the dancer for transfer to upper "
        "division courses at a four-year college or university."
    )


def test_a_prerequisite_list_opening_the_description_is_dropped() -> None:
    reading = _program(program_page("acalog-program-prerequisites"))
    assert reading.strategy == STRATEGY_DESCRIPTION_ELEMENT
    assert reading.value == (
        "This certificate program introduces students to health informatics "
        "terminology, structures, and applications. Students will also be "
        "exposed to\xa0project management, ethics, data analytics, and data "
        "quality skills needed in health\xa0services organizations.\n\n"
        "This career-oriented program will provide students with the "
        "knowledge to succeed as a clinical/operational analyst in a health "
        "care organization."
    )


def test_an_overview_heading_is_passed_and_the_lists_under_it_kept() -> None:
    value = _program(program_page("acalog-program-overview")).value
    assert value.startswith("From corporate leadership and fundraising")
    assert "Overview" not in value
    assert "\n\nWhat do we want to create in our communication?\n\n" in value
    assert value.endswith(
        "Articulate how to spread innovations to facilitate change"
    )


def test_an_element_read_whole_keeps_its_text() -> None:
    reading = _program(program_page("elumen-program-introtext"))
    assert reading.strategy == STRATEGY_DESCRIPTION_ELEMENT
    assert reading.value.startswith(
        "The requirements for an associate degree in Administration of Justice"
    )


def test_a_tab_is_read_up_to_its_first_section() -> None:
    reading = _program(program_page("courseleaf-program-tab"))
    assert reading.strategy == STRATEGY_DESCRIPTION_ELEMENT
    assert reading.value == (
        "The Master’s program in Applied Music Performance at Marshall "
        "University offers advanced training on your instrument for honing "
        "your technical and artistic skills. Graduates of the program are "
        "prepared to enter the profession as performers and educators, to "
        "teach at the collegiate level, or to enter a doctoral-level "
        "performance program."
    )


def test_the_nature_of_the_program_is_a_label() -> None:
    reading = _program(program_page("courseleaf-nature-of-the-program"))
    assert reading.strategy == STRATEGY_DESCRIPTION_LABEL
    assert reading.value.startswith("Exercise physiology is the comprehensive")
    assert reading.value.endswith(
        "diverse opportunities for career development."
    )


@pytest.mark.parametrize(
    ("name", "opening"),
    [
        (
            "courseleaf-program-prose",
            "Preparing leaders in the environmental field",
        ),
        (
            "acalog-minor-empty-description",
            "The minor in information assurance",
        ),
        (
            "elumen-general-education",
            "The California General Education Transfer Curriculum (Cal-GETC) is",
        ),
    ],
)
def test_without_an_element_or_label_the_first_prose_is_read(
    name: str, opening: str
) -> None:
    reading = _program(program_page(name))
    assert reading.strategy == STRATEGY_FIRST_PROSE
    assert reading.value.startswith(opening)


@pytest.mark.parametrize(
    "name", ["acalog-requirements-only", "courseleaf-minor-requirements-only"]
)
def test_text_that_only_states_requirements_is_no_description(
    name: str,
) -> None:
    reading = _program(program_page(name))
    assert reading.value is None
    assert reading.reason == REASON_REQUIREMENTS_ONLY


def _summary(*paragraphs: str) -> Page:
    text = "".join(f"<p>{p}</p>" for p in paragraphs)
    return Page(
        stem="page",
        url="https://catalog.example.edu/programs/history",
        soup=parse(
            "<html><head><title>History, B.A.</title></head><body><main>"
            f"<h1>History, B.A.</h1><h2>Program Description</h2>{text}"
            "</main></body></html>"
        ),
        platform="",
        profile={},
    )


DESCRIPTION = "Students study the history of the region over four terms."


@pytest.mark.parametrize(
    "stop",
    [
        "Learning Outcomes:",
        "Program Learning Outcomes",
        "Admission Requirements",
        "Admissions Criteria",
        "Information Regarding Admission.",
        "Eligibility for Admission",
        "Enrollment Procedure:",
        "Requirements: A minimum grade of C in each course.",
        "Degree Requirements",
        "Courses Applicable to the Major",
        "Required Courses",
        "Applicants must meet the admission standards of the department.",
    ],
)
def test_the_description_stops_at_what_follows_it(stop: str) -> None:
    reading = _program(_summary(DESCRIPTION, stop, "Anything after it."))
    assert reading.value == DESCRIPTION


@pytest.mark.parametrize(
    "lead",
    [
        "Overview:",
        "Department website: https://example.edu/history",
        "Jane Doe, Chair, jdoe@example.edu",
        "History, B.A.",
    ],
)
def test_a_line_that_opens_the_text_and_is_no_description_is_dropped(
    lead: str,
) -> None:
    assert _program(_summary(lead, DESCRIPTION)).value == DESCRIPTION


def test_a_note_inside_the_description_is_kept() -> None:
    note = "NOTE: Students may enter in any term of the year."
    assert _program(_summary(DESCRIPTION, note)).value == (
        f"{DESCRIPTION}\n\n{note}"
    )


def test_a_requirement_statement_alone_is_no_description() -> None:
    reading = _program(
        _summary("Requires 18 hours of history, 9 of them upper level.")
    )
    assert reading.value is None
    assert reading.reason == REASON_REQUIREMENTS_ONLY


def test_shown_text_can_keep_non_breaking_spaces() -> None:
    soup = parse("<body><p>One\xa0two  three\xa0</p></body>")
    assert shown_text(soup.body.p) == "One two three"
    assert shown_text(soup.body.p, keep_nbsp=True) == "One\xa0two three\xa0"


def _prose_page(blocks: str) -> Page:
    return Page(
        stem="page",
        url="https://catalog.example.edu/programs/history",
        soup=parse(
            "<html><head><title>History, B.A.</title></head><body><main>"
            f"<h1>History, B.A.</h1>{blocks}</main></body></html>"
        ),
        platform="",
        profile={},
    )


COURSE_TABLE = (
    "<table><tr><th>Code</th><th>Title</th></tr>"
    "<tr><td>HIST 101</td><td>World History</td></tr></table>"
)


def test_the_first_prose_ends_with_the_sentence_that_leads_into_a_list() -> (
    None
):
    reading = _program(
        _prose_page(
            f"<p>{DESCRIPTION} Students will be able to:</p>"
            "<ul><li>Read sources</li></ul>"
        )
    )
    assert reading.strategy == STRATEGY_FIRST_PROSE
    assert reading.value == DESCRIPTION


def test_a_lead_in_alone_is_no_description() -> None:
    page = _prose_page(
        "<p>Upon completion of the certificate students should be able to:</p>"
        "<ul><li>Read sources</li></ul>"
    )
    assert _program(page).value is None


def test_text_after_a_course_table_is_its_notes() -> None:
    page = _prose_page(
        f"<h2>Course Requirements</h2>{COURSE_TABLE}<p>{DESCRIPTION}</p>"
    )
    assert _program(page).value is None


def test_text_under_a_course_list_key_is_its_notes() -> None:
    page = _prose_page(
        "<h2>Course Requirements</h2>"
        "<p>- Milestone course: a key success marker for your major.</p>"
        f"<p>{DESCRIPTION}</p>{COURSE_TABLE}"
    )
    assert _program(page).value is None


def test_a_table_that_lays_out_the_page_is_read_through() -> None:
    page = _prose_page(f"<table><tr><td><p>{DESCRIPTION}</p></td></tr></table>")
    assert _program(page).value == DESCRIPTION


def test_a_degree_abbreviation_does_not_end_a_requirement_sentence() -> None:
    page = _prose_page(
        "<p>A candidate for the Ph.D. degree in History must meet all "
        "University, College and Program requirements.</p>"
    )
    reading = _program(page)
    assert reading.value is None
    assert reading.reason == REASON_REQUIREMENTS_ONLY


def test_a_paragraph_that_only_states_requirements_ends_the_description() -> (
    None
):
    page = _prose_page(
        f"<p>{DESCRIPTION}</p>"
        "<p>Successful completion of the minor requires a GPA of 2.0. "
        "Students seeking this minor must have completed HIST 101.</p>"
    )
    assert _program(page).value == DESCRIPTION


def test_a_grade_point_rule_alone_is_no_description() -> None:
    page = _prose_page(
        "<p>Students must achieve an overall GPA of at least 2.00 in the "
        "coursework applied toward the minor.</p>"
    )
    reading = _program(page)
    assert reading.value is None
    assert reading.reason == REASON_REQUIREMENTS_ONLY


def test_a_sentence_ending_in_a_non_breaking_space_is_prose() -> None:
    reading = _program(
        _prose_page("<p>A minor in history requires 15 hours.\xa0</p>")
    )
    assert reading.reason == REASON_REQUIREMENTS_ONLY


def test_a_paragraph_inside_a_list_is_never_the_first_prose() -> None:
    page = _prose_page(
        "<h2>Degree Requirements</h2>"
        "<ul><li><p>Complete and defend a thesis.</p></li></ul>"
    )
    assert _program(page).value is None


def test_a_heading_repeating_the_name_further_down_does_not_start_it() -> None:
    """The page's name heading is above the content; a section further
    down repeats the name as its own heading."""
    page = Page(
        stem="page",
        url="https://catalog.example.edu/programs/history",
        soup=parse(
            "<html><head><title>History, B.A.</title></head><body>"
            "<h1>History, B.A.</h1><main><h2>Bachelor of Arts in History</h2>"
            f"<p>{DESCRIPTION}</p>{COURSE_TABLE}"
            "<h2>Learning Outcomes</h2><h3>History, B.A.</h3>"
            "<p>Students completing the degree will demonstrate:</p>"
            "<ul><li>Reading of sources</li></ul></main></body></html>"
        ),
        platform="",
        profile={},
    )
    assert _program(page).value == DESCRIPTION


def _labelled(blocks: str) -> Page:
    return _prose_page(f"<h2>Nature of the Program</h2>{blocks}")


@pytest.mark.parametrize(
    "after",
    [
        "<h3>Portfolio Review</h3><p>Anything after it.</p>",
        "<p>Program Format</p><p>Anything after it.</p>",
        COURSE_TABLE + "<p>Anything after it.</p>",
    ],
)
def test_the_text_under_a_label_ends_at_a_sub_heading_or_a_table(
    after: str,
) -> None:
    reading = _program(_labelled(f"<p>{DESCRIPTION}</p>{after}"))
    assert reading.strategy == STRATEGY_DESCRIPTION_LABEL
    assert reading.value == DESCRIPTION


def test_the_opening_prose_before_an_overview_sub_heading_comes_first() -> None:
    opening = "Earn a credential that affirms your commitment to teaching."
    page = _prose_page(
        "<h2>Certificate Code - CG17</h2>"
        f"<p>{opening}</p><h3>Overview</h3><p>{DESCRIPTION}</p>{COURSE_TABLE}"
    )
    reading = _program(page)
    assert reading.strategy == STRATEGY_DESCRIPTION_LABEL
    assert reading.value == f"{opening}\n\nOverview\n\n{DESCRIPTION}"


def test_a_list_before_a_label_is_not_its_opening() -> None:
    page = _prose_page(
        "<h2>Degree Offered</h2><ul><li>Bachelor of Arts</li></ul>"
        f"<h2>Overview</h2><p>{DESCRIPTION}</p>"
    )
    assert _program(page).value == DESCRIPTION
