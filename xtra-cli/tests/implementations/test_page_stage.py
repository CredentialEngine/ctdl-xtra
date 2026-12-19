from __future__ import annotations

import json

import pytest
from discovery_doubles import seed_crawl_page

from common.object_store import open_store
from implementations.clean_html import Cleaner
from implementations.page_stage import (
    StageError,
    extraction_stage_document,
    finish_run,
    html_to_markdown,
    read_representation,
    representation_context,
    reserve_run,
    run_page_stage,
    stage_document,
)

CAT = "catalog-test"
RUN = "2026-09-17T14:20:01Z"
HTML = "<html><body><nav>Menu</nav><main><h1>ENG 101</h1><p>Writing</p><table><tr><th>Credits</th></tr><tr><td>3</td></tr></table></main></body></html>"
PNG = b"\x89PNG\r\n\x1a\nexample"


def setup(tmp_path):
    store = open_store(str(tmp_path))
    seed_crawl_page(
        store, CAT, RUN, "course", HTML, "https://example.edu/course"
    )
    return store


def run(store, tmp_path, command, input_id=RUN, **kw):
    return run_page_stage(
        store,
        store,
        catalog=CAT,
        input_id=input_id,
        source_uri=str(tmp_path),
        target_uri=str(tmp_path),
        command=command,
        strategy=kw.pop("strategy", "deterministic"),
        **kw,
    )


def test_markdown_preserves_heading_table_and_text():
    md = html_to_markdown(HTML)
    assert (
        "# ENG 101" in md
        and "Writing" in md
        and "| Credits |" in md
        and "| 3 |" in md
    )


def test_image_to_markdown_reads_image_not_html(tmp_path):
    store = setup(tmp_path)
    image = run(store, tmp_path, "image", renderer=lambda html: PNG)
    with pytest.raises(StageError, match="requires --with-openai"):
        run(store, tmp_path, "markdown", image["run_id"])

    class Reader:
        model = "vision"

        def complete(self, task, data, schema, *, image=None):
            assert image == PNG and "html" not in data
            return {"markdown": "# ENG 101\nWriting"}

    md = run(
        store,
        tmp_path,
        "markdown",
        image["run_id"],
        strategy="openai",
        reader=Reader(),
    )
    assert md["input_representation"] == "image"
    assert md["input_run_id"] == image["run_id"]
    assert (
        store.get_text(f"{md['output_prefix']}/pages/course.md")
        == "# ENG 101\nWriting\n"
    )
    assert not store.exists(f"{md['output_prefix']}/pages/course.html")
    assert not store.exists(f"{image['output_prefix']}/pages/course.html")
    meta = store.get_json(f"{md['output_prefix']}/pages/course.meta.json")
    assert meta["html_source_run_id"] == RUN.replace(":", "-")
    assert (
        read_representation(
            store, CAT, md["run_id"], "course", meta, "html"
        ).decode()
        == HTML
    )


def test_tampered_representation_is_refused(tmp_path):
    store = setup(tmp_path)
    image = run(store, tmp_path, "image", renderer=lambda html: PNG)
    prefix = image["output_prefix"]
    store.put_bytes(f"{prefix}/pages/course.png", b"tampered")
    meta = store.get_json(f"{prefix}/pages/course.meta.json")
    with pytest.raises(StageError, match="integrity check"):
        representation_context(store, CAT, image["run_id"], meta, "image")


def test_incomplete_stage_is_not_accepted(tmp_path):
    store = setup(tmp_path)

    def fail(html):
        raise StageError("render failed")

    with pytest.raises(StageError, match="render failed"):
        run(store, tmp_path, "image", renderer=fail)
    manifests = list(tmp_path.rglob("stage.json"))
    assert len(manifests) == 1
    with pytest.raises(StageError, match="incomplete"):
        stage_document(
            store, CAT, json.loads(manifests[0].read_text())["run_id"]
        )


def test_clean_html_is_immutable_and_markdown_references_its_audit(tmp_path):
    store = setup(tmp_path)
    clean = run(
        store,
        tmp_path,
        "clean",
        cleaner=Cleaner("site-chrome-removal"),
        strategy="site-chrome-removal",
    )
    assert "Menu" in store.get_text(
        f"{CAT}/{RUN.replace(':', '-')}/pages/course.html"
    )
    assert "Menu" not in store.get_text(
        f"{clean['output_prefix']}/pages/course.html"
    )
    md = run(store, tmp_path, "markdown", clean["run_id"])
    assert store.exists(f"{clean['output_prefix']}/pages/course.cleaning.json")
    assert not store.exists(f"{md['output_prefix']}/pages/course.cleaning.json")
    assert not store.exists(f"{md['output_prefix']}/pages/course.html")
    meta = store.get_json(f"{md['output_prefix']}/pages/course.meta.json")
    assert meta["html_source_run_id"] == clean["run_id"]
    assert read_representation(
        store, CAT, md["run_id"], "course", meta, "html"
    ) == store.get_bytes(f"{clean['output_prefix']}/pages/course.html")


def test_nested_layout_tables_do_not_destroy_markdown_structure():
    html = """<table><tr><td><table><tr><td>
    <h1>ENG 101</h1><p>Don't change this.</p>
    <ul><li>Outcome one</li><li>Outcome two</li></ul>
    <table><tr><th>Credits</th><th>Type</th></tr><tr><td>3</td><td>Semester</td></tr></table>
    </td></tr></table></td></tr></table>"""
    md = html_to_markdown(html)
    assert "# ENG 101" in md
    assert "Don't change this." in md
    assert "Outcome one" in md and "Outcome two" in md
    assert "| Credits | Type |" in md and "| 3 | Semester |" in md
    assert "| |" not in md and "<table" not in md


def test_named_runs_are_unique_and_preserve_ancestry(tmp_path, monkeypatch):
    from implementations.page_stage import is_page_run_id

    store = setup(tmp_path)
    monkeypatch.setattr(
        "implementations.page_stage.utc_timestamp",
        lambda: "2026-12-16T01:02:03Z",
    )
    first = run(
        store,
        tmp_path,
        "clean",
        cleaner=Cleaner("site-chrome-removal"),
        strategy="site-chrome-removal",
    )
    second = run(
        store,
        tmp_path,
        "clean",
        cleaner=Cleaner("site-chrome-removal"),
        strategy="site-chrome-removal",
    )
    assert (
        first["run_id"] == RUN.replace(":", "-").replace(":", "-") + "__chrome"
    )
    assert (
        second["run_id"]
        == RUN.replace(":", "-").replace(":", "-") + "__chrome-2"
    )
    md = run(store, tmp_path, "markdown", first["run_id"])
    assert md["run_id"] == first["run_id"] + "__md"
    assert is_page_run_id(md["run_id"])
    assert md["root_crawl_run_id"] == RUN.replace(":", "-")
    assert (
        first["output_prefix"]
        == f"{CAT}/{RUN.replace(':', '-')}/cleaned/chrome"
    )
    assert (
        second["output_prefix"]
        == f"{CAT}/{RUN.replace(':', '-')}/cleaned/chrome-2"
    )
    assert (
        md["output_prefix"]
        == f"{CAT}/{RUN.replace(':', '-')}/cleaned/chrome__md"
    )
    assert first["started_at"] == "2026-12-16T01:02:03Z"
    assert is_page_run_id(second["run_id"])
    assert is_page_run_id(RUN + "__site-chrome-removal-20261216T010203Z__md")
    assert (
        run(store, tmp_path, "markdown", first["run_id"])["run_id"]
        == first["run_id"] + "__md-2"
    )
    assert is_page_run_id(first["run_id"] + "__md-10")
    for invalid in (
        md["run_id"] + "/../x",
        md["run_id"] + "__bad-20261216T010203Z",
        "../../x",
    ):
        assert not is_page_run_id(invalid)
    with pytest.raises(StageError, match="no stage manifest"):
        stage_document(store, CAT, md["run_id"] + "__md-3")


def test_discovery_and_extraction_manifests_live_beneath_crawl(tmp_path):
    store = setup(tmp_path)
    stamp = "2026-12-17T03-33-02Z"
    root = RUN.replace(":", "-")
    discovery = reserve_run(
        store, store, CAT, RUN, "discover", "html", "naive", candidate=stamp
    )
    finish_run(store, discovery)
    extraction = reserve_run(
        store,
        store,
        CAT,
        discovery["run_id"],
        "extract",
        "records",
        "naive",
        candidate=stamp,
    )
    finish_run(store, extraction)
    assert store.list_folders(CAT) == [root]
    assert store.exists(f"{CAT}/{root}/discovery/{stamp}/stage.json")
    assert store.exists(f"{CAT}/{root}/extractions/{stamp}/stage.json")
    assert (
        extraction_stage_document(store, CAT, root, stamp)["run_id"]
        == (extraction["run_id"])
    )
