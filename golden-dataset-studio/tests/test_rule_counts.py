"""The rule list from saved counts (rule_counts.py), on the six-course catalog (minicat.py): the same answers as working
them out, with no extraction loaded; never a count that isn't current; and the previous run's row keys."""

from __future__ import annotations

import json
import threading

import minicat as m
import pytest
from fastapi.testclient import TestClient

from golden_datasets import layout, review, rule_counts
from golden_datasets.review import LOADER
from golden_datasets.server.app import create_app

DESC, NAME = "course-description", "course-name"
BASE = f"/api/catalogs/{m.CAT}"
LISTS = ("/rules", "/annotators", "/annotators?by=experts&verdict=wrong", "/discussion")


def forget() -> None:
    """As a server that just started: nothing in memory."""
    for cache in (review.STATUS_CACHE, review.PEOPLE_CACHE, rule_counts._REVIEWS, rule_counts._FILES, LOADER._snaps,
                  LOADER._reviews, LOADER._logs):
        cache.clear()


@pytest.fixture
def cat(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GOLDEN_DATASETS_GOLDEN_ROOT", str(tmp_path / "golden"))
    monkeypatch.chdir(tmp_path)
    root = m.build(tmp_path)
    m.mark(root, DESC, "GEOG222", "correct")
    m.mark(root, DESC, "ACCT199", "wrong", author="Claude", role="ai")
    m.mark(root, NAME, "ACCT199", "wrong")
    capsys.readouterr()
    forget()
    return root


def answers(root) -> dict:
    client = TestClient(create_app(str(root)))
    return {p: client.get(BASE + p).json() for p in LISTS}


def no_loading(monkeypatch) -> None:
    monkeypatch.setattr(review, "_read_snapshot", lambda *a: pytest.fail("an extraction was loaded"))


def test_the_same_lists_with_no_extraction_loaded(cat, monkeypatch):
    worked_out = answers(cat)
    forget()
    assert rule_counts.refresh(m.ctx(cat)) is True
    forget()
    no_loading(monkeypatch)
    assert answers(cat) == worked_out
    assert rule_counts.refresh(m.ctx(cat)) is False  # all current: nothing to write


def test_a_rule_labelled_since_is_worked_out_again(cat):
    rule_counts.refresh(m.ctx(cat))
    before = answers(cat)
    m.mark(cat, DESC, "BIOL110", "correct")  # by another process: the file doesn't have it
    forget()
    after = answers(cat)
    assert after["/rules"] != before["/rules"]
    (cat / layout.rule_counts(m.CAT, "course")).unlink()
    forget()
    assert after == answers(cat)


@pytest.mark.parametrize("change", ["role", "code"])
def test_counts_of_other_roles_or_other_code_are_not_used(cat, monkeypatch, change):
    path = cat / m.CAT / "course" / "annotations.jsonl"
    old = [json.loads(line) for line in path.read_text().splitlines()]
    path.write_text("".join(json.dumps({k: v for k, v in e.items() if k != "author_role"}) + "\n" for e in old))
    (cat / "profiles.json").write_text(json.dumps({"profiles": [{"name": "Jared Diener", "role": "sme"}]}))
    rule_counts.refresh(m.ctx(cat))
    forget()
    ctx = m.ctx(cat)
    assert rule_counts.saved_review(ctx, ctx.latest_extraction()) is not None
    if change == "role":
        (cat / "profiles.json").write_text(json.dumps({"profiles": [{"name": "Jared Diener", "role": "engineer"}]}))
    else:
        monkeypatch.setattr(rule_counts, "CODE", "another")
    forget()
    assert rule_counts.saved_review(ctx, ctx.latest_extraction()) is None


def test_the_previous_runs_keys_are_its_rows_keys(cat):
    ctx = m.ctx(cat)
    snap = LOADER.snapshot(ctx, ctx.latest_extraction())
    previous = rule_counts.PreviousRun(ctx, snap.ext)
    kinds = set()
    for rid, rule in snap.rules.items():
        assert previous.row_keys(rid) == {r["key"] for r in snap.rows(rid)}, rid
        kinds.add(rule["kind"])
    assert kinds == {"page", "locator", "property"}


def test_the_header_answers_while_the_extraction_loads(cat, monkeypatch):
    go, asked = threading.Event(), threading.Event()
    load = review._read_snapshot

    def slow(*a):
        asked.set()
        assert go.wait(20)
        return load(*a)
    monkeypatch.setattr(review, "_read_snapshot", slow)
    client = TestClient(create_app(str(cat)))
    head = client.get(BASE).json()
    assert head["extraction"] and "Jared Diener" in head["authors"]
    assert asked.wait(20)  # and the load has started: the first rule's rows need it next
    go.set()
    assert client.get(f"{BASE}/rules/{DESC}/rows").status_code == 200
    assert client.get(f"{BASE}?ext=rs-9999").status_code == 404
