"""ceterms:creditValue>schema:value, read from a ceterms:Course or a ceterms:LearningProgram: the credits when they are one amount.

https://credreg.net/ctdl/terms/creditValue. "3 Credit hours" is 3, "(1.0)" is 1, "Three credit hours." is 3,
"0.5 Units" is 0.5. A range ("1-4 Credit hours") has no value; its ends
are minValue and maxValue. A learning program's is its total: "A minimum of
120 credit hours are required" is 120.
Read with the other credit parts by `extract_credit.course_credits`, or
`extract_credit.learning_program_credits`, so the four always agree.
"""

from __future__ import annotations

from implementations.extract_credit import read_part
from implementations.extract_run import Occurrence, Page, Reading

PROPERTY = "ceterms:creditValue>schema:value"
# The classes it is read from, each a CTDL class the command knows.
CLASS = ("ceterms:Course", "ceterms:LearningProgram")


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The number of credits, or None for a range."""
    return read_part(occurrence, page, "value")
