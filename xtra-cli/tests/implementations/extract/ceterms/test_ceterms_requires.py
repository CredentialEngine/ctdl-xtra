from implementations.extract.ceterms.ceterms_requires import (
    PROPERTY,
    READERS,
    condition_profile,
)


def test_requires_uses_the_existing_condition_profile_shape():
    assert condition_profile("ENG 100 or ENG 101.") == [
        {"ceterms:name": "ENG 100 or ENG 101."}
    ]


def test_requires_registers_its_supported_strategy():
    assert PROPERTY == "ceterms:requires"
    assert set(READERS["ceterms:Course"]) == {"openai", "claude"}
