"""ceterms:creditValue.ceterms:creditUnitType, read from a ceterms:Course or a ceterms:LearningProgram: the unit the credits are counted in, as printed.

https://credreg.net/ctdl/terms/creditValue. "3 Credit hours" is "Credit hours", "3.0 Units" is "Units", "2 Hours."
is "Hours". CurriQunet prints "(3.0)" with no word: "credit". A learning
program's total under a "UNITS" column is "UNITS".
Read with the other credit parts by `extract_credit.course_credits`, or
`extract_credit.learning_program_credits`, so the four always agree.
"""

from __future__ import annotations

from implementations.extract_claude import claude_reader
from implementations.extract_credit import read_part
from implementations.extract_openai import openai_reader
from implementations.extract_run import Occurrence, Page, Reading, naive_reader

PROPERTY = "ceterms:creditValue.ceterms:creditUnitType"


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The unit word as printed."""
    return read_part(occurrence, page, "unit")


# Supported classes and extraction strategies.
READERS = {
    "ceterms:Course": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "type of credits, as explicitly printed on the page. Only include "
            "the type if it's CLEARLY stated in the page somewhere. Copy the "
            "printed credit unit words (e.g. credit hours, units, semester "
            "credits), preserving casing and wording; do not infer or map "
            "them to a standardized CTDL enum. Sometimes the course has a "
            "special type of credit: CEUs (Continuing Education Units). (If "
            "you see CEU values in the page, that's the same as Continuing "
            "Education Units.) A course may have both normal credits and "
            "CEUs. CEUs are a separate kind of credit, not the ordinary "
            "credit unit. If the page says Credit/Nondegree-Applicable or "
            "Credit/Degree Applicable, those labels alone do not specify a "
            "unit. It is ok to have a credit amount without a credit unit if "
            "the page doesn't mention the type. Return null if no ordinary "
            "credit unit is explicitly stated, including noncredit or "
            "CEU-only courses. IF THERE ARE NO CLEARLY STATED COURSE CREDITS "
            "INFORMATION, RETURN NULL. ONLY INCLUDE COURSE CREDITS "
            "INFORMATION IF IT'S EXPLICITLY STATED IN THE PAGE! Copy the "
            "requested value verbatim from the supplied source. Preserve "
            "wording, spelling, capitalization, punctuation, whitespace and "
            "printed numeric representations, including written-out numbers "
            "and decimal places. Return the value as a string, not a number, "
            "object or standardized code. Do not summarize, paraphrase, "
            "translate, normalize, infer, convert or map the value. Return "
            "null if absent.",
        ),
        "claude": claude_reader(
            "type of credits, as explicitly printed on the page. Only include "
            "the type if it's CLEARLY stated in the page somewhere. Copy the "
            "printed credit unit words (e.g. credit hours, units, semester "
            "credits), preserving casing and wording; do not infer or map "
            "them to a standardized CTDL enum. Sometimes the course has a "
            "special type of credit: CEUs (Continuing Education Units). (If "
            "you see CEU values in the page, that's the same as Continuing "
            "Education Units.) A course may have both normal credits and "
            "CEUs. CEUs are a separate kind of credit, not the ordinary "
            "credit unit. If the page says Credit/Nondegree-Applicable or "
            "Credit/Degree Applicable, those labels alone do not specify a "
            "unit. It is ok to have a credit amount without a credit unit if "
            "the page doesn't mention the type. Return null if no ordinary "
            "credit unit is explicitly stated, including noncredit or "
            "CEU-only courses. IF THERE ARE NO CLEARLY STATED COURSE CREDITS "
            "INFORMATION, RETURN NULL. ONLY INCLUDE COURSE CREDITS "
            "INFORMATION IF IT'S EXPLICITLY STATED IN THE PAGE! Copy the "
            "requested value verbatim from the supplied source. Preserve "
            "wording, spelling, capitalization, punctuation, whitespace and "
            "printed numeric representations, including written-out numbers "
            "and decimal places. Return the value as a string, not a number, "
            "object or standardized code. Do not summarize, paraphrase, "
            "translate, normalize, infer, convert or map the value. Return "
            "null if absent.",
        ),
    },
    "ceterms:LearningProgram": {
        "naive": naive_reader(read),
        "openai": openai_reader(
            "Copy the explicitly printed credit unit of the whole program "
            "total, including clock hours if printed. Do not infer the unit "
            "or map it to an enum. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
        ),
        "claude": claude_reader(
            "Copy the explicitly printed credit unit of the whole program "
            "total, including clock hours if printed. Do not infer the unit "
            "or map it to an enum. Copy the requested value verbatim from the "
            "supplied source. Preserve wording, spelling, capitalization, "
            "punctuation, whitespace and printed numeric representations, "
            "including written-out numbers and decimal places. Return the "
            "value as a string, not a number, object or standardized code. Do "
            "not summarize, paraphrase, translate, normalize, infer, convert "
            "or map the value. Return null if absent.",
        ),
    },
}
