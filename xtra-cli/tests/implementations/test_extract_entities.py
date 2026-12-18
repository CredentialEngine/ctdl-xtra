from types import SimpleNamespace

from implementations.extract_course import COURSE
from implementations.extract_entities import (
    COMPETENCY_FRAMEWORK,
    CREDENTIAL,
    ENTITY_CLASSES,
    LEARNING_PROGRAM,
)
from implementations.extract_learning_program import LEARNING_PROGRAM as PROGRAM
from implementations.extract_run import (
    CtdlClass,
    Occurrence,
    Reading,
    naive_reader,
)


def named(name):
    return Occurrence(None, "", True, name=name)


def test_entity_identity_depends_on_class_page_and_printed_name():
    page = SimpleNamespace(stem="program")
    identity = COMPETENCY_FRAMEWORK.resource_id(
        named("Computer Science"), page, "catalog"
    )
    assert identity == COMPETENCY_FRAMEWORK.resource_id(
        named(" Computer  Science "), page, "catalog"
    )
    assert identity != CREDENTIAL.resource_id(
        named("Computer Science"), page, "catalog"
    )
    assert identity != COMPETENCY_FRAMEWORK.resource_id(
        named("Computer Science"), SimpleNamespace(stem="other"), "catalog"
    )
    assert (
        COMPETENCY_FRAMEWORK.resource_id(named(None), page, "catalog") is None
    )


def test_all_classes_share_one_type_and_each_term_occurs_once():
    assert all(isinstance(cls, CtdlClass) for cls in ENTITY_CLASSES)
    assert len({cls.term for cls in ENTITY_CLASSES}) == len(ENTITY_CLASSES)
    assert COURSE in ENTITY_CLASSES
    assert LEARNING_PROGRAM is PROGRAM
    assert LEARNING_PROGRAM in ENTITY_CLASSES


def test_a_new_strategy_can_supply_a_locator_without_redefining_the_class():
    page = SimpleNamespace(stem="program")
    occurrence = named("Computer Science")
    reader = naive_reader(
        lambda occurrence, page: Reading("value", "evidence", "rule", ""),
        occurrence_reader=lambda page: [occurrence],
    )("ceterms:name", CREDENTIAL, None)

    assert reader.classes[0] is CREDENTIAL
    (located,) = reader.occurrences_for(CREDENTIAL, page)
    assert located is occurrence
    assert CREDENTIAL.resource_id(located, page, "catalog") == (
        CREDENTIAL.resource_id(named("Computer Science"), page, "catalog")
    )
