"""ceterms:creditValue.schema:maxValue, read from a ceterms:Course or a ceterms:LearningProgram: the high end of a range of credits.

https://credreg.net/ctdl/terms/creditValue. "1-4 Credit hours" is "4", "1.0 - 8.0 Units" is "8.0", "3,4 Hours." is "4",
"One, two, three, or four credit hours" is "four": the amount verbatim. A learning program's "Total
Credit Hours 32-36" is "36".
Read with the other credit parts by `extract_credit.course_credits`, or
`extract_credit.learning_program_credits`, so the four always agree.
"""

from __future__ import annotations

from implementations.extract_claude import claude_reader
from implementations.extract_credit import read_part
from implementations.extract_openai import openai_reader
from implementations.extract_run import Occurrence, Page, Reading, naive_reader

PROPERTY = "ceterms:creditValue.schema:maxValue"


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The last amount of a range, or None for one amount."""
    return read_part(occurrence, page, "max")


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "max credit (if the page shows a range). ONLY INCLUDE COURSE "
            "CREDITS INFORMATION IF IT'S EXPLICITLY STATED IN THE PAGE. CEUs "
            "(Continuing Education Units) are a separate kind of credit; do "
            "not use CEUs as ordinary course credits. Return the upper end of "
            "an explicitly stated ordinary course credit range. Return null "
            "for a single amount or if no range is printed; a single amount "
            "belongs in schema:value. Copy the printed endpoint as text, "
            "preserving written-out numbers and decimal places. Copy the "
            "requested value verbatim from the supplied source. Preserve "
            "wording, spelling, capitalization, punctuation, whitespace and "
            "printed numeric representations, including written-out numbers "
            "and decimal places. Return the value as a string, not a number, "
            "object or standardized code. Do not summarize, paraphrase, "
            "translate, normalize, infer, convert or map the value. Return "
            "null if absent.",
            value_type="string",
        ),
        "claude": claude_reader(
            "max credit (if the page shows a range). ONLY INCLUDE COURSE "
            "CREDITS INFORMATION IF IT'S EXPLICITLY STATED IN THE PAGE. CEUs "
            "(Continuing Education Units) are a separate kind of credit; do "
            "not use CEUs as ordinary course credits. Return the upper end of "
            "an explicitly stated ordinary course credit range. Return null "
            "for a single amount or if no range is printed; a single amount "
            "belongs in schema:value. Copy the printed endpoint as text, "
            "preserving written-out numbers and decimal places. Copy the "
            "requested value verbatim from the supplied source. Preserve "
            "wording, spelling, capitalization, punctuation, whitespace and "
            "printed numeric representations, including written-out numbers "
            "and decimal places. Return the value as a string, not a number, "
            "object or standardized code. Do not summarize, paraphrase, "
            "translate, normalize, infer, convert or map the value. Return "
            "null if absent.",
            value_type="string",
        ),
    },
    "ceterms:LearningProgram": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the upper endpoint of the explicitly printed whole-program "
            "credit range. Return null for a single total or when no range is "
            "printed. Do not calculate totals. Copy the requested value "
            "verbatim from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
            value_type="string",
        ),
        "claude": claude_reader(
            "Copy the upper endpoint of the explicitly printed whole-program "
            "credit range. Return null for a single total or when no range is "
            "printed. Do not calculate totals. Copy the requested value "
            "verbatim from the supplied source. Preserve wording, spelling, "
            "capitalization, punctuation, whitespace and printed numeric "
            "representations, including written-out numbers and decimal "
            "places. Return the value as a string, not a number, object or "
            "standardized code. Do not summarize, paraphrase, translate, "
            "normalize, infer, convert or map the value. Return null if "
            "absent.",
            value_type="string",
        ),
    },
}
