"""Claude extraction integration across optional preprocessing runs."""

from __future__ import annotations

import json

import httpx2
import pytest
from click.testing import CliRunner
from discovery_doubles import seed_crawl_page

from common.object_store import open_store
from implementations.claude_llm import ClaudeReader
from implementations.page_stage import run_page_stage, stage_document
from xtra.cli import cli

FOLDER = "catalog-example-edu"
RUN = "2026-09-17T14:20:01Z"
HTML = "<body><div>Institution-wide slogan</div><nav>Menu</nav><div><main><h1>ENG 101 - Writing</h1><p>Write clearly in a variety of contexts. This course introduces the fundamentals of academic writing, research, argumentation, and revision for college students. Students practice interpreting written arguments in diverse academic disciplines, evaluating the credibility of research sources, developing an original thesis, organizing paragraphs, revising drafts, and documenting sources appropriately. They will also examine conventions of academic discourse, work collaboratively to provide constructive feedback, and reflect on their writing practices across several assignments throughout the semester.</p><p>Credits: 3</p></main></div><footer>Footer</footer></body>"


def saved_image_fixture(store, directory, run, png):
    """Supply saved image evidence without a public conversion command."""
    return run_page_stage(
        store,
        store,
        catalog=FOLDER,
        input_id=run,
        source_uri=str(directory),
        target_uri=str(directory),
        command="image",
        strategy="playwright",
        renderer=lambda html: png,
    )


def invoke(command, run, source, target=None, *extra):
    root, _, step = run.partition("__")
    run_args = ["--crawl-run-id", root]
    if step.startswith("discover-"):
        manifest = stage_document(open_store(str(source)), FOLDER, run)
        cleaned = manifest["input_run_id"].partition("__")[2] or "raw"
        run_args += [
            "--discovery-run-id",
            step.removeprefix("discover-"),
            "--cleaned-run-id",
            cleaned,
        ]
    else:
        run_args += ["--cleaned-run-id", step or "raw"]
    command_args = (
        ["clean", "crawl"]
        if command == "clean"
        else ["catalog", *command.split()]
    )
    args = [
        *command_args,
        "--catalog-id",
        FOLDER,
        *run_args,
        "--source-uri",
        str(source),
        "--target-uri",
        str(target or source),
        *extra,
    ]
    return CliRunner().invoke(cli, args)


def result_json(result, discovery=False):
    assert result.exit_code == 0, result.output + str(result.exception)
    return json.loads(
        result.output.split("\n\n", 1)[1] if discovery else result.output
    )


TEST_PNG = b"\x89PNG\r\n\x1a\nmock png"


# Add a case here to exercise a new optional preprocessing path. Both
# per-property and class-wide tests use the same five pages in every case.
@pytest.fixture(
    params=["raw-html", "cleaned-html", "markdown", "cleaned-markdown", "image"]
)
def course_input(request, tmp_path):

    store = open_store(str(tmp_path))
    urls = {f"https://example.edu/eng{n}" for n in range(101, 106)}
    for n in range(101, 106):
        seed_crawl_page(
            store,
            FOLDER,
            RUN,
            f"course-{n}",
            HTML.replace("ENG 101", f"ENG {n}"),
            f"https://example.edu/eng{n}",
        )

    run = RUN
    mode = request.param
    if mode in {"cleaned-html", "cleaned-markdown"}:
        run = result_json(
            invoke("clean", run, tmp_path, None, "--with-site-chrome-removal")
        )["output_run_id"]
    if mode in {"markdown", "cleaned-markdown"}:
        run = result_json(
            invoke("clean", run, tmp_path, None, "--with-markdown")
        )["output_run_id"]
        representation = "markdown"
    elif mode == "image":
        run = saved_image_fixture(store, tmp_path, run, TEST_PNG)[
            "output_run_id"
        ]
        representation = "image"
    else:
        representation = "html"

    discovery = result_json(invoke("discover", run, tmp_path), discovery=True)
    assert not (tmp_path / discovery["output_prefix"] / "pages").exists()
    assert len(list((tmp_path / FOLDER).rglob("*.html"))) == (
        10 if mode.startswith("cleaned-") else 5
    )
    return discovery["output_run_id"], representation, urls


def assert_course_request(data, representation, image=None):
    """Assert the input contract, independently of the property's answer."""
    if data["property"] == "ceterms:inCatalog":
        assert set(data) == {"url", "property"}
        assert image is None
    elif representation == "markdown":
        assert "ENG " in data["saved_markdown"]
        assert "content" not in data
        assert image is None
    elif representation == "image":
        assert image == TEST_PNG
        assert "saved_markdown" not in data and "content" not in data
    else:
        assert representation == "html"
        assert "ENG " in data["content"]
        assert "saved_markdown" not in data
        assert image is None


def test_all_registered_course_properties_use_claude_on_same_five_pages(
    tmp_path, monkeypatch, course_input
):
    from xtra.catalog.extract import property_registry, supported_properties

    discovery_id, representation, urls = course_input
    calls = []

    def complete(self, task, data, schema, *, image=None):
        assert_course_request(data, representation, image)
        calls.append((data["property"], data["url"]))
        assert schema["properties"]["value"]["type"] == ["string", "null"]
        value = "Three" if ".schema:" in data["property"] else "Model answer"
        return {"value": value, "evidence": "Unmodified model evidence"}

    monkeypatch.setattr(ClaudeReader, "complete", complete)
    properties = list(
        supported_properties(property_registry(), "ceterms:Course", "claude")
    )
    assert "ceterms:requires" in properties
    runs = set()
    for prop in properties:
        report = result_json(
            invoke(
                f"extract {prop} --class ceterms:Course",
                discovery_id,
                tmp_path,
                None,
                "--with-claude",
                "--claude-api-key",
                "secret",
                "--only-golden-sample",
                "--limit",
                "5",
            )
        )
        assert (
            report["pages_read"]
            == report["found"]
            == report["resources_written"]
            == 5
        )
        assert report["output_run_id"] not in runs
        runs.add(report["output_run_id"])
        assert ":" not in report["output_run_id"]
        for file in (tmp_path / report["output_prefix"]).rglob(
            "catalog-example-edu_*.json"
        ):
            assert (
                json.loads(file.read_text())["raw_text"]
                == "Unmodified model evidence"
            )
    assert len(calls) == 5 * len(properties)
    assert set(calls) == {(prop, url) for prop in properties for url in urls}


def test_class_wide_claude_extraction_groups_all_properties_and_usage(
    tmp_path, monkeypatch, course_input
):
    import base64

    from common.keys import baseline_record_key, property_key
    from xtra.catalog.extract import property_registry, supported_properties

    store = open_store(str(tmp_path))
    discovery_id, representation, urls = course_input
    calls = []

    def send(url, **kwargs):
        body = kwargs["json"]
        content = body["messages"][0]["content"]
        image = None
        if isinstance(content, list):
            data = json.loads(content[0]["text"])
            image = base64.b64decode(content[1]["source"]["data"])
        else:
            data = json.loads(content)
        assert_course_request(data, representation, image)
        calls.append((data["property"], data["url"]))
        schema = body["output_config"]["format"]["schema"]
        assert schema["properties"]["value"]["anyOf"] == [
            {"type": "string"},
            {"type": "null"},
        ]
        value = "Three" if ".schema:" in data["property"] else "Model answer"
        return httpx2.Response(
            200,
            json={
                "model": "claude-haiku-4-5-20251001",
                "usage": {"input_tokens": 500, "output_tokens": 100},
                "stop_reason": "end_turn",
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            {
                                "value": value,
                                "evidence": "Unmodified model evidence",
                            }
                        ),
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx2, "post", send)
    opts = (
        "--with-claude",
        "--claude-api-key",
        "secret",
        "--claude-model",
        "claude-haiku-4-5-20251001",
        "--class",
        "ceterms:Course",
        "--only-golden-sample",
        "--limit",
        "5",
    )
    report = result_json(invoke("extract", discovery_id, tmp_path, None, *opts))
    props = list(
        supported_properties(property_registry(), "ceterms:Course", "claude")
    )
    assert report["properties"] == props
    assert "ceterms:requires" in props
    assert report["analysis_representation"] == representation
    run = report["output_run_id"]
    assert run.endswith("__extract-" + report["extraction_run_id"])
    assert ":" not in run
    assert not (tmp_path / report["output_prefix"] / "pages").exists()
    assert [r["property"] for r in report["property_reports"]] == props
    assert len(calls) == 5 * len(props)
    assert [p for p, _ in calls] == [p for p in props for _ in range(5)]
    assert set(calls) == {(p, u) for p in props for u in urls}
    assert (
        len(report["summary_keys"]) == len(report["index_keys"]) == len(props)
    )
    assert report["claude_usage"]["calls"] == 5 * len(props)
    assert report["claude_usage"]["total_tokens"] == 3000 * len(props)
    assert report["claude_usage"]["estimated_total_cost_usd"] == pytest.approx(
        0.005 * len(props)
    )
    for r in report["property_reports"]:
        assert r["extraction_run_id"] == report["extraction_run_id"]
        assert r["found"] == r["pages_read"] == 5
        assert r["claude_usage"]["calls"] == 5
        assert r["claude_usage"]["estimated_total_cost_usd"] == 0.005
        assert store.exists(r["claude_usage"]["summary_key"])
        prefix = f"{report['output_prefix']}/claude/ceterms_Course/{property_key(r['property'])}/calls"
        assert len(store.list_keys(prefix)) == 5
    manifest = stage_document(store, FOLDER, run)
    assert manifest["properties"] == props and manifest["status"] == "complete"
    assert manifest["claude_usage"]["calls"] == 5 * len(props)
    # Every resource is in the normal property folder and can be scored in
    # one invocation, using the registered dot-separated property paths.
    baseline_path = tmp_path / "baseline" / "golden"
    baseline = open_store(str(baseline_path))
    for n in range(101, 106):
        baseline.put_json(
            baseline_record_key(FOLDER, RUN, f"course-{n}"),
            [
                {
                    "fields": [
                        {
                            "ctdl_property": p,
                            "value": "Three"
                            if ".schema:" in p
                            else "Model answer",
                            "source_url": f"https://example.edu/eng{n}",
                        }
                        for p in props
                    ]
                }
            ],
        )
    score = CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            RUN,
            "--extraction-run-id",
            report["extraction_run_id"],
            "--source-uri",
            str(tmp_path),
            "--target-uri",
            str(tmp_path),
            "--baseline-uri",
            str(baseline_path),
        ],
    )
    assert score.exit_code == 0, score.output + str(score.exception)
    scores = [
        json.loads(p.read_text())
        for p in (tmp_path / report["output_prefix"]).rglob("golden-score.json")
    ]
    assert {s["ctdl_property"].replace(" ", "") for s in scores} == set(props)
    assert all(
        s["exact"]["outcomes"] == {"match": 5, "mismatch": 0, "missing": 0}
        for s in scores
    )
    # Explicit property still selects only one property, even with --class.
    calls.clear()
    single = result_json(
        invoke("extract ceterms:name", discovery_id, tmp_path, None, *opts)
    )
    assert single["property"] == "ceterms:name" and "properties" not in single
    assert len(calls) == 5 and {p for p, _ in calls} == {"ceterms:name"}
