"""ceterms:creditValue>schema:minValue, read from a ceterms:Course or a ceterms:LearningProgram: the low end of a range of credits.

https://credreg.net/ctdl/terms/creditValue. "1-4 Credit hours" is 1, "1.0 - 8.0 Units" is 1, "3,4 Hours." is 3
(a choice is a range), "Two or three credit hours" is 2. A learning
program's "Total Credit Hours 32-36" is 32.
Read with the other credit parts by `extract_credit.course_credits`, or
`extract_credit.learning_program_credits`, so the four always agree.
"""

from __future__ import annotations

from implementations.extract_credit import read_part
from implementations.extract_run import Occurrence, Page, Reading

PROPERTY = "ceterms:creditValue>schema:minValue"
# The classes it is read from, each a CTDL class the command knows.
CLASS = ("ceterms:Course", "ceterms:LearningProgram")


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The first number of a range, or None for one amount."""
    return read_part(occurrence, page, "min")
