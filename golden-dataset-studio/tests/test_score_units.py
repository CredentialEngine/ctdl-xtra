"""The xtra score in the Studio (sme-fixes spec §8), on xtra's own scorer: each golden value's outcome is xtra's, and
the Studio adds the extras beside it (xtra_extras.py). values.parquet rows carry unit and reason; every outcome is
counted and checked against xtra's reports; found / right / courses exact; "Where it's wrong" groups.

xtra's rules, which the Studio follows: a "not on the page" marker matches when nothing was extracted for the
property (whether or not the record says null), and is a mismatch against a value. An extracted object counts only by
its name, so list-of-objects properties (estimatedDuration) aren't scored as objects."""

from __future__ import annotations

import json

import pytest

from golden_datasets import scores
from golden_datasets.storage import LocalRoot

CAT, CRAWL, STEM = "avc", "2026-10-12T20-59-13Z", "acct199"
LANG = "ceterms:inLanguage"
DESC = "Work experience in accounting, with weekly reports to the instructor"


def _field(prop: str, value, **kw) -> dict:
    return {"ctdl_property": prop, "value": value, "source_url": "https://avc/acct199", "property": prop, **kw}


def _pages(extra: list[dict] = ()) -> dict:
    fields = [_field("ceterms:name", "Work Experience Education"), _field(LANG, "English"), _field(LANG, "Spanish"),
              _field("ceterms:description", DESC), *extra]
    return {STEM: [{"golden_record_id": "ACCT199", "fields": fields}]}


def _score(tmp_path, expected: dict, pages: dict) -> tuple[list[dict], dict]:
    """xtra's scorer on these pages against one record, then the Studio's rows and result (both bases alike)."""
    out = tmp_path / "out"
    (out / "records").mkdir(parents=True, exist_ok=True)
    (out / "records" / f"{STEM}.json").write_text(json.dumps({"record_id": STEM, "expected": expected}))
    (out / "extract-report.json").write_text(json.dumps({"skipped": []}))
    records = scores.RecordsStore(LocalRoot(out), "", CAT, CRAWL)
    reports = scores.run_scorer(records, pages, CAT, CRAWL, "test")
    rows = scores.value_rows("rule", pages, reports)
    return rows, scores.result(pages, [], reports, rows)


def _column(rows: list[dict], col: str) -> dict:
    return scores.counts([r for r in rows if r["column"] == col])


def test_exact(tmp_path):
    rows, res = _score(tmp_path, {"ceterms:name": "Work Experience Education", LANG: ["English", "Spanish"],
                                  "ceterms:description": DESC}, _pages())
    c = _column(rows, "inLanguage")
    assert (c["values"], c["extracted"], c["match"], c["found"], c["right"]) == (2, 2, 2, 1.0, 1.0)
    assert (c["courses"], c["courses_exact"], c["list"]) == (1, 1, True)
    assert res["found"] == 1.0 and res["right"] == 1.0 and res["entities_exact"] == 1.0


def test_an_extra_value_lowers_right_not_found(tmp_path):
    rows, res = _score(tmp_path, {"ceterms:name": "Work Experience Education", LANG: ["English", "Spanish", "French"],
                                  "ceterms:description": DESC}, _pages())
    c = _column(rows, "inLanguage")
    assert (c["match"], c["extra"], c["found"], c["right"], c["courses_exact"]) == (2, 1, 1.0, round(2 / 3, 4), 0)
    [extra] = [r for r in rows if r["outcome"] == "extra"]
    assert (extra["extracted_value"], extra["golden_value"], extra["unit"], extra["reason"],
            extra["golden_record_id"]) == ("French", None, "value", "no golden value", "ACCT199")
    # values and exact_match_rate are the golden side's, as xtra counts them; extras are counted apart
    assert res["values"] == 4 and res["exact_match_rate"] == 1.0 and res["outcomes"]["extra"] == 1
    assert res["found"] == 1.0 and res["right"] == 0.8
    [group] = scores.wrong_groups(rows)
    assert (group["outcome"], group["units"], group["courses"]) == ("extra", 1, 1)
    assert group["targets"][0]["golden_record_id"] == "ACCT199"


def test_a_description_cut_short_is_partial_and_says_so(tmp_path):
    cut = "Work experience in accounting, with weekly reports"
    rows, _ = _score(tmp_path, {"ceterms:name": "Work Experience Education", LANG: ["English", "Spanish"],
                                "ceterms:description": cut}, _pages())
    [w] = [r for r in rows if r["column"] == "description"]
    assert (w["outcome"], w["reason"], w["extracted_value"]) == ("partial", "cut short", cut)
    assert scores.wrong_groups(rows, "diff")[0]["key"] == "cut short"
    assert {g["by"] for g in scores.wrong_groups(rows, "subject")} == {"course subject"}


def test_not_on_the_page_follows_xtra(tmp_path):
    absent = [_field("ceterms:prerequisite", None, absent=True, location=None),
              _field("ceterms:corequisite", None, absent=True, location=None),
              _field("ceterms:recommends", None, absent=True, location=None),
              _field("ceterms:requires", "ATH 100")]
    expected = {LANG: ["English", "Spanish"], "ceterms:prerequisite": None, "ceterms:recommends": "Grade Mode: Normal",
                "ceterms:requires": None}
    rows, res = _score(tmp_path, expected, _pages(absent))
    by = {r["column"]: r for r in rows if r["outcome"] != "extra"}
    assert (by["prerequisite"]["outcome"], by["prerequisite"]["unit"]) == ("match", "absent")
    assert by["corequisite"]["outcome"] == "match"  # no claim either way: nothing was extracted
    assert (by["recommends"]["outcome"], by["recommends"]["reason"]) == \
        ("wrong", "a value where golden says not on the page")
    assert (by["requires"]["outcome"], by["requires"]["reason"]) == ("missing", "claimed not on the page")
    assert res["outcomes"]["unsure"] == 0 and res["outcomes"]["extra"] == 0
    assert "prerequisite" not in res["implied"]  # an absent field is scored, not implied


def test_the_rebuilt_counts_are_checked_against_the_reports(tmp_path):
    pages = _pages()
    _score(tmp_path, {LANG: ["English", "Spanish", "French"]}, pages)
    reports = scores.run_scorer(scores.RecordsStore(LocalRoot(tmp_path / "out"), "", CAT, CRAWL), pages, CAT, CRAWL,
                                "test")
    reports["exact"]["outcomes"]["match"] += 1  # a report that disagrees with the rows
    with pytest.raises(Exception, match="rebuilt counts"):
        scores.value_rows("rule", pages, reports)


@pytest.mark.parametrize(("golden", "extracted", "kind"), [
    ("54.0 - 432.0", "54.0", "cut short"),
    ("Total Course Lab Hours", "Total Course Lab Hours 54.0", "extra text"),
    ("Lecture", "Lab", "different"),
    ("Same", "same", "different"),
])
def test_diff_kind(golden, extracted, kind):
    assert scores.diff_kind(golden, extracted) == kind


def test_counts_of_old_rows_have_no_extras():
    rows = [{"outcome": o, "page_stem": "p", "entity": 0} for o in ("match", "partial", "missing")]
    c = scores.counts(rows)
    assert (c["values"], c["extracted"], c["extra"], c["unsure"], c["found"], c["right"]) == (3, 2, 0, 0, 0.3333, 0.5)
    assert c["list"] is True and c["courses_exact"] == 0
