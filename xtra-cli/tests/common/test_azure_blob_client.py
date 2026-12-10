from __future__ import annotations

import pytest

pytest.importorskip("azure.storage.blob")

from common.azure_blob_client import blob_service_client


def _transport(monkeypatch, connections: int):
    made = {}

    def from_connection_string(connection_string, **kwargs):
        made.update(kwargs)
        return object()

    monkeypatch.setattr(
        "azure.storage.blob.BlobServiceClient.from_connection_string",
        from_connection_string,
    )
    blob_service_client("UseDevelopmentStorage=true", connections=connections)
    return made["transport"]


def test_the_client_keeps_a_connection_for_each_thread(monkeypatch) -> None:
    transport = _transport(monkeypatch, 16)
    adapter = transport.session.get_adapter("https://x.blob.core.windows.net")
    assert adapter._pool_maxsize == 16


def test_the_client_never_keeps_fewer_than_requests_default(
    monkeypatch,
) -> None:
    transport = _transport(monkeypatch, 1)
    adapter = transport.session.get_adapter("https://x.blob.core.windows.net")
    assert adapter._pool_maxsize == 10


def test_requests_retries_nothing_so_the_pipeline_does(monkeypatch) -> None:
    adapter = _transport(monkeypatch, 16).session.get_adapter("https://x")
    assert adapter.max_retries.total is False
