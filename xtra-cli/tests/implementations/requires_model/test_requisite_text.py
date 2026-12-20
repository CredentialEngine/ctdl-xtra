"""The copied requisite-line filter keeps the title and the requisite lines, nothing else."""

from __future__ import annotations

from implementations.requires_model.requisite_text import requisite_text


def test_keeps_the_title_and_requisite_lines() -> None:
    block = (
        "CHEM 104 General Chemistry II\n"
        "Continuation of CHEM 103.\n"
        "Prerequisite: CHEM 103.\n"
        "Offered spring."
    )

    assert (
        requisite_text(block)
        == "CHEM 104 General Chemistry II\nPrerequisite: CHEM 103."
    )
