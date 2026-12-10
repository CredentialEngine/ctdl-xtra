"""ceterms:creditValue>ceterms:creditUnitType, read from a ceterms:Course: the unit the credits are counted in, as printed.

https://credreg.net/ctdl/terms/creditValue. "3 Credit hours" is "Credit hours", "3.0 Units" is "Units", "2 Hours."
is "Hours". CurriQunet prints "(3.0)" with no word: "credit".
Read with the other credit parts by `extract_credit.course_credits`, so the
four always agree.
"""

from __future__ import annotations

from implementations.extract_credit import read_part
from implementations.extract_run import Occurrence, Page, Reading

PROPERTY = "ceterms:creditValue>ceterms:creditUnitType"
# The classes it is read from, each a CTDL class the command knows.
CLASS = ("ceterms:Course",)


def read(occurrence: Occurrence, page: Page) -> Reading:
    """The unit word as printed."""
    return read_part(occurrence, page, "unit")
