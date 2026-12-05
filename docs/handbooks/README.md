# SQL / SQLite Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `sql_sqlite_complete_masterbook_2_1837.pdf` — SQL / SQLite Complete 10-Pack Masterbook, all 10 packs, 24 pp (Core Queries, Joins, Grouping & CTEs; FTS5, JSONB, sqlite-vec & Graph CTEs; Indexing, WAL PRAGMAs, Migrations & Pitfalls; Window Functions & Keyset Pagination; Transactions, WAL & Lock Elimination; Schema Craft: STRICT & Triggers; Covering Indexes & EXPLAIN PLAN; Migrations, Backups & Recovery; Python, Room, Node & CI Gates; Schema Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised — decoder is a TRUE superset, all 10 original rows preserved + 8 new, unlike the Graphics book's decoder regression).

Fit here: Pack 2 (vec0/RRF already built — do not re-propose), Pack 9 (hub first — Python factory + plan-gate tests), Pack 5 (single-writer queue; the DEFERRED-upgrade mechanism is the S1 mechanism — fix is BEGIN IMMEDIATE + one writer, not a bigger timeout), Pack 7 (rules-DB index discipline), Pack 8 (VACUUM INTO snapshots), Pack 4 (feed pagination keyset). The hub runs sqlite_vec + RRF k=60 already (store.py, fusion.py); rules DB pathfinder_rag.db 58 MB, 44,620 FTS5 rows, data/ laptop-only, gitignored.

Corrections, verified in code: Pack 9's plan-gate test assertion is BROKEN as printed (asserts "SCAN" not in plan, but a covering-index scan prints as "SCAN … USING COVERING INDEX" — it rejects even the fastest scan form; same flaw in the Pack 10 decoder row). Pack 8's 12-step rebuild omits trigger/view re-creation (DROP TABLE also drops dependent triggers and views). Pack 5's BEGIN DEFERRED → instant SQLITE_BUSY mechanism is correct (SQLITE_BUSY_SNAPSHOT on the upgrade path is not covered by busy_timeout). The single-writer rule is now agreed by three books (KG book's WAL serialization note, Python Pack 7's SQLite WAL queue, this Pack 5) — house rule for any WAL-mode writer. Pack 9's Node row has no home in Glenn's TS code (node:sqlite vs Bun runtime — do not re-platform).

Decisions for Glenn: D7 hub — plan-gate tests for rules-DB queries + WAL shutdown hook (optimize + wal_checkpoint(TRUNCATE)), plus audit GM paths for the Pack 5 WAL-starvation pattern.

Working notes (tuned to this repo): `~/workspace/research_notes/sql-sqlite-master-handbook-notes.md` (297 → 1,103 lines) on Phoenix's side.
