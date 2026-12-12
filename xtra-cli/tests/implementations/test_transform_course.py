from __future__ import annotations

from typing import Any

import pytest

from common.keys import property_from_key
from implementations.transform_course import (
    COLUMNS,
    Options,
    cell,
    found_count,
    to_row,
    value_of,
)

OWNER = "ce-0a1b2c3d-0000-4000-8000-00000000c0de"
OFFERER = "ce-0a1b2c3d-0000-4000-8000-000000000001"
OPTIONS = Options()
OWNED = Options(owned_by=OWNER)
DESCRIPTION = "Introduction to the field of accounting."


def _values(**by_property: Any) -> dict[str, dict[str, Any]]:
    """Extracted files by property, named by their folder: ceterms_name."""
    return {
        property_from_key(key): {
            "value": value,
            "source_url": "https://catalog.example.edu/c/1",
        }
        for key, value in by_property.items()
    }


def _course(**extra: Any) -> dict[str, dict[str, Any]]:
    values = {
        "ceterms_identifier": "ACCT20003",
        "ceterms_name": "Principles of Accounting I",
        "ceterms_description": DESCRIPTION,
        "ceterms_inLanguage": "English",
        "ceterms_lifeCycleStatusType": "Active",
        "ceterms_codedNotation": "ACCT 20003",
        "ceterms_inCatalog": "https://catalog.example.edu/c/1",
        "ceterms_creditValue__ceterms_creditUnitType": "credit hours",
        "ceterms_creditValue__schema_value": "3",
    }
    values.update(extra)
    return _values(**values)


def test_the_helper_names_properties_as_the_extraction_does() -> None:
    values = _course()
    assert "ceterms:creditValue > schema:value" in values
    assert "ceterms:creditValue > ceterms:creditUnitType" in values
    assert "ceterms:name" in values


def test_a_blank_or_missing_value_is_none() -> None:
    values = _values(ceterms_name="  ", ceterms_description=None)
    assert value_of(values, "ceterms:name") is None
    assert value_of(values, "ceterms:description") is None
    assert value_of(values, "ceterms:codedNotation") is None
    assert value_of(_values(ceterms_inCatalog=[]), "ceterms:inCatalog") is None
    assert value_of({"ceterms:name": "not a file"}, "ceterms:name") is None


def test_found_count_counts_the_values_present() -> None:
    assert found_count(_values(ceterms_name="A", ceterms_description=None)) == 1


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (None, None),
        ("  credit hours ", "credit hours"),
        ("", None),
        (3, "3"),
        (3.0, "3"),
        (4.5, "4.5"),
        ("three", "three"),
        (True, "TRUE"),
        (False, "FALSE"),
        (["https://a", "", "https://b"], "https://a|https://b"),
        ([], None),
    ],
)
def test_a_value_is_written_as_extracted(value: Any, text: str | None) -> None:
    assert cell(value) == text


def test_a_row_has_no_ctid_column() -> None:
    assert "CTID" not in COLUMNS
    ctid = "ce-22222222-2222-4333-8444-555555555555"
    assert "CTID" not in to_row(_course(ceterms_ctid=ctid), OWNED)


def test_a_row_has_every_template_column_as_extracted() -> None:
    row = to_row(_course(), OWNED)
    assert list(row) == list(COLUMNS)
    assert row == {
        "Owned By": OWNER,
        "Offered By": "same as owner",
        "External Identifier": "ACCT20003",
        "Learning Type": "Course",
        "Learning Opportunity Name": "Principles of Accounting I",
        "Description": DESCRIPTION,
        "Subject Webpage": None,
        "Life Cycle Status Type": "Active",
        "Language": "English",
        "Coded Notation": "ACCT 20003",
        "In Catalog": "https://catalog.example.edu/c/1",
        "Credit Unit Type": "credit hours",
        "Credit Value": "3",
        "Credit Unit Min Value": None,
        "Credit Unit Max Value": None,
        "Is Non-Credit": None,
    }


def test_without_an_owner_the_owner_and_offerer_columns_are_blank() -> None:
    row = to_row(_course(), OPTIONS)
    assert row["Owned By"] is None
    assert row["Offered By"] is None


def test_offerers_named_replace_same_as_owner() -> None:
    options = Options(owned_by=OWNER, offered_by=(OFFERER, OWNER))
    assert to_row(_course(), options)["Offered By"] == f"{OFFERER}|{OWNER}"


def test_values_are_not_judged() -> None:
    row = to_row(
        _course(
            ceterms_description="Thesis.",
            ceterms_name=None,
            ceterms_lifeCycleStatusType="Archived forever",
            ceterms_inLanguage="Klingonese",
            ceterms_creditValue__schema_value="three",
            ceterms_creditValue__schema_minValue="4",
            ceterms_creditValue__schema_maxValue="3",
            ceterms_isNonCredit=True,
        ),
        OPTIONS,
    )
    assert row["Description"] == "Thesis."
    assert row["Learning Opportunity Name"] is None
    assert row["Life Cycle Status Type"] == "Archived forever"
    assert row["Language"] == "Klingonese"
    assert row["Credit Value"] == "three"
    assert (row["Credit Unit Min Value"], row["Credit Unit Max Value"]) == (
        "4",
        "3",
    )
    assert row["Is Non-Credit"] == "TRUE"
