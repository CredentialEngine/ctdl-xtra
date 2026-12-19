"""UTC event timestamps, filesystem-safe run IDs, and durations."""

from __future__ import annotations

import re
from datetime import datetime, timezone

ISO8601_UTC = "%Y-%m-%dT%H:%M:%SZ"
RUN_ID_UTC = "%Y-%m-%dT%H-%M-%SZ"
_ISO8601_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_PATH_SAFE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})Z$")


def utc_timestamp(moment: datetime | None = None) -> str:
    """Return UTC time as yyyy-MM-ddTHH:mm:ssZ."""
    value = moment or datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.replace(microsecond=0).strftime(ISO8601_UTC)


def is_iso8601_utc(value: str) -> bool:
    """True for the colon form and for the hyphen form used in paths."""
    return bool(_ISO8601_RE.match(value) or _PATH_SAFE_RE.match(value))


def run_id_for_path(run_id: str) -> str:
    """Canonical run ID for paths, JSON reports, and CLI output on every OS.

    Accept legacy colon-form input, but never emit it as a run ID.
    Event timestamps remain standard ISO 8601 and use utc_timestamp().
    """
    return run_id.replace(":", "-")


def new_run_id(moment: datetime | None = None) -> str:
    """Create a filesystem-safe UTC run ID, not an event timestamp."""
    return run_id_for_path(utc_timestamp(moment))


def format_duration(seconds: float) -> str:
    """Seconds as HH:MM:SS, the elapsed and eta of a progress line."""
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"
