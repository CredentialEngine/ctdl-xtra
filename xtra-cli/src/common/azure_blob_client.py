"""The Blob service client a store reads and writes through."""

from __future__ import annotations

from typing import Any


def blob_service_client(connection_string: str, *, connections: int) -> Any:
    """A client that keeps a connection open for each of `connections`
    threads.

    azure-core's own session keeps requests' default of 10, so a store with
    more threads than that drops a connection after every request past the
    tenth and opens a new one for the next ("Connection pool is full").
    The session is otherwise set up as azure-core sets up its own: requests
    retries nothing, because the client's pipeline does the retrying.
    """
    import requests
    from azure.core.pipeline.transport import RequestsTransport
    from azure.storage.blob import BlobServiceClient
    from requests.adapters import DEFAULT_POOLSIZE, HTTPAdapter
    from urllib3.util.retry import Retry

    adapter = HTTPAdapter(
        pool_maxsize=max(connections, DEFAULT_POOLSIZE),
        max_retries=Retry(total=False, redirect=False, raise_on_status=False),
    )
    session = requests.Session()
    for scheme in ("http://", "https://"):
        session.mount(scheme, adapter)
    return BlobServiceClient.from_connection_string(
        connection_string,
        transport=RequestsTransport(session=session, session_owner=True),
    )
