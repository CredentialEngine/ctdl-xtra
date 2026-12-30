"""Server-wide state: the storage root and one cached `Ctx` per catalog.

Route modules get it with `studio(request)` and a catalog's context with `studio(request).ctx(catalog)`.
"""

from __future__ import annotations

import threading
from contextvars import ContextVar
from urllib.parse import parse_qs

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse

from .. import classes
from ..catalogs import CATALOGS, resolve
from ..context import Ctx, SharedManifest
from ..errors import UserError
from ..home_table import HomeTable
from ..storage import Root, open_root


class Studio:
    def __init__(self, root: Root | str, azure_root: str | None = None, crawls_root: str | None = None,
                 agent: dict | None = None):
        from ..cli import DEFAULT_AZURE_ROOT
        from ..crawls import default_crawls_root

        self.root = open_root(root)
        # where the Azure version of the prompt points Claude (the root itself when the Studio serves Azure)
        self.azure_root = self.root.uri if self.root.uri.startswith("azure://") else (azure_root or DEFAULT_AZURE_ROOT)
        self._ctx: dict[tuple[str, str], Ctx] = {}
        self.manifest = SharedManifest()  # one copy of the manifest for every context (context.SharedManifest)
        self.home = HomeTable(self.root, lambda: self.manifest.current(self.root)["catalogs"])
        self._lock = threading.Lock()
        self.cache: dict = {}  # route modules may memoize derived data here, keyed by tuples
        # where xtra-cli's crawls are (Add a catalog searches it) and the catalogs being added: {folder: progress}
        self.crawls_root = crawls_root or default_crawls_root(self.root)
        self.adding: dict[str, dict] = {}
        self._set_up_agent(agent or {})

    def _set_up_agent(self, agent: dict) -> None:
        """Runs on the remote agent (agent_runs.py, routes_agent.py): `agent` is {k2_url, k2_key, k2_agent, minutes,
        prompt_users, max_runs}."""
        from ..agent_runs import DEFAULT_CAP, Queue

        self.prompt_users: list[str] = [n.strip() for n in agent.get("prompt_users", "").split(",") if n.strip()]
        self.agent_minutes: int = agent.get("minutes", 90)
        self.agent_cap: int = int(agent.get("max_runs") or DEFAULT_CAP)  # runs working at once, all catalogs
        self.k2, self.agent_off = self._k2_server(agent)  # agent_off: why runs are off, for the config route
        self.queue = Queue(self.root, self.k2, self.agent_runs_of, self.catalog_folders, cap=self.agent_cap)

    def _k2_server(self, agent: dict):
        from ..agent_runs import K2

        if not (agent.get("k2_url") and agent.get("k2_key")):
            return None, "no K2 server configured (--k2-url and GOLDEN_DATASETS_K2_KEY)"
        if not self.root.uri.startswith("azure://"):
            return None, "the agent reports to the shared Azure root, and this Studio serves another root"
        return K2(agent["k2_url"], agent["k2_key"], agent.get("k2_agent") or "golden-rules"), None

    def warm_crawls(self) -> None:
        """List the crawls once in the background, so Add a catalog opens fast (reading each crawl's name from its
        pages takes ~15 s the first time)."""
        def run() -> None:
            from .routes_crawls import _list

            try:
                _list(self)
            except Exception as exc:  # noqa: BLE001 — the modal lists them itself and shows any error
                print(f"listing crawls: {exc}")

        threading.Thread(target=run, name="warm-crawls", daemon=True).start()

    def expert_values(self, catalogs: list[str], cls: str):
        """rule_id → values experts reviewed over these catalogs, for ordering columns and rules: from the home table,
        else (its thread is off) from every catalog's annotation log."""
        from ..review import human_reviewed_counts

        if self.home.on:
            return self.home.expert_values(catalogs, cls)
        return human_reviewed_counts(self.root, catalogs, lambda c: self.ctx(c, cls))

    def warm_home(self) -> threading.Thread:
        """Work out the home page's catalogs table for each class once, in the background, when the server starts:
        cold, it loads every catalog's latest extraction and plans its golden dataset (minutes of CPU on the biggest
        catalogs), and the first visit after a restart would wait for all of it. Then each catalog's rule list
        (`warm_rule_list`). One catalog at a time, through the same snapshot loader and caches a visit uses."""
        t = threading.Thread(target=self._warm_home, name="warm-home", daemon=True)
        t.start()
        return t

    def _warm_home(self) -> None:
        if not self.home.on:  # else the home table's thread keeps the numbers
            self._warm_home_tables()
        self._warm_rule_lists()

    def _warm_home_tables(self) -> None:
        from .. import telemetry
        from .routes_evals import home_summary

        for cls in classes.SLUGS:
            REQUEST_CLASS.set(cls)  # this thread's own context: routes' helpers read the class from it
            try:
                with telemetry.span("warm.home", {"ce.class": cls}):
                    home_summary(self, cls)
            except Exception as exc:  # noqa: BLE001 — a visit works it out itself and shows any error
                print(f"warming the home page ({cls}): {exc}")

    def _warm_rule_lists(self) -> None:
        from .. import telemetry

        for folder, cls in self._folders_to_warm():
            REQUEST_CLASS.set(cls)
            try:
                with telemetry.span("warm.rules", {"ce.catalog.folder": folder, "ce.class": cls}):
                    self.warm_rule_list(folder, cls)
            except Exception as exc:  # noqa: BLE001
                print(f"warming the rule list ({folder}, {cls}): {exc}")

    def _folders_to_warm(self) -> list[tuple[str, str]]:
        """The default view's catalogs (research ones warm when a viewer asks). With the home table: only those
        experts label, the most labelled first, since a warm-up slows every request while it runs."""
        folders = list(self.catalog_folders())
        if not self.home.on:
            return folders
        return sorted((f for f in folders if self.home.expert_events(f[0])), key=lambda f: -self.home.expert_events(f[0]))

    def warm_rule_list(self, folder: str, cls: str) -> None:
        """Work out a catalog's rule statuses and "Annotated by" counts for a class, as the Rules tab's first visit
        would (every rule's rows and row states, then the parent's: 13 s on Marshall, while the counts took 12 s
        alongside). They are kept per rule until its own annotations change, whichever snapshots stay loaded."""
        from ..review import LOADER

        ctx = self.ctx(folder, cls)
        ext = ctx.latest_extraction()
        if not ext:
            return
        rv = LOADER.review(ctx, ext)
        for rid in rv.snap.rules:
            rv.rule_status(rid)  # and its "Annotated by" counts (Review._summarize)

    def agent_runs(self, catalog: str):
        """A catalog's AI runs, with this Studio's K2, run length and prompt."""
        return self.agent_runs_of(resolve(catalog))

    def agent_runs_of(self, folder: str, cls: str | None = None):
        from ..agent_runs import AgentRuns, studio_prompter

        ctx = self.ctx(folder, cls)
        return AgentRuns(ctx, self.k2, self.agent_minutes, prompter=studio_prompter(ctx, self.azure_root))

    def catalog_folders(self, research: bool = False) -> list[tuple[str, str]]:
        """Every catalog in the manifest, with each class that has rules there: the queue looks at each one's live
        runs (each catalog and class has its own runs and lock; all of them share the queue's places). Research
        catalogs (manifest.engineer_only) only with `research`: the default view never reads them."""
        from .. import manifest

        try:
            doc, _ = manifest.load(self.root)
        except FileNotFoundError:
            return []
        return [(c["catalog"], cls) for c in manifest.visible(doc.get("catalogs", []), research)
                for cls in classes.SLUGS if manifest.has_rules(c, cls) or cls == "course"]

    def catalogs_of_view(self, research: bool | None = None) -> list[dict]:
        """The manifest's catalog entries the request's view covers (`research`: the viewer opted in to research
        catalogs; None: read it from the request, see REQUEST_RESEARCH)."""
        from .. import manifest

        research = REQUEST_RESEARCH.get() if research is None else research
        return manifest.visible(self.ctx(next(iter(CATALOGS))).manifest()["catalogs"], research)

    def research_view_for(self, catalog: str | None = None) -> bool:
        """Whether a request about `catalog` looks at research catalogs: the viewer opted in, or the catalog is one
        (its own runs are in the queue's research view, so its page can show its place in line)."""
        from .. import manifest

        if REQUEST_RESEARCH.get():
            return True
        entries = self.ctx(next(iter(CATALOGS))).manifest()["catalogs"]
        return bool(catalog) and any(c["catalog"] == resolve(catalog) and manifest.engineer_only(c) for c in entries)

    def ctx(self, catalog: str, cls: str | None = None) -> Ctx:
        """A catalog's context for a class: `cls`, else the request's (`?class=`), else Course."""
        folder, cls = resolve(catalog), cls or REQUEST_CLASS.get()
        with self._lock:
            if (folder, cls) not in self._ctx:
                self._ctx[(folder, cls)] = Ctx(self.root, folder, manifest_ttl=3.0, cls=cls,
                                               shared_manifest=self.manifest)
            return self._ctx[(folder, cls)]


#: The class a request asks for (`?class=learningprogram`); Course when it names none.
REQUEST_CLASS: ContextVar[str] = ContextVar("request_class", default="course")


#: Whether the request's viewer opted in to research catalogs (the `studio_research` cookie, `ResearchView`).
REQUEST_RESEARCH: ContextVar[bool] = ContextVar("request_research", default=False)
RESEARCH_COOKIE = "studio_research"


class ResearchView:
    """ASGI middleware: the `studio_research=1` cookie (set in the browser by the engineer's "Research catalogs" toggle)
    → REQUEST_RESEARCH, which every route that reads many catalogs asks (`Studio.catalogs_of_view`). Without it, the
    request never reads a research catalog."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        token = REQUEST_RESEARCH.set(_wants_research(scope))
        try:
            return await self.app(scope, receive, send)
        finally:
            REQUEST_RESEARCH.reset(token)


def _wants_research(scope) -> bool:
    for name, value in scope.get("headers", []):
        if name == b"cookie":
            pairs = (part.strip().partition("=") for part in value.decode("latin-1").split(";"))
            if any(k == RESEARCH_COOKIE and v == "1" for k, _, v in pairs):
                return True
    return False


class ClassParam:
    """ASGI middleware: a request's `class` query parameter → REQUEST_CLASS, for every route's `studio().ctx()`."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        asked = parse_qs(scope.get("query_string", b"").decode()).get("class") if scope["type"] == "http" else None
        if not asked:
            return await self.app(scope, receive, send)
        try:
            token = REQUEST_CLASS.set(classes.get(asked[0]).slug)
        except UserError as exc:
            return await JSONResponse({"detail": str(exc)}, status_code=422)(scope, receive, send)
        try:
            return await self.app(scope, receive, send)
        finally:
            REQUEST_CLASS.reset(token)


def studio(request: Request) -> Studio:
    return request.app.state.studio


def not_found(msg: str) -> HTTPException:
    return HTTPException(status_code=404, detail=msg)
