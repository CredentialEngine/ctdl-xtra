from __future__ import annotations

import os
from datetime import datetime, timezone

import pytest

from common.clock import (
    format_duration,
    is_iso8601_utc,
    new_run_id,
    run_id_for_path,
    utc_timestamp,
)
from common.keys import run_prefix

COLON = "2026-09-17T14:20:01Z"
HYPHEN = "2026-09-17T14-20-01Z"


def test_utc_timestamp_is_iso8601_with_z() -> None:
    stamp = utc_timestamp(datetime(2026, 9, 14, 18, 12, 0, tzinfo=timezone.utc))
    assert stamp == "2026-09-14T18:12:00Z"
    assert is_iso8601_utc(stamp)


def test_utc_timestamp_now_matches_pattern() -> None:
    stamp = utc_timestamp()
    assert is_iso8601_utc(stamp)
    assert "T" in stamp
    assert stamp.endswith("Z")


def test_both_run_id_forms_are_accepted() -> None:
    assert is_iso8601_utc(COLON)
    assert is_iso8601_utc(HYPHEN)
    assert not is_iso8601_utc("2026-09-17")


@pytest.mark.parametrize("os_name", ["posix", "nt"])
@pytest.mark.parametrize("typed", [COLON, HYPHEN])
def test_the_run_folder_is_the_same_on_every_operating_system(
    monkeypatch, os_name: str, typed: str
) -> None:
    """Colons used to survive on POSIX, so Azure and Windows disagreed.

    Nothing below touches pathlib, so patching os.name is safe here.
    """
    monkeypatch.setattr(os, "name", os_name)
    assert run_id_for_path(typed) == HYPHEN
    assert run_prefix("catalog-example-edu", typed) == (
        f"catalog-example-edu/{HYPHEN}"
    )


def test_run_ids_are_hyphenated_whichever_form_was_typed() -> None:
    assert run_id_for_path(HYPHEN) == HYPHEN
    assert run_id_for_path(COLON) == HYPHEN
    assert run_id_for_path("not-a-run-id") == "not-a-run-id"
    assert run_id_for_path(COLON + "__chrome__md") == HYPHEN + "__chrome__md"


def test_new_run_id_is_safe_but_event_timestamp_is_iso8601() -> None:
    moment = datetime(2026, 9, 17, 14, 20, 1, tzinfo=timezone.utc)
    assert new_run_id(moment) == HYPHEN
    assert utc_timestamp(moment) == COLON


def test_a_duration_reads_as_hours_minutes_and_seconds() -> None:
    assert format_duration(0) == "00:00:00"
    assert format_duration(59.9) == "00:00:59"
    assert format_duration(21670) == "06:01:10"
    assert format_duration(-5) == "00:00:00"
