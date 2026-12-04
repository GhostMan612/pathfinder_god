# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""One shared SQLite opener for the hub (audit M1).

Every serving connection goes through :func:`connect` so the live
campaign database — and every other database the hub touches — runs
with WAL + the 5 production PRAGMAs from the SQL/SQLite handbook:

``journal_mode=WAL``, ``synchronous=NORMAL``, ``foreign_keys=ON``,
``busy_timeout=5000``, ``cache_size=-64000``.

Before this helper a fresh ``sqlite3.connect`` defaulted to
``journal_mode=delete``, ``foreign_keys=0``, ``synchronous=FULL``,
``cache_size=-2000``: a writer blocked all readers and concurrent
writes failed ``database is locked`` after 5 s while FastAPI served
concurrent threads.

Read-only opens (``read_only=True``) apply only the per-connection
read settings — ``busy_timeout`` and ``cache_size``. ``journal_mode``,
``synchronous`` and ``foreign_keys`` are write-path settings; on a
read-only connection ``journal_mode`` is a no-op that reports the
file's current mode, and the other two are meaningless for reads.
That also keeps read-only opens from touching a shared asset's
persistent journal mode (see M2: the legacy rules DB).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

#: Page cache for every connection: 64 MiB (negative = KiB).
CACHE_SIZE_KIB = -64000


def connect(
    path: str | Path,
    *,
    read_only: bool = False,
    timeout: float = 5.0,
) -> sqlite3.Connection:
    """Open a SQLite connection with the 5 production PRAGMAs applied.

    ``timeout`` is the busy-wait in seconds; it is also applied as the
    ``busy_timeout`` PRAGMA in milliseconds, so a caller that passes
    ``timeout=10.0`` keeps the 10 s wait it had before this helper.
    """
    busy_timeout_ms = max(1, int(timeout * 1000))
    if read_only:
        if isinstance(path, Path):
            uri = path.as_uri() + "?mode=ro"
        else:
            uri = f"file:{path}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=timeout)
        conn.execute(f"PRAGMA busy_timeout = {busy_timeout_ms}")
        conn.execute(f"PRAGMA cache_size = {CACHE_SIZE_KIB}")
        return conn
    conn = sqlite3.connect(str(path), timeout=timeout)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(f"PRAGMA busy_timeout = {busy_timeout_ms}")
    conn.execute(f"PRAGMA cache_size = {CACHE_SIZE_KIB}")
    return conn
