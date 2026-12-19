"""Persistent read-through cache for Azure object bytes.

File reads and positive existence checks use the cache first. Listings stay
live to discover uncached files. Cached content has no automatic
expiration. Scope includes the storage account, container and full blob name.
Credentials are not part of the local path.
"""

from __future__ import annotations

import errno
import logging
import os
import re
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager, nullcontext
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from threading import RLock
from urllib.parse import urlparse

logger = logging.getLogger(__name__)
CACHE_ENV = "XTRA_STORAGE_CACHE"
_refresh_reads = ContextVar("refresh_storage_reads", default=False)
_windows_write_lock = RLock()


def storage_cache_enabled() -> bool:
    return os.getenv(CACHE_ENV, "1").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


def cache_root() -> Path:
    override = os.getenv("XTRA_CACHE_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    # Editable installs resolve to the checkout, even from another cwd.
    for start in (Path(__file__).resolve().parent, Path.cwd()):
        for candidate in (start, *start.parents):
            if (candidate / "pyproject.toml").is_file() and (
                candidate / "src" / "xtra" / "cli.py"
            ).is_file():
                # The CLI can be a subdirectory of the actual repository.
                for repo in (candidate, *candidate.parents):
                    if (repo / ".git").exists():
                        return repo / ".cache"
                return candidate / ".cache"
    for repo in (Path.cwd(), *Path.cwd().parents):
        if (repo / ".git").exists():
            return repo / ".cache"
    return Path.cwd() / ".cache"


def storage_cache_dir() -> Path:
    return cache_root()


def baseline_cache_dir() -> Path:
    return cache_root()


@contextmanager
def refresh_storage_reads() -> Iterator[None]:
    """New providers in this scope bypass hits and replace cached bytes."""
    token = _refresh_reads.set(True)
    try:
        yield
    finally:
        _refresh_reads.reset(token)


class CachePathTooLong(ValueError):
    pass


def is_path_length_error(exc: OSError) -> bool:
    return (
        exc.errno == errno.ENAMETOOLONG or getattr(exc, "winerror", None) == 206
    )


def check_path_length(path: Path) -> None:
    # Conservative portable limits, including room for atomic temporary files.
    absolute = path.absolute()
    if (
        len(str(absolute).encode("utf-16-le")) // 2 > 240
        or len(os.fsencode(absolute)) > 240
        or any(len(os.fsencode(part)) > 240 for part in absolute.parts)
    ):
        raise CachePathTooLong(str(path))


def overflow(
    root: Path, key: str, kind: str, action: str, content: bytes | None = None
) -> bytes | None:
    """Exact original Azure keys, stored without filesystem path limits."""
    database = root / ".xtra-overflow.sqlite3"
    check_path_length(database)
    if action != "put" and not database.is_file():
        return None
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database, timeout=30)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS cache (kind TEXT, azure_path TEXT, content BLOB, PRIMARY KEY(kind, azure_path))"
        )
        if action == "get":
            row = db.execute(
                "SELECT content FROM cache WHERE kind=? AND azure_path=?",
                (kind, key),
            ).fetchone()
            return row[0] if row else None
        if action == "put":
            db.execute(
                "INSERT OR REPLACE INTO cache VALUES (?, ?, ?)",
                (kind, key, content),
            )
        else:
            db.execute(
                "DELETE FROM cache WHERE kind=? AND azure_path=?", (kind, key)
            )
    return None


def overflow_exists(root: Path, key: str, kind: str) -> bool:
    """Check an overflow key without loading its content."""
    database = root / ".xtra-overflow.sqlite3"
    if not database.is_file():
        return False
    with closing(sqlite3.connect(database, timeout=30)) as db:
        row = db.execute(
            "SELECT 1 FROM cache WHERE kind=? AND azure_path=?",
            (kind, key),
        ).fetchone()
    return row is not None


class LocalCacheOverflow:
    """Read overflow blobs when the local store points into the Azure mirror.

    Normal local files remain ordinary files. This is only a view of the
    existing cache, never a connection to Azure.
    """

    def __init__(self, root_path: Path) -> None:
        self.root = storage_cache_dir().resolve()
        candidate = root_path.resolve()
        self.prefix = None
        if candidate.is_relative_to(self.root):
            relative = candidate.relative_to(self.root)
            if len(relative.parts) >= 2:
                self.prefix = relative.as_posix() + "/"

    def _may_overflow(self, key: str) -> bool:
        if self.prefix is None:
            return False
        try:
            check_path_length(self.root / (self.prefix + key))
        except CachePathTooLong:
            return True
        return False

    def get(self, key: str) -> bytes | None:
        if not self._may_overflow(key):
            return None
        return overflow(self.root, self.prefix + key, "blob", "get")

    def exists(self, key: str) -> bool:
        if not self._may_overflow(key):
            return False
        return overflow_exists(self.root, self.prefix + key, "blob")

    def keys(self, prefix: str) -> Iterator[str]:
        if self.prefix is None:
            return
        database = self.root / ".xtra-overflow.sqlite3"
        if not database.is_file():
            return
        query = self.prefix + prefix
        with closing(sqlite3.connect(database, timeout=30)) as db:
            rows = db.execute(
                "SELECT azure_path FROM cache WHERE kind='blob' "
                "AND substr(azure_path, 1, ?) = ?",
                (len(query), query),
            ).fetchall()
        for (key,) in rows:
            yield key[len(self.prefix) :]

    def delete(self, key: str) -> None:
        if self._may_overflow(key):
            overflow(self.root, self.prefix + key, "blob", "delete")

    def delete_local(self, path: Path, key: str) -> None:
        """Remove an ordinary local file and any cached overflow entry."""
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            # Windows may give ERROR_INVALID_NAME (123), not
            # ERROR_FILENAME_EXCED_RANGE (206), for an oversized component.
            # Only treat 123 as an overflow issue if the cached key exists.
            if not is_path_length_error(exc) and not (
                getattr(exc, "winerror", None) == 123 and self.exists(key)
            ):
                raise
        self.delete(key)


@lru_cache(maxsize=1)
def _windows_file_api():
    """Bind the exact-name lookup once, not once per file."""
    import ctypes
    from ctypes import wintypes

    class FindData(ctypes.Structure):
        _fields_ = [
            ("dwFileAttributes", wintypes.DWORD),
            ("ftCreationTime", wintypes.FILETIME),
            ("ftLastAccessTime", wintypes.FILETIME),
            ("ftLastWriteTime", wintypes.FILETIME),
            ("nFileSizeHigh", wintypes.DWORD),
            ("nFileSizeLow", wintypes.DWORD),
            ("dwReserved0", wintypes.DWORD),
            ("dwReserved1", wintypes.DWORD),
            ("cFileName", wintypes.WCHAR * 260),
            ("cAlternateFileName", wintypes.WCHAR * 14),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    find = kernel.FindFirstFileW
    find.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(FindData)]
    find.restype = wintypes.HANDLE
    close = kernel.FindClose
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    return ctypes, FindData, find, close


def _windows_entry_name(path: Path) -> str | None:
    """Look up one exact pathname and return its stored spelling.

    FindFirstFileW receives a literal path, never a wildcard pattern.
    No parent directory enumeration or case-insensitive cache alias.
    """
    ctypes, find_data, find, close = _windows_file_api()
    data = find_data()
    handle = find(str(path), ctypes.byref(data))
    if handle == ctypes.c_void_p(-1).value:
        error = ctypes.get_last_error()
        if error in (2, 3):  # File or path not found.
            return None
        raise ctypes.WinError(error)
    try:
        return data.cFileName
    finally:
        close(handle)


def _existing_entry_name(path: Path) -> str | None:
    if os.name == "nt":
        return _windows_entry_name(path)
    try:
        path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    return path.name


def mirror_path(root: Path, *parts: str) -> Path:
    """Preserve ordinary Azure names; reject unsafe filesystem components."""
    segments = [segment for part in parts for segment in part.split("/")]
    for segment in segments:
        if (
            not segment
            or segment in {".", ".."}
            or re.search(r'[<>:"\\|?*\x00-\x1f]', segment)
            or segment.endswith((".", " "))
            or re.fullmatch(
                r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", segment
            )
        ):
            raise ValueError("Blob name cannot be mirrored safely on Windows")
    check_path_length(root.joinpath(*segments))
    # Resolve the root once. On Windows a non-existent path can resolve
    # differently while another worker is creating its directories.
    resolved_root = root.resolve()
    existing = resolved_root
    for segment in segments:
        candidate = existing / segment
        actual = _existing_entry_name(candidate)
        if actual is None:
            # Descendants of a missing component cannot exist either.
            break
        if actual != segment:
            raise ValueError(
                "Case-sensitive Azure name conflicts with local path"
            )
        existing = candidate
    if existing != resolved_root and not existing.resolve().is_relative_to(
        resolved_root
    ):
        raise ValueError("Cache path escapes root")
    return resolved_root.joinpath(*segments)


def account_from_connection(connection: str) -> str:
    settings = dict(
        part.split("=", 1) for part in connection.split(";") if "=" in part
    )
    settings = {key.lower(): value for key, value in settings.items()}
    if settings.get("usedevelopmentstorage", "").lower() == "true":
        return "devstoreaccount1"
    account = settings.get("accountname")
    if account:
        return account.lower()
    host = urlparse(settings.get("blobendpoint", "")).hostname
    if host:
        return host.split(".")[0].lower()
    raise ValueError("Azure connection has no storage account identity")


class AzureObjectCache:
    def __init__(self, connection_string: str, container_name: str) -> None:
        self.cache_root = storage_cache_dir()
        self.namespace = (
            account_from_connection(connection_string) + "/" + container_name
        )
        self.root = self.cache_root.joinpath(*self.namespace.split("/"))
        self.enabled = storage_cache_enabled()
        self.refresh = _refresh_reads.get()

    def path(self, key: str) -> Path:
        return mirror_path(self.cache_root, self.namespace, key)

    def _overflow(
        self, key: str, action: str, content: bytes | None = None
    ) -> bytes | None:
        try:
            return overflow(
                self.cache_root,
                self.namespace + "/" + key,
                "blob",
                action,
                content,
            )
        except (OSError, ValueError, sqlite3.Error) as exc:
            logger.warning("Cannot access overflow cache: %s", exc)
            return None

    def get(self, key: str) -> bytes | None:
        if not self.enabled or self.refresh:
            return None
        try:
            content = self.path(key).read_bytes()
        except CachePathTooLong:
            return self._overflow(key, "get")
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            logger.warning("Cannot read storage cache: %s", exc)
            return None
        logger.debug("Azure storage cache hit: %s", key)
        return content

    def contains(self, key: str) -> bool:
        """A positive cached hit; a miss still needs Azure to answer."""
        if not self.enabled or self.refresh:
            return False
        try:
            return self.path(key).is_file()
        except CachePathTooLong:
            try:
                return overflow_exists(
                    self.cache_root, self.namespace + "/" + key, "blob"
                )
            except (OSError, sqlite3.Error) as exc:
                logger.warning("Cannot check overflow cache: %s", exc)
                return False
        except (OSError, ValueError) as exc:
            logger.warning("Cannot check storage cache: %s", exc)
            return False

    def put(self, key: str, content: bytes) -> None:
        if not self.enabled:
            return
        with _windows_write_lock if os.name == "nt" else nullcontext():
            self._put(key, content)

    def _put(self, key: str, content: bytes) -> None:
        temporary = None
        try:
            # Establish a stable root before parallel workers resolve paths.
            self.cache_root.mkdir(parents=True, exist_ok=True, mode=0o700)
            path = self.path(key)
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with tempfile.NamedTemporaryFile(
                dir=path.parent, delete=False
            ) as stream:
                temporary = Path(stream.name)
                stream.write(content)
            os.replace(temporary, path)
        except CachePathTooLong:
            self._overflow(key, "put", content)
        except (OSError, ValueError) as exc:
            logger.warning("Cannot save storage cache: %s", exc)
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as exc:
                    logger.warning(
                        "Cannot remove temporary cache file: %s", exc
                    )

    def invalidate(self, key: str) -> None:
        # Even when caching is disabled, mutations must invalidate old entries.
        with _windows_write_lock if os.name == "nt" else nullcontext():
            self._invalidate(key)

    def _invalidate(self, key: str) -> None:
        try:
            self.path(key).unlink(missing_ok=True)
        except CachePathTooLong:
            self._overflow(key, "delete")
        except (OSError, ValueError):
            pass
