"""Copy-on-write Azure for local testing: reads come from Azure, every write lands in a local folder instead.

`install(folder)` patches `AzureRoot` so a Studio (and any script in the same folder) can start, note and cancel runs
against real catalog data without writing a byte to the shared containers. Deletes are remembered as tombstones.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from golden_datasets import storage
from golden_datasets.storage import AzureRoot, ConflictError, LocalRoot

_orig = {m: getattr(AzureRoot, m) for m in ("read_bytes", "stat", "read_from", "list", "list_first", "list_dirs",
                                            "sizes", "local_path", "write_bytes", "write_file", "append", "delete")}
_guard = threading.Lock()


def install(folder: str | Path) -> None:
    base = Path(folder).resolve()

    def ov(self) -> LocalRoot:
        if not hasattr(self, "_ov"):
            self._ov = LocalRoot(base / self.container_name / (self.prefix or "_"))
            self._tomb = self._ov.base / ".tombstones.json"
        return self._ov

    def dead(self, path: str) -> bool:
        ov(self)
        return self._tomb.exists() and path in json.loads(self._tomb.read_text())

    def bury(self, path: str, on: bool) -> None:
        ov(self)
        with _guard:
            t = set(json.loads(self._tomb.read_text())) if self._tomb.exists() else set()
            (t.add if on else t.discard)(path)
            self._tomb.parent.mkdir(parents=True, exist_ok=True)
            self._tomb.write_text(json.dumps(sorted(t)))

    def mine(self, path: str) -> bool:
        return ov(self).stat(path) is not None

    def read_bytes(self, path):
        if mine(self, path):
            return ov(self).read_bytes(path)
        if dead(self, path):
            raise FileNotFoundError(path)
        return _orig["read_bytes"](self, path)

    def stat(self, path):
        if mine(self, path):
            return ov(self).stat(path)
        return None if dead(self, path) else _orig["stat"](self, path)

    def read_from(self, path, offset):
        if mine(self, path):
            return ov(self).read_from(path, offset)
        return b"" if dead(self, path) else _orig["read_from"](self, path, offset)

    def merged(self, prefix, theirs):
        return sorted(p for p in set(theirs) | set(ov(self).list(prefix)) if not dead(self, p))

    def list_(self, prefix):
        return merged(self, prefix, _orig["list"](self, prefix))

    def list_first(self, prefix, n):
        return merged(self, prefix, _orig["list_first"](self, prefix, n))[:n]

    def list_dirs(self, prefix):
        return sorted(set(_orig["list_dirs"](self, prefix)) | set(ov(self).list_dirs(prefix)))

    def sizes(self, prefix):
        out = {p: s for p, s in _orig["sizes"](self, prefix).items() if not dead(self, p)}
        out.update({p: ov(self).stat(p).size for p in ov(self).list(prefix)})
        return out

    def local_path(self, path, mutable=False):
        return ov(self).local_path(path) if mine(self, path) else _orig["local_path"](self, path, mutable)

    def write_bytes(self, path, data, *, if_match=None, if_none_match=False):
        if not mine(self, path):  # the first write: check the condition against Azure, then own the file
            theirs = None if dead(self, path) else _orig["stat"](self, path)
            if if_none_match and theirs is not None:
                raise ConflictError(f"{path} already exists")
            if if_match is not None and (theirs is None or theirs.etag != if_match):
                raise ConflictError(f"{path} changed since it was read")
            if_match = None
        bury(self, path, False)
        return ov(self).write_bytes(path, data, if_match=if_match, if_none_match=if_none_match and not mine(self, path))

    def write_file(self, path, local, *, if_none_match=False):
        return write_bytes(self, path, Path(local).read_bytes(), if_none_match=if_none_match)

    def append(self, path, data):
        if not mine(self, path) and not dead(self, path) and _orig["stat"](self, path) is not None:
            ov(self).write_bytes(path, _orig["read_bytes"](self, path))
        return ov(self).append(path, data)

    def delete(self, path):
        ov(self).delete(path)
        bury(self, path, True)

    def refuse(self, *a, **k):
        raise PermissionError("overlay: no server-side copies or SAS links")

    for name, fn in {"read_bytes": read_bytes, "stat": stat, "read_from": read_from, "list": list_,
                     "list_first": list_first, "list_dirs": list_dirs, "sizes": sizes, "local_path": local_path,
                     "write_bytes": write_bytes, "write_file": write_file, "append": append, "delete": delete,
                     "copy_from_url": refuse, "blob_url_with_sas": refuse, "_append_block": refuse}.items():
        setattr(AzureRoot, name, fn)
    storage.OVERLAY = base
    _no_sdk_writes()


def _no_sdk_writes() -> None:
    """The backstop: the Azure SDK itself refuses every write, whatever path the Studio takes."""
    from azure.storage.blob import BlobClient, ContainerClient

    def refuse(*a, **k):
        raise PermissionError("overlay: a write reached the Azure SDK")
    for cls, names in ((BlobClient, ("upload_blob", "delete_blob", "append_block", "create_append_blob", "stage_block",
                                     "commit_block_list", "start_copy_from_url", "set_blob_metadata")),
                       (ContainerClient, ("upload_blob", "delete_blob", "delete_blobs"))):
        for n in names:
            if hasattr(cls, n):
                setattr(cls, n, refuse)
