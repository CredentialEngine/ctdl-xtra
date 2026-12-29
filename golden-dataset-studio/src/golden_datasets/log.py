"""The append-only annotation log, `<catalog>/golden-dataset-studio/annotations.jsonl` (spec §4.1, §4.3).

People only ever append to it; nothing in it is edited. An edit is a new event whose `supersedes` names the old one.
Two optional fields pass through untouched (Evals spec §4.2, §4.3): `author_role` (`sme` | `engineer`: the author's
role when they wrote it; `ai` for Claude's comments from a run, which also carry `run_id` and `ruleset_version`,
one-rule-runs spec §2.1) and `compared_with` (what a note on a diff was compared with). A comment may carry `anchor`
{css_path, char_start, char_end, text}: the text on the page it is about (sme-fixes §1), and `sent_to`
(`sme` | `engineer`): the comment sends its row to that role's review inbox (inbox.py).
Readers keep the byte offset they have read up to and fetch only what was appended since (spec §10).
"""

from __future__ import annotations

import json
import threading
import time
import uuid

from .storage import Root

#: How long the home page trusts a log it just read (seconds); a verdict from another process shows up this much later.
FRESH = 2.0

#: `reset` (phase1-followups spec §4): a rule's reviews in this catalog go back to "not reviewed" and its approval ends.
EVENT_TYPES = {"verdict", "comment", "approve", "reopen", "reset"}
VERDICTS = {"correct", "wrong", "missing", "question"}
TARGET_KINDS = {"match", "occurrence", "page", "rule", "ruleset"}
#: What a comment on a whole rule or on the ruleset is about (Rules tab sidebar).
TOPICS = {"new-rule", "approach", "question-rule", "other"}
AUTHOR_ROLES = {"sme", "engineer", "ai"}
#: A comment that sends its row to a role's review inbox (inbox.py): `sme` or `engineer`.
SENT_TO = {"sme", "engineer"}
#: Why a value is wrong, flagged after ✕ (sme-fixes §6): `not_on_page` = the page doesn't state this property anywhere.
REASONS = {"not_on_page"}
#: A piece of a reviewer's expected answer (`expected.segments[].polarity`, sme-fixes §1): `in` the answer, or `out` of
#: it (text the rule's value has but shouldn't). Missing = `in`, so events written before polarity read the same.
POLARITIES = {"in", "out"}
#: The first profiles were first names only (and misspelled Nicolas): events they wrote keep those names as `author`,
#: so whoever reads an author by person (profiles, "Annotated by") maps them to the full names.
FULL_NAMES = {"Jared": "Jared Diener", "Cadence": "Cadence Calixto", "Nicholas": "Nicolas Soto",
              "Rohit": "Rohit Joy", "Eric": "Eric Riddoch", "Seth": "Seth Alt"}


class AnnotationLog:
    """One catalog's log. `events()` returns every event, reading only the bytes appended since the last call."""

    def __init__(self, root: Root, path: str):
        self.root, self.path = root, path
        self._offset = 0
        self._partial = b""
        self._events: list[dict] = []
        self._read_at = float("-inf")  # when storage was last read (time.monotonic)
        self._lock = threading.Lock()

    def events(self, max_age: float = 0.0) -> list[dict]:
        self.refresh(max_age)
        return list(self._events)

    def refresh(self, max_age: float = 0.0) -> int:
        """Read what was appended since the last read. Returns how many new events arrived. Within `max_age` seconds
        of the last read (and with nothing appended here since) storage is not asked again: the home page reads one
        log twice in one request, and a verdict from another process shows up that much later."""
        with self._lock:
            if time.monotonic() - self._read_at < max_age:
                return 0
            self._read_at = time.monotonic()
            data = self.root.read_from(self.path, self._offset)
            if not data:
                return 0
            self._offset += len(data)
            buf = self._partial + data
            lines = buf.split(b"\n")
            self._partial = lines.pop()  # an incomplete last line waits for the next read
            new = [_parse(line) for line in lines if line.strip()]
            self._events.extend(new)
            return len(new)

    @property
    def offset(self) -> int:
        return self._offset

    def append(self, event: dict) -> dict:
        validate(event)
        self.root.append(self.path, (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8"))
        self._read_at = float("-inf")
        return event

    def append_many(self, events: list[dict]) -> None:
        for e in events:
            validate(e)
        if events:
            data = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events).encode("utf-8")
            self.root.append(self.path, data)
            self._read_at = float("-inf")


def _parse(line: bytes) -> dict:
    """An event; `NaN` (a blank pandas cell, written by a script) is null: readers expect text or nothing."""
    return json.loads(line, parse_constant=lambda _: None)


def validate(event: dict) -> None:
    """Raise ValueError at the first thing wrong with an event, in this order."""
    check_type(event)
    target = event.get("target") or {}
    check_target(event, target)
    check_topic(event)
    check_missing(event, target)
    check_author_role(event)
    check_answer(event)
    check_comment_extras(event)
    for key in ("annotation_id", "at", "author"):
        if not event.get(key):
            raise ValueError(f"event needs {key}")


def check_type(event: dict) -> None:
    if event.get("type") not in EVENT_TYPES:
        raise ValueError(f"event type must be one of {sorted(EVENT_TYPES)}")
    if event["type"] == "verdict" and event.get("verdict") not in VERDICTS:
        raise ValueError(f"verdict must be one of {sorted(VERDICTS)}")
    if event["type"] != "verdict" and event.get("verdict") is not None:
        raise ValueError("only verdict events carry a verdict")


def check_target(event: dict, target: dict) -> None:
    if target.get("kind") not in TARGET_KINDS:
        raise ValueError(f"target.kind must be one of {sorted(TARGET_KINDS)}")
    if target["kind"] == "ruleset" and event["type"] != "comment":
        raise ValueError("only comments target the ruleset")
    if event["type"] == "reset" and (target["kind"] != "rule" or not (event.get("note") or "").strip()):
        raise ValueError("a reset targets a rule and says why (note)")


def check_topic(event: dict) -> None:
    if event.get("topic") is not None and (event["type"] != "comment" or event["topic"] not in TOPICS):
        raise ValueError(f"topic is for comments, one of {sorted(TOPICS)}")


def check_missing(event: dict, target: dict) -> None:
    if event["type"] == "verdict" and event["verdict"] == "missing" and target["kind"] not in ("occurrence", "page") \
            and not (target["kind"] == "match" and target.get("item")):
        raise ValueError("'missing' applies only to record locators (occurrence), page rules (page) and a list's "
                         "items (match, item)")


def check_author_role(event: dict) -> None:
    if event.get("author_role") is not None and event["author_role"] not in AUTHOR_ROLES:
        raise ValueError(f"author_role must be one of {sorted(AUTHOR_ROLES)}")


def check_answer(event: dict) -> None:
    if event.get("reasons") is not None and (event.get("verdict") != "wrong" or not isinstance(event["reasons"], list)
                                             or not set(event["reasons"]) <= REASONS):
        raise ValueError(f"reasons go on a wrong verdict, a list of {sorted(REASONS)}")
    for seg in (event.get("expected") or {}).get("segments") or []:
        if seg.get("polarity", "in") not in POLARITIES:
            raise ValueError(f"a segment's polarity must be one of {sorted(POLARITIES)}")


def check_comment_extras(event: dict) -> None:
    anchor = event.get("anchor")
    if anchor is not None and (event["type"] != "comment" or not isinstance(anchor, dict) or not anchor.get("css_path")):
        raise ValueError("anchor is for comments: {css_path, char_start, char_end, text}")
    if event.get("sent_to") is not None and (event["type"] != "comment" or event["sent_to"] not in SENT_TO
                                             or not (event.get("note") or "").strip()):
        raise ValueError(f"sent_to is for a comment with a note, one of {sorted(SENT_TO)}")
    if event.get("compared_with") is not None and not isinstance(event["compared_with"], dict):
        raise ValueError("compared_with must be an object")


def new_id(prefix: str = "an") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"
