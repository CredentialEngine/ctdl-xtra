"""The copied expression parser turns the model's answer into structured profiles."""

from __future__ import annotations

import pytest

from implementations.requires_model.requisite_expr import (
    ExpressionError,
    parse_expression,
)


def test_an_answer_parses_to_structured_profiles() -> None:
    label = parse_expression(
        "prerequisite: PHYS 2114 OR [permission of instructor]; coPrerequisite: MATH 2924"
    )

    assert label == {
        "prerequisite": {
            "alternativeCondition": [
                {"targetLearningOpportunity": ["PHYS 2114"]},
                {"condition": ["permission of instructor"]},
            ]
        },
        "coPrerequisite": {"targetLearningOpportunity": ["MATH 2924"]},
    }


def test_an_unbalanced_answer_is_an_expression_error() -> None:
    with pytest.raises(ExpressionError):
        parse_expression("prerequisite: (PHYS 2114")
