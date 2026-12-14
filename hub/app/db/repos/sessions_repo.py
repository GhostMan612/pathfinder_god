# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import hashlib
import json
import struct

from app.rag._fts import build_match_query

from .base import *


class SessionsRepo(BaseRepository):
    def get_latest_session_num(self, campaign_id: int) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(session_num), 0) FROM sessions WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()
            return row[0] if row else 0

    def count_events(self, campaign_id: int) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM campaign_events WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()
            return int(row[0])

    def set_current_location(self, campaign_id: int, location_id: int) -> SoloState:
        return self.update_solo_state(campaign_id, current_location_id=location_id)

    def get_session(self, campaign_id: int, session_num: int) -> Session | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE campaign_id = ? AND session_num = ?",
                (campaign_id, session_num),
            ).fetchone()
            if not row:
                return None
            values = dict(row)
            raw_facts = values.pop("facts_json", None)
            values["facts"] = json.loads(raw_facts) if raw_facts else []
            return Session(**values)

    def get_solo_state(self, campaign_id: int) -> SoloState | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM solo_state WHERE campaign_id = ?", (campaign_id,)
            ).fetchone()
            if not row:
                return None
            values = dict(row)
            values["turn_order"] = json.loads(values.pop("turn_order_json") or "[]")
            values.pop("created_at", None)
            values.pop("updated_at", None)
            return SoloState(**values)

    def _append_event_on_conn(
        self,
        conn,
        campaign_id: int,
        kind: str,
        *,
        tick: int,
        summary: str = "",
        location_id: int | None = None,
        encounter_id: int | None = None,
        data: dict | None = None,
    ) -> CampaignEvent:
        if not kind or len(kind) > 80:
            raise ValueError("event kind must be 1-80 characters")
        if tick < 0:
            raise ValueError("event tick cannot be negative")
        if location_id is not None:
            self._require_location(conn, campaign_id, location_id)
        if encounter_id is not None:
            row = conn.execute(
                "SELECT id FROM encounters WHERE campaign_id = ? AND id = ?",
                (campaign_id, encounter_id),
            ).fetchone()
            if row is None:
                raise ValueError(
                    f"no encounter {encounter_id} in campaign {campaign_id}"
                )
        row = conn.execute(
            """
            INSERT INTO campaign_events
                (campaign_id, tick, kind, summary, location_id, encounter_id,
                 data_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            RETURNING *
            """,
            (
                campaign_id,
                tick,
                kind,
                summary,
                location_id,
                encounter_id,
                json.dumps(data or {}),
            ),
        ).fetchone()
        values = dict(row)
        values["data"] = json.loads(values.pop("data_json") or "{}")
        return CampaignEvent(**values)

    def add_session_note(self, campaign_id: int, session_num: int, prompt: str, response: str) -> None:
        """Append a note to the session's raw log, creating the row if needed.

        This used to be a bare UPDATE, so on a campaign with no sessions yet it
        matched zero rows. The caller ignored rowcount and returned 200, and the
        only thing that ever created the row was ContinuityKeeper, three LLM
        calls later - so with Ollama down the note was lost for good.
        """
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            conn.execute(
                """
                INSERT INTO sessions (campaign_id, session_num, raw_log)
                VALUES (?, ?, ?)
                ON CONFLICT(campaign_id, session_num) DO UPDATE SET
                    raw_log = SUBSTR(
                        COALESCE(sessions.raw_log, '')
                        || char(10) || char(10) || 'USER: ' || ?
                        || char(10) || 'GM: ' || ?,
                        -?
                    )
                """,
                (
                    campaign_id,
                    session_num,
                    f"USER: {prompt}\nGM: {response}",
                    prompt,
                    response,
                    _RAW_LOG_MAX_CHARS,
                ),
            )

    def search_sessions_lexical(self, query: str, campaign_id: int = 1, limit: int = 5) -> list[dict]:
        """Full-text search across saved session summaries/facts/logs."""
        if not query or not query.strip():
            return []
        match = build_match_query(query)
        if not match:
            return []
        try:
            with self._conn() as conn:
                rows = conn.execute(
                    """
                    SELECT s.campaign_id, s.session_num, s.summary, s.facts_json,
                           substr(s.raw_log, 1, 1200) AS excerpt
                    FROM sessions s
                    JOIN sessions_fts ON sessions_fts.rowid = s.id
                    WHERE sessions_fts MATCH ? AND s.campaign_id = ?
                    ORDER BY bm25(sessions_fts)
                    LIMIT ?
                    """,
                    (match, campaign_id, limit),
                ).fetchall()
        except sqlite3.OperationalError:
            # Defence in depth: build_match_query should make this unreachable,
            # but a MATCH failure must never escape into the GM's tool handler.
            return []
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["facts_json"] = json.loads(d.get("facts_json") or "[]")
            except Exception:
                d["facts_json"] = []
            out.append(d)
        return out

    def get_session_notes(self, campaign_id: int) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT session_num, summary, facts_json FROM sessions WHERE campaign_id = ? ORDER BY session_num",
                (campaign_id,),
            ).fetchall()
            return [
                {
                    "session_num": r["session_num"],
                    "summary": r["summary"],
                    "facts": json.loads(r["facts_json"] or "[]"),
                }
                for r in rows
            ]

    def search_sessions_hybrid(
        self,
        query: str,
        campaign_id: int = 1,
        limit: int = 5,
        embedder: object | None = None,
    ) -> list[dict]:
        bounded_query = (query or "").strip()[:200]
        if not bounded_query or limit <= 0:
            return []
        if not build_match_query(bounded_query):
            return []

        lexical = self.search_sessions_lexical(query, campaign_id=campaign_id, limit=limit)

        try:
            with self._conn() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS session_embeddings (
                        campaign_id INTEGER NOT NULL,
                        session_num INTEGER NOT NULL,
                        content_hash TEXT NOT NULL,
                        vector_blob BLOB NOT NULL,
                        PRIMARY KEY (campaign_id, session_num)
                    )
                    """
                )
                sessions_rows = conn.execute(
                    """
                    SELECT session_num, summary, facts_json, substr(raw_log, 1, 1200) AS excerpt
                    FROM sessions
                    WHERE campaign_id = ?
                    ORDER BY session_num ASC
                    """,
                    (campaign_id,),
                ).fetchall()
                if not sessions_rows:
                    return lexical

                cached_rows = conn.execute(
                    "SELECT session_num, content_hash, vector_blob FROM session_embeddings WHERE campaign_id = ?",
                    (campaign_id,),
                ).fetchall()
                cached_embeddings = {r["session_num"]: (r["content_hash"], r["vector_blob"]) for r in cached_rows}

                active_embedder = embedder
                if active_embedder is None:
                    from app.rag.semantic_spine.ollama import OllamaEmbedder
                    active_embedder = OllamaEmbedder(
                        endpoint=settings.ollama_host,
                        model=settings.semantic_model,
                        dimensions=settings.semantic_dimensions,
                        timeout_s=min(getattr(settings, "semantic_timeout_s", 15.0), 10.0),
                        num_ctx=4096,
                    )

                dim = getattr(active_embedder, "dimensions", settings.semantic_dimensions)
                session_vectors: dict[int, tuple[float, ...]] = {}
                to_embed: list[tuple[int, str, str]] = []

                for row in sessions_rows:
                    s_num = row["session_num"]
                    summary = row["summary"] or ""
                    facts = row["facts_json"] or "[]"
                    excerpt = row["excerpt"] or ""
                    doc_text = f"Session {s_num}: {summary}\nKey facts: {facts}\nEvents: {excerpt}"[:1800]
                    h = hashlib.sha256(doc_text.encode("utf-8")).hexdigest()

                    if s_num in cached_embeddings and cached_embeddings[s_num][0] == h:
                        blob = cached_embeddings[s_num][1]
                        if len(blob) == dim * 4:
                            session_vectors[s_num] = struct.unpack(f"{dim}f", blob)
                            continue

                    to_embed.append((s_num, h, doc_text))

                if to_embed:
                    texts = [t[2] for t in to_embed]
                    vectors = active_embedder.embed(texts, query=False)
                    for (s_num, h, _), vec in zip(to_embed, vectors):
                        session_vectors[s_num] = vec
                        blob = struct.pack(f"{len(vec)}f", *vec)
                        conn.execute(
                            """
                            INSERT INTO session_embeddings (campaign_id, session_num, content_hash, vector_blob)
                            VALUES (?, ?, ?, ?)
                            ON CONFLICT(campaign_id, session_num) DO UPDATE SET
                                content_hash = excluded.content_hash,
                                vector_blob = excluded.vector_blob
                            """,
                            (campaign_id, s_num, h, blob),
                        )
                    conn.commit()

                query_vec = active_embedder.embed([bounded_query], query=True)[0]
                scored: list[tuple[int, float]] = []
                for s_num, s_vec in session_vectors.items():
                    dot = sum(a * b for a, b in zip(query_vec, s_vec))
                    scored.append((s_num, dot))
                scored.sort(key=lambda x: -x[1])

                session_dict = {}
                for row in sessions_rows:
                    d = dict(row)
                    d["campaign_id"] = campaign_id
                    try:
                        d["facts_json"] = json.loads(d.get("facts_json") or "[]")
                    except Exception:
                        d["facts_json"] = []
                    session_dict[row["session_num"]] = d

                rrf_scores: dict[int, float] = {}
                rrf_k = 60
                for rank, hit in enumerate(lexical, 1):
                    s_num = hit["session_num"]
                    rrf_scores[s_num] = rrf_scores.get(s_num, 0.0) + 1.0 / (rrf_k + rank)

                for rank, (s_num, _) in enumerate(scored, 1):
                    rrf_scores[s_num] = rrf_scores.get(s_num, 0.0) + 0.8 / (rrf_k + rank)

                fused_order = sorted(rrf_scores.keys(), key=lambda s: -rrf_scores[s])
                return [session_dict[s_num] for s_num in fused_order if s_num in session_dict][:limit]
        except Exception:
            logger.warning("Semantic campaign recall failed, falling back to lexical FTS5", exc_info=True)
            return lexical

    def append_event(
        self,
        campaign_id: int,
        kind: str,
        *,
        tick: int | None = None,
        summary: str = "",
        location_id: int | None = None,
        encounter_id: int | None = None,
        data: dict | None = None,
    ) -> CampaignEvent:
        """Append one immutable event at ``tick`` (default: current world tick)."""
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            if tick is None:
                tick = self._world_tick_on_conn(conn, campaign_id)
            return self._append_event_on_conn(
                conn,
                campaign_id,
                kind,
                tick=int(tick),
                summary=summary,
                location_id=location_id,
                encounter_id=encounter_id,
                data=data,
            )

    def get_latest_session(self, campaign_id: int) -> Session | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE campaign_id = ? ORDER BY session_num DESC LIMIT 1",
                (campaign_id,),
            ).fetchone()
            if not row:
                return None
            values = dict(row)
            # pop unconditionally: leaving it inside the conditional meant a
            # NULL facts_json skipped the pop and leaked into Session(**values)
            # as an unexpected keyword argument.
            raw_facts = values.pop("facts_json", None)
            values["facts"] = json.loads(raw_facts) if raw_facts else []
            return Session(**values)

    def update_solo_state(
        self,
        campaign_id: int,
        *,
        phase: str | None = None,
        round_num: int | None = None,
        current_location_id: int | None = None,
        active_combatant_id: int | None = None,
        turn_order: list[int] | None = None,
        world_tick: int | None = None,
        clear_active: bool = False,
    ) -> SoloState:
        """Patch solo_state fields; only the given fields change."""
        state = self.ensure_solo_state(campaign_id)
        new_phase = phase if phase is not None else state.phase
        new_round = round_num if round_num is not None else state.round_num
        new_location = (
            current_location_id
            if current_location_id is not None
            else state.current_location_id
        )
        new_active = (
            None
            if clear_active
            else (
                active_combatant_id
                if active_combatant_id is not None
                else state.active_combatant_id
            )
        )
        new_order = turn_order if turn_order is not None else (state.turn_order or [])
        new_tick = world_tick if world_tick is not None else state.world_tick
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE solo_state SET phase = ?, round_num = ?,
                    current_location_id = ?, active_combatant_id = ?,
                    turn_order_json = ?, world_tick = ?
                WHERE campaign_id = ?
                """,
                (
                    new_phase,
                    new_round,
                    new_location,
                    new_active,
                    json.dumps(new_order),
                    new_tick,
                    campaign_id,
                ),
            )
        return SoloState(
            campaign_id=campaign_id,
            phase=new_phase,
            round_num=new_round,
            current_location_id=new_location,
            active_combatant_id=new_active,
            turn_order=new_order,
            next_turn_num=state.next_turn_num,
            world_tick=new_tick,
        )

    def ensure_solo_state(self, campaign_id: int) -> SoloState:
        """Create the solo_state row if missing, else return the existing one."""
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            conn.execute(
                """
                INSERT INTO solo_state (campaign_id)
                VALUES (?)
                ON CONFLICT(campaign_id) DO NOTHING
                """,
                (campaign_id,),
            )
            row = conn.execute(
                "SELECT * FROM solo_state WHERE campaign_id = ?", (campaign_id,)
            ).fetchone()
            values = dict(row)
            values["turn_order"] = json.loads(values.pop("turn_order_json") or "[]")
            values.pop("created_at", None)
            values.pop("updated_at", None)
            return SoloState(**values)

    def insert_session_notes(self, campaign_id: int, notes: list[tuple]) -> int:
        """Bulk-insert session notes in a single transaction.

        `notes` is a list of (session_num, note_type, content) tuples, already
        int/str-validated by the caller. This replaces a loop that opened one
        sqlite connection per row, so restoring a 500-note campaign went from
        500 connect/commit/close cycles to 1.
        """
        if not notes:
            return 0
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            conn.executemany(
                "INSERT INTO session_notes (campaign_id, session_num, note_type, content)"
                " VALUES (?, ?, ?, ?)",
                [(campaign_id, sn, nt, content) for sn, nt, content in notes],
            )
        return len(notes)

    @staticmethod
    def _world_tick_on_conn(conn, campaign_id: int) -> int:
        row = conn.execute(
            "SELECT world_tick FROM solo_state WHERE campaign_id = ?",
            (campaign_id,),
        ).fetchone()
        return int(row["world_tick"]) if row else 0

    def add_decision(
        self,
        campaign_id: int,
        session_num: int,
        decision: str,
        context: str | None = None,
        consequences: list[str] | None = None,
        made_by: str | None = None,
    ) -> int:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            cur = conn.execute(
                """
                INSERT INTO player_decisions (campaign_id, session_num, decision, context, consequences_json, made_by)
                VALUES (?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (
                    campaign_id,
                    session_num,
                    decision,
                    context,
                    json.dumps(consequences or []),
                    made_by,
                ),
            )
            return cur.fetchone()[0]

    def save_session(
        self,
        campaign_id: int,
        session_num: int,
        summary: str,
        facts: list[dict],
        raw_log: str,
    ) -> None:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            conn.execute(
                """
                INSERT INTO sessions (campaign_id, session_num, summary, facts_json, raw_log)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(campaign_id, session_num) DO UPDATE SET
                    summary = excluded.summary,
                    facts_json = excluded.facts_json,
                    raw_log = excluded.raw_log,
                    ended_at = datetime('now')
                """,
                (
                    campaign_id,
                    session_num,
                    summary,
                    json.dumps(facts),
                    raw_log,
                ),
            )

    def search_sessions(
        self,
        query: str,
        campaign_id: int = 1,
        limit: int = 5,
        embedder: object | None = None,
    ) -> list[dict]:
        """Recall past sessions. Uses semantic hybrid search when enabled, with lexical fallback."""
        if getattr(settings, "semantic_recall_enabled", False) or getattr(settings, "semantic_enabled", False):
            return self.search_sessions_hybrid(query, campaign_id=campaign_id, limit=limit, embedder=embedder)
        return self.search_sessions_lexical(query, campaign_id=campaign_id, limit=limit)

    def insert_sessions_batch(self, campaign_id: int, sessions: list[dict]) -> int:
        """Upsert sessions over ONE connection, keeping the FTS index in sync.

        `sessions` is a list of dicts with keys session_num, summary, facts,
        raw_log. The statement is the same INSERT...ON CONFLICT DO UPDATE as
        save_session, so the schema's sessions_fts AFTER INSERT and AFTER UPDATE
        triggers fire exactly as before - that is what keeps imported sessions
        immediately searchable through search_sessions.
        """
        if not sessions:
            return 0
        written = 0
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            for session in sessions:
                conn.execute(
                    """
                    INSERT INTO sessions (campaign_id, session_num, summary, facts_json, raw_log)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(campaign_id, session_num) DO UPDATE SET
                        summary = excluded.summary,
                        facts_json = excluded.facts_json,
                        raw_log = excluded.raw_log,
                        ended_at = datetime('now')
                    """,
                    (
                        campaign_id,
                        session["session_num"],
                        session.get("summary", ""),
                        json.dumps(session.get("facts") or []),
                        session.get("raw_log", ""),
                    ),
                )
                written += 1
        return written

    def list_events(
        self,
        campaign_id: int,
        *,
        limit: int = 50,
        since_tick: int | None = None,
        location_id: int | None = None,
        encounter_id: int | None = None,
        kind: str | None = None,
    ) -> list[CampaignEvent]:
        """Return the most recent events, ordered oldest-first for replay."""
        limit = max(1, min(int(limit), 200))
        clauses = ["campaign_id = ?"]
        params: list[object] = [campaign_id]
        if since_tick is not None:
            clauses.append("tick >= ?")
            params.append(int(since_tick))
        if location_id is not None:
            clauses.append("location_id = ?")
            params.append(int(location_id))
        if encounter_id is not None:
            clauses.append("encounter_id = ?")
            params.append(int(encounter_id))
        if kind is not None:
            clauses.append("kind = ?")
            params.append(kind)
        params.append(limit)
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM campaign_events WHERE "
                + " AND ".join(clauses)
                + " ORDER BY tick DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
            events = []
            for row in rows:
                values = dict(row)
                values["data"] = json.loads(values.pop("data_json") or "{}")
                events.append(CampaignEvent(**values))
            events.reverse()
            return events
