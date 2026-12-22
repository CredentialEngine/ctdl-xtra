"""The qwen strategy: the training request goes to the model, its answer comes back as structured profiles."""

from __future__ import annotations

import pytest

from implementations.discover_dom import parse
from implementations.extract_course import COURSE_TERM, course_occurrences
from implementations.extract_qwen import (
    MAX_TOKENS,
    QwenReader,
    messages_for,
    qwen_client,
    qwen_reader,
)
from implementations.extract_run import ExtractionError, Page
from implementations.requires_model.block_text import text_of
from implementations.requires_model.prompt_format import SYSTEM_PROMPT

COURSE_PAGE = """
<html><body><main>
<div class="courseblock">
  <p class="courseblocktitle"><strong>PHYS 2124 University Physics II</strong></p>
  <p>A continuation of PHYS 2114 covering electricity, magnetism, and optics.</p>
  <p>Prerequisite: PHYS 2114 or permission of instructor. Pre/Corequisite: MATH 2924.</p>
</div>
</main></body></html>
"""


class FakeServer:
    """Records each chat request and answers with the next canned answer."""

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.requests: list[dict] = []

    def __call__(self, body: dict) -> dict:
        self.requests.append(body)
        return {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": self.answers.pop(0),
                    }
                }
            ]
        }


def course_page() -> Page:
    return Page(
        stem="phys2124",
        url="https://example.edu/phys",
        soup=parse(COURSE_PAGE),
        platform="",
        profile={},
    )


def read_course(*answers: str):
    server = FakeServer(*answers)
    extractor = qwen_reader()(
        "ceterms:requires", _course_class(), QwenReader("http://model", server)
    )
    page = course_page()
    occurrence = course_occurrences(page)[0]
    return extractor.read(occurrence, page), server, occurrence


def _course_class():
    from xtra.catalog.extract import CLASSES

    return CLASSES[COURSE_TERM]


def test_the_request_is_the_training_prompt_greedy() -> None:
    _, server, occurrence = read_course("prerequisite: PHYS 2114")

    body = server.requests[0]
    user, messages = messages_for(text_of(occurrence.element))
    assert body["messages"] == messages
    assert body["messages"][0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert body["temperature"] == 0
    assert body["max_tokens"] == MAX_TOKENS
    assert "Prerequisite: PHYS 2114 or permission of instructor." in user


def test_an_answer_becomes_structured_profiles() -> None:
    reading, _, _ = read_course(
        "prerequisite: PHYS 2114 OR [permission of instructor]; coPrerequisite: MATH 2924"
    )

    assert reading.value == {
        "prerequisite": {
            "alternativeCondition": [
                {"targetLearningOpportunity": ["PHYS 2114"]},
                {"condition": ["permission of instructor"]},
            ]
        },
        "coPrerequisite": {"targetLearningOpportunity": ["MATH 2924"]},
    }
    assert reading.strategy.startswith("qwen:")
    assert reading.reason == ""
    assert "Prerequisite: PHYS 2114" in reading.raw_text


def test_none_means_no_requisites() -> None:
    reading, _, _ = read_course("none")

    assert reading.value is None
    assert reading.reason == "no_candidate"


def test_an_unparseable_answer_is_kept_for_review() -> None:
    reading, _, _ = read_course("prerequisite: (PHYS 2114")

    assert reading.value is None
    assert reading.reason == "invalid_answer"
    assert reading.raw_text.endswith("answer: prerequisite: (PHYS 2114")


def test_the_url_picks_the_transport() -> None:
    assert qwen_client("http://127.0.0.1:8080").transport == "http"
    with pytest.raises(ValueError, match="--qwen-url"):
        qwen_client("ftp://model")


def test_an_unreachable_server_stops_the_run() -> None:
    reader = qwen_client(
        "http://127.0.0.1:9", timeout=2
    )  # nothing listens on the discard port

    with pytest.raises(ExtractionError, match="did not answer"):
        reader.complete([{"role": "user", "content": "x"}])
