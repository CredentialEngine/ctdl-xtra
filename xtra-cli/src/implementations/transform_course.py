"""ceterms:Course: extracted values to a row of the Publisher's Bulk Upload
CSV.

A course is a row of the Bulk Upload template for Learning Opportunities,
with Learning Type "Course". Each column below is the template column, by
its header, that the value goes in.

Each extracted value goes in its column as extracted; the transform does
not check or correct it.

Several files of one course (a course read from a listing page and from its
own page) are rows with one External Identifier. The CSV has no CTID
column: xtra makes no CTIDs.

Phase 1 properties only. A property the extraction run has and this module
does not know is ignored and counted.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

TERM = "ceterms:Course"
LEARNING_TYPE = "Course"

# Template column -> the extracted property it is read from. None: set by
# the transform, not extracted.
COLUMNS: dict[str, str | None] = {
    "Owned By": None,
    "Offered By": None,
    "External Identifier": "ceterms:identifier",
    "Learning Type": None,
    "Learning Opportunity Name": "ceterms:name",
    "Description": "ceterms:description",
    "Subject Webpage": "ceterms:subjectWebpage",
    "Life Cycle Status Type": "ceterms:lifeCycleStatusType",
    "Language": "ceterms:inLanguage",
    "Coded Notation": "ceterms:codedNotation",
    "In Catalog": "ceterms:inCatalog",
    "Credit Unit Type": "ceterms:creditValue > ceterms:creditUnitType",
    "Credit Value": "ceterms:creditValue > schema:value",
    "Credit Unit Min Value": "ceterms:creditValue > schema:minValue",
    "Credit Unit Max Value": "ceterms:creditValue > schema:maxValue",
    "Is Non-Credit": "ceterms:isNonCredit",
}
PROPERTIES = frozenset(p for p in COLUMNS.values() if p)


@dataclass(frozen=True)
class Options:
    """What the transform takes from the command line, not the pages.
    Nothing here is particular to a class."""

    owned_by: str | None = None
    offered_by: tuple[str, ...] = ()


def value_of(values: dict[str, dict[str, Any]], prop: str) -> Any:
    """The value extracted for the property, or None."""
    file = values.get(prop)
    if not isinstance(file, dict):
        return None
    value = file.get("value")
    if isinstance(value, str) and not value.strip():
        return None
    if value == []:
        return None
    return value


def found_count(values: dict[str, dict[str, Any]]) -> int:
    """How many properties have a value: the most complete file of a
    course comes first."""
    return sum(1 for prop in values if value_of(values, prop) is not None)


def cell(value: Any) -> str | None:
    """A value as the CSV writes it: text as extracted (trimmed), a whole
    number without ".0", true and false as the template's TRUE and FALSE,
    several values with "|" between them."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, list | tuple):
        parts = [cell(v) for v in value]
        return "|".join(p for p in parts if p) or None
    return str(value).strip() or None


def to_row(
    values: dict[str, dict[str, Any]], options: Options
) -> dict[str, str | None]:
    """One resource's extracted values as a template row, each in its
    column as extracted."""
    row = {
        column: cell(value_of(values, prop)) if prop else None
        for column, prop in COLUMNS.items()
    }
    row["Owned By"] = options.owned_by
    row["Offered By"] = "|".join(options.offered_by) or (
        "same as owner" if options.owned_by else None
    )
    row["Learning Type"] = LEARNING_TYPE
    return row
