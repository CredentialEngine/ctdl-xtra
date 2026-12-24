"""OpenAI integration across optional preprocessing runs."""

from __future__ import annotations

import json
from pathlib import Path

import httpx2
import pytest
from click.testing import CliRunner
from discovery_doubles import seed_crawl_page

from common.object_store import open_store
from implementations.openai_llm import OpenAIReader
from implementations.page_stage import run_page_stage, stage_document
from xtra.cli import cli

FOLDER = "catalog-example-edu"
RUN = "2026-09-17T14:20:01Z"
HTML = "<body><div>Institution-wide slogan</div><nav>Menu</nav><div><main><h1>ENG 101 - Writing</h1><p>Write clearly in a variety of contexts. This course introduces the fundamentals of academic writing, research, argumentation, and revision for college students. Students practice interpreting written arguments in diverse academic disciplines, evaluating the credibility of research sources, developing an original thesis, organizing paragraphs, revising drafts, and documenting sources appropriately. They will also examine conventions of academic discourse, work collaboratively to provide constructive feedback, and reflect on their writing practices across several assignments throughout the semester.</p><p>Credits: 3</p></main></div><footer>Footer</footer></body>"


def setup(tmp_path):
    store = open_store(str(tmp_path))
    seed_crawl_page(
        store, FOLDER, RUN, "course", HTML, "https://example.edu/eng101"
    )
    return store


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


def test_openai_consumes_saved_markdown_and_cross_store_run_ids(
    tmp_path, monkeypatch
):
    raw, cleaned_store, md_store, discover_store, extract_store = [
        tmp_path / n
        for n in ("raw", "cleaned", "md", "discovered", "extracted")
    ]
    setup(raw)
    cleaned = result_json(invoke("clean", RUN, raw, cleaned_store))
    markdown = result_json(
        invoke(
            "clean",
            cleaned["run_id"],
            cleaned_store,
            md_store,
            "--with-markdown",
        )
    )
    calls = []

    def complete(self, task, data, schema):
        assert "ENG 101 - Writing" in data["saved_markdown"]
        calls.append(data)
        if "labels" in schema["properties"]:
            assert (
                "Menu" not in data["content"]
                and "Footer" not in data["content"]
            )
            return {
                "labels": [
                    {"label": "Course", "evidence": "ENG 101 - Writing"}
                ],
                "page_shape": "detail",
            }
        return {"value": "Writing", "evidence": "ENG 101 - Writing"}

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    opts = ("--with-openai", "--api-key", "secret")
    discovered = result_json(
        invoke("discover", markdown["run_id"], md_store, discover_store, *opts),
        discovery=True,
    )
    manifest = stage_document(
        open_store(str(discover_store)), FOLDER, discovered["output_run_id"]
    )
    assert manifest["page_source_uri"] == str(md_store)
    assert manifest["page_source_run_id"] == markdown["run_id"]
    assert not (discover_store / discovered["output_prefix"] / "pages").exists()
    assert not list(discover_store.rglob("*.meta.json"))
    assert not list(discover_store.rglob("*.html"))
    report = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            discovered["output_run_id"],
            discover_store,
            extract_store,
            *opts,
        )
    )
    assert report["found"] == 1
    assert report["analysis_representation"] == "markdown"
    assert len(calls) == 2
    assert open_store(str(extract_store)).exists(report["summary_keys"][0])
    assert not list(extract_store.rglob("*.html"))
    record = json.loads(
        next(
            (extract_store / report["output_prefix"]).rglob(
                "catalog-example-edu_ENG101.json"
            )
        ).read_text()
    )
    assert Path(record["source_html"]) == (
        md_store / markdown["output_prefix"] / "pages" / "course.html"
    )
    assert Path(record["source_html"]).is_file()
    extraction = stage_document(
        open_store(str(extract_store)), FOLDER, report["output_run_id"]
    )
    assert extraction["evidence_uri"] == str(md_store)
    assert extraction["evidence_run_id"] == markdown["run_id"]


def test_openai_cleaning_flags_are_removed(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    setup(tmp_path)
    assert (
        "No such option"
        in invoke("clean", RUN, tmp_path, None, "--with-openai").output
    )
    assert (
        "No such option"
        in invoke("discover", RUN, tmp_path, None, "--clean-with-openai").output
    )


def test_image_run_is_used_by_openai_discovery_and_extraction(
    tmp_path, monkeypatch
):
    png = b"\x89PNG\r\n\x1a\nmock png"
    store = setup(tmp_path)
    image = saved_image_fixture(store, tmp_path, RUN, png)
    assert image["representation"] == "image"
    seen = []

    def complete(self, task, data, schema, *, image=None):
        assert image == png
        seen.append(data)
        if "labels" in schema["properties"]:
            return {
                "labels": [
                    {"label": "Course", "evidence": "ENG 101 - Writing"}
                ],
                "page_shape": "detail",
            }
        return {"value": "Writing", "evidence": "ENG 101 - Writing"}

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    opts = ("--with-openai", "--api-key", "secret")
    discovered = result_json(
        invoke("discover", image["run_id"], tmp_path, None, *opts),
        discovery=True,
    )
    report = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            discovered["output_run_id"],
            tmp_path,
            None,
            *opts,
        )
    )
    assert report["analysis_representation"] == "image"
    assert report["found"] == 1 and len(seen) == 2


def test_openai_reuses_original_discovery_golden_sample_on_markdown(
    tmp_path, monkeypatch
):
    from common.keys import baseline_record_key

    store = setup(tmp_path)
    original = result_json(invoke("discover", RUN, tmp_path), discovery=True)
    discovery_id = original["discovery_run_id"]
    cleaned = result_json(
        invoke("clean", RUN, tmp_path, None, "--with-site-chrome-removal")
    )
    markdown = result_json(
        invoke(
            "clean", cleaned["output_run_id"], tmp_path, None, "--with-markdown"
        )
    )
    calls = []

    def complete(self, task, data, schema):
        assert "ENG 101 - Writing" in data["saved_markdown"]
        assert "content" not in data
        calls.append(data)
        return {"value": "Writing", "evidence": "ENG 101 - Writing"}

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    report = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            markdown["output_run_id"],
            tmp_path,
            None,
            "--with-openai",
            "--api-key",
            "secret",
            "--discovery-run-id",
            discovery_id,
            "--only-golden-sample",
            "--limit",
            "1",
        )
    )
    assert report["found"] == report["pages_read"] == len(calls) == 1
    assert report["analysis_representation"] == "markdown"
    assert report["output_run_id"].endswith(
        "__extract-" + report["extraction_run_id"]
    )
    for key in (
        "run_id",
        "input_run_id",
        "output_run_id",
        "discovery_run_id",
        "discovery_source_run_id",
        "extraction_run_id",
    ):
        assert ":" not in report[key], key
    assert report["discovery_source_run_id"] == RUN.replace(":", "-")
    manifest = stage_document(store, FOLDER, report["output_run_id"])
    assert manifest["root_crawl_run_id"] == RUN.replace(":", "-")
    assert manifest["input_run_id"] == markdown["output_run_id"]
    assert manifest["discovery_run_id"] == discovery_id
    baseline_path = tmp_path / "baseline" / "golden"
    open_store(str(baseline_path)).put_json(
        baseline_record_key(FOLDER, RUN, "course"),
        [
            {
                "fields": [
                    {
                        "ctdl_property": "ceterms:name",
                        "value": "Writing",
                        "source_url": "https://example.edu/eng101",
                    }
                ]
            }
        ],
    )
    score_result = CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            report["output_run_id"],
            "--source-uri",
            str(tmp_path),
            "--target-uri",
            str(tmp_path),
            "--baseline-uri",
            str(baseline_path),
        ],
    )
    assert score_result.exit_code == 0, score_result.output + str(
        score_result.exception
    )
    score = json.loads(
        next(
            (tmp_path / report["output_prefix"]).rglob("golden-score.json")
        ).read_text()
    )
    assert score["exact"]["outcomes"]["match"] == 1
    for key in (
        "run_id",
        "extraction_run_id",
        "scoring_run_id",
        "baseline_run_id",
    ):
        assert ":" not in score[key], key
    assert score["run_id"] == report["output_run_id"]
    assert score["extraction_run_id"] == report["extraction_run_id"]
    assert score["exact"]["run_id"] == score["run_id"]


def test_unverified_openai_description_reaches_golden_scorer_unchanged(
    tmp_path, monkeypatch
):
    from common.keys import baseline_record_key

    setup(tmp_path)
    discovered = result_json(invoke("discover", RUN, tmp_path), discovery=True)
    cleaned = result_json(
        invoke("clean", RUN, tmp_path, None, "--with-site-chrome-removal")
    )
    markdown = result_json(
        invoke(
            "clean", cleaned["output_run_id"], tmp_path, None, "--with-markdown"
        )
    )
    calls = []
    returned = "Incorrect description, deliberately retained."

    def complete(self, task, data, schema):
        assert data["property"] == "ceterms:description"
        assert "saved_markdown" in data and "content" not in data
        calls.append(data)
        return {"value": returned, "evidence": None}

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    report = result_json(
        invoke(
            "extract ceterms:description --class ceterms:Course",
            markdown["output_run_id"],
            tmp_path,
            None,
            "--with-openai",
            "--api-key",
            "secret",
            "--discovery-run-id",
            discovered["discovery_run_id"],
            "--only-golden-sample",
            "--limit",
            "1",
        )
    )
    assert report["found"] == report["pages_read"] == len(calls) == 1
    value = json.loads(
        next(
            (tmp_path / report["output_prefix"]).rglob(
                "catalog-example-edu_ENG101.json"
            )
        ).read_text()
    )
    assert value["value"] == returned and value["raw_text"] is None
    baseline_path = tmp_path / "baseline" / "golden"
    url = "https://example.edu/eng101"
    open_store(str(baseline_path)).put_json(
        baseline_record_key(FOLDER, RUN, "course"),
        [
            {
                "fields": [
                    {
                        "ctdl_property": "ceterms:description",
                        "value": "Write clearly in a variety of contexts.",
                        "source_url": url,
                    }
                ]
            }
        ],
    )
    scored = CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            report["output_run_id"],
            "--source-uri",
            str(tmp_path),
            "--target-uri",
            str(tmp_path),
            "--baseline-uri",
            str(baseline_path),
            "--property",
            "ceterms:description",
        ],
    )
    assert scored.exit_code == 0, scored.output + str(scored.exception)
    score = json.loads(
        next(
            (tmp_path / report["output_prefix"]).rglob("golden-score.json")
        ).read_text()
    )
    assert score["exact"]["outcomes"] == {
        "match": 0,
        "mismatch": 1,
        "missing": 0,
    }


def test_openai_extraction_logs_exact_markdown_request_and_usage(
    tmp_path, monkeypatch
):
    store = setup(tmp_path)
    discovered = result_json(invoke("discover", RUN, tmp_path), discovery=True)
    cleaned = result_json(
        invoke("clean", RUN, tmp_path, None, "--with-site-chrome-removal")
    )
    md = result_json(
        invoke(
            "clean", cleaned["output_run_id"], tmp_path, None, "--with-markdown"
        )
    )
    requests = []

    def send(url, **kwargs):
        body = kwargs["json"]
        requests.append(body)
        return httpx2.Response(
            200,
            json={
                "model": "gpt-6-luna",
                "usage": {
                    "prompt_tokens": 500,
                    "completion_tokens": 100,
                    "total_tokens": 600,
                },
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": '{"value":"Not in source", "evidence":"Also wrong"}'
                        },
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx2, "post", send)
    monkeypatch.delenv("OPENAI_PRICES_JSON", raising=False)
    report = result_json(
        invoke(
            "extract ceterms:description --class ceterms:Course",
            md["output_run_id"],
            tmp_path,
            None,
            "--with-openai",
            "--api-key",
            "secret",
            "--model",
            "gpt-6-luna",
            "--discovery-run-id",
            discovered["discovery_run_id"],
            "--only-golden-sample",
        )
    )
    usage = report["openai_usage"]
    assert usage["calls"] == len(requests) == 1
    assert usage["estimated_total_cost_usd"] == 0.0001
    assert store.exists(usage["summary_key"])
    keys = store.list_keys(
        f"{report['output_prefix']}/openai/ceterms_Course/ceterms_description/calls"
    )
    assert len(keys) == 1
    entry = store.get_json(keys[0])
    assert entry["request"] == requests[0]
    data = json.loads(entry["request"]["messages"][1]["content"])
    assert data["saved_markdown"] == store.get_text(
        f"{md['output_prefix']}/pages/course.md"
    )
    assert "content" not in data
    value = json.loads(
        next(
            (tmp_path / report["output_prefix"]).rglob(
                "catalog-example-edu_ENG101.json"
            )
        ).read_text()
    )
    assert value["value"] == "Not in source"
    assert "secret" not in json.dumps(entry)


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


def test_all_registered_course_properties_use_openai_on_same_five_pages(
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

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    properties = list(
        supported_properties(property_registry(), "ceterms:Course", "openai")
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
                "--with-openai",
                "--api-key",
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


def test_class_wide_openai_extraction_groups_all_properties_and_usage(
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
        content = body["messages"][1]["content"]
        image = None
        if isinstance(content, list):
            data = json.loads(content[0]["text"])
            image = base64.b64decode(
                content[1]["image_url"]["url"].split(",", 1)[1]
            )
        else:
            data = json.loads(content)
        assert_course_request(data, representation, image)
        calls.append((data["property"], data["url"]))
        schema = body["response_format"]["json_schema"]["schema"]
        assert schema["properties"]["value"]["type"] == ["string", "null"]
        value = "Three" if ".schema:" in data["property"] else "Model answer"
        return httpx2.Response(
            200,
            json={
                "model": "gpt-6-luna",
                "usage": {
                    "prompt_tokens": 500,
                    "completion_tokens": 100,
                    "total_tokens": 600,
                },
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "value": value,
                                    "evidence": "Unmodified model evidence",
                                }
                            )
                        },
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx2, "post", send)
    monkeypatch.delenv("OPENAI_PRICES_JSON", raising=False)
    opts = (
        "--with-openai",
        "--api-key",
        "secret",
        "--model",
        "gpt-6-luna",
        "--class",
        "ceterms:Course",
        "--only-golden-sample",
        "--limit",
        "5",
    )
    report = result_json(invoke("extract", discovery_id, tmp_path, None, *opts))
    props = list(
        supported_properties(property_registry(), "ceterms:Course", "openai")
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
    assert report["openai_usage"]["calls"] == 5 * len(props)
    assert report["openai_usage"]["total_tokens"] == 3000 * len(props)
    assert report["openai_usage"]["estimated_total_cost_usd"] == pytest.approx(
        0.0005 * len(props)
    )
    for r in report["property_reports"]:
        assert r["extraction_run_id"] == report["extraction_run_id"]
        assert r["found"] == r["pages_read"] == 5
        assert r["openai_usage"]["calls"] == 5
        assert r["openai_usage"]["estimated_total_cost_usd"] == 0.0005
        assert store.exists(r["openai_usage"]["summary_key"])
        prefix = f"{report['output_prefix']}/openai/ceterms_Course/{property_key(r['property'])}/calls"
        assert len(store.list_keys(prefix)) == 5
    manifest = stage_document(store, FOLDER, run)
    assert manifest["properties"] == props and manifest["status"] == "complete"
    assert manifest["openai_usage"]["calls"] == 5 * len(props)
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
    # The remote snapshot must be keyed by the original crawl, not by the
    # standalone extraction ID. A second command must score without Azure.
    from unittest.mock import Mock

    from common.keys import baseline_run_prefix

    uri = "azure://https://example.blob.core.windows.net/baselines/versions/v16/golden"
    baseline.list_keys = Mock(wraps=baseline.list_keys)
    baseline.get_many = Mock(wraps=baseline.get_many)
    remote_calls = []

    def fake_open(uri_arg, **kwargs):
        if uri_arg == uri:
            remote_calls.append(uri_arg)
            assert len(remote_calls) == 1, "Azure reopened despite cache"
            return baseline
        return open_store(uri_arg, **kwargs)

    monkeypatch.setattr("xtra.score.extraction.match.open_store", fake_open)
    scoring_args = [
        "score",
        "extraction",
        "match",
        "--catalog-id",
        FOLDER,
        "--crawl-run-id",
        run,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
        "--baseline-uri",
        uri,
        "--baseline-azure-storage-connection-string",
        "secret",
        *[arg for p in props for arg in ("--property", p)],
    ]
    for scoring_id in ("cached-first", "cached-second"):
        cached = CliRunner().invoke(
            cli, scoring_args + ["--run-id", scoring_id]
        )
        assert cached.exit_code == 0, cached.output + str(cached.exception)
        assert len(remote_calls) == 1
        cached_scores = [
            json.loads(p.read_text())
            for p in (tmp_path / report["output_prefix"]).rglob(
                "golden-score.json"
            )
            if p.parts[-4] == scoring_id
        ]
        assert len(cached_scores) == len(props)
        assert all(
            s["exact"]["outcomes"] == {"match": 5, "mismatch": 0, "missing": 0}
            for s in cached_scores
        )
    baseline.list_keys.assert_called_once_with(baseline_run_prefix(FOLDER, RUN))
    assert baseline.get_many.call_count == 1
    assert len(baseline.get_many.call_args.args[0]) == 5
    # Explicit property still selects only one property, even with --class.
    calls.clear()
    single = result_json(
        invoke("extract ceterms:name", discovery_id, tmp_path, None, *opts)
    )
    assert single["property"] == "ceterms:name" and "properties" not in single
    assert len(calls) == 5 and {p for p, _ in calls} == {"ceterms:name"}


def test_class_wide_learning_program_extraction(tmp_path, monkeypatch):
    store = open_store(str(tmp_path))
    seed_crawl_page(
        store,
        FOLDER,
        RUN,
        "program",
        "<main><h1>Computer Science</h1><p>Study computing.</p></main>",
        "https://example.edu/program",
    )
    answers = {
        "ceterms:name": "Computer Science",
        "ceterms:description": "Study computing.",
        "ceterms:identifier": "program-computer-science",
        "ceterms:creditValue.ceterms:creditUnitType": None,
        "ceterms:creditValue.schema:value": None,
        "ceterms:creditValue.schema:minValue": None,
        "ceterms:creditValue.schema:maxValue": None,
        "ceterms:codedNotation": None,
        "ceterms:inCatalog": "https://example.edu/program",
        "ceterms:inLanguage": None,
    }
    calls = []

    def complete(self, task, data, schema):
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
        prop = data["property"]
        calls.append(prop)
        assert set(schema["properties"]) == {"value", "evidence"}
        return {"value": answers[prop], "evidence": answers[prop]}

    monkeypatch.setattr(OpenAIReader, "complete", complete)
    opts = ("--with-openai", "--api-key", "secret")
    discovered = result_json(
        invoke(
            "discover",
            RUN,
            tmp_path,
            None,
            *opts,
            "--sample-label",
            "LearningOpportunity",
        ),
        discovery=True,
    )
    report = result_json(
        invoke(
            "extract",
            discovered["output_run_id"],
            tmp_path,
            None,
            *opts,
            "--class",
            "ceterms:LearningProgram",
            "--only-golden-sample",
        )
    )
    assert set(report["properties"]) == set(answers)
    assert sorted(calls) == sorted(answers)
    resource_ids = set()
    for path in (tmp_path / report["output_prefix"]).rglob(
        "catalog-example-edu_*.json"
    ):
        record = json.loads(path.read_text())
        assert record["value"] == answers[record["ctdl_property"]]
        resource_ids.add(record["resource_id"])
    assert len(resource_ids) == 1
