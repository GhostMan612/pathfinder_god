# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import json

from .base import *


class GraphRepo(BaseRepository):
    def upsert_location_edge(
        self,
        campaign_id: int,
        from_location_id: int,
        to_location_id: int,
        *,
        kind: str = "trail",
        label: str = "",
        travel_ticks: int = 1,
        description: str | None = None,
        state: dict | None = None,
        bidirectional: bool = False,
    ) -> LocationEdge:
        """Create or update one directed edge between two campaign locations.

        ``bidirectional=True`` also writes the reverse edge with the same
        properties. Lazy trail edges use the same upsert, so repeated travel
        never duplicates graph rows.
        """
        if from_location_id == to_location_id:
            raise ValueError("a location edge cannot connect a location to itself")
        if kind not in EDGE_KINDS:
            raise ValueError(
                f"unknown edge kind {kind!r}; expected one of: "
                + ", ".join(EDGE_KINDS)
            )
        if int(travel_ticks) < 1:
            raise ValueError("travel_ticks must be at least 1")
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            edge = self._upsert_location_edge_on_conn(
                conn,
                campaign_id,
                from_location_id,
                to_location_id,
                kind=kind,
                label=label,
                travel_ticks=int(travel_ticks),
                description=description,
                state=state or {},
            )
            if bidirectional:
                self._upsert_location_edge_on_conn(
                    conn,
                    campaign_id,
                    to_location_id,
                    from_location_id,
                    kind=kind,
                    label=label,
                    travel_ticks=int(travel_ticks),
                    description=description,
                    state=state or {},
                )
            return edge

    @staticmethod
    def _edge_from_row(row: dict) -> LocationEdge:
        values = dict(row)
        values["state"] = json.loads(values.pop("state_json") or "{}")
        values.pop("created_at", None)
        values.pop("updated_at", None)
        return LocationEdge(**values)

    def move_to_location(
        self,
        campaign_id: int,
        to_location_id: int,
        *,
        summary: str = "",
        data: dict | None = None,
    ) -> dict:
        """Move the party to a known location, advancing the world clock.

        An existing directed edge supplies ``travel_ticks``. If the party has
        never traveled this route before, a discovered trail edge is recorded
        so the breadcrumb graph accumulates as the campaign does.
        """
        with self._conn() as conn:
            self._ensure_campaign(conn, campaign_id)
            target = self._require_location(conn, campaign_id, to_location_id)
            conn.execute(
                "INSERT INTO solo_state (campaign_id) VALUES (?) "
                "ON CONFLICT(campaign_id) DO NOTHING",
                (campaign_id,),
            )
            state_row = conn.execute(
                "SELECT current_location_id, world_tick FROM solo_state "
                "WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()
            from_location_id = state_row["current_location_id"]
            current_tick = int(state_row["world_tick"] or 0)
            if from_location_id == to_location_id:
                raise ValueError(
                    f"party is already at location {to_location_id}"
                )

            edge: LocationEdge | None = None
            if from_location_id is not None:
                row = conn.execute(
                    "SELECT * FROM location_edges WHERE campaign_id = ? "
                    "AND from_location_id = ? AND to_location_id = ?",
                    (campaign_id, from_location_id, to_location_id),
                ).fetchone()
                if row is not None:
                    edge = self._edge_from_row(dict(row))
                else:
                    edge = self._upsert_location_edge_on_conn(
                        conn,
                        campaign_id,
                        from_location_id,
                        to_location_id,
                        kind="trail",
                        label="",
                        travel_ticks=1,
                        description="Discovered by travel.",
                        state={},
                    )
                    # A discovered route is usable in both directions, but
                    # never overwrite an explicit reverse edge (a road may
                    # already describe the way back with different ticks).
                    reverse = conn.execute(
                        "SELECT id FROM location_edges WHERE campaign_id = ? "
                        "AND from_location_id = ? AND to_location_id = ?",
                        (campaign_id, to_location_id, from_location_id),
                    ).fetchone()
                    if reverse is None:
                        self._upsert_location_edge_on_conn(
                            conn,
                            campaign_id,
                            to_location_id,
                            from_location_id,
                            kind="trail",
                            label="",
                            travel_ticks=1,
                            description="Discovered by travel.",
                            state={},
                        )

            travel_ticks = edge.travel_ticks if edge is not None else 1
            new_tick = current_tick + max(1, travel_ticks)
            conn.execute(
                "UPDATE solo_state SET current_location_id = ?, world_tick = ? "
                "WHERE campaign_id = ?",
                (to_location_id, new_tick, campaign_id),
            )
            payload = {
                "from_location_id": from_location_id,
                "to_location_id": to_location_id,
                "edge_id": edge.id if edge is not None else None,
                "travel_ticks": travel_ticks,
            }
            if data:
                payload["detail"] = data
            event = self._append_event_on_conn(
                conn,
                campaign_id,
                "move",
                tick=new_tick,
                summary=summary or f"Traveled to {target['name']}",
                location_id=to_location_id,
                data=payload,
            )
            return {
                "campaign_id": campaign_id,
                "location": target["name"],
                "location_id": to_location_id,
                "from_location_id": from_location_id,
                "tick": new_tick,
                "edge": edge,
                "event": event,
            }

    def get_location_edges(
        self, campaign_id: int, location_id: int | None = None
    ) -> list[LocationEdge]:
        with self._conn() as conn:
            if location_id is None:
                rows = conn.execute(
                    "SELECT * FROM location_edges WHERE campaign_id = ? "
                    "ORDER BY id",
                    (campaign_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM location_edges WHERE campaign_id = ? "
                    "AND (from_location_id = ? OR to_location_id = ?) "
                    "ORDER BY id",
                    (campaign_id, location_id, location_id),
                ).fetchall()
            return [self._edge_from_row(dict(row)) for row in rows]

    def _upsert_location_edge_on_conn(
        self,
        conn,
        campaign_id: int,
        from_location_id: int,
        to_location_id: int,
        *,
        kind: str,
        label: str,
        travel_ticks: int,
        description: str | None,
        state: dict,
    ) -> LocationEdge:
        self._require_location(conn, campaign_id, from_location_id)
        self._require_location(conn, campaign_id, to_location_id)
        row = conn.execute(
            """
            INSERT INTO location_edges
                (campaign_id, from_location_id, to_location_id, kind, label,
                 travel_ticks, description, state_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(campaign_id, from_location_id, to_location_id)
            DO UPDATE SET
                kind = excluded.kind,
                label = excluded.label,
                travel_ticks = excluded.travel_ticks,
                description = excluded.description,
                state_json = excluded.state_json,
                updated_at = datetime('now')
            RETURNING *
            """,
            (
                campaign_id,
                from_location_id,
                to_location_id,
                kind,
                label,
                travel_ticks,
                description,
                json.dumps(state),
            ),
        ).fetchone()
        return self._edge_from_row(dict(row))

    @staticmethod
    def _require_location(conn, campaign_id: int, location_id: int) -> dict:
        row = conn.execute(
            "SELECT id, name FROM locations WHERE campaign_id = ? AND id = ?",
            (campaign_id, location_id),
        ).fetchone()
        if row is None:
            raise ValueError(
                f"no location {location_id} in campaign {campaign_id}"
            )
        return dict(row)
