# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""One way to open a hub SQLite database (WO-09).

Every read-write connection to the hub's own databases goes through
``open_db`` so they all agree on three things:

* ``journal_mode=WAL`` so readers never block the single writer. WAL is
  stored in the file itself, so it is set once per file and remembered.
* ``busy_timeout`` from ``settings.sqlite_busy_ms`` so a writer waits for
  a held lock instead of failing at once with "database is locked".
* ``foreign_keys=ON``, which SQLite forgets on every new connection.

Each call returns a new connection. Never share one across threads.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

from app.config import get_settings

# (resolved path, device, inode) of files already switched to WAL. Keyed on
# the inode too, so a file deleted and recreated at the same path is
# switched again.
_WAL_FILES: set[tuple[str, int, int]] = set()
_WAL_LOCK = threading.Lock()


def _file_key(path: str) -> tuple[str, int, int] | None:
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return (str(Path(path).resolve()), stat.st_dev, stat.st_ino)


def _ensure_wal(conn: sqlite3.Connection, path: str) -> None:
    key = _file_key(path)
    if key is not None and key in _WAL_FILES:
        return
    with _WAL_LOCK:
        mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() == "wal":
            key = _file_key(path)
            if key is not None:
                _WAL_FILES.add(key)


def is_database_busy(exc: BaseException) -> bool:
    """True when SQLite gave up waiting for a lock."""
    if not isinstance(exc, sqlite3.OperationalError):
        return False
    message = str(exc).lower()
    return "database is locked" in message or "database is busy" in message


def open_db(path: str | os.PathLike[str]) -> sqlite3.Connection:
    """Open a read-write connection to a hub database with the shared pragmas."""
    path = os.fspath(path)
    busy_ms = max(0, int(get_settings().sqlite_busy_ms))
    conn = sqlite3.connect(path, timeout=busy_ms / 1000)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {busy_ms}")
        if path != ":memory:" and not path.startswith("file::memory:"):
            _ensure_wal(conn, path)
        conn.execute("PRAGMA foreign_keys = ON")
    except BaseException:
        conn.close()
        raise
    return conn


#: Page cache for connections opened with :func:`connect`: 64 MiB
#: (negative = KiB).
CACHE_SIZE_KIB = -64000


def connect(
    path: str | os.PathLike[str],
    *,
    read_only: bool = False,
    timeout: float = 5.0,
) -> sqlite3.Connection:
    """Open a SQLite connection with the production PRAGMAs (audit M1).

    Used where a caller wants a fixed busy wait or a read-only open
    rather than :func:`open_db`'s settings-driven read-write connection.
    ``timeout`` is the busy wait in seconds and is also applied as the
    ``busy_timeout`` PRAGMA in milliseconds.

    Read-only opens use a ``mode=ro`` URI, so a missing file raises
    instead of being created, and they set only the per-connection read
    settings (``busy_timeout`` and ``cache_size``); journal mode,
    ``synchronous`` and ``foreign_keys`` are write-path settings and the
    file's persistent journal mode is left alone.
    """
    busy_timeout_ms = max(1, int(timeout * 1000))
    if read_only:
        uri = Path(os.fspath(path)).resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=timeout)
        try:
            conn.execute(f"PRAGMA busy_timeout = {busy_timeout_ms}")
            conn.execute(f"PRAGMA cache_size = {CACHE_SIZE_KIB}")
        except BaseException:
            conn.close()
            raise
        return conn
    path = os.fspath(path)
    conn = sqlite3.connect(path, timeout=timeout)
    try:
        conn.execute(f"PRAGMA busy_timeout = {busy_timeout_ms}")
        if path != ":memory:" and not path.startswith("file::memory:"):
            _ensure_wal(conn, path)
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA cache_size = {CACHE_SIZE_KIB}")
    except BaseException:
        conn.close()
        raise
    return conn
