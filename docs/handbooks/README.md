# Offline Knowledge Graph / sqlite-vec / ETL Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `offline_kg_sqlite_vec_etl_complete_masterbook_16_f3cb.pdf` — Offline Knowledge Graph / sqlite-vec / ETL Complete 10-Pack Masterbook, all 10 packs, 21 pp (Single-File Graph + Vector DB; Graph Schema & Recursive CTEs; sqlite-vec Vector Search; Hybrid FTS5 + vec0 + Graph; Idempotent Python ETL; Embeddings/Chunking/Caching; Packaging Read-Only SQLite DBs; Android Prebuilt DB + sqlite-vec; ETL Testing & Golden QA; Master Index & Visual Gallery)

Fit here (hub first): Pack 3 (vec0 is float32-only — no int8, no PARTITION KEY; the upgrade is the gap), Pack 4 (RRF already built Python-side; the SQL form is the alternative), Pack 6 (model/dims/chunking live; the SHA-256 embedding cache is the gap), Pack 1 (vec0 shape live), Pack 5 (spine build idempotency), Pack 9 (vec test exists; golden Recall@5 is the gap), Pack 7 (rules DB laptop-only).

CORRECTION — READ FIRST: sqlite-vec + RRF k=60 are ALREADY BUILT in the hub. hub/app/rag/semantic_spine/store.py (561 lines) imports sqlite_vec, loads it with the exact Pack 1 enable → load → disable pattern, creates chunk_vectors USING vec0(embedding float[{dimensions}]); hub/tests/test_semantic_sqlite_vec.py tests it. RRF k=60 is implemented (fusion.py, reciprocal_rank_fusion(..., rrf_k=60), lexical 1.0 / semantic 0.8), wired in adapter.py:81. The hub runs EmbeddingGemma-2:270m (ollama.py:57), dims 128/256/512/768 default 256, chunking 1800 chars / 200 overlap. Rules DB: pathfinder_rag.db, 58 MB, 44,620 FTS5 rows, data/ laptop-only, gitignored. Do NOT propose adding sqlite-vec or RRF to the hub — they exist. The book's remaining hub value is the int8 + PARTITION KEY upgrade, the SHA-256 embedding cache, and the golden Recall@5 gate.

Decisions for Glenn: D4 hub int8 + PARTITION KEY; D5 hub SHA-256 embedding cache.

Working notes (tuned to this repo): `~/workspace/research_notes/offline-kg-sqlite-vec-etl-master-handbook-notes.md` (1,338 lines) on Phoenix's side.
