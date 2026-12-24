"""ceterms:identifier, read from a ceterms:Course or a ceterms:LearningProgram:
what the resource is known by.

https://credreg.net/ctdl/terms/identifier, "Alphanumeric token that
identifies an entity and conforms to a specific identification scheme."

The code the course prints, with its whitespace removed: "ABA 610" is
ABA610, "AJ 101:" is AJ101, "NUR 741-A" is NUR741-A. Only whitespace goes;
a hyphen or a letter can be what tells two courses apart.

A one-course page that prints no code may be named by its address instead:
a training portal's /portal/training?cmd=catalog&course=109497 is 109497.

It is the identifier the course's resource id is made from, found the same
way (`course_identifier`), so the two always agree.

A ceterms:LearningProgram's identifier is `program-` and its normalized
name: "Accountancy, M.S." is program-accountancy-m.s., even when the page
prints a code ("Major Code: 8649"). It too is what the learning program's
resource id is made from.
"""

from __future__ import annotations

from implementations.extract_claude import claude_reader
from implementations.extract_course import (
    address_identifier,
    code_identifier,
    course_code,
)
from implementations.extract_learning_program import (
    LEARNING_PROGRAM_TERM,
    generated_id,
    program_name,
)
from implementations.extract_openai import openai_reader
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
    Occurrence,
    Page,
    Reading,
    naive_reader,
)

PROPERTY = "ceterms:identifier"

STRATEGY_COURSE_CODE = "course_code"
STRATEGY_PAGE_ADDRESS = "page_address"
STRATEGY_GENERATED_ID = "generated_id"


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The course's or the learning program's identifier, read from inside
    one occurrence. The occurrence's class says which."""
    if occurrence.term == LEARNING_PROGRAM_TERM:
        return read_learning_program(occurrence, page)
    return read_course(occurrence, page)


def read_learning_program(occurrence: Occurrence, page: Page) -> Reading:
    """The learning program's identifier: `program-` and its normalized
    name."""
    name = program_name(page)
    if name is not None:
        return Reading(
            value=generated_id(name),
            raw_text=name,
            strategy=STRATEGY_GENERATED_ID,
            css_path=occurrence.css_path,
        )
    return Reading(
        value=None,
        raw_text=None,
        strategy="",
        css_path=occurrence.css_path,
        reason=REASON_NO_CANDIDATE,
    )


def read_course(occurrence: Occurrence, page: Page) -> Reading:
    """The course's identifier, read from inside one occurrence: its code,
    else its page's address."""
    code = course_code(occurrence, page)
    if code is not None:
        return Reading(
            value=code_identifier(code),
            raw_text=code,
            strategy=STRATEGY_COURSE_CODE,
            css_path=occurrence.css_path,
        )
    named = address_identifier(occurrence, page)
    if named is not None:
        return Reading(
            value=named,
            raw_text=page.url,
            strategy=STRATEGY_PAGE_ADDRESS,
            css_path=occurrence.css_path,
        )
    return Reading(
        value=None,
        raw_text=None,
        strategy="",
        css_path=occurrence.css_path,
        reason=REASON_NO_CANDIDATE,
    )


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            'code/identifier for the course (example: "AGRI 101").Copy the '
            "explicitly printed course identifier exactly, including "
            "whitespace, case and punctuation. Do not construct or normalize "
            "an identifier. Return null if absent. Copy the requested value "
            "verbatim from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
        ),
        "claude": claude_reader(
            'code/identifier for the course (example: "AGRI 101").Copy the '
            "explicitly printed course identifier exactly, including "
            "whitespace, case and punctuation. Do not construct or normalize "
            "an identifier. Return null if absent. Copy the requested value "
            "verbatim from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
        ),
    },
    "ceterms:LearningProgram": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "code/identifier for the learning program.Copy the explicitly "
            "printed program identifier exactly. Do not substitute the "
            "program name for an identifier that is not printed. Return null "
            "if absent. Copy the requested value verbatim from the supplied "
            "source. Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "code/identifier for the learning program.Copy the explicitly "
            "printed program identifier exactly. Do not substitute the "
            "program name for an identifier that is not printed. Return null "
            "if absent. Copy the requested value verbatim from the supplied "
            "source. Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
    },
}
