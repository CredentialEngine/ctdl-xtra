"""Persistent, immutable snapshots of Azure scoring baseline JSON files.

Cache identity is the complete baseline URI and the original crawl prefix.
A snapshot is published atomically only after every listed JSON is read.
Matching sees the original bytes, including malformed JSON, and the same
relative keys as the remote store. No Azure connection is needed on a hit.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from common.keys import baseline_run_prefix
from common.object_store import ObjectStore
from common.storage_cache import CachePathTooLong, mirror_path, overflow
from common.storage_uri import parse_azure_storage_uri
from implementations.score_extraction_match import (
    ExtractionMatchError,
    _baseline_stems,
)

logger = logging.getLogger(__name__)
DOWNLOAD_BATCH_SIZE = 100


@dataclass
class CachedBaseline:
    """Read-only in-memory view of the original baseline JSON files."""

    uri: str
    files: dict[str, bytes]

    def list_keys(self, under: str = "") -> list[str]:
        prefix = under.strip("/")
        return sorted(
            key
            for key in self.files
            if not prefix or key == prefix or key.startswith(prefix + "/")
        )

    def get_json(self, key: str) -> object:
        try:
            content = self.files[key]
        except KeyError as exc:
            raise FileNotFoundError(key) from exc
        return json.loads(content.decode("utf-8"))

    def describe_location(self) -> str:
        return self.uri


def snapshot_key(baseline_uri: str, catalog_id: str, run_id: str) -> str:
    parsed = parse_azure_storage_uri(baseline_uri)
    url = urlparse(baseline_uri[len("azure://") :])
    host = url.hostname or ""
    account = (
        url.path.split("/")[1]
        if host in {"localhost", "127.0.0.1", "::1"}
        else host.split(".")[0]
    )
    parts = [account, parsed.container_name]
    if parsed.prefix_path:
        parts.append(parsed.prefix_path)
    return "/".join(
        [*parts, baseline_run_prefix(catalog_id, run_id), ".xtra-baseline.zip"]
    )


def snapshot_path(
    cache_dir: Path, baseline_uri: str, catalog_id: str, run_id: str
) -> Path:
    return mirror_path(
        cache_dir, snapshot_key(baseline_uri, catalog_id, run_id)
    )


def load_cached_baseline(
    *,
    cache_dir: Path,
    baseline_uri: str,
    catalog_id: str,
    run_id: str,
    open_remote: Callable[[], ObjectStore],
    refresh: bool = False,
    persistent: bool = True,
) -> CachedBaseline:
    """Download all baseline JSON for this crawl once; reuse until refreshed."""
    key = snapshot_key(baseline_uri, catalog_id, run_id)
    path = None
    cached = None
    if persistent:
        try:
            path = snapshot_path(cache_dir, baseline_uri, catalog_id, run_id)
        except CachePathTooLong:
            if not refresh:
                try:
                    cached = overflow(cache_dir, key, "baseline", "get")
                except (OSError, ValueError, sqlite3.Error) as exc:
                    logger.warning(
                        "Cannot read baseline overflow cache: %s", exc
                    )
    location = (
        path
        if path is not None
        else f"{cache_dir / '.xtra-overflow.sqlite3'}::{key}"
    )
    if (
        persistent
        and not refresh
        and (cached is not None or (path is not None and path.is_file()))
    ):
        try:
            with ZipFile(
                BytesIO(cached) if cached is not None else path
            ) as archive:
                files = {key: archive.read(key) for key in archive.namelist()}
            if not files:
                raise BadZipFile("empty baseline snapshot")
        except (OSError, BadZipFile, RuntimeError, ValueError) as exc:
            raise ExtractionMatchError(
                f"cannot read baseline cache {location}: {exc}. "
                "Run again with --refresh-baseline to rebuild it."
            ) from exc
        logger.info(
            "Baseline cache hit: %d JSON files at %s", len(files), location
        )
        return CachedBaseline(baseline_uri, files)

    remote = open_remote()
    keys = sorted(_baseline_stems(remote, catalog_id, run_id).values())
    if not keys:
        raise ExtractionMatchError(
            f"no baseline files for {catalog_id} {run_id} in "
            f"{remote.describe_location()}"
        )
    logger.info(
        "Loading %d baseline JSON files%s",
        len(keys),
        f" into {location}"
        if persistent
        else " into memory (disk cache disabled)",
    )
    files = {}
    for start in range(0, len(keys), DOWNLOAD_BATCH_SIZE):
        batch = keys[start : start + DOWNLOAD_BATCH_SIZE]
        files.update(zip(batch, remote.get_many(batch), strict=True))
    if not persistent:
        return CachedBaseline(baseline_uri, files)
    if path is None:
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            for member, content in files.items():
                archive.writestr(member, content)
        try:
            overflow(cache_dir, key, "baseline", "put", buffer.getvalue())
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.warning("Cannot save baseline overflow cache: %s", exc)
        return CachedBaseline(baseline_uri, files)
    path.parent.mkdir(parents=True, exist_ok=True)
    # A failed download or interrupted write must never look like a complete
    # cache hit. A refresh leaves the previous snapshot intact on failure.
    with tempfile.NamedTemporaryFile(
        dir=path.parent, suffix=".tmp", delete=False
    ) as temporary:
        temporary_path = Path(temporary.name)
    try:
        with ZipFile(temporary_path, "w", compression=ZIP_DEFLATED) as archive:
            for key, content in files.items():
                archive.writestr(key, content)
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
    logger.info("Baseline cached: %d JSON files at %s", len(files), path)
    return CachedBaseline(baseline_uri, files)
