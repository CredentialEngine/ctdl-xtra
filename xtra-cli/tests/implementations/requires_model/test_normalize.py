"""The copied normalization still turns a course block into the model's training input."""

from __future__ import annotations

from implementations.requires_model.normalize import model_input

# marshall-coun616 from the project's test split: its source_block and the input_text training used.
COUN616_BLOCK = (
    "COUN 616 Domestic Violence1-3 Credit hours\n"
    "An introduction to the epidemiology, dynamics, clinical interventions and treatment of domestic violence.\n"
    "Pre-req: COUN 603 with a minimum grade of C and COUN 607 with a minimum grade of C and (COUN 675 with a "
    "minimum grade of C or COUN 630 with a minimum grade of C) and COUN 555 (may be taken concurrently) with a "
    "minimum grade of C.\n"
    "Concurrent PR: COUN 555\n"
    "Grade Mode: Normal Grading Mode"
)
COUN616_INPUT = (
    "COUN 616 Domestic Violence1-3 Credit hours\n"
    "Prerequisite: COUN 603 with a minimum grade of C and COUN 607 with a minimum grade of C and (COUN 675 with a "
    "minimum grade of C or COUN 630 with a minimum grade of C) and COUN 555 (may be taken concurrently) with a "
    "minimum grade of C.\n"
    "Prerequisite or Corequisite: COUN 555"
)


def test_model_input_matches_the_training_input() -> None:
    assert model_input(COUN616_BLOCK) == COUN616_INPUT
