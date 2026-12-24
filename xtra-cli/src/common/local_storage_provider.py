from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from common.models import DownloadedResource
from common.storage_cache import LocalCacheOverflow, is_path_length_error


class LocalStorageProvider:
    def __init__(
        self,
        *,
        root_path: str,
        batch_size: int,
        read_concurrency: int,
    ) -> None:
        requested_path = Path(root_path)
        self.single_file_name: str | None = None
        self.prefix_path = ""

        if requested_path.is_file():
            self.root_path = requested_path.parent
            self.single_file_name = requested_path.name
        else:
            self.root_path = requested_path
            self.root_path.mkdir(parents=True, exist_ok=True)

        self.overflow = LocalCacheOverflow(self.root_path)
        self.batch_size = batch_size
        self.read_concurrency = read_concurrency

    def iter_keys(
        self, *, name_starts_with: str | None = None
    ) -> Iterator[str]:
        prefix = (name_starts_with or "").lstrip("/")
        if self.single_file_name is not None:
            if self.single_file_name.startswith(prefix):
                yield self.single_file_name
            return
        # Only walk the directory containing the requested prefix, not
        # every crawl, discovery and extraction in the local store.
        directory, _, partial = prefix.rpartition("/")
        start = self.root_path / directory
        seen: set[str] = set()
        if start.is_dir():
            for dirpath, folders, filenames in os.walk(start):
                # The first level may include unrelated crawls or runs.
                if Path(dirpath) == start:
                    folders[:] = [
                        name for name in folders if name.startswith(partial)
                    ]
                rel = Path(dirpath).relative_to(self.root_path).as_posix()
                base = "" if rel == "." else rel + "/"
                for filename in filenames:
                    key = base + filename
                    if key.startswith(prefix):
                        seen.add(key)
                        yield key
        # Include overflow-only keys even if the physical folder is missing.
        for key in self.overflow.keys(prefix):
            if key not in seen:
                seen.add(key)
                yield key

    def iter_folders(self, *, under: str) -> Iterator[str]:
        if self.single_file_name is not None:
            return
        folder = self.root_path / under.strip("/")
        if not folder.is_dir():
            return
        for path in folder.iterdir():
            if path.is_dir():
                yield path.name

    def exists(self, key: str) -> bool:
        """True when the object is there. Missing is False; nothing else is.

        `Path.is_file` answers for a stored object without reading it, which
        is what the crawl needs on resume: one question per frontier URL.
        """
        try:
            if (self.root_path / key).is_file():
                return True
        except OSError as exc:
            if not is_path_length_error(exc):
                raise
        return self.overflow.exists(key)

    def load_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[DownloadedResource]:
        resources: list[DownloadedResource] = []
        for key in keys:
            try:
                try:
                    content = (self.root_path / key).read_bytes()
                except OSError:
                    content = self.overflow.get(key)
                    if content is None:
                        raise
                resources.append(DownloadedResource(key=key, content=content))
            except (OSError, ValueError, sqlite3.Error) as exc:
                errors.append(f"{key}: {exc}")
        return resources

    def load_binary_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[DownloadedResource]:
        return self.load_batch(keys=keys, errors=errors)

    def delete_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[str]:
        deleted_keys: list[str] = []
        for key in keys:
            try:
                self.overflow.delete_local(self.root_path / key, key)
                deleted_keys.append(key)
            except (OSError, ValueError, sqlite3.Error) as exc:
                errors.append(f"{key}: {exc}")
        return deleted_keys

    def describe_location(self) -> str:
        if self.single_file_name is not None:
            return str(self.root_path / self.single_file_name)
        return str(self.root_path)
