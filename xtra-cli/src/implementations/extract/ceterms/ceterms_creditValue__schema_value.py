"""ceterms:creditValue.schema:value, read from a ceterms:Course or a ceterms:LearningProgram: the credits when they are one amount.

https://credreg.net/ctdl/terms/creditValue. "3 Credit hours" is "3", "(1.0)" is "1.0", "Three credit hours." is "Three",
"0.5 Units" is "0.5": the amount verbatim. A range ("1-4 Credit hours") has no value; its ends
are minValue and maxValue. A learning program's is its total: "A minimum of
120 credit hours are required" is "120".
Read with the other credit parts by `extract_credit.course_credits`, or
`extract_credit.learning_program_credits`, so the four always agree.
"""

from __future__ import annotations

from implementations.extract_claude import claude_reader
from implementations.extract_credit import read_part
from implementations.extract_openai import openai_reader
from implementations.extract_run import Occurrence, Page, Reading, naive_reader

PROPERTY = "ceterms:creditValue.schema:value"


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The amount of credits as printed, or None for a range."""
    return read_part(occurrence, page, "value")


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "ONLY INCLUDE COURSE CREDITS INFORMATION IF IT'S EXPLICITLY "
            "STATED IN THE PAGE. CEUs (Continuing Education Units) are a "
            "separate kind of credit; do not use CEUs as ordinary course "
            "credits. Copy the single printed ordinary course credit amount "
            "as text, including written-out numbers, decimal places, and "
            "punctuation within the number. Return null for a range, "
            "noncredit, or missing amount. Never use prerequisites or contact "
            "hours as ordinary credits. Copy the requested value verbatim "
            "from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
            value_type="string",
        ),
        "claude": claude_reader(
            "ONLY INCLUDE COURSE CREDITS INFORMATION IF IT'S EXPLICITLY "
            "STATED IN THE PAGE. CEUs (Continuing Education Units) are a "
            "separate kind of credit; do not use CEUs as ordinary course "
            "credits. Copy the single printed ordinary course credit amount "
            "as text, including written-out numbers, decimal places, and "
            "punctuation within the number. Return null for a range, "
            "noncredit, or missing amount. Never use prerequisites or contact "
            "hours as ordinary credits. Copy the requested value verbatim "
            "from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
            value_type="string",
        ),
    },
    "ceterms:LearningProgram": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the single explicitly printed amount of the whole learning "
            "program credit total. Return null for a range, a noncredit "
            "program, or if no total is printed. Do not calculate totals from "
            "individual courses. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
            value_type="string",
        ),
        "claude": claude_reader(
            "Copy the single explicitly printed amount of the whole learning "
            "program credit total. Return null for a range, a noncredit "
            "program, or if no total is printed. Do not calculate totals from "
            "individual courses. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
            value_type="string",
        ),
    },
}
