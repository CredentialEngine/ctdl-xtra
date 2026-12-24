from __future__ import annotations

import json

from click.testing import CliRunner
from discovery_doubles import seed_crawl_page

from common.object_store import open_store
from implementations.claude_llm import ClaudeReader
from xtra.catalog.discover import main as discover
from xtra.catalog.extract import main as extract
from xtra.catalog.extract import property_registry, supported_properties


def test_saved_crawl_to_claude_discovery_and_extraction(tmp_path, monkeypatch):
    folder = "catalog-example-edu"
    run = "2026-09-17T14:20:01Z"
    store = open_store(str(tmp_path))
    seed_crawl_page(
        store,
        folder,
        run,
        "course",
        "<main><h1>ENG 101 - Writing</h1><p>Write clearly.</p></main>",
        "https://example.edu/eng101",
    )
    calls = []

    def complete(self, task, data, schema):
        calls.append(data)
        assert self.api_key == "test-secret"
        assert self.model == "test-model"
        if "labels" in schema["properties"]:
            return {
                "labels": [
                    {"label": "Course", "evidence": "ENG 101 - Writing"}
                ],
                "page_shape": "detail",
            }
        return {"value": "Writing", "evidence": "ENG 101 - Writing"}

    monkeypatch.setattr(ClaudeReader, "complete", complete)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-secret")
    args = [
        "--catalog-id",
        folder,
        "--crawl-run-id",
        run,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
        "--with-claude",
        "--claude-api-key",
        "test-secret",
        "--claude-model",
        "test-model",
    ]
    discovered = CliRunner().invoke(discover, args)
    assert discovered.exit_code == 0, discovered.output + str(
        discovered.exception
    )
    discovery = json.loads(discovered.output.split("\n\n", 1)[1])
    assert discovery["strategy"] == "claude"
    result = CliRunner().invoke(
        extract,
        [
            "ceterms:name",
            "--class",
            "ceterms:Course",
            *args,
            "--discovery-run-id",
            discovery["discovery_run_id"],
            "--run-id",
            "2026-09-18T00:00:00Z",
            "--only-golden-sample",
        ],
    )
    assert result.exit_code == 0, result.output + str(result.exception)
    report = json.loads(result.output)
    assert report["found"] == 1
    summary = store.get_json(report["summary_keys"][0])
    assert summary["strategy"] == "claude"
    assert summary["model"] == "test-model"
    resource = next(tmp_path.rglob("catalog-example-edu_ENG101.json"))
    assert json.loads(resource.read_text())["value"] == "Writing"
    assert len(calls) == 2
    assert not list(tmp_path.rglob("records"))


def test_claude_requires_key_before_storage(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-be-used")
    args = [
        "--catalog-id",
        "test",
        "--crawl-run-id",
        "2026-09-17T14:20:01Z",
        "--with-claude",
    ]
    assert (
        "requires --claude-api-key" in CliRunner().invoke(discover, args).output
    )
    assert (
        "requires --claude-api-key"
        in CliRunner().invoke(extract, ["ceterms:name", *args]).output
    )


def test_class_wide_learning_program_extraction(tmp_path, monkeypatch):
    folder = "catalog-example-edu"
    run = "2026-09-17T14:20:01Z"
    store = open_store(str(tmp_path))
    seed_crawl_page(
        store,
        folder,
        run,
        "program",
        "<main><h1>Computer Science</h1><p>Study computing.</p></main>",
        "https://example.edu/program",
    )
    calls = []

    def complete(self, task, data, schema, **kwargs):
        if "labels" in schema["properties"]:
            return {
                "labels": [
                    {
                        "label": "LearningOpportunity",
                        "evidence": "Computer Science",
                    }
                ],
                "page_shape": "detail",
            }
        calls.append(data["property"])
        return {"value": None, "evidence": None}

    monkeypatch.setattr(ClaudeReader, "complete", complete)
    args = [
        "--catalog-id",
        folder,
        "--crawl-run-id",
        run,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
    ]
    discovered = CliRunner().invoke(
        discover,
        [
            *args,
            "--with-claude",
            "--claude-api-key",
            "fake-key",
            "--sample-label",
            "LearningOpportunity",
        ],
    )
    assert discovered.exit_code == 0, discovered.output
    report = json.loads(discovered.output.split("\n\n", 1)[1])
    term = "ceterms:LearningProgram"
    result = CliRunner().invoke(
        extract,
        [
            *args,
            "--discovery-run-id",
            report["discovery_run_id"],
            "--class",
            term,
            "--with-claude",
            "--claude-api-key",
            "fake-key",
            "--only-golden-sample",
        ],
    )
    assert result.exit_code == 0, result.output
    report = json.loads(result.output)
    assert report["class"] == [term]
    expected = list(supported_properties(property_registry(), term, "claude"))
    assert report["properties"] == expected
    assert set(calls) == set(expected)
    assert len(calls) == len(expected)
    assert all(
        row["resources_written"] == 1 for row in report["property_reports"]
    )
