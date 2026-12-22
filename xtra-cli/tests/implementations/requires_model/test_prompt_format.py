"""The copied system prompt is the one the requisite model was trained with."""

from __future__ import annotations

import hashlib

from implementations.extract_qwen import PROMPT_SHA256
from implementations.requires_model.prompt_format import SYSTEM_PROMPT


def test_the_system_prompt_is_the_one_the_model_was_trained_with() -> None:
    assert hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest() == PROMPT_SHA256
