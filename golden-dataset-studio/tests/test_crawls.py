"""Add a catalog (spec §7.1): the crawled-catalog list, names read from the seed URL, and adding a crawl."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from golden_datasets import crawls, manifest
from golden_datasets.storage import AzureRoot, LocalRoot


def _crawl(base: Path, catalog: str, crawl: str, seed: str, pages: int, status: str = "complete") -> None:
    d = base / catalog / crawl
    (d / "pages").mkdir(parents=True)
    (d / "crawl.json").write_text(json.dumps({
        "seed_url": seed, "status": status, "pages_saved": pages, "started_at": "2026-10-01T00:00:00Z",
        "finished_at": f"{crawl[:10]}T12:00:00Z"}))
    for i in range(pages):
        stem = f"page-{i}"
        html = f"<html><head><title>Course {i}</title></head><body><h1>C {i}</h1></body></html>".encode()
        (d / "pages" / f"{stem}.html").write_bytes(html)
        (d / "pages" / f"{stem}.meta.json").write_text(json.dumps({
            "stem": stem, "requested_url": f"{seed}c/{i}", "final_url": f"{seed}c/{i}", "http_status": 200,
            "retrieved_at": "2026-10-01T00:00:00Z", "bytes": len(html), "sha256": "x"}))


@pytest.fixture
def roots(tmp_path):
    src = tmp_path / "xtra-cli-output"
    _crawl(src, "cuesta-curriqunet-com-catalog-iq-27137", "2026-10-03T10-00-00Z",
           "https://cuesta.curriqunet.com/catalog/iq/27137", 2)
    _crawl(src, "cuesta-curriqunet-com-catalog-iq-27137", "2026-10-21T10-00-00Z",
           "https://cuesta.curriqunet.com/catalog/iq/27137", 3)
    _crawl(src, "catalog-ualr-edu", "2026-10-18T21-05-00Z", "https://catalog.ualr.edu/", 2, "limit_reached")
    _crawl(src, "empty-example-com", "2026-10-22T00-00-00Z", "https://empty.example.com/", 0)
    (src / "zz-scratch" / "some-catalog").mkdir(parents=True)  # the Studio's own prefix: no crawls in it
    dst = tmp_path / "root"
    dst.mkdir()
    return LocalRoot(src), LocalRoot(dst)


def test_names_come_from_the_seed_url_host():
    assert crawls.short_name("https://avc.elumenapp.com/catalog/2026-27/welcome") == "avc"
    assert crawls.short_name("https://catalog.ualr.edu/") == "ualr"
    assert crawls.short_name("https://main.catalogs.rutgers.edu") == "rutgers"
    assert crawls.short_name("https://www.microsoft.com/en-us/microsoft-learn") == "microsoft"
    assert crawls.display_name("x", "https://cuesta.curriqunet.com/catalog") == "Cuesta"
    assert crawls.display_name("x", "https://catalog.ualr.edu/") == "UALR"
    assert crawls.display_name("x", "https://cerritos-public.courseleaf.com/") == "Cerritos Public"
    assert crawls.display_name("x", "https://catalog.canadacollege.edu/current/") == "Canada College"
    assert crawls.display_name("x", "https://training.uark.edu/portal", "University of Arkansas") == "University of Arkansas"
    assert crawls.display_name("catalog-marshall-edu", "https://catalog.marshall.edu/") == "Marshall"  # configured


def test_the_institution_is_read_from_page_titles_and_the_site_name():
    name = crawls.institution_name
    # the training portal: titles name the university, the site name says which part of it
    assert name(["Professional and Workforce Development | University of Arkansas",
                 "Contract Specialist | Professional and Workforce Development | University of Arkansas"],
                ["University of Arkansas Professional and Workforce Development"] * 2) == \
        "University of Arkansas Professional and Workforce Development"
    # entities in titles, and a generic site name
    assert name(["Welcome to the University of Arkansas &lt; University of Arkansas",
                 "Gender Studies (GNST) &lt; University of Arkansas"], ["Academic Catalog"]) == "University of Arkansas"
    assert name(["West Liberty University&nbsp;-&nbsp;SmartCatalog www.academiccatalog.com",
                 "West Liberty University&nbsp;-&nbsp;English (B.A.)"], []) == "West Liberty University"
    assert name(["University of Arkansas - Fort Smith", ""], []) == "University of Arkansas - Fort Smith"
    assert name(["Citrus College - 2026-2027 Catalog | Citrus College Academic Catalog",
                 "AUTO 101: Fundamentals | Citrus College Academic Catalog"], ["Citrus College Academic Catalog"]) == \
        "Citrus College"
    # platforms that put no name in their titles
    assert name(["View - CurriQunet META", "View - CurriQunet META"], []) is None
    assert name(["Academic Calendar", "BIOL 100 - Elementary Human Anatomy and Physiology"], []) is None


def test_crawls_root_is_the_container_above_an_azure_prefix(monkeypatch, tmp_path):
    monkeypatch.delenv(crawls.ENV, raising=False)
    root = AzureRoot.__new__(AzureRoot)
    root.uri, root.prefix = "azure://https://acct.blob.core.windows.net/xtra-cli-output/zz-scratch", "zz-scratch"
    assert crawls.default_crawls_root(root) == "azure://https://acct.blob.core.windows.net/xtra-cli-output"
    assert crawls.default_crawls_root(LocalRoot(tmp_path)) == LocalRoot(tmp_path).uri
    monkeypatch.setenv(crawls.ENV, "/elsewhere")
    assert crawls.default_crawls_root(LocalRoot(tmp_path)) == "/elsewhere"


def test_list_has_one_row_per_catalog_with_its_latest_crawl(roots):
    src, _ = roots
    rows = crawls.list_crawled(src, {"catalog-ualr-edu"})
    by = {r["catalog"]: r for r in rows}
    assert set(by) == {"cuesta-curriqunet-com-catalog-iq-27137", "catalog-ualr-edu", "empty-example-com"}
    c = by["cuesta-curriqunet-com-catalog-iq-27137"]
    assert (c["name"], c["crawl"], c["pages"], c["status"]) == ("Cuesta", "2026-10-21T10-00-00Z", 3, "complete")
    assert [k["crawl"] for k in c["crawls"]] == ["2026-10-21T10-00-00Z", "2026-10-03T10-00-00Z"]
    assert by["catalog-ualr-edu"]["added"] and by["catalog-ualr-edu"]["status"] == "limit_reached"
    assert [r["catalog"] for r in rows][0] == "empty-example-com"  # newest crawl first
    assert crawls.matches(c, "cuesta 27137") and not crawls.matches(c, "ualr")


def test_add_indexes_and_names_the_catalog_and_reads_the_crawl_in_place(roots):
    src, dst = roots
    steps = []
    out = crawls.add_catalog(dst, src, "cuesta-curriqunet-com-catalog-iq-27137", by="Eric Riddoch",
                             progress=lambda **kw: steps.append(kw["step"]), log=lambda *a, **k: None)
    assert out["pages"] == 3 and out["crawl"] == "2026-10-21T10-00-00Z"
    assert steps[0] == "indexing" and steps[-1] == "done"
    # approved item 21: the crawl stays in xtra-cli's container; the manifest names it
    assert not dst.exists("cuesta-curriqunet-com-catalog-iq-27137/2026-10-21T10-00-00Z/crawl.json")
    assert not dst.list("cuesta-curriqunet-com-catalog-iq-27137/2026-10-21T10-00-00Z/pages")
    cat = manifest.catalog_entry(manifest.load(dst)[0], "cuesta-curriqunet-com-catalog-iq-27137", create=False)
    assert cat["crawls_root"] == src.uri
    assert cat["name"] == "Cuesta" and cat["added_by"] == "Eric Riddoch"
    assert cat["current_crawl"] == "2026-10-21T10-00-00Z" and cat["crawls"][0]["page_count"] == 3
    assert crawls.added_catalogs(dst) == {"cuesta-curriqunet-com-catalog-iq-27137"}
    # again: still fine
    crawls.add_catalog(dst, src, "cuesta-curriqunet-com-catalog-iq-27137", log=lambda *a, **k: None)


def test_add_refuses_a_crawl_without_pages(roots):
    from golden_datasets.errors import UserError

    src, dst = roots
    with pytest.raises(UserError, match="no pages"):
        crawls.add_catalog(dst, src, "empty-example-com")


def test_api_search_add_and_the_new_card(roots):
    from fastapi.testclient import TestClient

    from golden_datasets.server.app import create_app

    src, dst = roots
    c = TestClient(create_app(dst.uri, crawls_root=src.uri))
    items = c.get("/api/crawls").json()["items"]
    assert {i["catalog"] for i in items} >= {"cuesta-curriqunet-com-catalog-iq-27137"}
    assert c.post("/api/crawls/empty-example-com/add", json={}).status_code == 400
    job = c.post("/api/crawls/cuesta-curriqunet-com-catalog-iq-27137/add", json={"by": "Jared Diener"}).json()
    assert job["name"] == "Cuesta"
    for _ in range(100):
        cards = {x["catalog"]: x for x in c.get("/api/catalogs").json()}
        card = cards["cuesta-curriqunet-com-catalog-iq-27137"]
        if card["status"] != "adding":
            break
        time.sleep(0.05)
    assert card["status"] == "not imported" and card["name"] == "Cuesta" and card["pages"] == 3
    assert c.post("/api/crawls/cuesta-curriqunet-com-catalog-iq-27137/add", json={}).status_code == 409
    added = {i["catalog"]: i["added"] for i in c.get("/api/crawls").json()["items"]}
    assert added["cuesta-curriqunet-com-catalog-iq-27137"]


FIRST = {"catalog": "cuesta-curriqunet-com-catalog-iq-27137", "settings": {"content_root": "body"}, "rules": [
    {"rule_id": "course-page", "kind": "page", "definition": {"url_regex": "/c/\\d+$", "label": "Course"}},
    {"rule_id": "locator-course-page", "kind": "locator",
     "definition": {"page_rules": ["course-page"], "scope": None, "repeat": None, "repeat_filter": None}},
    {"rule_id": "course-code", "kind": "property", "property_label": "Coded Notation", "ctdl_property": "ceterms:codedNotation",
     "definition": {"locator": "locator-course-page", "rule_type": "css+regex", "selector": "h1", "regex": "^(C \\d+)",
                    "group": 1, "transforms": ["collapse_ws"]}},
    {"rule_id": "course-name", "kind": "property", "property_label": "Learning Opportunity Name", "ctdl_property": "ceterms:name",
     "definition": {"locator": "locator-course-page", "rule_type": "css", "selector": "title", "transforms": ["collapse_ws"]}},
]}


def test_first_rules_publish_ruleset_v1_and_the_card_opens(roots, tmp_path, capsys):
    from fastapi.testclient import TestClient

    from golden_datasets.cli import main
    from golden_datasets.server.app import create_app

    src, dst = roots
    cat = "cuesta-curriqunet-com-catalog-iq-27137"
    crawls.add_catalog(dst, src, cat, log=lambda *a, **k: None)
    c = TestClient(create_app(dst.uri, crawls_root=src.uri))
    prompt = c.get(f"/api/catalogs/{cat}/prompt/first-rules").json()
    assert "# Write the first rules — Cuesta catalog" in prompt["text"]
    assert f"--all --for {cat}" in prompt["text"] and "/catalog/iq/" in prompt["text"]  # the URL shapes
    draft = tmp_path / "first.json"
    draft.write_text(json.dumps(FIRST))
    assert main(["rule", "try", "--class", "course", "--root", dst.uri, "--catalog", cat, str(draft)]) == 0
    out = capsys.readouterr().out
    assert "no ruleset yet" in out and "locator-course-page" in out
    assert main(["rule", "publish", "--class", "course", "--root", dst.uri, "--catalog", cat, str(draft), "--note", "first"]) == 0
    assert "published ruleset v1 (the first)" in capsys.readouterr().out
    entry = manifest.catalog_entry(manifest.load(dst)[0], cat, create=False)
    course = entry["classes"]["course"]
    assert [r["version"] for r in course["rulesets"]] == [1] and course["annotations"] is None
    assert entry["crawls"][0]["classes"]["course"]["extractions"][0]["ruleset_version"] == 1
    from golden_datasets.context import Ctx

    rs = Ctx(dst, cat).ruleset(1)
    assert not [k for k in rs["settings"] if k.endswith("_key_rule")]  # the key is the External Identifier rule's value
    card = next(x for x in c.get("/api/catalogs").json() if x["catalog"] == cat)
    assert card["status"] == "ready" and card["rules_total"] == 4
    assert main(["check", "--class", "course", "--root", dst.uri, "--catalog", cat]) == 1  # no rule yet for 39 of properties.csv's rows
    assert main(["properties", "apply", "--class", "course", "--root", dst.uri, "--catalog", cat]) == 0
    assert main(["check", "--class", "course", "--root", dst.uri, "--catalog", cat]) == 0


EXAM = {"catalog": "exams-example-com", "settings": {"content_root": "body"}, "rules": [
    {"rule_id": "assessmentprofile-page", "kind": "page",
     "definition": {"url_regex": "/c/\\d+$", "label": "AssessmentProfile"}},
    {"rule_id": "locator-assessmentprofile-page", "kind": "locator",
     "definition": {"page_rules": ["assessmentprofile-page"], "scope": None, "repeat": None, "repeat_filter": None}},
    {"rule_id": "assessmentprofile-external-id", "kind": "property", "property_label": "External Identifier",
     "ctdl_property": "ceterms:identifier",
     "definition": {"locator": "locator-assessmentprofile-page", "rule_type": "css", "selector": "h1"}},
]}


def test_a_catalog_with_only_assessment_rules_skips_skipped_pages_and_opens_ready(roots, tmp_path):
    """A crawl's pages/skipped/ holds pages the crawler did not save; a catalog with rules for one class other than
    Course counts that class's rules on its card."""
    from fastapi.testclient import TestClient

    from golden_datasets.cli import main
    from golden_datasets.server.app import create_app

    src, dst = roots
    cat = "exams-example-com"
    _crawl(Path(src.uri), cat, "2026-12-14T17-02-54Z", "https://exams.example.com/", 2)
    skipped = Path(src.uri) / cat / "2026-12-14T17-02-54Z" / "pages" / "skipped"
    skipped.mkdir()
    (skipped / "page-9.meta.json").write_text(json.dumps({"stem": "page-9", "reason": "redirect_out_of_scope"}))
    crawls.add_catalog(dst, src, cat, log=lambda *a, **k: None)
    draft = tmp_path / "exam.json"
    draft.write_text(json.dumps(EXAM))
    assert main(["rule", "publish", "--class", "assessmentprofile", "--root", dst.uri, "--catalog", cat, str(draft),
                 "--note", "first"]) == 0
    c = TestClient(create_app(dst.uri, crawls_root=src.uri))
    card = next(x for x in c.get("/api/catalogs").json() if x["catalog"] == cat)
    assert (card["status"], card["pages"], card["ruleset_version"], card["rules_total"]) == ("ready", 2, 1, 3)
