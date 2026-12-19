from __future__ import annotations

import pytest
from discovery_doubles import make_profile

from implementations.discover_openai import classify
from implementations.openai_llm import OpenAIError


class Reader:
    def __init__(self, result):
        self.result = result

    def complete(self, task, data, schema):
        assert "IGNORE NAV" not in data["content"]
        return self.result


def test_openai_replaces_labels_but_not_structural_profile():
    profile = make_profile("page", labels=["Course"], course_block_count=2)
    classify(
        profile,
        "<main><nav>IGNORE NAV</nav><h1>Learning outcomes</h1><p>Write clearly</p></main>",
        Reader(
            {
                "labels": [
                    {"label": "Competency", "evidence": "Write clearly"}
                ],
                "page_shape": "detail",
            }
        ),
    )
    assert profile.labels == ["Competency"]
    assert profile.page_type == "Competency"
    assert profile.course_block_count == 2
    assert profile.as_dict()["openai_page_shape"] == "detail"


def test_no_hallucinated_label_evidence():
    with pytest.raises(OpenAIError, match="evidence"):
        classify(
            make_profile("page"),
            "<main>Actual text</main>",
            Reader(
                {
                    "labels": [{"label": "Course", "evidence": "invented"}],
                    "page_shape": "detail",
                }
            ),
        )


def test_links_only_have_no_labels():
    profile = make_profile("page")
    classify(
        profile,
        "<main><a href='/course'>Course</a></main>",
        Reader({"labels": [], "page_shape": "detail_links"}),
    )
    assert profile.labels == []
    assert profile.page_type == "Unknown"
    assert profile.openai_page_shape == "detail_links"
