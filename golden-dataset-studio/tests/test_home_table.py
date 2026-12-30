"""The home page's numbers from `home-table.json` (home_table.py), on the six-course catalog (minicat.py): the same
numbers as working them out in the request, never a log or an extraction read by a visit, a label that only marks its
catalog as due, and the catalogs experts label first."""

from __future__ import annotations

import json

import minicat as m
import pytest
from fastapi.testclient import TestClient

from golden_datasets import home_table, layout
from golden_datasets.review import LOADER
from golden_datasets.server.app import create_app

DESC, NAME = "course-description", "course-name"
PAGE = f"/api/catalogs-summary?catalogs={m.CAT}"


@pytest.fixture
def cat(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GOLDEN_DATASETS_GOLDEN_ROOT", str(tmp_path / "golden"))
    monkeypatch.chdir(tmp_path)
    root = m.build(tmp_path)
    m.mark(root, DESC, "GEOG222", "correct")
    m.mark(root, DESC, "ACCT199", "wrong", author="Claude", role="ai")
    capsys.readouterr()
    return root


@pytest.fixture
def studio(cat):
    """(client, its home table), with the table on but its thread not started: the tests take each step."""
    client = TestClient(create_app(str(cat)))
    home = client.app.state.studio.home
    home.load()
    home.on = True
    return client, home


def one(client) -> dict:
    return client.get(PAGE).json()["catalogs"][m.CAT]


def test_the_same_numbers_as_working_them_out(cat, studio):
    client, home = studio
    plain = TestClient(create_app(str(cat)))  # its table is off
    home.tick()  # the first tick sweeps, then counts in a process of its own
    got = one(client)
    assert got["columns"] == one(plain)["columns"] and got["columns"]["description"]["human"] >= 0
    assert got["columns"]["description"]["ai"] == 1
    head = "/api/catalogs-summary/head"
    assert client.get(head).json() == plain.get(head).json()
    cards, plain_cards = client.get("/api/catalogs").json(), plain.get("/api/catalogs").json()
    assert {c["catalog"]: c for c in cards} == {c["catalog"]: c for c in plain_cards}  # the order differs by design
    assert cards[0]["catalog"] == m.CAT  # an expert labelled it
    saved = json.loads((cat / layout.HOME_TABLE).read_text())
    assert f"{m.CAT}|course" in saved["entries"]


def test_a_visit_reads_no_log_and_no_extraction(studio, monkeypatch):
    client, home = studio
    home.tick()

    def refuse(*a, **k):
        raise AssertionError("a visit to the home page read a log or an extraction")
    monkeypatch.setattr(LOADER, "log", refuse)
    monkeypatch.setattr(LOADER, "snapshot", refuse)
    for path in ("/api/catalogs", "/api/catalogs-summary/head", PAGE, "/api/catalogs-summary"):
        assert client.get(path).status_code == 200, path


def test_a_catalog_not_counted_yet_is_pending_and_goes_first(studio):
    client, home = studio
    assert one(client)["pending"] is True
    assert home._due[(m.CAT, "course")] == home_table.ASKED
    home._swept = float("inf")  # no sweep: the visit alone gets it counted
    home.tick()
    assert "pending" not in one(client)


def test_a_label_only_marks_its_catalog_as_due(cat, studio, monkeypatch):
    client, home = studio
    home.tick()
    before = one(client)
    counted = []
    monkeypatch.setattr(home, "count", lambda work: counted.append(work))
    row = client.get(f"/api/catalogs/{m.CAT}/rules/{DESC}/rows").json()["rows"][0]
    for verdict in ("correct", "wrong"):  # quick labels join one count
        r = client.post(f"/api/catalogs/{m.CAT}/annotations", json={
            "type": "verdict", "author": "Jared Diener", "author_role": "sme", "verdict": verdict,
            "target": {"kind": "match", "rule_id": DESC, "occurrence_key": row["occurrence_key"]}})
        assert r.status_code == 200, r.text
    assert one(client) == before  # the last numbers until the recount
    home.tick()
    assert counted == []  # not due yet
    assert list(home._due) == [(m.CAT, "course")]
    later = home_table.time.monotonic() + home_table.SETTLE + 1
    monkeypatch.setattr(home_table.time, "monotonic", lambda: later)
    home.tick()
    assert counted == [{m.CAT: ["course"]}]


def test_the_sweep_finds_a_log_something_else_wrote(cat, studio):
    _, home = studio
    home.tick()
    assert home.sweep() == []
    m.mark(cat, NAME, "GEOG222", "correct")  # written past the server
    assert home.sweep() == [(m.CAT, "course")]


def test_catalogs_experts_label_come_first(studio):
    client, home = studio
    names = [c["catalog"] for c in client.get("/api/catalogs").json()]
    assert names[0] != names[-1]
    home._table[(names[-1], "credential")] = {"expert_events": 40}
    home._table[(names[-2], "course")] = {"expert_events": 3}
    after = [c["catalog"] for c in client.get("/api/catalogs").json()]
    assert after[:2] == [names[-1], names[-2]] and after[2:] == names[:-2]


def test_a_count_that_fails_leaves_the_others(cat, studio, capsys):
    _, home = studio
    home.count({"no-such-catalog": ["course"], m.CAT: ["course"]})
    assert "no-such-catalog" in capsys.readouterr().out
    assert home.get(m.CAT, "course")


def test_only_catalogs_experts_label_are_warmed(studio, monkeypatch):
    client, home = studio
    st = client.app.state.studio
    monkeypatch.setattr(st, "catalog_folders", lambda: [("a", "course"), ("b", "course"), ("c", "course")])
    home._table = {("b", "course"): {"expert_events": 2}, ("c", "course"): {"expert_events": 9}}
    assert st._folders_to_warm() == [("c", "course"), ("b", "course")]
    home.on = False
    assert len(st._folders_to_warm()) == 3


def _counted(root_uri, catalog, slugs):
    return {slug: {"catalog": catalog} for slug in slugs}


def test_more_catalogs_than_the_processes_take_at_once_are_all_counted(monkeypatch):
    monkeypatch.setattr(home_table, "PER_PROCESS", 2)
    monkeypatch.setattr(home_table, "count_catalog", _counted)
    work = {f"c{i}": ["course"] for i in range(9)}  # the pool's own limit per process hung here on Python 3.12
    got = list(home_table.count_all("unused", work, workers=2))
    assert sorted(c for c, _, _ in got) == sorted(work) and not any(error for _, _, error in got)
