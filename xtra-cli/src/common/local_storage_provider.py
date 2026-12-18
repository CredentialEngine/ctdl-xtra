from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from common.models import DownloadedResource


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
        # Walk only the prefix's folder, not the whole root: a root such as
        # Downloads can hold far more files than the prefix names.
        folder = prefix.rpartition("/")[0]
        start = self.root_path / folder if folder else self.root_path
        if not start.is_dir():
            return
        for dirpath, _, filenames in os.walk(start):
            rel = os.path.relpath(dirpath, self.root_path).replace("\\", "/")
            base = "" if rel == "." else rel + "/"
            for filename in filenames:
                key = base + filename
                if key.startswith(prefix):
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
        return (self.root_path / key).is_file()

    def load_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[DownloadedResource]:
        resources: list[DownloadedResource] = []
        for key in keys:
            try:
                resources.append(
                    DownloadedResource(
                        key=key,
                        content=(self.root_path / key).read_bytes(),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - one key's failure is recorded, not raised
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
                (self.root_path / key).unlink(missing_ok=True)
                deleted_keys.append(key)
            except Exception as exc:  # noqa: BLE001 - one key's failure is recorded, not raised
                errors.append(f"{key}: {exc}")
        return deleted_keys

    def describe_location(self) -> str:
        if self.single_file_name is not None:
            return str(self.root_path / self.single_file_name)
        return str(self.root_path)
