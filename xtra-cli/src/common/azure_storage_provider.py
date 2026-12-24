"""Azure Blob reader. Adapted from ceops/src/common/azure_storage_provider.py."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import suppress

from common.azure_blob_client import blob_service_client
from common.models import DownloadedResource
from common.storage_cache import AzureObjectCache
from common.storage_configuration import AzureStorageConfiguration

logger = logging.getLogger(__name__)


class AzureBlobStorageProvider:
    def __init__(
        self,
        *,
        container_name: str,
        prefix_path: str,
        batch_size: int,
        read_concurrency: int,
        azure_configuration: AzureStorageConfiguration,
    ) -> None:
        self.container_name = container_name
        self.prefix_path = prefix_path
        self.batch_size = batch_size
        self.read_concurrency = read_concurrency
        self.cache = AzureObjectCache(
            azure_configuration.connection_string, container_name
        )
        self.service_client = blob_service_client(
            azure_configuration.connection_string,
            connections=read_concurrency,
        )
        self.container_client = self.service_client.get_container_client(
            self.container_name,
        )

    def iter_keys(
        self, *, name_starts_with: str | None = None
    ) -> Iterator[str]:
        """Blob names under `name_starts_with`, or under the whole prefix.

        The narrower prefix is handed to Azure rather than filtered in
        Python, so listing one run does not page through the container.
        """
        prefix = (
            self.prefix_path if name_starts_with is None else name_starts_with
        )
        for blob in self.container_client.list_blobs(name_starts_with=prefix):
            yield blob.name

    def iter_folders(self, *, under: str) -> Iterator[str]:
        """The names of the folders directly inside `under`.

        Tells Azure to cut each name at the first / after the starting folder and
        return each distinct piece once. Azure collapses all those files into one
        entry per subfolder.
        """
        start = f"{under.rstrip('/')}/"
        for item in self.container_client.walk_blobs(
            name_starts_with=start, delimiter="/"
        ):
            if item.name.endswith("/"):
                yield item.name[len(start) :].rstrip("/")

    def exists(self, key: str) -> bool:
        """Cache-first existence; only a cache miss needs a remote HEAD.

        A miss is not proof that the blob is absent, and a remote error
        still propagates rather than appearing as a missing page.
        """
        if self.cache.contains(key):
            return True
        return bool(self.container_client.get_blob_client(key).exists())

    def load_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[DownloadedResource]:
        from azure.core.exceptions import AzureError

        def download(key: str) -> tuple[DownloadedResource | None, bool]:
            try:
                content = self.cache.get(key)
                hit = content is not None
                if not hit:
                    blob = self.container_client.get_blob_client(key)
                    content = blob.download_blob().readall()
                    self.cache.put(key, content)
                return DownloadedResource(key=key, content=content), hit
            except (
                AzureError,
                OSError,
                RuntimeError,
                ValueError,
                sqlite3.Error,
            ) as exc:
                errors.append(f"{key}: {exc}")
                return None, False

        with ThreadPoolExecutor(max_workers=self.read_concurrency) as executor:
            results = list(executor.map(download, keys))
        found = [result for result, _ in results if result is not None]
        hits = sum(hit for _, hit in results)
        logger.debug(
            "AZURE READ cached=%s downloaded=%s failed=%s",
            hits,
            len(found) - hits,
            len(keys) - len(found),
        )
        return found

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
        from azure.core.exceptions import AzureError, ResourceNotFoundError

        deleted_keys: list[str] = []

        def delete_one(key: str) -> str:
            self.cache.invalidate(key)
            with suppress(ResourceNotFoundError):
                self.container_client.delete_blob(key)
            self.cache.invalidate(key)
            return key

        with ThreadPoolExecutor(max_workers=self.read_concurrency) as executor:
            futures = {executor.submit(delete_one, key): key for key in keys}
            for future in as_completed(futures):
                key = futures[future]
                try:
                    deleted_keys.append(future.result())
                except (
                    AzureError,
                    OSError,
                    RuntimeError,
                    ValueError,
                    sqlite3.Error,
                ) as exc:
                    errors.append(f"{key}: {exc}")
        return deleted_keys

    def describe_location(self) -> str:
        if self.prefix_path:
            return f"azure://{self.container_name}/{self.prefix_path}"
        return f"azure://{self.container_name}"
