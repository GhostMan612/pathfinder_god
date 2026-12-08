<!-- Genesis: new file, 8 Dec 2026 — Pathfinder God repo-root cognitive file, 4-file protocol (Vision PR #47 pattern). -->
# intent.md — Pathfinder God

**What this file is.** Pathfinder God's repo-root cognitive file under the
4-file Cognitive Root Protocol. The north star, the locked decisions, the
active milestone and its Work Orders, and the explicit non-goals. Updated
per milestone or ADR lock; finished phases move to history, not to the
bin. Distinct from the Codex Brain skill and from the Drive/SQLite Codex
store. If this file disagrees with `RULES.md`, `RULES.md` wins.

## North star

Finish the local GM: a table companion an agent can verify end to
end — hub answers and generates from real rules, spoke renders the
table, nothing ships on a claim the gates did not prove. Dice stay
deterministic, narration stays grounded, the game never needs the cloud.

## Where the product stands (verified live 8 Dec 2026 ~03:02 CST)

- Hub working on `:8000`: `/health /ask /stream /rules/search
  /generate` (FastAPI + Ollama `phi4-mini` + FTS5 rules, 44,620 rows;
  `pytest hub/tests/` 107/107 green per `AGENTS.md`).
- Spoke: 9-tab native app (Dice, God/loot, Hero, Rules, Combat,
  Encounter, Map, Campaign, Setup); `assembleDebug` green per
  `AGENTS.md`; offline spoke works with the laptop off (bundled FTS5
  rulebook, dice, Room vaults).
- Main: `eec3b12d` (Android Security Hardening 10-Pack, #82). 810 files
  in the tree. 16 open PRs, all drafts; zero green+clean among the
  code PRs checked (#58, #62, #70 — see memory.md).
- Handbooks: 20 PDFs on main (`docs/handbooks/`); 10 more in open
  drafts (#83–#88, #112–#115). Phase 3 in flight (merged #72–#82).
- `docs/REPO_STATE.md` on main is STALE (records main `804b345`, 31
  PRs, 6 Dec) — do not cite it as current; the re-based replacement
  lives in PR #109 (`docs/state/`), still a draft.

## Locked decisions

- **Deterministic dice/HP.** Rolls and HP are computed in seeded
  code (`hub/app/agents/dice_utils.py`, `spoke_kt/.../ui/dice/`); the
  LLM narrates and proposes, never decides an outcome.
- **Local-only.** Ollama (`127.0.0.1:11450`) → raw FTS5 excerpts. No cloud tiers, no API keys anywhere.
- **Contract is law.** `shared/openapi.yaml` v0.1.0, 26 paths — both sides build against it byte-for-byte.
- **GGUF store — `Documents/.Sovereign_GGUFs` via SAF, never storage
  root.** Canonical for ALL Sovereign Android apps (Glenn, 6 Dec
  2026). Pathfinder's LLM is hub-side Ollama, so the rule is
  recorded, not active on the spoke.
- **QA D15 — one JSON file per QA run** at
  `docs/qa/runs/<date>_<sha>.json` (`pass | fail | flaky |
  quarantined`). Settled by Glenn, 6 Dec 2026; `docs/qa/` does not
  exist on main yet — the first QA run creates it.
- **Closeout decisions, 6 Dec 2026** — TS MCP D12, Geo D14, Godot
  D11, Federal D11; recorded in `docs/decisions/masterbook-
  closeout-2026-12-06.md` (on main, the authority).
- **Auto-merge order (Glenn, 7 Dec ~17:17 CST):** merge only after
  CI is verified green on the PR head AND the PR is MERGEABLE/CLEAN;
  mark drafts ready first; squash-merge; prune the branch only after
  confirming the merge, as a separate step, never chained; red stays
  open. Applies to handbook and knowledge-base draft PRs too.
- **Laptop work merges only as PRs from rebased branches** — green CI
  + MERGEABLE/CLEAN, squash-merge, prune after confirming; no direct
  pushes to `main` (Glenn, 7 Dec ~17:41 CST).

## Active milestone — reconciliation queue + Phase 3

The Dec-4 audit program produced **22 audit reports, all verdicts NOT
RECONCILED** (PR #109, `docs/state/audits/` — not on main yet). The
milestone: land the queue in order, laptop gates proving each landing,
while Phase 3 lands the handbook run (#82–#88, #112–#115) and #110.

- **Blocked code PRs (do not re-attempt from this VM):** #58 PR-C
  (WAL) and #62 PR-F (provenance) tripped execution-risk flags —
  laptop route only. #70 PR-M (cleanup) never attempted; same caution.
- **Reconciliation spec** — `docs/state/reconciliation-spec-
  2026-12-04.md` (PR #109). Build instructions, not authorization.
- **REA pass 1** — done (`docs/state/rea-pass-1-2026-12-07.md`,
  PR #109); pass 2 in flight. Permissive code only, with attribution;
  GPL/AGPL as clean-room specs; decompiled proprietary code never pasted.
- **Council Chain pilot** — turn 1 staged as PR #111 (draft,
  MERGEABLE/CLEAN, head `bb17c57e`, branch `chain/turn1-hello-version`).
  Glenn's two gates are owed; no rebase (D-0005) until he calls it.
  Main untouched until his go/no-go after two full turns; the Council
  loop itself is NOT ported here — only these four root files.

## Work Orders (build instructions, not authorization)

- **Reconciliation spec** — `docs/state/reconciliation-spec-
  2026-12-04.md` (PR #109). Glenn is the only merge authority; the
  spec is build instructions, not authorization.
- **REA auto-copy** — pass 1 report in PR #109; pass 2 in flight.
  Same gating as the spec: permissive + attribution only.
- **State handoff PR #109** — draft. Merging it puts the VM's
  knowledge (`docs/state/`: 22 audits, spec, REA pass 1, sweep,
  re-based `REPO_STATE.md`) on main for the laptop agents to pull.
- **Council Chain pilot** — scaffold on main (`artifact-chain/`,
  `COUNCIL.md`, `tools/chain-mcp/`, `tools/chain-watcher.ps1`,
  `chain-eval.yaml`). Step 1 is the turn-1 dry run (PR #111, a
  trivial docs-only change as a PR targeting the pilot branch).

## Explicit non-goals

- No cloud tiers. No API keys. The hub is local Ollama or nothing.
- No LLM or rules logic on-device beyond the bundled FTS5 read path;
  Kotlin stays state-management + rendering.
- No on-device GGUF scope until Glenn decides it. The spoke loads no
  models today; if it ever does, the Documents path + shared-store
  spec apply from the start.
- No release builds, no committed APKs. Native lane ends at
  `assembleDebug`; a human runs Install/Run in Android Studio.
- No re-freeze or retirement of anything until the code PRs land;
  that call is Glenn's.
