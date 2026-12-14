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
