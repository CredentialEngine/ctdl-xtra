"""Competency as its own class in the golden files (competencies.py, spec §3 option C)."""
import json
from types import SimpleNamespace

from golden_datasets import competencies, golden

LOC = {"css_path": "html > body > ul > li", "char_start": 0, "char_end": 9}
OK = {"source_url": "https://x.edu/p", "approval": "human", "approved_by": "Jared", "approved_at": "2026-12-10"}


def _f(term, value, loc=LOC, **kw):
    return {"ctdl_property": term, "property": term, "value": value, "location": loc, **(OK | kw)}


FRAMEWORK = {"golden_record_id": "competencyframework-nursing-adn", "approval": "human", "fields": [
    _f("ceterms:identifier", "competencyframework-nursing-adn"),
    _f("ceasn:name", "Nursing ADN"),
    _f(competencies.TEXT, "Apply the nursing process."),
    _f(competencies.TEXT, "Communicate with patients."),
    _f(competencies.ID, "competency-apply-the-nursing-process.", loc=None),
    _f(competencies.ID, "competency-communicate-with-patients.", loc=None),
    _f("ceasn:inLanguage", "English"),
]}


def test_each_competency_is_its_own_record_and_points_at_its_framework():
    (fw,), comps = competencies.split([FRAMEWORK])
    keys = ["competencyframework-nursing-adn--competency-apply-the-nursing-process.",
            "competencyframework-nursing-adn--competency-communicate-with-patients."]
    assert [c["golden_record_id"] for c in comps] == keys
    first = {f["ctdl_property"]: f["value"] for f in comps[0]["fields"]}
    assert first == {"ceterms:identifier": keys[0], "ceasn:competencyText": "Apply the nursing process.",
                     "ceasn:isPartOf": "competencyframework-nursing-adn"}
    assert comps[0]["fields"][1]["location"] == LOC and comps[0]["approval"] == "human"
    assert [(f["ctdl_property"], f["value"]) for f in fw["fields"]] == [  # its own fields only: no list of competencies
        ("ceterms:identifier", "competencyframework-nursing-adn"), ("ceasn:name", "Nursing ADN"),
        ("ceasn:inLanguage", "English")]


def test_keys_come_from_the_texts_so_a_rejected_competency_shifts_nothing():
    rec = FRAMEWORK | {"fields": [f for f in FRAMEWORK["fields"] if f["value"] != "Apply the nursing process."]}
    _, comps = competencies.split([rec])
    assert [c["golden_record_id"] for c in comps] == [
        "competencyframework-nursing-adn--competency-communicate-with-patients."]


class _Target:
    def __init__(self):
        self.files = {}

    def write_text(self, path, text):
        self.files[path] = text

    def delete(self, path):
        self.files.pop(path, None)

    def read_text(self, path):
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]


def test_a_framework_page_writes_its_competencies_next_to_it():
    ctx = SimpleNamespace(cls="competencyframework", catalog="avc", crawl="c1")
    target = _Target()
    folder = "competencyframework/catalogs/avc/versions/ruleset-v2/golden/avc/c1/p1"
    golden._write_page(ctx, target, folder, [FRAMEWORK])
    fw = json.loads(target.files[f"{folder}/p1.json"])
    comps = json.loads(target.files["competency/catalogs/avc/versions/ruleset-v2/golden/avc/c1/p1/p1.json"])
    assert len(fw) == 1 and len(comps) == 2
    assert not golden._rewrite_if_changed(ctx, target, folder, "p1", [FRAMEWORK])
    golden._write_page(ctx, target, folder, [])
    assert target.files == {}


def test_a_page_keeps_its_competency_keys_unique():
    twice = FRAMEWORK | {"fields": FRAMEWORK["fields"][:3] + FRAMEWORK["fields"][2:3]}
    _, comps = competencies.split([twice])
    assert [c["golden_record_id"][-6:] for c in comps] == ["ocess.", "ess.-2"]


def test_a_framework_with_only_competency_values_writes_only_competencies():
    ctx = SimpleNamespace(cls="competencyframework", catalog="avc", crawl="c1")
    target = _Target()
    only = FRAMEWORK | {"fields": [f for f in FRAMEWORK["fields"] if f["ctdl_property"] == competencies.TEXT]}
    golden._write_page(ctx, target, "competencyframework/avc/c1/p1", [only])
    assert list(target.files) == ["competency/avc/c1/p1/p1.json"]
