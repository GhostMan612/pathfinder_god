# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.


"""
Campaign Repository — SQLite CRUD + queries for Campaign & Continuity data.
"""

import asyncio
import hashlib
import json
import logging
import sqlite3
import struct
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, fields
from pathlib import Path

from app.agents.encounter_state import (
    TERMINAL_STATUSES,
    validate_kind,
    validate_status,
    validate_transition,
)
from app.config import settings
from app.db.connect import connect as connect_db
from app.rag._fts import build_match_query

logger = logging.getLogger(__name__)

# Ceiling on sessions.raw_log, applied in SQL on every turn append. Without it
# the transcript grows without bound, SQLite rewrites the whole TEXT value on
# every append (so write cost is O(n^2) over a session), the auto-fold hands the
# entire log to the LLM, and an unbounded string reaches the system prompt.
# Only the most recent window is kept; durable history lives in the summaries
# and the entity ledger, not in this debugging aid.
_RAW_LOG_MAX_CHARS = 100_000

#: Traversable link kinds in the breadcrumb graph. ``trail`` is the lazy edge
#: recorded the first time the party travels between two known locations.
EDGE_KINDS = ("road", "trail", "door", "stairs", "portal", "other")


class RevisionConflictError(Exception):
    def __init__(
        self,
        current_revision: int,
        expected_revision: int | None,
        server_character: dict | None = None,
        error_code: str = "conflict",
        message: str | None = None,
    ):
        super().__init__(
            message
            or f"Revision conflict: current revision is {current_revision}, expected {expected_revision}"
        )
        self.current_revision = current_revision
        self.expected_revision = expected_revision
        self.server_character = server_character
        self.error_code = error_code


class IdempotencyConflictError(RevisionConflictError):
    def __init__(
        self,
        current_revision: int,
        expected_revision: int | None,
        server_character: dict | None = None,
    ):
        super().__init__(
            current_revision=current_revision,
            expected_revision=expected_revision,
            server_character=server_character,
            error_code="idempotency_conflict",
            message="Idempotency key reuse with mismatched request payload",
        )


class CampaignNotFoundError(Exception):
    def __init__(self, campaign_id: int):
        super().__init__(f"Campaign {campaign_id} not found")
        self.campaign_id = campaign_id


@dataclass
class Campaign:
    id: int
    name: str
    edition: str
    created_at: str
    updated_at: str
    summary: str | None = None
    combat_json: str | None = None


@dataclass
class Session:
    id: int
    campaign_id: int
    session_num: int
    started_at: str
    ended_at: str | None
    summary: str | None
    facts: list[dict]
    raw_log: str | None


@dataclass
class NPC:
    id: int
    campaign_id: int
    name: str
    alias: str | None
    role: str
    level: int | None
    ancestry: str | None
    class_: str | None
    location_id: int | None
    disposition: str
    notes: str | None
    first_seen_session: int | None
    last_seen_session: int | None


@dataclass
class Location:
    id: int
    campaign_id: int
    name: str
    type: str
    parent_id: int | None
    description: str | None
    facts: list[dict]


@dataclass
class Item:
    id: int
    campaign_id: int
    name: str
    type: str
    level: int | None
    traits: list[str]
    holder_id: int | None
    location_id: int | None
    notes: str | None


@dataclass
class Quest:
    id: int
    campaign_id: int
    name: str
    status: str
    giver_id: int | None
    description: str | None
    objectives: list[dict]
    rewards: list[dict]
    started_session: int | None
    completed_session: int | None


@dataclass
class Decision:
    id: int
    campaign_id: int
    session_num: int
    decision: str
    context: str | None
    consequences: list[str]
    made_by: str | None


@dataclass
class Combatant:
    id: int
    campaign_id: int
    name: str
    kind: str
    hp: int
    max_hp: int
    temp_hp: int = 0
    ac: int = 10
    initiative: int = 0
    conditions: list[dict] | None = None
    is_active: bool = True
    turn_order: int = 0


@dataclass
class SoloState:
    campaign_id: int
    phase: str = "exploration"
    round_num: int = 1
    current_location_id: int | None = None
    active_combatant_id: int | None = None
    turn_order: list[int] | None = None
    next_turn_num: int = 1
    world_tick: int = 0


@dataclass
class Encounter:
    id: int
    campaign_id: int
    kind: str
    status: str
    summary: str = ""
    state: dict = field(default_factory=dict)
    location_id: int | None = None
    seed: int | None = None
    resolved_at: str | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "kind": self.kind,
            "status": self.status,
            "summary": self.summary,
            "state": self.state,
            "location_id": self.location_id,
            "seed": self.seed,
            "resolved_at": self.resolved_at,
        }


@dataclass
class LocationEdge:
    id: int
    campaign_id: int
    from_location_id: int
    to_location_id: int
    kind: str = "trail"
    label: str = ""
    travel_ticks: int = 1
    description: str | None = None
    state: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "from_location_id": self.from_location_id,
            "to_location_id": self.to_location_id,
            "kind": self.kind,
            "label": self.label,
            "travel_ticks": self.travel_ticks,
            "description": self.description,
            "state": self.state,
        }


@dataclass
class CampaignEvent:
    id: int
    campaign_id: int
    tick: int
    kind: str
    summary: str = ""
    location_id: int | None = None
    encounter_id: int | None = None
    data: dict = field(default_factory=dict)
    created_at: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "tick": self.tick,
            "kind": self.kind,
            "summary": self.summary,
            "location_id": self.location_id,
            "encounter_id": self.encounter_id,
            "data": self.data,
            "created_at": self.created_at,
        }


@dataclass
class CampaignTurn:
    id: int
    campaign_id: int
    turn_num: int
    actor: str
    action: str
    narration: str
    outcome: dict
    dice: list[dict]


@dataclass(frozen=True)
class _TransactionLease:
    """A connection owned by one repository, task, and thread."""

    connection: sqlite3.Connection
    thread_id: int
    task: asyncio.Task | None


def _current_task() -> asyncio.Task | None:
    try:
        return asyncio.current_task()
    except RuntimeError:
        # Repository code is also used outside a running event loop.
        return None



class BaseRepository:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or str(settings.data_dir / "campaign.db")
        # Per-instance ContextVar: two repositories must never silently route
        # operations to each other's SQLite database within one task.
        self._active_tx: ContextVar[_TransactionLease | None] = ContextVar(
            f"pathfinder_tx_{id(self)}", default=None
        )
        self._init_db()

    def _active_connection(self) -> sqlite3.Connection | None:
        lease = self._active_tx.get()
        if lease is None:
            return None
        # ContextVars propagate to child asyncio tasks and to_thread workers.
        # SQLite connections must not be used by an inherited context.
        if lease.thread_id != threading.get_ident() or lease.task is not _current_task():
            raise RuntimeError(
                "repository transaction belongs to a different task or thread"
            )
        return lease.connection

    @contextmanager
    def _conn(self):
        active = self._active_connection()
        if active is not None:
            # Inside this repository's transaction(): reuse the connection.
            # The outer transaction owns commit/rollback/close.
            yield active
            return
        conn = connect_db(self.db_path)
        conn.row_factory = sqlite3.Row
        # foreign_keys is ON via connect_db (WAL + 5 PRAGMAs). SQLite
        # ignores ON DELETE CASCADE unless foreign keys are enabled per
        # connection. Without this, reset_campaign() deleted the campaigns row
        # and left every child row orphaned.
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def transaction(self):
        """Run several repo calls as one atomic unit of work.

        Every repo method called inside shares a single connection and a
        single commit; any exception rolls the whole unit back. The write
        lock is taken up front (BEGIN IMMEDIATE) so a concurrent writer
        waits instead of failing mid-unit. Nested use is a no-op — the
        outer transaction owns the commit. Do not hold a transaction
        across an LLM call: the write lock would block every other
        writer for the duration of the call.
        """
        if self._active_connection() is not None:
            yield
            return
        conn = connect_db(self.db_path)
        token = None
        try:
            conn.row_factory = sqlite3.Row
            # foreign_keys is ON via connect_db; BEGIN IMMEDIATE must run
            # after the PRAGMAs, before any statement opens the transaction.
            # Begin may fail (e.g. SQLITE_BUSY). Keep it inside finally so
            # the connection still closes when no transaction was started.
            conn.execute("BEGIN IMMEDIATE")
            token = self._active_tx.set(
                _TransactionLease(conn, threading.get_ident(), _current_task())
            )
            try:
                yield
                conn.commit()
            except BaseException:
                # Includes asyncio cancellation, not only Exception errors.
                conn.rollback()
                raise
        finally:
            if token is not None:
                self._active_tx.reset(token)
            conn.close()

    @staticmethod
    def _ensure_campaign(conn, campaign_id: int) -> None:
        """Make sure the parent campaign row exists.

        Foreign keys are enforced (see _conn). Every child table declares
        REFERENCES campaigns(id), but the ContinuityKeeper and agent tools
        write children against a hard-coded campaign id without ever creating
        the parent. That only went unnoticed because foreign-key enforcement was
        off, which is also why ON DELETE CASCADE was inert.
        """
        conn.execute(
            """
            INSERT INTO campaigns (id, name, created_at, updated_at)
            VALUES (?, ?, datetime('now'), datetime('now'))
            ON CONFLICT(id) DO NOTHING
            """,
            (campaign_id, f"Campaign {campaign_id}"),
        )

__all__ = [name for name in globals() if not name.startswith('__')]
