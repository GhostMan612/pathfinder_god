# Pathfinder God — repo state snapshot (6 Dec 2026)

Generated from live GitHub state, 6 Dec 2026. Main SHA verified via
`gh api` (no fetch).

- **Repo:** `GhostMan612/pathfinder_god`
- **Main:** `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1`
  ("Merge pull request #56 from GhostMan612/fix/ruff-f401-ci-green")
- **Default branch:** `main`
- **Open PRs:** 31 — all DRAFT, none merged
- **Open issues:** 1 (#33)

## Open PRs (31, all draft)

### Code PRs (12)

| # | Branch | Title |
|---|--------|-------|
| 58 | `feat/wal-connect-vacuum-exports` | feat(db): shared WAL connect helper + VACUUM INTO exports (M1+N7) |
| 59 | `fix/seeded-encounter-hp` | fix(encounter): seed monster HP from the turn RNG (H2) |
| 61 | `fix/bounded-llm-waits` | fix(llm): bound continuity, narration and builder waits (H3) |
| 62 | `fix/session-provenance` | fix(session): validate process_session provenance before persisting (H4) |
| 63 | `fix/hero-combat-stats-from-sheet` | fix(combat): read hero combat stats from sheet, not constants (H1) |
| 64 | `fix/spoke-cancellation-modal` | fix(spoke): rethrow CancellationException, drop dead event bus, un-trap GM modal (S-M1/S-M2/S-M3) |
| 65 | `fix/response-models` | fix(api): allow-listed response models, no SELECT * / __dict__ dumps (M6-API) |
| 67 | `fix/vec-degraded-state` | fix(rag): fail-visible sqlite-vec degraded state, never silent ready (M3) |
| 68 | `fix/rag-rebuild-wiring` | fix(rag): wire v2 builder into rebuild path; resolve searchStructured (D-M3/D-M5) |
| 69 | `fix/rsi-repair` | fix(rsi): repair metrics template, honest baseline, widen chain-eval (R1/R2) |
| 70 | `chore/cleanup-batch` | chore(cleanup): dead code sweep, docs drift, CI minors (PR-M) |
| 71 | `fix/fake-summarize-real-notes-r2` | fix(summarize): use real session notes, drop SAMPLE LOCATION fallback |

### Handbook draft PRs (19)

| # | Branch | Title |
|---|--------|-------|
| 60 | `docs/handbooks-kotlin-android-2026-12-04` | docs(handbooks): replace Kotlin Android 4-pack with the complete 10-Pack Masterbook |
| 66 | `docs/handbooks-docker-devops-2026-12-04` | docs(handbooks): add Docker & DevOps master handbook |
| 72 | `docs/handbooks-performance-profiling-2026-12-04` | docs(handbooks): add Performance Profiling 10-Pack Masterbook |
| 73 | `docs/handbooks-mcp-servers-2026-12-04` | docs(handbooks): add MCP Servers & Agent Orchestration 10-Pack Masterbook |
| 74 | `docs/handbooks-windows-packaging-2026-12-04` | docs(handbooks): add Windows Desktop Packaging 10-Pack Masterbook |
| 75 | `docs/handbooks-gradle-ndk-16kb-2026-12-04` | docs(handbooks): add Android Gradle KTS / NDK / 16 KB 10-Pack Masterbook |
| 76 | `docs/handbooks-offline-kg-sqlite-vec-etl-2026-12-04` | docs(handbooks): add Offline KG / sqlite-vec / ETL 10-Pack Masterbook |
| 77 | `docs/handbooks-android-graphics-10pack-2026-12-04` | docs(handbooks): add Android Graphics 10-Pack Masterbook |
| 78 | `docs/handbooks-python-api-10pack-2026-12-04` | docs(handbooks): add Python API 10-Pack Masterbook |
| 79 | `docs/handbooks-sql-sqlite-10pack-2026-12-04` | docs(handbooks): add SQL / SQLite 10-Pack Masterbook |
| 80 | `docs/handbooks-git-cicd-10pack-2026-12-04` | docs(handbooks): add Git / CI-CD 10-Pack Masterbook |
| 81 | `docs/handbooks-testing-qa-10pack-2026-12-04` | docs(handbooks): add Testing / QA 10-Pack Masterbook (v1.2 Patched) |
| 82 | `docs/handbooks-android-sec-10pack-2026-12-04` | docs(handbooks): add Android Security Hardening 10-Pack Masterbook |
| 83 | `docs/handbooks-docker-devops-10pack-2026-12-04` | docs(handbooks): add Docker / DevOps 10-Pack Masterbook |
| 84 | `docs/handbooks-local-ai-10pack-2026-12-04` | docs(handbooks): add Local AI 10-Pack Masterbook |
| 85 | `docs/handbooks-html-css-js-10pack-2026-12-04` | docs(handbooks): add HTML/CSS/JS 10-Pack Masterbook |
| 86 | `docs/handbooks-offline-document-publishing-10pack-2026-12-04` | docs(handbooks): add Offline Document Publishing 10-Pack Masterbook |
| 87 | `docs/handbooks-mcp-tool-bridges-multiagent-10pack-2026-12-04` | docs(handbooks): add MCP Tool Bridges & Multiagent 10-Pack Masterbook |
| 88 | `docs/handbooks-typescript-mcp-servers-10pack-2026-12-05` | docs(handbooks): add TypeScript MCP Servers / Zod Schemas 10-Pack Masterbook (v1.1 Patched) |

## Open issues (1)

| # | Title |
|---|-------|
| 33 | audit(P1): complete secure Spoke credentials and party-sheet synchronization contract |

## Key open decisions

- **Masterbook closeout (6 Dec 2026):** see
  `docs/decisions/masterbook-closeout-2026-12-06.md`. Repo-relevant:
  TS MCP D12 is primary (hub is Python FastAPI — the TS MCP book is a
  port target); QA D15 one-file-per-run QA JSON at
  `docs/qa/runs/<date>_<sha>.json`.
- **Live catches, Glenn-led fixes (queued, not yet authorized as
  builds):** hub `/ask` and `/map/generate` DNS-rebinding hole;
  `stage.js:320` `/map/generate` `AbortSignal.timeout()` gap;
  API 31+ `data_extraction_rules.xml` (shared with the Vault work).
- **Masterbook buildout CLOSED 6 Dec 2026:** 60 sets across 13 repos,
  zero book-sized Matrix gaps left.

## Notes

- Glenn is the sole merge authority. Nothing here merges anything.
- Glenn leads code builds from here.
- PR #86 (Offline Document Publishing handbook) untouched by this
  snapshot.
