from __future__ import annotations

from pathlib import Path

import pytest

from common.storage_uri import (
    join_storage_uri,
    normalize_storage_uri,
    object_uri,
    parse_azure_storage_uri,
    parse_file_storage_uri,
)


def test_parse_production_azure_uri() -> None:
    parsed = parse_azure_storage_uri(
        "azure://https://account.blob.core.windows.net/xtra/catalogs"
    )
    assert parsed.container_name == "xtra"
    assert parsed.prefix_path == "catalogs"


def test_parse_azurite_uri() -> None:
    parsed = parse_azure_storage_uri(
        "azure://http://127.0.0.1:10000/devstoreaccount1/xtra/catalogs"
    )
    assert parsed.container_name == "xtra"
    assert parsed.prefix_path == "catalogs"


def test_normalize_reads_a_portal_container_url_as_azure() -> None:
    """The container URL the Azure portal shows, as people paste it."""
    uri = normalize_storage_uri(
        "https://ceteststorage.blob.core.windows.net/xtra-cli-output"
    )
    assert uri == (
        "azure://https://ceteststorage.blob.core.windows.net/xtra-cli-output"
    )
    parsed = parse_azure_storage_uri(uri)
    assert parsed.container_name == "xtra-cli-output"
    assert parsed.prefix_path == ""


def test_normalize_keeps_the_prefix_path() -> None:
    parsed = parse_azure_storage_uri(
        normalize_storage_uri(
            "https://account.blob.core.windows.net/xtra/catalogs/"
        )
    )
    assert parsed.container_name == "xtra"
    assert parsed.prefix_path == "catalogs"


def test_normalize_leaves_every_other_uri_alone() -> None:
    for uri in (
        "azure://https://account.blob.core.windows.net/xtra",
        "azure://http://127.0.0.1:10000/devstoreaccount1/xtra",
        "https://example.edu/not-storage",
        "https://blob.core.windows.net.example.com/xtra",
        "file:///tmp/xtra",
        "./.cache",
        "",
    ):
        assert normalize_storage_uri(uri) == uri


def test_parse_file_uri(tmp_path) -> None:
    """The URI form keeps forward slashes, which Windows accepts as a path."""
    parsed = parse_file_storage_uri(tmp_path.as_uri())
    assert Path(parsed.local_path) == tmp_path


def test_join_storage_uri() -> None:
    assert (
        join_storage_uri("file:///tmp/xtra", "example", "2026-09-14T18:12:00Z")
        == "file:///tmp/xtra/example/2026-09-14T18:12:00Z"
    )


KEY = "c/r/pages/x.html"


@pytest.mark.parametrize(
    ("store_uri", "expected"),
    [
        (
            "azure://https://acct.blob.core.windows.net/data",
            "azure://https://acct.blob.core.windows.net/data/c/r/pages/x.html",
        ),
        (
            "https://acct.blob.core.windows.net/data/",
            "azure://https://acct.blob.core.windows.net/data/c/r/pages/x.html",
        ),
        (
            "azure://http://127.0.0.1:10000/devstoreaccount1/data",
            "azure://http://127.0.0.1:10000/devstoreaccount1/data/c/r/pages/x.html",
        ),
    ],
)
def test_an_object_uri_is_the_store_uri_the_cli_takes_plus_the_key(
    store_uri: str, expected: str
) -> None:
    assert object_uri(store_uri, KEY) == expected


def test_a_relative_store_is_written_as_an_absolute_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert object_uri("./crawls", KEY) == str(
        tmp_path.resolve() / "crawls" / KEY
    )


def test_file_store_object_uri_uses_the_native_absolute_path(tmp_path):
    assert object_uri(tmp_path.as_uri(), KEY) == str(tmp_path / KEY)
