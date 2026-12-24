"""Azure Blob writer. Adapted from ceops/src/common/azure_storage_writer.py."""

from __future__ import annotations

import io
import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager, suppress
from threading import Lock
from typing import BinaryIO, cast

from common.azure_blob_client import blob_service_client
from common.storage_cache import AzureObjectCache


class AzureBlobUploadWriter(io.RawIOBase):
    def __init__(
        self,
        *,
        blob_client,
        content_type: str,
        chunk_size: int = 4 * 1024 * 1024,
    ) -> None:
        from azure.storage.blob import ContentSettings

        self.blob_client = blob_client
        self.content_type = content_type
        self.chunk_size = chunk_size
        self.buffer = bytearray()
        self.block_ids: list[str] = []
        self.block_number = 0
        self.closed_flag = False
        self._content_settings = ContentSettings

    def writable(self) -> bool:
        return True

    def write(self, b) -> int:
        if self.closed_flag:
            raise ValueError("I/O operation on closed writer")
        chunk = bytes(b)
        self.buffer.extend(chunk)
        while len(self.buffer) >= self.chunk_size:
            self._flush_chunk()
        return len(chunk)

    def _flush_chunk(self) -> None:
        chunk = bytes(self.buffer[: self.chunk_size])
        del self.buffer[: self.chunk_size]
        block_id = f"{self.block_number:08d}"
        self.block_number += 1
        self.blob_client.stage_block(block_id=block_id, data=chunk)
        self.block_ids.append(block_id)

    def close(self) -> None:
        if self.closed_flag:
            return
        try:
            if self.buffer:
                block_id = f"{self.block_number:08d}"
                self.blob_client.stage_block(
                    block_id=block_id,
                    data=bytes(self.buffer),
                )
                self.block_ids.append(block_id)
                self.buffer.clear()
            self.blob_client.commit_block_list(
                self.block_ids,
                content_settings=self._content_settings(
                    content_type=self.content_type
                ),
            )
        finally:
            self.closed_flag = True
            super().close()


class AzureBlobStorageWriter:
    def __init__(
        self,
        *,
        container_name: str,
        prefix_path: str,
        write_concurrency: int,
        connection_string: str,
    ) -> None:
        if not connection_string:
            raise ValueError("Azure storage connection string is required")

        self.container_name = container_name
        self.prefix_path = prefix_path
        self.write_concurrency = write_concurrency
        self.cache = AzureObjectCache(connection_string, container_name)
        self.blob_service_client = blob_service_client(
            connection_string, connections=write_concurrency
        )
        self.container_client = self.blob_service_client.get_container_client(
            container_name
        )
        self._container_ready = False
        self._container_lock = Lock()

    def _ensure_container(self) -> None:
        """Read-only stores never attempt a remote container creation."""
        from azure.core.exceptions import HttpResponseError, ResourceExistsError

        with self._container_lock:
            if self._container_ready:
                return
            with suppress(ResourceExistsError, HttpResponseError):
                self.container_client.create_container()
            self._container_ready = True

    def _blob_key(self, key: str) -> str:
        if self.prefix_path:
            return f"{self.prefix_path.rstrip('/')}/{key.lstrip('/')}"
        return key

    def upload_batch(
        self,
        *,
        key_contents: dict[str, bytes | str],
        content_type: str,
        errors: list[str],
    ) -> list[str]:
        from azure.core.exceptions import AzureError
        from azure.storage.blob import ContentSettings

        uploaded_keys: list[str] = []
        if key_contents:
            self._ensure_container()

        def upload_one(key: str, content: bytes | str) -> str:
            blob_key = self._blob_key(key)
            blob_client = self.container_client.get_blob_client(blob_key)
            self.cache.invalidate(blob_key)
            blob_client.upload_blob(
                content,
                overwrite=True,
                content_settings=ContentSettings(content_type=content_type),
            )
            self.cache.invalidate(blob_key)
            self.cache.put(
                blob_key,
                content.encode("utf-8")
                if isinstance(content, str)
                else content,
            )
            return blob_key

        with ThreadPoolExecutor(max_workers=self.write_concurrency) as executor:
            futures = {
                executor.submit(upload_one, key, content): key
                for key, content in key_contents.items()
            }
            for future in as_completed(futures):
                key = futures[future]
                try:
                    uploaded_keys.append(future.result())
                except (
                    AzureError,
                    OSError,
                    RuntimeError,
                    ValueError,
                    sqlite3.Error,
                ) as exc:
                    errors.append(f"{key}: {exc}")
        return uploaded_keys

    def upload_new(
        self,
        *,
        key: str,
        content: bytes | str,
        content_type: str,
    ) -> str:
        from azure.core.exceptions import ResourceExistsError
        from azure.storage.blob import ContentSettings

        self._ensure_container()
        blob_key = self._blob_key(key)
        blob_client = self.container_client.get_blob_client(blob_key)
        try:
            blob_client.upload_blob(
                content,
                overwrite=False,
                content_settings=ContentSettings(content_type=content_type),
            )
        except ResourceExistsError:
            raise FileExistsError(key) from None
        self.cache.invalidate(blob_key)
        self.cache.put(
            blob_key,
            content.encode("utf-8") if isinstance(content, str) else content,
        )
        return blob_key

    @contextmanager
    def open_binary_writer(
        self,
        *,
        key: str,
        content_type: str,
    ) -> Iterator[BinaryIO]:
        self._ensure_container()
        blob_key = self._blob_key(key)
        blob_client = self.container_client.get_blob_client(blob_key)
        self.cache.invalidate(blob_key)
        try:
            with AzureBlobUploadWriter(
                blob_client=blob_client,
                content_type=content_type,
            ) as writer:
                yield cast(BinaryIO, writer)
        finally:
            self.cache.invalidate(blob_key)

    def delete_batch(
        self,
        *,
        keys: list[str],
        errors: list[str],
    ) -> list[str]:
        from azure.core.exceptions import AzureError, ResourceNotFoundError

        deleted_keys: list[str] = []

        def delete_one(key: str) -> str:
            blob_key = self._blob_key(key)
            self.cache.invalidate(blob_key)
            with suppress(ResourceNotFoundError):
                self.container_client.delete_blob(blob_key)
            self.cache.invalidate(blob_key)
            return blob_key

        with ThreadPoolExecutor(max_workers=self.write_concurrency) as executor:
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
        if not self.prefix_path:
            return f"azure://{self.container_name}"
        return f"azure://{self.container_name}/{self.prefix_path}"
