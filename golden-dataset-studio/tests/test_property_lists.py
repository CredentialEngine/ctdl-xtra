"""`properties apply`, properties with no rule yet, list rows with per-item verdicts and a rule reading another's
output, through the CLI and the API (property-rules spec §4.1, §4.2, §4.4, §4.6), on the three-page catalog."""

from __future__ import annotations

import json

from test_golden_versions import CAT, JARED, _rows, studio  # noqa: F401  (studio: the fixture)

from golden_datasets import golden, properties
from golden_datasets.cli import main
from golden_datasets.context import Ctx

B = f"/api/catalogs/{CAT}"
LISTS = {"catalog": CAT, "rules": [
    {"rule_id": "course-subject", "definition": {"locator": "locator-course-page", "rule_type": "css",
                                                 "selector": "h1", "multiple": {"split": "separator",
                                                                                "separator": " "}}},
    {"rule_id": "course-content-description",
     "definition": {"locator": "locator-course-page", "rule_type": "regex", "regex": r"(\d+)",
                    "input": {"from": "rule", "rule": "course-subject"}}},
]}


def _apply(ctx: Ctx, capsys) -> None:
    assert main(["properties", "apply", "--class", "course", "--root", ctx.root.uri, "-c", CAT]) == 0
    assert "adds 35 property rules with no rule yet" in capsys.readouterr().out


def test_apply_adds_every_property_with_no_rule_and_anyone_can_annotate_them(studio, capsys):  # noqa: F811
    c, ctx, _ = studio
    _apply(ctx, capsys)
    rs, rules = Ctx(ctx.root, CAT).ruleset_rules(2)
    assert rs["note"] == "added 35 property rules from the sheet's Course Properties tab"
    assert len([r for r in rules.values() if r["kind"] == "property"]) == 37
    assert rules["course-in-catalog"]["definition"] == {"locator": "locator-course-page", "rule_type": "none"}
    assert properties.apply(Ctx(ctx.root, CAT), "again") is None  # nothing left to add
    assert main(["check", "--class", "course", "--root", ctx.root.uri, "-c", CAT]) == 0
    capsys.readouterr()

    rows = _rows(c, "course-in-catalog")
    assert len(rows) == 3 and {r["status"] for r in rows.values()} == {"none"}
    assert c.get(f"{B}/rules/course-in-catalog").json()["fill"] == {"rows": 3, "found": 0}
    r = c.post(f"{B}/annotations", json={"type": "verdict", "author": JARED, "verdict": "wrong",
                                         "expected": {"text": "C 0"}, "target": {
                                             "kind": "match", "rule_id": "course-in-catalog",
                                             "occurrence_key": rows["page-0"]["key"]}})
    assert r.status_code == 200, r.text
    assert r.json()["rule"]["status"] == "needs work"
    course = c.get(f"{B}/courses/C0").json()["occurrences"][0]["properties"]
    assert len(course) == 37 and next(p for p in course if p["rule_id"] == "course-in-catalog")["status"] == "none"
    assert main(["check", "--class", "course", "--root", ctx.root.uri, "-c", CAT]) == 0


def test_a_list_rule_has_one_row_per_course_and_a_verdict_per_item(studio, tmp_path, capsys):  # noqa: F811
    c, ctx, gold = studio
    _apply(ctx, capsys)
    draft = tmp_path / "lists.json"
    draft.write_text(json.dumps(LISTS))
    assert main(["rule", "publish", "--class", "course", "--root", ctx.root.uri, "-c", CAT, str(draft)]) == 0
    capsys.readouterr()
    rows = _rows(c, "course-subject")
    row = rows["page-0"]
    assert [(i["value_index"], i["value"]) for i in row["items"]] == [(0, "C"), (1, "0")]
    assert row["value"] == "C\n0"
    child = _rows(c, "course-content-description")["page-2"]
    assert child["value"] == "2" and child["css_path"].endswith("h1:nth-of-type(1)") and child["char_start"] == 2

    def item(verdict: str, value_index=None, expected=None) -> dict:
        target = {"kind": "match", "rule_id": "course-subject", "occurrence_key": row["key"], "item": True,
                  "value_index": value_index}
        r = c.post(f"{B}/annotations", json={"type": "verdict", "author": JARED, "verdict": verdict,
                                             "expected": expected, "target": target})
        assert r.status_code == 200, r.text
        return r.json()

    assert item("correct", 1)["event"]["target"]["value_seen"] == "0"
    assert item("wrong", 0)["rule"]["open_wrong"] == 1
    assert item("missing", expected={"text": "Calculus"})["rule"]["open_wrong"] == 2
    got = _rows(c, "course-subject")["page-0"]
    assert [i["state"] for i in got["items"]] == ["wrong", "correct"] and got["items"][1]["human"]
    assert [m["expected"]["text"] for m in got["missing_items"]] == ["Calculus"]
    assert got["state"] is None  # item verdicts don't make a verdict on the whole row
    # the Records tab's card shows the same per-item verdicts and missing items as the Rules tab's row
    card = next(p for o in c.get(f"{B}/courses/C0").json()["occurrences"] for p in o["properties"]
                if p["rule_id"] == "course-subject")
    assert [i["state"] for i in card["items"]] == ["wrong", "correct"]
    assert [m["expected"]["text"] for m in card["missing_items"]] == ["Calculus"]

    # a piece split across the page: two drags make one added item (competencies §7)
    two = {"text": "Linear\nAlgebra", "css_path": "h1", "char_start": 0, "char_end": 6,
           "segments": [{"text": "Linear", "css_path": "h1", "char_start": 0, "char_end": 6, "polarity": "in"},
                        {"text": "Algebra ", "css_path": "p", "char_start": 0, "char_end": 8, "polarity": "in"}]}
    item("missing", expected=two)

    # the golden data: the ✕'d item is left out, the added items are in, by the reviewer (competencies §7)
    rv = golden.LOADER.review(Ctx(ctx.root, CAT))
    plan = golden.plan(rv, {"Subjects"})
    subject = [(r["match_value_index"], r["approval"]) for r in plan["lineage"]
               if r["page_stem"] == "page-0" and r["property"] == "Subjects"]
    assert subject == [(1, "human"), (None, "human"), (None, "human")]
    values = [f["value"] for rec in plan["pages"]["page-0"] for f in rec["fields"] if f["property"] == "Subjects"]
    assert values == ["0", "Calculus", "Linear Algebra"]
    assert main(["check", "--class", "course", "--root", ctx.root.uri, "-c", CAT]) == 0


def test_generate_rules_lists_every_property_and_rule_type(studio, capsys):  # noqa: F811
    """Property-rules spec §4.11: the prompt is structured and exhaustive; on a catalog with rules it asks for the
    properties still without one."""
    from golden_datasets.prompt import build_first_rules_prompt

    c, ctx, _ = studio
    _apply(ctx, capsys)
    text = build_first_rules_prompt(Ctx(ctx.root, CAT), target="local")["text"]
    assert text.startswith("# Write the rules still missing")
    for heading in ("## Every property", "## Every rule type and input", "## Requisite words",
                    "## When it isn't clear which property a text belongs to", "## How to work"):
        assert heading in text
    table = text[text.index("## Every property"):text.index("## Every rule type")]
    assert table.count("\n| ") == 38  # the header and 37 properties
    assert "`ceterms:creditValue → schema:minValue`" in table and "| none yet |" in table
    assert "`multiple.split: regex`" in text and "`input: rule`" in text and "`labelled`" in text
    assert "rule draft --all > drafts/more-rules.json" in text and "out of scope" not in text
    assert "coverage (properties with a rule, of 37)" in text
    assert "many courses per page" in text  # sme-fixes §3: locators named by what they do, not the template's words


def test_the_rule_list_groups_and_sorts_properties(studio, tmp_path, capsys):  # noqa: F811
    """Property-rules spec §4.8: Required first (the record key, External Identifier, first), then Other properties by values experts
    reviewed across catalogs, then Not started (collapsed); a child reads "part of <parent>"."""
    c, ctx, _ = studio
    _apply(ctx, capsys)
    draft = tmp_path / "lists.json"
    draft.write_text(json.dumps(LISTS))
    assert main(["rule", "publish", "--class", "course", "--root", ctx.root.uri, "-c", CAT, str(draft)]) == 0
    capsys.readouterr()

    def groups() -> dict[str, list[dict]]:
        out = c.get(f"{B}/rules").json()["groups"]
        return {g["id"]: g for g in out}

    g = groups()
    # approved items 3, 4, 13: the three tiers, Phase 2 folded; Coded Notation is Phase 1 now, not Required
    assert list(g) == ["page", "locator", "required", "phase1", "phase2"]
    assert [r["rule_id"] for r in g["required"]["rules"]][:3] == ["course-external-id", "course-learning-type",
                                                                   "course-name"]
    assert g["required"]["rules"][0]["tier"] == "required"
    assert g["required"]["rules"][0]["record_key"] and g["phase2"]["collapsed"] and not g["phase1"]["collapsed"]
    assert [r["rule_id"] for r in g["phase1"]["rules"]][:1] == ["course-code"]  # a rule first, no rule yet after
    assert {r["tier"] for r in g["phase1"]["rules"]} == {"phase1"} and {r["tier"] for r in g["phase2"]["rules"]} == {
        "phase2"}
    assert [r["rule_id"] for r in g["phase2"]["rules"]][:2] == ["course-content-description", "course-subject"]
    assert g["phase2"]["not_started"] == len(g["phase2"]["rules"]) - 2
    child = next(r for r in g["phase1"]["rules"] if r["rule_id"] == "course-credit-value-min-value")
    assert child["subtitle"] == "part of Credit Value" and child["path_shown"] == "ceterms:creditValue → schema:minValue"
    assert child["no_rule"] and child["input"] == "nothing yet: no rule"
    other = {r["rule_id"]: r for r in g["phase2"]["rules"]}
    assert other["course-content-description"]["input"] == "Subjects's value" and other["course-subject"]["list"]

    row = _rows(c, "course-subject")["page-1"]  # an expert's ✓ on Subjects: it sorts first now
    r = c.post(f"{B}/annotations", json={"type": "verdict", "author": JARED, "verdict": "correct", "target": {
        "kind": "match", "rule_id": "course-subject", "occurrence_key": row["key"], "item": True, "value_index": 0}})
    assert r.status_code == 200, r.text
    assert [r["rule_id"] for r in groups()["phase2"]["rules"]][:2] == ["course-subject", "course-content-description"]


IDS = {"catalog": CAT, "rules": [*LISTS["rules"][:1], {
    "rule_id": "course-in-catalog", "definition": {
        "locator": "locator-course-page", "rule_type": "css", "selector": "body", "multiple": {"split": "elements"},
        "input": {"from": "rule", "rule": "course-subject"}, "transforms": ["generated_id:subject"]}}]}


def _publish(ctx: Ctx, tmp_path, capsys, doc: dict) -> None:
    _apply(ctx, capsys)
    draft = tmp_path / "rules.json"
    draft.write_text(json.dumps(doc))
    assert main(["rule", "publish", "--class", "course", "--root", ctx.root.uri, "-c", CAT, str(draft)]) == 0
    capsys.readouterr()


def _post(c, **event) -> dict:
    r = c.post(f"{B}/annotations", json={"author": JARED, **event})
    assert r.status_code == 200, r.text
    return r.json()["event"]


def test_an_id_rule_shows_on_its_lists_items_not_as_its_own_card(studio, tmp_path, capsys):  # noqa: F811
    """Competencies feedback: a list rule generating an id per item of another list (input: rule, generated_id) is
    shown on that list's items, matched by position, and isn't a card of its own on the Records tab."""
    c, ctx, _ = studio
    _publish(ctx, tmp_path, capsys, IDS)
    props = c.get(f"{B}/courses/C0").json()["occurrences"][0]["properties"]
    assert "course-in-catalog" not in [p["rule_id"] for p in props]
    subject = next(p for p in props if p["rule_id"] == "course-subject")
    assert [(it["value"], it["generated"]["value"]) for it in subject["items"]] == [("C", "subject-c"), ("0", "subject-0")]
    assert subject["items"][0]["generated"]["label"] == "In Catalog"
    row = _rows(c, "course-subject")["page-0"]
    assert [it["generated"]["value"] for it in row["items"]] == ["subject-c", "subject-0"]


def test_an_items_comment_and_taking_a_verdict_back(studio, tmp_path, capsys):  # noqa: F811
    """Competencies feedback: a comment on one item shows on that item; pressing ✕ again (a comment that supersedes
    the ✕) takes the verdict back and isn't listed as a comment; the same for a whole value's ✓."""
    c, ctx, _ = studio
    _publish(ctx, tmp_path, capsys, LISTS)
    key = _rows(c, "course-subject")["page-0"]["key"]
    item = {"kind": "match", "rule_id": "course-subject", "occurrence_key": key, "item": True, "value_index": 0}
    _post(c, type="comment", note="Is C a subject?", target=item)
    wrong = _post(c, type="verdict", verdict="wrong", target=item)
    got = _rows(c, "course-subject")["page-0"]["items"][0]
    assert got["state"] == "wrong" and [x["note"] for x in got["comments"]] == ["Is C a subject?"]
    _post(c, type="comment", note=None, supersedes=wrong["annotation_id"], target=item)
    got = _rows(c, "course-subject")["page-0"]["items"][0]
    assert got["state"] is None and got["verdict"] is None and [x["note"] for x in got["comments"]] == ["Is C a subject?"]
    card = next(p for p in c.get(f"{B}/courses/C0").json()["occurrences"][0]["properties"] if p["rule_id"] == "course-subject")
    assert card["items"][0]["state"] is None and len(card["items"][0]["comments"]) == 1

    whole = {"kind": "match", "rule_id": "course-content-description", "occurrence_key": key}
    ok = _post(c, type="verdict", verdict="correct", target=whole)
    assert _rows(c, "course-content-description")["page-0"]["state"] == "correct"
    _post(c, type="comment", note=None, supersedes=ok["annotation_id"], target=whole)
    row = _rows(c, "course-content-description")["page-0"]
    assert row["state"] is None and row["verdict"] is None and row["comments"] == []
