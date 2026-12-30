"""The review inbox (`inbox.py`; docs/qrspi/review-queue/03-spec.md):

- `GET  /inbox?to=sme&person=`: the role's items, newest first, each with its state for that person (unread, open,
  read) or the role's (answered, replied), and how many are still to review, by sender role;
- `POST /inbox/reads` `{items, kind: opened | read, person}`: that person opened items, or marked them read. With
  `{from, to}` instead of `items`: every item from that sender role still to review ("Mark all from AI as read").

A page gets the newest `inbox.SHOWN` items of each kind and `left_out`, how many more there are; the counts are of all.

Sending is a comment with `sent_to` through `POST /catalogs/{catalog}/annotations`, which appends the index line.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Request

from .. import inbox
from ..catalogs import info
from ..errors import UserError
from ..log import FRESH
from ..profiles import roles
from ..review import LOADER
from .state import studio

router = APIRouter(prefix="/api")


@router.get("/inbox")
def get_inbox(request: Request, to: str, person: str | None = None) -> dict:
    st = studio(request)
    try:
        box = inbox.inbox(st.root, to, person, _events_of(st, to), _roles(st.root))
    except UserError as e:
        raise HTTPException(422, str(e)) from None
    names = {c: _name(c) for c in {x["catalog"] for x in box["items"]}}
    box["items"] = [{**x, "catalog_name": names[x["catalog"]][0], "short": names[x["catalog"]][1]} for x in box["items"]]
    return box


def _events_of(st, to: str):
    """A catalog's log, for the answers in it. A catalog nobody of the recipient role labelled (the home table knows)
    has none, and its log isn't read: with an item in every catalog that was all of them, over a gigabyte."""
    def events_of(catalog: str, cls: str) -> list[dict]:
        return [] if st.home.none_by(to, catalog, cls) else LOADER.log(st.ctx(catalog, cls)).events(FRESH)
    return events_of


def _name(folder: str) -> tuple[str, str]:
    """The catalog's name and short slug, as its card shows them."""
    try:
        meta = info(folder)
        return meta.get("name") or folder, meta.get("short") or folder
    except Exception:  # noqa: BLE001 - a catalog the list doesn't know: its folder
        return folder, folder


@router.post("/inbox/reads")
def post_reads(request: Request, body: Annotated[dict, Body()]) -> dict:
    st, person = studio(request), (body.get("person") or "").strip()
    ids = body.get("items") or []
    if body.get("from") and body.get("to") and person:  # every item from that sender role still to review
        ids = inbox.still_to_review(st.root, body["to"], person, body["from"], _events_of(st, body["to"]), _roles(st.root))
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise HTTPException(422, "items is a list of item ids")
    try:
        n = inbox.mark(st.root, ids, person, body.get("kind") or "")
    except UserError as e:
        raise HTTPException(422, str(e)) from None
    return {"marked": n}


def _roles(root) -> dict[str, str]:
    try:
        return roles(root)
    except FileNotFoundError:
        return {}
