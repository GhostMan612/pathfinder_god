PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE meta (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
);

CREATE TABLE entities (
    id TEXT PRIMARY KEY,
    system TEXT NOT NULL CHECK (system IN ('1E', '2E')),
    category TEXT NOT NULL,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    level INTEGER,
    rarity TEXT NOT NULL DEFAULT 'common',
    source_book TEXT NOT NULL,
    license TEXT NOT NULL CHECK (license IN ('ORC', 'OGL', 'CUP', 'UNKNOWN')),
    is_remaster INTEGER NOT NULL DEFAULT 0 CHECK (is_remaster IN (0, 1)),
    upstream_uuid TEXT,
    mechanics_jsonb BLOB NOT NULL,
    raw_text TEXT NOT NULL
);

CREATE TABLE entity_traits (
    entity_id TEXT NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    trait TEXT NOT NULL,
    PRIMARY KEY (entity_id, trait)
);

CREATE TABLE entity_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    src_id TEXT NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    rel_type TEXT NOT NULL,
    dst_id TEXT,
    dst_raw TEXT NOT NULL,
    meta_jsonb BLOB
);

CREATE VIRTUAL TABLE rules_fts USING fts5(
    system,
    category,
    name,
    source_book,
    raw_text,
    content='entities',
    content_rowid='rowid',
    tokenize='unicode61'
);

CREATE INDEX idx_entities_sys_cat_lvl ON entities(system, category, level);
CREATE INDEX idx_entities_name_nocase ON entities(name COLLATE NOCASE);
CREATE INDEX idx_entities_slug ON entities(system, category, slug);
CREATE INDEX idx_entities_uuid ON entities(upstream_uuid);
CREATE INDEX idx_entities_license ON entities(system, license, is_remaster);
CREATE INDEX idx_traits_trait ON entity_traits(trait);
CREATE INDEX idx_edges_src_rel ON entity_edges(src_id, rel_type);
CREATE INDEX idx_edges_dst_rel ON entity_edges(dst_id, rel_type);
