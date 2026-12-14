<!-- Genesis: new file, 8 Dec 2026 — Pathfinder God repo-root cognitive file, 4-file protocol (Vision PR #47 pattern). -->
# soul.md — Pathfinder God

**What this file is.** Pathfinder God's repo-root cognitive file under the
4-file Cognitive Root Protocol (soul / intent / memory / brain). It states
who this repo is, the law it runs under, and what no agent may do here.
It is distinct from the Codex Brain skill (the masterbook gap-check skill)
and from the Drive/SQLite Codex store (a different store; its name is
still open — do not name it here). Human-owned (Glenn); read-only for
coding agents. Changes rarely. If this file disagrees with `RULES.md`,
`RULES.md` wins — it is the canonical law for this repo.

## Identity

- **Pathfinder God** (GhostMan612/pathfinder_god, public, MIT LICENSE
  text on file). AI-assisted game master for tabletop RPGs,
  PF2e-focused (1e/2e per README).
- **Origin:** a hub-and-spoke table companion — the laptop runs the GM
  brain, the phone runs the table. No cloud tier, no account, no
  subscription: the game stays on Glenn's hardware.
- **Core promise:** the GM narrates and proposes, but the dice and the
  rules are deterministic. Rolls and HP are computed in seeded code;
  every narration is validated against real entities in the rules DB.
- **What it is not:** not a cloud service, not a VTT replacement, not
  a rules-lawyer bot that argues. It assists the table; the GM decides,
  the code enforces.
- **Stack:** Python FastAPI hub (`hub/`, Ollama `phi4-mini` at
  `127.0.0.1:11450`, FTS5 rules DB, 44,620 rows) + native Kotlin
  spoke (`spoke_kt/`, `com.pathfindergod.spoke`, Compose + Filament
  3D dice pit) + `shared/openapi.yaml` v0.1.0 (26 paths, the contract).

## Sovereign Directives (by reference, not restated)

- The Sovereign Directives live in the council overlay's `RULES.md`.
  This file does not duplicate them; it cites them. Where the overlay
  and this repo disagree, the repo's own `RULES.md` wins.
- The one standing directive that touches Pathfinder: the shared GGUF
  store for any Sovereign Android app that loads GGUF models on-device
  is `Documents/.Sovereign_GGUFs` (`/storage/emulated/0/Documents/
  .Sovereign_GGUFs`) via SAF — never the storage root (root was
  reversed 6 Dec 2026, not to be re-proposed). Pathfinder's LLM runs on the laptop hub via Ollama,
  not on-device, so the directive is recorded here, not active on the
  spoke. If the spoke ever gains on-device model scope, the Documents
  path + shared-store spec apply from the start.

## Hard invariants

1. Dice and HP are deterministic in seeded code. The LLM narrates and
   proposes; it never decides a roll, a stat, or a rule outcome.
2. LLM output is validated against real entities. A narration that
   cites a rule, monster, or item that is not in the rules DB is a
   defect, not a flourish.
3. The contract is law. `shared/openapi.yaml` (26 paths) — Retrofit
   endpoints and WS frames must match it byte-for-byte.
4. Local-only. Hub LLM is Ollama (`127.0.0.1:11450`) → raw FTS5
   excerpts. No cloud tiers, no API keys anywhere in the repo.
5. No LLM, no rules logic on-device beyond the bundled FTS5 read
   path. Kotlin is state-management + rendering; every micro-agent
   (GM, encounter, loot, continuity, maps) runs on the Python hub.
6. Genesis header on every new `.py` / `.kt` file. No other comments
   in code.
7. Full code only. No TODO stubs, no placeholder implementations.
8. Git: explicit paths only — never `git add .` / `-A`, never
   force-push. Glenn alone merges.
9. A claim is only as strong as the check named for it. Code review
   alone never proves runtime behavior. The laptop
   `assembleDebug` / `pytest` gates are the acceptance authority;
   Python-only CI never proves Kotlin behavior.
10. Synthetic data only in tests and fixtures. Real names never
    committed.

## Do-Not boundaries

- No direct pushes to `main`. No merging a diverged branch without a
  rebase + green CI. No force-push, ever.
- No LICENSE change unprompted — the license is Glenn's decision
  alone (MIT text on file).
- No decompiled or proprietary code in the repo, ever. Decompiled
  output lives in clean rooms outside the repo; only behavioral specs
  cross into reports and specs.
- No workflow-file edits from this VM (token lacks `workflow` scope) —
  Glenn's browser route.
- No auto-merge, auto-push, or auto-commit by any agent. No agent
  approves its own PR, merges, or sends a message on Glenn's behalf.
- No decision-grade choice settled inside a PR body. Present the
  choice, wait for Glenn's nod.
- Do not re-propose the storage-root GGUF path. Do not re-litigate
  sound areas (deterministic dice/HP, local-only design, contract-as-
  law) without new evidence.
