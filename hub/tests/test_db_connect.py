# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Shared SQLite connect helper: the 5 production PRAGMAs (audit M1).

Synthetic data only.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app.db.connect import connect as connect_db


def test_connect_applies_five_pragmas(tmp_path: Path) -> None:
    path = tmp_path / "pragma.db"
    with closing(connect_db(path)) as conn:
        conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t (id) VALUES (1)")
        conn.commit()

    with closing(connect_db(path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        # NORMAL == 1 (OFF 0, FULL 2, EXTRA 3).
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 1
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.execute("PRAGMA cache_size").fetchone()[0] == -64000
        assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 1


def test_connect_read_only_does_not_change_journal_mode(
    tmp_path: Path,
) -> None:
    path = tmp_path / "readonly.db"
    with closing(connect_db(path)) as conn:
        conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t (id) VALUES (7)")
        conn.commit()

    with closing(connect_db(path, read_only=True)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.execute("PRAGMA cache_size").fetchone()[0] == -64000
        assert conn.execute("SELECT id FROM t").fetchone()[0] == 7

    # The read-only open left the file's persistent mode alone.
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_connect_read_only_missing_file_raises(tmp_path: Path) -> None:
    # A plain sqlite3.connect would silently create the file; a read-only
    # open must fail instead so callers never conjure an empty database.
    with pytest.raises(sqlite3.OperationalError):
        connect_db(tmp_path / "nope.db", read_only=True)
