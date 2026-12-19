from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from common.keys import baseline_record_key
from implementations.score_baseline_cache import (
    load_cached_baseline,
    snapshot_path,
)
from implementations.score_extraction_match import ExtractionMatchError

URI = "azure://https://example.blob.core.windows.net/baselines/versions/v16/golden"
CATALOG = "catalog-example-edu"
RUN = "2026-10-18T21-05-00Z"
KEYS = [baseline_record_key(CATALOG, RUN, stem) for stem in ("a", "b")]


def remote_with_files() -> Mock:
    remote = Mock()
    remote.list_keys.return_value = KEYS + [KEYS[0].replace(".json", ".html")]
    remote.get_many.return_value = [b'{"fields": []}', b"invalid json"]
    return remote


def load(tmp_path: Path, opener: Mock, **kwargs):
    return load_cached_baseline(
        cache_dir=tmp_path,
        baseline_uri=kwargs.pop("baseline_uri", URI),
        catalog_id=CATALOG,
        run_id=kwargs.pop("run_id", RUN),
        open_remote=opener,
        **kwargs,
    )


def test_snapshot_reuses_bytes_and_never_opens_remote_on_hit(tmp_path):
    remote = remote_with_files()
    opener = Mock(return_value=remote)
    first = load(tmp_path, opener)
    assert first.list_keys(f"{CATALOG}/{RUN}") == KEYS
    assert first.get_json(KEYS[0]) == {"fields": []}
    with pytest.raises(ValueError):
        first.get_json(KEYS[1])
    remote.list_keys.assert_called_once_with(f"{CATALOG}/{RUN}")
    remote.get_many.assert_called_once_with(KEYS)
    offline = Mock(side_effect=AssertionError("must not open Azure"))
    second = load(tmp_path, offline)
    offline.assert_not_called()
    assert second.files == first.files
    with pytest.raises(FileNotFoundError):
        second.get_json("absent.json")


def test_tier_version_and_crawl_run_have_distinct_cache_paths(tmp_path):
    paths = {
        snapshot_path(tmp_path, uri, CATALOG, run)
        for uri in (
            URI,
            URI.replace("golden", "silver"),
            URI.replace("v16", "v17"),
        )
        for run in (RUN, "2026-10-19T00-00-00Z")
    }
    assert len(paths) == 6
    assert all(":" not in p.name for p in paths)


def test_download_failure_never_creates_snapshot(tmp_path):
    remote = remote_with_files()
    remote.get_many.side_effect = FileNotFoundError("download failed")
    with pytest.raises(FileNotFoundError):
        load(tmp_path, Mock(return_value=remote))
    assert not snapshot_path(tmp_path, URI, CATALOG, RUN).exists()


def test_refresh_replaces_only_after_success(tmp_path):
    remote = remote_with_files()
    opener = Mock(return_value=remote)
    first = load(tmp_path, opener)
    remote.get_many.side_effect = OSError("offline")
    with pytest.raises(OSError):
        load(tmp_path, opener, refresh=True)
    assert load(tmp_path, Mock(side_effect=AssertionError)).files == first.files
    remote.get_many.side_effect = None
    remote.get_many.return_value = [b'{"updated": true}', b"[]"]
    updated = load(tmp_path, opener, refresh=True)
    assert updated.get_json(KEYS[0]) == {"updated": True}
    assert (
        load(tmp_path, Mock(side_effect=AssertionError)).files == updated.files
    )


def test_corrupt_cache_reports_explicit_refresh(tmp_path):
    path = snapshot_path(tmp_path, URI, CATALOG, RUN)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"invalid archive")
    with pytest.raises(ExtractionMatchError, match="--refresh-baseline"):
        load(tmp_path, Mock(side_effect=AssertionError))


def test_no_baseline_files_does_not_cache_empty_snapshot(tmp_path):
    remote = remote_with_files()
    remote.list_keys.return_value = []
    with pytest.raises(ExtractionMatchError, match="no baseline files"):
        load(tmp_path, Mock(return_value=remote))
    assert not snapshot_path(tmp_path, URI, CATALOG, RUN).exists()
    remote.get_many.assert_not_called()


def test_disable_persistent_cache_reads_remote_and_does_not_replace_snapshot(
    tmp_path,
):
    remote = remote_with_files()
    opener = Mock(return_value=remote)
    original = load(tmp_path, opener)
    remote.get_many.return_value = [b'{"updated": true}', b"[]"]
    uncached = load(tmp_path, opener, persistent=False)
    assert uncached.get_json(KEYS[0]) == {"updated": True}
    assert (
        load(tmp_path, Mock(side_effect=AssertionError)).files == original.files
    )
    assert opener.call_count == 2


def test_disabled_cache_without_snapshot_keeps_only_memory(tmp_path):
    remote = remote_with_files()
    load(tmp_path, Mock(return_value=remote), persistent=False)
    assert not snapshot_path(tmp_path, URI, CATALOG, RUN).exists()


def test_snapshot_mirrors_azure_path(tmp_path):
    assert snapshot_path(tmp_path, URI, CATALOG, RUN) == (
        tmp_path
        / "example/baselines/versions/v16/golden"
        / CATALOG
        / RUN
        / ".xtra-baseline.zip"
    )


def test_long_baseline_path_reuses_snapshot(tmp_path):
    uri = URI + "/" + "/".join(["long-prefix-" * 10] * 5)
    first = load(
        tmp_path, Mock(return_value=remote_with_files()), baseline_uri=uri
    )
    second = load(
        tmp_path, Mock(side_effect=AssertionError("offline")), baseline_uri=uri
    )
    assert first.files == second.files
