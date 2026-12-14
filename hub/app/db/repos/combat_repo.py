# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import json

from app.agents.encounter_state import (
    TERMINAL_STATUSES,
    validate_kind,
    validate_status,
    validate_transition,
)

from .base import *


class CombatRepo(BaseRepository):
    def create_encounter(
        self,
        campaign_id: int,
        kind: str,
        *,
        summary: str = "",
        state: dict | None = None,
        seed: int | None = None,
        status: str = "pending",
        location_id: int | None = None,
    ) -> Encounter:
        """Create an encounter in ``pending`` (or explicitly ``active``) state.

        When ``location_id`` is omitted the encounter attaches to the party's
        current location, so every encounter is a node on the breadcrumb trail.
        Creation appends an ``encounter_created`` event at the current tick.
        """
        validate_kind(kind)
        validate_status(status)
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            if location_id is not None:
                self._require_location(conn, campaign_id, location_id)
            else:
                row = conn.execute(
                    "SELECT current_location_id FROM solo_state "
                    "WHERE campaign_id = ?",
                    (campaign_id,),
                ).fetchone()
                location_id = row["current_location_id"] if row else None
            if status == "active":
                active = conn.execute(
                    "SELECT id FROM encounters "
                    "WHERE campaign_id = ? AND status = 'active'",
                    (campaign_id,),
                ).fetchone()
                if active is not None:
                    raise ValueError(
                        f"campaign {campaign_id} already has an active encounter"
                    )
            try:
                row = conn.execute(
                    """
                    INSERT INTO encounters
                        (campaign_id, location_id, kind, status, summary,
                         state_json, seed)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    RETURNING *
                    """,
                    (
                        campaign_id,
                        location_id,
                        kind,
                        status,
                        summary,
                        json.dumps(state or {}),
                        seed,
                    ),
                ).fetchone()
            except sqlite3.IntegrityError as exc:
                raise ValueError(
                    f"campaign {campaign_id} already has an active encounter"
                ) from exc
            encounter = self._encounter_from_row(dict(row))
            self._append_event_on_conn(
                conn,
                campaign_id,
                "encounter_created",
                tick=self._world_tick_on_conn(conn, campaign_id),
                summary=summary or f"{kind.title()} encounter created",
                location_id=location_id,
                encounter_id=encounter.id,
                data={"kind": kind, "status": status},
            )
            return encounter

    def get_recent_turns(self, campaign_id: int, limit: int = 10) -> list[CampaignTurn]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM campaign_turns WHERE campaign_id = ?"
                " ORDER BY turn_num DESC LIMIT ?",
                (campaign_id, limit),
            ).fetchall()
            out = []
            for r in rows:
                values = dict(r)
                values["outcome"] = json.loads(values.pop("outcome_json") or "{}")
                values["dice"] = json.loads(values.pop("dice_json") or "[]")
                values.pop("created_at", None)
                out.append(CampaignTurn(**values))
            return list(reversed(out))

    def get_combatants(self, campaign_id: int, active_only: bool = False) -> list[Combatant]:
        with self._conn() as conn:
            sql = "SELECT * FROM combatants WHERE campaign_id = ?"
            if active_only:
                sql += " AND is_active = 1"
            sql += " ORDER BY turn_order, id"
            rows = conn.execute(sql, (campaign_id,)).fetchall()
            return [self._combatant_from_row(dict(r)) for r in rows]

    def get_next_turn_num(self, campaign_id: int) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(turn_num), 0) FROM campaign_turns WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()
            return (row[0] if row else 0) + 1

    def upsert_combatant(
        self,
        campaign_id: int,
        name: str,
        kind: str = "monster",
        hp: int = 1,
        max_hp: int = 1,
        temp_hp: int = 0,
        ac: int = 10,
        initiative: int = 0,
        conditions: list[dict] | None = None,
        turn_order: int = 0,
        is_active: bool = True,
    ) -> int:
        """Insert or refresh the single combatant row for (campaign_id, name).

        Heroes are unique by name, so re-adding a hero refreshes its row.
        Monsters must NOT use this: several monsters may share a name, so
        start_combat inserts them with add_combatant instead. (The old
        UNIQUE(campaign_id, name) + ON CONFLICT upsert silently overwrote
        the first monster whenever a duplicate name was added.)
        """
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            existing = conn.execute(
                "SELECT id FROM combatants WHERE campaign_id = ? AND name = ? "
                "ORDER BY id LIMIT 1",
                (campaign_id, name),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    """
                    UPDATE combatants SET kind = ?, hp = ?, max_hp = ?, temp_hp = ?,
                        ac = ?, initiative = ?, conditions_json = ?,
                        is_active = ?, turn_order = ?, updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (
                        kind,
                        max(0, hp),
                        max(1, max_hp),
                        max(0, temp_hp),
                        ac,
                        initiative,
                        json.dumps(conditions or []),
                        1 if is_active else 0,
                        turn_order,
                        existing[0],
                    ),
                )
                return existing[0]
            return self._insert_combatant(
                conn,
                campaign_id,
                name,
                kind,
                hp,
                max_hp,
                temp_hp,
                ac,
                initiative,
                conditions,
                turn_order,
                is_active,
            )

    def update_combatant(
        self,
        combatant_id: int,
        *,
        hp: int | None = None,
        temp_hp: int | None = None,
        conditions: list[dict] | None = None,
        initiative: int | None = None,
        ac: int | None = None,
        turn_order: int | None = None,
        is_active: bool | None = None,
    ) -> Combatant | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM combatants WHERE id = ?", (combatant_id,)
            ).fetchone()
            if not row:
                return None
            current = self._combatant_from_row(dict(row))
            new_hp = max(0, hp) if hp is not None else current.hp
            new_temp = max(0, temp_hp) if temp_hp is not None else current.temp_hp
            new_conds = conditions if conditions is not None else (current.conditions or [])
            if ac is not None and (type(ac) is not int or ac <= 0):
                raise ValueError("combatant AC must be a positive integer")
            new_ac = ac if ac is not None else current.ac
            new_init = initiative if initiative is not None else current.initiative
            new_order = turn_order if turn_order is not None else current.turn_order
            new_active = is_active if is_active is not None else current.is_active
            conn.execute(
                """
                UPDATE combatants SET hp = ?, temp_hp = ?, conditions_json = ?,
                    ac = ?, initiative = ?, turn_order = ?, is_active = ?
                WHERE id = ?
                """,
                (
                    new_hp,
                    new_temp,
                    json.dumps(new_conds),
                    new_ac,
                    new_init,
                    new_order,
                    1 if new_active else 0,
                    combatant_id,
                ),
            )
            return Combatant(
                id=current.id,
                campaign_id=current.campaign_id,
                name=current.name,
                kind=current.kind,
                hp=new_hp,
                max_hp=current.max_hp,
                temp_hp=new_temp,
                ac=new_ac,
                initiative=new_init,
                conditions=new_conds,
                is_active=new_active,
                turn_order=new_order,
            )

    def add_combatant(
        self,
        campaign_id: int,
        name: str,
        kind: str = "monster",
        hp: int = 1,
        max_hp: int = 1,
        temp_hp: int = 0,
        ac: int = 10,
        initiative: int = 0,
        conditions: list[dict] | None = None,
        turn_order: int = 0,
        is_active: bool = True,
    ) -> int:
        """Always insert a new combatant row, even if the name already exists.

        Use for monsters: an encounter may field several creatures with the
        same name, and each one needs its own HP/AC/initiative row.
        """
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            return self._insert_combatant(
                conn,
                campaign_id,
                name,
                kind,
                hp,
                max_hp,
                temp_hp,
                ac,
                initiative,
                conditions,
                turn_order,
                is_active,
            )

    def clear_combatants(self, campaign_id: int) -> None:
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM combatants WHERE campaign_id = ?", (campaign_id,)
            )

    def resolve_active_encounter(
        self,
        campaign_id: int,
        status: str = "resolved",
        *,
        summary: str | None = None,
        state: dict | None = None,
    ) -> Encounter | None:
        """Resolve the campaign's active encounter, if one exists."""
        active = self.get_active_encounter(campaign_id)
        if active is None:
            return None
        return self.transition_encounter(
            campaign_id, active.id, status, summary=summary, state=state
        )

    def abandon_active_encounter(
        self, campaign_id: int, *, summary: str | None = None
    ) -> Encounter | None:
        """Abandon the campaign's active encounter, if one exists."""
        active = self.get_active_encounter(campaign_id)
        if active is None:
            return None
        return self.transition_encounter(
            campaign_id, active.id, "abandoned", summary=summary
        )

    def get_encounter(self, campaign_id: int, encounter_id: int) -> Encounter | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM encounters WHERE campaign_id = ? AND id = ?",
                (campaign_id, encounter_id),
            ).fetchone()
            return self._encounter_from_row(dict(row)) if row else None

    def transition_encounter(
        self,
        campaign_id: int,
        encounter_id: int,
        status: str,
        *,
        summary: str | None = None,
        state: dict | None = None,
        instant: bool = False,
    ) -> Encounter:
        """Apply one validated lifecycle transition to an existing encounter.

        ``instant=True`` resolves a pending trap directly to a terminal state
        without activating it, so a one-roll hazard never waits behind the
        active-encounter invariant. The event is logged as ``hazard_resolved``.
        """
        validate_status(status)
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM encounters WHERE campaign_id = ? AND id = ?",
                (campaign_id, encounter_id),
            ).fetchone()
            if row is None:
                raise ValueError(
                    f"no encounter {encounter_id} in campaign {campaign_id}"
                )
            current = self._encounter_from_row(dict(row))
            validate_transition(
                current.status, status, kind=current.kind, instant=instant
            )

            new_summary = summary if summary is not None else current.summary
            new_state = state if state is not None else current.state
            assignments = [
                "status = ?",
                "summary = ?",
                "state_json = ?",
                "updated_at = datetime('now')",
            ]
            params: list[object] = [
                status,
                new_summary,
                json.dumps(new_state),
            ]
            if status in TERMINAL_STATUSES:
                assignments.append("resolved_at = datetime('now')")
            params.extend([campaign_id, encounter_id])
            try:
                conn.execute(
                    f"UPDATE encounters SET {', '.join(assignments)} "
                    "WHERE campaign_id = ? AND id = ?",
                    params,
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(
                    f"campaign {campaign_id} already has an active encounter"
                ) from exc
            row = conn.execute(
                "SELECT * FROM encounters WHERE campaign_id = ? AND id = ?",
                (campaign_id, encounter_id),
            ).fetchone()
            updated = self._encounter_from_row(dict(row))
            event_data = {
                "kind": updated.kind,
                "from": current.status,
                "to": status,
            }
            if instant:
                event_data["instant"] = True
            self._append_event_on_conn(
                conn,
                campaign_id,
                "hazard_resolved" if instant else "encounter_transition",
                tick=self._world_tick_on_conn(conn, campaign_id),
                summary=new_summary or f"{updated.kind.title()} {status}",
                location_id=updated.location_id,
                encounter_id=updated.id,
                data=event_data,
            )
            return updated

    @staticmethod
    def _encounter_from_row(row: dict) -> Encounter:
        values = dict(row)
        values["state"] = json.loads(values.pop("state_json") or "{}")
        values.pop("created_at", None)
        values.pop("updated_at", None)
        return Encounter(**values)

    def attach_encounter_map(
        self,
        campaign_id: int,
        encounter_id: int,
        map_state: dict,
    ) -> Encounter:
        """Store the generated battle map on an encounter without changing status.

        The map is part of the encounter's state (not the transient HTTP
        response): the client can reopen the encounter and still find the grid,
        token cells, and encounter/combatant links. Existing state keys are
        preserved so this cannot erase round or roster metadata.
        """
        if not isinstance(map_state, dict):
            raise TypeError("encounter map state must be an object")
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM encounters WHERE campaign_id = ? AND id = ?",
                (campaign_id, encounter_id),
            ).fetchone()
            if row is None:
                raise ValueError(
                    f"no encounter {encounter_id} in campaign {campaign_id}"
                )
            current = self._encounter_from_row(dict(row))
            state = dict(current.state)
            state["map"] = map_state
            # The 3D stage reads state.scene without a second fetch. It is the
            # same object persisted under state.map.scene, not a second scene
            # path.
            if isinstance(map_state.get("scene"), dict):
                state["scene"] = map_state["scene"]
            conn.execute(
                "UPDATE encounters SET state_json = ?, "
                "updated_at = datetime('now') "
                "WHERE campaign_id = ? AND id = ?",
                (json.dumps(state), campaign_id, encounter_id),
            )
            row = conn.execute(
                "SELECT * FROM encounters WHERE campaign_id = ? AND id = ?",
                (campaign_id, encounter_id),
            ).fetchone()
            return self._encounter_from_row(dict(row))

    @staticmethod
    def _insert_combatant(
        conn,
        campaign_id: int,
        name: str,
        kind: str,
        hp: int,
        max_hp: int,
        temp_hp: int,
        ac: int,
        initiative: int,
        conditions: list[dict] | None,
        turn_order: int,
        is_active: bool,
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO combatants (campaign_id, name, kind, hp, max_hp, temp_hp,
                                   ac, initiative, conditions_json, is_active, turn_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                campaign_id,
                name,
                kind,
                max(0, hp),
                max(1, max_hp),
                max(0, temp_hp),
                ac,
                initiative,
                json.dumps(conditions or []),
                1 if is_active else 0,
                turn_order,
            ),
        )
        return cur.lastrowid

    def list_encounters(self, campaign_id: int, limit: int = 50) -> list[Encounter]:
        limit = max(1, min(int(limit), 200))
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM encounters WHERE campaign_id = ? "
                "ORDER BY id DESC LIMIT ?",
                (campaign_id, limit),
            ).fetchall()
            return [self._encounter_from_row(dict(row)) for row in rows]

    def get_combatant(self, campaign_id: int, combatant_id: int) -> Combatant | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM combatants WHERE campaign_id = ? AND id = ?",
                (campaign_id, combatant_id),
            ).fetchone()
            return self._combatant_from_row(dict(row)) if row else None

    def record_turn(
        self,
        campaign_id: int,
        turn_num: int,
        actor: str,
        action: str,
        narration: str,
        outcome: dict | None = None,
        dice: list[dict] | None = None,
    ) -> int:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            cur = conn.execute(
                """
                INSERT INTO campaign_turns (campaign_id, turn_num, actor, action,
                                           narration, outcome_json, dice_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (
                    campaign_id,
                    turn_num,
                    actor,
                    action,
                    narration,
                    json.dumps(outcome or {}),
                    json.dumps(dice or []),
                ),
            )
            return cur.fetchone()[0]

    @staticmethod
    def _combatant_from_row(row: dict) -> Combatant:
        values = dict(row)
        values["conditions"] = json.loads(values.pop("conditions_json") or "[]")
        values["is_active"] = bool(values.get("is_active", 1))
        values.pop("created_at", None)
        values.pop("updated_at", None)
        return Combatant(**values)

    def get_active_encounter(self, campaign_id: int) -> Encounter | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM encounters "
                "WHERE campaign_id = ? AND status = 'active'",
                (campaign_id,),
            ).fetchone()
            return self._encounter_from_row(dict(row)) if row else None

    def get_combatant_by_name(self, campaign_id: int, name: str) -> Combatant | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM combatants WHERE campaign_id = ? AND name = ?",
                (campaign_id, name),
            ).fetchone()
            return self._combatant_from_row(dict(row)) if row else None

    def reserve_turn_num(self, campaign_id: int) -> int:
        """Atomically reserve the next turn number for a campaign.

        The old path computed MAX(turn_num)+1 in one connection and inserted
        the turn in another, so two concurrent turns could reserve the same
        number and the second insert then failed on
        UNIQUE(campaign_id, turn_num). This holds BEGIN IMMEDIATE across the
        read and the counter increment on the solo_state row, so each caller
        gets a distinct number. A reserved number is consumed even if the
        turn later fails — turn numbers may skip, never collide.
        """
        with self._conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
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
                "SELECT next_turn_num FROM solo_state WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()
            turn_num = int(row[0]) if row else 1
            # Belt and braces: if the counter is ever stale (a solo_state
            # row created after turns were already recorded), never hand
            # out a number a recorded turn already holds.
            max_row = conn.execute(
                "SELECT COALESCE(MAX(turn_num), 0) FROM campaign_turns "
                "WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()
            turn_num = max(turn_num, int(max_row[0]) + 1 if max_row else 1)
            conn.execute(
                "UPDATE solo_state SET next_turn_num = ? WHERE campaign_id = ?",
                (turn_num + 1, campaign_id),
            )
            return turn_num

    def deactivate_combatants(self, campaign_id: int) -> int:
        """Mark every combatant in the campaign inactive; returns how many
        changed. Ending combat must do this: flipping solo_state to
        exploration alone left a live combat roster behind, so the next
        exploration turn still saw active foes."""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE combatants SET is_active = 0 "
                "WHERE campaign_id = ? AND is_active = 1",
                (campaign_id,),
            )
            return cur.rowcount

    def clear_non_hero_combatants(self, campaign_id: int) -> int:
        """Remove the encounter roster but keep persistent hero rows.

        start_combat used to clear every combatant, including heroes, and then
        recreate them at full HP. That silently erased wounds, Dying/Wounded
        conditions, and rest healing between encounters. Heroes now survive;
        only monsters/NPCs from the previous fight are discarded.
        """
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM combatants WHERE campaign_id = ? AND kind != 'hero'",
                (campaign_id,),
            )
            return cur.rowcount
