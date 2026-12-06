# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

from __future__ import annotations

import hashlib
import heapq
import json
import logging
import os
import shutil
import sqlite3
import struct
import sys
from contextlib import closing
from pathlib import Path
from typing import Protocol

logger = logging.getLogger(__name__)

try:
    import sqlite_vec
except ImportError:
    sqlite_vec = None

from .chunker import chunk_rule
from .model import (
    ChunkRecord,
    RankedRule,
    RuleRecord,
    SemanticSpineError,
    cosine,
    normalize_vector,
)


class Embedder(Protocol):
    dimensions: int

    def identity(self) -> str: ...

    def embed(self, texts: list[str], *, query: bool = False) -> list[tuple[float, ...]]: ...


def _source_stamp(source: Path) -> str:
    parts = []
    for path in (source, Path(str(source) + "-wal"), Path(str(source) + "-shm")):
        if path.exists():
            info = path.stat()
            parts.append((path.name, info.st_size, info.st_mtime_ns))
    if not parts or parts[0][0] != source.name:
        raise SemanticSpineError("Source rules database is unavailable")
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode("utf-8")).hexdigest()


def _load_vec_with_reason(conn: sqlite3.Connection) -> str | None:
    """Load the sqlite-vec extension, returning the failure reason or None."""
    if sqlite_vec is None:
        return "sqlite_vec package is not available"
    try:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        return None
    except Exception as exc:
        try:
            conn.enable_load_extension(False)
        except Exception:
            pass
        return f"sqlite_vec failed to load ({type(exc).__name__}: {exc})"


def _load_vec(conn: sqlite3.Connection) -> bool:
    return _load_vec_with_reason(conn) is None


def _ensure_vec_index_with_reason(
    conn: sqlite3.Connection, dimensions: int
) -> tuple[bool, str | None]:
    """Build the vec0 index, returning (ok, reason); reason is None when ok."""
    reason = _load_vec_with_reason(conn)
    if reason is not None:
        return False, reason
    try:
        conn.execute(
            f"CREATE VIRTUAL TABLE IF NOT EXISTS chunk_vectors USING vec0(embedding float[{dimensions}])"
        )
        count = conn.execute("SELECT COUNT(*) FROM chunk_vectors").fetchone()[0]
        if count == 0:
            conn.execute(
                "INSERT INTO chunk_vectors(rowid, embedding) SELECT rowid, embedding FROM entries"
            )
            conn.commit()
        return True, None
    except (sqlite3.Error, ValueError) as exc:
        return False, f"chunk_vectors index build failed ({type(exc).__name__}: {exc})"


def _ensure_vec_index(conn: sqlite3.Connection, dimensions: int) -> bool:
    ok, _reason = _ensure_vec_index_with_reason(conn, dimensions)
    return ok


class SemanticStore:
    schema_version = "2"
    max_chunk_chars = 4096

    def __init__(self, index_path: Path, source_path: Path) -> None:
        self.index_path = Path(index_path).resolve()
        self.source_path = Path(source_path).resolve()
        if self.index_path == self.source_path:
            raise SemanticSpineError("Semantic sidecar cannot overwrite the rules database")

    @staticmethod
    def _readonly(path: Path) -> sqlite3.Connection:
        return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=8.0)

    def status(self, *, deep: bool = True) -> dict[str, str]:
        return self._status(deep=deep)

    def _status(self, *, deep: bool) -> dict[str, str]:
        """Index state check.

        ``status()`` runs ``PRAGMA quick_check`` because the CLI reports health.
        Query paths use ``deep=False``: quick_check walks the whole sidecar
        (~0.7 s at 43k chunks), which would dwarf a 7 ms matmul on every
        search. The manifest read still validates the header and schema, and
        the index is immutable after the atomic publish.
        """
        if not self.index_path.is_file():
            return {"state": "absent"}
        try:
            with closing(self._readonly(self.index_path)) as conn:
                if deep:
                    check = conn.execute("PRAGMA quick_check(1)").fetchone()
                    if not check or check[0] != "ok":
                        return {"state": "corrupt"}
                manifest = dict(conn.execute("SELECT key, value FROM manifest"))
                has_vec_table = (
                    conn.execute(
                        "SELECT COUNT(*) FROM sqlite_master "
                        "WHERE type = 'table' AND name = 'chunk_vectors'"
                    ).fetchone()[0]
                    > 0
                )
        except (sqlite3.DatabaseError, OSError):
            return {"state": "unreadable"}
        if manifest.get("schema_version") != self.schema_version:
            return {"state": "incompatible", **manifest}
        try:
            stamp = _source_stamp(self.source_path)
        except (OSError, SemanticSpineError):
            return {"state": "source-unavailable"}
        if manifest.get("source_stamp") != stamp:
            return {"state": "stale", **manifest}
        if manifest.get("vec_available") == "false":
            return {"state": "degraded", **manifest}
        if manifest.get("vec_available") is None and not has_vec_table:
            return {
                "state": "degraded",
                **manifest,
                "vec_available": "false",
                "vec_reason": (
                    "sidecar built before vec availability was recorded "
                    "and has no chunk_vectors table"
                ),
            }
        return {"state": "ready", **manifest}

    def build(
        self,
        embedder: Embedder,
        batch_size: int = 16,
        chunk_target_chars: int = 1800,
        chunk_overlap_chars: int = 200,
    ) -> dict[str, str]:
        if not self.source_path.is_file():
            raise SemanticSpineError("Source rules database is unavailable")
        if not (1 <= batch_size <= 128):
            raise SemanticSpineError("Batch size must be between 1 and 128")
        model_identity = embedder.identity()
        dimensions = embedder.dimensions
        if dimensions not in (128, 256, 512, 768):
            raise SemanticSpineError("Unsupported embedding dimensions")
        source_stamp = _source_stamp(self.source_path)
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        staging = self.index_path.with_name(self.index_path.stem + ".staging.sqlite3")
        parent_count = 0
        chunk_count = 0
        last_rowid = 0

        with closing(sqlite3.connect(staging)) as dst:
            dst.execute("PRAGMA synchronous=NORMAL")
            dst.execute("CREATE TABLE IF NOT EXISTS manifest(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            dst.execute(
                "CREATE TABLE IF NOT EXISTS entries ("
                "id TEXT PRIMARY KEY, "
                "source_rowid INTEGER NOT NULL, "
                "parent_id TEXT NOT NULL, "
                "system TEXT NOT NULL, "
                "category TEXT NOT NULL, "
                "name TEXT NOT NULL, "
                "source_book TEXT NOT NULL, "
                "chunk_index INTEGER NOT NULL, "
                "total_chunks INTEGER NOT NULL, "
                "start_char INTEGER NOT NULL, "
                "end_char INTEGER NOT NULL, "
                "content TEXT NOT NULL, "
                "embedding BLOB NOT NULL"
                ")"
            )

            manifest_map = dict(dst.execute("SELECT key, value FROM manifest").fetchall())
            can_resume = (
                manifest_map.get("source_stamp") == source_stamp
                and manifest_map.get("model_identity") == model_identity
                and manifest_map.get("dimensions") == str(dimensions)
                and manifest_map.get("schema_version") == self.schema_version
            )

            if can_resume:
                rowid_row = dst.execute("SELECT COALESCE(MAX(source_rowid), 0) FROM entries").fetchone()
                last_rowid = int(rowid_row[0]) if rowid_row else 0
                if last_rowid > 0:
                    # A parent's chunks can straddle a batch flush. That parent was
                    # committed partially, so rebuild it whole instead of skipping
                    # the chunks that never reached the staging database.
                    dst.execute("DELETE FROM entries WHERE source_rowid = ?", (last_rowid,))
                    dst.commit()
                count_row = dst.execute("SELECT COUNT(DISTINCT parent_id), COUNT(*) FROM entries").fetchone()
                if count_row:
                    parent_count = int(count_row[0])
                    chunk_count = int(count_row[1])
                if last_rowid > 0:
                    sys.stderr.write(
                        f"[BUILD RESUME] Resuming build from rowid {last_rowid} "
                        f"({parent_count} records, {chunk_count} chunks already indexed)\n"
                    )
                    sys.stderr.flush()
            else:
                dst.execute("DELETE FROM entries")
                dst.execute("DELETE FROM manifest")
                init_manifest = {
                    "schema_version": self.schema_version,
                    "model_identity": model_identity,
                    "dimensions": str(dimensions),
                    "source_stamp": source_stamp,
                    "source_path": str(self.source_path),
                }
                dst.executemany("INSERT INTO manifest VALUES (?,?)", init_manifest.items())
                dst.commit()

            with closing(self._readonly(self.source_path)) as src:
                src.row_factory = sqlite3.Row
                cursor = src.execute(
                    "SELECT rowid, system, category, name, source_book, raw_content "
                    "FROM rules WHERE rowid >= ? ORDER BY rowid",
                    (last_rowid,),
                )

                pending_chunks: list[tuple[int, ChunkRecord]] = []

                def flush_batch() -> None:
                    nonlocal chunk_count
                    if not pending_chunks:
                        return
                    texts_to_embed = [c[1].embedding_text() for c in pending_chunks]
                    vectors = embedder.embed(texts_to_embed, query=False)
                    if len(vectors) != len(pending_chunks):
                        raise SemanticSpineError("Incomplete embedding batch")

                    batch_rows = []
                    for (src_rowid, chunk), vector in zip(pending_chunks, vectors):
                        packed = struct.pack(f"<{dimensions}f", *normalize_vector(vector, dimensions))
                        identifier = chunk.chunk_id()
                        batch_rows.append(
                            (
                                identifier,
                                src_rowid,
                                chunk.parent_id,
                                chunk.system,
                                chunk.category,
                                chunk.name,
                                chunk.source_book,
                                chunk.chunk_index,
                                chunk.total_chunks,
                                chunk.start_char,
                                chunk.end_char,
                                chunk.chunk_text,
                                packed,
                            )
                        )
                    dst.executemany("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", batch_rows)
                    dst.commit()
                    chunk_count += len(batch_rows)
                    pending_chunks.clear()

                while True:
                    rows = cursor.fetchmany(batch_size)
                    if not rows:
                        break
                    for row in rows:
                        record = RuleRecord.from_row(row)
                        parent_count += 1
                        record_chunks = chunk_rule(
                            record,
                            target_chars=chunk_target_chars,
                            overlap_chars=chunk_overlap_chars,
                        )
                        for c in record_chunks:
                            if len(c.chunk_text) > self.max_chunk_chars:
                                raise SemanticSpineError(f"Chunk exceeds maximum size: {c.name}")
                            pending_chunks.append((int(row["rowid"]), c))
                            if len(pending_chunks) >= batch_size:
                                flush_batch()
                        if parent_count % 1000 == 0:
                            sys.stderr.write(
                                f"[BUILD PROGRESS] {parent_count} records processed ({chunk_count} chunks embedded)\n"
                            )
                            sys.stderr.flush()

                flush_batch()

                total_parents = int(dst.execute("SELECT COUNT(DISTINCT parent_id) FROM entries").fetchone()[0])
                total_chunks = int(dst.execute("SELECT COUNT(*) FROM entries").fetchone()[0])

                if total_parents == 0 or total_chunks == 0:
                    raise SemanticSpineError("Refusing to publish an empty semantic index")
                if _source_stamp(self.source_path) != source_stamp:
                    raise SemanticSpineError("Rules database changed during index construction")

                row_digest = hashlib.sha256()
                for (entry_id,) in dst.execute("SELECT id FROM entries ORDER BY id"):
                    row_digest.update(entry_id.encode("ascii"))

                vec_ok, vec_reason = _ensure_vec_index_with_reason(dst, dimensions)
                if not vec_ok:
                    logger.warning(
                        "Semantic sidecar built without a working sqlite-vec index "
                        "(%s); publishing as degraded - vector search unavailable, "
                        "lexical fallback applies",
                        vec_reason,
                    )
                    dst.execute("DROP TABLE IF EXISTS chunk_vectors")

                final_manifest = {
                    "schema_version": self.schema_version,
                    "model_identity": model_identity,
                    "dimensions": str(dimensions),
                    "source_stamp": source_stamp,
                    "source_path": str(self.source_path),
                    "rows": str(total_parents),
                    "chunks": str(total_chunks),
                    "row_digest": row_digest.hexdigest(),
                    "vec_available": "true" if vec_ok else "false",
                }
                if not vec_ok:
                    final_manifest["vec_reason"] = vec_reason or "sqlite-vec unavailable"
                dst.execute("DELETE FROM manifest")
                dst.executemany("INSERT INTO manifest VALUES (?,?)", final_manifest.items())
                dst.execute("CREATE INDEX IF NOT EXISTS idx_entries_system ON entries(system)")
                dst.execute("CREATE INDEX IF NOT EXISTS idx_entries_parent ON entries(parent_id)")
                dst.commit()
                checked = dst.execute("PRAGMA integrity_check").fetchone()[0]
                if checked != "ok":
                    raise SemanticSpineError("Semantic sidecar integrity check failed")

        if _source_stamp(self.source_path) != source_stamp:
            raise SemanticSpineError("Rules database changed before publishing index")
        if self.index_path.is_file():
            shutil.copy2(self.index_path, Path(str(self.index_path) + ".bak"))
        os.replace(staging, self.index_path)
        return {"state": "degraded" if not vec_ok else "ready", **final_manifest}

    def search_vector(
        self,
        vector: tuple[float, ...] | list[float],
        edition: str,
        limit: int = 10,
    ) -> list[RankedRule]:
        """Vector search over the sidecar.

        A sidecar in ``degraded`` state is usable but has no vec0 index: the
        vec0 attempt is skipped outright (the flag is checked once here, so a
        read-only connection never pays a failed ``CREATE VIRTUAL TABLE``
        per query) and the stored-embedding scan in ``_system_candidates``
        runs instead. The production hybrid path never reaches this on a
        degraded sidecar - the adapter falls back to lexical FTS5 first.
        """
        status = self.status(deep=False)
        state = status["state"]
        if state not in ("ready", "degraded"):
            raise SemanticSpineError("Semantic index is not ready: " + state)
        if status.get("source_path") != str(self.source_path):
            raise SemanticSpineError("Index was built against a different rules database path")
        dimensions = int(status["dimensions"])
        if len(vector) < dimensions:
            raise SemanticSpineError("Embedding shorter than configured dimensions")
        needle = normalize_vector(vector, dimensions)
        edition = (edition or "both").lower().strip()
        if edition in ("1e", "1", "pf1", "pf1e", "pathfinder1", "first"):
            preferred = ["1E"]
        elif edition in ("2e", "2", "pf2", "pf2e", "remaster", "second"):
            preferred = ["2E"]
        else:
            preferred = ["2E", "1E"]

        results: list[RankedRule] = []
        with closing(self._readonly(self.index_path)) as conn:
            if state == "degraded":
                vec_ready = False
            else:
                try:
                    vec_ready = _ensure_vec_index(conn, dimensions)
                except Exception:
                    vec_ready = False
            for system in preferred:
                remaining = limit - len(results)
                if remaining <= 0:
                    break
                if vec_ready:
                    try:
                        candidates = self._vec_candidates(
                            conn, needle, dimensions, remaining, system
                        )
                    except Exception:
                        candidates = []
                    if not candidates:
                        candidates = self._system_candidates(
                            conn, system, needle, dimensions, remaining
                        )
                else:
                    candidates = self._system_candidates(
                        conn, system, needle, dimensions, remaining
                    )
                results.extend(candidates)
        return results[:limit]

    @staticmethod
    def _vec_candidates(
        conn: sqlite3.Connection,
        needle: tuple[float, ...],
        dimensions: int,
        limit: int,
        system: str,
    ) -> list[RankedRule]:
        if not _load_vec(conn) or sqlite_vec is None:
            return []
        query_vector = sqlite_vec.serialize_float32(list(needle))
        candidates = max(limit * 4, limit)
        rows = conn.execute(
            "SELECT rowid, distance FROM chunk_vectors WHERE embedding MATCH ? "
            "AND k = ? ORDER BY distance",
            (query_vector, candidates),
        ).fetchall()
        best_by_parent: dict[str, tuple[float, sqlite3.Row]] = {}
        for rowid, distance in rows:
            entry = conn.execute(
                "SELECT parent_id, system, category, name, source_book, chunk_index, "
                "total_chunks, content FROM entries WHERE rowid = ?",
                (rowid,),
            ).fetchone()
            if entry is None or str(entry[1] or "") != system:
                continue
            score = 1.0 - (float(distance) ** 2) / 2.0
            parent_id = str(entry[0])
            if parent_id not in best_by_parent or score > best_by_parent[parent_id][0]:
                best_by_parent[parent_id] = (score, entry)
        ranked = heapq.nlargest(
            limit,
            best_by_parent.values(),
            key=lambda item: (
                item[0],
                item[1][4] != "Unknown Source",
                item[1][3].casefold(),
            ),
        )
        return [
            RankedRule(
                record=RuleRecord(
                    system=str(row[1] or ""),
                    category=str(row[2] or ""),
                    name=str(row[3] or ""),
                    source_book=str(row[4] or ""),
                    content=str(row[7] or ""),
                ),
                score=score,
                chunk_index=int(row[5] or 0),
                total_chunks=int(row[6] or 1),
                chunk_text=str(row[7] or ""),
            )
            for score, row in ranked
        ]

    @staticmethod
    def _system_candidates(
        conn: sqlite3.Connection,
        system: str,
        needle: tuple[float, ...],
        dimensions: int,
        limit: int,
    ) -> list[RankedRule]:
        """Best chunk per parent for one edition, highest score first.

        Designed fallback when vec0 is unavailable: a degraded sidecar (built
        without a working sqlite-vec index) and a per-connection vec load
        failure both land here. At full corpus (~24k chunks per edition) a
        Python cosine per row costs seconds per query. Embeddings are stored
        as little-endian float32, so the whole edition is one memcpy into a
        matrix and one BLAS matmul. The pure-Python path stays as the fallback
        when numpy is unavailable. The production hybrid path prefers the
        lexical FTS5 fallback over this scan when the sidecar is degraded
        (see the adapter); this scan is the direct-call fallback only.
        """
        try:
            import numpy as np
        except ImportError:
            np = None

        if np is None:
            best_by_parent: dict[str, tuple[float, sqlite3.Row]] = {}
            cursor = conn.execute(
                "SELECT parent_id, system, category, name, source_book, chunk_index, total_chunks, content, embedding "
                "FROM entries WHERE system=?",
                (system,),
            )
            for row in cursor:
                packed = row[8]
                if len(packed) != 4 * dimensions:
                    raise SemanticSpineError("Index vector length mismatch")
                score = cosine(needle, struct.unpack(f"<{dimensions}f", packed))
                parent_id = row[0]
                if parent_id not in best_by_parent or score > best_by_parent[parent_id][0]:
                    best_by_parent[parent_id] = (score, row)
            ranked = heapq.nlargest(
                limit,
                best_by_parent.values(),
                key=lambda item: (
                    item[0],
                    item[1][4] != "Unknown Source",
                    item[1][3].casefold(),
                ),
            )
            return [
                RankedRule(
                    record=RuleRecord(
                        system=row[1],
                        category=row[2],
                        name=row[3],
                        source_book=row[4],
                        content=row[7],
                    ),
                    score=score,
                    chunk_index=row[5],
                    total_chunks=row[6],
                    chunk_text=row[7],
                )
                for score, row in ranked
            ]

        rows = conn.execute(
            "SELECT rowid, parent_id, system, category, name, source_book, chunk_index, total_chunks, embedding "
            "FROM entries WHERE system=?",
            (system,),
        ).fetchall()
        if not rows:
            return []
        blobs = [row[8] for row in rows]
        if any(len(blob) != 4 * dimensions for blob in blobs):
            raise SemanticSpineError("Index vector length mismatch")
        matrix = np.frombuffer(b"".join(blobs), dtype="<f4").reshape(len(rows), dimensions)
        scores = matrix @ np.asarray(needle, dtype="<f4")

        best_index: dict[str, int] = {}
        for index, row in enumerate(rows):
            parent_id = row[1]
            previous = best_index.get(parent_id)
            if previous is None or scores[index] > scores[previous]:
                best_index[parent_id] = index

        ranked = heapq.nlargest(
            limit,
            best_index.values(),
            key=lambda index: (
                float(scores[index]),
                rows[index][5] != "Unknown Source",
                rows[index][4].casefold(),
            ),
        )
        results: list[RankedRule] = []
        for index in ranked:
            row = rows[index]
            content_row = conn.execute(
                "SELECT content FROM entries WHERE rowid=?", (row[0],)
            ).fetchone()
            content = str(content_row[0]) if content_row else ""
            results.append(
                RankedRule(
                    record=RuleRecord(
                        system=row[2],
                        category=row[3],
                        name=row[4],
                        source_book=row[5],
                        content=content,
                    ),
                    score=float(scores[index]),
                    chunk_index=row[6],
                    total_chunks=row[7],
                    chunk_text=content,
                )
            )
        return results

    def search(self, query: str, edition: str, embedder: Embedder, limit: int = 10) -> list[RankedRule]:
        status = self.status(deep=False)
        if status["state"] not in ("ready", "degraded"):
            raise SemanticSpineError("Semantic index is not ready: " + status["state"])
        if status.get("model_identity") != embedder.identity() or int(status["dimensions"]) != embedder.dimensions:
            raise SemanticSpineError("Embedding model or dimensions changed; rebuild index")
        if not query.strip() or limit <= 0:
            return []
        vector = embedder.embed([query], query=True)
        if len(vector) != 1:
            raise SemanticSpineError("Missing query embedding")
        return self.search_vector(vector[0], edition, limit=limit)
