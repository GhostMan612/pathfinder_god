# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import json
from dataclasses import fields

from .base import *


class WorldRepo(BaseRepository):
    def get_npcs(self, campaign_id: int) -> list[NPC]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, campaign_id, name, alias, role, level, ancestry,"
                " class, location_id, disposition, notes, first_seen_session,"
                " last_seen_session FROM npcs WHERE campaign_id = ? ORDER BY name",
                (campaign_id,),
            ).fetchall()
            return [self._npc_from_row(dict(r)) for r in rows]

    def upsert_quest(
        self,
        campaign_id: int,
        name: str,
        status: str = "active",
        giver_name: str | None = None,
        description: str | None = None,
        objectives: list[dict] | None = None,
        rewards: list[dict] | None = None,
        session_num: int | None = None,
    ) -> int:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            giver_id = None
            if giver_name:
                row = conn.execute(
                    "SELECT id FROM npcs WHERE campaign_id = ? AND name = ?",
                    (campaign_id, giver_name),
                ).fetchone()
                giver_id = row[0] if row else None

            cur = conn.execute(
                """
                INSERT INTO quests (campaign_id, name, status, giver_id, description,
                                   objectives_json, rewards_json, started_session)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(campaign_id, name) DO UPDATE SET
                    status = excluded.status,
                    giver_id = excluded.giver_id,
                    description = excluded.description,
                    objectives_json = excluded.objectives_json,
                    rewards_json = excluded.rewards_json,
                    updated_at = datetime('now')
                RETURNING id
                """,
                (
                    campaign_id,
                    name,
                    status,
                    giver_id,
                    description,
                    json.dumps(objectives or []),
                    json.dumps(rewards or []),
                    session_num,
                ),
            )
            return cur.fetchone()[0]

    def upsert_npc(
        self,
        campaign_id: int,
        name: str,
        alias: str | None = None,
        role: str = "unknown",
        level: int | None = None,
        ancestry: str | None = None,
        class_: str | None = None,
        location_id: int | None = None,
        disposition: str = "unknown",
        notes: str | None = None,
        session_num: int | None = None,
    ) -> int:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)

            cur = conn.execute(
                """
                INSERT INTO npcs (campaign_id, name, alias, role, level, ancestry, class,
                                 location_id, disposition, notes, first_seen_session, last_seen_session)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(campaign_id, name) DO UPDATE SET
                    alias = excluded.alias,
                    role = excluded.role,
                    level = excluded.level,
                    ancestry = excluded.ancestry,
                    class = excluded.class,
                    location_id = COALESCE(excluded.location_id, npcs.location_id),
                    disposition = excluded.disposition,
                    notes = excluded.notes,
                    last_seen_session = excluded.last_seen_session,
                    updated_at = datetime('now')
                RETURNING id
                """,
                (
                    campaign_id,
                    name,
                    alias,
                    role,
                    level,
                    ancestry,
                    class_,
                    location_id,
                    disposition,
                    notes,
                    session_num,
                    session_num,
                ),
            )
            return cur.fetchone()[0]

    def get_npc(self, campaign_id: int, name: str) -> NPC | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM npcs WHERE campaign_id = ? AND name = ?",
                (campaign_id, name),
            ).fetchone()
            return self._npc_from_row(dict(row)) if row else None

    def upsert_item(
        self,
        campaign_id: int,
        name: str,
        type_: str = "other",
        level: int | None = None,
        traits: list[str] | None = None,
        holder_name: str | None = None,
        location_name: str | None = None,
        notes: str | None = None,
        session_num: int | None = None,
    ) -> int:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            holder_id = None
            if holder_name:
                row = conn.execute(
                    "SELECT id FROM npcs WHERE campaign_id = ? AND name = ?",
                    (campaign_id, holder_name),
                ).fetchone()
                holder_id = row[0] if row else None

            location_id = None
            if location_name:
                row = conn.execute(
                    "SELECT id FROM locations WHERE campaign_id = ? AND name = ?",
                    (campaign_id, location_name),
                ).fetchone()
                location_id = row[0] if row else None

            cur = conn.execute(
                """
                INSERT INTO items (campaign_id, name, type, level, traits_json, holder_id, location_id, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(campaign_id, name) DO UPDATE SET
                    type = excluded.type,
                    level = excluded.level,
                    traits_json = excluded.traits_json,
                    holder_id = excluded.holder_id,
                    location_id = excluded.location_id,
                    notes = excluded.notes,
                    updated_at = datetime('now')
                RETURNING id
                """,
                (
                    campaign_id,
                    name,
                    type_,
                    level,
                    json.dumps(traits or []),
                    holder_id,
                    location_id,
                    notes,
                ),
            )
            return cur.fetchone()[0]

    def get_location(self, campaign_id: int, location_id: int) -> Location | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM locations WHERE campaign_id = ? AND id = ?",
                (campaign_id, location_id),
            ).fetchone()
            return self._location_from_row(dict(row)) if row else None

    def get_locations(self, campaign_id: int) -> list[Location]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM locations WHERE campaign_id = ? ORDER BY name",
                (campaign_id,),
            ).fetchall()
            return [self._location_from_row(dict(r)) for r in rows]

    def upsert_entities_batch(
        self,
        campaign_id: int,
        npcs: list[dict] | None = None,
        locations: list[dict] | None = None,
        items: list[dict] | None = None,
        quests: list[dict] | None = None,
    ) -> dict[str, int]:
        """Upsert a whole extracted entity set over ONE connection.

        Each entity type is written with its own INSERT...ON CONFLICT
        statement, but the whole batch shares a single connection and a single
        commit. Ordering matters and is preserved: locations before items so a
        item can resolve location_name, and npcs before both so an item can
        resolve holder_name. That is why this is not executemany - each row's
        SQL depends on rows written earlier in the same batch.
        """
        counts = {"npcs": 0, "locations": 0, "items": 0, "quests": 0}
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)

            for loc in locations or []:
                name = str(loc.get("name") or "").strip()
                if not name:
                    continue
                parent_id = None
                parent_name = loc.get("parent_name")
                if parent_name:
                    prow = conn.execute(
                        "SELECT id FROM locations WHERE campaign_id = ? AND name = ?",
                        (campaign_id, parent_name),
                    ).fetchone()
                    parent_id = prow[0] if prow else None
                conn.execute(
                    """
                    INSERT INTO locations (campaign_id, name, type, parent_id, description, facts_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(campaign_id, name) DO UPDATE SET
                        type = excluded.type,
                        parent_id = excluded.parent_id,
                        description = excluded.description,
                        updated_at = datetime('now')
                    """,
                    (
                        campaign_id,
                        name,
                        loc.get("type") or "other",
                        parent_id,
                        loc.get("description"),
                        json.dumps({}),
                    ),
                )
                counts["locations"] += 1

            for npc in npcs or []:
                name = str(npc.get("name") or "").strip()
                if not name:
                    continue
                conn.execute(
                    """
                    INSERT INTO npcs (campaign_id, name, alias, role, level, ancestry, class,
                                      disposition, notes, first_seen_session, last_seen_session)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(campaign_id, name) DO UPDATE SET
                        alias = excluded.alias, role = excluded.role,
                        level = excluded.level, ancestry = excluded.ancestry,
                        class = excluded.class, disposition = excluded.disposition,
                        notes = excluded.notes,
                        last_seen_session = excluded.last_seen_session,
                        updated_at = datetime('now')
                    """,
                    (
                        campaign_id,
                        name,
                        npc.get("alias"),
                        npc.get("role") or "unknown",
                        npc.get("level"),
                        npc.get("ancestry"),
                        npc.get("class_") or npc.get("class"),
                        npc.get("disposition") or "unknown",
                        npc.get("notes"),
                        npc.get("session_num"),
                        npc.get("session_num"),
                    ),
                )
                counts["npcs"] += 1

            for item in items or []:
                name = str(item.get("name") or "").strip()
                if not name:
                    continue
                holder_id = None
                if item.get("holder_name"):
                    row = conn.execute(
                        "SELECT id FROM npcs WHERE campaign_id = ? AND name = ?",
                        (campaign_id, item["holder_name"]),
                    ).fetchone()
                    holder_id = row[0] if row else None
                location_id = None
                if item.get("location_name"):
                    row = conn.execute(
                        "SELECT id FROM locations WHERE campaign_id = ? AND name = ?",
                        (campaign_id, item["location_name"]),
                    ).fetchone()
                    location_id = row[0] if row else None
                conn.execute(
                    """
                    INSERT INTO items (campaign_id, name, type, level, traits_json,
                                       holder_id, location_id, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(campaign_id, name) DO UPDATE SET
                        type = excluded.type, level = excluded.level,
                        traits_json = excluded.traits_json,
                        holder_id = excluded.holder_id,
                        location_id = excluded.location_id,
                        notes = excluded.notes,
                        updated_at = datetime('now')
                    """,
                    (
                        campaign_id,
                        name,
                        item.get("type") or "other",
                        item.get("level"),
                        json.dumps(item.get("traits") or []),
                        holder_id,
                        location_id,
                        item.get("notes"),
                    ),
                )
                counts["items"] += 1

            for quest in quests or []:
                name = str(quest.get("name") or "").strip()
                if not name:
                    continue
                giver_id = None
                if quest.get("giver_name"):
                    row = conn.execute(
                        "SELECT id FROM npcs WHERE campaign_id = ? AND name = ?",
                        (campaign_id, quest["giver_name"]),
                    ).fetchone()
                    giver_id = row[0] if row else None
                conn.execute(
                    """
                    INSERT INTO quests (campaign_id, name, status, giver_id, description,
                                        objectives_json, rewards_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(campaign_id, name) DO UPDATE SET
                        status = excluded.status, giver_id = excluded.giver_id,
                        description = excluded.description,
                        objectives_json = excluded.objectives_json,
                        rewards_json = excluded.rewards_json,
                        updated_at = datetime('now')
                    """,
                    (
                        campaign_id,
                        name,
                        quest.get("status") or "active",
                        giver_id,
                        quest.get("description"),
                        json.dumps(quest.get("objectives") or []),
                        json.dumps(quest.get("rewards") or []),
                    ),
                )
                counts["quests"] += 1

        return counts

    def get_npc_by_id(self, campaign_id: int, npc_id: int) -> NPC | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM npcs WHERE campaign_id = ? AND id = ?",
                (campaign_id, npc_id),
            ).fetchone()
            return self._npc_from_row(dict(row)) if row else None

    def get_items(
        self, campaign_id: int, location_id: int | None = None
    ) -> list[dict]:
        """Return campaign item rows, optionally narrowed to one location.

        Door keys and loot claims need the item table, not just the GM context
        snapshot. Returning plain dicts keeps the existing repository style
        (the item rows are consumed as JSON by the turn layer).
        """
        with self._conn() as conn:
            if location_id is None:
                rows = conn.execute(
                    "SELECT * FROM items WHERE campaign_id = ? ORDER BY name",
                    (campaign_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM items WHERE campaign_id = ? AND location_id = ?"
                    " ORDER BY name",
                    (campaign_id, location_id),
                ).fetchall()
            return [dict(r) for r in rows]

    def set_quest_objective(
        self, campaign_id: int, quest_name: str, objective_description: str
    ) -> dict | None:
        """Mark one objective of a quest completed; complete the quest when all are done.

        Returns {"quest": name, "objective": description, "quest_completed": bool}
        or None when the quest/objective was not found. Objective matching is
        case-insensitive substring on the objective description.
        """
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM quests WHERE campaign_id = ? AND name = ?",
                (campaign_id, quest_name),
            ).fetchone()
            if not row:
                return None
            values = dict(row)
            objectives = json.loads(values.get("objectives_json") or "[]")
            needle = objective_description.strip().lower()
            matched = False
            for obj in objectives:
                if not isinstance(obj, dict):
                    continue
                desc = str(obj.get("description", ""))
                if needle and needle in desc.lower():
                    obj["completed"] = True
                    matched = True
            if not matched:
                return None
            all_done = bool(objectives) and all(
                bool(o.get("completed")) for o in objectives if isinstance(o, dict)
            )
            status = "completed" if all_done else values.get("status", "active")
            conn.execute(
                """
                UPDATE quests SET objectives_json = ?, status = ?,
                    completed_session = CASE WHEN ? = 'completed'
                        THEN COALESCE(completed_session, 1) ELSE completed_session END,
                    updated_at = datetime('now')
                WHERE campaign_id = ? AND name = ?
                """,
                (json.dumps(objectives), status, status, campaign_id, quest_name),
            )
            return {
                "quest": quest_name,
                "objective": objective_description,
                "quest_completed": all_done,
            }

    @staticmethod
    def _location_from_row(row: dict) -> Location:
        values = dict(row)
        values["facts"] = json.loads(values.pop("facts_json") or "[]")
        values.pop("created_at", None)
        values.pop("updated_at", None)
        return Location(**values)

    def get_quests(self, campaign_id: int) -> list[Quest]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM quests WHERE campaign_id = ? ORDER BY name",
                (campaign_id,),
            ).fetchall()
            out = []
            for r in rows:
                values = dict(r)
                values["objectives"] = json.loads(values.pop("objectives_json") or "[]")
                values["rewards"] = json.loads(values.pop("rewards_json") or "[]")
                values.pop("created_at", None)
                values.pop("updated_at", None)
                out.append(Quest(**values))
            return out

    @staticmethod
    def _npc_from_row(row: dict) -> NPC:
        known = {f.name for f in fields(NPC)}
        values = dict(row)
        values["class_"] = values.pop("class", None)
        return NPC(**{k: v for k, v in values.items() if k in known})

    def upsert_location(
        self,
        campaign_id: int,
        name: str,
        type_: str = "other",
        parent_name: str | None = None,
        description: str | None = None,
        session_num: int | None = None,
    ) -> int:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            parent_id = None
            if parent_name:
                prow = conn.execute(
                    "SELECT id FROM locations WHERE campaign_id = ? AND name = ?",
                    (campaign_id, parent_name),
                ).fetchone()
                parent_id = prow[0] if prow else None

            facts_json = json.dumps({})
            cur = conn.execute(
                """
                INSERT INTO locations (campaign_id, name, type, parent_id, description, facts_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(campaign_id, name) DO UPDATE SET
                    type = excluded.type,
                    parent_id = excluded.parent_id,
                    description = excluded.description,
                    updated_at = datetime('now')
                RETURNING id
                """,
                (campaign_id, name, type_, parent_id, description, facts_json),
            )
            return cur.fetchone()[0]

    def get_active_quests(self, campaign_id: int) -> list[Quest]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM quests WHERE campaign_id = ? AND status = 'active' ORDER BY name",
                (campaign_id,),
            ).fetchall()
            out = []
            for r in rows:
                values = dict(r)
                values["objectives"] = json.loads(values.pop("objectives_json") or "[]")
                values["rewards"] = json.loads(values.pop("rewards_json") or "[]")
                values.pop("created_at", None)
                values.pop("updated_at", None)
                out.append(Quest(**values))
            return out
