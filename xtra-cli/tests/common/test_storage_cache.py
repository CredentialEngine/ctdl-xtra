from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from common.azure_storage_provider import AzureBlobStorageProvider
from common.azure_storage_writer import AzureBlobStorageWriter
from common.storage_cache import (
    AzureObjectCache,
    mirror_path,
    refresh_storage_reads,
    storage_cache_dir,
    storage_cache_enabled,
)
from common.storage_configuration import AzureStorageConfiguration


class FakeContainer:
    def __init__(self):
        self.blobs = {
            "catalog/page.html": b"<html>course</html>",
            "catalog/page.md": b"# Course",
            "catalog/page.json": b"{}",
            "catalog/image.png": b"\x89PNG\x00\xff",
            "catalog/empty": b"",
        }
        self.downloads = []
        self.listings = []
        self.heads = []
        self.creates = 0

    def get_blob_client(self, key):
        def download():
            self.downloads.append(key)
            return SimpleNamespace(readall=lambda: self.blobs[key])

        def upload(content, *, overwrite, content_settings):
            self.blobs[key] = (
                content.encode() if isinstance(content, str) else content
            )

        def exists():
            self.heads.append(key)
            return key in self.blobs

        return SimpleNamespace(
            download_blob=download,
            upload_blob=upload,
            exists=exists,
        )

    def list_blobs(self, *, name_starts_with):
        self.listings.append(name_starts_with)
        return [
            SimpleNamespace(name=key)
            for key in self.blobs
            if key.startswith(name_starts_with)
        ]

    def delete_blob(self, key):
        self.blobs.pop(key, None)

    def create_container(self):
        self.creates += 1


@pytest.fixture
def remote(monkeypatch):
    monkeypatch.delenv("XTRA_STORAGE_CACHE", raising=False)
    container = FakeContainer()
    client = Mock(
        return_value=SimpleNamespace(get_container_client=lambda _: container)
    )
    monkeypatch.setattr(
        "common.azure_storage_provider.blob_service_client", client
    )
    monkeypatch.setattr(
        "common.azure_storage_writer.blob_service_client", client
    )
    # The SDK is optional. Use a narrowly scoped fake for the writer's
    # exception types and ContentSettings; no cloud account is needed.
    exceptions = ModuleType("azure.core.exceptions")
    for name in (
        "HttpResponseError",
        "ResourceExistsError",
        "ResourceNotFoundError",
    ):
        setattr(exceptions, name, type(name, (Exception,), {}))
    blob = ModuleType("azure.storage.blob")
    blob.ContentSettings = SimpleNamespace
    monkeypatch.setitem(sys.modules, "azure.core.exceptions", exceptions)
    monkeypatch.setitem(sys.modules, "azure.storage.blob", blob)
    return container


def provider(
    connection="AccountName=one;AccountKey=secret",
    container="pages",
    prefix="catalog",
):
    return AzureBlobStorageProvider(
        container_name=container,
        prefix_path=prefix,
        batch_size=100,
        read_concurrency=4,
        azure_configuration=AzureStorageConfiguration(
            connection_string=connection
        ),
    )


def writer():
    return AzureBlobStorageWriter(
        container_name="pages",
        prefix_path="catalog",
        write_concurrency=2,
        connection_string="AccountName=one;AccountKey=secret",
    )


def read(store, keys, *, binary=False):
    errors = []
    method = store.load_binary_batch if binary else store.load_batch
    rows = method(keys=keys, errors=errors)
    assert not errors
    return {r.key: r.content for r in rows}


def test_all_blob_types_cached_across_provider_instances(remote):
    keys = list(remote.blobs)
    assert storage_cache_enabled()
    assert read(provider(), keys) == remote.blobs
    assert len(remote.downloads) == len(keys)
    assert read(provider(prefix=""), keys, binary=True) == remote.blobs
    assert len(remote.downloads) == len(keys)
    assert len(
        [p for p in storage_cache_dir().rglob("*") if p.is_file()]
    ) == len(keys)


def test_cache_namespaces_isolate_accounts_and_containers(remote):
    key = "catalog/page.html"
    read(provider(), [key])
    read(provider(connection="AccountName=two;AccountKey=other"), [key])
    read(provider(container="different"), [key])
    assert len(remote.downloads) == 3
    assert all(
        "secret" not in str(path) for path in storage_cache_dir().rglob("*")
    )


def test_disabled_reads_bypass_existing_entries_and_do_not_save(
    remote, monkeypatch
):
    key = "catalog/page.html"
    read(provider(), [key])
    remote.blobs[key] = b"changed"
    monkeypatch.setenv("XTRA_STORAGE_CACHE", "0")
    assert not storage_cache_enabled()
    assert read(provider(), [key]) == {key: b"changed"}
    assert read(provider(), [key]) == {key: b"changed"}
    assert len(remote.downloads) == 3
    assert not provider().cache.path("catalog/page.md").exists()
    read(provider(), ["catalog/page.md"])
    assert not provider().cache.path("catalog/page.md").exists()


def test_refresh_bypasses_and_replaces_cached_bytes(remote):
    key = "catalog/page.html"
    read(provider(), [key])
    remote.blobs[key] = b"updated"
    with refresh_storage_reads():
        assert read(provider(), [key]) == {key: b"updated"}
    assert read(provider(), [key]) == {key: b"updated"}
    assert len(remote.downloads) == 2


def test_uploads_write_through_and_deletes_invalidate(remote):
    key = "catalog/page.html"
    read(provider(), [key])
    errors = []
    assert writer().upload_batch(
        key_contents={"page.html": "new"},
        content_type="text/html",
        errors=errors,
    ) == [key]
    assert not errors
    assert read(provider(), [key]) == {key: b"new"}
    assert len(remote.downloads) == 1
    new_key = writer().upload_new(
        key="new.json", content="{}", content_type="application/json"
    )
    assert read(provider(), [new_key]) == {new_key: b"{}"}
    assert len(remote.downloads) == 1
    assert writer().delete_batch(keys=["page.html"], errors=errors) == [key]
    assert not provider().cache.path(key).exists()
    assert not errors
    assert not provider().exists(key)
    assert provider().delete_batch(keys=[new_key], errors=errors) == [new_key]
    assert not provider().cache.path(new_key).exists()


def test_disabled_writes_invalidate_old_entries(remote, monkeypatch):
    key = "catalog/page.html"
    read(provider(), [key])
    monkeypatch.setenv("XTRA_STORAGE_CACHE", "off")
    errors = []
    writer().upload_batch(
        key_contents={"page.html": b"new"},
        content_type="text/html",
        errors=errors,
    )
    assert not errors
    assert not provider().cache.path(key).exists()
    monkeypatch.delenv("XTRA_STORAGE_CACHE")
    assert read(provider(), [key]) == {key: b"new"}
    assert len(remote.downloads) == 2


def test_missing_download_is_not_cached_and_listing_is_live(remote):
    store = provider()
    key = "catalog/created-later.json"
    errors = []
    assert store.load_batch(keys=[key], errors=errors) == []
    assert len(errors) == 1
    assert not store.cache.path(key).exists()
    assert key not in list(store.iter_keys())
    remote.blobs[key] = b"{}"
    assert key in list(store.iter_keys())
    assert store.exists(key)
    assert read(store, [key]) == {key: b"{}"}
    assert remote.downloads.count(key) == 2
    assert len(remote.listings) == 2


def test_failed_cache_publish_leaves_previous_complete_file(monkeypatch):
    cache = AzureObjectCache("AccountName=one", "container")
    cache.put("object", b"old")

    def fail(*args):
        raise OSError("interrupted")

    monkeypatch.setattr("common.storage_cache.os.replace", fail)
    cache.put("object", b"new")
    assert cache.get("object") == b"old"
    assert [p for p in cache.root.rglob("*") if p.is_file()] == [
        cache.path("object")
    ]


def test_default_cache_is_checkout_local(monkeypatch, tmp_path):
    from pathlib import Path

    from common.storage_cache import baseline_cache_dir, cache_root

    monkeypatch.delenv("XTRA_CACHE_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    checkout = Path(__file__).resolve().parents[2]
    repo = next(
        (
            root
            for root in (checkout, *checkout.parents)
            if (root / ".git").exists()
        ),
        checkout,
    )
    root = repo / ".cache"
    assert cache_root() == root
    assert storage_cache_dir() == root
    assert baseline_cache_dir() == root


def test_mirrored_path_and_rotated_credentials(remote):
    key = "catalog/page.html"
    first = provider()
    assert (
        first.cache.path(key)
        == storage_cache_dir() / "one/pages/catalog/page.html"
    )
    read(first, [key])
    read(provider(connection="AccountName=one;AccountKey=rotated"), [key])
    assert remote.downloads == [key]


@pytest.mark.parametrize(
    "key", ["../outside", "a/../b", "a:b", "a/CON", "a//b"]
)
def test_unsafe_blob_names_do_not_escape_cache(key):
    cache = AzureObjectCache("AccountName=one", "pages")
    with pytest.raises(ValueError):
        cache.path(key)
    cache.put(key, b"data")
    assert cache.get(key) is None


def test_long_blob_paths_persist_and_invalidate(remote):
    import sqlite3

    key = "catalog/" + "/".join(["long-directory-" * 8] * 5) + "/page.html"
    remote.blobs[key] = b"long"
    assert read(provider(), [key]) == {key: b"long"}
    assert read(provider(), [key]) == {key: b"long"}
    assert remote.downloads == [key]
    with sqlite3.connect(storage_cache_dir() / ".xtra-overflow.sqlite3") as db:
        assert (
            db.execute("SELECT azure_path FROM cache").fetchone()[0]
            == "one/pages/" + key
        )
    provider().cache.invalidate(key)
    assert provider().cache.get(key) is None


def test_long_component_and_distinct_keys():
    cache = AzureObjectCache("AccountName=one", "pages")
    for suffix in ("a", "b"):
        cache.put("x" * 300 + suffix, suffix.encode())
    for suffix in ("a", "b"):
        assert cache.get("x" * 300 + suffix) == suffix.encode()


def test_cache_does_not_resolve_missing_leaf_during_parallel_creation(
    tmp_path, monkeypatch
):
    root = tmp_path / "cache"
    root.mkdir()
    original_resolve = type(root).resolve

    def resolve(path, *args, **kwargs):
        if path.name == "image.png" and not path.exists():
            return tmp_path / "outside" / path.name
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(type(root), "resolve", resolve)
    assert mirror_path(root, "one/pages/catalog/image.png") == (
        root.resolve() / "one/pages/catalog/image.png"
    )


def test_cache_rejects_existing_link_outside_root(tmp_path):
    root = tmp_path / "cache"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlinks unavailable: {exc}")
    with pytest.raises(ValueError, match="Cache path escapes root"):
        mirror_path(root, "link/image.png")


def test_local_store_reads_overflow_blobs_without_azure():
    from common.object_store import open_store

    cache = AzureObjectCache("AccountName=one", "pages")
    key = "catalog/" + "x" * 300 + ".html"
    cache.put(key, b"original")
    local = open_store(str(cache.root))
    assert local.exists(key)
    assert local.list_keys("catalog") == [key]
    assert local.get_bytes(key) == b"original"
    local.put_text("catalog/normal.html", "normal")
    assert local.list_keys("catalog") == sorted([key, "catalog/normal.html"])
    local.delete([key])
    assert not local.exists(key)
    assert cache.get(key) is None


@pytest.mark.parametrize("component", ["provider", "writer"])
def test_local_overflow_delete_handles_windows_invalid_name(
    monkeypatch, component
):
    from common.object_store import open_store

    cache = AzureObjectCache("AccountName=one", "pages")
    key = "catalog/" + "x" * 300 + ".html"
    cache.put(key, b"original")
    local = open_store(str(cache.root))
    local.put_text("catalog/normal.html", "normal")

    unlink = Path.unlink

    def windows_unlink(path, *args, **kwargs):
        if path == cache.root / key:
            error = OSError("The filename syntax is incorrect")
            error.winerror = 123
            raise error
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", windows_unlink)
    errors = []
    storage = getattr(local, component)
    assert storage.delete_batch(keys=[key], errors=errors) == [key]
    assert errors == []
    assert cache.get(key) is None
    assert local.list_keys("catalog") == ["catalog/normal.html"]


def test_local_delete_does_not_hide_unrelated_invalid_name(monkeypatch):
    from common.object_store import open_store

    cache = AzureObjectCache("AccountName=one", "pages")
    local = open_store(str(cache.root))
    local.put_text("catalog/normal.html", "normal")

    def invalid_name(path, *args, **kwargs):
        error = OSError("The filename syntax is incorrect")
        error.winerror = 123
        raise error

    monkeypatch.setattr(Path, "unlink", invalid_name)
    with pytest.raises(RuntimeError, match="filename syntax is incorrect"):
        local.delete(["catalog/normal.html"])
    assert local.get_text("catalog/normal.html") == "normal"


def test_cached_existence_avoids_remote_requests(remote, monkeypatch):
    long_key = "catalog/" + "x" * 300 + ".html"
    remote.blobs[long_key] = b""
    keys = ["catalog/page.html", "catalog/empty", long_key]
    read(provider(), keys)
    for key in keys:
        assert provider().exists(key)
    assert remote.heads == []
    assert sorted(remote.downloads) == sorted(keys)

    assert not provider().exists("catalog/missing")
    assert remote.heads == ["catalog/missing"]
    with refresh_storage_reads():
        assert provider().exists(keys[0])
    monkeypatch.setenv("XTRA_STORAGE_CACHE", "0")
    assert provider().exists(keys[1])
    assert remote.heads == ["catalog/missing", keys[0], keys[1]]


def test_read_only_store_never_creates_container(remote):
    from common.object_store import open_store

    store = open_store(
        "azure://https://one.blob.core.windows.net/pages",
        azure_storage_connection_string="AccountName=one;AccountKey=secret",
    )
    key = "catalog/page.html"
    assert store.get_bytes(key) == remote.blobs[key]
    assert store.get_bytes(key) == remote.blobs[key]
    assert store.exists(key)
    assert remote.downloads == [key]
    assert remote.heads == []
    assert remote.creates == 0
    store.put_text("catalog/new.txt", "new")
    store.put_text("catalog/another.txt", "another")
    assert remote.creates == 1


def test_mirror_lookup_does_not_enumerate_directories(tmp_path, monkeypatch):
    root = tmp_path / "cache"
    page = root / "pages" / "Page.html"
    page.parent.mkdir(parents=True)
    page.write_bytes(b"page")

    def refuse(*args, **kwargs):
        pytest.fail("Cache lookup must not enumerate directories")

    monkeypatch.setattr(type(root), "iterdir", refuse)
    assert mirror_path(root, "pages/Page.html") == page
    assert mirror_path(root, "pages/new.html") == page.parent / "new.html"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows filename lookup")
def test_windows_cache_rejects_case_aliases(tmp_path):
    root = tmp_path / "cache"
    page = root / "pages" / "Page.html"
    page.parent.mkdir(parents=True)
    page.write_bytes(b"original")

    assert mirror_path(root, "pages/Page.html") == page
    for key in ("pages/page.html", "PAGES/Page.html"):
        with pytest.raises(ValueError, match="Case-sensitive Azure name"):
            mirror_path(root, key)
    assert page.read_bytes() == b"original"
