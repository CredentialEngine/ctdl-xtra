"""The review inbox (inbox.py, routes_inbox.py, `review-inbox` CLI) on the six-course test catalog (minicat.py).
Neutral names only: "SME A", "SME C", "Engineer B"; the sender "Reviewer Bot" is an AI."""

from __future__ import annotations

import json

import minicat as m
import pytest
from fastapi.testclient import TestClient

from golden_datasets import inbox
from golden_datasets.cli import main
from golden_datasets.server.app import create_app
from golden_datasets.storage import LocalRoot

DESC, CV, CODE = "course-description", "course-credit-value", "course-code"
PROFILES = {"profiles": [{"name": "SME A", "role": "sme"}, {"name": "SME C", "role": "sme"},
                         {"name": "Engineer B", "role": "engineer"}]}


@pytest.fixture
def cat(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GOLDEN_DATASETS_GOLDEN_ROOT", str(tmp_path / "golden"))
    monkeypatch.chdir(tmp_path)
    root = m.build(tmp_path)
    (root / "profiles.json").write_text(json.dumps(PROFILES))
    capsys.readouterr()
    return root


def items_file(tmp_path, rows: list[tuple]) -> str:
    p = tmp_path / "items.csv"
    lines = ["catalog,class,rule_id,row,message,ai_verdict"]
    lines += [f"{m.CAT},course,{r},{row},{msg},{v}" for r, row, msg, v in rows]
    p.write_text("\n".join(lines) + "\n")
    return str(p)


def send(cat, path, *extra) -> int:
    return main(["review-inbox", "send", "--root", str(cat), "--from", path, "--to", "sme", "--by", "Reviewer Bot",
                 "--role", "ai", *extra])


def box(cat, person="SME A") -> dict:
    cl = TestClient(create_app(str(cat)))
    return cl.get("/api/inbox", params={"to": "sme", "person": person}).json()


def test_send_resolves_every_row_form_and_posts_one_comment_each(cat, tmp_path, capsys):
    path = items_file(tmp_path, [(DESC, "BIOL110", "The judge kept the prerequisite.", "judge-right"),
                                 (CV, "ACCT 199", "Range or one value?", "unsure"),
                                 (CODE, "geog222", "Looks fine to me.", "")])
    assert send(cat, path, "--order", "given") == 0
    out = capsys.readouterr().out
    assert "Sent 3 rows from 1 catalog to SMEs." in out
    b = inbox.batches(LocalRoot(cat))[0]
    assert [x["record_id"] for x in b["items"]] == ["BIOL110", "ACCT199", "GEOG222"]
    events = [json.loads(x) for x in (cat / m.CAT / "course" / "annotations.jsonl").read_text().splitlines()]
    sent = [e for e in events if e.get("sent_to")]
    assert len(sent) == 3 and {e["author_role"] for e in sent} == {"ai"} and {e["type"] for e in sent} == {"comment"}
    assert sent[0]["target"]["kind"] == "match" and sent[0]["target"]["record_external_identifier"] == "BIOL110"
    its = inbox.items(LocalRoot(cat), "sme")
    assert len(its) == 3 and {x["batch"] for x in its} == {b["id"]}


def test_unknown_rows_are_all_listed_and_nothing_is_sent(cat, tmp_path, capsys):
    path = items_file(tmp_path, [(DESC, "NOPE1", "x", ""), ("no-such-rule", "BIOL110", "y", ""),
                                 (DESC, "BIOL110", "z", "")])
    assert send(cat, path) != 0
    err = capsys.readouterr().err
    assert "2 rows can't be sent" in err and "NOPE1" in err and "no-such-rule" in err
    assert inbox.items(LocalRoot(cat)) == [] and not (cat / "review-inbox").exists()


def test_dry_run_writes_nothing(cat, tmp_path, capsys):
    path = items_file(tmp_path, [(DESC, "BIOL110", "x", "")])
    assert send(cat, path, "--dry-run") == 0
    assert "Would send 1 row" in capsys.readouterr().out
    assert not (cat / "review-inbox").exists()


def test_sending_a_row_twice_is_one_item_unread_again(cat, tmp_path):
    path = items_file(tmp_path, [(DESC, "BIOL110", "first", "")])
    assert send(cat, path) == 0
    root = LocalRoot(cat)
    [it] = inbox.items(root, "sme")
    inbox.mark(root, [it["id"]], "SME A", "opened")
    assert box(cat)["items"][0]["state"] == "open"
    path = items_file(tmp_path, [(DESC, "BIOL 110", "second", "")])
    assert send(cat, path) == 0
    b = box(cat)
    assert len(b["items"]) == 1 and b["items"][0]["state"] == "unread" and b["items"][0]["note"] == "second"


def test_states_answered_replied_read_and_who_counts(cat, tmp_path):
    path = items_file(tmp_path, [(DESC, "BIOL110", "a", ""), (DESC, "ACCT199", "b", ""), (DESC, "GEOG222", "c", ""),
                                 (DESC, "KINF244", "d", ""), (DESC, "CFE114", "e", "")])
    assert send(cat, path) == 0
    root = LocalRoot(cat)
    later = "2099-01-01T00:00:00Z"
    m.mark(cat, DESC, "BIOL110", "correct", author="SME C", role="sme", at=later)       # answered, for every SME
    m.mark(cat, DESC, "ACCT199", None, author="SME C", role="sme", note="hm", at=later)  # replied
    m.mark(cat, DESC, "GEOG222", "wrong", author="Engineer B", role="engineer", at=later)  # not the role: ignored
    m.mark(cat, DESC, "KINF244", "correct", author="Claude", role="ai", at=later)         # an AI: ignored
    by_rec = {x["record_id"]: x for x in inbox.items(root, "sme")}
    inbox.mark(root, [by_rec["CFE114"]["id"]], "SME A", "read")
    states = {x["record_id"]: x["state"] for x in box(cat)["items"]}
    assert states == {"BIOL110": "answered", "ACCT199": "replied", "GEOG222": "unread", "KINF244": "unread",
                      "CFE114": "read"}
    other = {x["record_id"]: x["state"] for x in box(cat, "SME C")["items"]}
    assert other["CFE114"] == "unread"  # read is per person
    b = box(cat)
    assert b["to_review"] == 2 and b["from"] == {"ai": 2, "engineer": 0, "sme": 0}


def test_a_comment_from_the_studio_with_sent_to_adds_an_item(cat):
    cl = TestClient(create_app(str(cat)))
    rows = cl.get(f"/api/catalogs/{m.CAT}/rules/{DESC}/rows").json()["rows"]
    r = next(x for x in rows if x["record_external_identifier"] == "GEOG222")
    ev = {"type": "comment", "author": "Engineer B", "note": "Can an SME check this one?", "sent_to": "sme",
          "target": {"kind": "match", "rule_id": DESC, "occurrence_key": r["occurrence_key"], "page_stem": r["page_stem"]}}
    res = cl.post(f"/api/catalogs/{m.CAT}/annotations", json=ev)
    assert res.status_code == 200, res.text
    assert res.json()["event"]["sent_to"] == "sme" and res.json()["event"]["author_role"] == "engineer"
    b = cl.get("/api/inbox", params={"to": "sme", "person": "SME A"}).json()
    [it] = b["items"]
    assert it["record_id"] == "GEOG222" and it["from"] == "engineer" and it["state"] == "unread"
    assert cl.post("/api/inbox/reads", json={"items": [it["id"]], "kind": "read", "person": "SME A"}).json() == {"marked": 1}
    assert cl.get("/api/inbox", params={"to": "sme", "person": "SME A"}).json()["to_review"] == 0
    bad = dict(ev, type="verdict", verdict="correct")
    assert cl.post(f"/api/catalogs/{m.CAT}/annotations", json=bad).status_code >= 400


def test_sample_is_proportional_with_a_floor_and_seeded():
    cands = [{"catalog": f"c{i % 3}", "class": "course", "rule_id": "p1", "row": f"r{i}"} for i in range(60)]
    cands += [{"catalog": "c0", "class": "course", "rule_id": "p2", "row": f"s{i}"} for i in range(10)]
    cands += [{"catalog": "c1", "class": "course", "rule_id": "p3", "row": f"t{i}"} for i in range(2)]
    a, strata = inbox.sample(cands, 20, "s1")
    b, _ = inbox.sample(cands, 20, "s1")
    assert a == b and len(a) == 20
    assert strata["p3"]["n"] == 2 and strata["p2"]["n"] == 3 and strata["p1"]["n"] == 15
    assert sum(s["n"] * s["weight"] for s in strata.values()) == pytest.approx(72)
    assert len({x["catalog"] for x in a if x["rule_id"] == "p1"}) == 3  # round-robin over catalogs


def test_block_order_keeps_catalogs_together_and_avoids_long_runs():
    its = [{"catalog": c, "class": "course", "rule_id": f"p{i % 3}", "row": f"{c}{i}", "ai_verdict": None}
           for c in ("a", "b") for i in range(9)]
    order = inbox.block_order(its, "s2")
    cats = [x["catalog"] for x in order]
    assert cats == sorted(cats, key=cats.index) and len(order) == 18  # one block per catalog
    assert not inbox._long_run([x for x in order if x["catalog"] == "a"])
    assert inbox.block_order(its, "s2") == order


def test_wilson_ranges():
    lo, hi = inbox.wilson(0, 3)
    assert round(lo, 2) == 0 and round(hi, 2) == 0.56
    lo, hi = inbox.wilson(10, 13)
    assert (round(100 * lo), round(100 * hi)) == (50, 92)
    assert inbox.wilson(0, 0) is None


def test_a_page_gets_the_newest_items_and_the_counts_are_of_all(cat, tmp_path, monkeypatch):
    monkeypatch.setattr(inbox, "SHOWN", 2)
    path = items_file(tmp_path, [(DESC, c, "a", "") for c in ("BIOL110", "ACCT199", "GEOG222", "KINF244", "CFE114")])
    assert send(cat, path) == 0
    b = box(cat)
    assert len(b["items"]) == 2 and b["left_out"] == 3 and b["to_review"] == b["from"]["ai"] == 5
    cl = TestClient(create_app(str(cat)))
    r = cl.post("/api/inbox/reads", json={"from": "ai", "to": "sme", "kind": "read", "person": "SME A"})
    assert r.json() == {"marked": 5}  # those the page wasn't sent too
    assert box(cat)["to_review"] == 0 and box(cat, "SME C")["to_review"] == 5


def test_the_logs_of_catalogs_the_role_never_labelled_are_not_read(cat, tmp_path, monkeypatch):
    assert send(cat, items_file(tmp_path, [(DESC, "BIOL110", "a", "")])) == 0
    cl = TestClient(create_app(str(cat)))
    home = cl.app.state.studio.home
    home.on = True
    home._table = {(m.CAT, "course"): {"by_role": {"sme": 0, "engineer": 4}, "expert_events": 0}}
    asked = []
    monkeypatch.setattr("golden_datasets.server.routes_inbox.LOADER.log", lambda ctx: asked.append(ctx.catalog))
    get = {"to": "sme", "person": "SME A"}
    assert cl.get("/api/inbox", params=get).json()["to_review"] == 1 and asked == []
    home.touch(m.CAT, "course")  # labelled here since the count: the log says who
    cl.get("/api/inbox", params=get)
    assert asked == [m.CAT]
