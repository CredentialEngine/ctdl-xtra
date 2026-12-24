"""Integration of independent preprocessing runs with discovery/extraction."""

from __future__ import annotations

import json
from pathlib import Path

import httpx2
import pytest
from click.testing import CliRunner
from discovery_doubles import seed_crawl_page

from common.keys import page_html_key
from common.object_store import open_store
from implementations.page_stage import stage_document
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


def test_chrome_then_markdown_then_naive_discovery_and_extraction(
    tmp_path, monkeypatch
):
    store = setup(tmp_path)

    def complete(*args, **kwargs):
        raise AssertionError("Naive pipeline must not make HTTP requests")

    monkeypatch.setattr(httpx2, "post", complete)
    cleaned = result_json(
        invoke("clean", RUN, tmp_path, None, "--with-site-chrome-removal")
    )
    assert cleaned["strategy"] == "site-chrome-removal"
    assert "model" not in cleaned
    assert store.get_text(page_html_key(FOLDER, RUN, "course")) == HTML
    cleaned_html = store.get_text(
        page_html_key(FOLDER, cleaned["run_id"], "course")
    )
    assert "Menu" not in cleaned_html and "Footer" not in cleaned_html
    md = result_json(
        invoke("clean", cleaned["run_id"], tmp_path, None, "--with-markdown")
    )
    assert "ENG 101 - Writing" in store.get_text(
        f"{md['output_prefix']}/pages/course.md"
    )
    discovered = result_json(
        invoke("discover", md["run_id"], tmp_path), discovery=True
    )
    report = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            discovered["output_run_id"],
            tmp_path,
        )
    )
    assert report["found"] == 1
    assert report["analysis_representation"] == "html"
    assert (
        len(
            {
                cleaned["run_id"],
                md["run_id"],
                discovered["output_run_id"],
                report["output_run_id"],
            }
        )
        == 4
    )
    value = json.loads(
        next(
            (tmp_path / report["output_prefix"]).rglob(
                "catalog-example-edu_ENG101.json"
            )
        ).read_text()
    )
    assert value["value"] == "Writing"
    assert (
        Path(value["source_html"])
        == tmp_path / cleaned["output_prefix"] / "pages" / "course.html"
    )
    assert not (
        tmp_path / md["output_prefix"] / "pages" / "course.html"
    ).exists()
    assert not (tmp_path / discovered["output_prefix"] / "pages").exists()
    assert not (tmp_path / report["output_prefix"] / "pages").exists()
    assert len(list((tmp_path / FOLDER).rglob("*.html"))) == 2
    assert (
        discovered["reports_prefix"]
        == f"{FOLDER}/{RUN.replace(':', '-')}/discovery/{discovered['discovery_run_id']}"
    )
    assert discovered["output_prefix"] == discovered["reports_prefix"]
    assert store.list_folders(FOLDER) == [RUN.replace(":", "-")]
    assert report["output_prefix"] == (
        f"{FOLDER}/{RUN.replace(':', '-')}/extractions/"
        f"{report['extraction_run_id']}"
    )
    assert len(list((tmp_path / FOLDER).rglob("pages.jsonl"))) == 1
    manifest = stage_document(store, FOLDER, report["output_run_id"])
    assert manifest["input_run_id"] == discovered["output_run_id"]
    assert manifest["root_crawl_run_id"] == RUN.replace(":", "-")
    assert store.exists(report["summary_keys"][0])


@pytest.mark.parametrize("explicit_discovery", [True, False])
def test_naive_discovery_in_separate_store_references_raw_pages(
    tmp_path, explicit_discovery
):
    raw = tmp_path / "raw"
    reports = tmp_path / "reports"
    store = setup(raw)
    before = store.list_keys()
    discovery = result_json(
        invoke("discover", RUN, raw, reports, "--with-naive"),
        discovery=True,
    )
    assert store.list_keys() == before
    assert not (reports / discovery["output_prefix"] / "pages").exists()
    assert not list(reports.rglob("*.meta.json"))
    manifest = stage_document(
        open_store(str(reports)), FOLDER, discovery["output_run_id"]
    )
    assert manifest["page_source_uri"] == str(raw)
    assert manifest["page_source_run_id"] == RUN.replace(":", "-")

    run = discovery["output_run_id"] if explicit_discovery else RUN
    report = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            run,
            reports,
            None,
            "--with-naive",
        )
    )
    assert report["found"] == 1
    record = json.loads(
        next(
            (reports / report["output_prefix"]).rglob(
                "catalog-example-edu_ENG101.json"
            )
        ).read_text()
    )
    assert record["value"] == "Writing"
    assert Path(record["source_html"]) == (
        raw / page_html_key(FOLDER, RUN, "course")
    )
    assert not list(reports.rglob("*.html"))


def test_scoring_uses_original_crawl_baseline_from_standalone_extraction(
    tmp_path,
):
    from common.keys import baseline_record_key

    setup(tmp_path)
    cleaned = result_json(
        invoke(
            "clean",
            RUN,
            tmp_path,
            None,
            "--with-site-chrome-removal",
            "--stem",
            "course",
        )
    )
    markdown = result_json(
        invoke(
            "clean", cleaned["output_run_id"], tmp_path, None, "--with-markdown"
        )
    )
    discovered = result_json(
        invoke("discover", markdown["output_run_id"], tmp_path), discovery=True
    )
    extracted = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            discovered["output_run_id"],
            tmp_path,
        )
    )
    baseline_path = tmp_path / "baseline" / "golden"
    baseline = open_store(str(baseline_path))
    baseline.put_json(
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
    result = CliRunner().invoke(
        cli,
        [
            "score",
            "extraction",
            "match",
            "--catalog-id",
            FOLDER,
            "--crawl-run-id",
            extracted["output_run_id"],
            "--source-uri",
            str(tmp_path),
            "--target-uri",
            str(tmp_path),
            "--baseline-uri",
            str(baseline_path),
        ],
    )
    assert result.exit_code == 0, result.output + str(result.exception)
    score = json.loads(
        next(
            (tmp_path / extracted["output_prefix"]).rglob("golden-score.json")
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
    assert score["run_id"] == extracted["output_run_id"]
    assert score["extraction_run_id"] == extracted["extraction_run_id"]
    assert score["exact"]["run_id"] == score["run_id"]
    assert score["baseline_run_id"] == RUN.replace(":", "-")


def test_consolidated_chrome_and_markdown_chain_without_mutating_input(
    tmp_path,
):
    store = open_store(str(tmp_path))
    html = """<html><head><script src="tracker.js"></script></head><body>
    <header role="banner"><h1>Catalogs</h1></header><nav>Menu</nav>
    <main><h1>ENG 101 - Writing</h1><p>Write clearly.</p>
    <a title="Back To Top" href="#">Top</a><div></div></main></body></html>"""
    seed_crawl_page(
        store, FOLDER, RUN, "course", html, "https://example.edu/eng101"
    )
    result = result_json(
        invoke(
            "clean",
            RUN,
            tmp_path,
            None,
            "--with-site-chrome-removal",
            "--stem",
            "course",
        )
    )
    assert result["strategy"] == "site-chrome-removal"
    assert result["input_run_id"] == RUN.replace(":", "-")
    assert result["root_crawl_run_id"] == RUN.replace(":", "-")
    run = result["output_run_id"]
    assert run == RUN.replace(":", "-") + "__00_chrome"
    content = store.get_text(page_html_key(FOLDER, run, "course"))
    for removed in (
        "tracker.js",
        "Menu",
        "Catalogs",
        "Back To Top",
        "<div></div>",
    ):
        assert removed not in content
    assert "Write clearly." in content
    assert store.exists(f"{result['output_prefix']}/pages/course.cleaning.json")
    md = result_json(invoke("clean", run, tmp_path, None, "--with-markdown"))
    assert md["representation"] == "markdown"
    assert md["output_run_id"] == RUN.replace(":", "-") + "__01_md"
    assert md["input_run_id"] == run
    assert [entry["strategy"] for entry in md["preprocessing_history"]] == [
        "site-chrome-removal",
        "markdown",
    ]
    assert md["whole_run"] is False
    assert (
        store.get_text(f"{md['output_prefix']}/pages/course.md")
        == "# ENG 101 - Writing\n\nWrite clearly.\n"
    )
    assert store.get_text(page_html_key(FOLDER, RUN, "course")) == html


@pytest.mark.parametrize(
    "strategy", [(), ("--with-naive",)], ids=["default", "explicit"]
)
def test_class_wide_naive_uses_registered_properties(tmp_path, strategy):
    from xtra.catalog.extract import extractors

    setup(tmp_path)
    discovered = result_json(invoke("discover", RUN, tmp_path), discovery=True)
    report = result_json(
        invoke(
            "extract",
            discovered["output_run_id"],
            tmp_path,
            None,
            "--class",
            "ceterms:Course",
            *strategy,
        )
    )
    assert report["properties"] == list(extractors())
    assert report["strategy"] == "naive"
    assert len(report["summary_keys"]) == 11
    assert all(r["pages_read"] == 1 for r in report["property_reports"])
    assert not any(key.endswith("_usage") for key in report)
    assert (
        stage_document(
            open_store(str(tmp_path)), FOLDER, report["output_run_id"]
        )["strategy"]
        == "naive"
    )


def test_no_class_or_property_extracts_all_supported_pairs(tmp_path):
    from xtra.catalog.extract import property_registry

    setup(tmp_path)
    discovery = result_json(invoke("discover", RUN, tmp_path), discovery=True)
    report = result_json(
        invoke("extract", discovery["output_run_id"], tmp_path)
    )
    expected = {
        (term, prop)
        for prop, classes in property_registry().items()
        for term, strategies in classes.items()
        if "naive" in strategies
    }
    assert {
        (row["class"][0], row["property"]) for row in report["property_reports"]
    } == expected
    assert len(report["summary_keys"]) == len(expected)


def test_discovery_and_cleaning_can_select_specific_pages(tmp_path):
    store = setup(tmp_path)
    seed_crawl_page(
        store,
        FOLDER,
        RUN,
        "second",
        HTML.replace("ENG 101", "ENG 102"),
        "https://example.edu/eng102",
    )
    discovered = result_json(
        invoke("discover", RUN, tmp_path, None, "--stem", "course"),
        discovery=True,
    )
    stage = stage_document(store, FOLDER, discovered["output_run_id"])
    assert stage["page_source_run_id"] == RUN.replace(":", "-")
    assert stage["page_stems"] == ["course"]
    assert not (tmp_path / discovered["output_prefix"] / "pages").exists()

    markdown = result_json(
        invoke(
            "clean",
            RUN,
            tmp_path,
            None,
            "--with-markdown",
            "--stem",
            "course",
        )
    )
    assert markdown["pages"] == 1
    assert markdown["whole_run"] is False
    assert (
        markdown["output_prefix"]
        == f"{FOLDER}/{RUN.replace(':', '-')}/cleaned/00_md"
    )
    assert store.exists(f"{markdown['output_prefix']}/pages/course.md")
    assert not store.exists(f"{markdown['output_prefix']}/pages/second.md")
    assert not (
        tmp_path / markdown["output_prefix"] / "pages" / "course.html"
    ).exists()


def test_cleaning_replaces_step_and_discards_later_cleanings(tmp_path):
    store = setup(tmp_path)
    args = [
        "clean",
        "crawl",
        "--catalog-id",
        FOLDER,
        "--crawl-run-id",
        RUN,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
    ]
    runner = CliRunner()
    chrome = result_json(
        runner.invoke(cli, args + ["--with-site-chrome-removal"])
    )
    markdown = result_json(runner.invoke(cli, args + ["--with-markdown"]))
    assert chrome["cleaned_run_id"] == "00_chrome"
    assert markdown["cleaned_run_id"] == "01_md"
    assert markdown["input_run_id"] == chrome["output_run_id"]
    # Rerunning markdown does not create a third step.
    rerun = result_json(runner.invoke(cli, args + ["--with-markdown"]))
    assert rerun["output_run_id"] == markdown["output_run_id"]
    # Rerunning chrome clears both the stale files and dependent markdown.
    store.put_text(chrome["output_prefix"] + "/stale.txt", "old")
    replaced = result_json(
        runner.invoke(cli, args + ["--with-site-chrome-removal"])
    )
    assert replaced["output_run_id"] == chrome["output_run_id"]
    assert not store.list_keys(markdown["output_prefix"])
    assert not store.exists(chrome["output_prefix"] + "/stale.txt")
    assert store.get_text(page_html_key(FOLDER, RUN, "course")) == HTML


def test_crawl_selects_latest_cleaning_for_discovery_and_extraction(tmp_path):
    setup(tmp_path)
    chrome = result_json(invoke("clean", RUN, tmp_path))
    md = result_json(
        invoke("clean", chrome["run_id"], tmp_path, None, "--with-markdown")
    )
    runner = CliRunner()
    args = [
        "--catalog-id",
        FOLDER,
        "--crawl-run-id",
        RUN,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
    ]
    discovered = result_json(
        runner.invoke(cli, ["catalog", "discover", *args]), discovery=True
    )
    assert discovered["input_run_id"] == md["run_id"]
    extracted = result_json(
        runner.invoke(
            cli,
            [
                "catalog",
                "extract",
                "ceterms:name",
                "--class",
                "ceterms:Course",
                *args,
                "--discovery-run-id",
                discovered["discovery_run_id"],
            ],
        )
    )
    assert extracted["crawl_cleaned_run_id"] == md["cleaned_run_id"]
    assert extracted["found"] == 1


def test_azure_to_its_local_cache_discovery_does_not_copy_pages(
    tmp_path, monkeypatch, caplog
):
    from types import SimpleNamespace

    from common.azure_storage_provider import AzureBlobStorageProvider
    from common.object_store import ObjectStore
    from common.storage_configuration import AzureStorageConfiguration

    raw = setup(tmp_path / "raw")
    blobs = {key: raw.get_bytes(key) for key in raw.list_keys()}
    downloads = []
    heads = []

    def blob_client(key):
        def download():
            downloads.append(key)
            return SimpleNamespace(readall=lambda: blobs[key])

        def exists():
            heads.append(key)
            return key in blobs

        return SimpleNamespace(download_blob=download, exists=exists)

    container = SimpleNamespace(
        get_blob_client=blob_client,
        list_blobs=lambda name_starts_with: [
            SimpleNamespace(name=key)
            for key in blobs
            if key.startswith(name_starts_with)
        ],
    )
    monkeypatch.setattr(
        "common.azure_storage_provider.blob_service_client",
        lambda *a, **kw: SimpleNamespace(
            get_container_client=lambda name: container
        ),
    )
    provider = AzureBlobStorageProvider(
        container_name="pages",
        prefix_path="",
        batch_size=100,
        read_concurrency=1,
        azure_configuration=AzureStorageConfiguration(
            connection_string="AccountName=example;AccountKey=fake"
        ),
    )
    remote = ObjectStore(provider, raw.writer)
    local_root = provider.cache.root
    uri = "azure://https://example.blob.core.windows.net/pages"

    def open_test_store(uri_arg, **kwargs):
        if uri_arg == uri:
            return remote
        return open_store(uri_arg, **kwargs)

    monkeypatch.setattr("xtra.catalog.discover.open_store", open_test_store)
    with caplog.at_level("INFO"):
        discovery = result_json(
            invoke(
                "discover",
                RUN,
                uri,
                local_root,
                "--with-naive",
                "--azure-storage-connection-string",
                "fake",
            ),
            discovery=True,
        )
    assert sorted(downloads) == sorted(blobs)
    assert not any(key.endswith(".cleaning.json") for key in heads)
    assert not (local_root / discovery["output_prefix"] / "pages").exists()
    manifest = stage_document(
        open_store(str(local_root)), FOLDER, discovery["output_run_id"]
    )
    assert manifest["page_source_run_id"] == RUN.replace(":", "-")
    assert "CACHE referencing 1 pages; no snapshot copy" in caplog.text
    assert "COMPLETE discovery stage" in caplog.text
    # Extraction is entirely local and does not even open an Azure provider.
    report = result_json(
        invoke(
            "extract ceterms:name --class ceterms:Course",
            discovery["output_run_id"],
            local_root,
            None,
            "--with-naive",
        )
    )
    assert report["found"] == 1
    assert sorted(downloads) == sorted(blobs)

    # Another conversion from Azure into its mirror must store only its
    # derived representation and sidecar, not a second copy of the HTML.
    monkeypatch.setattr("xtra.clean.crawl.open_store", open_test_store)
    markdown = result_json(
        invoke(
            "clean",
            RUN,
            uri,
            local_root,
            "--with-markdown",
            "--azure-storage-connection-string",
            "fake",
        )
    )
    pages = local_root / markdown["output_prefix"] / "pages"
    assert (pages / "course.md").is_file()
    assert not (pages / "course.html").exists()
    assert not any(key.endswith(".cleaning.json") for key in heads)
    assert sorted(downloads) == sorted(blobs)


@pytest.mark.parametrize(
    "args",
    [["clean", "crawl"], ["catalog", "discover"], ["catalog", "extract"]],
)
def test_page_commands_use_explicit_run_selectors(args):
    runner = CliRunner()
    result = runner.invoke(cli, [*args, "--help"])
    assert result.exit_code == 0, result.output
    assert "--crawl-run-id" in result.output
    assert "--cleaned-run-id" in result.output
    assert "--input-run-id" not in result.output
    assert "--cleaning-run-id" not in result.output


@pytest.mark.parametrize("selector", ["raw", "00_chrome", "latest"])
def test_discovery_and_extraction_select_saved_output(tmp_path, selector):
    setup(tmp_path)
    chrome = result_json(invoke("clean", RUN, tmp_path))
    md = result_json(
        invoke("clean", chrome["run_id"], tmp_path, None, "--with-markdown")
    )
    expected = {
        "raw": "raw",
        "00_chrome": chrome["cleaned_run_id"],
        "latest": md["cleaned_run_id"],
    }[selector]
    args = [
        "--catalog-id",
        FOLDER,
        "--crawl-run-id",
        RUN,
        "--source-uri",
        str(tmp_path),
        "--target-uri",
        str(tmp_path),
    ]
    runner = CliRunner()
    discovered = result_json(
        runner.invoke(
            cli,
            ["catalog", "discover", *args, "--cleaned-run-id", selector],
        ),
        discovery=True,
    )
    assert discovered["crawl_cleaned_run_id"] == expected
    extracted = result_json(
        runner.invoke(
            cli,
            [
                "catalog",
                "extract",
                "ceterms:name",
                "--class",
                "ceterms:Course",
                *args,
                "--discovery-run-id",
                discovered["discovery_run_id"],
                "--crawl-cleaned-run-id",
                selector,
            ],
        )
    )
    assert extracted["crawl_cleaned_run_id"] == expected
    assert extracted["found"] == 1


def test_old_inline_cleaning_flag_is_removed(tmp_path):
    setup(tmp_path)
    assert (
        "No such option"
        in invoke(
            "extract ceterms:name --class ceterms:Course",
            RUN,
            tmp_path,
            None,
            "--clean-with-deterministic",
        ).output
    )
