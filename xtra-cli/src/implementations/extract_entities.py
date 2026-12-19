"""Shared CTDL class definitions and identity, independent of strategy."""

from __future__ import annotations

import hashlib

from implementations.discover_rules import collapse
from implementations.extract_course import COURSE
from implementations.extract_learning_program import LEARNING_PROGRAM
from implementations.extract_run import CtdlClass, Occurrence, Page


def named_class(term: str, page_label: str, identification: str) -> CtdlClass:
    """An entity identified by its printed name on a saved page.

    Entity discovery may use any strategy, but identity is calculated here
    in exactly the same way for every strategy.
    """

    def resource_id(occurrence: Occurrence, page: Page, catalog_id: str):
        name = collapse(occurrence.name or "")
        if not name:
            return None
        anchor = f"{term}\0{page.stem}\0{name}"
        digest = hashlib.sha256(anchor.encode()).hexdigest()[:24]
        return f"{catalog_id}_{digest}"

    return CtdlClass(
        term=term,
        page_label=page_label,
        occurrences=None,
        resource_id=resource_id,
        identification=identification,
    )


CREDENTIAL = named_class(
    "ceterms:Credential",
    "Credential",
    "Identify each credential offered by the institution, such as a degree, "
    "certificate, diploma or badge. Ignore unrelated or optional awards and "
    "stackable certificates. Use the exact printed credential name as its identity.",
)
COMPETENCY = named_class(
    "ceasn:Competency",
    "Competency",
    "Identify each distinct skill, competency or learning outcome in a dedicated "
    "list. Exclude prerequisite skills, courses, technologies and tools. "
    "Use the complete printed item as its identity, never splitting phrases.",
)
COMPETENCY_FRAMEWORK = named_class(
    "ceasn:CompetencyFramework",
    "Competency",
    "Identify each distinct printed framework or encompassing program/course "
    "heading governing the competency list. Use the complete printed heading "
    "as its identity. Do not invent a framework.",
)

ENTITY_CLASSES = (
    COURSE,
    LEARNING_PROGRAM,
    CREDENTIAL,
    COMPETENCY,
    COMPETENCY_FRAMEWORK,
)
