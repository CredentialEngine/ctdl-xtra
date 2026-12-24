"""ceterms:codedNotation, read from a ceterms:Course: the code the course
is printed with.

https://credreg.net/ctdl/terms/codedNotation, "Set of alpha-numeric symbols
as defined by the body responsible for this resource that uniquely
identifies this resource and supports its discovery and use."

The code as the catalog prints it, its whitespace collapsed to one space:
"ABA 610", "AJ 101:" is AJ 101, "NUR&nbsp;741-A" is NUR 741-A, and a
subject and number printed apart, "F SC" and "33A", are F SC 33A. A hyphen
or a letter stays; it can be what tells two courses apart.

It is found the way the identifier is (`course_code`), so the two always
agree: ceterms:identifier is this code without its spaces. A course whose
page address is its only name has no code printed, so it has no coded
notation.
"""

from __future__ import annotations

from implementations.discover_rules import collapse
from implementations.extract_claude import claude_reader
from implementations.extract_course import course_code
from implementations.extract_openai import openai_reader
from implementations.extract_run import (
    REASON_NO_CANDIDATE,
    Occurrence,
    Page,
    Reading,
    naive_reader,
)

PROPERTY = "ceterms:codedNotation"
STRATEGY_COURSE_CODE = "course_code"


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The course's code, read from inside one occurrence."""
    code = course_code(occurrence, page)
    if code is None:
        return Reading(
            value=None,
            raw_text=None,
            strategy="",
            css_path=occurrence.css_path,
            reason=REASON_NO_CANDIDATE,
        )
    return Reading(
        value=collapse(code),
        raw_text=code,
        strategy=STRATEGY_COURSE_CODE,
        css_path=occurrence.css_path,
    )


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            'code/identifier for the course (example: "AGRI 101").Copy the '
            "exact printed course code, preserving punctuation inside the "
            "code and whitespace. Return null if absent. Copy the requested "
            "value verbatim from the supplied source. Preserve wording, "
            "spelling, capitalization, punctuation, whitespace and printed "
            "numeric representations, including written-out numbers and "
            "decimal places. Return the value as a string, not a number, "
            "object or standardized code. Do not summarize, paraphrase, "
            "translate, normalize, infer, convert or map the value. Return "
            "null if absent.",
        ),
        "claude": claude_reader(
            'code/identifier for the course (example: "AGRI 101").Copy the '
            "exact printed course code, preserving punctuation inside the "
            "code and whitespace. Return null if absent. Copy the requested "
            "value verbatim from the supplied source. Preserve wording, "
            "spelling, capitalization, punctuation, whitespace and printed "
            "numeric representations, including written-out numbers and "
            "decimal places. Return the value as a string, not a number, "
            "object or standardized code. Do not summarize, paraphrase, "
            "translate, normalize, infer, convert or map the value. Return "
            "null if absent.",
        ),
    },
    "ceterms:LearningProgram": {
        "openai": openai_reader(
            "code/identifier for the learning program.Copy only the "
            "explicitly printed program code, preserving punctuation and "
            "whitespace. A program name is not a printed code. Return null if "
            "absent. Copy the requested value verbatim from the supplied "
            "source. Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "code/identifier for the learning program.Copy only the "
            "explicitly printed program code, preserving punctuation and "
            "whitespace. A program name is not a printed code. Return null if "
            "absent. Copy the requested value verbatim from the supplied "
            "source. Preserve wording, spelling, capitalization, punctuation, "
            "whitespace and printed numeric representations, including "
            "written-out numbers and decimal places. Return the value as a "
            "string, not a number, object or standardized code. Do not "
            "summarize, paraphrase, translate, normalize, infer, convert or "
            "map the value. Return null if absent.",
        ),
    },
}
