from __future__ import annotations

import json

from click.testing import CliRunner
from discovery_doubles import seed_crawl_page

from common.object_store import open_store
from implementations.openai_llm import OpenAIReader
from xtra.catalog.discover import main as discover
from xtra.catalog.extract import main as extract


def test_saved_crawl_to_openai_discovery_and_extraction(tmp_path, monkeypatch):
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

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    monkeypatch.setenv("OPENAI_API_KEY", "test-secret")
    args = [
        "--catalog-id",
        folder,
        "--crawl-run-id",
        run,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
        "--with-openai",
        "--openai-api-key",
        "test-secret",
        "--model",
        "test-model",
    ]
    discovered = CliRunner().invoke(discover, args)
    assert discovered.exit_code == 0, discovered.output + str(
        discovered.exception
    )
    discovery = json.loads(discovered.output.split("\n\n", 1)[1])
    assert discovery["strategy"] == "openai"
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
    assert summary["strategy"] == "openai"
    assert summary["model"] == "test-model"
    resource = next(tmp_path.rglob("catalog-example-edu_ENG101.json"))
    assert json.loads(resource.read_text())["value"] == "Writing"
    assert len(calls) == 2
    assert not list(tmp_path.rglob("records"))


def test_openai_requires_key_before_storage(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-be-used")
    args = [
        "--catalog-id",
        "test",
        "--crawl-run-id",
        "2026-09-17T14:20:01Z",
        "--with-openai",
    ]
    assert (
        "requires --openai-api-key" in CliRunner().invoke(discover, args).output
    )
    assert (
        "requires --openai-api-key"
        in CliRunner().invoke(extract, ["ceterms:name", *args]).output
    )
