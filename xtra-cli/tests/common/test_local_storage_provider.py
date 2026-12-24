from __future__ import annotations

import os
import sqlite3

from common.local_storage_provider import LocalStorageProvider


def test_iter_load_and_delete(tmp_path) -> None:
    root = tmp_path / "cache"
    nested = root / "example" / "run"
    nested.mkdir(parents=True)
    (nested / "slots.json").write_text("{}", encoding="utf-8")
    provider = LocalStorageProvider(
        root_path=str(root), batch_size=10, read_concurrency=1
    )
    keys = list(provider.iter_keys())
    assert keys == ["example/run/slots.json"]
    errors: list[str] = []
    rows = provider.load_batch(keys=["example/run/slots.json"], errors=errors)
    assert not errors
    assert rows[0].content == b"{}"
    binary = provider.load_binary_batch(
        keys=["example/run/slots.json"], errors=errors
    )
    assert binary[0].content == b"{}"
    deleted = provider.delete_batch(
        keys=["example/run/slots.json"], errors=errors
    )
    assert deleted == ["example/run/slots.json"]
    assert not (nested / "slots.json").exists()
    assert "cache" in provider.describe_location()


def test_missing_key_records_error(tmp_path) -> None:
    provider = LocalStorageProvider(
        root_path=str(tmp_path), batch_size=10, read_concurrency=1
    )
    errors: list[str] = []
    rows = provider.load_batch(keys=["nope.json"], errors=errors)
    assert rows == []
    assert errors


def test_single_file_root(tmp_path) -> None:
    path = tmp_path / "one.json"
    path.write_text("[]", encoding="utf-8")
    provider = LocalStorageProvider(
        root_path=str(path), batch_size=10, read_concurrency=1
    )
    assert list(provider.iter_keys()) == ["one.json"]
    assert str(path) in provider.describe_location()


def test_iter_keys_can_be_narrowed_to_one_prefix(tmp_path) -> None:
    root = tmp_path / "cache"
    for rel in ("a/run/one.json", "a/run/two.json", "b/run/three.json"):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    provider = LocalStorageProvider(
        root_path=str(root), batch_size=10, read_concurrency=1
    )
    assert sorted(provider.iter_keys(name_starts_with="a/run")) == [
        "a/run/one.json",
        "a/run/two.json",
    ]


def test_iter_keys_walks_only_the_prefix_folder(tmp_path, monkeypatch) -> None:
    root = tmp_path / "cache"
    for rel in (
        "a/run/one.json",
        "a/runs/two.json",
        "a/unrelated/three.json",
        "b/run/four.json",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
    provider = LocalStorageProvider(
        root_path=str(root), batch_size=10, read_concurrency=1
    )
    walked: list[str] = []
    visited: list[str] = []
    real_walk = os.walk

    def walk(top, *args, **kwargs):
        walked.append(str(top))
        for entry in real_walk(top, *args, **kwargs):
            visited.append(str(entry[0]))
            yield entry

    monkeypatch.setattr(os, "walk", walk)
    assert sorted(provider.iter_keys(name_starts_with="a/run")) == [
        "a/run/one.json",
        "a/runs/two.json",
    ]
    assert walked == [str(root / "a")]
    assert set(visited) == {
        str(root / "a"),
        str(root / "a" / "run"),
        str(root / "a" / "runs"),
    }
    assert list(provider.iter_keys(name_starts_with="c/run")) == []


def test_exists_is_true_only_for_a_stored_file(tmp_path) -> None:
    root = tmp_path / "cache"
    (root / "a" / "run").mkdir(parents=True)
    (root / "a" / "run" / "one.json").write_text("{}", encoding="utf-8")
    provider = LocalStorageProvider(
        root_path=str(root), batch_size=10, read_concurrency=1
    )
    assert provider.exists("a/run/one.json")
    assert not provider.exists("a/run/missing.json")
    # A folder is not a stored object.
    assert not provider.exists("a/run")


def test_delete_batch_records_expected_failures_and_continues(
    tmp_path, monkeypatch
) -> None:
    storage = LocalStorageProvider(
        root_path=str(tmp_path), batch_size=10, read_concurrency=1
    )
    path = tmp_path / "good.json"
    path.write_text("{}", encoding="utf-8")
    original = storage.overflow.delete_local

    def delete(path, key):
        if key == "locked.json":
            raise PermissionError("access denied")
        if key == "overflow.json":
            raise sqlite3.OperationalError("database is locked")
        if key == "invalid.json":
            raise ValueError("invalid path")
        original(path, key)

    monkeypatch.setattr(storage.overflow, "delete_local", delete)
    errors: list[str] = []
    assert storage.delete_batch(
        keys=["locked.json", "overflow.json", "invalid.json", "good.json"],
        errors=errors,
    ) == ["good.json"]
    assert not path.exists()
    assert set(errors) == {
        "locked.json: access denied",
        "overflow.json: database is locked",
        "invalid.json: invalid path",
    }
