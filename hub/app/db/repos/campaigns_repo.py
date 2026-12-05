# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import json

from .base import *


class CampaignsRepo(BaseRepository):
    def get_campaign_state(self, campaign_id: int = 1) -> dict:
        """Get full campaign state for API response."""
        party = self.get_party(campaign_id)
        notes = self.get_session_notes(campaign_id)
        return {"party": party, "notes": notes}

    def reset_campaign(self, campaign_id: int) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))

    def update_campaign_summary(self, campaign_id: int, summary: str) -> None:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            conn.execute(
                "UPDATE campaigns SET summary = ? WHERE id = ?",
                (summary, campaign_id),
            )

    def get_combat_json(self, campaign_id: int = 1) -> str:
        """Return the live combat scene JSON, or '' if none set."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT combat_json FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
            return row[0] if row and row[0] else ""

    def create_campaign(self, name: str, edition: str = "2e") -> Campaign:
        """Create a brand-new campaign row with an auto-assigned id."""
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO campaigns (name, edition) VALUES (?, ?) RETURNING *",
                (name, edition),
            )
            return Campaign(**dict(cur.fetchone()))

    def get_or_create_campaign(self, campaign_id: int = 1, name: str | None = None) -> Campaign:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
            if row:
                return Campaign(**dict(row))
            name = name or f"Campaign {campaign_id}"
            cur = conn.execute(
                "INSERT INTO campaigns (id, name) VALUES (?, ?) RETURNING *",
                (campaign_id, name),
            )
            row = cur.fetchone()
            return Campaign(**dict(row))

    def mirror_combat_json(self, campaign_id: int) -> str:
        """Rebuild the legacy opaque combat_json from solo combatants + state.

        The spoke still reads campaigns.combat_json; this keeps that mirror
        current without making it the source of truth.
        """
        state = self.get_solo_state(campaign_id)
        combatants = self.get_combatants(campaign_id)
        scene = {
            "phase": state.phase if state else "exploration",
            "round": state.round_num if state else 1,
            "active_combatant_id": state.active_combatant_id if state else None,
            "combatants": [
                {
                    "id": c.id,
                    "name": c.name,
                    "kind": c.kind,
                    "hp": c.hp,
                    "max_hp": c.max_hp,
                    "temp_hp": c.temp_hp,
                    "ac": c.ac,
                    "initiative": c.initiative,
                    "conditions": c.conditions or [],
                    "is_active": c.is_active,
                }
                for c in combatants
            ],
        }
        scene_json = json.dumps(scene)
        self.set_combat_json(campaign_id, scene_json)
        return scene_json

    def set_combat_json(self, campaign_id: int, scene_json: str) -> None:
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            conn.execute(
                "UPDATE campaigns SET combat_json = ? WHERE id = ?",
                (scene_json, campaign_id),
            )

    def campaign_exists(self, campaign_id: int) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
            return row is not None

    def list_campaigns(self) -> list[dict]:
        """Return every campaign, newest first, for the browser face."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, name, edition, summary, created_at, updated_at"
                " FROM campaigns ORDER BY updated_at DESC, id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_campaign_snapshot(
        self,
        campaign_id: int | None = None,
        *,
        party_limit: int = 12,
        npc_limit: int = 12,
        location_limit: int = 12,
        item_limit: int = 12,
        quest_limit: int = 8,
    ) -> dict:
        """Assemble the GM's campaign context over a SINGLE connection.

        The live GM's injected context block used to call get_active_campaign_id,
        get_campaign_context, get_combat_json and several list getters in a row,
        and every one of those opened its own sqlite connection (connect, PRAGMA,
        commit, close). That was 7-8 connection cycles on the hot path of every
        /ask and /stream turn.

        This does the same reads in one pass with LIMIT pushed into SQL, so a
        long campaign does not materialise every NPC/quest row just to show the
        GM the first handful. The individual getters are untouched and still
        used elsewhere.
        """
        with self._conn() as conn:
            if campaign_id is None:
                row = conn.execute(
                    "SELECT id FROM campaigns ORDER BY updated_at DESC, id DESC LIMIT 1"
                ).fetchone()
                cid = row[0] if row else 1
            else:
                cid = campaign_id

            campaign = conn.execute(
                "SELECT id, name, summary, combat_json FROM campaigns WHERE id = ?",
                (cid,),
            ).fetchone()

            party = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM party_members WHERE campaign_id = ?"
                    " ORDER BY name LIMIT ?",
                    (cid, party_limit),
                ).fetchall()
            ]

            npcs = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM npcs WHERE campaign_id = ? ORDER BY name LIMIT ?",
                    (cid, npc_limit),
                ).fetchall()
            ]

            locations = []
            for r in conn.execute(
                "SELECT * FROM locations WHERE campaign_id = ? ORDER BY name LIMIT ?",
                (cid, location_limit),
            ).fetchall():
                values = dict(r)
                try:
                    values["facts"] = json.loads(values.pop("facts_json") or "[]")
                except Exception:
                    values["facts"] = []
                locations.append(values)

            items = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM items WHERE campaign_id = ? ORDER BY name LIMIT ?",
                    (cid, item_limit),
                ).fetchall()
            ]

            quests = []
            for r in conn.execute(
                "SELECT * FROM quests WHERE campaign_id = ? AND status = 'active'"
                " ORDER BY name LIMIT ?",
                (cid, quest_limit),
            ).fetchall():
                values = dict(r)
                try:
                    values["objectives"] = json.loads(values.pop("objectives_json") or "[]")
                    values["rewards"] = json.loads(values.pop("rewards_json") or "[]")
                except Exception:
                    values.setdefault("objectives", [])
                    values.setdefault("rewards", [])
                quests.append(values)

        return {
            "campaign_id": cid,
            "name": (campaign["name"] if campaign else "") or "",
            "chronicle": (campaign["summary"] if campaign and campaign["summary"] else "") or "",
            "combat_json": (
                campaign["combat_json"] if campaign and campaign["combat_json"] else ""
            )
            or "",
            "party": party,
            "npcs": npcs,
            "locations": locations,
            "items": items,
            "quests": quests,
        }

    def get_active_campaign_id(self) -> int:
        """Return the most recently touched campaign (fallback: 1).

        The continuity agent tools receive an explicit campaign_id from the
        player's app, but the live GM's injected campaign block does not - so
        it reasons about the campaign that has seen the most recent save/summary
        rather than blindly reading id=1.
        """
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id FROM campaigns ORDER BY updated_at DESC, id DESC LIMIT 1"
            ).fetchone()
            return row[0] if row else 1

    def get_campaign_summary(self, campaign_id: int = 1) -> str:
        """Return the evergreen campaign chronicle, or '' if none yet."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT summary FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
            return row[0] if row and row[0] else ""
