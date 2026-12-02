from __future__ import annotations

from collections.abc import Iterator
from typing import Protocol

from common.models import DownloadedResource


class StorageProvider(Protocol):
    def iter_keys(
        self, *, name_starts_with: str | None = None
    ) -> Iterator[str]: ...

    def iter_folders(self, *, under: str) -> Iterator[str]: ...

    def exists(self, key: str) -> bool: ...

    def load_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[DownloadedResource]: ...

    def load_binary_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[DownloadedResource]: ...

    def delete_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[str]: ...

    def describe_location(self) -> str: ...
