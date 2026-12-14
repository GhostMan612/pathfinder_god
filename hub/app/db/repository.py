# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Campaign Repository — SQLite CRUD + queries for Campaign & Continuity data.
"""


from pathlib import Path

from .repos.base import *
from .repos.campaigns_repo import CampaignsRepo
from .repos.combat_repo import CombatRepo
from .repos.graph_repo import GraphRepo
from .repos.party_repo import PartyRepo
from .repos.sessions_repo import SessionsRepo
from .repos.world_repo import WorldRepo


class CampaignRepository(CampaignsRepo, WorldRepo, PartyRepo, SessionsRepo, CombatRepo, GraphRepo):
    def __init__(self, db_path: str | None = None):
        super().__init__(db_path)
        self.campaigns = self
        self.world = self
        self.sessions = self
        self.combat = self
        self.graph = self

    def _init_db(self) -> None:
        """Run schema.sql to create tables."""
        schema_path = Path(__file__).parent / "schema.sql"
        if schema_path.exists():
            with self._conn() as conn:
                conn.executescript(schema_path.read_text(encoding="utf-8"))
                conn.execute("PRAGMA user_version = 1")
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES ('schema_version', '1') "
                    "ON CONFLICT(key) DO NOTHING"
                )
                # Older campaign.db files predate the evergreen campaign summary
                # column; ALTER idempotently so reused DBs gain it in place.
                try:
                    conn.execute("ALTER TABLE campaigns ADD COLUMN summary TEXT")
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute("ALTER TABLE campaigns ADD COLUMN combat_json TEXT")
                except sqlite3.OperationalError:
                    pass
                # Older solo_state rows predate next_turn_num (the locked turn
                # counter). Add it and backfill from the highest recorded
                # turn, so existing campaigns resume numbering without
                # colliding with turns they already have.
                try:
                    conn.execute(
                        "ALTER TABLE solo_state ADD COLUMN next_turn_num "
                        "INTEGER NOT NULL DEFAULT 1"
                    )
                    conn.execute(
                        """
                        UPDATE solo_state SET next_turn_num = (
                            SELECT COALESCE(MAX(turn_num), 0) + 1
                            FROM campaign_turns
                            WHERE campaign_turns.campaign_id = solo_state.campaign_id
                        )
                        """
                    )
                except sqlite3.OperationalError:
                    pass
                # World clock and encounter location were added with the
                # breadcrumb graph. ALTER is idempotent-by-exception so the
                # same _init_db path upgrades a live campaign.db in place.
                try:
                    conn.execute(
                        "ALTER TABLE solo_state ADD COLUMN world_tick "
                        "INTEGER NOT NULL DEFAULT 0"
                    )
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute(
                        "ALTER TABLE encounters ADD COLUMN location_id "
                        "INTEGER REFERENCES locations(id) ON DELETE SET NULL"
                    )
                except sqlite3.OperationalError:
                    pass
                # schema.sql cannot index encounters.location_id before this
                # ALTER runs on an old database, so create it here.
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_encounters_location "
                    "ON encounters(campaign_id, location_id)"
                )
                try:
                    conn.execute("ALTER TABLE party_members ADD COLUMN uuid TEXT")
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute(
                        "ALTER TABLE party_members ADD COLUMN revision INTEGER NOT NULL DEFAULT 1"
                    )
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute(
                        "ALTER TABLE party_members ADD COLUMN idempotency_key TEXT"
                    )
                except sqlite3.OperationalError:
                    pass
                try:
                    conn.execute(
                        "ALTER TABLE party_members ADD COLUMN idempotency_hash TEXT"
                    )
                except sqlite3.OperationalError:
                    pass
                existing_idx = conn.execute(
                    "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = 'idx_party_campaign_uuid'"
                ).fetchone()
                if (
                    existing_idx
                    and existing_idx[0]
                    and "UNIQUE" not in existing_idx[0].upper()
                ):
                    conn.execute("DROP INDEX IF EXISTS idx_party_campaign_uuid")
                conn.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_party_campaign_uuid "
                    "ON party_members(campaign_id, uuid) WHERE uuid IS NOT NULL"
                )
                # Older campaign.db files carry UNIQUE(campaign_id, name) on
                # combatants, which collapsed duplicate monsters into one row:
                # upserting a second "Goblin" overwrote the first one's HP/AC.
                # Rebuild the table without that constraint, preserving rows.
                try:
                    row = conn.execute(
                        "SELECT sql FROM sqlite_master "
                        "WHERE type = 'table' AND name = 'combatants'"
                    ).fetchone()
                    if row and row[0] and "UNIQUE(campaign_id, name)" in row[0]:
                        conn.execute(
                            "ALTER TABLE combatants RENAME TO combatants_legacy"
                        )
                        conn.execute(
                            """
                            CREATE TABLE combatants (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
                                name TEXT NOT NULL,
                                kind TEXT CHECK(kind IN ('hero','npc','monster')) DEFAULT 'monster',
                                hp INTEGER NOT NULL DEFAULT 1,
                                max_hp INTEGER NOT NULL DEFAULT 1,
                                temp_hp INTEGER NOT NULL DEFAULT 0,
                                ac INTEGER NOT NULL DEFAULT 10,
                                initiative INTEGER NOT NULL DEFAULT 0,
                                conditions_json TEXT NOT NULL DEFAULT '[]',
                                is_active INTEGER NOT NULL DEFAULT 1,
                                turn_order INTEGER NOT NULL DEFAULT 0,
                                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                            )
                            """
                        )
                        conn.execute(
                            """
                            INSERT INTO combatants
                                (id, campaign_id, name, kind, hp, max_hp, temp_hp, ac,
                                 initiative, conditions_json, is_active, turn_order,
                                 created_at, updated_at)
                            SELECT id, campaign_id, name, kind, hp, max_hp, temp_hp, ac,
                                   initiative, conditions_json, is_active, turn_order,
                                   created_at, updated_at
                            FROM combatants_legacy
                            """
                        )
                        conn.execute("DROP TABLE combatants_legacy")
                        # schema.sql ran before this rebuild, so the old
                        # index/trigger followed the renamed table and were
                        # dropped with it. Recreate them on the new table.
                        conn.execute(
                            "CREATE INDEX IF NOT EXISTS idx_combatants_campaign "
                            "ON combatants(campaign_id)"
                        )
                        conn.execute(
                            """
                            CREATE TRIGGER IF NOT EXISTS trigger_combatants_updated
                            AFTER UPDATE ON combatants
                            BEGIN
                                UPDATE combatants SET updated_at = datetime('now')
                                WHERE id = NEW.id;
                            END
                            """
                        )
                except sqlite3.OperationalError:
                    pass
                # Index any already-saved sessions into the recall FTS table so
                # long campaigns are searchable from the very first run after
                # the schema upgrade. For content= external tables this is safe
                # to re-run -- 'rebuild' drops and rebuilds the index.
                try:
                    conn.execute("INSERT INTO sessions_fts(sessions_fts) VALUES('rebuild')")
                except sqlite3.OperationalError:
                    pass




def get_repo(db_path: str | None = None) -> CampaignRepository:
    """Factory for a CampaignRepository.

    NOT a FastAPI dependency - use app.api.deps.get_repo for that. This takes a
    single scalar argument, so FastAPI would otherwise treat it as a query
    parameter and let a caller pass any writable path to create a database in.
    """
    if db_path is None:
        db_path = str(settings.data_dir / "campaign.db")
    return CampaignRepository(str(db_path))