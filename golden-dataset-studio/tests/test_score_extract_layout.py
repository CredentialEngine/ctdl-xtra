"""Today's xtra extract output in the Studio: `xtra catalog extract` writes each extraction run under
`extractions/<run>/<class>/<property key>/`, one `<resource_id>.json` per resource, an `_index.jsonl` and a
`_summary.json`. The Studio reads a run one property at a time through xtra's own `extraction_records`, as `xtra score
extraction match` does, and reads it where xtra wrote it (approved item 21). A run is never overwritten."""

from __future__ import annotations

import json

import pytest
from common.keys import page_stem
from test_golden_versions import CAT, studio  # noqa: F401  (studio: the fixture)
from test_scores import scored  # noqa: F401  (a published ruleset v1)

from golden_datasets import scores
from golden_datasets.cli import main
from golden_datasets.context import Ctx
from golden_datasets.errors import UserError
from golden_datasets.storage import LocalRoot

CRAWL = "2026-10-12T20-59-13Z"
ONE = "https://avc.example/course/acct199"   # one course on its page
TWO = "https://avc.example/courses/acct"     # two courses on one page, read in page order
HTML = "<html><body><h2 id='a'>ACCT 101 Bookkeeping</h2><h2 id='b'>ACCT 102 Payroll</h2></body></html>"


def _value(prop: str, rid: str, url: str, value, css: str = "-") -> dict:
    return {"type": "ceterms:Course", "resource_id": rid, "ctdl_property": prop, "value": value, "catalog_id": CAT,
            "source_url": url, "retrieved_at": "2026-10-12T22:05:54Z", "notes": f"strategy=test platform=- css={css}"}


RUN = "2026-12-01T20-57-51Z"


def new_output(folder, crawl: str = CRAWL, name_101: str = "Bookkeeping", run: str = RUN) -> None:
    """An extraction run as today's xtra writes it (name and coded notation), and the saved page it orders by."""
    rows = {
        "ceterms:name": [("acct199", ONE, "Work Experience", "-"), ("acct101", TWO, name_101, "#a"),
                         ("acct102", TWO, "Payroll", "#b")],
        "ceterms:codedNotation": [("acct199", ONE, "ACCT 199", "-"), ("acct101", TWO, "ACCT 101", "#a"),
                                  ("acct102", TWO, "ACCT 102", "#b")],
    }
    for prop, values in rows.items():
        d = folder / "extractions" / run / "ceterms_Course" / prop.replace(":", "_")
        d.mkdir(parents=True, exist_ok=True)
        for rid, url, value, css in values:
            (d / f"{CAT}_{rid}.json").write_text(json.dumps(_value(prop, f"{CAT}_{rid}", url, value, css)))
        (d / "_summary.json").write_text(json.dumps({
            "schema": "xtra-extraction-report-1", "property": prop, "catalog_folder": CAT, "run_id": crawl,
            "discovery_run_id": "d-1", "only_golden_sample": False, "limit": None, "found": len(values),
            "resources_written": len(values), "xtra_version": "0.2.0"}))
    (folder / "pages").mkdir(parents=True, exist_ok=True)
    (folder / "pages" / f"{page_stem(TWO)}.html").write_text(HTML)


def _golden() -> dict[str, list[dict]]:
    def f(prop, value, url):
        return {"ctdl_property": prop, "value": value, "source_url": url, "property": prop}

    return {
        page_stem(ONE): [{"fields": [f("ceterms:name", "Work Experience", ONE), f("ceterms:codedNotation", "ACCT 199", ONE)]}],
        page_stem(TWO): [{"fields": [f("ceterms:name", "Bookkeeping", TWO), f("ceterms:codedNotation", "ACCT 101", TWO)]},
                         {"fields": [f("ceterms:name", "Payroll", TWO), f("ceterms:codedNotation", "ACCT 102", TWO)]}],
    }


def test_todays_extraction_run_is_read_one_property_at_a_time_and_scored(tmp_path):
    new_output(tmp_path / "out")
    store = scores.RecordsStore(LocalRoot(tmp_path / "out"), "", CAT, CRAWL, "course", RUN)
    assert store.properties() == ["ceterms:codedNotation", "ceterms:name"]
    # one record per resource, keyed by its page; a page's second resource is the page's second record
    two = page_stem(TWO)
    names = store.for_property("ceterms:name")
    assert sorted(k.rsplit("/", 1)[1] for k in names.list_keys()) == sorted(
        [f"{page_stem(ONE)}.json", f"{two}.json", f"{two}--resource-002.json"])
    assert names.get_json(f"{CAT}/{CRAWL}/records/{two}--resource-002.json")["expected"]["ceterms:name"] == "Payroll"
    assert scores.emitted(store) == {"ceterms:name", "ceterms:codedNotation"}
    reports = scores.run_scorer(store, _golden(), CAT, CRAWL, "test")
    assert reports["exact"]["outcomes"]["match"] == 6 and reports["exact"]["outcomes"]["missing"] == 0
    assert reports["exact"]["pages_scored"] == 2 and reports["studio"]["extras"] == []


def test_a_golden_page_that_leaves_out_its_first_course_pairs_by_id(tmp_path):
    """#554: the page's first course has no golden values, so its golden file holds only the second. Paired by
    `golden_record_id`, Payroll is scored against Payroll, not against Bookkeeping, and nothing is an extra."""
    new_output(tmp_path / "out")
    store = scores.RecordsStore(LocalRoot(tmp_path / "out"), "", CAT, CRAWL, "course", RUN)
    golden = {page_stem(TWO): [{"golden_record_id": "ACCT 102", "fields": [
        {"ctdl_property": "ceterms:name", "value": "Payroll", "source_url": TWO, "property": "ceterms:name"}]}]}
    reports = scores.run_scorer(store, golden, CAT, CRAWL, "test")
    assert reports["exact"]["outcomes"] == {"match": 1, "mismatch": 0, "missing": 0}
    assert reports["studio"]["extras"] == []


def test_a_nested_property_is_scored_though_the_run_spaces_its_steps(tmp_path):
    """The run's folder names it `ceterms:creditValue > schema:value`, the golden data `…>schema:value`."""
    new_output(tmp_path / "out")
    prop = "ceterms:creditValue>schema:value"
    d = tmp_path / "out" / "extractions" / RUN / "ceterms_Course" / "ceterms_creditValue__schema_value"
    d.mkdir()
    (d / f"{CAT}_acct199.json").write_text(json.dumps(_value(prop, f"{CAT}_acct199", ONE, 3)))
    (d / "_summary.json").write_text(json.dumps({"only_golden_sample": False, "limit": None}))
    store = scores.RecordsStore(LocalRoot(tmp_path / "out"), "", CAT, CRAWL, "course", RUN)
    assert "ceterms:creditValue > schema:value" in store.properties()
    golden = {page_stem(ONE): [{"fields": [{"ctdl_property": prop, "value": "3.0", "source_url": ONE,
                                            "property": prop}]}]}
    reports = scores.run_scorer(store, golden, CAT, CRAWL, "test")
    assert reports["exact"]["outcomes"] == {"match": 1, "mismatch": 0, "missing": 0}


def test_a_run_is_registered_once_and_read_where_xtra_wrote_it(studio, tmp_path, monkeypatch):  # noqa: F811
    """Approved item 21: xtra-cli owns its outputs; the Studio registers each run and reads it in place."""
    _, ctx, _ = studio
    ctx = Ctx(ctx.root, CAT)
    src = tmp_path / "xtra-cli-output"
    monkeypatch.setenv("GOLDEN_DATASETS_XTRA_SOURCE", str(src))
    new_output(src / CAT / ctx.crawl, ctx.crawl)
    entry, new = scores.see_output(ctx, log=lambda *a: None)
    assert new and entry["id"] == RUN and entry["extraction_run"] == RUN and entry["records"] == 3
    assert entry["properties"] == ["ceterms:codedNotation", "ceterms:name"] and entry["run_id"] == ctx.crawl
    assert entry["copy"] is None and entry["extracted_with"] == "0.2.0"
    kept = scores.output_store(Ctx(ctx.root, CAT), entry)
    got = kept.for_property("ceterms:codedNotation").get_json(f"{CAT}/{ctx.crawl}/records/{page_stem(ONE)}.json")
    assert got["expected"]["ceterms:codedNotation"] == "ACCT 199"
    # seen again: the same output
    again, new = scores.see_output(Ctx(ctx.root, CAT), log=lambda *a: None)
    assert not new and again["id"] == entry["id"]
    # xtra extracts again: a new run, and the old one can still be read
    new_output(src / CAT / ctx.crawl, ctx.crawl, name_101="Bookkeeping I", run="2026-12-02T10-00-00Z")
    third, new = scores.see_output(Ctx(ctx.root, CAT), log=lambda *a: None)
    assert new and third["id"] == "2026-12-02T10-00-00Z"
    assert scores.output_store(Ctx(ctx.root, CAT), entry).properties() == ["ceterms:codedNotation", "ceterms:name"]


def test_an_older_extraction_report_folder_says_xtra_no_longer_reads_it(tmp_path):
    (tmp_path / "out" / "extraction_report" / "ceterms" / "ceterms_name").mkdir(parents=True)
    (tmp_path / "out" / "extraction_report" / "ceterms" / "ceterms_name" / "x.json").write_text("{}")
    store = scores.RecordsStore(LocalRoot(tmp_path / "out"), "", CAT, CRAWL)
    with pytest.raises(UserError, match="no longer reads"):
        store.records()


def test_the_score_command_reads_a_run_folder_in_place(scored, capsys):  # noqa: F811
    _, ctx, tmp = scored
    new_output(tmp / "run", ctx.crawl)
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--output", str(tmp / "run")]) == 0
    capsys.readouterr()
    doc = scores.read(Ctx(ctx.root, CAT), "sc-0001")
    assert doc["status"] == "done" and doc["output"]["records"] == 3 and doc["output"]["extraction_run"] == RUN
    assert doc["output"]["properties"] == ["ceterms:codedNotation", "ceterms:name"]
    assert "name" in doc["xtra_extracts"] and "codedNotation" in doc["xtra_extracts"]
    assert doc["commands"][0].endswith(f"--extraction-run-id {RUN}")
