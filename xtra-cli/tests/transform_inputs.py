"""Extraction files for the transform tests, written as `xtra catalog
extract` writes them: one file a property of a resource.

The values are from the UALR catalog (catalog-ualr-edu, crawled
2026-10-18), most descriptions cut short. Together they hold the cases the
transform must handle: a credit range, no credits, the unit words "credit
hours", "hours", "credits" and "Credits Hours", a course read from two and
from three pages, a short description, no description and an en dash.
"""

from __future__ import annotations

from typing import Any

from common.keys import extract_resource_key

CATALOG, RUN, EXTRACTION = "ualr", "r1", "e1"
TERM = "ceterms:Course"
OWNER = "ce-0a1b2c3d-0000-4000-8000-00000000c0de"


def page(catalog: int, course: int) -> str:
    return (
        "https://catalog.ualr.edu/preview_course_nopop.php"
        f"?catoid={catalog}&coid={course}"
    )


def course(
    code: str,
    name: str,
    description: str | None,
    url: str,
    credits: int | None = None,
    unit: str | None = "credit hours",
    minimum: int | None = None,
    maximum: int | None = None,
) -> dict[str, Any]:
    """One resource's extracted values by property, as extract finds them
    on one page."""
    has_credit = credits is not None or minimum is not None
    return {
        "ceterms:identifier": code.replace(" ", ""),
        "ceterms:codedNotation": code,
        "ceterms:name": name,
        "ceterms:description": description,
        "ceterms:inLanguage": "English",
        "ceterms:lifeCycleStatusType": "Active",
        "ceterms:inCatalog": url,
        "ceterms:creditValue > ceterms:creditUnitType": (
            unit if has_credit else None
        ),
        "ceterms:creditValue > schema:value": credits,
        "ceterms:creditValue > schema:minValue": minimum,
        "ceterms:creditValue > schema:maxValue": maximum,
    }


ACCT20003_DESCRIPTION = (
    "Was ACCT 2310. Introduction to the field of accounting, fundamentals "
    "of financial accounting, recording, summarizing, and reporting cycle. "
    "Principles of asset valuation and income measurement; accounting "
    "systems and internal controls. (ACTS Course Number ACCT 2003)"
)
DRUG_TRADE = (
    "A comprehensive understanding of the global drug trade. Cross listed as {}"
)

# Resource id -> values. Ids ending -2 and -3 are more pages of one course.
COURSES: dict[str, dict[str, Any]] = {
    "catalog-ualr-edu_ACCT20003": course(
        "ACCT 20003",
        "Principles of Accounting I",
        ACCT20003_DESCRIPTION,
        page(43, 135141),
        credits=3,
    ),
    "catalog-ualr-edu_ACCT41163": course(
        "ACCT 41163",
        "Accounting Issues",
        "Was ACCT 4311. This is the capstone course for the undergraduate "
        "accounting major.",
        page(43, 135153),
    ),
    "catalog-ualr-edu_ACCT49861": course(
        "ACCT 49861",
        "Independent Study",
        "Was ACCT 4199. Independent investigation under faculty supervision.",
        page(43, 135150),
        minimum=2,
        maximum=3,
    ),
    "catalog-ualr-edu_ADPR49002": course(
        "ADPR 49002",
        "Independent Study",
        "Was ADVT 4290.",
        page(43, 135202),
        minimum=2,
        maximum=3,
    ),
    "catalog-ualr-edu_ANTH11534": course(
        "ANTH 11534",
        "Biological Anthropology",
        None,
        "https://catalog.ualr.edu/content.php?catoid=43&navoid=5042",
    ),
    "catalog-ualr-edu_ANTH11534-2": course(
        "ANTH 11534",
        "Biological Anthropology",
        "Was ANTH 1415. A hands-on examination of the study of past and "
        "present human and nonhuman primates as biological organisms.",
        page(43, 135204),
        credits=4,
    ),
    "catalog-ualr-edu_ASCI90001": course(
        "ASCI 90001",
        "Doctoral Research/Dissertation",
        None,
        page(42, 132661),
        credits=1,
    ),
    "catalog-ualr-edu_ASTR20103": course(
        "ASTR 20103",
        "Intermediate Astronomy",
        "Was ASTR 2300. An Allegra-based astronomy course.",
        page(43, 135379),
        credits=3,
        unit="hours",
    ),
    "catalog-ualr-edu_CRJU31803": course(
        "CRJU 31803",
        "History and Globalization of the Drug Trade",
        DRUG_TRADE.format("ECON 3371, HIST 3318"),
        page(43, 137783),
        credits=3,
    ),
    "catalog-ualr-edu_CRJU31803-2": course(
        "CRJU 31803",
        "History and Globalization of the Drug Trade",
        DRUG_TRADE.format("ECON 3371 and HIST 3318"),
        page(43, 137784),
        credits=3,
    ),
    "catalog-ualr-edu_CRJU31803-3": course(
        "CRJU 31803",
        "History and Globalization of the Drug Trade",
        DRUG_TRADE.format("ECON 3372 and HIST 3318"),
        page(43, 137785),
        credits=3,
    ),
    "catalog-ualr-edu_HHPR45003": course(
        "HHPR 45003",
        "Methods and Techniques of Teaching Physical Education 6-12",
        "Was HHPS 4350. Provides a detailed review of the analysis and "
        "application of the major responsibilities.",
        page(43, 136223),
        credits=3,
        unit="credits",
    ),
    "catalog-ualr-edu_INTR48003": course(
        "INTR 48003",
        "Advanced Transliteration: English – English",
        "Was INTR 4380. Continuation of sign-to-voice and voice-to-sign "
        "transliterating skills development.",
        page(43, 136430),
        credits=3,
    ),
    "catalog-ualr-edu_LAWW60001": course(
        "LAWW 60001",
        "Law Review I",
        "Students who expect to receive one hour of Law Review credit "
        "should register for the appropriate course.",
        page(44, 139237),
        credits=1,
        unit="Credits Hours",
    ),
}


def write_extraction(
    store: Any, courses: dict[str, dict[str, Any]] = COURSES
) -> None:
    """Each resource's values as the files of one extraction run."""
    for resource_id, values in courses.items():
        for prop, value in values.items():
            key = extract_resource_key(
                CATALOG, RUN, EXTRACTION, TERM, prop, resource_id
            )
            store.put_json(
                key,
                {
                    "type": TERM,
                    "resource_id": resource_id,
                    "ctdl_property": prop,
                    "value": value,
                    "source_url": values["ceterms:inCatalog"],
                },
            )
