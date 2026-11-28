-- ============================================================
-- As Above, So Below. As Within, So Without.
-- The Future Dictates the Past and the Past is Always Present.
-- ============================================================

-- Campaign & Continuity Database Schema
-- Run this on campaign.db (separate from pathfinder_rag.db)
--
-- schema_version history:
--   1  Initial portable-schema marker (item 4, campaign/character .db portability).
--      Export files carry meta.schema_version = "1"; import rejects any other value.

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

INSERT INTO meta (key, value) VALUES ('schema_version', '1')
ON CONFLICT(key) DO NOTHING;

-- ──────────────────────────────────────────────────────────────
-- Core Campaign
-- ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT 'Unnamed Campaign',
    edition TEXT NOT NULL DEFAULT '2e',
    summary TEXT,                    -- evergreen campaign chronicle (re-rendered per session)
    combat_json TEXT,               -- live combat scene pushed by the client
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ──────────────────────────────────────────────────────────────
-- Session Log (append-only, one row per session)
-- ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    session_num INTEGER NOT NULL,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at TEXT,
    summary TEXT,                    -- 500-word narrative summary
    facts_json TEXT,                 -- JSON array of {fact, category, confidence}
    raw_log TEXT,                    -- Full chat log (optional, for debugging)
    UNIQUE(campaign_id, session_num)
);

-- ──────────────────────────────────────────────────────────────
-- Entities extracted by Continuity Keeper
-- ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS npcs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    alias TEXT,
    role TEXT CHECK(role IN ('ally','enemy','neutral','unknown')) DEFAULT 'unknown',
    level INTEGER,
    ancestry TEXT,
    class TEXT,
    location_id INTEGER REFERENCES locations(id),
    disposition TEXT CHECK(disposition IN ('friendly','hostile','wary','unknown')) DEFAULT 'unknown',
    notes TEXT,
    first_seen_session INTEGER,
    last_seen_session INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, name)
);

CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    type TEXT CHECK(type IN ('settlement','dungeon','wilderness','planar','other')) DEFAULT 'other',
    parent_id INTEGER REFERENCES locations(id),
    description TEXT,
    facts_json TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, name)
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    type TEXT CHECK(type IN ('weapon','armor','consumable','magic','artifact','currency','other')) DEFAULT 'other',
    level INTEGER,
    traits_json TEXT,           -- JSON array of traits
    holder_id INTEGER REFERENCES npcs(id),
    location_id INTEGER REFERENCES locations(id),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, name)
);

CREATE TABLE IF NOT EXISTS quests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    status TEXT CHECK(status IN ('active','completed','failed','on_hold')) DEFAULT 'active',
    giver_id INTEGER REFERENCES npcs(id),
    description TEXT,
    objectives_json TEXT,      -- JSON array of {description, completed}
    rewards_json TEXT,         -- JSON array
    started_session INTEGER,
    completed_session INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, name)
);

CREATE TABLE IF NOT EXISTS player_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    session_num INTEGER NOT NULL,
    decision TEXT NOT NULL,
    context TEXT,
    consequences_json TEXT,    -- JSON array of known outcomes
    made_by TEXT,              -- Player name or "party"
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ──────────────────────────────────────────────────────────────
-- Party / Player Characters (synced from Spoke)
-- ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS party_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    uuid TEXT,
    name TEXT NOT NULL,
    player_name TEXT,
    class TEXT,
    level INTEGER DEFAULT 1,
    ancestry TEXT,
    background TEXT,
    stats_json TEXT,           -- Full character sheet JSON
    revision INTEGER NOT NULL DEFAULT 1,
    idempotency_key TEXT,
    idempotency_hash TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, name)
);

-- ──────────────────────────────────────────────────────────────
-- Indexes for common queries
-- ──────────────────────────────────────────────────────────────

CREATE INDEX IF NOT EXISTS idx_sessions_campaign ON sessions(campaign_id);
CREATE INDEX IF NOT EXISTS idx_npcs_campaign ON npcs(campaign_id);
CREATE INDEX IF NOT EXISTS idx_locations_campaign ON locations(campaign_id);
CREATE INDEX IF NOT EXISTS idx_items_campaign ON items(campaign_id);
CREATE INDEX IF NOT EXISTS idx_quests_campaign ON quests(campaign_id);
CREATE INDEX IF NOT EXISTS idx_decisions_campaign ON player_decisions(campaign_id);
CREATE INDEX IF NOT EXISTS idx_party_campaign ON party_members(campaign_id);
-- party_members declares UNIQUE(campaign_id, name) inside CREATE TABLE IF NOT
-- EXISTS, so a database created before that line was added never received it and
-- upsert_party_member's ON CONFLICT clause matched no constraint:
-- "ON CONFLICT clause does not match any PRIMARY KEY or UNIQUE constraint",
-- making POST /campaign/party a live 500. A CREATE UNIQUE INDEX runs against an
-- existing table, so this repairs the live database on next start.
CREATE UNIQUE INDEX IF NOT EXISTS idx_party_members_unique
    ON party_members(campaign_id, name);
CREATE INDEX IF NOT EXISTS idx_npcs_name ON npcs(name);
CREATE INDEX IF NOT EXISTS idx_locations_name ON locations(name);
CREATE INDEX IF NOT EXISTS idx_items_name ON items(name);
CREATE INDEX IF NOT EXISTS idx_quests_name ON quests(name);

-- ──────────────────────────────────────────────────────────────
-- Triggers for updated_at
-- ──────────────────────────────────────────────────────────────

CREATE TRIGGER IF NOT EXISTS trigger_campaigns_updated
AFTER UPDATE ON campaigns
BEGIN
    UPDATE campaigns SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_npcs_updated
AFTER UPDATE ON npcs
BEGIN
    UPDATE npcs SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_locations_updated
AFTER UPDATE ON locations
BEGIN
    UPDATE locations SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_items_updated
AFTER UPDATE ON items
BEGIN
    UPDATE items SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_quests_updated
AFTER UPDATE ON quests
BEGIN
    UPDATE quests SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_party_updated
AFTER UPDATE ON party_members
BEGIN
    UPDATE party_members SET updated_at = datetime('now') WHERE id = NEW.id;
END;

-- ──────────────────────────────────────────────────────────────
-- Session Notes (for export/import)
-- ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS session_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    session_num INTEGER NOT NULL,
    note_type TEXT CHECK(note_type IN ('gm','player','system')) DEFAULT 'gm',
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, session_num, id)
);

CREATE INDEX IF NOT EXISTS idx_session_notes_campaign ON session_notes(campaign_id);
CREATE INDEX IF NOT EXISTS idx_session_notes_session ON session_notes(campaign_id, session_num);

-- ──────────────────────────────────────────────────────────────
-- Solo campaign loop (server-owned play state)
--
-- The legacy `campaigns.combat_json` column stays untouched: the spoke
-- syncs its combat scene there as an opaque string. These tables are the
-- new source of truth for solo play; combat_json is only mirrored from
-- them (see CampaignRepository.mirror_combat_json) so the old sync path
-- keeps working while solo state lives here.
-- ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS combatants (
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
);

CREATE TABLE IF NOT EXISTS campaign_turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    turn_num INTEGER NOT NULL,
    actor TEXT NOT NULL DEFAULT 'player',
    action TEXT NOT NULL,
    narration TEXT NOT NULL DEFAULT '',
    outcome_json TEXT NOT NULL DEFAULT '{}',
    dice_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, turn_num)
);

CREATE TABLE IF NOT EXISTS solo_state (
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    phase TEXT CHECK(phase IN ('exploration','combat','downtime')) NOT NULL DEFAULT 'exploration',
    round_num INTEGER NOT NULL DEFAULT 1,
    current_location_id INTEGER REFERENCES locations(id),
    active_combatant_id INTEGER,
    turn_order_json TEXT NOT NULL DEFAULT '[]',
    next_turn_num INTEGER NOT NULL DEFAULT 1,
    -- World clock. Every campaign event is stamped with the tick at which it
    -- happened; travel advances it by the traversed edge's travel_ticks.
    world_tick INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Campaign-scoped encounter lifecycle. The row is the source of truth for
-- "what is happening here"; battle roster/dice still live in combatants and
-- campaign_turns. A partial unique index makes "one active encounter per
-- campaign" a database invariant, not a convention that a route can forget.
CREATE TABLE IF NOT EXISTS encounters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    location_id INTEGER REFERENCES locations(id) ON DELETE SET NULL,
    kind TEXT NOT NULL CHECK(kind IN ('battle','loot','door','trap','npc')),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','active','resolved','failed','abandoned')),
    summary TEXT NOT NULL DEFAULT '',
    state_json TEXT NOT NULL DEFAULT '{}',
    seed INTEGER,
    resolved_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Breadcrumb graph: locations are nodes, traversable links are directed edges.
-- A campaign starts with no edges; the first traversal of a known location
-- records a discovered trail so the party's route accumulates as play happens.
CREATE TABLE IF NOT EXISTS location_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    from_location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    to_location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'trail'
        CHECK(kind IN ('road','trail','door','stairs','portal','other')),
    label TEXT NOT NULL DEFAULT '',
    travel_ticks INTEGER NOT NULL DEFAULT 1 CHECK(travel_ticks >= 1),
    description TEXT,
    state_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(campaign_id, from_location_id, to_location_id),
    CHECK(from_location_id != to_location_id)
);

-- Event log = campaign memory. Rows are immutable; world state at a tick is the
-- log replayed through that tick. tick 0 is campaign creation.
CREATE TABLE IF NOT EXISTS campaign_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    tick INTEGER NOT NULL CHECK(tick >= 0),
    kind TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    location_id INTEGER REFERENCES locations(id) ON DELETE SET NULL,
    encounter_id INTEGER REFERENCES encounters(id) ON DELETE SET NULL,
    data_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_combatants_campaign ON combatants(campaign_id);
CREATE INDEX IF NOT EXISTS idx_turns_campaign ON campaign_turns(campaign_id);
CREATE INDEX IF NOT EXISTS idx_turns_num ON campaign_turns(campaign_id, turn_num);
CREATE INDEX IF NOT EXISTS idx_encounters_campaign
    ON encounters(campaign_id, status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_encounters_one_active
    ON encounters(campaign_id) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_edges_campaign
    ON location_edges(campaign_id, from_location_id);
CREATE INDEX IF NOT EXISTS idx_edges_target
    ON location_edges(campaign_id, to_location_id);
CREATE INDEX IF NOT EXISTS idx_events_timeline
    ON campaign_events(campaign_id, tick, id);
CREATE INDEX IF NOT EXISTS idx_events_location
    ON campaign_events(campaign_id, location_id, tick);
CREATE INDEX IF NOT EXISTS idx_events_encounter
    ON campaign_events(campaign_id, encounter_id, tick);

CREATE TRIGGER IF NOT EXISTS trigger_combatants_updated
AFTER UPDATE ON combatants
BEGIN
    UPDATE combatants SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_solo_state_updated
AFTER UPDATE ON solo_state
BEGIN
    UPDATE solo_state SET updated_at = datetime('now') WHERE campaign_id = NEW.campaign_id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_encounters_updated
AFTER UPDATE ON encounters
BEGIN
    UPDATE encounters SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trigger_location_edges_updated
AFTER UPDATE ON location_edges
BEGIN
    UPDATE location_edges SET updated_at = datetime('now') WHERE id = NEW.id;
END;

-- ──────────────────────────────────────────────────────────────
-- Session recall (FTS5) for long campaigns.
-- External-content mirror of `sessions`, built once and kept in sync by the
-- triggers below. Lets the GM recall any past session's events instead of
-- stuffing the whole transcript history into its context window.
-- ──────────────────────────────────────────────────────────────

CREATE VIRTUAL TABLE IF NOT EXISTS sessions_fts USING fts5(
    summary, facts_json, raw_log,
    content='sessions', content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS sessions_fts_insert AFTER INSERT ON sessions BEGIN
  INSERT INTO sessions_fts(rowid, summary, facts_json, raw_log)
  VALUES (new.id, new.summary, new.facts_json, new.raw_log);
END;

CREATE TRIGGER IF NOT EXISTS sessions_fts_delete AFTER DELETE ON sessions BEGIN
  INSERT INTO sessions_fts(sessions_fts, rowid, summary, facts_json, raw_log)
  VALUES ('delete', old.id, old.summary, old.facts_json, old.raw_log);
END;

CREATE TRIGGER IF NOT EXISTS sessions_fts_update AFTER UPDATE ON sessions BEGIN
  INSERT INTO sessions_fts(sessions_fts, rowid, summary, facts_json, raw_log)
  VALUES ('delete', old.id, old.summary, old.facts_json, old.raw_log);
  INSERT INTO sessions_fts(rowid, summary, facts_json, raw_log)
  VALUES (new.id, new.summary, new.facts_json, new.raw_log);
END;

CREATE TABLE IF NOT EXISTS homebrew_entities (
    id TEXT PRIMARY KEY,
    system TEXT NOT NULL CHECK (system IN ('1E', '2E')),
    category TEXT NOT NULL,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    level INTEGER,
    rarity TEXT NOT NULL DEFAULT 'common',
    source_book TEXT NOT NULL DEFAULT 'Homebrew',
    license TEXT NOT NULL DEFAULT 'HOMEBREW',
    is_remaster INTEGER NOT NULL DEFAULT 1 CHECK (is_remaster IN (0, 1)),
    mechanics_json TEXT NOT NULL DEFAULT '{}',
    raw_text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS homebrew_traits (
    entity_id TEXT NOT NULL REFERENCES homebrew_entities(id) ON DELETE CASCADE,
    trait TEXT NOT NULL,
    PRIMARY KEY (entity_id, trait)
);

CREATE TABLE IF NOT EXISTS campaign_rule_overrides (
    campaign_id TEXT NOT NULL,
    target_entity_id TEXT NOT NULL,
    override_mode TEXT NOT NULL CHECK (override_mode IN ('REPLACE', 'PATCH', 'DISABLE')),
    homebrew_entity_id TEXT REFERENCES homebrew_entities(id) ON DELETE SET NULL,
    patch_json TEXT,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (campaign_id, target_entity_id)
);

CREATE INDEX IF NOT EXISTS idx_hb_sys_cat ON homebrew_entities(system, category, level);
CREATE INDEX IF NOT EXISTS idx_hb_name_nocase ON homebrew_entities(name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_hb_traits ON homebrew_traits(trait);
CREATE INDEX IF NOT EXISTS idx_cro_campaign ON campaign_rule_overrides(campaign_id);