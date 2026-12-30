"""Scores (Evals spec §4) on a three-page catalog: xtra's scorer, called in-process, on the human-reviewed values and
on every rule-matched value; the extract output copied when first seen; a pair scored once; the human-reviewed values
read live from the page files; slot names flagged; the durable job, the pending score and the routes."""

from __future__ import annotations

import json
import time

import pytest
from test_golden_versions import CAT, JARED, RULES, B, _mark, _rows, studio  # noqa: F401  (studio: the fixture)

from golden_datasets import golden, layout, scores
from golden_datasets.cli import main
from golden_datasets.context import Ctx
from golden_datasets.storage import LocalRoot

NAMES = {"page-0": "C 0", "page-1": "C 11", "page-2": None}  # golden names: C 0, C 1, C 2 → match, partial, missing


def _old(counts: dict, *more: str) -> dict:
    """The counts as they were before sme-fixes (values and the four golden outcomes); the rest is tested apart."""
    return {k: counts[k] for k in (*more, "values", "missing", "wrong", "partial", "match")}


def _output(folder, crawl: str, names=NAMES, slot_names: bool = False, written: int | None = None) -> None:
    """An extract output as xtra writes it: records/<stem>.json and extract-report.json."""
    (folder / "records").mkdir(parents=True, exist_ok=True)
    for stem, name in names.items():
        expected = {"ceterms:codedNotation": f"C {stem[-1]}", **({"ceterms:name": name} if name else {})}
        if slot_names:
            expected = {"course_" + k.split(":")[1]: v for k, v in expected.items()}
        (folder / "records" / f"{stem}.json").write_text(json.dumps({"record_id": stem, "expected": expected}))
    (folder / "extract-report.json").write_text(json.dumps({
        "run_id": crawl, "discovery_run_id": "d-1", "records_written": len(names) if written is None else written,
        "skipped": []}))


@pytest.fixture
def scored(studio, tmp_path, monkeypatch):  # noqa: F811
    """ruleset v1 published (Coded Notation, Name) with one human-reviewed value, and xtra's extract output."""
    c, ctx, gold = studio
    monkeypatch.setenv("GOLDEN_DATASETS_XTRA_SOURCE", str(tmp_path / "xtra-cli-output"))
    _mark(c, JARED, "course-name", _rows(c, "course-name")["page-0"], "correct")
    golden.publish(ctx, str(gold), "test", allow_unapproved=True, properties=["Coded Notation", "Learning Opportunity Name"])
    _output(tmp_path / "xtra-cli-output" / CAT / ctx.crawl, ctx.crawl)
    return c, Ctx(ctx.root, CAT), tmp_path


def test_a_score_has_both_results_and_one_row_per_value(scored, capsys):
    c, ctx, tmp = scored
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--ruleset", "1"]) == 0
    out = capsys.readouterr().out
    assert "sc-0001" in out and "human-reviewed  100.0% exact of 1 values" in out
    assert "rule-matched    66.7% exact of 6 values · match 4 · partial 1 · wrong 0 · missing 1" in out
    doc = scores.read(ctx, "sc-0001")
    assert doc["status"] == "done" and doc["golden"]["id"] == "ruleset-v1" and doc["golden"]["values"] == {"human": 1, "rule": 6}
    assert doc["columns"] == ["codedNotation", "name"] and doc["slot_names"] is False
    assert _old(doc["results"]["rule"]["by_column"]["name"]) == {"values": 3, "missing": 1, "wrong": 0, "partial": 1, "match": 1}
    assert doc["output"]["records"] == 3 and not doc["output"]["records_mismatch"]
    assert all(c.startswith("xtra score extraction match \\\n  --source-uri") for c in doc["commands"])
    for cmd, tree in zip(doc["commands"], ("golden", "silver"), strict=True):  # one per tree (stored as golden/silver)
        assert f"--baseline-uri {tmp / 'golden'}/catalogs/{CAT}/versions/ruleset-v1/{tree} " in cmd
    rows = {(r["basis"], r["page_stem"], r["column"]): r for r in scores.values(ctx, "sc-0001")}
    assert len(rows) == 7
    assert (rows[("rule", "page-1", "name")]["outcome"], rows[("rule", "page-1", "name")]["extracted_value"]) == ("partial", "C 11")
    assert rows[("human", "page-0", "name")]["approved_by"] == JARED
    # approved item 21: the output is read where xtra wrote it (no copy), and the score is kept beside it, in
    # xtra-cli's container, under the extract output it scored
    assert doc["output"]["copy"] is None and not ctx.root.list(f"{CAT}/{ctx.crawl}/extract")
    xtra = tmp / "xtra-cli-output" / CAT / ctx.crawl
    assert sorted(p.name for p in xtra.iterdir()) == ["crawl.json", "extract", "extract-report.json", "pages", "records"]
    kept = xtra / "extract" / doc["output"]["id"] / "scores" / "ruleset-v1" / "course" / "sc-0001"
    assert sorted(p.name for p in kept.iterdir() if not p.name.startswith(".")) == ["score.json", "values.parquet"]
    assert doc["path"] == f"{CAT}/{ctx.crawl}/extract/{doc['output']['id']}/scores/ruleset-v1/course/sc-0001"
    # a pair is scored once
    assert scores.score(Ctx(ctx.root, CAT), "ruleset-v1")["id"] == "sc-0001"


def test_human_reviewed_values_are_read_live_from_the_page_files(scored):
    c, ctx, _ = scored
    first = scores.score(ctx, scores.HUMAN_REVIEWED)
    assert first["golden"]["values"]["human"] == 1
    _mark(c, JARED, "course-name", _rows(c, "course-name")["page-2"], "correct")  # rewrites page-2's file only
    second = scores.score(Ctx(ctx.root, CAT), scores.HUMAN_REVIEWED)
    assert second["id"] != first["id"] and second["golden"]["values"]["human"] == 2
    assert second["results"]["human"]["outcomes"] == {"missing": 1, "wrong": 0, "partial": 0, "match": 1, "unsure": 0, "extra": 0}


def test_slot_names_and_a_record_count_that_disagrees_are_flagged(scored, capsys):
    _, ctx, tmp = scored
    _output(tmp / "old", ctx.crawl, slot_names=True, written=5)
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--output", str(tmp / "old")]) == 0
    out = capsys.readouterr().out
    assert scores.SLOT_NAMES in out and "3 records in the folder, the report says 5" in out
    doc = scores.read(Ctx(ctx.root, CAT), "sc-0001")
    assert doc["slot_names"] and doc["results"]["rule"]["outcomes"]["match"] == 0


def test_store_adapters_map_the_scorers_keys():
    root = LocalRoot("/nonexistent")
    store = scores.RecordsStore(root, "a/b/extract-outputs/x", "cat", "crawl")
    assert store._path("cat/crawl/records/p.json") == "a/b/extract-outputs/x/records/p.json"
    assert store.list_keys("other/crawl/records") == []
    g = scores.GoldenStore({"p1": [{"fields": []}]}, "cat", "crawl", "here")
    assert g.list_keys("cat/crawl") == ["cat/crawl/p1/p1.json"] and g.get_json("cat/crawl/p1/p1.json")
    with pytest.raises(FileNotFoundError):
        g.get_json("cat/crawl/p2/p2.json")


def test_a_tree_keeps_the_scorers_positional_pairing():
    def f(v, approval="rule", term="ceterms:codedNotation"):
        return {"ctdl_property": term, "value": v, "approval": approval}

    pages = {"p1": [{"fields": [f("A", "human"), f("Course", term=None)]}],
             "p2": [{"fields": [f("B")]}, {"fields": [f("B2", "human")]}],
             "p3": [{"fields": [f("C", "human")]}, {"fields": [f("C2")]}],
             "p4": [{"fields": [f("Course", term=None)]}]}
    t = golden.trees(pages)
    rule = t[golden.RULE_MATCHED]
    assert [x["value"] for x in rule["p1"][0]["fields"]] == ["A"]  # no CTDL term: the scorer would reject the page
    assert rule["p1"][0]["approval"] == "human" and "p4" not in rule
    human, left = golden.tree_pages(rule, golden.HUMAN_REVIEWED)
    assert human == t[golden.HUMAN_REVIEWED] and len(human["p3"]) == 1 and human["p3"][0]["approval"] == "human"
    assert "p2" not in human and left[0]["stem"] == "p2"


def test_a_tree_drops_a_course_with_no_values_when_its_page_names_every_course():
    """#554: the scorer pairs by `golden_record_id`, so a course without a human-reviewed value is dropped from the
    tree, not its page. A page with a course that has no id still leaves the page out."""
    def f(v, approval="rule"):
        return {"ctdl_property": "ceterms:name", "value": v, "approval": approval}

    rule = {"named": [{"golden_record_id": "BMR 601", "fields": [f("Biochemistry")]},
                      {"golden_record_id": "BMR 650", "fields": [f("Cell Biology", "human")]},
                      {"golden_record_id": "BMR 785", "fields": [f("Research", "human")]}],
            "unnamed": [{"golden_record_id": None, "fields": [f("A")]},
                        {"golden_record_id": "B 1", "fields": [f("B", "human")]}]}
    human, left = golden.tree_pages(rule, golden.HUMAN_REVIEWED)
    assert [r["golden_record_id"] for r in human["named"]] == ["BMR 650", "BMR 785"]
    assert "unnamed" not in human and [x["stem"] for x in left] == ["unnamed"]


def _wait(c, sid: str) -> dict:
    for _ in range(100):
        doc = c.get(f"{B}/scores/{sid}").json()
        if doc["status"] != "running":
            return doc
        time.sleep(0.05)
    raise AssertionError(f"{sid} still running")


def test_the_api_runs_a_score_as_a_durable_job(scored):
    c, ctx, tmp = scored
    outs = c.get(f"{B}/extract-outputs").json()  # first sight: copied, and scored against the latest golden dataset
    [o] = outs["outputs"]
    assert outs["latest_golden"] == "ruleset-v1" and o["records"] == 3
    sid = (o["scores"] or c.get(f"{B}/scores").json())[0]["id"]
    assert _wait(c, sid)["status"] == "done"
    r = c.post(f"{B}/scores", json={"golden": "ruleset-v1", "output": o["id"], "by": JARED})
    assert r.status_code == 200 and r.json()["id"] == sid  # scored once
    doc = c.post(f"{B}/scores", json={"golden": "human-reviewed", "output": o["id"], "by": JARED}).json()
    assert doc["status"] == "running" and doc["by"] == JARED
    assert _wait(c, doc["id"])["results"]["human"]["values"] == 1
    v = c.get(f"{B}/scores/{sid}/values", params={"basis": "rule", "column": "name"}).json()
    assert v["total"]["values"] == 6 and v["outcomes"]["values"] == 3
    assert [r["outcome"] for r in v["rows"]["items"]] == ["missing", "partial", "match"]
    assert [s["id"] for s in c.get(f"{B}/scores").json()] == [doc["id"], sid]
    assert c.get(f"{B}/scores/sc-0099").status_code == 404

    # a restart leaves a score running: it becomes interrupted
    fresh = Ctx(ctx.root, CAT)
    left = scores.begin(fresh, scores.prepare(fresh, "ruleset-v1", o["id"]), "x", "test")
    c.app.state.scores.recover(c.app.state.studio)
    assert scores.read(Ctx(ctx.root, CAT), left["id"])["status"] == "interrupted"


def test_evals_rows_map_to_their_studio_match_and_notes_keep_the_comparison(scored):
    """Evals step 4: each scored value carries its Studio match (through the lineage), so a note on it lands on the
    row the Rules tab shows, with what it was compared with; the list of golden datasets, outcomes per score, groups."""
    c, ctx, _ = scored
    o = c.get(f"{B}/extract-outputs").json()
    assert [(g["id"], g["kind"], g["latest"]) for g in o["goldens"]] == [("ruleset-v1", "version", True), ("rs-0001", "draft", False)]
    sid = (o["outputs"][0]["scores"] or c.get(f"{B}/scores").json())[0]["id"]
    _wait(c, sid)
    [brief] = c.get(f"{B}/extract-outputs").json()["outputs"][0]["scores"]
    assert brief["rule_outcomes"] == {"missing": 1, "wrong": 0, "partial": 1, "match": 4, "unsure": 0, "extra": 0} and brief["golden_kind"] == "version"
    assert brief["human_outcomes"] == {"missing": 0, "wrong": 0, "partial": 0, "match": 1, "unsure": 0, "extra": 0} and brief["golden_as_of"]

    v = c.get(f"{B}/scores/{sid}/values", params={"basis": "rule", "column": "name", "group": "subject"}).json()
    assert [_old(g, "name") for g in v["groups"]] == [{"name": "C", "values": 3, "missing": 1, "wrong": 0, "partial": 1, "match": 1}]
    partial = next(r for r in v["rows"]["items"] if r["outcome"] == "partial")
    assert (partial["page_stem"], partial["rule_id"], partial["subject"]) == ("page-1", "course-name", "C")
    assert partial["occurrence_key"] == _rows(c, "course-name")["page-1"]["key"] and partial["value_index"] == 0
    assert c.get(f"{B}/scores/{sid}/values", params={"basis": "rule", "subject": "X"}).json()["rows"]["total"] == 0
    assert c.get(f"{B}/scores/{sid}/values", params={"group": "page"}).status_code == 422

    # a note on the diff: a comment on that match, with the comparison; /match returns the row with it
    cw = {"kind": "extract", "score": sid, "value": partial["extracted_value"]}
    r = c.post(f"{B}/annotations", json={"type": "comment", "author": JARED, "note": "xtra keeps the suffix",
                                         "compared_with": cw, "target": {"kind": "match", "rule_id": partial["rule_id"],
                                                                         "occurrence_key": partial["occurrence_key"]}})
    assert r.status_code == 200, r.text
    m = c.get(f"{B}/match", params={"rule": partial["rule_id"], "occ": partial["occurrence_key"]}).json()
    assert m["value"] == partial["golden_value"] and m["page_stem"] == "page-1"
    assert [(x["note"], x["compared_with"]) for x in m["comments"]] == [("xtra keeps the suffix", cw)]
    assert c.get(f"{B}/match", params={"rule": "course-name", "occ": "nowhere"}).status_code == 404

    # a draft's rows map through the lineage its extraction would publish
    d = c.post(f"{B}/scores", json={"golden": "rs-0001", "output": o["outputs"][0]["id"], "by": JARED}).json()
    _wait(c, d["id"])
    rows = c.get(f"{B}/scores/{d['id']}/values", params={"basis": "rule"}).json()["rows"]["items"]
    assert rows and all(r["rule_id"] and r["occurrence_key"] for r in rows)


def test_one_score_runs_per_catalog_at_a_time(scored):
    c, ctx, _ = scored
    jobs = c.app.state.scores
    jobs._busy[(CAT, "course")] = "sc-0042"  # as while a score runs in its thread
    r = c.post(f"{B}/scores", json={"golden": "ruleset-v1", "by": JARED})
    assert (r.status_code, r.json()["detail"]) == (409, "sc-0042 is still running")
    assert jobs.after_publish(Ctx(ctx.root, CAT), JARED) is None  # approving still succeeds; its score is skipped
    jobs._busy.pop((CAT, "course"))
    assert c.post(f"{B}/scores", json={"golden": "nope", "by": JARED}).status_code == 400


def test_the_cli_scores_the_human_reviewed_values_and_a_draft(scored, capsys):
    _, ctx, _ = scored
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--human-reviewed"]) == 0
    out = capsys.readouterr().out
    assert "vs human-reviewed [done]" in out and "human-reviewed  100.0% exact of 1 values" in out
    draft = Ctx(ctx.root, CAT).latest_extraction()
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--draft", draft]) == 0
    doc = scores.all_scores(Ctx(ctx.root, CAT))[0]
    assert (doc["golden"]["id"], doc["golden"]["kind"], doc["commands"]) == (draft, "draft", [])  # a draft has no files


def test_the_pending_score_runs_when_due(scored):
    c, ctx, _ = scored
    jobs, st = c.app.state.scores, c.app.state.studio
    path = layout.pending_score(CAT, ctx.crawl, "course")
    ctx.root.write_json(path, {"due_at": "2999-01-01T00:00:00Z", "reason": "later"})
    jobs.tick(st)  # sees the extract output and scores it against ruleset v1; the pending score isn't due
    while jobs.busy(CAT):
        time.sleep(0.05)
    assert ctx.root.exists(path) and [d["golden"]["id"] for d in scores.all_scores(Ctx(ctx.root, CAT))] == ["ruleset-v1"]
    ctx.root.write_json(path, {"due_at": "2000-01-01T00:00:00Z", "reason": "Jared marked course-name correct"})
    jobs.tick(st)
    while jobs.busy(CAT):
        time.sleep(0.05)
    assert not ctx.root.exists(path)
    latest = scores.all_scores(Ctx(ctx.root, CAT))[0]
    assert (latest["golden"]["id"], latest["reason"], latest["status"]) == ("human-reviewed", "Jared marked course-name correct", "done")


def test_the_catalogs_summary_has_each_columns_status_and_the_latest_score(scored):
    """Evals step 5: the home page's catalogs table, from small files only (score.json, publication.json, the log)."""
    c, ctx, tmp = scored
    s = c.get("/api/catalogs-summary").json()
    # every property a column (property-rules spec §4.9): the required ones first, the record key first
    assert s["basis"] == "human" and s["columns"][:7] == ["identifier", "Learning Type", "name", "description",
                                                          "subjectWebpage", "lifeCycleStatusType", "inLanguage"] \
        and len(s["columns"]) == s["properties"] == 37 and "creditValue>minValue" in s["columns"]
    assert s["labels"]["creditValue>minValue"] == "creditValue → minValue" and "not_in_studio" not in s
    cat = s["catalogs"][CAT]
    # each column's values in the golden dataset (human-reviewed + rule-labelled) of the values its rule found
    assert cat["columns"]["codedNotation"] == {"status": "published", "ruleset": 1, "human": 0, "rule": 3, "found": 3,
                                               "engineer": 0, "ai": 0, "records": 3, "no_rule": False}
    assert cat["columns"]["name"] == {"status": "published", "ruleset": 1, "human": 1, "rule": 2, "found": 3,
                                      "engineer": 0, "ai": 0, "records": 3, "no_rule": False}  # Jared checked one
    assert cat["coverage"] == 2
    assert cat["score"] is None  # the extract output isn't scored yet
    statuses = {k: v["status"] for k, v in cat["columns"].items()}
    assert set(statuses) <= set(s["columns"]) and statuses.get("description", "in review") == "in review"

    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--ruleset", "1"]) == 0
    c.app.state.studio.ctx(CAT).invalidate()  # the server re-reads the manifest every few seconds
    human = c.get("/api/catalogs-summary", params={"basis": "human"}).json()["catalogs"][CAT]["score"]
    assert (human["id"], human["golden"], human["values"], human["outcomes"]["match"]) == ("sc-0001", "ruleset-v1", 1, 1)
    rule = c.get("/api/catalogs-summary", params={"basis": "rule"}).json()["catalogs"][CAT]["score"]
    assert rule["values"] == 6 and _old(rule["by_column"]["name"]) == {"values": 3, "missing": 1, "wrong": 0, "partial": 1, "match": 1}
    assert c.get("/api/catalogs-summary", params={"basis": "x"}).status_code == 422



def test_a_column_with_values_marked_wrong_has_known_wrong_values(studio):  # noqa: F811
    c, ctx, gold = studio
    assert c.get("/api/catalogs-summary").json()["catalogs"][CAT]["columns"]["codedNotation"]["status"] == "in review"
    _mark(c, JARED, "course-code", _rows(c, "course-code")["page-1"], "wrong")
    _mark(c, JARED, "course-code", _rows(c, "course-code")["page-2"], "correct")
    golden.publish(ctx, str(gold), "test", allow_unapproved=True, properties=["Learning Opportunity Name"])
    c.app.state.studio.ctx(CAT).invalidate()
    cols = c.get("/api/catalogs-summary").json()["catalogs"][CAT]["columns"]
    # an unpublished column has only its human-reviewed values in the golden dataset
    assert cols == {"codedNotation": {"status": "needs work", "ruleset": None, "human": 1, "rule": 0, "found": 3,
                                      "engineer": 0, "ai": 0, "records": 3, "no_rule": False},
                    "name": {"status": "published", "ruleset": 1, "human": 0, "rule": 3, "found": 3, "engineer": 0, "ai": 0, "records": 3, "no_rule": False}}


def test_check_resolves_each_scores_provenance_and_reports_a_score_left_running(scored):
    """Evals step 7: `check` follows a score to its golden dataset and kept extract output, and its values to pages."""
    from golden_datasets import check

    _, ctx, _ = scored
    doc = scores.score(ctx, "ruleset-v1")

    def failed(ctx: Ctx) -> list[str]:
        return sorted(r[2] for r in check.run(ctx) if r[3] and r[0] in ("score", "score values", "extract output",
                                                                         "pending score"))

    rows = [r for r in check.run(Ctx(ctx.root, CAT)) if r[0] in ("score", "score values", "extract output")]
    assert len(rows) == 7 and not failed(Ctx(ctx.root, CAT))
    path = f"{scores.score_path(Ctx(ctx.root, CAT), doc['id'])}/score.json"
    scores.xtra(ctx).write_json(path, {**doc, "status": "running", "created_at": "2000-01-01T00:00:00Z",
                               "golden": {**doc["golden"], "id": "ruleset-v9"},
                               "output": {**doc["output"], "report_etag": "elsewhere"}})
    ctx.root.write_json(layout.pending_score(CAT, ctx.crawl, "course"), {"due_at": "soon"})
    assert failed(Ctx(ctx.root, CAT)) == [
        "golden → a version, human-reviewed as of a time, or a draft extraction",
        f"none left running (> {check.STALE_RUNNING // 60} min; a server start marks it interrupted)",
        "output → a registered extract output (same report ETag)",
        "scores/pending.json is {due_at: ISO time, reason}",
    ]


def test_only_the_columns_the_output_emits_are_scored(scored, capsys):
    """Property-rules spec P10: a column xtra doesn't extract isn't scored against it; xtra's own numbers stay."""
    _, ctx, tmp = scored
    _output(tmp / "codes-only", ctx.crawl, names={"page-0": None, "page-1": None, "page-2": None})
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--output", str(tmp / "codes-only")]) == 0
    capsys.readouterr()
    doc = scores.read(Ctx(ctx.root, CAT), "sc-0001")
    assert doc["not_scored"] == ["name"]
    rule = doc["results"]["rule"]
    assert rule["values"] == 3 and list(rule["by_column"]) == ["codedNotation"] and rule["exact_match_rate"] == 1
    assert rule["xtra"]["values"] == 6 and rule["xtra"]["exact_match_rate"] == 0.5
    # the candidates per column, and the columns xtra's extract writes at all (Evals: "No candidates …")
    assert doc["candidates"] == {"codedNotation": 3}
    # (today's xtra has one extractor per property, and none yet for estimatedDuration)
    assert "name" in doc["xtra_extracts"] and "estimatedDuration" not in doc["xtra_extracts"]


def test_scores_carry_found_right_and_where_its_wrong(scored, capsys):
    """sme-fixes spec §8: values.parquet has unit, field and reason; the CLI prints found and right; /wrong groups
    every unit that isn't a match, each with an example and its courses' Studio rows."""
    c, ctx, _ = scored
    assert main(["score", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT, "--ruleset", "1"]) == 0
    out = capsys.readouterr().out
    assert "found (recall) 66.7% · right (precision) 80.0% of 5 candidates" in out
    rows = scores.values(ctx, "sc-0001")
    partial = next(r for r in rows if r["basis"] == "rule" and r["outcome"] == "partial")
    assert (partial["unit"], partial["field"], partial["reason"]) == ("value", None, "different")
    missing = next(r for r in rows if r["basis"] == "rule" and r["outcome"] == "missing")
    assert missing["reason"] == "nothing extracted"
    res = scores.read(ctx, "sc-0001")["results"]["rule"]
    assert (res["found"], res["right"], res["extracted"]) == (0.6667, 0.8, 5)
    assert res["by_column"]["name"]["courses_exact"] == 1 and res["by_column"]["name"]["list"] is False

    w = c.get(f"{B}/scores/sc-0001/wrong", params={"basis": "rule"}).json()
    assert [(g["outcome"], g["column"], g["by"], g["units"]) for g in w["groups"]] == [
        ("missing", "name", "value shape", 1), ("partial", "name", "word diff", 1)]
    g = w["groups"][1]
    assert (g["example"]["golden_value"], g["example"]["extracted_value"]) == ("C 1", "C 11")
    assert g["targets"] == [{"golden_record_id": g["targets"][0]["golden_record_id"], "rule_id": "course-name",
                             "occurrence_key": _rows(c, "course-name")["page-1"]["key"]}]
    assert c.get(f"{B}/scores/sc-0001/wrong", params={"key": "nope"}).status_code == 422
    assert c.get(f"{B}/scores/sc-0001/wrong", params={"basis": "rule", "key": "subject"}).json()["groups"][0]["by"] \
        == "course subject"


def test_the_loop_scores_a_new_output_then_a_golden_dataset_published_outside_the_studio(scored, capsys):
    """LearningProgram Phase 3: an output the class hasn't scored is a `new-output` score of every property; a golden
    version published from the CLI is a `golden-published` score of the columns it added. Each appends one history
    line per property, and the pair is scored once."""
    c, ctx, tmp = scored
    jobs, st = c.app.state.scores, c.app.state.studio

    def wait():
        while jobs.busy(CAT):
            time.sleep(0.05)

    scores.see_output(Ctx(ctx.root, CAT))
    jobs.tick(st)
    wait()
    [doc] = scores.all_scores(Ctx(ctx.root, CAT))
    assert (doc["golden"]["id"], doc["trigger"], doc["properties"]) == ("ruleset-v1", "new-output", None)
    assert doc["recorded"] == ["codedNotation", "name"]
    jobs.tick(st)  # scored once
    wait()
    assert len(scores.all_scores(Ctx(ctx.root, CAT))) == 1
    # ruleset v2, published from the CLI with the same columns: a `golden-published` score of every column
    rules = json.loads(json.dumps(RULES))
    rules["rules"][3]["definition"]["transforms"] = ["collapse_ws", "upper"]  # a new ruleset version
    (tmp / "v2.json").write_text(json.dumps(rules))
    assert main(["rule", "publish", "--class", "course", "--root", ctx.root.uri, "--catalog", CAT,
                 str(tmp / "v2.json"), "--note", "v2", "--force"]) == 0
    golden.publish(Ctx(ctx.root, CAT), str(tmp / "golden"), "test", allow_unapproved=True,
                   properties=["Coded Notation", "Learning Opportunity Name"])
    capsys.readouterr()
    jobs.tick(st)
    wait()
    newest = scores.all_scores(Ctx(ctx.root, CAT))[0]
    assert (newest["golden"]["id"], newest["trigger"], newest["properties"]) == ("ruleset-v2", "golden-published",
                                                                                None)
    history = scores.history(Ctx(ctx.root, CAT), "name")
    assert [(h["golden_version"], h["trigger"]) for h in history] == [("ruleset-v1", "new-output"),
                                                             ("ruleset-v2", "golden-published")]


def test_the_home_tables_engineer_and_ai_views_count_their_verdicts(studio):  # noqa: F811
    """The golden view's Engineer and AI sub-tabs: values whose current verdict (correct or wrong) is that role's. An
    expert's verdict on top takes the value out of both."""
    c, ctx, gold = studio
    rows = _rows(c, "course-code")
    _mark(c, "Eric Riddoch", "course-code", rows["page-1"], "correct")
    r = c.post(f"{B}/annotations", json={"type": "verdict", "author": "Claude", "author_role": "ai", "verdict": "wrong",
                                         "target": {"kind": "match", "rule_id": "course-code",
                                                    "occurrence_key": rows["page-2"]["key"]}})
    assert r.status_code == 200, r.text
    col = c.get("/api/catalogs-summary").json()["catalogs"][CAT]["columns"]["codedNotation"]
    assert (col["engineer"], col["ai"], col["human"]) == (1, 1, 0)
    _mark(c, JARED, "course-code", rows["page-2"], "correct")
    col = c.get("/api/catalogs-summary").json()["catalogs"][CAT]["columns"]["codedNotation"]
    assert (col["engineer"], col["ai"], col["human"]) == (1, 0, 1)
