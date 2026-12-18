"""Research catalogs (manifest `engineer_only`): the default view never reads them; a viewer who opts in (the
`studio_research` cookie) gets them, worked out when first asked."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from test_crawls import FIRST, _crawl

from golden_datasets import crawls, manifest
from golden_datasets.cli import main
from golden_datasets.server.app import create_app
from golden_datasets.server.state import RESEARCH_COOKIE
from golden_datasets.storage import LocalRoot

PLAIN, RESEARCH = "cuesta-curriqunet-com-catalog-iq-27137", "bakersfield-curriqunet-com-catalog-iq-27137"


@pytest.fixture
def world(tmp_path, monkeypatch):
    (tmp_path / "xtra").mkdir()
    monkeypatch.setenv("GOLDEN_DATASETS_XTRA_SOURCE", str(tmp_path / "xtra"))  # where score history is read
    src, dst = tmp_path / "crawls", tmp_path / "root"
    dst.mkdir()
    for cat, host in ((PLAIN, "cuesta"), (RESEARCH, "bakersfield")):
        _crawl(src, cat, "2026-10-03T10-00-00Z", f"https://{host}.curriqunet.com/catalog/iq/27137", 2)
    for cat in (PLAIN, RESEARCH):
        crawls.add_catalog(LocalRoot(dst), LocalRoot(src), cat, log=lambda *a, **k: None,
                           engineer_only=cat == RESEARCH)
        draft = tmp_path / f"{cat}.json"
        draft.write_text(json.dumps({**FIRST, "catalog": cat}))
        assert main(["rule", "publish", "--class", "course", "--root", str(dst), "--catalog", cat, str(draft),
                     "--note", "first"]) == 0
    return str(dst)


@pytest.fixture
def reads(monkeypatch):
    """Every path any LocalRoot touches (read, stat, list), in order."""
    seen: list[str] = []
    real = LocalRoot._p

    def spy(self, path):
        seen.append(path)
        return real(self, path)
    monkeypatch.setattr(LocalRoot, "_p", spy)
    return seen


def _client(root: str, research: bool = False) -> TestClient:
    c = TestClient(create_app(root))
    if research:
        c.cookies.set(RESEARCH_COOKIE, "1")
    return c


def _touched(seen: list[str], cat: str) -> list[str]:
    return [p for p in seen if p == cat or p.startswith(f"{cat}/")]


def _entry(root, cat):
    return manifest.catalog_entry(manifest.load(LocalRoot(root))[0], cat, create=False)


def test_the_flag_is_in_the_manifest_entry(world):
    assert manifest.engineer_only(_entry(world, RESEARCH))
    assert not manifest.engineer_only(_entry(world, PLAIN))
    assert "engineer_only" not in _entry(world, PLAIN)


def test_adding_again_without_the_option_keeps_the_flag(world, tmp_path):
    crawls.add_catalog(LocalRoot(world), LocalRoot(tmp_path / "crawls"), RESEARCH, log=lambda *a, **k: None)
    assert manifest.engineer_only(_entry(world, RESEARCH))


def test_the_default_view_never_reads_a_research_catalog(world, reads):
    c = _client(world)
    st = c.app.state.studio
    reads.clear()
    st._warm_home()  # the server's warm-up: tables and rule lists
    for url in ("/api/catalogs", "/api/catalogs-summary", "/api/score-history", "/api/agent-runs/queue",
                "/api/agent-runs/history", "/api/catalogs-summary?class=learningprogram"):
        assert c.get(url).status_code == 200, url
    assert _touched(reads, PLAIN)  # the ordinary catalog is read
    assert _touched(reads, RESEARCH) == []
    assert [x["catalog"] for x in c.get("/api/catalogs").json() if x["catalog"] in (PLAIN, RESEARCH)] == [PLAIN]
    assert list(c.get("/api/catalogs-summary").json()["catalogs"]) == [PLAIN]
    assert c.get("/api/score-history").json()["catalogs"] == [PLAIN]
    assert _touched(reads, RESEARCH) == []


def test_the_catalog_folders_skip_research_catalogs_unless_asked(world):
    st = _client(world).app.state.studio
    assert {f for f, _ in st.catalog_folders()} == {PLAIN}
    assert {f for f, _ in st.catalog_folders(research=True)} == {PLAIN, RESEARCH}


def test_the_research_view_includes_them_marked(world, reads):
    c = _client(world, research=True)
    cards = {x["catalog"]: x for x in c.get("/api/catalogs").json()}
    assert cards[RESEARCH]["engineer_only"] is True and cards[PLAIN]["engineer_only"] is False
    assert set(c.get("/api/catalogs-summary").json()["catalogs"]) == {PLAIN, RESEARCH}
    assert set(c.get("/api/score-history").json()["catalogs"]) == {PLAIN, RESEARCH}
    assert _touched(reads, RESEARCH)


def test_a_cookie_that_is_not_the_switch_changes_nothing(world):
    c = _client(world)
    c.cookies.set(RESEARCH_COOKIE, "0")
    assert RESEARCH not in {x["catalog"] for x in c.get("/api/catalogs").json()}


def test_the_default_view_after_the_research_view_is_still_free_of_them(world, reads):
    c = _client(world, research=True)
    c.get("/api/catalogs-summary")
    c.cookies.delete(RESEARCH_COOKIE)
    reads.clear()
    assert list(c.get("/api/catalogs-summary").json()["catalogs"]) == [PLAIN]
    c.get("/api/agent-runs/queue")
    assert _touched(reads, RESEARCH) == []


def test_the_queue_keeps_a_view_each_and_the_loop_sees_every_run(world):
    st = _client(world).app.state.studio
    seen: list[bool] = []
    real = st.queue.catalogs
    st.queue.catalogs = lambda research=False: (seen.append(research), real(research=research))[1]
    st.queue.view()
    st.queue.view(research=True)
    st.queue.view()  # kept for a moment: no read
    assert seen == [False, True]
    seen.clear()
    st.queue.live(research=True)
    st.queue.live()
    assert seen == [True, False]


def test_catalogs_flag_sets_and_clears_with_a_dry_run(world, capsys):
    def flag(*a):
        return main(["catalogs", "flag", "--root", world, *a])
    assert flag(PLAIN, "--engineer-only", "--dry-run") == 0
    assert "1 catalog would change" in capsys.readouterr().out
    assert not manifest.engineer_only(_entry(world, PLAIN))
    assert flag(PLAIN, RESEARCH, "--engineer-only") == 0
    assert "1 catalog changed" in capsys.readouterr().out  # RESEARCH already was
    assert all(manifest.engineer_only(_entry(world, c)) for c in (PLAIN, RESEARCH))
    assert flag(PLAIN, RESEARCH, "--clear") == 0
    assert not any(manifest.engineer_only(_entry(world, c)) for c in (PLAIN, RESEARCH))
    assert "engineer_only" not in _entry(world, RESEARCH)


def test_flagging_a_catalog_that_is_not_in_the_manifest_is_an_error(world):
    assert main(["catalogs", "flag", "--root", world, "no-such-catalog", "--engineer-only"]) != 0
    assert "no-such-catalog" not in str(manifest.load(LocalRoot(world))[0])
